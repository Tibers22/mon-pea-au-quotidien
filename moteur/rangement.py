"""Le dossier de données : le portefeuille, ses versions précédentes, une lecture en attente, la sauvegarde.

Rien n'est définitif. Chaque enregistrement garde la version d'avant, « revenir » la
remet, et la sauvegarde tient dans un seul fichier : on peut changer d'assistant ou
tout reprendre plus tard.
"""

import hashlib
import json
from pathlib import Path

from moteur import VERSION
from moteur.outils import ErreurClaire, ecrire_json, lire_date, lire_json
from moteur.portefeuille import DOSSIER_DONNEES, lire_portefeuille, niveau_de_suivi, pea_vide, verifier_lignes

VERSIONS_MAX = 6
TAILLE_DES_VERSIONS = 200_000  # la base du tableau de bord refuse un document de plus de 256 Kio
PORTEFEUILLE = "portefeuille.json"
VERSIONS = "portefeuille-versions.json"
ATTENTE = "portefeuille-en-attente.json"

# La sauvegarde : le nom de chaque partie, et le fichier où elle se range.
PARTIES = {
    "reglages": "reglages.json",
    "portefeuille": PORTEFEUILLE,
    "versions": VERSIONS,
    "en_attente": ATTENTE,
    "journal": "journal.json",
    "echeances": "echeances.json",
    "systeme": "systeme.json",
}


def lire_si_possible(chemin, defaut):
    """Le contenu d'un fichier JSON, ou la valeur par défaut s'il n'existe pas."""
    if not Path(chemin).exists():
        return defaut
    return lire_json(chemin)


# ------------------------------------------------------------ le portefeuille

def fichier_depose(dossier):
    """Le fichier de courtier déposé dans le dossier de données, ou None."""
    for extension in (".xlsx", ".xls", ".csv", ".tsv", ".txt"):
        chemin = Path(dossier) / ("portefeuille" + extension)
        if chemin.exists():
            return chemin
    return None


def depuis_le_fichier(fichier, operations=None, divisions=None):
    """Le portefeuille lu dans le fichier du courtier. « du_fichier » : sa vraie date est dans le journal."""
    lu = lire_portefeuille(fichier)
    propre = verifier_lignes({**lu, "origine": "fichier", "operations": operations, "divisions": divisions})
    propre["empreinte"] = lu["empreinte"]
    propre["du_fichier"] = True
    return propre


def lire_le_portefeuille(dossier=DOSSIER_DONNEES):
    """Le portefeuille tel qu'il est rangé : le JSON, ou le fichier du courtier. Vide s'il n'y a rien."""
    dossier = Path(dossier)
    fichier = fichier_depose(dossier)
    if not (dossier / PORTEFEUILLE).exists():
        if fichier is None:
            return verifier_lignes({})
        return depuis_le_fichier(fichier)

    portefeuille = lire_json(dossier / PORTEFEUILLE)
    if fichier is not None and portefeuille.get("empreinte") != hashlib.sha256(fichier.read_bytes()).hexdigest():
        if portefeuille.get("empreinte"):
            # Le JSON venait d'un fichier plus ancien : le nouveau le remplace, et l'historique des opérations suit.
            return depuis_le_fichier(fichier, portefeuille.get("operations"), portefeuille.get("divisions"))
        # Un JSON écrit à la main et un fichier : impossible de savoir lequel est à jour.
        raise ErreurClaire(
            f"Il y a deux portefeuilles dans {dossier.name} : {PORTEFEUILLE} et {fichier.name}. Supprime le plus ancien."
        )
    propre = verifier_lignes(portefeuille)
    if portefeuille.get("empreinte"):
        propre["empreinte"] = portefeuille["empreinte"]
    return propre


def lire_l_ancien(dossier=DOSSIER_DONNEES):
    """Le portefeuille en place, pour le comparer à celui qu'on est en train de lire et qui va le remplacer."""
    chemin = Path(dossier) / PORTEFEUILLE
    if chemin.exists():
        return verifier_lignes(lire_json(chemin))
    return lire_le_portefeuille(dossier)


def charger_portefeuille(dossier=DOSSIER_DONNEES):
    """Le portefeuille à suivre. Sans assez d'informations, il est vide et « suivi » vaut « aucun »."""
    portefeuille = lire_le_portefeuille(dossier)
    portefeuille["vide"] = pea_vide(portefeuille)  # avant la ligne suivante, qui dit « aucun » pour un PEA vide comme pour un PEA refusé
    portefeuille["suivi"] = niveau_de_suivi(portefeuille)
    if portefeuille["suivi"] == "aucun":
        portefeuille["lignes"] = []
        portefeuille["a_completer"] = []
    return portefeuille


def portefeuille_du_bilan(bilan, jour):
    """Le document à ranger, à partir du résultat du contrôle."""
    portefeuille = {
        "lignes": bilan["lignes"], "especes": bilan["especes"], "date_maj": jour.isoformat(), "confirme_le": "",
        "lu_le": jour.isoformat(),
        "date": bilan["date"], "origine": bilan["origine"], "suivi": "", "manque": bilan["manque"],
        "changements": bilan["changements"],
    }
    if bilan["suivi"] == "aucun" and not bilan["vide"]:
        portefeuille["suivi"] = "aucun"  # les autres niveaux se déduisent des lignes
    if bilan.get("empreinte"):
        portefeuille["empreinte"] = bilan["empreinte"]
    return portefeuille


# --------------------------------------------------------------- les versions

def lire_versions(dossier=DOSSIER_DONNEES):
    """Les portefeuilles précédents, du plus récent au plus ancien."""
    contenu = lire_si_possible(Path(dossier) / VERSIONS, {"versions": []})
    versions = contenu.get("versions")
    if not isinstance(versions, list):
        return []
    return versions


def archiver(dossier, jour, meme_vide=False):
    """Garde une copie du portefeuille en place, s'il contient quelque chose.

    Avant une opération, « meme_vide » garde aussi un PEA vide : la dernière opération peut toujours être annulée.
    """
    actuel = lire_si_possible(Path(dossier) / PORTEFEUILLE, {"lignes": []})
    if actuel.get("origine") == "exemple":
        return
    contenu = actuel.get("lignes") or actuel.get("operations") or actuel.get("especes") is not None
    if not contenu and not meme_vide:
        return
    copie = {"archive_le": jour.isoformat()}
    copie.update(actuel)
    copie["archive_le"] = jour.isoformat()
    versions = ([copie] + lire_versions(dossier))[:VERSIONS_MAX]
    while len(versions) > 1 and len(json.dumps(versions, ensure_ascii=False).encode("utf-8")) > TAILLE_DES_VERSIONS:
        versions.pop()  # un très gros portefeuille garde moins d'anciennes versions
    ecrire_json(Path(dossier) / VERSIONS, {"versions": versions})


def enregistrer_portefeuille(portefeuille, jour, dossier=DOSSIER_DONNEES, meme_vide=False):
    """Range un nouveau portefeuille et garde l'ancien. L'historique des opérations suit."""
    ancien = lire_si_possible(Path(dossier) / PORTEFEUILLE, {})
    for champ in ("operations", "divisions"):
        if champ not in portefeuille and ancien.get(champ):
            portefeuille[champ] = ancien[champ]
    archiver(dossier, jour, meme_vide)
    ecrire_json(Path(dossier) / PORTEFEUILLE, portefeuille)
    (Path(dossier) / ATTENTE).unlink(missing_ok=True)


def revenir(numero, jour, dossier=DOSSIER_DONNEES):
    """Remet une version précédente (1 pour la plus récente). Celle d'aujourd'hui prend sa place dans la liste."""
    versions = lire_versions(dossier)
    if numero < 1 or numero > len(versions):
        raise ErreurClaire("Cette version n'existe pas. La commande « versions » donne la liste.")
    choisie = versions[numero - 1]
    restantes = versions[:numero - 1] + versions[numero:]
    ecrire_json(Path(dossier) / VERSIONS, {"versions": restantes})
    archiver(dossier, jour, meme_vide=True)
    remise = dict(choisie)
    remise.pop("archive_le", None)
    remise["changements"] = []
    ecrire_json(Path(dossier) / PORTEFEUILLE, remise)
    return remise


def confirmer(jour, dossier=DOSSIER_DONNEES):
    """« Rien n'a changé » : note le jour, sans toucher aux lignes. Renvoie faux s'il n'y a pas de portefeuille."""
    chemin = Path(dossier) / PORTEFEUILLE
    if not chemin.exists():
        return False
    portefeuille = lire_json(chemin)
    deja = lire_date(portefeuille.get("confirme_le") or "")
    if deja is None or jour > deja:
        portefeuille["confirme_le"] = jour.isoformat()
        ecrire_json(chemin, portefeuille)
    return True


# ---------------------------------------------------------- lecture en attente

def mettre_en_attente(lecture, bilan, jour, dossier=DOSSIER_DONNEES):
    """Garde une lecture qui pose encore des questions. L'ancien portefeuille reste en service."""
    ecrire_json(Path(dossier) / ATTENTE, {"le": jour.isoformat(), "lecture": lecture, "questions": bilan["questions"]})


def lire_l_attente(dossier=DOSSIER_DONNEES):
    """La lecture en attente de réponses, ou None."""
    attente = lire_si_possible(Path(dossier) / ATTENTE, None)
    if attente is None or not attente.get("questions"):
        return None
    return attente


# -------------------------------------------------------------- la sauvegarde

def sauvegarder(jour, dossier=DOSSIER_DONNEES):
    """Tout ce que la newsletter sait de la personne, en un seul document."""
    documents = {}
    for nom, fichier in PARTIES.items():
        contenu = lire_si_possible(Path(dossier) / fichier, None)
        if contenu is not None:
            documents[nom] = contenu
    return {"version": f"v{VERSION}", "sauvegarde_du": jour.isoformat(), "documents": documents}


def restaurer(sauvegarde, dossier=DOSSIER_DONNEES):
    """Remet chaque partie de la sauvegarde à sa place. Renvoie les noms trouvés."""
    trouves = []
    for nom, contenu in sauvegarde["documents"].items():
        if nom in PARTIES and isinstance(contenu, dict):
            ecrire_json(Path(dossier) / PARTIES[nom], contenu)
            trouves.append(nom)
    return trouves
