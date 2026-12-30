"""Les jours de Bourse, sans connexion."""

from datetime import date, datetime

import pytest

from moteur.calendrier import PARIS, derniere_seance, paques, raison_fermeture, seance_ouverte


@pytest.mark.parametrize("annee,mois,jour", [(2024, 3, 31), (2025, 4, 20), (2026, 4, 5), (2027, 3, 28), (2028, 4, 16)])
def test_paques(annee, mois, jour):
    assert paques(annee) == date(annee, mois, jour)


@pytest.mark.parametrize("jour,ferme", [
    (date(2027, 1, 1), True), (date(2027, 3, 26), True), (date(2027, 3, 29), True), (date(2026, 12, 25), True),
    (date(2026, 5, 1), True), (date(2026, 12, 27), True), (date(2026, 12, 23), False), (date(2026, 12, 24), False),
    (date(2027, 7, 14), False), (date(2026, 11, 11), False),  # la Bourse travaille le 14 juillet et le 11 novembre
])
def test_jours_fermes(jour, ferme):
    assert (raison_fermeture(jour) is not None) == ferme


def test_cloture_avancee_la_veille_de_noel():
    assert seance_ouverte(datetime(2026, 12, 24, 14, 0, tzinfo=PARIS))
    assert not seance_ouverte(datetime(2026, 12, 24, 14, 30, tzinfo=PARIS))
    assert seance_ouverte(datetime(2026, 12, 23, 14, 30, tzinfo=PARIS))


def test_derniere_seance_saute_les_jours_fermes():
    assert derniere_seance(date(2026, 12, 28)) == date(2026, 12, 24)  # Noël un vendredi, puis le week-end
    assert derniere_seance(date(2026, 12, 23)) == date(2026, 12, 22)

