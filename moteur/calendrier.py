"""Les jours et heures de Bourse à Paris, calculés sans connexion.

Règle d'Euronext : fermeture le 1er janvier, le Vendredi saint, le lundi de
Pâques, le 1er mai, les 25 et 26 décembre ; clôture à 14 h 05 les 24 et 31
décembre. Un jour férié qui tombe un week-end n'est pas reporté.
"""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

PARIS = ZoneInfo("Europe/Paris")
OUVERTURE = time(9, 0)
CLOTURE = time(17, 30)
CLOTURE_ANTICIPEE = time(14, 5)


def maintenant():
    """L'heure qu'il est à Paris."""
    return datetime.now(PARIS)


def paques(annee):
    """Date du dimanche de Pâques (algorithme de Butcher)."""
    a = annee % 19
    b = annee // 100
    c = annee % 100
    d = b // 4
    e = b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i = c // 4
    k = c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    mois = (h + m - 7 * n + 114) // 31
    jour = (h + m - 7 * n + 114) % 31 + 1
    return date(annee, mois, jour)


def jours_fermes(annee):
    """Dictionnaire {date: nom} des jours de fermeture de l'année."""
    dimanche = paques(annee)
    return {
        date(annee, 1, 1): "le jour de l'An",
        dimanche - timedelta(days=2): "le Vendredi saint",
        dimanche + timedelta(days=1): "le lundi de Pâques",
        date(annee, 5, 1): "le 1er mai",
        date(annee, 12, 25): "Noël",
        date(annee, 12, 26): "le lendemain de Noël",
    }


def raison_fermeture(jour):
    """Pourquoi la Bourse de Paris est fermée ce jour-là, ou None si elle est ouverte."""
    feries = jours_fermes(jour.year)
    if jour in feries:
        return feries[jour]
    if jour.weekday() >= 5:
        return "le week-end"
    return None


def heure_de_cloture(jour):
    """17 h 30, ou 14 h 05 les veilles de Noël et du jour de l'An."""
    if jour.month == 12 and jour.day in (24, 31):
        return CLOTURE_ANTICIPEE
    return CLOTURE


def seance_courte(jour):
    """Vrai les veilles de Noël et du jour de l'An, quand la Bourse ferme à 14 h 05."""
    return raison_fermeture(jour) is None and heure_de_cloture(jour) == CLOTURE_ANTICIPEE


def seance_ouverte(moment):
    """Vrai si la Bourse de Paris cote à cet instant."""
    if raison_fermeture(moment.date()) is not None:
        return False
    return OUVERTURE <= moment.time() <= heure_de_cloture(moment.date())


def derniere_seance(jour):
    """Le dernier jour de Bourse avant ce jour (sans le compter)."""
    precedent = jour - timedelta(days=1)
    while raison_fermeture(precedent) is not None:
        precedent = precedent - timedelta(days=1)
    return precedent
