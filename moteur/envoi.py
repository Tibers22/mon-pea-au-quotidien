"""L'envoi des mails : ta propre adresse, Resend ou Brevo.

Les clés et mots de passe viennent des variables d'environnement (les « secrets »
de GitHub). Ils ne sont jamais écrits dans un fichier ni affichés.
"""

import json
import os
import smtplib
import ssl
import urllib.error
import urllib.request
from email.message import EmailMessage
from email.utils import formataddr
from http.client import HTTPException

from moteur import NAVIGATEUR
from moteur.outils import ErreurClaire
from moteur.reglages import MODELE_ADRESSE, lire_valeur, titre_newsletter

# Domaine de l'adresse : (serveur d'envoi, port). 465 = connexion chiffrée d'emblée, 587 = STARTTLS.
SERVEURS = {
    "gmail.com": ("smtp.gmail.com", 465),
    "googlemail.com": ("smtp.gmail.com", 465),
    "yahoo.fr": ("smtp.mail.yahoo.com", 465),
    "yahoo.com": ("smtp.mail.yahoo.com", 465),
    "icloud.com": ("smtp.mail.me.com", 587),
    "me.com": ("smtp.mail.me.com", 587),
}
DOMAINES_REFUSES = [
    "outlook.com", "outlook.fr", "hotmail.com", "hotmail.fr", "live.com", "live.fr", "msn.com",
]
ADRESSE_RESEND = "https://api.resend.com/emails"
ADRESSE_BREVO = "https://api.brevo.com/v3/smtp/email"
EXPEDITEUR_RESEND = "onboarding@resend.dev"


def secret(nom, explication):
    """Lit un secret, ou explique lequel manque."""
    valeur = os.environ.get(nom, "").strip()
    if not valeur:
        raise ErreurClaire(f"Il manque le secret {nom} : {explication}.")
    return valeur


def destinataire(reglages):
    """La seule adresse à laquelle le moteur écrit : celle des réglages."""
    adresse = lire_valeur(reglages, "envoi.adresse", "")
    if not MODELE_ADRESSE.match(adresse):
        raise ErreurClaire("L'adresse de réception est vide ou incorrecte dans les réglages.")
    return adresse


def appeler(adresse, entetes, corps):
    """Envoie une demande à une API et traduit les erreurs courantes."""
    entetes["Content-Type"] = "application/json"
    entetes["Accept"] = "application/json"
    entetes["User-Agent"] = NAVIGATEUR
    demande = urllib.request.Request(
        adresse, data=json.dumps(corps).encode("utf-8"), headers=entetes, method="POST"
    )
    try:
        with urllib.request.urlopen(demande, timeout=30) as reponse:
            return json.loads(reponse.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as erreur:
        detail = erreur.read(600).decode("utf-8", "replace")
        if erreur.code == 401:
            raise ErreurClaire("La clé a été refusée. Vérifie qu'elle est complète et qu'elle n'a pas été supprimée.")
        if erreur.code == 403 and "resend" in adresse:
            raise ErreurClaire(
                "Resend refuse l'envoi. Sans nom de domaine vérifié, il n'écrit qu'à l'adresse de ton compte Resend : "
                "mets cette adresse-là dans tes réglages."
            )
        if erreur.code == 429:
            raise ErreurClaire("Le quota gratuit du jour est atteint. Le prochain envoi se fera demain.")
        raise ErreurClaire(f"Le service d'envoi a répondu {erreur.code} : {detail}")
    except (OSError, HTTPException) as erreur:  # connexion refusée, coupée ou trop lente
        raise ErreurClaire(
            f"Impossible de joindre {adresse.split('/')[2]} ({getattr(erreur, 'reason', erreur)}). Si c'est ton IA qui envoie, "
            "son accès à Internet est sans doute limité : autorise ce domaine dans ses réglages, "
            "ou passe par ta propre adresse mail."
        )


def envoyer_par_resend(reglages, objet, page, texte):
    """Resend. Sans domaine vérifié, le mail part de onboarding@resend.dev vers toi."""
    cle = secret("RESEND_CLE", "la clé API de ton compte Resend")
    expediteur = os.environ.get("RESEND_EXPEDITEUR", "").strip() or EXPEDITEUR_RESEND
    corps = {
        "from": formataddr((titre_newsletter(reglages), expediteur)),
        "to": [destinataire(reglages)],
        "subject": objet,
        "html": page,
        "text": texte,
    }
    appeler(ADRESSE_RESEND, {"Authorization": f"Bearer {cle}"}, corps)


def envoyer_par_brevo(reglages, objet, page, texte):
    """Brevo. L'expéditeur doit être validé dans ton compte."""
    cle = secret("BREVO_CLE", "la clé API de ton compte Brevo")
    expediteur = secret("BREVO_EXPEDITEUR", "l'adresse d'expéditeur validée dans Brevo")
    corps = {
        "sender": {"name": titre_newsletter(reglages), "email": expediteur},
        "to": [{"email": destinataire(reglages)}],
        "subject": objet,
        "htmlContent": page,
        "textContent": texte,
    }
    appeler(ADRESSE_BREVO, {"api-key": cle}, corps)


def serveur_d_envoi(adresse):
    """Trouve le serveur d'envoi d'une adresse mail."""
    serveur = os.environ.get("MAIL_SERVEUR", "").strip()
    if serveur:
        port = os.environ.get("MAIL_PORT", "").strip() or "465"
        if not port.isdigit():
            raise ErreurClaire("Le secret MAIL_PORT doit être un nombre, comme 465 ou 587.")
        return serveur, int(port)
    domaine = adresse.split("@")[1].lower()
    if domaine in DOMAINES_REFUSES:
        raise ErreurClaire(
            "Microsoft n'accepte plus les mots de passe d'application pour Outlook et Hotmail. "
            "Choisis Resend dans tes réglages, ou une autre adresse d'envoi."
        )
    if domaine not in SERVEURS:
        raise ErreurClaire(
            f"Je ne connais pas le serveur d'envoi de {domaine}. Cherche « serveur SMTP {domaine} » dans l'aide de ta "
            "messagerie, puis ajoute les secrets MAIL_SERVEUR et MAIL_PORT."
        )
    return SERVEURS[domaine]


def envoyer_par_ma_boite(reglages, objet, page, texte):
    """Ta propre messagerie, avec un mot de passe d'application."""
    vers = destinataire(reglages)
    expediteur = os.environ.get("MAIL_EXPEDITEUR", "").strip() or vers
    serveur, port = serveur_d_envoi(expediteur)
    mot_de_passe = secret("MAIL_MOT_DE_PASSE", "un mot de passe d'application, pas ton mot de passe habituel")

    message = EmailMessage()
    message["Subject"] = objet
    message["From"] = formataddr((titre_newsletter(reglages), expediteur))
    message["To"] = vers
    message.set_content(texte)
    message.add_alternative(page, subtype="html")

    contexte = ssl.create_default_context()
    try:
        if port == 465:
            with smtplib.SMTP_SSL(serveur, port, context=contexte, timeout=30) as connexion:
                connexion.login(expediteur, mot_de_passe)
                connexion.send_message(message)
        else:
            with smtplib.SMTP(serveur, port, timeout=30) as connexion:
                connexion.starttls(context=contexte)
                connexion.login(expediteur, mot_de_passe)
                connexion.send_message(message)
    except smtplib.SMTPAuthenticationError:
        raise ErreurClaire(
            "Ta messagerie refuse la connexion. Il faut un mot de passe d'application (16 lettres chez Gmail), "
            "créé après avoir activé la validation en deux étapes."
        )
    except (OSError, smtplib.SMTPException) as erreur:
        raise ErreurClaire(f"L'envoi par {serveur} a échoué : {erreur}")


def envoyer(reglages, objet, page, texte):
    """Envoie un mail avec le moyen choisi dans les réglages."""
    mode = lire_valeur(reglages, "envoi.mode")
    if mode == "resend":
        envoyer_par_resend(reglages, objet, page, texte)
    elif mode == "brevo":
        envoyer_par_brevo(reglages, objet, page, texte)
    else:
        envoyer_par_ma_boite(reglages, objet, page, texte)
