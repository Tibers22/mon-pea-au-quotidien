"""Les nouvelles versions : savoir qu'il y en a une, et la préparer sans l'installer.

NOUVEAUTES.md, dans le dépôt public, dit en français ce que chaque version change. À chaque
newsletter, le programme relit ce fichier. C'est une simple lecture : rien sur la personne ne
part. S'il existe une version plus récente, le mail le dit et le tableau de bord propose de
l'installer. Sans un clic de la personne, rien ne change.
"""

import os
import re
import shutil
import subprocess
import tempfile
import urllib.request
from http.client import HTTPException
from pathlib import Path

from moteur import DEPOT, NAVIGATEUR, VERSION
from moteur.outils import ErreurClaire, ecrire_json
from moteur.paquet import (
    commit_du_dossier, document_du_code, documents_de_la_page, modele_de_consigne, version_du_dossier,
)

JOURS_ENTRE_DEUX = 7  # tant qu'elle n'est pas installée, la newsletter ne le redit qu'une fois par semaine
CHANGEMENTS_MAX = 8
LONGUEUR_MAX = 240
TITRE = re.compile(r"^## (\d+\.\d+\.\d+), (.+)$")
A_REFAIRE = "À refaire après l'installation :"
AVEC_L_IA = "Cette version s'installe avec ton IA."
JAMAIS_TOUCHES = [".git", "mes-donnees", "sortie"]  # dans une copie sur GitHub
SEULEMENT_DANS_LE_PROJET = ["tests.yml", "page-d-essai.yml"]  # ces automatisations ne servent pas dans une copie
DOSSIERS_DU_PROGRAMME = ["assistant", "docs", "donnees", "exemples", "google-sheets", "installation", "moteur", "questionnaire", "redaction", "tableau-de-bord", "tests"]


def depot():
    """L'adresse du dépôt. NEWSLETTER_DEPOT sert aux copies modifiées et aux tests : un dossier, ou « non » pour ne jamais regarder."""
    return os.environ.get("NEWSLETTER_DEPOT", "").strip() or DEPOT


def numero(version):
    """« v1.10.2 » devient (1, 10, 2), pour comparer deux versions."""
    morceaux = []
    for morceau in str(version).strip().lstrip("v").split("."):
        morceaux.append(int(morceau) if morceau.isdigit() else 0)
    return tuple(morceaux)


def lire_les_nouveautes(texte):
    """Une fiche par version : numéro, date, changements, ce qu'il faut refaire à la main."""
    fiches = []
    for ligne in texte.splitlines():
        ligne = ligne.strip()
        titre = TITRE.match(ligne)
        if titre:
            fiches.append({"version": titre.group(1), "date": titre.group(2), "changements": [], "a_refaire": [], "avec_l_ia": False})
        elif not fiches:
            continue
        elif ligne.startswith("- "):
            fiches[-1]["changements"].append(ligne[2:].strip()[:LONGUEUR_MAX])
        elif ligne.startswith(A_REFAIRE):
            fiches[-1]["a_refaire"].append(ligne[len(A_REFAIRE):].strip()[:LONGUEUR_MAX])
        elif ligne == AVEC_L_IA:
            fiches[-1]["avec_l_ia"] = True
    return fiches


def depuis_la_version(fiches, installee):
    """Tout ce qui a changé depuis la version installée, réuni en une fiche. None s'il n'y a rien de plus récent."""
    recentes = []
    for fiche in fiches:
        if numero(fiche["version"]) > numero(installee):
            recentes.append(fiche)
    if not recentes:
        return None
    recentes.sort(key=rang, reverse=True)
    reunion = {"version": recentes[0]["version"], "date": recentes[0]["date"], "changements": [], "a_refaire": [], "avec_l_ia": False}
    for fiche in recentes:
        reunion["changements"] += fiche["changements"]
        for geste in fiche["a_refaire"]:
            if geste not in reunion["a_refaire"]:
                reunion["a_refaire"].append(geste)
        reunion["avec_l_ia"] = reunion["avec_l_ia"] or fiche["avec_l_ia"]
    reunion["changements"] = reunion["changements"][:CHANGEMENTS_MAX]
    return reunion


def rang(fiche):
    """Pour ranger les versions dans l'ordre."""
    return numero(fiche["version"])


def texte_en_ligne():
    """NOUVEAUTES.md tel qu'il est dans le dépôt, ou None si GitHub ne répond pas : ce n'est jamais grave."""
    adresse = depot()
    if adresse == "non":
        return None
    if not adresse.startswith("https://github.com/"):
        try:
            return (Path(adresse) / "NOUVEAUTES.md").read_text(encoding="utf-8")
        except OSError:
            return None
    brute = adresse.replace("https://github.com/", "https://raw.githubusercontent.com/", 1).rstrip("/") + "/main/NOUVEAUTES.md"
    demande = urllib.request.Request(brute, headers={"User-Agent": NAVIGATEUR})
    try:
        with urllib.request.urlopen(demande, timeout=10) as reponse:
            return reponse.read(200_000).decode("utf-8", "replace")
    except (OSError, HTTPException, ValueError):
        return None


def plus_recente(installee=VERSION, texte=None):
    """La fiche de la nouvelle version, ou None. « texte » : NOUVEAUTES.md, s'il a déjà été lu."""
    if texte is None:
        texte = texte_en_ligne()
    if texte is None:
        return None
    return depuis_la_version(lire_les_nouveautes(texte), installee)


def preparer_l_installation(fiche, dossier_sortie, jour):
    """Range la nouvelle version en documents, prêts à être enregistrés dans la base : {chemin dans la base: fichier}.

    Si elle demande l'aide de l'IA, ou si elle n'a pas pu être téléchargée, il n'y a que la fiche :
    au lieu du bouton « Installer », le tableau de bord propose de le demander à Claude.
    """
    nom = fiche["version"].replace(".", "-")
    resume = {**fiche, "version": f"v{fiche['version']}", "morceaux": 0, "preparee_le": jour.isoformat()}
    documents = {f"versions/{nom}": resume}
    if not fiche["avec_l_ia"]:
        telechargee = telecharger(fiche["version"])
        if telechargee is not None:
            code, pages, complements = telechargee
            resume.update(complements)
            documents[f"paquets/{nom}-code"] = code
            for page in pages:
                documents[f"paquets/{nom}-page-{page['numero']}"] = page
    fichiers = {}
    for chemin, contenu in documents.items():
        fichier = dossier_sortie / (chemin.replace("/", "-") + ".json")
        ecrire_json(fichier, contenu)
        fichiers[chemin] = str(fichier)
    return fichiers


def telecharger(version):
    """Le programme, la page en morceaux et ce qu'il faut pour les vérifier. None si le téléchargement n'a pas marché.

    Le nouveau programme est copié, jamais lancé : il ne servira qu'après l'accord de la personne.
    """
    with tempfile.TemporaryDirectory() as temporaire:
        copie = Path(temporaire) / "nouvelle"
        try:
            resultat = subprocess.run(
                ["git", "clone", "--quiet", "--depth", "1", depot(), str(copie)], capture_output=True, text=True, timeout=180,
            )
            if resultat.returncode != 0 or version_du_dossier(copie) != version:
                return None
            code = document_du_code(copie, version, commit_du_dossier(copie))
            pages, empreinte = documents_de_la_page(copie, version)
            return code, pages, {
                "commit": code["commit"], "empreinte": code["sha256"], "morceaux": len(pages), "empreinte_page": empreinte,
                "consigne": modele_de_consigne(copie), "consigne_alertes": modele_de_consigne(copie, "alerte-claude"),
            }
        except (OSError, subprocess.TimeoutExpired, ErreurClaire, IndexError):
            return None


# ----------------------------------------------- le mode GitHub : mettre à jour sa copie

def remplacer_le_programme(nouvelle, copie):
    """Remplace le programme d'une copie sur GitHub par une version plus récente.

    Les données de la personne et ses automatisations (.github/workflows, où se trouve son heure
    d'envoi) ne bougent pas. Renvoie (ancienne version, nouvelle, automatisations à recopier à la main).
    Si la copie est déjà à jour, les deux versions sont les mêmes et rien n'est touché.
    """
    avant = version_du_dossier(copie)
    apres = version_du_dossier(nouvelle)
    if numero(apres) <= numero(avant):
        return avant, avant, []
    gardes = set()
    a_recopier = []
    for source in sorted(nouvelle.rglob("*")):
        relatif = source.relative_to(nouvelle)
        if not source.is_file() or "__pycache__" in relatif.parts:
            continue
        gardes.add(relatif)
        cible = copie / relatif
        if relatif.parts[:2] == (".github", "workflows"):
            if relatif.name not in SEULEMENT_DANS_LE_PROJET and not meme_automatisation(source, cible):
                a_recopier.append(relatif.name)
            continue
        if relatif.parts[0] in JAMAIS_TOUCHES:
            continue
        cible.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, cible)
    for nom in DOSSIERS_DU_PROGRAMME:
        for ancien in sorted((copie / nom).rglob("*")):
            if ancien.is_file() and ancien.relative_to(copie) not in gardes:
                ancien.unlink()  # un fichier disparu de la nouvelle version
    return avant, apres, a_recopier


def meme_automatisation(source, cible):
    """Vrai si deux automatisations sont identiques, sans compter l'heure d'envoi que la personne a choisie."""
    if not cible.exists():
        return False
    textes = []
    for chemin in (source, cible):
        texte = chemin.read_text(encoding="utf-8").replace("\r\n", "\n")
        textes.append(re.sub(r'- cron: "[^"]*"', "- cron:", texte))
    return textes[0] == textes[1]
