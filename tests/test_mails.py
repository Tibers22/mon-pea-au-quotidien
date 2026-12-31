"""La mise en page des mails : lisible partout, sans trou ni code parasite."""

import copy
import importlib.util
import re
from datetime import datetime
from html.parser import HTMLParser
from urllib.parse import unquote

import pytest
from conftest import DOSSIER

from moteur.calendrier import PARIS
from moteur.contenu import MOTS_PAR_DUREE, nombre_de_mots
from moteur.cours import lire_feuille_de_cours
from moteur.graphiques import un_sur_deux
from moteur.journal import journal_vide
from moteur.mise_en_page import (
    POIDS_MAX, composer_alerte, composer_newsletter, composer_newsletter_legere, composer_rappel, composer_test,
)
from moteur.outils import lire_json
from moteur.portefeuille import lire_portefeuille
from moteur.preparation import contenu_automatique, preparer
from moteur.reglages import completer, ecrire_valeur
from moteur.styles import (
    COULEURS, FONDS, MOUVEMENTS, STYLES, accent_sur_fond_sombre, contraste_avec_blanc, creer_theme, luminosite, rendre_lisible,
)
from moteur.texte_brut import texte_alerte, texte_newsletter

MOMENT = datetime(2026, 12, 24, 7, 15, tzinfo=PARIS)
LIMITE_GMAIL_KO = 102  # au-delà, Gmail coupe le mail
BALISES_SEULES = ("br", "img", "meta", "hr", "link", "input")
# Les styles qui arrivent intacts dans Gmail, relevés le 24 décembre 2026 sur un vrai mail et un brouillon.
# « background » tout court n'y est pas : il est retiré en chemin, il faut écrire « background-color ».
STYLES_PERMIS = [
    "background-color", "border", "border-bottom", "border-collapse", "border-left", "border-radius", "border-top", "color",
    "display", "font-family", "font-size", "font-weight", "height", "letter-spacing", "line-height", "margin", "max-height",
    "max-width", "overflow", "padding", "padding-left", "padding-right", "padding-top", "text-align", "text-decoration",
    "white-space", "width",
]


LIENS = {
    "mode": "tableau", "rien": "https://claude.ai/artifact/x#rien-au-2026-12-24", "maj": "https://claude.ai/artifact/x#portefeuille",
    "achat": "https://claude.ai/artifact/x#achat",
}
RAPPELS = {
    "mise_a_jour": {
        "genre": "mise_a_jour", "jour": "2026-12-01", "manque": ["des lignes pour environ 1\u00a0240\u00a0€"], "questions": [],
        "liens": LIENS, "ancien": True,
    },
    "incomplet": {"genre": "incomplet", "jour": "", "manque": ["le nom d'une ligne"], "questions": [], "liens": LIENS, "ancien": False},
    "pas_encore": {"genre": "pas_encore", "jour": "", "manque": [], "questions": [], "liens": LIENS, "ancien": False},
    "vide": {"genre": "vide", "jour": "2026-12-22", "manque": [], "questions": [], "liens": LIENS, "ancien": False},
    "questions": {
        "genre": "questions", "jour": "2026-12-23", "manque": [], "liens": LIENS, "ancien": True,
        "questions": ["Je lis 3 lignes, mais rien à l'écran ne permet de vérifier que tout y est.", "Ce relevé date du 1er octobre 2026."],
    },
}


class Controle(HTMLParser):
    """Vérifie que chaque balise ouverte est fermée, et garde les liens."""

    def __init__(self):
        super().__init__()
        self.pile = []
        self.liens = []

    def handle_starttag(self, balise, attributs):
        if balise not in BALISES_SEULES:
            self.pile.append(balise)
        attributs = dict(attributs)
        if balise == "a":
            self.liens.append(attributs["href"])
        for morceau in attributs.get("style", "").split(";"):
            propriete = morceau.split(":")[0].strip()
            if propriete and propriete != "opacity":  # « opacity » ne sert qu'à cacher l'aperçu, en double sécurité
                assert propriete in STYLES_PERMIS, f"Gmail retire « {propriete} »"

    def handle_endtag(self, balise):
        assert self.pile.pop() == balise, f"balise {balise} mal fermée"


def controler_page(page):
    """Les règles que tout mail doit respecter."""
    controle = Controle()
    controle.feed(page)
    assert controle.pile == []
    for adresse in controle.liens:
        assert adresse.startswith(("https://", "mailto:camille@example.com?subject=")), adresse
    texte = re.sub(r"<style.*?</style>|<[^>]+>", " ", page, flags=re.DOTALL)
    assert re.search(r"\b(None|nan|True|False)\b|%%|[{}]", texte) is None
    assert "<script" not in page
    assert len(page.encode("utf-8")) / 1024 < LIMITE_GMAIL_KO
    assert "pas un conseil en investissement" in texte
    return texte


def donnees_du_jour(reglages, avec_cours=True):
    """Les données du 24 décembre avec les fichiers d'exemple."""
    cours = {}
    if avec_cours:
        cours = lire_feuille_de_cours((DOSSIER / "exemples" / "cours.csv").read_text(encoding="utf-8"))
    portefeuille = lire_portefeuille(DOSSIER / "exemples" / "portefeuille-2-banque.txt")
    portefeuille["date_maj"] = "2026-12-01"
    return preparer(reglages, portefeuille, cours, journal_vide(), MOMENT)


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("branche", ["avec", "sans"])
@pytest.mark.parametrize("mise_en_page", ["aeree", "compacte"])
def test_newsletter(style, branche, mise_en_page):
    reglages = completer(lire_json(DOSSIER / "exemples" / f"reglages-{branche}-pea.json"))
    ecrire_valeur(reglages, "apparence.style", style)
    ecrire_valeur(reglages, "apparence.mise_en_page", mise_en_page)
    contenu = lire_json(DOSSIER / "redaction" / f"exemple-contenu-{branche}-pea.json")
    donnees = donnees_du_jour(reglages)
    texte = controler_page(composer_newsletter(creer_theme(reglages), donnees, contenu))
    for actualite in contenu["actualites"]:
        assert actualite["source_nom"] in texte
    assert ("TotalEnergies" in texte) == (branche == "avec")
    assert "+1,07\u00a0%" in texte  # le CAC 40 de la feuille de cours
    brut = texte_newsletter(donnees, contenu)
    assert "<" not in brut
    assert "None" not in brut
    assert contenu["actualites"][0]["source_url"] in brut
    assert (contenu["introduction"] in brut) == (style in ("lettre", "epure"))  # comme dans la page


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("branche", ["avec", "sans"])
def test_les_cours_disent_toujours_leur_date(style, branche):
    """Le 28 décembre, le DAX date du 23 et le reste du 24. Le style terminal ne disait rien, faute de place."""
    reglages = completer(lire_json(DOSSIER / "exemples" / f"reglages-{branche}-pea.json"))
    ecrire_valeur(reglages, "apparence.style", style)
    cours = lire_feuille_de_cours((DOSSIER / "exemples" / "cours.csv").read_text(encoding="utf-8"))
    for code, fiche in cours.items():
        jour = 24
        if code in ("INDEXDB:DAX", "EPA:TTE"):
            jour = 23
        cours[code] = {**fiche, "moment": datetime(2026, 12, jour, 14, 0, tzinfo=PARIS)}
        if code.startswith("INDEXSP") or code.startswith("INDEXNASDAQ"):
            cours[code]["moment"] = datetime(2026, 12, 24, 19, 0, tzinfo=PARIS)
    portefeuille = lire_portefeuille(DOSSIER / "exemples" / "portefeuille-2-banque.txt")
    portefeuille["date_maj"] = "2026-12-01"
    donnees = preparer(reglages, portefeuille, cours, journal_vide(), datetime(2026, 12, 28, 7, 5, tzinfo=PARIS))
    contenu = {"essentiel": ["Une phrase neutre."], "actualites": []}
    page = controler_page(composer_newsletter(creer_theme(reglages), donnees, contenu))
    brut = texte_newsletter(donnees, contenu)
    for texte in (page, brut):
        assert "Clôture du 24 décembre" in texte and "DAX (23/12)" in texte
        assert "CAC 40 (" not in texte and "S&P 500 (" not in texte
    if branche == "avec":
        assert "au 23/12" in page and "TotalEnergies : dernier cours le 23 décembre" in brut


def test_sans_aucun_cours_la_newsletter_reste_propre(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    contenu = lire_json(DOSSIER / "redaction" / "exemple-contenu-avec-pea.json")
    controler_page(composer_newsletter(creer_theme(reglages), donnees_du_jour(reglages, avec_cours=False), contenu))


def test_mode_sans_ia(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    donnees = donnees_du_jour(reglages)
    titres = [{"sujet": "Économie", "titres": [
        {"titre": "Un titre <b>piégé</b> & long", "url": "https://example.com/1", "source": "Le Journal", "date": "2026-12-23"},
    ]}]
    page = composer_newsletter(creer_theme(reglages), donnees, contenu_automatique(donnees, titres, journal_vide()))
    assert "<b>piégé</b>" not in page
    assert "Le CAC 40 gagne" in controler_page(page)


def test_le_texte_de_l_ia_n_est_jamais_interprete(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    contenu = copy.deepcopy(lire_json(DOSSIER / "redaction" / "exemple-contenu-avec-pea.json"))
    contenu["actualites"][0]["titre"] = "<img src=x onerror=alert(1)> Titre"
    contenu["actualites"][0]["source_url"] = 'https://example.com/"onmouseover="x'
    page = composer_newsletter(creer_theme(reglages), donnees_du_jour(reglages), contenu)
    assert "<img src=x" not in page
    assert '"onmouseover="' not in page


def test_petits_mails(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    donnees = donnees_du_jour(reglages)
    theme = creer_theme(reglages)
    alertes = [{
        "nom": "TotalEnergies", "code": "EPA:TTE", "variation": -6.2, "cours": 74.1, "veille": 79.03,
        "devise": "EUR", "heure": "14 h 05", "effet": -197.2, "poids": 35.6, "fort": True, "franchi": None, "pourquoi": "",
    }]
    assert "TotalEnergies" in controler_page(composer_alerte(theme, donnees, alertes))
    alertes[0].update({"variation": -1.2, "fort": False, "franchi": {"cle": "noter_sous", "prix": 75}, "pourquoi": "le <b>dividende</b>"})
    donnees["options"]["alertes.ma_regle"] = "j'attends deux jours"
    page = controler_page(composer_alerte(theme, donnees, alertes))
    texte = texte_alerte(donnees, alertes)
    for attendu in ("sous les 75", "j'attends deux jours", "Ta raison de l'avoir"):
        assert attendu in page and attendu in texte
    assert "le &lt;b&gt;dividende" in page  # ses mots, jamais du code
    for rappel in RAPPELS.values():
        controler_page(composer_rappel(theme, {**donnees, "rappel": rappel}))
    assert "bien" in controler_page(composer_test(theme, donnees, [("Quel style ?", "La lettre, bien sûr")]))


# ------------------------------------------ toutes les options, sur un PEA qui a déjà un historique

TUTOIEMENT = re.compile(r"\b(tu|toi|ton|ta|tes)\b", re.IGNORECASE)
SANS_ACTUALITE = {"essentiel": ["Une phrase neutre."], "actualites": []}


@pytest.fixture(scope="module")
def constructeur():
    """Le script du tableau de bord : on lui emprunte son PEA inventé, avec cinq semaines d'historique."""
    description = importlib.util.spec_from_file_location("construire", DOSSIER / "tableau-de-bord" / "construire.py")
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def newsletter_inventee(constructeur, edition="quotidienne", contenu=None, avec_pea=True, **options):
    """Une newsletter complète. Les options s'écrivent apparence__style="terminal"."""
    reglages = completer({"pea": {"a_un_pea": avec_pea}})
    for nom, valeur in options.items():
        ecrire_valeur(reglages, nom.replace("__", "."), valeur)
    donnees = constructeur.donnees_inventees(avec_pea, edition, copy.deepcopy(reglages))
    donnees["options"].update({"pea.comparaison": reglages["pea"]["comparaison"]})
    if contenu is None:
        contenu = constructeur.contenu_d_exemple(avec_pea, edition)
    page = composer_newsletter(creer_theme(reglages), donnees, contenu)
    return page, texte_newsletter(donnees, contenu), donnees


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("fond", list(FONDS))
@pytest.mark.parametrize("taille", ["normale", "tres_grande"])
@pytest.mark.parametrize("edition", ["quotidienne", "bilan"])
def test_toutes_les_apparences(constructeur, style, fond, taille, edition):
    page, brut, donnees = newsletter_inventee(
        constructeur, edition, apparence__style=style, apparence__fond=fond, apparence__taille_texte=taille,
        apparence__hausse_baisse="bleu_orange", rubriques__plafond=True, lecture__prenom="Camille",
    )
    texte = controler_page(page)
    assert "<!--" not in page  # les repères de l'aperçu ne partent jamais dans un vrai mail
    assert FONDS[fond]["fond"] in page
    for morceau in (
        "Ton PEA", "sans compter tes versements", "Le calendrier de tes lignes", "ETF Monde", "Depuis ta mise à jour", "Versements",
    ):
        assert morceau in texte and (morceau in brut or morceau.upper() in brut), morceau
    if edition == "bilan":
        assert "Ce qui a compté" in texte and "sur la semaine" in texte and "La semaine prochaine" in texte
    else:
        assert "sur la séance" in texte
    couleurs = set(re.findall(r"#[0-9A-Fa-f]{6}", page))
    assert couleurs & set(MOUVEMENTS[("bleu_orange", fond)])
    assert not couleurs & (set(MOUVEMENTS[("vert_rouge", fond)]) - set(MOUVEMENTS[("bleu_orange", fond)]))


@pytest.mark.parametrize("edition", ["quotidienne", "bilan"])
def test_vouvoiement_partout(constructeur, reglages_avec_pea, edition):
    page, brut, donnees = newsletter_inventee(constructeur, edition, SANS_ACTUALITE, lecture__tu_ou_vous="vous", rubriques__plafond=True)
    assert "Votre PEA" in page and "vos versements" in page
    assert TUTOIEMENT.search(controler_page(page)) is None
    assert TUTOIEMENT.search(brut) is None

    ecrire_valeur(reglages_avec_pea, "lecture.tu_ou_vous", "vous")
    reglages = completer(reglages_avec_pea)
    donnees = donnees_du_jour(reglages)
    donnees["note"] = {"jour": "2026-12-23", "confirme": False, "changements": ["LVMH n'y est plus"]}
    donnees["manque"] = ["le nombre de titres pour LVMH"]
    theme = creer_theme(reglages)
    alertes = [{"nom": "Essai", "code": "EPA:X", "variation": 6.2, "cours": 10, "veille": 9.4, "devise": "EUR", "heure": "14 h 05", "effet": 60, "poids": 12, "fort": True, "franchi": None, "pourquoi": ""}]
    mails = [composer_alerte(theme, donnees, alertes), composer_test(theme, donnees, [])]
    for suivi, rappel in zip(("complet", "partiel", "noms"), RAPPELS.values()):
        for mode in ("tableau", "mail", "mail_avec_pieces", "github", "ia"):
            complet = {**donnees, "suivi": suivi, "rappel": {**rappel, "liens": {**rappel["liens"], "mode": mode}}}
            mails += [composer_newsletter(theme, complet, SANS_ACTUALITE), composer_rappel(theme, complet)]
            assert TUTOIEMENT.search(texte_newsletter(complet, SANS_ACTUALITE)) is None
    for mail in mails:
        texte = controler_page(mail)
        assert TUTOIEMENT.search(texte) is None, TUTOIEMENT.search(texte)
    assert TUTOIEMENT.search(texte_alerte(donnees, alertes)) is None


@pytest.mark.parametrize("style", list(STYLES))
@pytest.mark.parametrize("edition", ["quotidienne", "bilan"])
def test_montants_masques(constructeur, style, edition):
    """Aucune somme en euros, ni dans la page, ni dans la version texte."""
    page, brut, donnees = newsletter_inventee(
        constructeur, edition, SANS_ACTUALITE, apparence__style=style, rubriques__montants=False, rubriques__calendrier=False,
        rubriques__plafond=True,
    )
    # Le dividende d'une action et un prix surveillé sont publics : on les retire pour chercher les sommes de la personne.
    donnees["echeances"] = []
    donnees["a_noter"] = []
    page = composer_newsletter(creer_theme(completer({"apparence": {"style": style}})), donnees, SANS_ACTUALITE)
    texte = controler_page(page)
    assert "ETF Monde. Une fois l'ordre passé" in texte  # l'achat régulier est rappelé sans son montant
    for version in (texte, texte_newsletter(donnees, SANS_ACTUALITE)):
        version = version.replace("\u00a0", " ")
        for exemple in ("acheté 5 titres à 98 €", "acheté 5 Air Liquide à 172 €"):
            version = version.replace(exemple, "")
        assert "€" not in version
    assert "+3,5\u00a0%" in texte  # le graphique reste, en pourcentage


def test_rubriques_coupees(constructeur):
    page, brut, donnees = newsletter_inventee(
        constructeur, rubriques__indices=False, rubriques__agenda=False, rubriques__mini_lecon=False, rubriques__graphique=False,
        rubriques__calendrier=False, rubriques__evolution=False, rubriques__repartition=False,
    )
    for morceau in ("Les marchés", "Au programme", "Déjà dans les cours", "sans compter", "Le calendrier", "Depuis ta mise à jour", "Poids"):
        assert morceau not in page, morceau
    for morceau in ("LES MARCHÉS", "AU PROGRAMME", "DÉJÀ DANS LES COURS", "sans compter", "LE CALENDRIER", "Depuis ta mise à jour"):
        assert morceau not in brut, morceau


def test_les_premiers_jours_annoncent_le_graphique(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    donnees = donnees_du_jour(reglages)
    assert "apparaîtra dans 2 newsletters" in composer_newsletter(creer_theme(reglages), donnees, SANS_ACTUALITE)
    ecrire_valeur(reglages, "rubriques.graphique", False)
    assert "apparaîtra" not in composer_newsletter(creer_theme(reglages), donnees_du_jour(reglages), SANS_ACTUALITE)


@pytest.mark.parametrize("jour,attendu", [(23, None), (24, "ferme à 14 h 05"), (25, "c'est Noël"), (31, "ferme à 14 h 05")])
def test_jours_particuliers(reglages_avec_pea, jour, attendu):
    reglages = completer(reglages_avec_pea)
    moment = datetime(2026, 12, jour, 7, 15, tzinfo=PARIS)
    donnees = preparer(reglages, lire_portefeuille(DOSSIER / "exemples" / "portefeuille-2-banque.txt"), {}, journal_vide(), moment)
    texte = controler_page(composer_newsletter(creer_theme(reglages), donnees, SANS_ACTUALITE)).replace("\u00a0", " ")
    brut = texte_newsletter(donnees, SANS_ACTUALITE)
    if attendu is None:
        assert "La Bourse de Paris ferme" not in texte and "est fermée" not in texte
    else:
        assert attendu in texte and attendu in brut


def test_valeurs_surveillees(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "pea.valeurs_suivies", [{"nom": "Une surveillée", "code": "INDEXDB:DAX"}])
    donnees = donnees_du_jour(reglages)
    assert "Une surveillée" in controler_page(composer_newsletter(creer_theme(reglages), donnees, SANS_ACTUALITE))
    assert "TES VALEURS SURVEILLÉES\nUne surveillée : " in texte_newsletter(donnees, SANS_ACTUALITE)


def test_le_pea_apres_l_actualite(constructeur):
    page = newsletter_inventee(constructeur)[0]
    assert page.index("Ton PEA") < page.index(">L'actualité<")
    page, brut, donnees = newsletter_inventee(constructeur, rubriques__pea_en_tete=False)
    assert page.index("sans compter tes versements") > page.index(">L'actualité<")
    assert brut.index("TON PEA") > brut.index("L'ACTUALITÉ")


@pytest.mark.parametrize("style", list(STYLES))
def test_un_mail_tres_long_part_quand_meme(constructeur, style):
    """Vingt minutes de lecture, douze actualités, très gros caractères, comparaison, et tout ce qui n'arrive que certains jours."""
    contenu = copy.deepcopy(constructeur.contenu_d_exemple(True, "quotidienne"))
    modele = contenu["actualites"][0]
    contenu["actualites"] = []
    for numero in range(12):
        actualite = dict(modele)
        actualite["titre"] = f"Une actualité au titre assez long pour tenir sur deux lignes {numero}"
        actualite["fait"] = "Une phrase de taille moyenne avec quelques chiffres comme 12,5 %. " * 12
        actualite["lecture"] = "Une explication qui prend son temps pour dire ce que ça change. " * 11
        contenu["actualites"].append(actualite)
    assert nombre_de_mots(contenu) > MOTS_PAR_DUREE[20]
    reglages = completer({
        "pea": {"a_un_pea": True, "comparaison": "monde"}, "lecture": {"en_parler": "claude"},
        "apparence": {"style": style, "taille_texte": "tres_grande"},
    })
    donnees = constructeur.donnees_inventees(True, "quotidienne", copy.deepcopy(reglages))
    page = composer_newsletter_legere(creer_theme(reglages), donnees, contenu)
    assert len(page.encode("utf-8")) <= POIDS_MAX
    assert page.count("https://claude.ai/new?q=") == 12
    texte = controler_page(page)
    assert "+3,5\u00a0%" in texte and "+2,1\u00a0%" in texte  # le graphique se simplifie, ses chiffres restent
    assert "allegement" not in donnees
    for morceau in ("Novembre en un coup d'œil", "Monde 45", "À noter", "Pour ton appel", "Noter mon achat"):
        assert morceau in texte, morceau  # rien ne disparaît
    corps = re.findall(r"<p style=\"([^\"]*)\"", page)
    assert len(corps) > 40


def test_un_mail_ordinaire_garde_tout_son_graphique(constructeur):
    reglages = completer({"pea": {"a_un_pea": True, "comparaison": "monde"}})
    donnees = constructeur.donnees_inventees(True, "quotidienne", copy.deepcopy(reglages))
    contenu = constructeur.contenu_d_exemple(True, "quotidienne")
    theme = creer_theme(reglages)
    assert composer_newsletter_legere(theme, donnees, contenu) == composer_newsletter(theme, donnees, contenu)


def test_un_point_sur_deux():
    assert un_sur_deux([0, 1, 2, 3, 4]) == [0, 2, 4]
    assert un_sur_deux([0, 1, 2, 3]) == [0, 1, 3]  # le premier et le dernier restent toujours
    assert un_sur_deux([5]) == [5]


def test_alerte_a_la_hausse_sans_montant(reglages_avec_pea):
    ecrire_valeur(reglages_avec_pea, "rubriques.montants", False)
    reglages = completer(reglages_avec_pea)
    alerte = {"nom": "Airbus", "code": "EPA:AIR", "variation": 6.2, "cours": 220, "veille": 207, "devise": "EUR", "heure": "11 h 05", "effet": 1300, "poids": 12, "fort": True, "franchi": None, "pourquoi": ""}
    texte = controler_page(composer_alerte(creer_theme(reglages), donnees_du_jour(reglages), [alerte])).replace("\u00a0", " ")
    assert "Airbus gagne 6,2 %" in texte
    assert "1 300" not in texte and "Elle pèse 12 % de ton PEA" in texte
    donnees = {**donnees_du_jour(reglages), "suivi": "partiel"}
    texte = controler_page(composer_alerte(creer_theme(reglages), donnees, [alerte])).replace("\u00a0", " ")
    assert "12 % des lignes que je connais" in texte and "de ton PEA" not in texte


def contraste(couleur, fond):
    """Rapport de contraste entre deux couleurs."""
    clartes = sorted([luminosite(couleur), luminosite(fond)])
    return (clartes[1] + 0.05) / (clartes[0] + 0.05)


@pytest.mark.parametrize("fond", list(FONDS))
@pytest.mark.parametrize("couleur", list(COULEURS))
@pytest.mark.parametrize("mouvements", ["vert_rouge", "bleu_orange"])
def test_tout_est_lisible_sur_les_deux_fonds(fond, couleur, mouvements):
    theme = creer_theme(completer({"apparence": {"fond": fond, "couleur": couleur, "hausse_baisse": mouvements}}))
    for nom in ("encre", "gris", "accent", "hausse", "baisse"):
        assert contraste(theme[nom], theme["fond"]) >= 4.5, nom
        assert contraste(theme[nom], theme["claire"]) >= 4.5, nom  # les encadrés
    for nom in ("bande_hausse", "bande_baisse"):
        assert contraste(theme[nom], theme["bande"]) >= 4.5, nom
    for nom in ("barre_hausse", "barre_baisse", "contexte"):
        assert contraste(theme[nom], theme["fond"]) >= 3, nom


def test_un_accent_reste_lisible_sur_fond_sombre():
    for couleur in ("#000000", "#7F7F7F", "#0000FF", "#8B0000", "#5A3E8C"):
        assert contraste(accent_sur_fond_sombre(couleur), FONDS["sombre"]["fond"]) >= 4.5


@pytest.mark.parametrize("couleur", ["#FFFF00", "#FFFFFF", "#7FD6A4", "#5A3E8C", "#000000"])
def test_couleur_personnelle_toujours_lisible(couleur):
    assert contraste_avec_blanc(rendre_lisible(couleur)) >= 5.5


def test_couleurs_proposees_lisibles():
    for couleur in COULEURS.values():
        assert contraste_avec_blanc(couleur) >= 5.5


def test_en_parler_avec_son_ia(constructeur):
    """Un lien par actualité, vers l'assistant choisi. La question contient le titre et la source, rien sur le PEA."""
    contenu = constructeur.contenu_d_exemple(True, "quotidienne")
    for choix, adresse, autre in (("claude", "https://claude.ai/new?q=", "chatgpt.com"), ("chatgpt", "https://chatgpt.com/?prompt=", "claude.ai/new")):
        reglages = completer({"pea": {"a_un_pea": True}, "lecture": {"en_parler": choix}})
        donnees = constructeur.donnees_inventees(True, "quotidienne", copy.deepcopy(reglages))
        page = composer_newsletter(creer_theme(reglages), donnees, contenu)
        controler_page(page)
        questions = re.findall(re.escape(adresse) + r'([^"]+)"', page)
        assert len(questions) == len(contenu["actualites"]) and autre not in page
        for question, actualite in zip(questions, contenu["actualites"], strict=True):
            lue = unquote(question)
            assert actualite["titre"] in lue and lue.endswith(actualite["source_url"])
            assert "PEA" not in lue and "€" not in lue
    reglages = completer({"pea": {"a_un_pea": True}})
    donnees = constructeur.donnees_inventees(True, "quotidienne", copy.deepcopy(reglages))
    assert "En parler avec" not in composer_newsletter(creer_theme(reglages), donnees, contenu)


def test_repondre_au_mail_seulement_si_quelqu_un_lit(constructeur, monkeypatch):
    """L'invitation à répondre n'apparaît que si l'IA lit la boîte de la personne."""
    for mode, depot, attendu in (("mail_perso", "", True), ("resend", "", False), ("mail_perso", "camille/ma-copie", False)):
        monkeypatch.setenv("GITHUB_REPOSITORY", depot)
        reglages = completer({"pea": {"a_un_pea": True}, "envoi": {"mode": mode, "adresse": "camille@example.com"}})
        donnees = donnees_du_jour(reglages)
        contenu = constructeur.contenu_d_exemple(True, "quotidienne")
        assert ("Réponds à ce mail" in composer_newsletter(creer_theme(reglages), donnees, contenu)) is attendu
        assert ("Réponds à ce mail" in texte_newsletter(donnees, contenu)) is attendu
        assert "Réponds à ce mail" not in composer_test(creer_theme(reglages), donnees, [])
