"""Outils communs à tous les tests. Pour les lancer : python -m pytest tests"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

DOSSIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DOSSIER))

SECRETS = [
    "RESEND_CLE", "RESEND_EXPEDITEUR", "BREVO_CLE", "BREVO_EXPEDITEUR",
    "MAIL_MOT_DE_PASSE", "MAIL_EXPEDITEUR", "MAIL_SERVEUR", "MAIL_PORT", "FEUILLE_DE_COURS",
]
for nom in list(os.environ):
    if nom.startswith("GITHUB_"):
        del os.environ[nom]  # sur les machines de GitHub, le programme se croirait dans la copie d'une personne
os.environ["NEWSLETTER_DEPOT"] = "non"  # aucun test ne va chercher une nouvelle version sur Internet
for nom in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy"):
    os.environ[nom] = "http://127.0.0.1:9"  # une adresse où rien ne répond : les tests donnent le même résultat partout, sans vrais titres de presse


class Atelier:
    """Un dossier de données jetable, dans lequel on lance les commandes comme le ferait l'IA."""

    def __init__(self, dossier):
        self.donnees = dossier / "donnees"
        self.sortie = dossier / "sortie"
        self.donnees.mkdir()

    def lancer(self, *arguments, maintenant="2026-12-23T07:15:00", programme=DOSSIER, **autres):
        """Lance une commande. Renvoie (code de retour, texte affiché). « autres » : des variables d'environnement."""
        environnement = {**os.environ, **autres}
        for nom in SECRETS:
            environnement.pop(nom, None)
        environnement["NEWSLETTER_DONNEES"] = str(self.donnees)
        environnement["NEWSLETTER_SORTIE"] = str(self.sortie)
        environnement["NEWSLETTER_MAINTENANT"] = maintenant
        commande = [sys.executable, str(programme / "newsletter.py")]
        for argument in arguments:
            commande.append(str(argument))
        resultat = subprocess.run(commande, capture_output=True, text=True, env=environnement, timeout=60)
        return resultat.returncode, resultat.stdout + resultat.stderr

    def ecrire(self, nom, contenu):
        """Écrit un fichier JSON dans le dossier de données."""
        chemin = self.donnees / nom
        chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
        return chemin

    def lire(self, nom):
        """Lit un fichier fabriqué dans le dossier de sortie."""
        texte = (self.sortie / nom).read_text(encoding="utf-8")
        if nom.endswith(".json"):
            return json.loads(texte)
        return texte


@pytest.fixture
def atelier(tmp_path):
    return Atelier(tmp_path)


@pytest.fixture
def reglages_avec_pea():
    return json.loads((DOSSIER / "exemples" / "reglages-avec-pea.json").read_text(encoding="utf-8"))


@pytest.fixture
def reglages_sans_pea():
    return json.loads((DOSSIER / "exemples" / "reglages-sans-pea.json").read_text(encoding="utf-8"))
