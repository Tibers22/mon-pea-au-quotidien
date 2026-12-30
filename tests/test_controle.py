"""Le contrôle d'un portefeuille : ce qui ne colle pas devient une question, et rien n'est deviné en silence."""

import copy
import random
import shutil
from datetime import date

import pytest
from test_jumeaux import TEXTES, lancer_node

from moteur.controle import controler, fiche_depuis_un_fichier
from moteur.outils import ErreurClaire, quantite_fr
from moteur.portefeuille import ce_qui_manque, estimer_les_quantites, lire_portefeuille_octets, niveau_de_suivi

JOUR = date(2026, 12, 24)
LIGNES = [
    {"nom": "AIR LIQUIDE", "quantite": "15", "pru": "170,10", "cours": "172,34", "valeur": "2 585,10", "gain": "+33,60", "image": 1},
    {"nom": "TOTALENERGIES SE", "isin": "FR0000120271", "quantite": "40", "pru": "55,30", "cours": "58,10", "valeur": "2 324,00", "image": 1},
    {"nom": "AMUNDI MSCI WORLD", "isin": "LU1681043599", "quantite": "8", "cours": "612,00", "valeur": "4 896,00", "image": 2},
]
ANCIEN = {
    "origine": "captures",
    "lignes": [
        {"nom": "Air Liquide", "isin": "FR0000120073", "code": "EPA:AI", "quantite": 10, "pru": 168.0},
        {"nom": "LVMH", "isin": "FR0000121014", "code": "EPA:MC", "quantite": 2, "pru": 700.0},
    ],
}


def fiche(lignes=None, **autres):
    """Une fiche de lecture, avec le total affiché par défaut."""
    resultat = {"origine": "captures", "images": 2, "affiche": {"titres": "9 805,10"}, "lignes": copy.deepcopy(lignes or LIGNES)}
    resultat.update(autres)
    return resultat


def questions(bilan):
    """Les identifiants des questions posées."""
    noms = []
    for question in bilan["questions"]:
        noms.append(question["id"])
    return noms


def test_tout_se_recoupe_aucune_question():
    bilan = controler(fiche(), None, JOUR)
    assert questions(bilan) == []
    assert bilan["suivi"] == "complet"
    assert bilan["lignes"][0]["code"] == "EPA:AI"
    assert bilan["lues"][0] == "Air Liquide : 15 titres, achetés 170,10\u00a0€"


def test_une_capture_manque():
    """Le total affiché trahit la capture oubliée, avec le montant qui manque."""
    bilan = controler(fiche(affiche={"titres": "12 345,67", "lignes": 5}), None, JOUR)
    assert questions(bilan) == ["complet"]
    assert "5 lignes" in bilan["questions"][0]["constat"]
    assert "2\u00a0540,57" in bilan["questions"][0]["constat"]
    assert bilan["suivi"] == "partiel"
    apres = controler(fiche(affiche={"titres": "12 345,67"}, reponses={"complet": "impossible"}), None, JOUR)
    assert questions(apres) == []
    assert (apres["suivi"], apres["manque"]) == ("partiel", ["des lignes pour environ 2\u00a0541\u00a0€"])


def test_moins_de_la_moitie_du_pea_on_fait_comme_sans():
    """Trois lignes lues pour 9 805 € sur un PEA de 40 000 € : le suivre donnerait une image fausse."""
    impossible = {"complet": "impossible"}
    bilan = controler(fiche(affiche={"titres": "40 000"}, reponses=impossible), None, JOUR)
    assert bilan["suivi"] == "aucun"
    assert "comme si tu n'avais pas de PEA" in bilan["conclusion"]
    voulu = controler(fiche(affiche={"titres": "40 000"}, reponses=impossible, suivi="partiel"), None, JOUR)
    assert voulu["suivi"] == "partiel"  # la personne a le dernier mot


def test_les_especes_expliquent_l_ecart():
    affiche = {"total": "10 015,60"}
    bilan = controler(fiche(affiche=affiche), None, JOUR)
    assert bilan["questions"][0]["choix"][0]["valeur"] == "especes"
    apres = controler(fiche(affiche=affiche, reponses={"complet": "especes"}), None, JOUR)
    assert (apres["especes"], apres["suivi"]) == (210.5, "complet")
    connues = controler(fiche(affiche={"total": "10 015,60", "especes": "210,50"}), None, JOUR)
    assert questions(connues) == []


def test_sans_total_visible_on_demande_si_tout_y_est():
    bilan = controler(fiche(affiche={}), None, JOUR)
    assert questions(bilan) == ["complet"]
    assert "3 lignes" in bilan["questions"][0]["constat"]
    assert controler(fiche(affiche={}, reponses={"complet": "oui"}), None, JOUR)["suivi"] == "complet"
    assert questions(controler(fiche(affiche={}, origine="texte"), None, JOUR)) == []  # elle vient de le taper elle-même


def test_un_chiffre_mal_lu_se_voit():
    lignes = copy.deepcopy(LIGNES)
    lignes[1]["quantite"] = "49"
    bilan = controler(fiche(lignes), None, JOUR)
    assert questions(bilan) == ["valeur:totalenergies"]
    assert "C'est 40 titres" in str(bilan["questions"][0]["choix"])
    assert bilan["lignes"][1]["quantite"] is None  # tant que personne ne répond, il n'entre pas dans les totaux
    corrige = controler(fiche(lignes, reponses={"valeur:totalenergies": "calculee"}), None, JOUR)
    assert corrige["lignes"][1]["quantite"] == 40
    garde = controler(fiche(lignes, reponses={"valeur:totalenergies": "oui"}), None, JOUR)
    assert garde["lignes"][1]["quantite"] == 49


def test_trois_chiffres_sur_quatre_suffisent_a_corriger_et_c_est_dit():
    lignes = copy.deepcopy(LIGNES)
    lignes[0]["quantite"] = "51"  # la valeur, le gain et le prix d'achat disent tous 15
    bilan = controler(fiche(lignes), None, JOUR)
    assert questions(bilan) == []
    assert bilan["lignes"][0]["quantite"] == 15
    assert "51 titres à l'écran" in bilan["notes"][0]


def test_un_doute_se_leve_par_le_calcul_ou_se_demande():
    lignes = copy.deepcopy(LIGNES)
    lignes[0]["doutes"] = {"quantite": "chiffre flou"}
    assert questions(controler(fiche(lignes), None, JOUR)) == []  # 15 × 172,34 donne la valeur affichée
    lignes[0].pop("valeur")
    lignes[0].pop("gain")
    bilan = controler(fiche(lignes, affiche={"lignes": 3}), None, JOUR)
    assert questions(bilan) == ["quantite:air-liquide"]
    lignes[0]["quantite"] = "1O5"
    assert "1O5" in controler(fiche(lignes, affiche={"lignes": 3}), None, JOUR)["questions"][0]["constat"]


def test_un_nom_incertain_n_est_jamais_devine():
    lignes = copy.deepcopy(LIGNES)
    lignes[2]["doutes"] = {"nom": "fin du nom coupée"}
    bilan = controler(fiche(lignes), None, JOUR)
    assert questions(bilan) == ["nom:amundi-msci-world-swap"]
    sans = controler(fiche(lignes, reponses={"nom:amundi-msci-world-swap": "impossible"}), None, JOUR)
    assert len(sans["lignes"]) == 2
    assert "nom exact" in sans["manque"][0]


def test_une_application_qui_ne_montre_que_les_valeurs():
    """Beaucoup d'écrans d'accueil donnent la valeur et le gain en %, jamais la quantité."""
    lignes = [{"nom": "Air Liquide", "valeur": "2 585,10", "gain_pct": "+1,3 %"}, {"nom": "LVMH", "valeur": "1 200"}, {"nom": "Danone"}]
    bilan = controler(fiche(lignes, affiche={"lignes": 3}), None, JOUR)
    assert questions(bilan) == ["quantites"]
    assert bilan["suivi"] == "noms"
    estime = controler(fiche(lignes, affiche={"lignes": 3}, reponses={"quantites": "estimer"}), None, JOUR)
    assert estime["suivi"] == "partiel"
    portefeuille = {"lignes": estime["lignes"], "manque": estime["manque"]}
    cours = {
        "EPA:AI": {"cours": 172.0, "reserve": None, "devise": "EUR"}, "EPA:MC": {"cours": 500.0, "reserve": None, "devise": "EUR"},
        "EPA:BN": {"cours": 70.0, "reserve": None, "devise": "EUR"},
    }
    assert estimer_les_quantites(portefeuille, cours) == ["Air Liquide", "LVMH"]
    assert (portefeuille["lignes"][0]["quantite"], portefeuille["lignes"][0]["estimee"]) == (15, True)
    assert round(portefeuille["lignes"][0]["pru"], 2) == 170.13  # retrouvé grâce au gain en %
    assert portefeuille["lignes"][1]["quantite"] == 2.4
    assert niveau_de_suivi(portefeuille) == "partiel"
    assert "estimé" in ce_qui_manque(portefeuille)[1]
    assert estimer_les_quantites(portefeuille, cours) == []  # une seule fois


def test_deux_captures_qui_se_recouvrent():
    lignes = copy.deepcopy(LIGNES) + [{"nom": "Air Liquide", "quantite": 15, "image": 2}]
    assert len(controler(fiche(lignes), None, JOUR)["lignes"]) == 3
    lignes[3]["quantite"] = 25
    bilan = controler(fiche(lignes), None, JOUR)
    assert questions(bilan) == []  # seule la première donne la valeur affichée
    assert bilan["lignes"][0]["quantite"] == 15
    simples = [{"nom": "Air Liquide", "quantite": 15}, {"nom": "Air Liquide", "quantite": 25}]
    bilan = controler(fiche(simples, affiche={"lignes": 1}), None, JOUR)
    assert questions(bilan) == ["double:air-liquide"]
    ensemble = controler(fiche(simples, affiche={"lignes": 1}, reponses={"double:air-liquide": "additionner"}), None, JOUR)
    assert ensemble["lignes"][0]["quantite"] == 40


def test_un_releve_de_compte_titres():
    lignes = [{"nom": "Apple", "isin": "US0378331005", "quantite": 3, "cours": 200, "valeur": 600}] + copy.deepcopy(LIGNES)
    bilan = controler(fiche(lignes, affiche={"lignes": 4}), None, JOUR)
    assert questions(bilan) == ["enveloppe"]
    assert "Apple (US)" in bilan["questions"][0]["constat"]
    retire = controler(fiche(lignes, affiche={"lignes": 3}, reponses={"enveloppe": "retirer"}), None, JOUR)
    assert len(retire["lignes"]) == 3


def test_comparaison_avec_la_derniere_fois():
    bilan = controler(fiche(), ANCIEN, JOUR)  # le total est vérifié : LVMH est vraiment vendue
    assert questions(bilan) == []
    assert "Air Liquide : 10 titres avant, 15 maintenant" in bilan["changements"]
    assert "LVMH n'y est plus" in bilan["changements"]
    sans_total = controler(fiche(affiche={}), ANCIEN, JOUR)
    assert questions(sans_total) == ["complet", "disparues"]
    gardee = controler(fiche(affiche={}, reponses={"complet": "impossible", "disparues": "garder"}), ANCIEN, JOUR)
    assert gardee["lignes"][3]["nom"] == "LVMH"
    assert gardee["lignes"][3]["quantite"] == 2


def test_une_virgule_perdue():
    ancien = {"lignes": [{"nom": "Air Liquide", "isin": "FR0000120073", "quantite": 15, "pru": 170.1}]}
    bilan = controler(fiche([{"nom": "Air Liquide", "quantite": 150}], origine="texte"), ancien, JOUR)
    assert questions(bilan) == ["saut:air-liquide"]


def test_le_prix_d_achat_reste_facultatif():
    lignes = copy.deepcopy(LIGNES)
    lignes[0]["pru"] = "17,01"
    bilan = controler(fiche(lignes), None, JOUR)
    assert questions(bilan) == ["prix:air-liquide"]
    sans = controler(fiche(lignes, reponses={"prix:air-liquide": "impossible"}), None, JOUR)
    assert (sans["lignes"][0]["pru"], sans["suivi"]) == (None, "complet")
    lignes[0].pop("pru")
    assert controler(fiche(lignes), None, JOUR)["lignes"][0]["pru"] == 170.1  # retrouvé avec le gain affiché


def test_un_vieux_releve_et_un_passage_illisible():
    bilan = controler(fiche(date="30/09/2026", illisible=["bas de la capture 2"]), None, JOUR)
    assert questions(bilan) == ["illisible", "date"]
    assert "30 septembre 2026" in bilan["questions"][1]["constat"]


def test_rien_de_lisible():
    bilan = controler({"origine": "captures", "lignes": [], "illisible": ["les trois captures sont floues"]}, None, JOUR)
    assert bilan["suivi"] == "aucun"
    assert controler({"lignes": []}, None, JOUR)["manque"] == ["les lignes du PEA"]


def test_un_pea_qui_ne_contient_que_des_especes():
    """Le premier relevé d'un PEA qu'on vient d'ouvrir. On ne devine pas : les titres sont peut-être sur une autre page."""
    lecture = {"origine": "captures", "lignes": [], "affiche": {"especes": "20 000,00 €", "total": "20 000,00 €"}}
    bilan = controler(lecture, None, JOUR)
    assert questions(bilan) == ["vide"] and not bilan["vide"]
    assert "seulement 20\u00a0000,00\u00a0€ d'espèces" in bilan["questions"][0]["constat"]
    assert bilan["manque"] == ["les lignes du PEA"]
    lecture["reponses"] = {"vide": "oui"}
    bilan = controler(lecture, None, JOUR)
    assert (bilan["vide"], bilan["questions"], bilan["manque"], bilan["especes"]) == (True, [], [], 20000)
    assert "dès ton premier achat" in bilan["conclusion"]
    lecture["reponses"] = {"vide": "impossible"}
    assert controler(lecture, None, JOUR)["vide"] is False
    # L'écran l'écrit en toutes lettres, ou la personne vient de le dire : pas de question de plus.
    assert controler({"origine": "captures", "lignes": [], "affiche": {"lignes": "0", "especes": "50"}}, None, JOUR)["vide"] is True
    sans_nom = {"origine": "captures", "lignes": [], "affiche": {"total": "20 000"}, "reponses": {"complet": "especes"}}
    assert (controler(sans_nom, None, JOUR)["vide"], controler(sans_nom, None, JOUR)["especes"]) == (True, 20000)
    # Un bout de liste annoncé n'est jamais un PEA vide.
    assert controler({"origine": "captures", "lignes": [], "affiche": {"lignes": "3", "especes": "50"}}, None, JOUR)["vide"] is False


def test_total_est_aussi_le_nom_d_une_entreprise():
    bilan = controler({"origine": "texte", "lignes": [{"nom": "Total", "quantite": 12}, {"nom": "Total", "valeur": 900}]}, None, JOUR)
    assert len(bilan["lignes"]) == 1
    assert bilan["lignes"][0]["quantite"] == 12


def test_un_fichier_de_courtier_passe_le_meme_controle():
    texte = "Nom;Quantité;PRU;Cours;Valorisation\nAir Liquide;15;170,10;172,34;2585,10\nLVMH;2;700;600;1200\nTotal;;;;9999,00\n"
    bilan = controler(fiche_depuis_un_fichier(lire_portefeuille_octets(texte.encode())), None, JOUR)
    assert questions(bilan) == ["complet"]


# ------------------------------------------------------------- les jumeaux

def fiche_au_hasard(hasard):
    """Une fiche inventée, avec les erreurs de lecture les plus courantes."""
    noms = [
        ("Air Liquide", "FR0000120073"), ("LVMH", "FR0000121014"), ("Total", ""), ("Apple", "US0378331005"), ("Petite Biotech", ""),
        ("AMUNDI MSCI WORLD", "LU1681043599"), ("Danone", "FR0000120644"), ("Liquidités", ""), ("Sanofi", "FR0000120579"), ("", "FR0000120271"),
    ]
    lignes = []
    for _ in range(hasard.choice([0, 0, 1, 2, 3, 4, 5, 6, 7])):
        nom, isin = hasard.choice(noms)
        quantite = hasard.choice([hasard.randint(1, 400), round(hasard.uniform(0.1, 30), 3)])
        cours = round(hasard.uniform(2, 900), 2)
        pru = round(cours * hasard.uniform(0.5, 1.6), 2)
        valeur = round(quantite * cours, 2)
        ligne = {
            "nom": nom, "isin": isin, "quantite": quantite, "cours": cours, "pru": pru, "valeur": valeur,
            "gain": round(valeur - quantite * pru, 2),
        }
        for champ in ("isin", "quantite", "cours", "pru", "valeur", "gain"):
            tirage = hasard.random()
            if tirage < 0.3:
                ligne.pop(champ)
            elif tirage < 0.36:
                ligne[champ] = hasard.choice(["", "n/d", "1O2", 0, -4, "12,5", None])
            elif tirage < 0.42 and champ in ("quantite", "valeur", "pru"):
                ligne[champ] = round(ligne[champ] * hasard.choice([0.1, 10, 1.02, 1.5]), 2)
        if hasard.random() < 0.2:
            ligne["gain_pct"] = round(hasard.uniform(-60, 90), 1)
        if hasard.random() < 0.15:
            ligne["doutes"] = {hasard.choice(["nom", "quantite", "pru", "cours"]): "chiffre coupé."}
        lignes.append(ligne)
        if hasard.random() < 0.15:  # la même ligne, coupée en haut de la capture suivante
            coupee = {**ligne, "nom": "", "isin": ""}
            coupee.pop(hasard.choice(["cours", "valeur", "pru"]), None)
            lignes.append(coupee)
    for ligne in lignes:
        if hasard.random() < 0.08:  # un nom caché par une notification
            ligne.update({"nom": "", "isin": ""})
            if hasard.random() < 0.5:
                ligne["doutes"] = {"nom": "caché par une notification"}
    affiche = {}
    if hasard.random() < 0.4:
        affiche["lignes"] = hasard.randint(0, 9)
    if hasard.random() < 0.5:
        affiche[hasard.choice(["titres", "total"])] = round(hasard.uniform(100, 60000), 2)
    if lignes and hasard.random() < 0.3:  # des chiffres affichés qui collent, à une petite ligne près
        somme = 0
        for ligne in lignes:
            if isinstance(ligne.get("valeur"), float):
                somme += ligne["valeur"]
        affiche = {"lignes": len(lignes) + hasard.choice([0, 0, 1]), "titres": round(somme + hasard.choice([0, 1.5, 40]), 2)}
    if hasard.random() < 0.2:
        affiche["especes"] = round(hasard.uniform(0, 3000), 2)
    resultat = {
        "origine": hasard.choice(["captures", "photo", "pdf", "texte", "fichier"]), "affiche": affiche, "lignes": lignes, "illisible": [],
        "date": hasard.choice(["", "2026-12-20", "2026-07-01", "30/09/2026", "31/02/2026", "hier"]), "reponses": {},
        "suivi": hasard.choice(["", "", "", "partiel", "aucun"]),
    }
    if hasard.random() < 0.1:
        resultat["illisible"] = ["bas de la capture 2.", " "]
    return resultat


@pytest.mark.skipif(shutil.which("node") is None, reason="node n'est pas installé")
def test_memes_controles_en_python_et_en_javascript():
    """Six cents fiches inventées, puis une réponse au hasard à chaque question : mêmes lignes, mêmes phrases."""
    hasard = random.Random(11)
    demandes = []
    for numero in range(600):
        ancien = None
        if numero % 3 == 0:
            ancien = ANCIEN
        demandes.append([fiche_au_hasard(hasard), ancien])
    for tour in range(3):
        en_js = lancer_node("controler_en_js.js", {"jour": JOUR.isoformat(), "fiches": demandes})["bilans"]
        for (lecture, ancien), jumeau in zip(demandes, en_js):
            en_python = controler(copy.deepcopy(lecture), ancien, JOUR)
            assert en_python == jumeau, lecture
            for question in en_python["questions"]:
                lecture["reponses"][question["id"]] = hasard.choice(question["choix"])["valeur"]


@pytest.mark.skipif(shutil.which("node") is None, reason="node n'est pas installé")
def test_memes_fichiers_et_memes_quantites():
    quantites = [1, 12.5, 1000, 1234.5678, 0.004, 0.5, 100, 1010, 20, 3.1, 1e6]
    textes = []
    attendus = []
    for texte in TEXTES:
        try:
            lu = lire_portefeuille_octets(texte.encode("utf-8"))
        except ErreurClaire:
            continue
        textes.append(texte)
        attendus.append(controler(fiche_depuis_un_fichier(lu), None, JOUR))
    reponse = lancer_node("controler_en_js.js", {"jour": JOUR.isoformat(), "quantites": quantites, "textes": textes})
    for valeur, jumelle in zip(quantites, reponse["quantites"]):
        assert quantite_fr(valeur) == jumelle, valeur
    assert reponse["fichiers"] == attendus


def test_le_pluriel_commence_a_deux():
    """« 1 titre », « 1,5 titre », « 2 titres » : une faute à cet endroit ferait douter de tout le reste."""
    lignes = [{"nom": "Hermès", "quantite": 1, "pru": 2000}, {"nom": "Air Liquide", "quantite": "1,5", "pru": 160}, {"nom": "Orange", "quantite": 2, "pru": 11}]
    lues = controler(fiche(lignes, origine="texte"), None, JOUR)["lues"]
    attendues = ["Hermès : 1 titre, acheté 2 000,00 €", "Air Liquide : 1,5 titre, acheté 160,00 €", "Orange : 2 titres, achetés 11,00 €"]
    for lue, attendue in zip(lues, attendues, strict=True):
        assert lue.replace("\u00a0", " ") == attendue
    bilan = controler(fiche([{"nom": "Hermès", "quantite": "1", "cours": "2 000,00", "valeur": "18 000,00"}]), None, JOUR)
    texte = bilan["questions"][0]["constat"].replace("\u00a0", " ")
    assert texte.startswith("Hermès : 1 titre à 2 000,00 €, soit 2 000,00 €, mais la valeur lue est 18 000,00 €")


NOTIFICATION = [
    {"nom": "LVMH", "quantite": "355", "pru": "118,81", "cours": "164,84", "valeur": "58 518,20"},
    {"nom": "Sanofi", "quantite": "132", "pru": "235,81", "cours": "295,85", "valeur": "39 052,20"},
    {"nom": "", "quantite": "3", "pru": "110,83", "cours": "128,22", "valeur": "", "doutes": {"nom": "caché par une notification"}},
]


def test_une_ligne_sans_nom_ne_disparait_jamais():
    """Le nom était sous une notification. La ligne pèse 0,4 % : le total est presque bon, mais elle existe et il faut le dire."""
    affiche = {"lignes": "3", "titres": "97 955,06"}
    bilan = controler(fiche(NOTIFICATION, affiche=affiche), None, JOUR)
    assert questions(bilan) == ["nom:ligne-3"]
    assert bilan["lues"][2].replace("\u00a0", " ") == "Ligne sans nom lisible : 3 titres, prix d'achat 110,83 €, cours 128,22 €"
    assert "(caché par une notification)" in bilan["questions"][0]["constat"]
    assert bilan["suivi"] == "partiel" and len(bilan["lignes"]) == 2 and "le nom d'une ligne (3 titres" in bilan["manque"][0]
    bilan = controler(fiche(NOTIFICATION, affiche=affiche, reponses={"nom:ligne-3": "ignorer"}), None, JOUR)
    assert "nom:ligne-3" not in questions(bilan) and len(bilan["lues"]) == 2


def test_une_petite_ligne_oubliee_ne_se_cache_pas_dans_la_marge():
    """L'écran annonce trois lignes, deux sont lues, et il manque 385 € sur 97 955 € : c'est peu, mais c'est une ligne."""
    bilan = controler(fiche(NOTIFICATION[:2], affiche={"lignes": "3", "titres": "97 955,06"}), None, JOUR)
    assert questions(bilan) == ["complet"]
    assert "annonce 3 lignes, j'en lis 2" in bilan["questions"][0]["constat"] and bilan["suivi"] == "partiel"
    # Sans ligne manquante au compte, le même écart vient de l'heure des cours : on n'embête personne.
    assert questions(controler(fiche(NOTIFICATION[:2], affiche={"lignes": "2", "titres": "97 955,06"}), None, JOUR)) == []
    # Un compte juste au centime : le « 3 » de l'écran comptait sans doute les espèces.
    assert questions(controler(fiche(NOTIFICATION[:2], affiche={"lignes": "3", "titres": "97 570,40"}), None, JOUR)) == []


def test_une_ligne_coupee_en_haut_d_une_capture_est_reconnue():
    """Entière sur la première capture, sans son nom sur la deuxième : mêmes chiffres, même ligne, pas de question."""
    coupee = {"nom": "", "quantite": "132", "pru": "235,81", "cours": "295,85", "valeur": "", "image": 2}
    bilan = controler(fiche(NOTIFICATION[:2] + [coupee], affiche={"lignes": "2", "titres": "97 570,40"}), None, JOUR)
    assert questions(bilan) == [] and bilan["suivi"] == "complet"
    assert bilan["rangs"] == [[0], [1, 2]]


def test_trop_de_noms_illisibles_et_on_ne_suit_pas():
    """Deux noms cachés sur trois, pour l'essentiel de la valeur : mieux vaut faire comme s'il n'y avait pas de PEA."""
    lignes = copy.deepcopy(NOTIFICATION)
    lignes[0]["nom"] = ""
    lignes[1]["nom"] = ""
    bilan = controler(fiche(lignes + [{"nom": "Orange", "quantite": 10, "pru": 11, "cours": 12, "valeur": 120}], affiche={}), None, JOUR)
    assert bilan["suivi"] == "aucun"
