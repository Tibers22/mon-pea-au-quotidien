"""Les mini-leçons toutes prêtes : pour le mode sans IA, et pour les matins sans idée."""

from moteur.outils import DOSSIER_PROJET, lire_json, simplifier

CHEMIN_LECONS = DOSSIER_PROJET / "donnees" / "lecons.json"
LECONS_A_EVITER = 30  # moins que le nombre de leçons toutes prêtes, pour qu'il en reste toujours une à donner


def lecons_recentes(journal):
    """Les titres des dernières leçons données, à ne pas répéter."""
    titres = []
    for lecon in journal["lecons"][-LECONS_A_EVITER:]:
        titres.append(lecon["titre"])
    return titres


def lecon_du_jour(journal, avec_pea):
    """La première leçon pas encore donnée. Quand toutes l'ont été, celle qui date le plus."""
    donnees_le = {}
    for lecon in journal["lecons"]:
        donnees_le[simplifier(lecon["titre"])] = lecon["date"]

    choisie = None
    plus_ancienne = ""
    for lecon in lire_json(CHEMIN_LECONS)["lecons"]:
        if lecon["pour"] == "avec_pea" and not avec_pea:
            continue
        date_donnee = donnees_le.get(simplifier(lecon["titre"]), "")  # une chaîne vide passe avant toute date
        if choisie is None or date_donnee < plus_ancienne:
            choisie = {"titre": lecon["titre"], "texte": lecon["texte"]}
            plus_ancienne = date_donnee
    return choisie
