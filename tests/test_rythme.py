"""Les jours d'envoi, le bilan, la pause et l'horaire de la tâche planifiée."""

from datetime import date

import pytest

from moteur.journal import journal_vide
from moteur.reglages import completer
from moteur.rythme import edition_prevue, en_pause, horaire, moment_de_la_journee, raison_de_silence

MERCREDI = date(2026, 12, 23)
JEUDI = date(2026, 12, 24)
NOEL = date(2026, 12, 25)  # un vendredi
SAMEDI = date(2026, 12, 26)
DIMANCHE = date(2026, 12, 27)


def reglages(**envoi):
    return completer({"envoi": envoi, "pea": {"a_un_pea": True}})


@pytest.mark.parametrize("envoi,attendu", [
    ({}, ["quotidienne", "quotidienne", None, None]),
    ({"jours": "bourse"}, ["quotidienne", None, None, None]),
    ({"jours": "tous"}, ["quotidienne", "quotidienne", "quotidienne", "quotidienne"]),
    ({"jours": "choisis", "jours_choisis": ["samedi"]}, [None, None, "quotidienne", None]),
    ({"bilan": "samedi"}, ["quotidienne", "quotidienne", "bilan", None]),
    ({"jours": "tous", "bilan": "dimanche"}, ["quotidienne", "quotidienne", "quotidienne", "bilan"]),
    ({"jours": "choisis", "jours_choisis": ["dimanche"], "bilan": "dimanche"}, [None, None, None, "bilan"]),
])
def test_edition_du_jour(envoi, attendu):
    for jour, edition in zip((MERCREDI, NOEL, SAMEDI, DIMANCHE), attendu):
        assert edition_prevue(reglages(**envoi), jour) == edition, jour


def test_pause():
    choix = reglages(reprise="2026-12-25")
    assert en_pause(choix, JEUDI)
    assert not en_pause(choix, NOEL)  # le jour de la reprise, elle repart
    assert not en_pause(reglages(), JEUDI)
    assert "reprise le 25 décembre" in raison_de_silence(choix, journal_vide(), JEUDI)


def test_raison_de_silence():
    journal = journal_vide()
    assert raison_de_silence(reglages(), journal, MERCREDI) is None
    assert "pas de newsletter prévue" in raison_de_silence(reglages(), journal, SAMEDI)
    journal["envois"].append({"date": "2026-12-23", "objet": "Essai", "actualites": []})
    assert "déjà partie" in raison_de_silence(reglages(), journal, MERCREDI)
    assert raison_de_silence(reglages(), journal, JEUDI) is None


@pytest.mark.parametrize("envoi,cron,en_clair", [
    ({}, "57 6 * * 1-5", "du lundi au vendredi, vers 7 h 15"),
    ({"jours": "bourse", "heure": "18:05"}, "47 17 * * 1-5", "du lundi au vendredi, vers 18 h 05"),
    ({"jours": "tous", "heure": "00:05"}, "0 0 * * *", "tous les jours, vers 0 h 05"),
    ({"bilan": "samedi"}, "57 6 * * 1,2,3,4,5,6", "du lundi au samedi, vers 7 h 15"),
    ({"bilan": "dimanche"}, "57 6 * * 1,2,3,4,5,0", "du lundi au vendredi et le dimanche, vers 7 h 15"),
    ({"jours": "choisis", "jours_choisis": ["lundi", "vendredi"]}, "57 6 * * 1,5", "le lundi et le vendredi, vers 7 h 15"),
    ({"jours": "choisis", "jours_choisis": ["mardi"]}, "57 6 * * 2", "le mardi, vers 7 h 15"),
])
def test_horaire_de_la_tache(envoi, cron, en_clair):
    prevu = horaire(reglages(**envoi))
    assert (prevu["cron"], prevu["fuseau"], prevu["en_clair"]) == (cron, "Europe/Paris", en_clair)


@pytest.mark.parametrize("heure,moment", [("07:15", "matin"), ("12:30", "midi"), ("18:00", "soir")])
def test_moment_de_la_journee(heure, moment):
    assert moment_de_la_journee(reglages(heure=heure)) == moment
