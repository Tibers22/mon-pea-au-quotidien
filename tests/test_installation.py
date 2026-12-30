"""« installer » : les documents à ranger et la consigne de la tâche planifiée. Et ce que la tâche apprend de la page."""

import json
import re
import shutil
import subprocess

import pytest
from conftest import DOSSIER

from moteur import DEPOT, VERSION
from moteur.annonces import annonce_d_horaire
from moteur.reglages import completer

PAGE = "https://claude.ai/artifact/abc"
FEUILLE = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdefgh"
COURS = DOSSIER / "exemples" / "cours-google.json"
PORTEFEUILLE = {"lignes": [{"nom": "TotalEnergies", "code": "EPA:TTE", "quantite": 40, "pru": 55.3}], "date_maj": "2026-12-20"}


@pytest.fixture(scope="module")
def copie(tmp_path_factory):
    """Le projet dans un vrai dépôt Git, comme après « git clone »."""
    if shutil.which("git") is None:
        pytest.skip("git n'est pas installé")
    dossier = tmp_path_factory.mktemp("clone") / "projet"
    shutil.copytree(DOSSIER, dossier, ignore=shutil.ignore_patterns(".git", "__pycache__", "images", "sortie", "tests"))
    for commande in (["init", "--quiet"], ["add", "--all"], ["-c", "user.name=E", "-c", "user.email=e@example.com", "commit", "--quiet", "-m", "x"]):
        subprocess.run(["git", "-C", str(dossier), *commande], check=True)
    return dossier


def installer(atelier, copie, *options, feuille=f"https://docs.google.com/spreadsheets/d/{FEUILLE}/edit#gid=0", **autres):
    code, texte = atelier.lancer("installer", "--page", PAGE, "--slug", "abc-123", "--feuille", feuille, *options, programme=copie, **autres)
    assert code == 0, texte
    return texte


def documents_demandes(texte):
    """{chemin dans la base: contenu du fichier}"""
    documents = {}
    for ecriture in json.loads(re.search(r"^\[.*\]$", texte, re.MULTILINE).group(0)):
        assert ecriture["op"] == "set"
        documents[ecriture["path"]] = json.loads(open(ecriture["file_path"], encoding="utf-8").read())
    return documents


def test_tout_est_pret_pour_la_base_et_pour_la_tache(atelier, copie, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    texte = installer(atelier, copie)
    documents = documents_demandes(texte)
    assert sorted(documents) == ["portefeuille/actuel", "reglages/actuels", "systeme/code", "systeme/etat"]
    assert documents["reglages/actuels"]["liens"] == {
        "tableau_de_bord": PAGE, "feuille_de_cours": f"https://docs.google.com/spreadsheets/d/{FEUILLE}/edit",
    }
    etat = documents["systeme/etat"]
    assert etat["version"] == f"v{VERSION}" and etat["cron"] == "57 6 * * 1-5" and etat["slug"] == "abc-123"
    assert etat["newsletter_active"] is False and etat["tache"] == ""  # tant que la tâche n'existe pas
    assert "newsletter_active à true" in texte

    commit = subprocess.run(["git", "-C", str(copie), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    consigne = (atelier.sortie / "installation" / "consigne.md").read_text(encoding="utf-8")
    for attendu in (PAGE, "slug abc-123", FEUILLE, "camille@example.com", commit, documents["systeme/code"]["sha256"], DEPOT.split("/")[-1], f"v{VERSION}"):
        assert attendu in consigne or attendu == DEPOT.split("/")[-1]  # les tests n'ont pas de vrai dépôt
    assert "{{" not in consigne and not consigne.startswith("---")
    assert "horaire : CRON_TZ=Europe/Paris 57 6 * * 1-5" in texte
    assert "alertes »" not in texte  # le script Google s'en charge


def test_les_alertes_confiees_a_claude(atelier, copie, reglages_avec_pea):
    reglages_avec_pea["alertes"] = {"actives": True, "moteur": "ia", "passages": 2}
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", PORTEFEUILLE)
    texte = installer(atelier, copie, feuille=FEUILLE)
    assert "horaire : CRON_TZ=Europe/Paris 5 11,16 * * 1-5" in texte
    consigne = (atelier.sortie / "installation" / "consigne-alertes.md").read_text(encoding="utf-8")
    assert "newsletter.py alertes" in consigne and "{{" not in consigne


def test_une_mise_a_jour_ne_reecrit_pas_les_donnees(atelier, copie, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("systeme.json", {"newsletter_active": True, "installe_le": "2026-12-01", "tache_alertes": "trig_b", "cron": "1 2 * * *"})
    texte = installer(atelier, copie, "--mise-a-jour", "--tache", "trig_a", maintenant="2027-01-10T10:00:00")
    documents = documents_demandes(texte)
    assert sorted(documents) == ["systeme/code", "systeme/etat"]
    etat = documents["systeme/etat"]
    assert (etat["installe_le"], etat["mis_a_jour_le"], etat["tache"], etat["tache_alertes"]) == ("2026-12-01", "2027-01-10", "trig_a", "trig_b")
    assert etat["newsletter_active"] is True


def test_des_adresses_incompletes_sont_refusees(atelier, copie, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    code, texte = atelier.lancer("installer", "--page", "abc", "--slug", "x", "--feuille", "y", programme=copie)
    assert code == 1 and "Il faut l'adresse de la page" in texte and "Traceback" not in texte


# ------------------------------------------- ce que la page demande à la tâche

def test_recevoir_une_newsletter_maintenant(atelier, reglages_avec_pea):
    """Un samedi, ou pendant une pause, la demande compte. Une heure et demie plus tard, elle est oubliée."""
    reglages_avec_pea["envoi"]["reprise"] = "2027-01-04"
    atelier.ecrire("reglages.json", reglages_avec_pea)
    demande = atelier.donnees.parent / "demande-lue.json"
    demande.write_text(json.dumps({"id": "demande", "data": {"quoi": "maintenant", "le": "2026-12-26T09:00:00.000Z"}, "version": 3}), encoding="utf-8")
    assert "demande" in atelier.lancer("importer", demande)[1]
    samedi = {"maintenant": "2026-12-26T10:03:00"}  # 9 h 03 en temps universel
    assert "Chiffres prêts" in atelier.lancer("preparer", "--cours", COURS, **samedi)[1]
    assert "en pause" in atelier.lancer("preparer", "--cours", COURS, maintenant="2026-12-26T11:45:00")[1]
    atelier.ecrire("journal.json", {"envois": [{"date": "2026-12-26", "objet": "Déjà lue", "actualites": []}]})
    assert "déjà partie" in atelier.lancer("preparer", "--cours", COURS, **samedi)[1]


@pytest.mark.parametrize("demande", [{"quoi": "maintenant", "le": "n'importe quoi"}, {"quoi": "autre chose", "le": "2026-12-26T09:00:00Z"}, {"quoi": "maintenant", "le": None}])
def test_une_demande_illisible_est_ignoree(atelier, reglages_avec_pea, demande):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("demande.json", demande)
    assert "pas de newsletter prévue" in atelier.lancer("preparer", "--cours", COURS, maintenant="2026-12-26T10:03:00")[1]


def test_un_horaire_pas_encore_applique_est_dit_dans_le_mail(reglages_avec_pea):
    reglages_avec_pea["liens"] = {"tableau_de_bord": PAGE + "#reglages"}
    reglages_avec_pea["envoi"]["heure"] = "08:00"
    reglages = completer(reglages_avec_pea)
    en_place = {"tache": "trig_a", "cron": "57 6 * * 1-5"}
    annonce = annonce_d_horaire(reglages, en_place)
    assert annonce["lien"] == PAGE + "#horaire" and annonce["valeurs"]["quand"] == "du lundi au vendredi, vers 8 h 00"
    assert annonce_d_horaire(reglages, {"tache": "trig_a", "cron": "42 7 * * 1-5"}) is None  # c'est fait
    assert annonce_d_horaire(reglages, {}) is None  # ChatGPT ou GitHub : rien à appliquer ici


def test_l_annonce_s_affiche_dans_le_mail(atelier, reglages_avec_pea):
    reglages_avec_pea["liens"] = {"tableau_de_bord": PAGE}
    reglages_avec_pea["envoi"]["heure"] = "08:00"
    reglages_avec_pea["lecture"]["tu_ou_vous"] = "vous"
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("systeme.json", {"newsletter_active": True, "tache": "trig_a", "cron": "57 6 * * 1-5"})
    assert atelier.lancer("preparer", "--cours", COURS)[0] == 0
    annonce = atelier.lire("donnees.json")["annonce"]
    assert annonce["cle"] == "horaire_en_attente"
    code, texte = atelier.lancer("quotidien", "--cours", COURS)
    assert code == 0, texte
    page = atelier.lire("newsletter.html")
    assert "Votre nouvel horaire" in page and f'href="{PAGE}#horaire"' in page


def test_l_etat_du_script_arrive_au_tableau_de_bord(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    feuille = {"values": [
        ["Réglage", "Valeur", "", "Date", "Heure", "Nom", "Code", "Variation (%)", "Cours"], ["Alertes actives", "oui"],
        ["Script activé le", "2026-12-20 18:02"], ["Dernier passage du script", "2026-12-23 07:01"],
    ]}
    lue = atelier.donnees.parent / "feuille.json"
    lue.write_text(json.dumps(feuille), encoding="utf-8")
    assert atelier.lancer("importer", lue)[0] == 0
    assert atelier.lancer("quotidien", "--cours", COURS)[0] == 0
    assert atelier.lancer("noter", "newsletter")[0] == 0
    assert atelier.lire("journal-du-jour.json")["script_alertes"] == {"active_le": "2026-12-20 18:02", "dernier_passage": "2026-12-23 07:01"}
