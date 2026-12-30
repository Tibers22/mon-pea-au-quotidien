"""Les mini-leçons toutes prêtes : bien écrites, et jamais deux fois la même de suite."""

import re
from datetime import date, timedelta

import pytest

from moteur.contenu import TUTOIEMENT, verifier_citations, verifier_conseils
from moteur.journal import alleger, journal_vide
from moteur.lecons import CHEMIN_LECONS, lecon_du_jour, lecons_recentes
from moteur.outils import compter_mots, lire_json, simplifier

LECONS = lire_json(CHEMIN_LECONS)["lecons"]


def test_les_lecons_sont_bien_ecrites():
    titres = []
    for lecon in LECONS:
        assert lecon["pour"] in ("tous", "avec_pea")
        assert 5 <= len(lecon["titre"]) <= 70
        assert 35 <= compter_mots(lecon["texte"]) <= 65, lecon["titre"]
        for texte in (lecon["titre"], lecon["texte"]):
            assert not re.search(TUTOIEMENT + r"|\b(ton|ta|vous|votre|vos)\b", texte, flags=re.IGNORECASE), texte
            assert verifier_conseils(texte) == []
            assert verifier_citations(texte) == []
            assert "—" not in texte and "!" not in texte
        titres.append(simplifier(lecon["titre"]))
    assert len(set(titres)) == len(titres)


@pytest.mark.parametrize("avec_pea", [True, False])
def test_chaque_lecon_passe_avant_qu_une_autre_revienne(avec_pea):
    possibles = []
    for lecon in LECONS:
        if avec_pea or lecon["pour"] == "tous":
            possibles.append(lecon["titre"])
    journal = journal_vide()
    jour = date(2027, 1, 4)
    donnees = []
    for _ in range(3 * len(possibles)):
        titre = lecon_du_jour(journal, avec_pea)["titre"]
        assert titre not in lecons_recentes(journal)  # sinon le contrôle refuserait la leçon proposée par le brief
        donnees.append(titre)
        journal["lecons"].append({"date": jour.isoformat(), "titre": titre})
        alleger(journal)
        jour += timedelta(days=1)
    assert donnees[:len(possibles)] == possibles
    assert donnees[len(possibles):2 * len(possibles)] == possibles


def test_une_lecon_ecrite_par_l_ia_compte_aussi():
    journal = journal_vide()
    premiere = LECONS[0]["titre"]
    journal["lecons"].append({"date": "2027-01-04", "titre": premiere.upper()})
    assert lecon_du_jour(journal, True)["titre"] == LECONS[1]["titre"]
