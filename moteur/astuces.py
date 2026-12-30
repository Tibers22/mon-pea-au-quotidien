"""Une astuce par semaine, sur une option que la personne n'utilise pas encore.

Personne ne lit une liste de soixante réglages. Ici, chaque option se présente toute seule, une
fois, et seulement si elle peut servir. Quand la liste est finie, la rubrique disparaît.
"""

from datetime import timedelta

from moteur.journal import deja_note
from moteur.outils import DOSSIER_PROJET, lire_json
from moteur.rappel import boite_relue
from moteur.reglages import a_un_pea, lire_valeur

CHEMIN_ASTUCES = DOSSIER_PROJET / "donnees" / "astuces.json"
JOURS_ENTRE_DEUX = 7
NEWSLETTERS_AVANT_LA_PREMIERE = 2


def convient(astuce, reglages):
    """Vrai si l'astuce parle d'une option disponible et encore inutilisée."""
    if astuce["branche"] == "avec_pea" and not a_un_pea(reglages):
        return False
    if astuce["avec"] == "tableau" and not lire_valeur(reglages, "liens.tableau_de_bord", ""):
        return False
    if astuce["avec"] == "mail" and not boite_relue(reglages):
        return False
    for identifiant, attendu in astuce["si"].items():
        valeur = lire_valeur(reglages, identifiant)
        if attendu == "vide":
            if valeur not in ("", [], None):
                return False
        elif valeur != attendu:
            return False
    return True


def astuce_de_la_semaine(reglages, journal, jour, edition):
    """L'astuce du jour ({"id", "texte": [tu, vous]}), ou None. Jamais les deux premiers jours, jamais dans un bilan."""
    if not lire_valeur(reglages, "rubriques.astuces", True) or edition == "bilan":
        return None
    if len(journal["envois"]) < NEWSLETTERS_AVANT_LA_PREMIERE:
        return None
    limite = (jour - timedelta(days=JOURS_ENTRE_DEUX)).isoformat()
    for note in journal["notes"]:
        if note["id"].startswith("astuce:") and note["date"] > limite:
            return None
    for astuce in lire_json(CHEMIN_ASTUCES)["astuces"]:
        identifiant = "astuce:" + astuce["id"]
        if convient(astuce, reglages) and not deja_note(journal, identifiant):
            return {"id": identifiant, "texte": astuce["texte"]}
    return None
