"""Le mode GitHub, sans IA : ce qui ne sert que dans la copie privée de la personne.

GitHub réveille le programme une fois par heure. À chaque passage, il vérifie que la copie est
privée, lit les réglages et décide. Presque toujours, il n'y a rien à faire. Changer d'heure se
fait donc comme le reste, dans les réglages, sans toucher aux fichiers de GitHub. Et si un passage
saute, les deux suivants rattrapent la newsletter du jour.
"""

import json
import os
import subprocess
import time
import urllib.request
from http.client import HTTPException

from moteur import NAVIGATEUR
from moteur.outils import DOSSIER_PROJET, ErreurClaire
from moteur.reglages import lire_valeur

OUVERTURE = 9 * 60  # la Bourse de Paris, en minutes depuis minuit
CLOTURE = 17 * 60 + 35
RATTRAPAGE = 120  # en minutes : deux passages de plus, si le bon n'a rien donné
AVANCE_ADMISE = 2  # l'horloge de GitHub et celle de sa machine ne sont pas toujours d'accord
ESSAIS = 3
GARDES = ["journal.json", "portefeuille.json", "portefeuille-versions.json", "reglages.json"]


# ------------------------------------------------------------- la copie est-elle privée ?

def copie_privee():
    """« oui », « non », ou « inconnu » si GitHub ne répond pas."""
    adresse = os.environ.get("GITHUB_API_URL", "https://api.github.com") + "/repos/" + os.environ.get("GITHUB_REPOSITORY", "")
    entetes = {"User-Agent": NAVIGATEUR, "Accept": "application/vnd.github+json"}
    jeton = os.environ.get("GH_TOKEN", "")
    if jeton:
        entetes["Authorization"] = f"Bearer {jeton}"
    try:
        with urllib.request.urlopen(urllib.request.Request(adresse, headers=entetes), timeout=20) as reponse:
            fiche = json.loads(reponse.read().decode("utf-8"))
    except (OSError, HTTPException, ValueError):
        return "inconnu"
    if fiche.get("private") is True:
        return "oui"
    return "non"


# ------------------------------------------------------------------------ est-ce l'heure ?

def nombres(colonne, maximum):
    """« 5-22 », « 11,14 » ou « * » : les nombres désignés par une colonne d'horaire. Vide si elle n'est pas lisible."""
    trouves = []
    for morceau in colonne.split(","):
        if morceau == "*":
            morceau = f"0-{maximum}"
        debut, _, fin = morceau.partition("-")
        fin = fin or debut
        if not debut.isdigit() or not fin.isdigit():
            return []
        for nombre in range(int(debut), int(fin) + 1):
            trouves.append(nombre)
    return trouves


def passages_du_jour(horaire):
    """« 12 5-22 * * * » : les passages prévus, en minutes depuis minuit."""
    morceaux = horaire.split()
    if len(morceaux) < 2:
        return []
    passages = []
    for heure in nombres(morceaux[1], 23):
        for minute in nombres(morceaux[0], 59):
            passages.append(heure * 60 + minute)
    return sorted(passages)


def partie_de_la_journee(minutes):
    """Avant l'ouverture de la Bourse, pendant la séance ou après la clôture."""
    if minutes < OUVERTURE:
        return "avant"
    if minutes < CLOTURE:
        return "pendant"
    return "apres"


def passage_vise(passages, choisie):
    """Le passage le plus proche de l'heure choisie.

    Il reste du même côté de l'ouverture et de la clôture : demandée à 8 h 45, la newsletter ne part
    pas à 9 h 12, et demandée à 17 h 40, elle ne part pas à 17 h 12, sans les cours de clôture.
    """
    candidats = []
    for passage in passages:
        if partie_de_la_journee(passage) == partie_de_la_journee(choisie):
            candidats.append(passage)
    if not candidats:
        candidats = passages
    meilleur = candidats[0]
    for passage in candidats:
        if abs(passage - choisie) < abs(meilleur - choisie):
            meilleur = passage
    return meilleur


def c_est_l_heure(reglages, moment, horaire):
    """Vrai au passage le plus proche de l'heure choisie, puis aux deux suivants tant que rien n'est parti.

    GitHub est souvent en retard et jamais en avance : le passage en cours est donc le dernier prévu,
    quelle que soit l'heure qu'il est. Si la personne a écrit son propre horaire, il n'y a qu'un
    passage, et c'est le bon.
    """
    heure, minute = lire_valeur(reglages, "envoi.heure").split(":")
    choisie = int(heure) * 60 + int(minute)
    maintenant = moment.hour * 60 + moment.minute
    passages = passages_du_jour(horaire)
    if not passages:
        return choisie <= maintenant <= choisie + RATTRAPAGE
    vise = passage_vise(passages, choisie)
    en_cours = -1
    for passage in passages:
        if passage <= maintenant + AVANCE_ADMISE:
            en_cours = passage
    return vise <= en_cours <= vise + RATTRAPAGE


# ------------------------------------------------------------ ranger dans la copie privée

def git(*arguments, dossier=DOSSIER_PROJET):
    """Lance une commande git. Renvoie (réussie ou non, ce qu'elle a dit)."""
    resultat = subprocess.run(["git", *arguments], cwd=dossier, capture_output=True, text=True, timeout=120)
    return resultat.returncode == 0, (resultat.stdout + resultat.stderr).strip()


def verifier_le_droit_d_ecrire(dossier=DOSSIER_PROJET):
    """À faire avant un envoi : sans journal, la même newsletter repartirait à chaque passage."""
    reussi, _ = git("push", "--dry-run", "--quiet", dossier=dossier)
    if not reussi:
        raise ErreurClaire(
            "GitHub ne laisse pas le programme écrire dans ta copie : il ne pourrait pas noter ce qu'il t'envoie. "
            "Dans ta copie, ouvre Settings, Actions, General, puis coche « Read and write permissions » tout en bas."
        )


def garder(message, dossier=DOSSIER_PROJET):
    """Enregistre dans la copie privée ce que le programme vient de changer. Renvoie faux s'il n'y avait rien."""
    presents = []
    for nom in GARDES:
        if (dossier / "mes-donnees" / nom).exists():
            presents.append(f"mes-donnees/{nom}")
    if not presents:
        return False
    git("config", "user.name", "github-actions[bot]", dossier=dossier)
    git("config", "user.email", "41898282+github-actions[bot]@users.noreply.github.com", dossier=dossier)
    git("add", "--force", *presents, dossier=dossier)
    rien_de_neuf, _ = git("diff", "--cached", "--quiet", dossier=dossier)
    if rien_de_neuf:
        return False
    reussi, dit = git("commit", "--quiet", "-m", message, dossier=dossier)
    for essai in range(ESSAIS):
        if essai:
            time.sleep(5 * essai)
        # La personne a pu modifier un fichier entre-temps : on repart de ce qu'elle a mis.
        git("pull", "--quiet", "--rebase", dossier=dossier)
        reussi, dit = git("push", "--quiet", dossier=dossier)
        if reussi:
            return True
    raise ErreurClaire(f"Le journal n'a pas pu être enregistré dans ta copie : {dit}")
