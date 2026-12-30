"""Le tableau de bord (JavaScript) et le moteur (Python) doivent toujours être d'accord."""

import json
import random
import shutil
import subprocess
from datetime import date, timedelta

import pytest
from conftest import DOSSIER

from moteur.briques import agrandir
from moteur.calendrier import raison_fermeture
from moteur.outils import ErreurClaire, simplifier
from moteur.portefeuille import decoder, lire_nombre, lire_portefeuille_octets
from moteur.reglages import completer
from moteur.rythme import edition_prevue, horaire
from moteur.styles import COULEURS, FONDS, MOUVEMENTS, TAILLES, creer_couleurs, rendre_lisible

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node n'est pas installé")

NOMBRES = [
    "1 234,56 €", "1\u202f234,56", "1.234,56", "1,234.56", "1'234.50", "12,5", "12.5", ".5", "5.", "1.234.567",
    "1,234,567", "+821,28", "-3,2 %", "−7,27", "– 4", "(12,00)", "", "n/d", "abc", "12/03/2026", "FR0000120271",
    "1 2 3", "10 EUR", "10 euros", "$ 12.40", "1e5", "0", "00012", ",", "-", "٣",
]
SIMPLES = ["Qté", "Prix de revient unitaire (€)", "Code ISIN", "+/- value", "  L'Oréal  ", "SOCIÉTÉ GÉNÉRALE", "Œuvre", ""]
TEXTES = [
    "Nom;Quantité;PRU\nTotalEnergies;40;55,30\nAirbus;;180\n",
    "Nom;ISIN;Quantité;PRU\nTotal;FR0000120271;10;50\nTotal;FR0000120271;30;60\nTotal;;40;\n",
    "PRU;Quantité;Libellé;Code ISIN\n55,30;40;TOTALENERGIES;FR0000120271\n",
    'Nom,Quantité,PRU\n"Air Liquide, SA",15,"170,10"\n',
    "Valeur\tCode ISIN\tQté\tValeur\nTOTALENERGIES\tFR0000120271\t40\t3161,20\nLiquidités\t\t\t250,40\n",
    "Air Liquide ; 15\nTotalEnergies ; 40 ; 55,30\n",
    "Libellé (ISIN);Nombre de titres;Cours\nAIR LIQUIDE (FR0000120073);15;184,88\n",
    "bonjour",
]


def lancer_node(script, demande):
    """Donne une demande à un script de ce dossier et renvoie sa réponse."""
    commande = ["node", str(DOSSIER / "tests" / script)]
    resultat = subprocess.run(commande, input=json.dumps(demande), capture_output=True, text=True, timeout=60, check=True)
    return json.loads(resultat.stdout)


def demander(nombres, simples, textes):
    """Fait lire les mêmes textes au lecteur JavaScript."""
    return lancer_node("lire_en_js.js", {"nombres": nombres, "simples": simples, "textes": textes})


def comparer(en_python, en_js):
    """Compare deux portefeuilles, champ par champ."""
    assert len(en_python["lignes"]) == len(en_js["lignes"])
    for ligne, jumelle in zip(en_python["lignes"], en_js["lignes"]):
        for champ in ("nom", "isin", "code", "quantite", "pru"):
            assert ligne[champ] == jumelle[champ], (champ, ligne, jumelle)
    assert en_python["especes"] == en_js["especes"]
    assert en_python["colonnes"] == en_js["colonnes"]
    assert en_python["a_completer"] == en_js["a_completer"]
    assert en_python["ignorees"] == en_js["ignorees"]
    assert en_python["avertissements"] == en_js["avertissements"]


def test_memes_nombres_et_memes_intitules():
    hasard = random.Random(7)
    nombres = list(NOMBRES)
    for _ in range(400):
        texte = ""
        for _ in range(hasard.randint(1, 9)):
            texte += hasard.choice("0123456789,. -+'()€%")
        nombres.append(texte)
    en_js = demander(nombres, SIMPLES, [])
    for texte, jumeau in zip(nombres, en_js["nombres"]):
        assert lire_nombre(texte) == jumeau, repr(texte)
    for texte, jumeau in zip(SIMPLES, en_js["simples"]):
        assert simplifier(texte) == jumeau, repr(texte)


def test_memes_portefeuilles():
    textes = list(TEXTES)
    for nom in ("portefeuille-1-csv-anglais.csv", "portefeuille-2-banque.txt", "portefeuille-6-a-la-main.txt"):
        textes.append(decoder((DOSSIER / "exemples" / nom).read_bytes()))
    en_js = demander([], [], textes)
    for texte, jumeau in zip(textes, en_js["portefeuilles"]):
        try:
            en_python = lire_portefeuille_octets(texte.encode("utf-8"))
        except ErreurClaire:
            assert "erreur" in jumeau, repr(texte[:60])
            continue
        assert "erreur" not in jumeau, (repr(texte[:60]), jumeau)
        comparer(en_python, jumeau)


ENVOIS = [
    {}, {"jours": "bourse"}, {"jours": "tous"}, {"bilan": "samedi"}, {"bilan": "dimanche", "heure": "18:30"},
    {"jours": "tous", "bilan": "samedi", "heure": "00:05"}, {"jours": "choisis", "jours_choisis": ["mardi"]},
    {"jours": "choisis", "jours_choisis": ["lundi", "mardi", "mercredi", "vendredi"], "bilan": "dimanche"},
    {"jours": "choisis", "jours_choisis": ["samedi"], "bilan": "samedi"},
]


def demander_apercu(**demande):
    """Interroge les jumeaux JavaScript de l'aperçu."""
    complete = {"couleurs": [], "lisibles": [], "pages": [], "jours": [], "envois": [], "reference": {"fonds": FONDS, "mouvements": {}}}
    for (paire, fond), couleurs in MOUVEMENTS.items():
        complete["reference"]["mouvements"][f"{paire}_{fond}"] = couleurs
    complete.update(demande)
    return lancer_node("apercu_en_js.js", complete)


def test_memes_couleurs():
    hasard = random.Random(3)
    principales = list(COULEURS.values()) + ["#000000", "#FFFFFF", "#7F7F7F", "#FF0000", "#00FF00", "#0000FF"]
    for _ in range(150):
        principales.append(f"#{hasard.randrange(256 ** 3):06X}")
    demandes = []
    for principale in principales:
        for fond in FONDS:
            for paire in ("vert_rouge", "bleu_orange"):
                demandes.append([principale, fond, paire])
    reponse = demander_apercu(couleurs=demandes, lisibles=principales)
    for (principale, fond, paire), en_js in zip(demandes, reponse["couleurs"]):
        assert creer_couleurs(principale, fond, paire) == en_js, (principale, fond, paire)
    for principale, en_js in zip(principales, reponse["lisibles"]):
        assert rendre_lisible(principale) == en_js


def test_memes_tailles_de_texte():
    page = ""
    for taille in range(9, 45):
        page += f'<p style="font-size:{taille}px;height:{taille}px">'
    pages = []
    for facteur in TAILLES.values():
        pages.append([page, facteur])
    for (_, facteur), en_js in zip(pages, demander_apercu(pages=pages)["pages"]):
        assert agrandir(page, facteur) == en_js


def test_memes_jours_d_envoi():
    """Chaque jour de 2026 à 2029, avec neuf rythmes différents."""
    jours = []
    for numero in range(4 * 365 + 1):
        jours.append(date(2026, 1, 1) + timedelta(days=numero))
    dates = []
    for jour in jours:
        dates.append(jour.isoformat())
    reglages = []
    envois = []
    for envoi in ENVOIS:
        complets = completer({"envoi": envoi})
        reglages.append(complets)
        envois.append(complets["envoi"])
    reponse = demander_apercu(jours=dates, envois=envois)
    for jour, ouverte in zip(jours, reponse["ouvertures"]):
        assert (raison_fermeture(jour) is None) == ouverte, jour
    for complets, en_js in zip(reglages, reponse["envois"]):
        for jour, edition in zip(jours, en_js["editions"]):
            assert edition_prevue(complets, jour) == edition, (complets["envoi"], jour)
        prevu = horaire(complets)
        assert prevu["cron"] == en_js["cron"]
        assert prevu["en_clair"].startswith(en_js["en_clair"] + ", vers")
