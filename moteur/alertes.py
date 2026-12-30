"""Les alertes en cours de séance, sans IA.

Une alerte part si, et seulement si :
- le mouvement depuis la clôture précédente atteint le seuil choisi (une baisse, ou les
  deux sens selon le réglage), ou le cours vient de franchir un prix noté par la personne ;
- le cours est fiable et date d'aujourd'hui, de moins de deux heures ;
- cette valeur n'a pas déjà déclenché un mail aujourd'hui.
"""

from moteur.cours import age_en_minutes, est_du_jour
from moteur.journal import deja_alerte
from moteur.outils import heure_fr, nombre_fr, prix_fr
from moteur.reglages import lire_valeur

AGE_MAX_EN_MINUTES = 120
SEUIL_DES_INDICES = 3  # un indice bouge bien moins qu'une action : 3 % en un jour, c'est déjà rare
HEURES_DE_PASSAGE = {1: [14], 2: [11, 16], 3: [11, 14, 17]}


def passage_prevu(horaire, passages):
    """Mode GitHub : dit si ce réveil correspond au nombre de vérifications choisi.

    GitHub réveille le script à 11 h, 14 h, 16 h et 17 h, et parfois en retard. On
    regarde donc la ligne d'horaire qui l'a réveillé (« 7 14 * * 1-5 » : 14 h), pas
    l'heure qu'il est. Sans horaire, le script a été lancé à la main : on vérifie.
    """
    morceaux = horaire.split()
    if len(morceaux) < 2 or not morceaux[1].isdigit():
        return True
    return int(morceaux[1]) in HEURES_DE_PASSAGE[passages]


def mouvement_a_signaler(valeur, variation, reglages):
    """Dit si ce mouvement mérite un mail, selon les réglages."""
    if valeur["groupe"] == "indice":
        return lire_valeur(reglages, "alertes.indices") and variation <= -SEUIL_DES_INDICES
    if valeur["groupe"] == "comparaison":
        return False
    seuil = lire_valeur(reglages, "alertes.seuil")
    if variation <= -seuil:
        return True
    return lire_valeur(reglages, "alertes.sens") == "deux" and variation >= seuil


def repere_du_code(reglages, code):
    """Les repères de la personne pour cette valeur, ou un dictionnaire vide."""
    for repere in lire_valeur(reglages, "pea.reperes", []):
        if repere.get("code") == code:
            return repere
    return {}


def prix_franchi(repere, fiche):
    """Le prix noté que le cours a franchi depuis la clôture précédente : {"cle", "prix"}, ou None.

    Un prix déjà dépassé la veille n'est pas une nouvelle : la newsletter l'a dit.
    """
    bas = repere.get("sous")
    if bas and fiche["cours"] <= bas < fiche["veille"]:
        return {"cle": "noter_sous", "prix": bas}
    haut = repere.get("au_dessus")
    if haut and fiche["veille"] < haut <= fiche["cours"]:
        return {"cle": "noter_dessus", "prix": haut}
    return None


def chercher_alertes(valeurs, cours, reglages, journal, moment, valorisation=None):
    """Renvoie la liste des alertes à envoyer maintenant."""
    lignes_du_pea = {}
    if valorisation is not None:
        for ligne in valorisation["lignes"]:
            lignes_du_pea[ligne["code"]] = ligne

    alertes = []
    for valeur in valeurs:
        fiche = cours.get(valeur["code"])
        if fiche is None or fiche["reserve"] is not None or fiche["variation"] is None:
            continue  # sans variation : un taux de change
        fort = mouvement_a_signaler(valeur, fiche["variation"], reglages)
        repere = repere_du_code(reglages, valeur["code"])
        franchi = None
        if fiche["devise"] in (None, "EUR"):  # les prix notés sont en euros
            franchi = prix_franchi(repere, fiche)
        if not fort and franchi is None:
            continue
        if not est_du_jour(fiche, moment.date()):
            continue
        if age_en_minutes(fiche, moment) > AGE_MAX_EN_MINUTES:
            continue
        if deja_alerte(journal, valeur["code"], moment.date()):
            continue
        ligne = lignes_du_pea.get(valeur["code"], {})
        alertes.append({
            "nom": valeur["nom"],
            "code": valeur["code"],
            "variation": fiche["variation"],
            "cours": fiche["cours"],
            "veille": fiche["veille"],
            "devise": fiche["devise"],
            "heure": heure_fr(fiche["moment"]),
            "effet": ligne.get("gain_jour"),
            "poids": ligne.get("poids"),
            "fort": fort,
            "franchi": franchi,
            "pourquoi": str(repere.get("pourquoi") or "").strip(),
        })
    alertes.sort(key=force_pour_tri, reverse=True)
    return alertes


def force_pour_tri(alerte):
    """Le plus fort mouvement en premier, dans un sens ou dans l'autre."""
    return abs(alerte["variation"])


def fait_marquant(alerte):
    """« perd 6,2 % », ou « passe sous 520 € » quand c'est le prix noté qui a déclenché l'alerte."""
    if not alerte["fort"]:
        if alerte["franchi"]["cle"] == "noter_sous":
            return f"passe sous {prix_fr(alerte['franchi']['prix'])}"
        return f"passe au-dessus de {prix_fr(alerte['franchi']['prix'])}"
    verbe = "gagne"
    if alerte["variation"] < 0:
        verbe = "perd"
    return f"{verbe} {nombre_fr(abs(alerte['variation']), 1)} %"


def objet_alerte(alertes):
    """L'objet du mail d'alerte."""
    premiere = alertes[0]
    fait = fait_marquant(premiere)
    if len(alertes) == 1:
        return f"Alerte : {premiere['nom']} {fait} ({premiere['heure']})"
    quoi = "forts mouvements"
    for alerte in alertes:
        if not alerte["fort"]:
            quoi = "valeurs à regarder"
    return f"Alerte : {len(alertes)} {quoi}, dont {premiere['nom']} qui {fait}"
