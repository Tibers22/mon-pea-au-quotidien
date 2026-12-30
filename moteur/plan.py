"""Les rendez-vous que la personne s'est donnés : son achat régulier et l'appel de son conseiller.

Rien n'est conseillé ici. C'est elle qui a choisi le rythme, le montant et le jour ; la
newsletter les lui rappelle au bon moment, une seule fois.
"""

from datetime import timedelta

from moteur.journal import deja_note
from moteur.outils import lire_date, lire_json, DOSSIER_PROJET
from moteur.reglages import lire_valeur
from moteur.rythme import edition_prevue

CHEMIN_QUESTIONS_CONSEILLER = DOSSIER_PROJET / "donnees" / "questions-conseiller.json"
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi"]
MOIS_DE_TRIMESTRE = [1, 4, 7, 10]
RETARD_PERMIS_EN_JOURS = 6  # le jour prévu tombe un week-end, ou la newsletter est hebdomadaire


def est_jour_d_achat(reglages, jour):
    """Vrai si un achat régulier est prévu ce jour-là."""
    rythme = lire_valeur(reglages, "pea.achat_regulier", "non")
    if rythme == "semaine":
        return jour.weekday() == 0
    if jour.day != lire_valeur(reglages, "pea.achat_jour", 5):
        return False
    return rythme == "mois" or (rythme == "trimestre" and jour.month in MOIS_DE_TRIMESTRE)


def achat_du_jour(reglages, portefeuille, journal, jour):
    """L'achat régulier à rappeler aujourd'hui, ou None. Un achat déjà raconté à la newsletter n'est pas rappelé."""
    if lire_valeur(reglages, "pea.achat_regulier", "non") == "non":
        return None
    for recul in range(RETARD_PERMIS_EN_JOURS + 1):
        prevu = jour - timedelta(days=recul)
        if not est_jour_d_achat(reglages, prevu):
            continue
        identifiant = "achat:" + prevu.isoformat()
        if deja_note(journal, identifiant):
            return None
        for operation in portefeuille.get("operations") or []:
            faite_le = lire_date(operation.get("date", ""))
            if operation.get("genre") == "achat" and faite_le is not None and faite_le >= prevu - timedelta(days=2):
                return None
        montant = lire_valeur(reglages, "pea.achat_montant")
        restants = None
        if montant and portefeuille.get("especes"):
            restants = int(portefeuille["especes"] // montant)
        return {
            "id": identifiant, "prevu": prevu.isoformat(), "montant": montant,
            "quoi": lire_valeur(reglages, "pea.achat_quoi", "").strip(), "restants": restants,
        }
    return None


def est_jour_d_appel(reglages, jour):
    """Vrai si le conseiller doit appeler ce jour-là : chaque semaine, ou la première semaine du mois."""
    if JOURS[min(jour.weekday(), 4)] != lire_valeur(reglages, "pea.conseiller_jour", "mardi") or jour.weekday() > 4:
        return False
    return lire_valeur(reglages, "pea.conseiller") == "semaine" or jour.day <= 7


def appel_du_conseiller(reglages, jour):
    """Le jour de l'appel, si cette newsletter est la dernière avant lui. None sinon."""
    if lire_valeur(reglages, "pea.conseiller", "non") == "non":
        return None
    avant_l_appel = lire_valeur(reglages, "envoi.heure", "07:15") < "12:00"
    if avant_l_appel and est_jour_d_appel(reglages, jour):
        return jour
    for avance in range(1, 8):
        prevu = jour + timedelta(days=avance)
        appel = est_jour_d_appel(reglages, prevu)
        if appel and not avant_l_appel:
            return prevu  # la newsletter de ce soir-là arriverait après l'appel
        if edition_prevue(reglages, prevu) is not None:
            return None
        if appel:
            return prevu
    return None


def questions_toutes_pretes(jour):
    """Trois questions générales à poser à son conseiller, différentes d'une semaine à l'autre. Sert sans IA."""
    questions = lire_json(CHEMIN_QUESTIONS_CONSEILLER)["questions"]
    depart = jour.isocalendar()[1] * 3
    choisies = []
    for decalage in range(3):
        choisies.append(questions[(depart + decalage) % len(questions)])
    return choisies
