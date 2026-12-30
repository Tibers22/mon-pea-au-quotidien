"""Un achat ou une vente racontés en une phrase : les calculs doivent être justes, et les doutes levés avant."""

import copy
import json
import random
import shutil
import subprocess
from datetime import date

import pytest
from conftest import DOSSIER

from moteur.operations import (
    CHAMPS, OPERATIONS_MAX, ajuster_les_reperes, appliquer, doute_sur_le_plafond, noter_un_prix, ouvrir_le_pea, suivre_un_retour,
)
from moteur.outils import ErreurClaire
from moteur.portefeuille import niveau_de_suivi, pea_vide, verifier_lignes

JOUR = date(2026, 12, 24)
E = "\u00a0"  # l'espace insécable des nombres et des prix


def portefeuille(**changements):
    """Quatre lignes, dont un fonds sans cotation, et 2 000 € d'espèces."""
    document = {
        "lignes": [
            {"nom": "Air Liquide", "quantite": 10, "pru": 160},
            {"nom": "BNP Paribas Easy S&P 500", "code": "EPA:ESE", "quantite": 20, "pru": 25},
            {"nom": "TotalEnergies", "quantite": 12, "pru": 50},
            {"nom": "Fonds Avenir", "quantite": 3.5, "pru": 100, "cours_fichier": 110},
        ],
        "especes": 2000, "lu_le": "2026-12-10", "date_maj": "2026-12-10",
    }
    document.update(changements)
    return verifier_lignes(document)


def faire(depart=None, cours=None, confirme=False, **brute):
    return appliquer(depart or portefeuille(), brute, JOUR, cours, confirme)


def ligne_de(resultat, nom):
    for ligne in resultat[0]["lignes"]:
        if ligne["nom"] == nom:
            return ligne
    return None


# --------------------------------------------------------------- les calculs

def test_un_achat_refait_la_moyenne_frais_compris():
    depart = portefeuille()
    resultat = faire(depart, genre="achat", nom="Air Liquide", quantite="5", prix="172,40", frais="2")
    assert ligne_de(resultat, "Air Liquide")["quantite"] == 15
    assert ligne_de(resultat, "Air Liquide")["pru"] == 164.2667  # (10 × 160 + 5 × 172,40 + 2) / 15
    assert resultat[0]["especes"] == 1136
    assert resultat[2] == f"achat de 5 titres Air Liquide à 172,40{E}€, soit 15 titres en tout au prix moyen de 164,27{E}€"
    assert resultat[0]["date_maj"] == "2026-12-24" and resultat[0]["changements"] == [resultat[2]]
    assert depart["lignes"][0]["quantite"] == 10  # l'original ne bouge pas : on peut toujours revenir en arrière


def test_une_valeur_nouvelle_recoit_son_code():
    resultat = faire(genre="achat", nom="safran", quantite=3, prix=210)
    ligne = resultat[0]["lignes"][-1]
    assert (ligne["code"], ligne["quantite"], ligne["pru"]) == ("EPA:SAF", 3, 210)
    assert resultat[2].endswith("nouvelle ligne")


def test_une_vente_garde_le_prix_moyen_et_calcule_la_plus_value():
    resultat = faire(genre="vente", nom="total", quantite=5, prix=56, frais=1)
    assert (ligne_de(resultat, "TotalEnergies")["quantite"], ligne_de(resultat, "TotalEnergies")["pru"]) == (7, 50)
    assert resultat[1]["gain"] == 29  # 5 × (56 − 50) − 1
    assert resultat[0]["especes"] == 2279
    tout = faire(genre="vente", nom="TotalEnergies", quantite="toutes", prix=56)
    assert ligne_de(tout, "TotalEnergies") is None
    assert tout[2] == f"vente de 12 titres TotalEnergies à 56{E}€, il n'en reste plus"


def test_sans_prix_de_vente_les_especes_ne_sont_plus_connues():
    assert faire(genre="vente", nom="total", quantite=5)[0]["especes"] is None


def test_l_argent_qui_entre_et_qui_sort():
    assert faire(genre="versement", montant="1 000 €")[0]["especes"] == 3000
    assert faire(genre="retrait", montant=500)[0]["especes"] == 1500
    assert faire(genre="retrait", montant=2500)[0]["especes"] is None  # le montant noté était périmé
    assert faire(genre="dividende", nom="total", montant=9.4)[0]["especes"] == 2009.4
    assert faire(portefeuille(especes=None), genre="versement", montant=1000)[0]["especes"] is None  # toujours inconnu


@pytest.mark.parametrize("genre,valeurs,quantite,pru,facteur", [
    ("division", {"facteur": 2}, 20, 80, 2),
    ("division", {"facteur": 0.1}, 1, 1600, 0.1),
    ("gratuites", {"quantite": 1}, 11, 145.4545, 1.1),
])
def test_plus_de_titres_mais_la_meme_valeur(genre, valeurs, quantite, pru, facteur):
    resultat = faire(genre=genre, nom="Air Liquide", **valeurs)
    ligne = ligne_de(resultat, "Air Liquide")
    assert (ligne["quantite"], ligne["pru"]) == (quantite, pru)
    assert resultat[0]["divisions"] == [{"code": "EPA:AI", "facteur": facteur, "date": "2026-12-24"}]
    assert resultat[0]["especes"] == 2000


def test_une_correction_remplace_le_chiffre_mal_lu():
    resultat = faire(genre="correction", nom="Air Liquide", quantite=12, prix=165)
    assert (ligne_de(resultat, "Air Liquide")["quantite"], ligne_de(resultat, "Air Liquide")["pru"]) == (12, 165)
    assert resultat[0]["especes"] == 2000  # rien n'a été acheté
    assert ligne_de(faire(genre="correction", nom="Fonds Avenir", code="epa:fav"), "Fonds Avenir")["code"] == "EPA:FAV"
    assert ligne_de(faire(genre="correction", nom="Fonds Avenir", quantite=0), "Fonds Avenir") is None


# ----------------------------------------------- de quelle ligne parle-t-on ?

@pytest.mark.parametrize("dit,trouve", [
    ("total", "TotalEnergies"), ("AI", "Air Liquide"), ("FR0000120073", "Air Liquide"), ("ese", "BNP Paribas Easy S&P 500"),
    ("TotalEnergies SE", "TotalEnergies"), ("avenir", "Fonds Avenir"),
])
def test_noms_raccourcis(dit, trouve):
    assert faire(genre="vente", nom=dit, quantite=1, prix=50)[1]["nom"] == trouve


def test_l_action_n_est_pas_l_etf_qui_porte_le_meme_nom():
    resultat = faire(genre="achat", nom="BNP Paribas", quantite=2, prix=70)
    assert resultat[1]["code"] == "EPA:BNP" and len(resultat[0]["lignes"]) == 5


def test_deux_lignes_possibles():
    depart = portefeuille(lignes=[{"nom": "Fonds Avenir A", "quantite": 1}, {"nom": "Fonds Avenir B", "quantite": 1}])
    with pytest.raises(ErreurClaire, match="plusieurs lignes : Fonds Avenir A, Fonds Avenir B"):
        faire(depart, genre="vente", nom="avenir", quantite=1)


# ------------------------------------------------------------- ce qui paraît étrange

@pytest.mark.parametrize("brute,cours,attendu", [
    ({"genre": "achat", "nom": "Air Liquide", "quantite": 5, "prix": 862}, 172, "le prix d'un seul titre"),
    ({"genre": "achat", "nom": "Air Liquide", "quantite": 5, "prix": 17.2}, 172, "virgule mal placée"),
    ({"genre": "vente", "nom": "total", "quantite": 5, "prix": 560}, 56, "virgule mal placée"),
    ({"genre": "dividende", "nom": "total", "montant": 940}, 55, "c'est beaucoup"),
    ({"genre": "achat", "nom": "Air Liquide SA", "quantite": 2, "prix": 170}, None, "reprends son nom exact"),
    ({"genre": "achat", "nom": "Air Liquide", "quantite": 2, "prix": 171, "date": "2026-12-01"}, 172, "peut-être déjà comptée"),
])
def test_un_doute_n_enregistre_rien(brute, cours, attendu):
    depart = portefeuille()
    nouveau, _, phrase, doute = appliquer(depart, brute, JOUR, cours)
    assert attendu in doute and phrase == "" and nouveau is depart
    confirme = appliquer(depart, brute, JOUR, cours, confirme=True)
    assert confirme[3] == "" and confirme[2] != ""  # la personne a le dernier mot


def test_une_operation_racontee_deux_fois():
    premier = faire(genre="versement", montant=1000)[0]
    assert "déjà notée" in faire(premier, genre="versement", montant=1000)[3]
    assert faire(premier, genre="versement", montant=1000, confirme=True)[0]["especes"] == 4000
    assert faire(premier, genre="versement", montant=1200)[3] == ""


def test_premier_achat_d_un_pea_tout_neuf():
    """Une seule ligne connue n'est pas un PEA complet : on demande d'abord s'il y en a d'autres."""
    assert "premier achat" in faire(verifier_lignes({}), genre="achat", nom="Safran", quantite=1, prix=200)[3]
    neuf = faire(verifier_lignes({}), genre="achat", nom="Safran", quantite=1, prix=200, confirme=True)[0]
    assert niveau_de_suivi(neuf) == "complet"


def test_un_pea_qu_on_sait_vide_ne_demande_rien():
    """Son premier versement est noté, ou tout vient d'être vendu : le prochain achat n'a rien à confirmer."""
    ouvert, operation, _, _ = faire(verifier_lignes({}), genre="versement", montant=5000)
    assert not pea_vide(ouvert)  # un versement tout seul ne dit pas que le PEA est neuf
    assert "premier achat" in faire(ouvert, genre="achat", nom="Safran", quantite=1, prix=200)[3]
    ouvrir_le_pea(ouvert, operation)
    assert pea_vide(ouvert)
    garni, _, phrase, doute = faire(ouvert, genre="achat", nom="Safran", quantite=1, prix=200)
    assert doute == "" and "Safran" in phrase
    vendu = faire(garni, genre="vente", nom="Safran", quantite="tout", prix=210)[0]
    assert pea_vide(vendu) and faire(vendu, genre="achat", nom="LVMH", quantite=1, prix=600)[3] == ""
    # Des lignes manquaient encore : vendre la dernière connue ne rend pas le PEA vide.
    partiel = faire(portefeuille(lignes=[{"nom": "Safran", "code": "EPA:SAF", "quantite": 1}], manque=["des lignes pour environ 900 €"]),
                    genre="vente", nom="Safran", quantite="tout", prix=210)[0]
    assert not pea_vide(partiel)


def test_un_pea_pas_suivi_ne_le_redevient_pas_par_surprise():
    depart = portefeuille(suivi="aucun")
    with pytest.raises(ErreurClaire, match="donner toutes ses lignes"):
        faire(depart, genre="achat", nom="Safran", quantite=1, prix=200)
    assert faire(depart, genre="versement", montant=1000)[0]["suivi"] == "aucun"


@pytest.mark.parametrize("brute,attendu", [
    ({"genre": "emprunt"}, "n'est pas une opération connue"),
    ({"genre": "achat", "nom": "Air Liquide", "prix": 10}, "Il manque le nombre de titres"),
    ({"genre": "achat", "nom": "Air Liquide", "quantite": -2, "prix": 10}, "plus grand que zéro"),
    ({"genre": "achat", "nom": "Air Liquide", "quantite": 2, "prix": 10, "frais": -1}, "négatifs"),
    ({"genre": "vente", "nom": "total", "quantite": 50, "prix": 56}, "n'en compte que 12"),
    ({"genre": "vente", "nom": "Peugeot", "quantite": 5}, "n'est pas dans le portefeuille"),
    ({"genre": "versement", "montant": 10, "date": "2026-12-25"}, "dans le futur"),
    ({"genre": "versement", "montant": 10, "date": "hier"}, "AAAA-MM-JJ"),
    ({"genre": "correction", "nom": "Air Liquide"}, "ce qu'il faut corriger"),
])
def test_operation_refusee(brute, attendu):
    with pytest.raises(ErreurClaire, match=attendu):
        appliquer(portefeuille(), brute, JOUR)


# --------------------------------------------------- prix d'un fonds, prix surveillés

def test_le_prix_d_un_fonds_sans_cotation():
    nouveau, nom, doute = noter_un_prix(portefeuille(), "avenir", "112,5", JOUR, "https://example.com/vl")
    ligne = nouveau["lignes"][3]
    assert (nom, doute, ligne["cours_connu"], ligne["cours_connu_le"]) == ("Fonds Avenir", "", 112.5, "2026-12-24")
    assert "Est-ce bien le même fonds" in noter_un_prix(portefeuille(), "avenir", 1125, JOUR)[2]
    with pytest.raises(ErreurClaire, match="cotée en Bourse"):
        noter_un_prix(portefeuille(), "Air Liquide", 170, JOUR)


REPERES = [{"nom": "Air Liquide", "code": "EPA:AI", "sous": 150, "au_dessus": 200, "pourquoi": "le dividende"}, {"nom": "LVMH", "code": "EPA:MC", "sous": 500}]


def test_une_division_change_les_prix_surveilles():
    ajustes = ajuster_les_reperes(REPERES, {"nom": "Air Liquide", "code": "EPA:AI"}, 2)
    assert (ajustes[0]["sous"], ajustes[0]["au_dessus"], ajustes[1]["sous"]) == (75, 100, 500)
    assert REPERES[0]["sous"] == 150


def test_revenir_en_arriere_suit_aussi_les_reglages():
    versement = {"genre": "versement", "montant": 500.0, "date": "2026-12-01"}
    division = {"genre": "division", "nom": "Air Liquide", "code": "EPA:AI", "facteur": 2.0, "date": "2026-12-02"}
    achat = {"genre": "achat", "nom": "Air Liquide", "quantite": 2.0, "prix": 90.0, "date": "2026-12-03"}
    apres_division = ajuster_les_reperes(REPERES, division, 2)
    # Trois opérations annulées d'un coup : le total versé redescend, les prix surveillés remontent.
    assert suivre_un_retour(1500, apres_division, [versement, division, achat], []) == (1000, REPERES)
    # Puis on change d'avis, et on remet la version d'après.
    assert suivre_un_retour(1000, REPERES, [], [versement, division, achat]) == (1500, apres_division)
    # Deux versements identiques sont deux versements.
    assert suivre_un_retour(1000, [], [versement, versement], [versement])[0] == 500
    assert suivre_un_retour(None, [], [versement], []) == (None, [])
    assert suivre_un_retour(200, [], [versement], [])[0] == 0  # jamais en dessous de zéro
    # Une vieille opération oubliée faute de place n'est pas une opération annulée.
    plein = []
    for numero in range(OPERATIONS_MAX):
        plein.append({**achat, "quantite": numero + 1.0})
    assert suivre_un_retour(1000, [], plein, [versement] + plein[:-1])[0] == 1000


def test_un_versement_ne_depasse_pas_le_plafond():
    assert doute_sur_le_plafond(500, None, 150000) == ""  # total inconnu : rien à comparer
    assert doute_sur_le_plafond(500, 149500, 150000) == ""
    doute = doute_sur_le_plafond(1000, 149500, 150000).replace("\u00a0", " ")
    assert "150 500 €" in doute and "plafond de 150 000 €" in doute and "149 500 €" in doute


# ------------------------------------------------------------------- le jumeau

def operation_au_hasard(hasard):
    """Une phrase plausible, ou à côté de la plaque : les deux versions doivent réagir pareil."""
    noms = ["Air Liquide", "air liquide sa", "total", "Totalenergies", "AI", "ese", "BNP Paribas", "Safran", "Fonds Avenir", "avenir", "Fonds", "Inconnue", "", "FR0000120073"]
    nombres = [0, 1, 2, 5, 12, "3", "2,5", "1 000", 0.1, 0.5, 1.1, 2.675, 49.999, 172.4, 17.24, 862, 9.4, "-3", "abc", "tout", None, ""]
    brute = {"genre": hasard.choice(list(CHAMPS) + ["achat", "vente", "emprunt"]), "nom": hasard.choice(noms)}
    for champ in ("quantite", "prix", "montant", "facteur"):
        if hasard.random() < 0.85:
            brute[champ] = hasard.choice(nombres)
    if hasard.random() < 0.3:
        brute["frais"] = hasard.choice([0, 1.99, "2,50", -1])
    if hasard.random() < 0.3:
        brute["date"] = hasard.choice(["2026-12-24", "24/12/2026", "2026-12-01", "2026-12-31", "2026-02-30", "hier"])
    if hasard.random() < 0.1:
        brute["code"] = hasard.choice(["EPA:AI", "epa:xyz"])
    return {"brute": brute, "cours": hasard.choice([None, None, 172, 55.5, 25]), "confirme": hasard.random() < 0.6}


@pytest.mark.skipif(shutil.which("node") is None, reason="node n'est pas installé")
def test_le_tableau_de_bord_calcule_pareil():
    hasard = random.Random(12)
    departs = [
        portefeuille(), portefeuille(especes=None), verifier_lignes({}), portefeuille(suivi="aucun"), portefeuille(lignes=[]),
        portefeuille(lignes=[{"nom": "Air Liquide", "code": "EPA:AI", "quantite": 5}], lu_le=""),
        portefeuille(lignes=[{"nom": "Air Liquide", "code": "EPA:AI"}, {"nom": "Fonds Avenir A", "quantite": 1.25, "pru": 3.3333}, {"nom": "Fonds Avenir B", "quantite": 7}]),
    ]
    suites = []
    for _ in range(600):
        operations = []
        for _ in range(8):
            operations.append(operation_au_hasard(hasard))
        suites.append({"portefeuille": copy.deepcopy(hasard.choice(departs)), "operations": operations})
    demande = {"jour": JOUR.isoformat(), "suites": suites, "reperes": [[REPERES, {"nom": "Air Liquide", "code": "EPA:AI"}, 3]]}
    demande["plafonds"] = [[500, None, 150000], [500, 149500, 150000], [500.01, 149500, 150000], [1250.4, 19000, 20000], [5, 225000, 225000]]
    demande["retours"] = []
    for _ in range(300):
        operations = []
        for _ in range(hasard.randint(0, 6)):
            operations.append(hasard.choice([
                {"genre": "versement", "montant": hasard.choice([100.0, 250.55]), "date": "2026-12-01"},
                {"genre": "division", "nom": "Air Liquide", "code": "EPA:AI", "facteur": hasard.choice([2.0, 0.1, 3.0])},
                {"genre": "gratuites", "nom": "Fonds Avenir", "facteur": 1.1, "quantite": 1.0}, {"genre": "achat", "nom": "Safran", "quantite": 1.0, "prix": 200.0},
            ]))
        coupe = hasard.randint(0, len(operations))
        listes = [operations, operations[:coupe]]
        hasard.shuffle(listes)
        demande["retours"].append([hasard.choice([None, 0, 1000.5]), REPERES, *listes])
    commande = ["node", str(DOSSIER / "tests" / "operer_en_js.js")]
    sortie = subprocess.run(commande, input=json.dumps(demande), capture_output=True, text=True, timeout=60, check=True).stdout
    reponse = json.loads(sortie)
    reussies = 0
    for suite, en_js in zip(suites, reponse["resultats"]):
        actuel = suite["portefeuille"]
        for operation, jumelle in zip(suite["operations"], en_js):
            try:
                nouveau, faite, phrase, doute = appliquer(actuel, operation["brute"], JOUR, operation["cours"], operation["confirme"])
            except ErreurClaire as erreur:
                assert jumelle == {"erreur": str(erreur)}, operation
                continue
            assert (jumelle["phrase"], jumelle["doute"]) == (phrase, doute), operation
            assert jumelle["operation"] == faite, operation
            assert jumelle["portefeuille"] == nouveau, operation
            actuel = nouveau
            if phrase:
                reussies += 1
    assert reussies > 800
    assert reponse["reperes"][0] == ajuster_les_reperes(REPERES, {"nom": "Air Liquide", "code": "EPA:AI"}, 3)
    for essai, jumeau in zip(demande["plafonds"], reponse["plafonds"]):
        assert jumeau == doute_sur_le_plafond(*essai), essai
    for retour, jumeau in zip(demande["retours"], reponse["retours"]):
        versements, reperes = suivre_un_retour(*retour)
        assert jumeau == {"versements": versements, "reperes": reperes}, retour
