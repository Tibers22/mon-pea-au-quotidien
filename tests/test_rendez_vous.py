"""Les rendez-vous connus d'avance : la bonne heure à Paris, au bon moment, sans doublon."""

from datetime import date, datetime

import pytest

from moteur.calendrier import PARIS, raison_fermeture
from moteur.contenu import adresse_correcte
from moteur.outils import lire_json
from moteur.reglages import completer
from moteur.rendez_vous import CHEMIN_RENDEZ_VOUS, completer_agenda, rendez_vous_connus


def connus(instant, bilan=False, **envoi):
    """Les rendez-vous vus depuis un instant : [(quand, quoi)], avec des espaces ordinaires."""
    moment = datetime.fromisoformat(instant).replace(tzinfo=PARIS)
    resultat = []
    for rendez_vous in rendez_vous_connus(completer({"envoi": envoi}), moment, bilan):
        resultat.append((rendez_vous["quand"].replace("\u00a0", " "), rendez_vous["quoi"].replace("\u00a0", " ")))
    return resultat


def test_les_dates_sont_plausibles():
    for fiche in lire_json(CHEMIN_RENDEZ_VOUS)["rendez_vous"]:
        assert adresse_correcte(fiche["source_url"])
        assert fiche["dates"] == sorted(set(fiche["dates"]))
        for texte in fiche["dates"]:
            jour = date.fromisoformat(texte)
            assert jour.weekday() in (2, 3), texte  # la Fed décide un mercredi, la BCE un jeudi
            assert raison_fermeture(jour) is None


@pytest.mark.parametrize("instant,attendu", [
    ("2027-02-04T07:15", [("14 h 15", "BCE : décision sur les taux de la zone euro")]),
    ("2027-02-04T18:45", []),  # l'édition du soir n'annonce pas ce qui est déjà passé
    ("2027-02-03T18:45", [("jeudi 4", "BCE : décision sur les taux de la zone euro, à 14 h 15")]),
    ("2027-04-28T07:15", [("20 h 00", "Fed : décision sur les taux américains")]),
    ("2027-03-17T07:15", [("19 h 00", "Fed : décision sur les taux américains")]),  # l'heure d'été a commencé là-bas, pas ici
    ("2027-02-10T07:15", []),
])
def test_heures_a_paris(instant, attendu):
    assert connus(instant) == attendu


def test_jours_de_fermeture():
    veille = ("vendredi 26", "Bourse de Paris fermée : c'est le Vendredi saint")
    paques = ("lundi 29", "Bourse de Paris fermée : c'est le lundi de Pâques")
    assert connus("2027-03-25T07:15") == [veille]
    assert connus("2027-03-26T07:15") == [paques]
    assert connus("2027-03-25T07:15", jours="bourse") == [veille, paques]  # pas de newsletter avant le mardi
    assert connus("2026-12-30T07:15") == [("jeudi 31", "Séance courte : la Bourse de Paris ferme à 14 h 05")]


def test_une_newsletter_par_semaine_couvre_toute_la_semaine():
    attendu = [("jeudi 4", "BCE : décision sur les taux de la zone euro, à 14 h 15")]
    assert connus("2027-02-01T07:15", jours="choisis", jours_choisis=["lundi"]) == attendu
    assert connus("2027-01-30T07:15", bilan=True) == attendu


def test_l_agenda_est_range():
    contenu = {"agenda": [
        {"quand": "15 h 30", "quoi": "Emploi américain", "source_url": "https://example.com/a"},
        {"quand": "8 h 45", "quoi": "Inflation en France", "source_url": "https://example.com/b"},
        {"quand": "après la clôture", "quoi": "Résultats", "source_url": "https://example.com/c"},
        {"quand": "vendredi 5", "quoi": "Comptes nationaux", "source_url": "https://example.com/d"},
        {"quand": "avant l'ouverture", "quoi": "Ventes d'une ligne", "source_url": "https://example.com/f"},
    ]}
    bce = {"quand": "14\u00a0h\u00a015", "quoi": "BCE", "source_url": "https://example.com/e"}
    completer_agenda(contenu, [bce], date(2027, 2, 4))
    noms = []
    for rendez_vous in contenu["agenda"]:
        noms.append(rendez_vous["quoi"])
    assert noms == ["Ventes d'une ligne", "Inflation en France", "BCE", "Emploi américain", "Résultats", "Comptes nationaux"]
    vide = {}
    completer_agenda(vide, [], date(2027, 2, 4))
    assert vide == {}
