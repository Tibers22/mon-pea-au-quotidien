"""Quand écrire : les jours choisis, le bilan du week-end, la pause, et jamais deux fois le même jour."""

from moteur.calendrier import raison_fermeture
from moteur.outils import JOURS, date_courte, lire_date
from moteur.reglages import lire_valeur

MINUTES_DE_PREPARATION = 18  # le temps, pour l'IA, de démarrer, de chercher et d'écrire


def en_pause(reglages, jour):
    """Vrai tant que la date de reprise n'est pas arrivée."""
    reprise = lire_date(lire_valeur(reglages, "envoi.reprise", "") or "")
    return reprise is not None and jour < reprise


def edition_prevue(reglages, jour):
    """L'édition de ce jour-là : « quotidienne », « bilan », ou None s'il n'y en a pas."""
    nom = JOURS[jour.weekday()]
    if lire_valeur(reglages, "envoi.bilan") == nom:
        return "bilan"
    rythme = lire_valeur(reglages, "envoi.jours")
    if rythme == "tous":
        return "quotidienne"
    if rythme == "choisis":
        if nom in lire_valeur(reglages, "envoi.jours_choisis", []):
            return "quotidienne"
        return None
    if jour.weekday() >= 5:
        return None
    if rythme == "bourse" and raison_fermeture(jour) is not None:
        return None
    return "quotidienne"


def raison_de_silence(reglages, journal, jour, demandee=False):
    """Pourquoi ne rien envoyer aujourd'hui, ou None s'il faut écrire.

    « demandee » : la personne vient de réclamer sa newsletter. Une pause ou un jour sans édition
    ne compte plus, mais elle ne la reçoit pas deux fois.
    """
    if not demandee and en_pause(reglages, jour):
        reprise = lire_date(lire_valeur(reglages, "envoi.reprise"))
        return f"la newsletter est en pause, reprise le {date_courte(reprise)}"
    if not demandee and edition_prevue(reglages, jour) is None:
        return "pas de newsletter prévue ce jour-là, selon les réglages"
    for envoi in journal["envois"]:
        if envoi["date"] == jour.isoformat():
            return "la newsletter du jour est déjà partie"
    return None


def moment_de_la_journee(reglages):
    """« matin », « midi » ou « soir », d'après l'heure d'envoi choisie."""
    heure = int(lire_valeur(reglages, "envoi.heure", "07:15")[:2])
    if heure < 11:
        return "matin"
    if heure < 17:
        return "midi"
    return "soir"


# ------------------------------------------------------ pour la tâche planifiée

def jours_de_reveil(reglages):
    """Les jours où la tâche doit tourner : 0 pour lundi, 6 pour dimanche."""
    rythme = lire_valeur(reglages, "envoi.jours")
    choisis = lire_valeur(reglages, "envoi.jours_choisis", [])
    bilan = lire_valeur(reglages, "envoi.bilan")
    jours = []
    for numero, nom in enumerate(JOURS):
        prevu = (
            rythme == "tous"
            or (rythme in ("semaine", "bourse") and numero < 5)
            or (rythme == "choisis" and nom in choisis)
            or bilan == nom
        )
        if prevu:
            jours.append(numero)
    return jours


def jours_en_clair(jours):
    """[0, 1, 2, 3, 4, 6] devient « du lundi au vendredi et le dimanche »."""
    if jours == [0, 1, 2, 3, 4, 5, 6]:
        return "tous les jours"
    suites = []
    for numero in jours:
        if suites and numero == suites[-1][-1] + 1:
            suites[-1].append(numero)
        else:
            suites.append([numero])
    morceaux = []
    for suite in suites:
        if len(suite) >= 3:
            morceaux.append(f"du {JOURS[suite[0]]} au {JOURS[suite[-1]]}")
        else:
            for numero in suite:
                morceaux.append("le " + JOURS[numero])
    if len(morceaux) == 1:
        return morceaux[0]
    return ", ".join(morceaux[:-1]) + " et " + morceaux[-1]


def horaire(reglages):
    """L'horaire de la tâche planifiée : une ligne cron à l'heure de Paris, et sa traduction."""
    heure, minute = lire_valeur(reglages, "envoi.heure").split(":")
    depart = max(0, int(heure) * 60 + int(minute) - MINUTES_DE_PREPARATION)
    jours = jours_de_reveil(reglages)
    numeros = []
    for numero in jours:
        numeros.append(str((numero + 1) % 7))  # cron compte à partir de dimanche
    colonne = ",".join(numeros)
    if jours == [0, 1, 2, 3, 4, 5, 6]:
        colonne = "*"
    elif jours == [0, 1, 2, 3, 4]:
        colonne = "1-5"
    return {
        "cron": f"{depart % 60} {depart // 60} * * {colonne}",
        "fuseau": "Europe/Paris",
        "depart": f"{jours_en_clair(jours)}, à {depart // 60} h {depart % 60:02d}",  # quand la tâche doit démarrer
        "en_clair": f"{jours_en_clair(jours)}, vers {int(heure)} h {minute}",
    }
