"""Les rendez-vous connus longtemps à l'avance : banques centrales et jours où la Bourse ferme.

Ils sont ajoutés tout seuls à la rubrique « Au programme ». L'IA n'a donc pas à les
chercher, et le mode sans IA les donne aussi.
"""

import re
from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

from moteur.calendrier import PARIS, raison_fermeture, seance_courte
from moteur.outils import DOSSIER_PROJET, JOURS, heure_fr, lire_date, lire_json
from moteur.rythme import edition_prevue

CHEMIN_RENDEZ_VOUS = DOSSIER_PROJET / "donnees" / "rendez-vous.json"
JOURS_DU_BILAN = 8  # le bilan du samedi va jusqu'au samedi suivant
FIN_DE_JOURNEE = 24 * 60


def jour_de_la_prochaine_edition(reglages, jour):
    """La prochaine newsletter après ce jour, bilan compris. Au plus une semaine plus tard."""
    for ecart in range(1, 8):
        suivant = jour + timedelta(days=ecart)
        if edition_prevue(reglages, suivant) is not None:
            return suivant
    return jour + timedelta(days=7)


def jour_et_numero(jour):
    """date(2027, 2, 4) devient « jeudi 4 »."""
    numero = str(jour.day)
    if jour.day == 1:
        numero = "1er"
    return f"{JOURS[jour.weekday()]} {numero}"


def decisions_connues(debut, fin):
    """Les décisions des banques centrales entre deux instants : une liste de (moment à Paris, fiche)."""
    trouvees = []
    for fiche in lire_json(CHEMIN_RENDEZ_VOUS)["rendez_vous"]:
        for texte in fiche["dates"]:
            moment = datetime.combine(lire_date(texte), time.fromisoformat(fiche["heure"]), ZoneInfo(fiche["fuseau"]))
            moment = moment.astimezone(PARIS)  # la Fed parle à 20 h, ou à 19 h quand l'heure d'été n'a pas commencé partout
            if debut <= moment < fin:
                trouvees.append((moment, fiche))
    return trouvees


def rendez_vous_connus(reglages, moment, bilan=False):
    """Ce qui est prévu d'ici la prochaine newsletter, ou la semaine suivante pour le bilan."""
    jour = moment.date()
    prochaine = jour_de_la_prochaine_edition(reglages, jour)
    if bilan:
        prochaine = jour + timedelta(days=JOURS_DU_BILAN)
    fin = datetime.combine(prochaine, moment.timetz())

    rendez_vous = []
    for quand, fiche in decisions_connues(moment, fin):
        if quand.date() == jour:
            rendez_vous.append({"quand": heure_fr(quand), "quoi": fiche["quoi"], "source_url": fiche["source_url"]})
        else:
            quoi = f"{fiche['quoi']}, à {heure_fr(quand)}"
            rendez_vous.append({"quand": jour_et_numero(quand.date()), "quoi": quoi, "source_url": fiche["source_url"]})

    autre = jour + timedelta(days=1)
    while autre <= prochaine:
        raison = raison_fermeture(autre)
        if autre.weekday() < 5 and raison is not None:
            rendez_vous.append({"quand": jour_et_numero(autre), "quoi": f"Bourse de Paris fermée : c'est {raison}", "source_url": ""})
        elif seance_courte(autre):
            rendez_vous.append({"quand": jour_et_numero(autre), "quoi": "Séance courte : la Bourse de Paris ferme à 14 h 05", "source_url": ""})
        autre += timedelta(days=1)
    return rendez_vous


def rang(rendez_vous, jour):
    """Pour ranger l'agenda : (dans combien de jours, à quelle minute). « 11 h 00 » est aujourd'hui, « mardi 29 » plus tard."""
    quand = str(rendez_vous.get("quand", "")).replace("\u00a0", " ").lower()
    heure = re.match(r"(\d{1,2}) ?h ?(\d{2})?", quand)
    if heure is not None:
        return 0, int(heure.group(1)) * 60 + int(heure.group(2) or 0)
    if quand.startswith("demain"):
        return 1, 0
    numero = re.search(r"\d{1,2}", quand)
    if numero is not None:
        for ecart in range(0, 15):
            if (jour + timedelta(days=ecart)).day == int(numero.group(0)):
                return ecart, 0
    if quand.startswith("avant"):
        return 0, 0
    return 0, FIN_DE_JOURNEE  # « dans la journée », « après la clôture »


def completer_agenda(contenu, connus, jour):
    """Ajoute les rendez-vous connus à ceux que l'IA a trouvés, du plus proche au plus lointain."""
    if not connus:
        return
    tous = list(connus) + list(contenu.get("agenda") or [])

    def rang_du_jour(rendez_vous):
        return rang(rendez_vous, jour)

    contenu["agenda"] = sorted(tous, key=rang_du_jour)
