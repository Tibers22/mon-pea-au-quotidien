"""Les mails sur un petit téléphone, dans un vrai navigateur. Demande playwright : sinon ces tests sont sautés."""

import copy
import importlib.util

import pytest
from conftest import DOSSIER
from test_mails import RAPPELS

from moteur.mise_en_page import composer_alerte, composer_newsletter, composer_rappel, composer_test
from moteur.reglages import completer, ecrire_valeur
from moteur.styles import STYLES, TAILLES, creer_theme

playwright = pytest.importorskip("playwright.sync_api")

LARGEUR = 320  # le plus petit téléphone encore en service
ALERTE = {
    "nom": "Compagnie de Saint-Gobain", "code": "EPA:SGO", "variation": -7.31, "cours": 1074.1, "veille": 1179.03,
    "devise": "EUR", "heure": "14 h 05", "effet": -1970.2, "poids": 35.6,
    "fort": True, "franchi": {"cle": "noter_sous", "prix": 1100}, "pourquoi": "la rénovation des logements anciens, et un dividende régulier",
}
RESUME = [("Quelles valeurs veux-tu surveiller en priorité ?", "TotalEnergies, Airbus, Schneider Electric")]


@pytest.fixture(scope="module")
def page():
    with playwright.sync_playwright() as outils:
        chrome = outils.chromium.launch()
        yield chrome.new_page(viewport={"width": LARGEUR, "height": 700})
        chrome.close()


@pytest.fixture(scope="module")
def constructeur():
    """Le script du tableau de bord : on lui emprunte son PEA inventé."""
    description = importlib.util.spec_from_file_location("construire", DOSSIER / "tableau-de-bord" / "construire.py")
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("taille", list(TAILLES))
def test_rien_ne_depasse(page, constructeur, style, taille):
    regle = "j'attends deux jours avant d'agir, et je relis la raison de mon achat"
    reglages = completer({"pea": {"a_un_pea": True, "comparaison": "monde"}, "rubriques": {"plafond": True}, "alertes": {"ma_regle": regle}})
    ecrire_valeur(reglages, "apparence.style", style)
    ecrire_valeur(reglages, "apparence.taille_texte", taille)
    theme = creer_theme(reglages)
    mails = {}
    for edition in ("quotidienne", "bilan"):
        donnees = constructeur.donnees_inventees(True, edition, copy.deepcopy(reglages))
        donnees["pea"]["lignes"][0].update({"nom": "Amundi MSCI World Swap", "cours": 1234.56})
        mails[edition] = composer_newsletter(theme, donnees, constructeur.contenu_d_exemple(True, edition))
    mails["alerte"] = composer_alerte(theme, donnees, [ALERTE])
    assert "tu avais noté" in mails["alerte"] and "la rénovation" in mails["alerte"]
    for nom, rappel in RAPPELS.items():
        donnees["rappel"] = rappel
        mails["rappel " + nom] = composer_rappel(theme, donnees)
    mails["test"] = composer_test(theme, donnees, RESUME)
    for nom, mail in mails.items():
        page.set_content(mail)
        depassement = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert depassement <= 0, f"le mail « {nom} » dépasse de {depassement} px"
