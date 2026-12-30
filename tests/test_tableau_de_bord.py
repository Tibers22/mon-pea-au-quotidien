"""Le tableau de bord dans un vrai navigateur. Demande playwright : sinon ces tests sont sautés."""

import json
import os
import re
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest

playwright = pytest.importorskip("playwright.sync_api")

DOSSIER = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(DOSSIER))

from moteur.portefeuille import lire_portefeuille  # noqa: E402

PAGE = (DOSSIER / "tableau-de-bord" / "index.html").as_uri()
FAUSSE_BASE = (DOSSIER / "tests" / "fausse_base.js").read_text(encoding="utf-8")
LECTEUR_EXCEL = os.environ.get("LECTEUR_EXCEL", "")


@pytest.fixture(scope="module")
def navigateur():
    with playwright.sync_playwright() as outils:
        chrome = outils.chromium.launch()
        yield chrome
        chrome.close()


def ouvrir(navigateur, contenu=None, reliee=True, largeur=1280, hauteur=900, avant="", adresse=""):
    """Ouvre la page, reliée ou non à une base, et note les erreurs JavaScript."""
    contexte = navigateur.new_context(viewport={"width": largeur, "height": hauteur}, locale="fr-FR")
    page = contexte.new_page()
    page.erreurs = []
    page.on("pageerror", lambda erreur: page.erreurs.append(str(erreur)))
    if reliee:
        page.add_init_script(f"globalThis.CONTENU_INITIAL = {json.dumps(contenu or {})};{avant}")
        page.add_init_script(FAUSSE_BASE)
    if LECTEUR_EXCEL:
        entetes = {"Access-Control-Allow-Origin": "*", "Content-Type": "text/javascript"}
        page.route("**/xlsx.full.min.js", lambda route: route.fulfill(path=LECTEUR_EXCEL, headers=entetes))
    page.goto(PAGE + adresse)
    page.wait_for_timeout(250)
    return page


def lire_base(page, chemin):
    return page.evaluate("(chemin) => BASE.get(chemin) ?? null", chemin)


def test_premiere_visite_n_enregistre_rien(navigateur):
    page = ouvrir(navigateur)
    page.wait_for_timeout(900)
    assert lire_base(page, "reglages/actuels") is None
    assert "Rien n'est encore enregistré" in page.inner_text("#texte-etat")
    assert page.erreurs == []


def test_au_retour_la_page_dit_que_tout_est_enregistre(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    assert page.inner_text("#texte-etat") == "Tout est enregistré"  # même sans portefeuille


def test_un_changement_est_enregistre_et_peut_etre_annule(navigateur):
    page = ouvrir(navigateur)
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Oui")').click()
    page.locator('.vignette >> text=Le terminal').click()
    page.wait_for_timeout(900)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["pea"]["a_un_pea"] is True
    assert reglages["apparence"]["style"] == "terminal"
    assert page.inner_text("#texte-etat") == "Enregistré."  # pas encore de newsletter programmée
    page.click("#annuler")
    page.wait_for_timeout(900)
    assert "style" not in (lire_base(page, "reglages/actuels").get("apparence") or {})
    assert page.erreurs == []


def test_les_deux_branches(navigateur):
    page = ouvrir(navigateur)
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Non")').click()
    assert page.locator("#onglet-portefeuille").is_hidden()
    assert page.locator("#onglet-alertes").is_hidden()
    assert page.locator('[data-question="actualites.domaines"]').is_visible()
    assert page.locator('[data-question="rubriques.repartition"]').is_hidden()
    assert page.inner_text("#nom") == "Le Quotidien Éco"
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Oui")').click()
    assert page.locator("#onglet-portefeuille").is_visible()
    assert page.locator('[data-question="actualites.domaines"]').is_hidden()
    assert page.inner_text("#nom") == "Le Quotidien PEA"


def test_les_liens_poses_par_l_ia_sont_gardes(navigateur):
    contenu = {"reglages/actuels": {"pea": {"a_un_pea": True}, "liens": {"feuille_de_cours": "https://docs.google.com/spreadsheets/d/x"}}}
    page = ouvrir(navigateur, contenu)
    page.locator('.segments >> text=Compacte').click()
    page.wait_for_timeout(900)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["liens"]["feuille_de_cours"].endswith("/x")
    assert reglages["apparence"]["mise_en_page"] == "compacte"


def test_un_choix_fait_avant_la_fin_du_chargement_n_est_pas_perdu(navigateur):
    contenu = {"reglages/actuels": {"pea": {"a_un_pea": True}, "lecture": {"duree": 15}}}
    page = ouvrir(navigateur, contenu, avant="globalThis.LENTEUR = 1500;")
    page.locator('.vignette >> text=Le quotidien').click()
    page.wait_for_timeout(2600)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["apparence"]["style"] == "quotidien"
    assert reglages["lecture"]["duree"] == 15  # le reste vient bien de la base


def test_un_changement_de_l_ia_apparait_en_direct(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.evaluate("""() => ECRIRE_DEPUIS_L_IA("reglages/actuels", {pea: {a_un_pea: true}, apparence: {titre: "La Cloche"}})""")
    page.wait_for_timeout(200)
    assert page.inner_text("#nom") == "La Cloche"


def test_une_panne_est_annoncee(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.evaluate("() => { globalThis.PANNE = true; }")
    page.locator('.segments >> text=Compacte').click()
    page.wait_for_timeout(6000)
    assert "Pas enregistré" in page.inner_text("#texte-etat")


def test_collage_puis_mise_a_jour(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.click("#onglet-portefeuille")
    page.locator("#facons >> text=Du texte").click()
    page.fill("#collage", "Nom\tQuantité\tPRU\nTotalEnergies\t20\t55,30\nAir Liquide\t5\t170,10")
    page.click("#lire-collage")
    assert "2 lignes lues" in page.inner_text("#relecture")
    page.click("#accepter")
    page.wait_for_timeout(900)
    lignes = lire_base(page, "portefeuille/actuel")["lignes"]
    assert len(lignes) == 2
    assert (lignes[0]["code"], lignes[1]["code"]) == ("EPA:TTE", "EPA:AI")
    page.fill("#collage", "Nom\tQuantité\nTotalEnergies\t30\nAirbus\t4")
    page.click("#lire-collage")
    texte = page.inner_text("#relecture")
    assert "Nouvelle ligne : Airbus" in texte
    assert "TotalEnergies : 20 titres avant, 30 maintenant" in texte
    assert "Air Liquide n'y est plus" in texte
    page.click("#accepter")
    page.wait_for_timeout(900)
    lignes = lire_base(page, "portefeuille/actuel")["lignes"]
    assert lignes[0]["quantite"] == 30
    assert lignes[0]["pru"] is None  # des titres rachetés : l'ancien prix moyen n'est plus le bon
    versions = lire_base(page, "portefeuille/versions")["versions"]
    assert len(versions) == 1 and versions[0]["lignes"][0]["quantite"] == 20
    page.click("#versions summary")
    page.click("text=Remettre celle-ci")
    page.wait_for_timeout(900)
    assert lire_base(page, "portefeuille/actuel")["lignes"][1]["nom"] == "Air Liquide"
    assert lire_base(page, "portefeuille/versions")["versions"][0]["lignes"][0]["quantite"] == 30  # et on peut revenir du retour
    assert page.erreurs == []


def test_saisie_a_la_main(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.click("#onglet-portefeuille")
    page.locator("#facons >> text=Ligne par ligne").click()
    page.click("#ajouter-ligne")
    assert "Il manque le nom" in page.inner_text("#erreur-saisie")
    page.fill("#saisie-nom", "totalenergies")
    page.fill("#saisie-quantite", "12,5")
    page.fill("#saisie-prix", "55,30")
    page.press("#saisie-prix", "Enter")
    page.wait_for_timeout(900)
    ligne = lire_base(page, "portefeuille/actuel")["lignes"][0]
    assert ligne == {"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 12.5, "pru": 55.3}
    assert lire_base(page, "reglages/actuels")["pea"]["mode_saisie"] == "main"
    page.click('[aria-label="Surveiller TotalEnergies en priorité"]')
    page.wait_for_timeout(900)
    assert lire_base(page, "reglages/actuels")["pea"]["valeurs_suivies"] == [{"nom": "TotalEnergies", "code": "EPA:TTE"}]


@pytest.mark.parametrize("nom,attendu", [
    ("portefeuille-1-csv-anglais.csv", 3), ("portefeuille-2-banque.txt", 2), ("portefeuille-5-html.xls", 2),
    ("portefeuille-6-a-la-main.txt", 3), ("portefeuille-3-excel.xlsx", 3), ("portefeuille-4-ancien.xls", 2),
])
def test_fichiers_de_courtiers(navigateur, nom, attendu):
    if nom in ("portefeuille-3-excel.xlsx", "portefeuille-4-ancien.xls") and not LECTEUR_EXCEL:
        pytest.skip("LECTEUR_EXCEL n'est pas défini")
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.click("#onglet-portefeuille")
    page.set_input_files("#fichier", str(DOSSIER / "exemples" / nom))
    page.wait_for_selector("#relecture h3")
    assert f"{attendu} lignes lues" in page.inner_text("#relecture")
    page.click("#accepter")
    page.wait_for_timeout(900)
    lues = []
    for ligne in lire_base(page, "portefeuille/actuel")["lignes"]:
        lues.append((ligne["nom"], ligne["isin"], ligne["code"], ligne["quantite"], ligne["pru"]))
    # Le navigateur et le moteur Python doivent lire exactement la même chose.
    attendues = []
    for ligne in lire_portefeuille(DOSSIER / "exemples" / nom)["lignes"]:
        attendues.append((ligne["nom"], ligne["isin"], ligne["code"], ligne["quantite"], ligne["pru"]))
    assert lues == attendues
    assert page.erreurs == []


def lire_apercu(page):
    """Le texte de l'aperçu, avec des espaces ordinaires."""
    texte = page.evaluate("() => document.getElementById('papier').shadowRoot.textContent")
    return texte.replace("\u00a0", " ").replace("\u202f", " ")


def choisir(page, question, libelle):
    """Clique sur un choix d'une question. Ouvre « Plus d'options » s'il le faut."""
    zone = page.locator(f'[data-question="{question}"]')
    pli = page.locator(".plus", has=zone)
    if pli.count() and pli.get_attribute("open") is None:
        pli.locator("summary").click()
    zone.locator(f'label:has-text("{libelle}")').first.click()


def basculer(page, question):
    """Coupe ou rallume une rubrique."""
    page.locator(f'[data-question="{question}"]').click()


def test_l_apercu_suit_les_reglages(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}, "lecture": {"prenom": "<b>Zoé</b>"}}})
    apercu = "() => document.getElementById('papier').shadowRoot.textContent"
    texte = page.evaluate(apercu)
    assert "Bonjour <b>Zoé</b>," in texte  # le prénom est affiché tel quel, jamais interprété
    assert "%%" not in texte
    assert "Les frais de l'ETF Monde" not in texte  # 5 minutes : trois actualités
    page.locator('.segments >> text=10 min').click()
    assert "Les frais de l'ETF Monde" in page.evaluate(apercu)
    page.locator('[data-question="rubriques.agenda"]').click()
    assert "Au programme" not in page.evaluate(apercu)
    page.locator('[data-question="rubriques.repartition"]').click()
    assert "Poids" not in page.evaluate(apercu)


TUTOIEMENT = re.compile(r"\b(tu|ton|ta|tes|toi)\b", re.IGNORECASE)


@pytest.mark.parametrize("style", ["La lettre", "Le terminal", "Le quotidien", "L'épuré"])
def test_chaque_option_change_l_apercu(navigateur, style):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True, "versements": 22000}, "lecture": {"prenom": "Zoé"}}})
    page.locator(f'.vignette >> text={style}').click()
    texte = lire_apercu(page)
    assert "Ton PEA" in texte and "24 882 €" in texte
    assert "%%" not in texte and "undefined" not in texte
    assert texte.index("Ton PEA") < texte.index("L'actualité")

    basculer(page, "rubriques.pea_en_tete")
    texte = lire_apercu(page)
    assert texte.index("Ton PEA") > texte.index("L'actualité")
    basculer(page, "rubriques.montants")
    texte = lire_apercu(page)
    assert "24 882 €" not in texte and "+0,73 %" in texte
    basculer(page, "rubriques.plafond")
    assert "15 % du plafond" in lire_apercu(page)

    assert "sans compter tes versements" in texte
    choisir(page, "pea.comparaison", "Euro Stoxx 50")
    assert "Euro Stoxx 50 +2,1 % hors dividendes" in lire_apercu(page)
    basculer(page, "rubriques.graphique")
    assert "sans compter tes versements" not in lire_apercu(page)
    assert page.locator('[data-question="pea.comparaison"]').is_hidden()

    assert "Orphée Luxe : Résultats complets" in texte and "Valmont Énergie : Acompte" in texte
    choisir(page, "pea.calendrier_avance", "Une semaine")
    assert "Acompte" not in lire_apercu(page)
    choisir(page, "pea.calendrier_types", "Résultats")
    assert "Le calendrier de" not in lire_apercu(page)  # plus rien à montrer : le titre part aussi

    choisir(page, "lecture.tu_ou_vous", "Vous")
    texte = lire_apercu(page)
    assert "Votre PEA" in texte
    assert TUTOIEMENT.search(texte) is None, TUTOIEMENT.search(texte)
    assert page.erreurs == []


def test_taille_du_texte_et_fond(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": False}}})
    lire = "() => { const p = document.getElementById('papier').shadowRoot.querySelectorAll('p')[1]; return [getComputedStyle(p).fontSize, getComputedStyle(p).color]; }"
    assert page.evaluate(lire) == ["16px", "rgb(27, 27, 27)"]
    choisir(page, "apparence.taille_texte", "Grande")
    choisir(page, "apparence.fond", "Sombre")
    assert page.evaluate(lire) == ["18px", "rgb(236, 238, 242)"]
    assert page.locator('.plus:has([data-question="apparence.titre"]) .compte').inner_text() == ", 1 changée"
    assert page.evaluate("() => getComputedStyle(document.getElementById('feuille')).backgroundColor") == "rgb(20, 23, 28)"


def test_le_bilan_se_voit_dans_l_apercu(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    assert page.locator("#editions").is_hidden()
    choisir(page, "envoi.bilan", "Le samedi")
    assert "Ce qui a compté" not in lire_apercu(page)  # l'édition de chaque jour reste montrée d'abord
    page.locator("#editions >> text=Bilan").click()
    texte = lire_apercu(page)
    for morceau in ("Ce qui a compté", "La semaine prochaine", "sur la semaine", "Valmont Énergie", "+4,1 %"):
        assert morceau in texte, morceau
    choisir(page, "envoi.bilan", "Non")
    assert "Ce qui a compté" not in lire_apercu(page)


def test_un_point_de_depart_puis_annuler(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    assert page.get_attribute("#profil-essentiel", "aria-pressed") == "true"  # les réglages par défaut
    page.click("#profil-hebdo")
    page.wait_for_timeout(900)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["envoi"] == {"jours": "choisis", "jours_choisis": ["samedi"], "bilan": "samedi"}
    assert reglages["lecture"]["duree"] == 10
    assert page.get_attribute("#profil-hebdo", "aria-pressed") == "true"
    assert "Ce qui a compté" in lire_apercu(page)  # il n'y a plus que le bilan : l'aperçu le montre
    page.click("#annuler")  # un seul clic défait tout
    assert page.get_attribute("#profil-essentiel", "aria-pressed") == "true"


def test_sans_pea_les_points_de_depart_ne_parlent_pas_de_portefeuille(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": False}}})
    page.click("#profil-leger")
    page.wait_for_timeout(900)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["pea"] == {"a_un_pea": False}
    assert reglages["rubriques"] == {"economie": False, "agenda": False, "mini_lecon": False}
    assert page.get_attribute("#profil-leger", "aria-pressed") == "true"


# Une heure fixe pour la page : le jeudi 24 décembre 2026, à 9 h.
HEURE_FIXE = """{ const Vraie = Date; globalThis.Date = class extends Vraie {
  constructor(...args) { super(...(args.length ? args : ["2026-12-24T08:00:00Z"])); }
  static now() { return new Vraie("2026-12-24T08:00:00Z").getTime(); } }; }"""


@pytest.mark.parametrize("envoi,attendu", [
    ({}, "Prochain mail demain à 7 h 15."),
    ({"heure": "18:30"}, "Prochain mail aujourd'hui à 18 h 30."),
    ({"jours": "bourse"}, "Prochain mail lundi 28 décembre à 7 h 15."),
    ({"jours": "bourse", "bilan": "samedi"}, "Prochain mail, le bilan de la semaine, samedi 26 décembre à 7 h 15."),
    ({"reprise": "2027-01-04"}, "En pause, reprise le lundi 4 janvier. Prochain mail lundi 4 janvier à 7 h 15."),
])
def test_le_prochain_mail(navigateur, envoi, attendu):
    contenu = {
        "reglages/actuels": {"pea": {"a_un_pea": True}, "envoi": envoi},
        "systeme/etat": {"newsletter_active": True, "cron": "57 6 * * 1-5"},
    }
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE)
    assert page.inner_text("#prochain").replace("\u00a0", " ").startswith(attendu)
    assert page.erreurs == []


@pytest.mark.parametrize("derniere,envoi,alarme", [
    ("2026-12-23", {}, False),  # celle d'aujourd'hui, prévue à 7 h 15, a moins de deux heures de retard... et une seule manque
    ("2026-12-18", {}, True),
    ("2026-12-18", {"reprise": "2026-12-24"}, False),  # c'était une pause
    ("2026-12-19", {"jours": "choisis", "jours_choisis": ["samedi"]}, False),
])
def test_la_page_remarque_que_plus_rien_n_arrive(navigateur, derniere, envoi, alarme):
    contenu = {
        "reglages/actuels": {"pea": {"a_un_pea": True}, "envoi": envoi}, "systeme/etat": {"newsletter_active": True},
        f"journal/{derniere}": {"date": derniere, "objet": "Essai", "actualites": [], "alertes": []},
    }
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE)
    assert ("n'arrive plus" in page.inner_text("#prochain")) is alarme
    assert page.erreurs == []


def test_la_pause(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}}, avant=HEURE_FIXE)
    champ = page.locator('[id="envoi.reprise"]')
    champ.fill("2027-01-04")
    champ.blur()
    page.wait_for_timeout(900)
    assert lire_base(page, "reglages/actuels")["envoi"]["reprise"] == "2027-01-04"
    zone = page.locator('[data-question="envoi.reprise"]')
    assert "Aucun mail avant le lundi 4 janvier." in zone.inner_text()
    zone.locator("text=Reprendre maintenant").click()
    page.wait_for_timeout(900)
    assert lire_base(page, "reglages/actuels")["envoi"]["reprise"] == ""


def test_le_calendrier_des_lignes(navigateur):
    evenements = [
        {"code": "EPA:TTE", "nom": "TotalEnergies", "date": "2027-01-04", "type": "dividendes", "quoi": "Acompte", "source_url": "https://example.com/a"},
        {"code": "EPA:TTE", "nom": "TotalEnergies", "date": "2026-12-01", "type": "resultats", "quoi": "Déjà passé", "source_url": "https://example.com/b"},
        {"code": "EPA:AI", "nom": "Air Liquide", "date": "2027-05-04", "type": "assemblees", "quoi": "Assemblée", "source_url": "javascript:alert(1)"},
    ]
    contenu = {
        "reglages/actuels": {"pea": {"a_un_pea": True}}, "echeances/actuelles": {"faits": {}, "evenements": evenements},
        "portefeuille/actuel": {"lignes": [{"nom": "TotalEnergies", "isin": "", "code": "EPA:TTE", "quantite": 1, "pru": None}], "origine": "main", "date_maj": "2026-12-01"},
    }
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE)
    page.click("#onglet-portefeuille")
    texte = page.inner_text("#calendrier")
    assert "4 janvier" in texte and "TotalEnergies : Acompte source" in texte
    assert "Déjà passé" not in texte and "Assemblée" not in texte  # les assemblées ne sont pas cochées


def test_relire_une_edition(navigateur):
    contenu = {
        "reglages/actuels": {"pea": {"a_un_pea": True}},
        "journal/2026-12-23": {"date": "2026-12-23", "objet": "Essai", "actualites": [], "alertes": []},
        "journal/2026-12-22": {"date": "2026-12-22", "objet": "Plus ancien", "actualites": [], "alertes": []},
        "editions/2026-12-23": {"date": "2026-12-23", "objet": "Essai", "texte": "Le <b>texte</b> entier\n(https://example.com/x)"},
    }
    page = ouvrir(navigateur, contenu)
    page.click("#onglet-historique")
    page.locator("text=Relire cette édition").first.click()
    page.wait_for_selector(".relecture-edition")
    assert page.inner_text(".relecture-edition") == "Le <b>texte</b> entier\n(lien)"
    page.locator("text=Relire cette édition").click()
    page.wait_for_timeout(200)
    assert "n'a pas été gardé" in page.locator(".relecture-edition").nth(1).inner_text()
    assert page.locator(".relecture-edition").count() == 2


def test_reprendre_des_reglages_copies(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.click("#onglet-historique")
    page.click("text=Reprendre des réglages copiés")
    colles = {"apparence": {"style": "quotidien", "couleur": "fluo"}, "lecture": {"duree": 15}, "inconnu": {"x": 1}, "pea": {"a_un_pea": True, "versements": 99999999}}
    page.fill("#reglages-colles", json.dumps(colles))
    page.click("#reprendre-reglages")
    retour = page.inner_text("#retour-reprise")
    assert "Réglages repris" in retour and "Quelle couleur ?" in retour and "Total déjà versé" in retour
    page.wait_for_timeout(900)
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["apparence"] == {"style": "quotidien"}
    assert reglages["lecture"]["duree"] == 15
    assert "inconnu" not in reglages

    portefeuille = {"lignes": [{"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 3, "pru": 50}, {"nom": "Sans quantité"}], "date_maj": "2026-12-05"}
    page.fill("#reglages-colles", json.dumps(portefeuille))
    page.click("#reprendre-reglages")
    assert "2 lignes" in page.inner_text("#retour-reprise")
    page.wait_for_timeout(900)
    repris = lire_base(page, "portefeuille/actuel")
    assert (repris["date_maj"], repris["lignes"][1]["quantite"]) == ("2026-12-05", None)
    sauvegarde = {"version": "v1.0.0", "sauvegarde_du": "2026-12-31", "documents": {"reglages": {"pea": {"a_un_pea": True}, "lecture": {"duree": 20}}, "portefeuille": portefeuille}}
    page.fill("#reglages-colles", json.dumps(sauvegarde))
    page.click("#reprendre-reglages")
    assert "Réglages repris" in page.inner_text("#retour-reprise") and "Portefeuille repris" in page.inner_text("#retour-reprise")
    page.fill("#reglages-colles", "bonjour")
    page.click("#reprendre-reglages")
    assert "Je ne reconnais pas" in page.inner_text("#retour-reprise")
    assert page.erreurs == []


def test_tout_effacer(navigateur):
    contenu = {
        "reglages/actuels": {"pea": {"a_un_pea": True}}, "portefeuille/actuel": {"lignes": [], "date_maj": ""},
        "journal/2026-12-22": {"date": "2026-12-22", "objet": "Essai", "actualites": [], "alertes": []},
        "editions/2026-12-22": {"date": "2026-12-22", "objet": "Essai", "texte": "Essai"},
        "echeances/actuelles": {"faits": {}, "evenements": []},
        "systeme/etat": {"newsletter_active": True},
    }
    for numero in range(130):  # bien plus que ce que la page affiche
        jour = (date(2026, 12, 21) - timedelta(days=numero)).isoformat()
        contenu[f"journal/{jour}"] = {"date": jour, "objet": f"Ancienne {numero}", "actualites": [], "alertes": []}
        contenu[f"editions/{jour}"] = {"date": jour, "objet": f"Ancienne {numero}", "texte": "Ancien texte"}
    page = ouvrir(navigateur, contenu)
    page.click("#onglet-historique")
    assert "Essai" in page.inner_text("#envois")
    page.click("#tout-effacer")
    assert lire_base(page, "reglages/actuels") is not None  # un seul clic ne suffit pas
    page.evaluate("() => { globalThis.TROP_DE_DEMANDES = 1; }")  # un refus passager ne laisse rien derrière
    page.click("#tout-effacer")
    assert "Garde cette page ouverte" in page.inner_text("#retour-donnees")
    page.wait_for_selector("text=Tout est effacé", timeout=15000)
    assert page.evaluate("() => BASE.size") == 0
    assert page.erreurs == []


def test_hors_de_claude_les_reglages_restent_dans_le_navigateur(navigateur):
    page = ouvrir(navigateur, reliee=False)
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Oui")').click()
    page.wait_for_timeout(900)
    page.reload()
    page.wait_for_timeout(300)
    assert page.locator("#onglet-portefeuille").is_visible()


def test_l_aide_pour_github_n_apparait_que_hors_de_claude(navigateur):
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    page.click("#onglet-historique")
    assert page.locator("#pour-github").is_hidden()

    page = ouvrir(navigateur, reliee=False)
    page.evaluate("""() => { navigator.clipboard.writeText = async (texte) => { globalThis.COPIE = texte; }; }""")
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Oui")').click()
    page.click("#onglet-portefeuille")
    page.click("text=Voir avec un exemple")
    page.click("#onglet-historique")
    assert page.inner_text("#ligne-horaire") == '- cron: "15 7 * * *"'
    page.click("#copier-lignes-cours")
    page.wait_for_function("() => globalThis.COPIE")
    lignes = page.evaluate("() => COPIE").split("\n")
    assert lignes[1] == "TotalEnergies\tEPA:TTE\tportefeuille"
    page.evaluate("() => { globalThis.COPIE = ''; }")
    page.click("#copier-reglages")
    page.wait_for_function("() => globalThis.COPIE")
    assert json.loads(page.evaluate("() => COPIE"))["pea"]["a_un_pea"] is True
    assert page.erreurs == []


@pytest.mark.parametrize("largeur", [360, 400, 720, 1024, 1440])
def test_rien_ne_deborde(navigateur, largeur):
    contenu = {"reglages/actuels": {"pea": {"a_un_pea": True, "versements": 12000}, "envoi": {"bilan": "dimanche", "jours": "choisis"}}}
    page = ouvrir(navigateur, contenu, largeur=largeur)
    page.evaluate("() => document.querySelectorAll('details').forEach((pli) => { pli.open = true; })")
    page.click("#onglet-portefeuille")
    page.click("text=Noter mon premier achat")
    page.fill("#geste-nom", "Une société au nom vraiment très long, Société anonyme")
    page.fill("#geste-quantite", "1234567")
    page.fill("#geste-prix", "1234,56")
    page.click("#enregistrer-geste")
    page.click("text=C'est juste, enregistrer")
    page.click(".outils .icone")  # le formulaire des repères
    for onglet in ("reglages", "portefeuille", "alertes", "historique"):
        page.click(f"#onglet-{onglet}")
        assert re.search(r"\b(null|undefined|NaN)\b", page.inner_text(f"#{onglet}")) is None
        debordement = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
        assert debordement <= 0, f"{onglet} déborde de {debordement} px à {largeur} px de large"
    assert page.erreurs == []


def test_en_parler_et_envies(navigateur):
    """L'aperçu montre le lien vers l'assistant choisi, et les envies s'écrivent sur plusieurs lignes."""
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}})
    apercu = "() => document.getElementById('papier').shadowRoot.textContent"
    assert "En parler avec" not in page.evaluate(apercu)
    assert "Réponds à ce mail" in page.evaluate(apercu)
    page.locator('[data-question="lecture.en_parler"] label:has-text("Avec ChatGPT")').click()
    page.wait_for_timeout(200)
    assert "En parler avec ChatGPT" in page.evaluate(apercu) and "En parler avec Claude" not in page.evaluate(apercu)
    envies = page.locator('[id="actualites.envies"]')
    assert envies.evaluate("(champ) => champ.tagName") == "TEXTAREA" and envies.get_attribute("maxlength") == "300"
    envies.fill("Plus de semi-conducteurs.\nMoins de politique américaine.")
    page.click("h1")
    page.wait_for_timeout(900)
    assert page.locator('[data-question="envoi.mode"]').is_hidden()  # avec Claude, elle part toujours de Gmail
    reglages = lire_base(page, "reglages/actuels")
    assert reglages["lecture"]["en_parler"] == "chatgpt"
    assert reglages["actualites"]["envies"] == "Plus de semi-conducteurs.\nMoins de politique américaine."
    assert page.erreurs == []
