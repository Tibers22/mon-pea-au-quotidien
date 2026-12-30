"""Les garde-fous sur le texte écrit par l'IA."""

import copy
from datetime import date

import pytest
from conftest import DOSSIER

from moteur.contenu import age_maximum, nombre_de_mots, verifier_contenu
from moteur.outils import lire_json, simplifier

JOUR = date(2026, 12, 23)
AVEC_PEA = lire_json(DOSSIER / "redaction" / "exemple-contenu-avec-pea.json")
SANS_PEA = lire_json(DOSSIER / "redaction" / "exemple-contenu-sans-pea.json")


def controler(contenu, duree=10, avec_pea=True, deja=()):
    return verifier_contenu(contenu, JOUR, duree, avec_pea, list(deja))


def modifier(champ, valeur, numero=0):
    """L'exemple, avec un champ changé dans une actualité."""
    contenu = copy.deepcopy(AVEC_PEA)
    contenu["actualites"][numero][champ] = valeur
    return contenu


def test_les_exemples_du_depot_sont_acceptes():
    assert controler(AVEC_PEA) == []
    assert controler(SANS_PEA, avec_pea=False) == []
    assert 100 < nombre_de_mots(AVEC_PEA) < 1800


def test_les_exemples_de_bilan_sont_acceptes():
    samedi = date(2026, 12, 26)
    regles = {"bilan": True, "age_max": 8}
    for branche, avec_pea in (("avec", True), ("sans", False)):
        contenu = lire_json(DOSSIER / "redaction" / f"exemple-bilan-{branche}-pea.json")
        # Le bilan peut revenir sur une nouvelle déjà donnée dans la semaine.
        deja = [{"date": "2026-12-23", "titre": contenu["actualites"][0]["titre"], "url": contenu["actualites"][0]["source_url"]}]
        assert verifier_contenu(contenu, samedi, 5, avec_pea, deja, regles) == []
        assert "déjà donnée" in " ".join(verifier_contenu(contenu, samedi, 5, avec_pea, deja))


def test_regles_du_jour():
    """L'âge accepté, les sources refusées, le vouvoiement et les leçons déjà données."""
    vieille = modifier("date", "2026-12-17")
    assert "trop vieux" in " ".join(controler(vieille))
    assert verifier_contenu(vieille, JOUR, 10, True, [], {"age_max": 8}) == []

    problemes = verifier_contenu(AVEC_PEA, JOUR, 10, True, [], {"evitees": ["le journal des taux"]})
    assert problemes == ["actualité 1 : la personne ne veut pas de la source « le journal des taux »."]
    assert "source « example »" in " ".join(verifier_contenu(AVEC_PEA, JOUR, 10, True, [], {"evitees": ["example"]}))  # le site compte aussi

    problemes = " ".join(verifier_contenu(AVEC_PEA, JOUR, 10, True, [], {"vous": True}))
    assert "« tes » : la personne a choisi le vouvoiement" in problemes
    assert verifier_contenu(SANS_PEA, JOUR, 10, False, [], {"vous": True}) == []
    citation = copy.deepcopy(SANS_PEA)
    citation["actualites"][0]["fait"] = "La banque lance « Ta première épargne », un livret pour les moins de 25 ans."
    assert verifier_contenu(citation, JOUR, 10, False, [], {"vous": True}) == []

    lecon = simplifier(AVEC_PEA["mini_lecon"]["titre"])
    assert "mini-leçon" in " ".join(verifier_contenu(AVEC_PEA, JOUR, 10, True, [], {"lecons": [lecon]}))


@pytest.mark.parametrize("derniere,bilan,attendu", [
    (None, False, 4), (date(2026, 12, 22), False, 4), (date(2026, 12, 18), False, 6), (date(2026, 12, 1), False, 8), (None, True, 8),
])
def test_age_accepte(derniere, bilan, attendu):
    assert age_maximum(JOUR, derniere, bilan) == attendu


@pytest.mark.parametrize("champ,valeur,attendu", [
    ("source_url", "", "il manque « source_url »"),
    ("source_url", "http://example.com/a", "https://"),
    ("source_url", "https://example.com/a b", "https://"),
    ("source_url", "javascript:alert(1)", "https://"),
    ("date", "2026-12-10", "trop vieux"),
    ("date", "2025-12-22", "trop vieux"),
    ("date", "2026-12-24", "futur"),
    ("date", "hier", "AAAA-MM-JJ"),
    ("certitude", "sûr", "certitude"),
    ("fait", "", "il manque « fait »"),
])
def test_actualite_refusee(champ, valeur, attendu):
    problemes = controler(modifier(champ, valeur))
    assert problemes
    assert attendu in " ".join(problemes)


@pytest.mark.parametrize("phrase", [
    "Tu devrais vendre avant jeudi.",
    "Il faut acheter sur ce niveau.",
    "C'est le moment d'acheter.",
    "Je te conseille de renforcer la ligne.",
    "Vends ta ligne sans attendre.",
    "L'objectif de cours passe à 80 euros.",
    "Vous pouvez renforcer.",
])
def test_conseils_refuses(phrase):
    assert "pas de conseil" in " ".join(controler(modifier("lecture", phrase)))


@pytest.mark.parametrize("phrase", [
    "TotalEnergies achète une start-up et vend ses parts dans un parc éolien.",
    "Le groupe veut vendre sa filiale allemande.",
    "La banque centrale doit renforcer ses contrôles.",
    "Les ménages achètent moins de voitures neuves.",
])
def test_phrases_normales_acceptees(phrase):
    assert controler(modifier("lecture", phrase)) == []


def test_citation_trop_longue():
    longue = "« " + "mot " * 15 + "»"
    courte = "« " + "mot " * 14 + "»"
    assert "citation trop longue" in " ".join(controler(modifier("fait", longue)))
    assert controler(modifier("fait", courte)) == []


def test_actualite_deja_donnee():
    premiere = AVEC_PEA["actualites"][0]
    deja = [{"date": "2026-12-22", "titre": "Autre titre", "url": premiere["source_url"]}]
    assert "déjà donnée" in " ".join(controler(AVEC_PEA, deja=deja))
    suite = modifier("suite_de", "2026-12-22")
    assert controler(suite, deja=deja) == []
    # Le même titre avec un autre lien est aussi une répétition.
    deja = [{"date": "2026-12-22", "titre": premiere["titre"].upper(), "url": "https://example.com/autre"}]
    assert "déjà donnée" in " ".join(controler(AVEC_PEA, deja=deja))


def test_deux_actualites_ne_partagent_pas_la_meme_page():
    """Trouvé en écrivant une vraie édition : le programme répondait « déjà donnée », ce qui était faux."""
    contenu = copy.deepcopy(AVEC_PEA)
    contenu["actualites"][2]["source_url"] = contenu["actualites"][0]["source_url"]
    problemes = " ".join(controler(contenu))
    assert "actualité 3 : même page que l'actualité 1" in problemes
    assert "déjà donnée" not in problemes


def test_trop_long_ou_trop_d_actualites():
    assert "actualités : 4 au plus" in " ".join(controler(AVEC_PEA, duree=5))
    bavard = modifier("fait", "mot " * 1900)
    assert "de trop pour 10 minutes" in " ".join(controler(bavard))


def test_pas_de_pour_ton_pea_sans_pea():
    assert "qu'avec un PEA suivi" in " ".join(controler(AVEC_PEA, avec_pea=False))


def test_agenda_sans_source():
    contenu = copy.deepcopy(AVEC_PEA)
    contenu["agenda"][0]["source_url"] = ""
    assert "il manque la source" in " ".join(controler(contenu))


def test_essentiel_obligatoire():
    contenu = copy.deepcopy(AVEC_PEA)
    contenu["essentiel"] = []
    assert "essentiel" in " ".join(controler(contenu))
