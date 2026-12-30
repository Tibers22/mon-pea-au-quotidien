"""La page ouverte hors de Claude : l'onglet « Installer », les trois chemins, et le site public qui la sert."""

import functools
import json
import shutil
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest
from test_depot import charger_script
from test_tableau_de_bord import DOSSIER, navigateur, ouvrir  # noqa: F401

from moteur import DEPOT, PAGE_D_ESSAI
from moteur.importation import importer
from moteur.reglages import charger_questions, completer, lire_reglages, lire_valeur, verifier, verifier_reponse

COPIE = "https://github.com/camille/ma-newsletter"
# Le presse-papiers et GitHub, tels que la page les voit. Une copie dont le nom contient « publique » est publique.
DEHORS = """
    globalThis.COPIE = '';
    document.addEventListener('copy', () => { globalThis.COPIE = document.activeElement.value ?? String(getSelection()); }, true);
    navigator.clipboard.writeText = async (texte) => { globalThis.COPIE = texte; };
    globalThis.DEMANDES = [];
    globalThis.fetch = async (adresse) => { DEMANDES.push(adresse); const publique = adresse.includes('publique'); return { ok: publique, json: async () => ({ private: false }) }; };
"""


def hors_de_claude(navigateur, avec_pea=True, **options):  # noqa: F811
    page = ouvrir(navigateur, reliee=False, avant=DEHORS, **options)
    page.context.route("https://github.com/**", lambda route: route.fulfill(status=200, body="<title>GitHub</title>"))
    if avec_pea is not None:
        page.locator(f'[data-question="pea.a_un_pea"] label:has-text("{"Oui" if avec_pea else "Non"}")').click()
    return page


def choisir(page, voie):
    page.click("#onglet-installer")
    page.locator(f"#avec-{voie}").check(force=True)


def ajouter_une_ligne(page):
    page.click("#onglet-portefeuille")
    page.locator('#facons >> text=Ligne par ligne').click()
    page.fill("#saisie-nom", "TotalEnergies")
    page.fill("#saisie-quantite", "20")
    page.fill("#saisie-prix", "55,30")
    page.click("#ajouter-ligne")


def remplir(page, identifiant, valeur):
    page.fill(f'[id="{identifiant}"]', valeur)
    page.locator(f'[id="{identifiant}"]').press("Tab")


def test_installer_remplace_l_historique_hors_de_claude(navigateur):  # noqa: F811
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}}, adresse="#installer")
    assert page.locator("#onglet-installer").is_hidden() and page.locator("#historique").is_visible()  # avec Claude, tout est déjà installé
    assert page.locator("#avis").is_hidden() and page.locator("#mes-donnees").is_visible()

    page = hors_de_claude(navigateur, avec_pea=None)
    assert "Rien n'est envoyé" in page.inner_text("#avis") and page.locator(f'#avis a[href="{DEPOT}"]').is_visible()
    page.click("text=L'installer")
    assert page.locator("#installer").is_visible() and page.locator("#mes-donnees").is_visible()
    assert page.locator("#avis").is_hidden() and page.locator("#onglet-historique").is_hidden()
    assert page.locator("#voie-ia").is_hidden() and page.locator("#voie-github").is_hidden()  # rien tant que la personne n'a pas choisi
    assert hors_de_claude(navigateur, avec_pea=None, adresse="#installer").locator("#installer").is_visible()
    assert page.erreurs == []


@pytest.mark.parametrize("voie,site", [("claude", "claude.ai"), ("chatgpt", "chatgpt.com")])
def test_le_lien_vers_l_ia_emporte_les_choix_et_rien_de_personnel(navigateur, tmp_path, voie, site):  # noqa: F811
    page = hors_de_claude(navigateur)
    page.locator(".vignette >> text=Le terminal").click()
    page.locator('[data-question="envoi.jours"] label:has-text("Tous les jours")').click()
    for pli in page.locator("#formulaire .plus summary").all():
        pli.click()
    remplir(page, "envoi.adresse", "camille@example.com")
    remplir(page, "lecture.prenom", "Camille")
    remplir(page, "actualites.envies", "Plus de semi-conducteurs")
    remplir(page, "apparence.titre", "La Bourse de Camille")
    ajouter_une_ligne(page)
    remplir(page, "pea.versements", "12 345")
    choisir(page, voie)

    lien = urlsplit(page.get_attribute("#ouvrir-l-ia", "href"))
    assert lien.netloc == site and len(page.get_attribute("#ouvrir-l-ia", "href")) < 2000
    demande = parse_qs(lien.query)["q"][0]
    assert demande.startswith(f"Installe ce projet pour moi : {DEPOT}. Suis le fichier AGENTS.md du dépôt.")
    choisis = json.loads(demande[demande.index("{"):])
    assert choisis == {"apparence": {"style": "terminal"}, "envoi": {"jours": "tous"}, "pea": {"a_un_pea": True}}
    for secret in ("camille", "semi", "TotalEnergies", "12345", "12 345"):
        assert secret.lower() not in demande.lower()
    assert "ne sont pas dans le lien" in page.inner_text("#voie-ia").replace("\u00a0", " ")

    # Le reste se copie à part, et le programme sait le relire tel quel.
    page.click("#copier-le-reste")
    page.wait_for_function("() => globalThis.COPIE")
    recu = tmp_path / "colle.txt"
    recu.write_text(page.evaluate("() => COPIE"), encoding="utf-8")
    assert importer([recu], tmp_path) == ["reglages", "portefeuille"]
    reglages = lire_reglages(tmp_path / "reglages.json")
    assert verifier(reglages) == []
    assert lire_valeur(reglages, "lecture.prenom") == "Camille" and lire_valeur(reglages, "pea.versements") == 12345
    assert json.loads((tmp_path / "portefeuille.json").read_text(encoding="utf-8"))["lignes"][0]["code"] == "EPA:TTE"
    assert page.erreurs == []


def test_sans_rien_changer_la_demande_reste_simple(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur, avec_pea=None)
    choisir(page, "claude")
    demande = parse_qs(urlsplit(page.get_attribute("#ouvrir-l-ia", "href")).query)["q"][0]
    assert demande == f"Installe ce projet pour moi : {DEPOT}. Suis le fichier AGENTS.md du dépôt."
    assert page.locator("#copier-le-reste").count() == 0


def test_tout_ce_qui_voyage_dans_un_lien_est_accepte_par_le_programme(navigateur):  # noqa: F811
    """Chaque choix possible de chaque question, un par un : la valeur du lien passe le contrôle du moteur."""
    page = hors_de_claude(navigateur)
    questions = {question["id"]: question for question in charger_questions()}
    for style in ("terminal", "quotidien", "epure"):
        page.locator(f'[id="apparence.style-{style}"]').check(force=True)
    page.locator('[id="rubriques.indices"]').uncheck(force=True)
    page.locator('[id="envoi.jours-choisis"]').check(force=True)
    page.locator('[id="envoi.jours_choisis-mardi"]').check(force=True)
    remplir(page, "envoi.heure", "18:30")
    choisir(page, "claude")
    demande = parse_qs(urlsplit(page.get_attribute("#ouvrir-l-ia", "href")).query)["q"][0]
    choisis = json.loads(demande[demande.index("{"):])
    assert choisis["rubriques"] == {"indices": False} and choisis["envoi"]["heure"] == "18:30" and "mardi" in choisis["envoi"]["jours_choisis"]
    for groupe, reponses in choisis.items():
        for nom, valeur in reponses.items():
            assert verifier_reponse(questions[f"{groupe}.{nom}"], valeur) is None


def test_le_chemin_sans_ia(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur)
    choisir(page, "github")
    creation = urlsplit(page.get_attribute("#creer-la-copie", "href"))
    assert parse_qs(creation.query) == {"template_owner": ["Tibers22"], "template_name": ["mon-pea-au-quotidien"], "name": ["ma-newsletter"], "visibility": ["private"]}
    assert page.locator("#portefeuille-vide").is_visible() and page.locator("#portefeuille-rempli").is_hidden()

    # Tant que la copie n'est pas connue, les boutons expliquent ce qui manque.
    ranger = page.locator('.etapes [data-ranger="reglages"]')
    ranger.click()
    assert "nom d'utilisateur GitHub" in page.inner_text("#retour-github") and page.evaluate("() => COPIE") == ""
    page.fill("#copie-github", " camille ")
    page.locator("#copie-github").press("Tab")
    assert page.input_value("#copie-github") == COPIE and page.evaluate("() => DEMANDES") == ["https://api.github.com/repos/camille/ma-newsletter"]
    ranger.click()
    assert "Écris d'abord ton adresse mail" in page.inner_text("#retour-github")
    page.fill("#adresse-github", "camille@")
    page.locator("#adresse-github").press("Tab")
    assert "ne semble pas complète" in page.inner_text("#erreur-adresse-github")
    page.fill("#adresse-github", "camille@example.com")
    page.locator("#adresse-github").press("Tab")
    assert page.input_value('[id="envoi.adresse"]') == "camille@example.com"  # le même réglage, à deux endroits

    ajouter_une_ligne(page)
    page.click("#onglet-installer")
    adresses = {}
    for quoi in ("portefeuille", "reglages"):
        with page.context.expect_page() as onglet:
            page.locator(f'.etapes [data-ranger="{quoi}"]').click()
        adresses[quoi] = onglet.value.url
        onglet.value.close()
        copie = json.loads(page.evaluate("() => COPIE"))
        assert "Commit changes" in page.inner_text("#retour-github")
        if quoi == "portefeuille":
            assert copie["lignes"][0]["quantite"] == 20
        else:
            assert verifier(completer(copie)) == [] and copie["alertes"]["moteur"] == "github" and copie["envoi"]["adresse"] == "camille@example.com"
    assert adresses == {quoi: f"{COPIE}/new/main/mes-donnees?filename={quoi}.json" for quoi in ("portefeuille", "reglages")}

    liens = page.locator("#voie-github a[href]").evaluate_all("(tous) => tous.map((lien) => lien.href)")
    for fin in ("/settings/secrets/actions/new", "/actions/workflows/newsletter.yml", "/actions/workflows/operation.yml", "/edit/main/mes-donnees/reglages.json", "/settings"):
        assert COPIE + fin in liens
    for lien in page.locator("#installer a[href]").all():
        assert lien.get_attribute("href").startswith("https://") and lien.get_attribute("rel") == "noopener"
    page.click("#copier-lignes-cours")
    page.wait_for_function("() => COPIE.includes('EPA:TTE')")
    assert "TotalEnergies\tEPA:TTE\tportefeuille" in page.evaluate("() => COPIE")

    page.reload()  # la page se souvient du chemin et de la copie
    page.wait_for_timeout(300)
    page.click("#onglet-installer")
    assert page.input_value("#copie-github") == COPIE and page.locator("#voie-github").is_visible()
    assert page.erreurs == []


def test_une_copie_publique_est_refusee_tout_de_suite(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur)
    ajouter_une_ligne(page)
    choisir(page, "github")
    page.fill("#copie-github", "https://github.com/camille/copie-publique")
    page.locator("#copie-github").press("Tab")
    page.wait_for_selector("text=Cette copie est publique")
    assert page.locator("#voie-github [data-github][href]").count() == 0  # aucun bouton ne mène plus à cette copie
    page.locator('.etapes [data-ranger="portefeuille"]').click()
    assert "Passe d'abord ta copie en privé" in page.inner_text("#retour-github") and page.evaluate("() => COPIE") == ""
    page.fill("#copie-github", "camille/ma-newsletter")
    page.locator("#copie-github").press("Tab")
    page.wait_for_timeout(100)
    assert "C'est noté" in page.inner_text("#etat-de-la-copie") and page.locator("#voie-github [data-github][href]").count() > 5
    assert page.erreurs == []


def test_la_cle_d_envoi_suit_la_messagerie(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur, avec_pea=False)
    choisir(page, "github")
    zone = page.locator("#cle-d-envoi")
    assert "MAIL_MOT_DE_PASSE" in zone.inner_text() and "juste au-dessus" not in zone.inner_text()
    for adresse, attendu in (("camille@hotmail.fr", "Outlook et Hotmail"), ("camille@orange.fr", "le plus simple est Resend"), ("camille@gmail.com", None)):
        page.fill("#adresse-github", adresse)
        page.locator("#adresse-github").press("Tab")
        if attendu:
            assert attendu in zone.inner_text()
        else:
            assert "juste au-dessus" not in zone.inner_text()
    page.locator('[id="envoi.mode-resend"]').check(force=True)
    assert "RESEND_CLE" in zone.inner_text() and "camille@gmail.com" in zone.inner_text()
    page.locator('[id="envoi.mode-brevo"]').check(force=True)
    assert "BREVO_CLE" in zone.inner_text() and "BREVO_EXPEDITEUR" in zone.inner_text()
    assert page.locator('.etapes li:has-text("Range ton portefeuille")').is_hidden()  # sans PEA, il n'y a que trois étapes
    assert page.erreurs == []


def test_sans_ia_les_alertes_reviennent_a_github(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur)
    page.click("#onglet-alertes")
    assert page.locator('[data-question="alertes.moteur"]').is_visible()
    choisir(page, "github")
    page.click("#onglet-alertes")
    assert page.locator('[data-question="alertes.moteur"]').is_hidden()
    assert "Rien de plus à installer" in page.inner_text("#mode-emploi-alertes")


def test_tout_effacer_hors_de_claude_dit_la_verite(navigateur):  # noqa: F811
    page = hors_de_claude(navigateur)
    choisir(page, "github")
    page.fill("#copie-github", "camille")
    page.locator("#copie-github").press("Tab")
    page.click("#tout-effacer")
    assert "continuera de partir" in page.inner_text("#retour-donnees")
    page.click("#tout-effacer")
    page.wait_for_selector("text=C'est effacé de ce navigateur.")
    assert page.evaluate("() => Object.keys(localStorage).filter((nom) => nom.startsWith('mon-pea'))") == []
    assert page.locator("#voie-github").is_hidden() and page.input_value("#copie-github") == ""


@pytest.mark.parametrize("largeur", [320, 390, 641, 961, 1440])
def test_l_onglet_installer_ne_deborde_pas(navigateur, largeur):  # noqa: F811
    page = hors_de_claude(navigateur, largeur=largeur)
    for voie in ("claude", "chatgpt", "github"):
        choisir(page, voie)
        assert page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth") <= 0, voie
    assert page.erreurs == []


def test_l_adresse_de_la_copie():
    if shutil.which("node") is None:
        pytest.skip("node n'est pas installé")
    essais = {
        "camille": COPIE, " @camille ": COPIE, "camille/autre-nom": "https://github.com/camille/autre-nom", COPIE: COPIE, COPIE + ".git": COPIE,
        COPIE + "/tree/main/moteur?x=1#y": COPIE, "github.com/camille/ma-newsletter": COPIE, "www.github.com/camille": COPIE,
        "camille@example.com": "", "": "", "deux mots": "", "-camille": "",
    }
    code = "const m=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(m.adresseDeLaCopie)))"
    commande = ["node", "-e", code, str(DOSSIER / "tableau-de-bord" / "installer.js"), json.dumps(list(essais))]
    assert json.loads(subprocess.run(commande, capture_output=True, text=True, check=True).stdout) == list(essais.values())


# ------------------------------------------------------------------------ le site public

@pytest.fixture(scope="module")
def site(tmp_path_factory):
    """La page d'essai, servie comme le fera GitHub Pages."""
    racine = tmp_path_factory.mktemp("site")
    charger_script(DOSSIER / "tableau-de-bord" / "fabriquer_le_site.py").fabriquer(racine / "mon-pea-au-quotidien")

    class Serveur(SimpleHTTPRequestHandler):
        def log_message(self, *arguments):
            pass

    serveur = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Serveur, directory=str(racine)))
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    yield racine / "mon-pea-au-quotidien", f"http://127.0.0.1:{serveur.server_port}/mon-pea-au-quotidien/"
    serveur.shutdown()


def test_le_site_public_ne_demande_rien_ailleurs(navigateur, site):  # noqa: F811
    _, adresse = site
    page = navigateur.new_page()
    ailleurs, plaintes = [], []
    page.on("request", lambda demande: ailleurs.append(demande.url) if not demande.url.startswith((adresse, "data:")) else None)
    page.on("console", lambda message: plaintes.append(message.text) if message.type in ("error", "warning") else None)
    page.on("pageerror", lambda erreur: plaintes.append(str(erreur)))
    page.goto(adresse)
    page.wait_for_timeout(500)
    page.locator('[data-question="pea.a_un_pea"] label:has-text("Oui")').click()
    for onglet in ("portefeuille", "alertes", "installer", "reglages"):
        page.click(f"#onglet-{onglet}")
    assert "Bonjour" in page.evaluate("() => document.getElementById('papier').shadowRoot.textContent")
    polices = page.evaluate("() => [...document.fonts].filter((police) => police.status === 'loaded').map((police) => police.family)")
    assert "Libre Franklin" in polices and "Spectral" in polices
    assert ailleurs == [] and plaintes == []
    envoi = page.evaluate("() => fetch('https://example.com/').then(() => 'parti', () => 'refusé')")
    assert envoi == "refusé" and any("Content Security Policy" in plainte for plainte in plaintes)  # le navigateur l'interdit
    page.close()


def test_le_site_public_se_presente_aux_reseaux_sociaux(site):
    dossier, _ = site
    page = (dossier / "index.html").read_text(encoding="utf-8")
    assert f'<meta property="og:image" content="{PAGE_D_ESSAI}partage.png">' in page and f'<link rel="canonical" href="{PAGE_D_ESSAI}">' in page
    assert "fonts.googleapis.com" not in page and "claude:search" not in page
    entete = (dossier / "partage.png").read_bytes()[:24]
    assert (int.from_bytes(entete[16:20], "big"), int.from_bytes(entete[20:24], "big")) == (1200, 630)
    noms = []
    for chemin in dossier.rglob("*"):
        if chemin.is_file():
            noms.append(chemin.relative_to(dossier).as_posix())
    assert sorted(noms) == [
        "index.html", "partage.png", "polices/LICENCE-libre-franklin.txt", "polices/LICENCE-spectral.txt",
        "polices/libre-franklin.woff2", "polices/spectral-600.woff2", "polices/spectral-700.woff2",
    ]
