"""Donner son PEA au tableau de bord avec des captures ou une phrase, répondre aux questions, changer d'avis.

Claude est remplacé par une liste de réponses toutes prêtes : on teste ce que la page en fait.
"""

import json
import re
import struct
import zlib

import pytest

pytest.importorskip("playwright.sync_api")

from test_tableau_de_bord import HEURE_FIXE, lire_base, navigateur, ouvrir  # noqa: E402, F401

AVEC_PEA = {"reglages/actuels": {"pea": {"a_un_pea": True, "frequence_maj": "quinzaine"}}}
FICHE = {
    "origine": "captures", "date": "", "affiche": {"titres": "5 745,10"}, "illisible": [],
    "lignes": [
        {"nom": "AIR LIQUIDE", "quantite": "15", "pru": "170,10", "cours": "172,34", "valeur": "2 585,10", "image": 1},
        {"nom": "TOTALENERGIES", "isin": "FR0000120271", "quantite": "40", "pru": "55,30", "cours": "79,00", "valeur": "3 160,00", "image": 2},
    ],
}
ANCIEN = {
    "lignes": [{"nom": "Air Liquide", "isin": "FR0000120073", "code": "EPA:AI", "quantite": 10, "pru": 168}],
    "date_maj": "2026-12-01", "origine": "captures",
}


def image(largeur=60, hauteur=120):
    """Un petit PNG gris, fabriqué sans bibliothèque."""
    def bloc(nom, contenu):
        return struct.pack(">I", len(contenu)) + nom + contenu + struct.pack(">I", zlib.crc32(nom + contenu))

    lignes = (b"\x00" + b"\xcc" * largeur) * hauteur
    entete = struct.pack(">IIBBBBB", largeur, hauteur, 8, 0, 0, 0, 0)
    contenu = b"\x89PNG\r\n\x1a\n" + bloc(b"IHDR", entete) + bloc(b"IDAT", zlib.compress(lignes)) + bloc(b"IEND", b"")
    return {"name": "capture.png", "mimeType": "image/png", "buffer": contenu}


def ouvrir_le_portefeuille(navigateur, reponses, contenu=None, **options):  # noqa: F811
    """La page sur l'onglet Portefeuille, avec les prochaines réponses de Claude."""
    avant = f"globalThis.REPONSES_DE_CLAUDE = {json.dumps(reponses)};{HEURE_FIXE}"
    page = ouvrir(navigateur, {**AVEC_PEA, **(contenu or {})}, avant=avant, **options)
    page.click("#onglet-portefeuille")
    return page


def deposer(page, *images):
    """Dépose des captures et attend la lecture."""
    page.locator("#facons >> text=Captures d'écran").click()
    page.set_input_files("#captures", list(images) or [image()])
    page.wait_for_selector("#relecture h3, #relecture .echec")


def portefeuille_enregistre(page):
    page.wait_for_timeout(900)
    return lire_base(page, "portefeuille/actuel")


def test_deux_captures_et_c_est_fini(navigateur):  # noqa: F811
    page = ouvrir_le_portefeuille(navigateur, [FICHE])
    deposer(page, image(), image())
    assert "2 lignes lues. C'est bien ça ?" in page.inner_text("#relecture")
    assert page.locator(".doute").count() == 0  # le total tombe juste : aucune question
    demandes = page.evaluate("() => DEMANDES")
    assert [demande["images"] for demande in demandes] == [2]
    assert "Ne calcule rien" in demandes[0]["consigne"]
    page.click("#accepter")
    enregistre = portefeuille_enregistre(page)
    assert [ligne["quantite"] for ligne in enregistre["lignes"]] == [15, 40]
    assert (enregistre["origine"], enregistre["manque"], enregistre["date_maj"]) == ("captures", [], "2026-12-24")
    assert page.locator("#etat-du-suivi").is_hidden()
    assert page.erreurs == []


def test_un_pea_qui_ne_contient_que_des_especes(navigateur):  # noqa: F811
    """La première capture d'un PEA qui vient d'ouvrir."""
    page = ouvrir_le_portefeuille(navigateur, [{"origine": "captures", "date": "", "affiche": {"especes": "20 000,00 €"}, "illisible": [], "lignes": []}])
    deposer(page)
    assert "Ton PEA est-il vide pour l'instant ?" in page.inner_text("#relecture")
    page.click("#relecture >> text=Oui, je n'ai encore rien acheté")
    texte = page.inner_text("#relecture")
    assert "Aucune ligne pour l'instant" in texte and "dès ton premier achat" in texte
    assert page.inner_text("#accepter") == "Enregistrer"
    page.click("#accepter")
    range_ = portefeuille_enregistre(page)
    assert (range_["lignes"], range_["especes"], range_["suivi"], range_["lu_le"]) == ([], 20000, "", "2026-12-24")
    assert page.erreurs == []


def test_une_capture_manque_puis_arrive(navigateur):  # noqa: F811
    debut = {**FICHE, "lignes": FICHE["lignes"][:1]}
    suite = {**FICHE, "affiche": {}, "lignes": FICHE["lignes"][1:]}
    page = ouvrir_le_portefeuille(navigateur, [debut, debut, suite, suite])
    deposer(page)
    assert len(page.evaluate("() => DEMANDES")) == 2  # le compte n'y est pas : Claude relit avant de déranger
    assert "il manque 3 160,00 €" in page.inner_text('[data-doute="complet"]').replace("\u00a0", " ")
    assert page.locator("#accepter").count() == 0  # impossible d'enregistrer avec une question ouverte
    page.set_input_files("#captures", [image()])
    page.wait_for_function("() => document.querySelectorAll('#relecture .lues li').length === 2")
    assert page.locator(".doute").count() == 0
    page.click("#accepter")
    assert len(portefeuille_enregistre(page)["lignes"]) == 2


def test_je_ne_peux_pas_en_dire_plus(navigateur):  # noqa: F811
    """Presque tout est là : suivi partiel. Presque rien : la page propose de faire comme sans PEA. La personne tranche."""
    presque = {**FICHE, "affiche": {"titres": "6 500,00"}}
    page = ouvrir_le_portefeuille(navigateur, [presque, presque])
    deposer(page)
    page.click("#rien-de-plus")
    assert "Enregistrer, en suivi partiel" in page.inner_text("#accepter")
    page.click("#accepter")
    assert portefeuille_enregistre(page)["manque"][0].startswith("des lignes pour environ")
    assert "Suivi partiel" in page.inner_text("#etat-du-suivi")
    page.click("text=C'est complet maintenant")
    assert portefeuille_enregistre(page)["manque"] == []
    assert page.locator("#etat-du-suivi").is_hidden()

    peu = {**FICHE, "affiche": {"titres": "60 000,00"}}
    page = ouvrir_le_portefeuille(navigateur, [peu, peu])
    deposer(page)
    page.click("#rien-de-plus")
    assert "comme si tu n'avais pas de PEA" in page.inner_text("#relecture .conclusion")
    page.click("#accepter")
    assert portefeuille_enregistre(page)["suivi"] == "aucun"
    assert "PEA mis de côté" in page.inner_text("#etat-du-suivi")
    page.click("text=Suivre quand même ce qui est connu")
    assert portefeuille_enregistre(page)["suivi"] == ""
    assert page.erreurs == []


def test_un_chiffre_mal_lu_se_corrige_a_la_main(navigateur):  # noqa: F811
    fausse = json.loads(json.dumps(FICHE))
    fausse["lignes"][1]["quantite"] = "49"
    page = ouvrir_le_portefeuille(navigateur, [fausse, fausse])
    deposer(page)
    question = page.locator('[data-doute="valeur:totalenergies"]')
    question.locator("text=Je corrige à la main").click()
    champs = page.locator(".correction input")
    assert champs.nth(1).input_value() == "49"
    champs.nth(1).fill("40")
    page.locator(".correction >> text=Valider").click()
    assert page.locator(".doute").count() == 0
    page.click("#accepter")
    assert portefeuille_enregistre(page)["lignes"][1]["quantite"] == 40


def test_ajouter_et_retirer_une_ligne_avant_d_enregistrer(navigateur):  # noqa: F811
    page = ouvrir_le_portefeuille(navigateur, [FICHE])
    deposer(page)
    page.click("text=Ajouter une ligne")
    page.locator(".correction input").nth(0).fill("Danone")
    page.locator(".correction input").nth(1).fill("6")
    page.locator(".correction >> text=Valider").click()
    assert "Danone : 6 titres" in page.inner_text(".lues")
    page.locator(".lues >> text=Corriger").first.click()
    page.click("text=Retirer cette ligne")
    assert "Air Liquide" not in page.inner_text(".lues")
    assert page.erreurs == []


def test_valeurs_seules_puis_estimation(navigateur):  # noqa: F811
    seules = {"origine": "captures", "affiche": {"lignes": 1}, "lignes": [{"nom": "Air Liquide", "valeur": "2 585,10"}], "illisible": []}
    page = ouvrir_le_portefeuille(navigateur, [seules])
    deposer(page)
    page.click("text=Estime-les")
    page.click("#accepter")
    ligne = portefeuille_enregistre(page)["lignes"][0]
    assert (ligne["quantite"], ligne["a_estimer"], ligne["valeur_fichier"]) == (None, True, 2585.1)
    assert "estimée à la prochaine newsletter" in page.inner_text("#lignes")
    page.fill('[id="ligne-0-quantite"]', "15")
    page.press('[id="ligne-0-quantite"]', "Enter")
    page.locator("#ligne-0-quantite").blur()
    ligne = portefeuille_enregistre(page)["lignes"][0]
    assert ligne["quantite"] == 15 and "a_estimer" not in ligne


def test_une_phrase_suffit(navigateur):  # noqa: F811
    reponse = {"origine": "texte", "affiche": {}, "illisible": [], "lignes": [
        {"nom": "Air Liquide", "quantite": 10, "pru": 168}, {"nom": "Air Liquide", "quantite": 5, "pru": 172}]}
    page = ouvrir_le_portefeuille(navigateur, [reponse], {"portefeuille/actuel": ANCIEN})
    page.locator("#facons >> text=Du texte").click()
    page.fill("#collage", "j'ai racheté 5 Air Liquide à 172 euros hier")
    page.click("#lire-collage")
    page.wait_for_selector("#accepter")
    consigne = page.evaluate("() => DEMANDES[0].consigne")
    assert "racheté 5 Air Liquide" in consigne and '"quantite":10' in consigne  # Claude connaît le point de départ
    assert "10 titres avant, 15 maintenant" in page.inner_text("#relecture")
    page.click("#accepter")
    enregistre = portefeuille_enregistre(page)
    assert round(enregistre["lignes"][0]["pru"], 2) == 169.33
    assert enregistre["changements"] == ["Air Liquide : 10 titres avant, 15 maintenant"]
    assert lire_base(page, "portefeuille/versions")["versions"][0]["lignes"][0]["quantite"] == 10


@pytest.mark.parametrize("panne,message", [
    ({"code": "not_granted"}, "n'a pas eu ton accord"), ({"code": "rate_limited"}, "trop de demandes"), ({"bonjour": 1}, "n'a pas réussi à lire"),
])
def test_claude_ne_repond_pas(navigateur, panne, message):  # noqa: F811
    page = ouvrir_le_portefeuille(navigateur, [panne], {"portefeuille/actuel": ANCIEN})
    deposer(page)
    assert message in page.inner_text("#relecture")
    page.click("#relecture >> text=Fermer")
    assert portefeuille_enregistre(page) == ANCIEN  # rien n'a bougé


def test_sans_lecture_d_images_la_page_le_dit(navigateur):  # noqa: F811
    page = ouvrir(navigateur, AVEC_PEA)
    page.click("#onglet-portefeuille")
    page.locator("#facons >> text=Captures d'écran").click()
    assert "Donne tes captures à ton IA" in page.inner_text("#facon-captures")
    assert page.locator("#zone-captures").is_hidden()
    page.locator("#facons >> text=Du texte").click()
    page.fill("#collage", "j'ai quinze Air Liquide")
    page.click("#lire-collage")
    assert "se dit à ton IA" in page.inner_text("#relecture")


def test_une_capture_tres_haute_est_coupee(navigateur):  # noqa: F811
    page = ouvrir_le_portefeuille(navigateur, [FICHE])
    deposer(page, image(1400, 3000))
    assert page.evaluate("() => DEMANDES[0].images") == 3


# ------------------------------------------------------ les boutons des mails

def test_bouton_rien_n_a_change_d_un_mail(navigateur):  # noqa: F811
    contenu = {**AVEC_PEA, "portefeuille/actuel": ANCIEN}
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE, adresse="#rien-au-2026-12-22")
    page.wait_for_timeout(900)
    assert "C'est noté : rien n'a changé dans ton PEA au 22 décembre." in page.inner_text("#avis")
    enregistre = lire_base(page, "portefeuille/actuel")
    assert (enregistre["confirme_le"], enregistre["date_maj"]) == ("2026-12-22", "2026-12-01")
    assert page.locator("#portefeuille").is_visible()
    page.click("#avis >> text=En fait, si")
    page.wait_for_timeout(900)
    assert lire_base(page, "portefeuille/actuel")["confirme_le"] == ""

    contenu["portefeuille/actuel"] = {**ANCIEN, "confirme_le": "2026-12-23"}
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE, adresse="#rien-au-2026-12-10")  # un vieux mail rouvert
    page.wait_for_timeout(900)
    assert "déjà noté" in page.inner_text("#avis")
    assert lire_base(page, "portefeuille/actuel")["confirme_le"] == "2026-12-23"
    assert page.erreurs == []


def test_le_rappel_est_aussi_sur_la_page(navigateur):  # noqa: F811
    """L'adresse peut perdre son # dans une application : la page pose alors la question elle-même."""
    page = ouvrir(navigateur, {**AVEC_PEA, "portefeuille/actuel": ANCIEN}, avant=HEURE_FIXE)
    assert "As-tu acheté ou vendu depuis ?" in page.inner_text("#avis")
    page.click("#onglet-portefeuille")
    assert page.locator("#rien-change").is_hidden()  # une seule fois la même question
    assert "Prochain rappel" not in page.inner_text("#fraicheur")
    page.click("#avis >> text=Rien n'a changé")
    page.wait_for_timeout(900)
    assert lire_base(page, "portefeuille/actuel")["confirme_le"] == "2026-12-24"
    assert page.locator("#avis").is_hidden()
    recent = {**ANCIEN, "date_maj": "2026-12-20"}
    page = ouvrir(navigateur, {**AVEC_PEA, "portefeuille/actuel": recent}, avant=HEURE_FIXE)
    assert page.locator("#avis").is_hidden()


def test_repondre_a_une_lecture_faite_par_l_ia(navigateur):  # noqa: F811
    """La tâche planifiée a lu des captures reçues par mail, et il lui reste une question."""
    lecture = {"origine": "captures", "affiche": {}, "lignes": FICHE["lignes"]}
    attente = {"le": "2026-12-23", "lecture": lecture, "questions": [{"id": "complet", "constat": "x"}]}
    page = ouvrir(navigateur, {**AVEC_PEA, "portefeuille/en_attente": attente}, avant=HEURE_FIXE)
    assert "Il lui reste une question" in page.inner_text("#avis")
    page.click("#avis >> text=Y répondre")
    page.locator('[data-doute="complet"] >> text=Oui, tout y est').click()
    page.click("#accepter")
    assert len(portefeuille_enregistre(page)["lignes"]) == 2
    assert lire_base(page, "portefeuille/en_attente") is None
    assert page.locator("#avis").is_hidden()
    assert page.erreurs == []


@pytest.mark.parametrize("largeur", [360, 400, 720, 1280])
def test_rien_ne_deborde_avec_des_questions(navigateur, largeur):  # noqa: F811
    longue = json.loads(json.dumps(FICHE))
    longue["lignes"][1].update({"nom": "COMPAGNIE GENERALE DES ETABLISSEMENTS MICHELIN SCA", "isin": "", "quantite": "490"})
    longue["illisible"] = ["bas de la capture 2, une ligne coupée"]
    page = ouvrir_le_portefeuille(navigateur, [longue, longue], {"portefeuille/actuel": ANCIEN}, largeur=largeur)
    deposer(page)
    assert page.locator(".doute").count() >= 2
    page.locator(".lues >> text=Corriger").first.click()
    assert re.search(r"\b(null|undefined|NaN)\b", page.inner_text("#portefeuille")) is None
    debordement = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
    assert debordement <= 0, f"{debordement} px à {largeur} px de large"


def test_un_nom_cache_se_complete_a_la_main(navigateur):  # noqa: F811
    """Une notification cachait le nom : la page montre la ligne, demande laquelle c'est, et garde ses chiffres."""
    reponse = {"origine": "captures", "affiche": {"lignes": "2", "titres": "58 902,86"}, "illisible": [], "lignes": [
        {"nom": "LVMH", "quantite": "355", "pru": "118,81", "cours": "164,84", "valeur": "58 518,20", "doutes": {}},
        {"nom": "", "quantite": "3", "pru": "110,83", "cours": "128,22", "valeur": "", "doutes": {"nom": "caché par une notification"}},
    ]}
    page = ouvrir_le_portefeuille(navigateur, [reponse, reponse])
    deposer(page)
    assert "2 lignes lues" in page.inner_text("#relecture")
    assert "Ligne sans nom lisible" in page.inner_text("#relecture .lues")
    doute = page.locator('[data-doute="nom:ligne-2"]')
    assert "caché par une notification" in doute.inner_text()
    doute.locator("text=Je corrige à la main").click()
    champs = page.locator("#relecture .correction input")
    assert [champs.nth(n).input_value() for n in range(3)] == ["", "3", "110,83"]
    champs.nth(0).fill("Thales")
    page.locator("#relecture .correction .principal").click()
    assert page.locator("#relecture .doute").count() == 0
    page.click("#accepter")
    lignes = portefeuille_enregistre(page)["lignes"]
    assert [(ligne["nom"], ligne["quantite"], ligne["pru"]) for ligne in lignes] == [("LVMH", 355, 118.81), ("Thales", 3, 110.83)]
    assert page.erreurs == []
