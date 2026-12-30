"""L'envoi, avec de faux services : aucun mail ne part pendant les tests."""

import io
import json
import smtplib
import urllib.error

import pytest

from moteur import envoi
from moteur.outils import ErreurClaire
from moteur.reglages import completer, ecrire_valeur


class FausseReponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *details):
        return False


@pytest.fixture(autouse=True)
def sans_secret(monkeypatch):
    """Part d'un environnement sans aucun secret."""
    for nom in ("RESEND_CLE", "RESEND_EXPEDITEUR", "BREVO_CLE", "BREVO_EXPEDITEUR",
                "MAIL_MOT_DE_PASSE", "MAIL_EXPEDITEUR", "MAIL_SERVEUR", "MAIL_PORT"):
        monkeypatch.delenv(nom, raising=False)


@pytest.fixture
def demandes(monkeypatch):
    """Remplace Internet : note chaque demande et répond toujours oui."""
    recues = []

    def faux_urlopen(demande, timeout):
        recues.append(demande)
        return FausseReponse(b'{"id": "ok"}')

    monkeypatch.setattr(envoi.urllib.request, "urlopen", faux_urlopen)
    return recues


def reglages_pour(reglages, mode, adresse="camille@example.com"):
    complets = completer(reglages)
    ecrire_valeur(complets, "envoi.mode", mode)
    ecrire_valeur(complets, "envoi.adresse", adresse)
    return complets


def test_resend(monkeypatch, demandes, reglages_avec_pea):
    monkeypatch.setenv("RESEND_CLE", "cle-de-test")
    envoi.envoyer(reglages_pour(reglages_avec_pea, "resend"), "Objet é", "<p>page</p>", "texte")
    demande = demandes[0]
    corps = json.loads(demande.data)
    assert demande.full_url == "https://api.resend.com/emails"
    assert demande.get_header("Authorization") == "Bearer cle-de-test"
    assert corps["to"] == ["camille@example.com"]
    assert corps["from"] == "Le Quotidien PEA <onboarding@resend.dev>"
    assert corps["subject"] == "Objet é"
    assert (corps["html"], corps["text"]) == ("<p>page</p>", "texte")


def test_brevo(monkeypatch, demandes, reglages_avec_pea):
    monkeypatch.setenv("BREVO_CLE", "cle-de-test")
    monkeypatch.setenv("BREVO_EXPEDITEUR", "lettre@mon-domaine.fr")
    envoi.envoyer(reglages_pour(reglages_avec_pea, "brevo"), "Objet", "<p>page</p>", "texte")
    demande = demandes[0]
    corps = json.loads(demande.data)
    assert demande.full_url == "https://api.brevo.com/v3/smtp/email"
    assert demande.get_header("Api-key") == "cle-de-test"
    assert corps["sender"] == {"name": "Le Quotidien PEA", "email": "lettre@mon-domaine.fr"}
    assert corps["to"] == [{"email": "camille@example.com"}]


@pytest.mark.parametrize("adresse,serveur,port", [
    ("x@gmail.com", "smtp.gmail.com", 465), ("x@yahoo.fr", "smtp.mail.yahoo.com", 465),
    ("x@icloud.com", "smtp.mail.me.com", 587),
])
def test_ma_boite(monkeypatch, reglages_avec_pea, adresse, serveur, port):
    etapes = []

    class FauxServeur:
        def __init__(self, hote, numero, **details):
            etapes.append(("connexion", hote, numero))

        def __enter__(self):
            return self

        def __exit__(self, *details):
            return False

        def starttls(self, context):
            etapes.append(("starttls",))

        def login(self, compte, mot_de_passe):
            etapes.append(("login", compte, mot_de_passe))

        def send_message(self, message):
            etapes.append(("envoi", message))

    monkeypatch.setattr(envoi.smtplib, "SMTP_SSL", FauxServeur)
    monkeypatch.setattr(envoi.smtplib, "SMTP", FauxServeur)
    monkeypatch.setenv("MAIL_MOT_DE_PASSE", "secret-de-test")
    envoi.envoyer(reglages_pour(reglages_avec_pea, "mail_perso", adresse), "Objet é", "<p>é</p>", "é")
    assert etapes[0] == ("connexion", serveur, port)
    assert (("starttls",) in etapes) == (port == 587)  # jamais de mot de passe avant le chiffrement
    message = etapes[-1][1]
    assert message["To"] == adresse
    assert message["Subject"] == "Objet é"
    parties = []
    for partie in message.walk():
        parties.append(partie.get_content_type())
    assert parties == ["multipart/alternative", "text/plain", "text/html"]


@pytest.mark.parametrize("mode,manque", [
    ("resend", "RESEND_CLE"), ("brevo", "BREVO_CLE"), ("mail_perso", "MAIL_MOT_DE_PASSE"),
])
def test_secret_manquant_explique(demandes, reglages_avec_pea, mode, manque):
    with pytest.raises(ErreurClaire, match=manque):
        envoi.envoyer(reglages_pour(reglages_avec_pea, mode, "x@gmail.com"), "o", "p", "t")
    assert demandes == []


def test_outlook_refuse_avec_une_autre_solution(monkeypatch, reglages_avec_pea):
    monkeypatch.setenv("MAIL_MOT_DE_PASSE", "secret-de-test")
    with pytest.raises(ErreurClaire, match="Resend"):
        envoi.envoyer(reglages_pour(reglages_avec_pea, "mail_perso", "x@outlook.fr"), "o", "p", "t")


@pytest.mark.parametrize("code,message", [(401, "clé a été refusée"), (403, "adresse de ton compte Resend"), (429, "quota"), (500, "500")])
def test_erreurs_du_service_traduites(monkeypatch, reglages_avec_pea, code, message):
    def refuser(demande, timeout):
        raise urllib.error.HTTPError(demande.full_url, code, "non", {}, io.BytesIO(b'{"message": "no"}'))

    monkeypatch.setattr(envoi.urllib.request, "urlopen", refuser)
    monkeypatch.setenv("RESEND_CLE", "cle-de-test")
    with pytest.raises(ErreurClaire, match=message) as erreur:
        envoi.envoyer(reglages_pour(reglages_avec_pea, "resend"), "o", "p", "t")
    assert "cle-de-test" not in str(erreur.value)  # la clé n'apparaît jamais dans un message


def test_connexion_coupee_expliquee(monkeypatch, reglages_avec_pea):
    def couper(demande, timeout):
        raise TimeoutError("trop long")

    monkeypatch.setattr(envoi.urllib.request, "urlopen", couper)
    monkeypatch.setenv("RESEND_CLE", "cle-de-test")
    with pytest.raises(ErreurClaire, match="Impossible de joindre api.resend.com .trop long."):
        envoi.envoyer(reglages_pour(reglages_avec_pea, "resend"), "o", "p", "t")


def test_serveur_personnel(monkeypatch):
    monkeypatch.setenv("MAIL_SERVEUR", "smtp.mon-domaine.fr")
    assert envoi.serveur_d_envoi("x@mon-domaine.fr") == ("smtp.mon-domaine.fr", 465)
    monkeypatch.setenv("MAIL_PORT", "cinq")
    with pytest.raises(ErreurClaire, match="MAIL_PORT"):
        envoi.serveur_d_envoi("x@mon-domaine.fr")


def test_mot_de_passe_refuse(monkeypatch, reglages_avec_pea):
    class Refus:
        def __init__(self, *arguments, **details):
            raise smtplib.SMTPAuthenticationError(535, b"non")

    monkeypatch.setattr(envoi.smtplib, "SMTP_SSL", Refus)
    monkeypatch.setenv("MAIL_MOT_DE_PASSE", "secret-de-test")
    with pytest.raises(ErreurClaire, match="mot de passe d'application"):
        envoi.envoyer(reglages_pour(reglages_avec_pea, "mail_perso", "x@gmail.com"), "o", "p", "t")


@pytest.mark.parametrize("adresse", ["", "pas une adresse", "a@b.fr, c@d.fr", "a@b.fr\nBcc: c@d.fr"])
def test_une_seule_adresse_valide(reglages_avec_pea, adresse):
    with pytest.raises(ErreurClaire, match="adresse"):
        envoi.destinataire(reglages_pour(reglages_avec_pea, "resend", adresse))
