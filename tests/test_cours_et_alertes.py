"""Les cours et les alertes : une fausse alerte est pire qu'une alerte manquée."""

import json
import sys
import types
from datetime import datetime

import pytest
from conftest import DOSSIER

from moteur.alertes import chercher_alertes, objet_alerte, passage_prevu
from moteur.calculs import valoriser
from moteur.calendrier import PARIS
from moteur.cours import (
    INDICES, PLACES_SANS_COURS, SUFFIXES_YAHOO, code_yahoo, creer_cours, dater_les_cours, en_euros, lire_feuille_de_cours, lire_moment,
    lire_yfinance,
)
from moteur.journal import journal_vide
from moteur.outils import ErreurClaire
from moteur.reglages import completer

MOMENT = datetime(2026, 12, 28, 14, 7, tzinfo=PARIS)
VALEURS = [
    {"nom": "CAC 40", "code": "INDEXEURO:PX1", "groupe": "indice"},
    {"nom": "TotalEnergies", "code": "EPA:TTE", "groupe": "portefeuille"},
    {"nom": "Airbus", "code": "EPA:AIR", "groupe": "suivi"},
    {"nom": "Actions du monde", "code": "EPA:CW8", "groupe": "comparaison"},
]


def reglages(**changements):
    """Les réglages d'alerte par défaut (baisse de 5 %), avec quelques changements."""
    return completer({"pea": {"a_un_pea": True}, "alertes": changements})


def cours_de(code, dernier, veille, heure=(13, 50), jour=28):
    moment = datetime(2026, 12, jour, heure[0], heure[1], tzinfo=PARIS)
    return {code: creer_cours("Essai", code, dernier, veille, moment, "EUR", "essai")}


def test_une_action_danoise_comme_google_la_donne_vraiment():
    """Relevé dans une vraie feuille le 24 décembre 2026 : un taux de change n'a ni clôture de la veille, ni heure, ni devise."""
    titres = ["Nom", "Code", "Groupe", "Cours", "Clôture veille", "Variation", "Heure du cours", "Devise"]
    lignes = [
        ["1 DKK en euros", "CURRENCY:DKKEUR", "change", "0,133785", "n/d", "", "n/d", "n/d"],
        ["Novo Nordisk", "CPH:NOVO-B", "portefeuille", "273,95", "273,45", "+0,18%", "23/12/2026 17:00", "DKK"],
        ["Equinor", "OSL:EQNR", "suivi", "n/d", "n/d", "", "n/d", "n/d"],
    ]
    lus = lire_feuille_de_cours(json.dumps({"values": [["Feuille de cours"], [], titres, *lignes]}))
    assert lus["CURRENCY:DKKEUR"]["reserve"] is None
    convertie = en_euros(lus)["CPH:NOVO-B"]
    assert (round(convertie["cours"], 2), convertie["devise"], convertie["reserve"]) == (36.65, "EUR", None)
    assert round(convertie["variation"], 2) == 0.18
    assert lus["OSL:EQNR"]["reserve"] == "cours introuvable" and "OSL" in PLACES_SANS_COURS
    # Le taux est dans la liste des valeurs demandées, mais il ne déclenche jamais d'alerte.
    demandees = [{"nom": "1 DKK en euros", "code": "CURRENCY:DKKEUR", "groupe": "change"}, {"nom": "Novo Nordisk", "code": "CPH:NOVO-B", "groupe": "portefeuille"}]
    assert chercher_alertes(demandees, en_euros(lus), reglages(), journal_vide(), datetime(2026, 12, 23, 17, 5, tzinfo=PARIS)) == []


def test_la_feuille_demande_un_taux_de_change_comme_google_l_accepte():
    from openpyxl import load_workbook

    cellule = load_workbook(DOSSIER / "google-sheets" / "feuille-de-cours.xlsx")["Cours"]["D12"]
    assert 'IF(LEFT($B12,9)="CURRENCY:",GOOGLEFINANCE($B12),GOOGLEFINANCE($B12,"price"))' in cellule.value
    assert cellule.number_format.startswith("[<1]0.000000")  # l'IA lit ce qui est affiché


def test_reponse_du_connecteur_google_et_csv_publie_donnent_la_meme_chose():
    texte_json = (DOSSIER / "exemples" / "cours-google.json").read_text(encoding="utf-8")
    texte_csv = (DOSSIER / "exemples" / "cours.csv").read_text(encoding="utf-8")
    depuis_json = lire_feuille_de_cours(texte_json)
    depuis_csv = lire_feuille_de_cours(texte_csv)
    for code in ("EPA:TTE", "EPA:CW8", "INDEXEURO:PX1"):
        assert depuis_json[code]["cours"] == depuis_csv[code]["cours"]
        assert depuis_json[code]["veille"] == depuis_csv[code]["veille"]
        assert depuis_json[code]["moment"] == depuis_csv[code]["moment"]
        assert depuis_json[code]["reserve"] is None


def test_l_heure_des_indices_americains_est_celle_de_new_york():
    assert lire_moment("23/12/2026 13:47", "INDEXSP:.INX").hour == 19
    assert lire_moment("23/12/2026 13:47", "EPA:TTE").hour == 13
    assert lire_moment("23/12/2026 13:47", "HEL:NOKIA").hour == 12
    assert lire_moment("23/12/2026 13:47", "ELI:EDP").hour == 14


def feuille_du_lundi_28_decembre():
    """Ce que Google affichait vraiment le 25 décembre 2026 : Francfort n'avait pas coté le 24. Et une action allemande."""
    titres = ["Nom", "Code", "Groupe", "Cours", "Clôture veille", "Variation", "Heure du cours", "Devise"]
    lignes = [
        ["CAC 40", "INDEXEURO:PX1", "indice", "8 382,20", "8 355,68", "+0,32%", "24/12/2026 18:05", "n/d"],
        ["DAX", "INDEXDB:DAX", "indice", "26 305,62", "25 939,93", "+1,41%", "23/12/2026 20:00", "n/d"],
        ["S&P 500", "INDEXSP:.INX", "indice", "7 430,93", "7 378,44", "+0,71%", "24/12/2026 13:41", "n/d"],
        ["TotalEnergies", "EPA:TTE", "portefeuille", "80,00", "79,00", "+1,27%", "24/12/2026 14:05", "EUR"],
        ["SAP", "ETR:SAP", "portefeuille", "210,00", "200,00", "+5,00%", "23/12/2026 17:35", "EUR"],
        ["1 DKK en euros", "CURRENCY:DKKEUR", "change", "0,133785", "n/d", "", "n/d", "n/d"],
    ]
    return lire_feuille_de_cours(json.dumps({"values": [titres, *lignes]}))


def test_un_cours_d_un_autre_jour_porte_sa_date():
    dates = dater_les_cours(feuille_du_lundi_28_decembre())
    en_retard = {}
    for code, fiche in dates.items():
        if "du" in fiche:
            en_retard[code] = (fiche["du"], fiche["ancien"])
    assert en_retard == {"INDEXDB:DAX": ("2026-12-23", True), "ETR:SAP": ("2026-12-23", True)}
    # Le mardi de Pâques, c'est l'inverse : New York a coté le lundi, pas Paris.
    mardi = dater_les_cours({
        **cours_de("EPA:TTE", 80, 79),
        "INDEXSP:.INX": {**cours_de("INDEXSP:.INX", 7000, 6900)["INDEXSP:.INX"], "moment": datetime(2026, 12, 29, 22, 5, tzinfo=PARIS)},
    })
    assert (mardi["INDEXSP:.INX"]["du"], mardi["INDEXSP:.INX"]["ancien"]) == ("2026-12-29", False)


def test_un_mouvement_ne_compte_pas_deux_fois():
    """SAP a pris 5 % le 23. La newsletter du 24 l'a dit. Celle du 28 ne doit pas le recompter dans la séance."""
    lignes = []
    for nom, code in (("TotalEnergies", "EPA:TTE"), ("SAP", "ETR:SAP")):
        lignes.append({"nom": nom, "code": code, "isin": "", "quantite": 10.0, "pru": 50.0})
    bilan = valoriser({"lignes": lignes, "especes": None}, dater_les_cours(feuille_du_lundi_28_decembre()))
    assert (round(bilan["total"]), round(bilan["gain_jour"])) == (2900, 10)  # 10 € de TotalEnergies, rien de SAP
    sap = bilan["lignes"][0]
    assert (sap["nom"], sap["variation"], sap["prix_du"], round(sap["gain_pct"])) == ("SAP", None, "2026-12-23", 320)
    assert bilan["au_dernier_prix"] == []  # ce n'est pas un fonds sans cotation


def test_feuille_abimee_expliquee():
    with pytest.raises(ErreurClaire, match="ligne de titres"):
        lire_feuille_de_cours("a,b,c\n1,2,3\n")


def test_baisse_au_dela_du_seuil():
    alertes = chercher_alertes(VALEURS, cours_de("EPA:TTE", 94.0, 100.0), reglages(), journal_vide(), MOMENT)
    assert len(alertes) == 1
    assert round(alertes[0]["variation"], 1) == -6.0


@pytest.mark.parametrize("cours,raison", [
    (cours_de("EPA:TTE", 96.0, 100.0), "baisse plus faible que le seuil"),
    (cours_de("EPA:TTE", 106.0, 100.0), "hausse"),
    (cours_de("INDEXEURO:PX1", 90.0, 100.0), "un indice"),
    (cours_de("EPA:CW8", 90.0, 100.0), "l'ETF de comparaison n'est pas une valeur suivie"),
    (cours_de("EPA:TTE", 50.0, 100.0), "division du titre probable"),
    (cours_de("EPA:TTE", 94.0, 100.0, jour=23), "cours d'un autre jour"),
    (cours_de("EPA:TTE", 94.0, 100.0, heure=(11, 0)), "cours trop vieux"),
    (cours_de("EPA:TTE", None, 100.0), "cours absent"),
    ({}, "aucun cours"),
])
def test_pas_de_fausse_alerte(cours, raison):
    assert chercher_alertes(VALEURS, cours, reglages(), journal_vide(), MOMENT) == [], raison


def test_une_seule_alerte_par_valeur_et_par_jour():
    journal = journal_vide()
    journal["alertes"].append({"date": "2026-12-28", "heure": "11:07", "nom": "TotalEnergies", "code": "EPA:TTE", "variation": -5.4})
    assert chercher_alertes(VALEURS, cours_de("EPA:TTE", 92.0, 100.0), reglages(), journal, MOMENT) == []
    journal["alertes"][0]["date"] = "2026-12-23"
    assert len(chercher_alertes(VALEURS, cours_de("EPA:TTE", 92.0, 100.0), reglages(), journal, MOMENT)) == 1


def test_hausses_seulement_si_on_les_demande():
    monte = cours_de("EPA:TTE", 106.0, 100.0)
    baisse = cours_de("EPA:AIR", 92.0, 100.0)
    alertes = chercher_alertes(VALEURS, {**monte, **baisse}, reglages(sens="deux"), journal_vide(), MOMENT)
    assert [alertes[0]["nom"], alertes[1]["nom"]] == ["Airbus", "TotalEnergies"]  # le plus fort mouvement d'abord
    assert objet_alerte(alertes) == "Alerte : 2 forts mouvements, dont Airbus qui perd 8,0 %"
    seule = chercher_alertes(VALEURS, monte, reglages(sens="deux"), journal_vide(), MOMENT)
    assert objet_alerte(seule) == "Alerte : TotalEnergies gagne 6,0 % (13\u00a0h\u00a050)"


def test_prix_note_franchi_en_seance():
    choix = reglages()
    choix["pea"]["reperes"] = [{"nom": "TotalEnergies", "code": "EPA:TTE", "sous": 99, "au_dessus": 102, "pourquoi": "le dividende"}]
    alertes = chercher_alertes(VALEURS, cours_de("EPA:TTE", 98.5, 100.0), choix, journal_vide(), MOMENT)
    assert objet_alerte(alertes) == "Alerte : TotalEnergies passe sous 99\u00a0€ (13\u00a0h\u00a050)"
    assert alertes[0]["pourquoi"] == "le dividende"
    hausse = chercher_alertes(VALEURS, cours_de("EPA:TTE", 102.5, 100.0), choix, journal_vide(), MOMENT)  # même sans « hausses »
    assert objet_alerte(hausse) == "Alerte : TotalEnergies passe au-dessus de 102\u00a0€ (13\u00a0h\u00a050)"
    assert chercher_alertes(VALEURS, cours_de("EPA:TTE", 98.0, 98.9), choix, journal_vide(), MOMENT) == []  # déjà dessous la veille
    en_couronnes = cours_de("EPA:TTE", 98.5, 100.0)
    en_couronnes["EPA:TTE"]["devise"] = "SEK"
    assert chercher_alertes(VALEURS, en_couronnes, choix, journal_vide(), MOMENT) == []  # le prix noté est en euros


def test_alerte_sur_un_indice():
    choix = reglages(indices=True, sens="deux")
    assert len(chercher_alertes(VALEURS, cours_de("INDEXEURO:PX1", 96.9, 100.0), choix, journal_vide(), MOMENT)) == 1
    assert chercher_alertes(VALEURS, cours_de("INDEXEURO:PX1", 97.2, 100.0), choix, journal_vide(), MOMENT) == []
    assert chercher_alertes(VALEURS, cours_de("INDEXEURO:PX1", 106.0, 100.0), choix, journal_vide(), MOMENT) == []


def test_passages_choisis():
    assert passage_prevu("7 11 * * 1-5", 3)
    assert not passage_prevu("7 16 * * 1-5", 3)
    assert passage_prevu("7 16 * * 1-5", 2)
    assert not passage_prevu("7 11 * * 1-5", 1)
    assert passage_prevu("", 1)  # lancé à la main


def test_codes_yahoo():
    assert code_yahoo("EPA:TTE") == "TTE.PA"
    assert code_yahoo("INDEXEURO:PX1") == "^FCHI"
    assert code_yahoo("LON:HSBA") is None
    for indice in INDICES:
        assert code_yahoo(indice["code"]).startswith("^")
    assert "EPA" in SUFFIXES_YAHOO


class FausseSerie:
    """Le strict nécessaire d'une colonne pandas."""

    def __init__(self, valeurs):
        self.iloc = valeurs

    def __len__(self):
        return len(self.iloc)

    def dropna(self):
        gardees = []
        for valeur in self.iloc:
            if valeur is not None:
                gardees.append(valeur)
        return FausseSerie(gardees)


def test_yahoo_une_valeur_en_panne_n_arrete_pas_les_autres(monkeypatch):
    class FauxTitre:
        def __init__(self, symbole):
            self.symbole = symbole
            self.history_metadata = {"currency": "EUR", "regularMarketTime": 1798043700}  # 23/12/2026 17:35 à Paris

        def history(self, period, interval, auto_adjust):
            if self.symbole == "AIR.PA":
                raise ConnectionError("trop de demandes")
            return {"Close": FausseSerie([78.1, None, 78.83, 79.03])}

    monkeypatch.setitem(sys.modules, "yfinance", types.SimpleNamespace(Ticker=FauxTitre))
    cours = lire_yfinance(VALEURS)
    assert (cours["EPA:TTE"]["cours"], cours["EPA:TTE"]["veille"]) == (79.03, 78.83)
    assert cours["EPA:TTE"]["moment"] == datetime(2026, 12, 23, 17, 35, tzinfo=PARIS)
    assert cours["EPA:TTE"]["reserve"] is None
    assert cours["EPA:AIR"]["reserve"] == "cours introuvable"
