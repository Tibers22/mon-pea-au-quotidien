"""La lecture des fichiers de courtiers."""

import pytest
from conftest import DOSSIER

from moteur.calculs import valoriser
from moteur.outils import ErreurClaire, lire_json
from moteur.portefeuille import isin_valide, lire_nombre, lire_portefeuille, lire_portefeuille_octets, verifier_lignes

EXEMPLES = DOSSIER / "exemples"


@pytest.mark.parametrize("texte,attendu", [
    ("1 234,56 €", 1234.56), ("1\u202f234,56", 1234.56), ("1\u00a0234,56 EUR", 1234.56), ("1.234,56", 1234.56),
    ("1,234.56", 1234.56), ("1'234.50", 1234.5), ("12,5", 12.5), ("12.5", 12.5), ("1.234.567", 1234567.0),
    ("+821,28", 821.28), ("-3,2 %", -3.2), ("−7,27", -7.27), ("(12,00)", -12.0), (40, 40.0), (0.5, 0.5),
    ("", None), ("n/d", None), ("abc", None), ("12/03/2026", None), (None, None), (True, None),
])
def test_nombres(texte, attendu):
    assert lire_nombre(texte) == attendu


def test_cle_de_controle_des_isin():
    assert isin_valide("FR0000120271")
    assert not isin_valide("FR0000120272")  # dernier chiffre faux
    for valeur in lire_json(DOSSIER / "donnees" / "valeurs.json")["valeurs"]:
        assert isin_valide(valeur["isin"]), valeur["nom"]


@pytest.mark.parametrize("nom,nombre", [
    ("portefeuille-1-csv-anglais.csv", 3), ("portefeuille-2-banque.txt", 2), ("portefeuille-3-excel.xlsx", 3),
    ("portefeuille-4-ancien.xls", 2), ("portefeuille-5-html.xls", 2), ("portefeuille-6-a-la-main.txt", 3),
])
def test_formats(nom, nombre):
    portefeuille = lire_portefeuille(EXEMPLES / nom)
    assert len(portefeuille["lignes"]) == nombre
    total = None
    for ligne in portefeuille["lignes"]:
        if ligne["code"] == "EPA:TTE":
            total = ligne
    assert total["nom"] == "TotalEnergies"
    assert total["isin"] == "FR0000120271"
    assert total["quantite"] == 40
    if nom == "portefeuille-4-ancien.xls":
        assert total["pru"] is None  # ce courtier ne donne pas le prix d'achat
    else:
        assert total["pru"] == 55.3


def test_especes_et_total_ne_sont_pas_des_lignes():
    portefeuille = lire_portefeuille(EXEMPLES / "portefeuille-2-banque.txt")
    assert portefeuille["especes"] == 1250.40
    for ligne in portefeuille["lignes"]:
        assert ligne["nom"] not in ("Total", "Liquidités")


def test_deux_achats_de_la_meme_valeur_sont_reunis():
    texte = "Nom;ISIN;Quantité;PRU\nTotal;FR0000120271;10;50\nTotal;FR0000120271;30;60\n"
    portefeuille = lire_portefeuille_octets(texte.encode("utf-8"))
    assert len(portefeuille["lignes"]) == 1
    assert portefeuille["lignes"][0]["quantite"] == 40
    assert portefeuille["lignes"][0]["pru"] == 57.5
    assert "deux fois" in portefeuille["avertissements"][0]


def test_colonnes_dans_un_autre_ordre():
    texte = "PRU;Quantité;Libellé;Code ISIN\n55,30;40;TOTALENERGIES;FR0000120271\n"
    ligne = lire_portefeuille_octets(texte.encode("utf-8"))["lignes"][0]
    assert (ligne["nom"], ligne["quantite"], ligne["pru"]) == ("TotalEnergies", 40, 55.3)


def test_valeur_inconnue_signalee():
    texte = "Nom;Quantité;PRU\nPetite Biotech;10;4,20\n"
    portefeuille = lire_portefeuille_octets(texte.encode("utf-8"))
    assert portefeuille["a_completer"] == ["Petite Biotech"]


def test_ligne_sans_quantite_signalee_et_pas_perdue_en_silence():
    texte = "Nom;Quantité;PRU\nTotalEnergies;40;55,30\nAirbus;;180\n"
    portefeuille = lire_portefeuille_octets(texte.encode("utf-8"))
    assert (portefeuille["lignes"][1]["nom"], portefeuille["lignes"][1]["quantite"]) == ("Airbus", None)
    portefeuille = lire_portefeuille_octets((texte + "Cours du 24 décembre;;\n").encode("utf-8"))
    assert portefeuille["ignorees"][0]["ligne"] == "Cours du 24 décembre"


@pytest.mark.parametrize("pru", [0, "0,00", None, ""])
def test_prix_d_achat_nul_ou_inconnu(pru):
    """Une action gratuite, ou un prix laissé à zéro : pas de plus-value affichée, et surtout pas de panne."""
    portefeuille = verifier_lignes({"lignes": [{"nom": "TotalEnergies", "code": "EPA:TTE", "quantite": 2, "pru": pru}]})
    assert portefeuille["lignes"][0]["pru"] is None
    fiche = {"cours": 60.0, "veille": 50.0, "variation": 20.0, "reserve": None, "devise": "EUR"}
    bilan = valoriser(portefeuille, {"EPA:TTE": fiche})
    assert (bilan["total"], bilan["gain"]) == (120, None)


@pytest.mark.parametrize("contenu,message", [
    (b"%PDF-1.7 etc", "PDF.*Ton IA sait le lire"), (b"bonjour", "Je ne reconnais pas"), (b"", "Je ne reconnais pas"),
    (b"\x89PNG\r\n", "image"), (b"\xff\xd8\xff\xe0", "image"), (b"\x00\x00\x00\x18ftypheic", "image"),
    (b"a;b\n" * 2_000_000, "5 Mo"),
])
def test_fichiers_refuses_avec_une_explication(contenu, message):
    with pytest.raises(ErreurClaire, match=message):
        lire_portefeuille_octets(contenu)
