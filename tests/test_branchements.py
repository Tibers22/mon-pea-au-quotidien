"""Les boutons du tableau de bord reliés à Claude, dans un vrai navigateur, avec de faux connecteurs."""

import json
import re
import shutil
import subprocess

import pytest
from conftest import DOSSIER
from test_nouveautes import SUIVANTE, depot_en_avance  # noqa: F401
from test_tableau_de_bord import HEURE_FIXE, lire_base, navigateur, ouvrir  # noqa: F401

from moteur import DEPOT, VERSION
from moteur.nouveautes import plus_recente, preparer_l_installation
from moteur.outils import lire_date
from moteur.paquet import remplir_la_consigne

ADRESSE = "camille@example.com"
TABLEAU = "https://claude.ai/artifact/abc"
FEUILLE = "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdefgh"
AVEC_CONNECTEURS = HEURE_FIXE + "globalThis.CONNECTEURS = true;"  # le jeudi 24 décembre 2026, à 9 h


def installation(envoi=None, **etat):
    """La base d'une personne qui a tout installé."""
    return {
        "reglages/actuels": {
            "pea": {"a_un_pea": True}, "envoi": {"adresse": ADRESSE, **(envoi or {})},
            "liens": {"tableau_de_bord": TABLEAU, "feuille_de_cours": f"https://docs.google.com/spreadsheets/d/{FEUILLE}/edit"},
        },
        "systeme/etat": {"newsletter_active": True, "cron": "57 6 * * 1-5", "tache": "trig_a", "slug": "abc-123", "version": f"v{VERSION}", **etat},
    }


def appels(page):
    return page.evaluate("() => APPELS")


def refuser(page, outil, code, message="refus simulé"):
    page.evaluate("([outil, code, message]) => { globalThis.REFUS = { ...globalThis.REFUS, [outil]: { code, message } }; }", [outil, code, message])


def accepter(page):
    page.evaluate("() => { globalThis.REFUS = {}; }")


# ------------------------------------------------------------------ le mail de test

def test_envoyer_un_mail_de_test(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation(), avant=AVEC_CONNECTEURS)
    page.click("#envoyer-test")
    page.wait_for_selector("text=Envoyé à camille@example.com")
    (appel,) = appels(page)
    assert (appel["server"], appel["tool"]) == ("Gmail", "send_message")
    assert appel["input"]["to"] == [ADRESSE]
    assert appel["input"]["subject"] == "Le Quotidien PEA : mail de test"  # la tâche planifiée ignore cet objet
    assert "Si tu lis ce mail" in appel["input"]["htmlBody"]
    assert page.erreurs == []


@pytest.mark.parametrize("code,attendu,avec_lien", [
    ("server_not_connected", "Gmail n'est pas relié à Claude", True),
    ("needs_reauth", "Gmail demande de te reconnecter", True),
    ("approval_required", "Clique de nouveau et accepte", False),
    ("not_in_manifest", "Clique de nouveau et accepte", False),
    ("blocked_by_policy", "Regarde ses autorisations", True),
    ("rate_limited", "Attends une minute", False),
    ("tool_error", "Gmail a répondu par une erreur : refus simulé", False),
    ("server_unavailable", "regarde ta boîte avant de réessayer", False),
    ("un_code_inconnu", "regarde ta boîte avant de réessayer", False),
])
def test_chaque_refus_dit_quoi_faire(navigateur, code, attendu, avec_lien):  # noqa: F811
    page = ouvrir(navigateur, installation(), avant=AVEC_CONNECTEURS)
    refuser(page, "send_message", code)
    page.click("#envoyer-test")
    page.wait_for_selector(".message.echec")
    message = page.locator(".message.echec")
    assert attendu in message.inner_text()
    assert (message.locator("a").count() == 1) is avec_lien
    assert page.locator("#envoyer-test").is_enabled()  # on peut réessayer
    assert page.erreurs == []


def test_sans_adresse_ou_sans_connecteur(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation({"adresse": ""}), avant=AVEC_CONNECTEURS)
    page.click("#envoyer-test")
    assert "Écris d'abord ton adresse" in page.inner_text("#branchement") and appels(page) == []
    page = ouvrir(navigateur, installation(), avant=HEURE_FIXE)
    page.click("#envoyer-test")
    page.wait_for_selector("text=Ouvre-la dans Claude")


# ---------------------------------------------------------- l'horaire de la tâche planifiée

def test_changer_l_heure_change_vraiment_la_tache(navigateur):  # noqa: F811
    contenu = installation()
    contenu["reglages/actuels"]["installation"] = {"autre_boite": True}  # posé par l'IA : la page n'y touche pas
    page = ouvrir(navigateur, contenu, avant=AVEC_CONNECTEURS)
    page.locator('[id="envoi.heure"]').fill("08:00")
    page.locator('[id="envoi.heure"]').press("Tab")
    page.locator('[data-question="envoi.bilan"] >> text=Le samedi').click()
    page.wait_for_selector("text=C'est fait : la newsletter arrive du lundi au samedi, vers 8 h.")
    (appel,) = appels(page)  # deux changements à la suite, une seule demande
    assert (appel["server"], appel["tool"]) == ("Claude Code Remote", "update_trigger")
    assert appel["input"] == {"trigger_id": "trig_a", "cron_expression": "CRON_TZ=Europe/Paris 42 7 * * 1,2,3,4,5,6"}
    assert lire_base(page, "systeme/etat")["cron"] == "42 7 * * 1,2,3,4,5,6"
    page.wait_for_function("() => BASE.get('reglages/actuels').envoi.bilan === 'samedi'")
    assert lire_base(page, "reglages/actuels")["installation"] == {"autre_boite": True}
    assert page.locator("#avis").is_hidden()
    page.click("#annuler")  # et dans l'autre sens
    page.click("#annuler")
    page.wait_for_function("() => BASE.get('systeme/etat').cron === '57 6 * * 1-5'")
    assert page.erreurs == []


def test_un_refus_laisse_un_bouton_pour_reessayer(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation(), avant=AVEC_CONNECTEURS)
    refuser(page, "update_trigger", "approval_required")
    page.locator('[id="envoi.heure"]').fill("08:00")
    page.locator('[id="envoi.heure"]').press("Tab")
    page.wait_for_selector(".message.echec")
    assert "pas encore appliqué" in page.inner_text("#avis")
    assert lire_base(page, "systeme/etat")["cron"] == "57 6 * * 1-5"
    accepter(page)
    page.locator("#avis >> text=Appliquer cet horaire").click()
    page.wait_for_function("() => BASE.get('systeme/etat').cron === '42 7 * * 1-5'")
    assert page.locator("#avis").is_hidden() and page.erreurs == []


def test_claude_peut_demander_une_confirmation_de_plus(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation({"heure": "08:00"}), avant=AVEC_CONNECTEURS)
    refuser(page, "update_trigger", "tool_error", "refused: retry with ask_owner=true")
    page.click("#appliquer-horaire")
    page.wait_for_selector("text=C'est fait")
    assert [appel["input"].get("ask_owner") for appel in appels(page)] == [None, True]


def test_une_tache_disparue(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation({"heure": "08:00"}), avant=AVEC_CONNECTEURS)
    refuser(page, "update_trigger", "tool_error", "trigger not found")
    page.click("#appliquer-horaire")
    page.wait_for_selector("text=Je ne trouve plus la tâche planifiée")
    lien = page.locator(".message.echec a").get_attribute("href")
    assert lien.startswith("https://claude.ai/new?q=Recr%C3%A9e%20la%20t%C3%A2che")


def test_le_mail_mene_au_bouton(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation({"heure": "08:00"}), avant=AVEC_CONNECTEURS, adresse="#horaire")
    assert page.locator("#reglages").is_visible() and "pas encore appliqué" in page.inner_text("#avis")


def test_arreter_puis_reprendre(navigateur):  # noqa: F811
    contenu = installation(tache_alertes="trig_b")
    page = ouvrir(navigateur, contenu, avant=AVEC_CONNECTEURS)
    page.click("#arreter")
    page.wait_for_selector("text=Plus aucun mail ne partira")
    assert [(a["input"]["trigger_id"], a["input"]["enabled"]) for a in appels(page)] == [("trig_a", False), ("trig_b", False)]
    assert lire_base(page, "systeme/etat")["newsletter_active"] is False
    assert page.inner_text("#prochain").startswith("Newsletter arrêtée")
    page.click("#reprendre")
    page.wait_for_selector("text=C'est reparti.")
    assert lire_base(page, "systeme/etat")["newsletter_active"] is True
    assert page.inner_text("#prochain").startswith("Prochain mail")
    assert page.erreurs == []


def test_recevoir_une_newsletter_maintenant(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation(), avant=AVEC_CONNECTEURS)
    page.click("#recevoir-maintenant")
    page.wait_for_selector("text=arrive dans dix à vingt minutes")
    assert lire_base(page, "systeme/demande") == {"quoi": "maintenant", "le": "2026-12-24T08:00:00.000Z"}
    assert appels(page) == [{"server": "Claude Code Remote", "tool": "fire_trigger", "input": {"trigger_id": "trig_a"}}]
    deja = {**installation(), "journal/2026-12-24": {"date": "2026-12-24", "objet": "Parue", "actualites": [], "alertes": []}}
    page = ouvrir(navigateur, deja, avant=AVEC_CONNECTEURS)
    assert page.locator("#recevoir-maintenant").is_disabled()
    assert "Celle d'aujourd'hui est déjà partie." in page.inner_text("#branchement")


def test_avant_la_fin_de_l_installation_pas_de_bouton_inutile(navigateur):  # noqa: F811
    page = ouvrir(navigateur, {"reglages/actuels": {"pea": {"a_un_pea": True}}}, avant=AVEC_CONNECTEURS)
    assert page.locator("#envoyer-test").is_visible() and page.locator("#tache").count() == 0


@pytest.mark.parametrize("envoi,journal,attendu", [
    ({}, None, "Enregistré. Pris en compte dans la newsletter de vendredi 25 décembre."),  # 9 h : celle du jour est passée
    ({"heure": "09:10"}, None, "Enregistré. Pris en compte dans la newsletter de vendredi 25 décembre."),  # la tâche a déjà commencé
    ({"heure": "18:30"}, None, "Enregistré. Pris en compte dans la newsletter d'aujourd'hui."),
    ({"heure": "18:30"}, "2026-12-24", "Enregistré. Pris en compte dans la newsletter de vendredi 25 décembre."),  # reçue plus tôt à la demande
    ({"jours": "bourse", "bilan": "samedi"}, None, "Enregistré. Pris en compte dans le bilan de samedi 26 décembre."),
    ({"reprise": "2027-01-04"}, None, "Enregistré. Pris en compte dans la newsletter de lundi 4 janvier."),
])
def test_la_page_dit_quelle_newsletter_en_tiendra_compte(navigateur, envoi, journal, attendu):  # noqa: F811
    contenu = installation(envoi, cron="")
    if journal:
        contenu[f"journal/{journal}"] = {"date": journal, "objet": "Parue", "actualites": [], "alertes": []}
    page = ouvrir(navigateur, contenu, avant=HEURE_FIXE)
    page.locator(".segments >> text=Compacte").click()
    page.wait_for_timeout(900)
    assert page.inner_text("#texte-etat") == attendu


# --------------------------------------------------------------- une nouvelle version

@pytest.fixture(scope="module")
def nouvelle(tmp_path_factory, depot_en_avance):  # noqa: F811
    """Les documents que la tâche planifiée range dans la base, fabriqués par le vrai programme."""
    if shutil.which("git") is None:
        pytest.skip("git n'est pas installé")
    contexte = pytest.MonkeyPatch()
    contexte.setenv("NEWSLETTER_DEPOT", str(depot_en_avance))
    fichiers = preparer_l_installation(plus_recente(), tmp_path_factory.mktemp("nouvelle"), lire_date("2026-12-24"))
    contexte.undo()
    documents = {}
    for nom, chemin in fichiers.items():
        documents[nom] = json.loads(open(chemin, encoding="utf-8").read())
    return documents


def test_installer_une_nouvelle_version_en_un_clic(navigateur, nouvelle, depot_en_avance):  # noqa: F811
    contenu = {**installation(tache_alertes="trig_b"), "systeme/code": {"version": f"v{VERSION}"}, **nouvelle}
    page = ouvrir(navigateur, contenu, avant=AVEC_CONNECTEURS)
    zone = page.locator("#nouvelle-version")
    assert f"Une nouvelle version est prête, la {SUIVANTE}" in zone.inner_text()
    assert "Les <b>PEA-PME</b> sont acceptés." in zone.inner_text()  # affiché comme du texte
    assert "Un troisième changement." in zone.inner_text()
    page.click("#installer-version")
    page.wait_for_function("() => globalThis.PAGE_PUBLIEE")

    fiche = nouvelle["versions/9-10-0"]
    assert page.evaluate("() => PAGE_PUBLIEE") == (depot_en_avance / "tableau-de-bord" / "index.html").read_text(encoding="utf-8")
    assert lire_base(page, "systeme/code") == nouvelle["paquets/9-10-0-code"]
    etat = lire_base(page, "systeme/etat")
    assert (etat["version"], etat["empreinte"], etat["mis_a_jour_le"]) == (f"v{SUIVANTE}", fiche["empreinte"], "2026-12-24")
    assert etat["tache"] == "trig_a" and etat["cron"] == "57 6 * * 1-5"  # la même tâche, à la même heure
    valeurs = {
        "ADRESSE": ADRESSE, "PAGE": TABLEAU, "SLUG": "abc-123", "FEUILLE": FEUILLE, "VERSION": f"v{SUIVANTE}",
        "COMMIT": fiche["commit"], "EMPREINTE": fiche["empreinte"], "DEPOT": DEPOT,
    }
    demandes = [(a["input"]["trigger_id"], a["input"]["prompt"]) for a in appels(page)]
    assert demandes == [("trig_a", remplir_la_consigne(fiche["consigne"], valeurs)), ("trig_b", remplir_la_consigne(fiche["consigne_alertes"], valeurs))]
    assert lire_base(page, "reglages/actuels") == contenu["reglages/actuels"]
    assert page.erreurs == []


def test_la_nouvelle_page_le_dit_puis_fait_le_menage(navigateur, nouvelle):  # noqa: F811
    """Après le rechargement, la page est déjà la nouvelle : ici, celle du projet joue ce rôle."""
    fiche = {**nouvelle["versions/9-10-0"], "version": f"v{VERSION}"}
    nom = VERSION.replace(".", "-")
    contenu = {
        **installation(a_dire={"version": f"v{VERSION}", "a_refaire": fiche["a_refaire"]}), f"versions/{nom}": fiche,
        f"paquets/{nom}-code": {"x": 1}, f"paquets/{nom}-page-1": {"x": 1},
    }
    page = ouvrir(navigateur, contenu, avant=AVEC_CONNECTEURS)
    texte = page.inner_text("#nouvelle-version")
    assert f"La version {VERSION} est installée" in texte and "recopier le script d'alerte" in texte
    page.wait_for_function(f"() => !BASE.has('paquets/{nom}-code') && !BASE.has('versions/{nom}')")
    page.click("#version-lue")
    page.wait_for_function("() => BASE.get('systeme/etat').a_dire === null")
    assert page.locator("#nouvelle-version").is_hidden() and page.erreurs == []


@pytest.mark.parametrize("abime", ["paquets/9-10-0-code", "paquets/9-10-0-page-1", "versions/9-10-0"])
def test_un_fichier_abime_ne_change_rien(navigateur, nouvelle, abime):  # noqa: F811
    documents = json.loads(json.dumps(nouvelle))
    if abime == "versions/9-10-0":
        documents[abime]["consigne"] += " {{INCONNU}}"
    elif abime.endswith("code"):
        documents[abime]["archive"] = documents[abime]["archive"][:-8] + "AAAAAAA="
    else:
        del documents[abime]
    page = ouvrir(navigateur, {**installation(), "systeme/code": {"version": f"v{VERSION}"}, **documents}, avant=AVEC_CONNECTEURS)
    page.click("#installer-version")
    page.wait_for_selector("text=Rien n'a changé, l'ancienne version reste en place.")
    assert appels(page) == [] and page.evaluate("() => globalThis.PAGE_PUBLIEE ?? null") is None
    assert lire_base(page, "systeme/etat")["version"] == f"v{VERSION}" and lire_base(page, "systeme/code") == {"version": f"v{VERSION}"}


def test_un_refus_de_claude_ne_change_rien(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **nouvelle}, avant=AVEC_CONNECTEURS)
    refuser(page, "update_trigger", "approval_required")
    page.click("#installer-version")
    page.wait_for_selector("text=Rien n'a changé")
    assert "Clique de nouveau et accepte" in page.inner_text("#nouvelle-version")
    assert lire_base(page, "systeme/etat")["version"] == f"v{VERSION}" and lire_base(page, "systeme/code") is None


def test_la_page_qui_n_a_pas_pu_se_remplacer_peut_reessayer(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **nouvelle}, avant=AVEC_CONNECTEURS)
    refuser(page, "publish", "upstream_error")
    page.click("#installer-version")
    page.wait_for_selector("text=la page n'a pas pu se remplacer")
    assert lire_base(page, "systeme/etat")["version"] == f"v{SUIVANTE}"
    assert "Cette page est restée à l'ancienne version" in page.inner_text("#nouvelle-version")
    nombre = len(appels(page))
    accepter(page)
    page.click("#installer-version")
    page.wait_for_function("() => globalThis.PAGE_PUBLIEE")
    assert len(appels(page)) == nombre  # la tâche était déjà à jour : on n'y retouche pas


def test_plus_tard(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **nouvelle}, avant=AVEC_CONNECTEURS)
    page.click("#version-plus-tard")
    assert page.locator("#nouvelle-version").is_hidden()
    page.reload()
    page.wait_for_timeout(400)
    assert page.locator("#nouvelle-version").is_hidden()
    page.evaluate("() => { location.hash = '#nouvelle-version'; }")  # le bouton d'un mail la rouvre
    page.wait_for_selector("#installer-version")


def test_sans_le_droit_de_se_remplacer_la_page_passe_par_claude(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **nouvelle}, avant=HEURE_FIXE)
    bouton = page.locator("#nouvelle-version a.bouton")
    bouton.wait_for()
    assert bouton.inner_text() == "Demander à Claude de l'installer"
    assert bouton.get_attribute("href").startswith("https://claude.ai/new?q=Installe%20la%20nouvelle%20version")
    assert page.locator("#installer-version").count() == 0


def test_une_version_qui_demande_claude(navigateur, nouvelle):  # noqa: F811
    fiche = {**nouvelle["versions/9-10-0"], "morceaux": 0}  # ni programme ni page : seulement ce qui change
    page = ouvrir(navigateur, {**installation(), "versions/9-10-0": fiche}, avant=AVEC_CONNECTEURS)
    zone = page.locator("#nouvelle-version")
    assert "Un troisième changement." in zone.inner_text()
    assert zone.locator("a.bouton").inner_text() == "Demander à Claude de l'installer"
    assert page.locator("#installer-version").count() == 0 and page.erreurs == []


def test_rien_a_proposer(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, installation(), avant=AVEC_CONNECTEURS)
    assert page.locator("#nouvelle-version").is_hidden()
    deja = {**installation(version="v99.0.0"), "versions/9-10-0": {**nouvelle["versions/9-10-0"], "morceaux": 0}}
    page = ouvrir(navigateur, deja, avant=AVEC_CONNECTEURS)
    assert page.locator("#nouvelle-version").is_hidden() and page.erreurs == []


def test_les_versions_se_comparent_pareil_des_deux_cotes():
    if shutil.which("node") is None:
        pytest.skip("node n'est pas installé")
    code = "const m=require(process.argv[1]);console.log(JSON.stringify([['1.10.0','1.9.9'],['v1.0.0','1.0.0'],['1.0.0','1.0.1'],['2.0.0','v1.99.99'],['','1.0.0']].map(([a,b])=>m.plusRecente(a,b))))"
    resultat = subprocess.run(["node", "-e", code, str(DOSSIER / "tableau-de-bord" / "branchements.js")], capture_output=True, text=True, check=True)
    assert json.loads(resultat.stdout) == [True, False, False, True, False]


# ------------------------------------------------------ les alertes, et le mode GitHub

LIGNES = {"portefeuille/actuel": {"lignes": [{"nom": "Air Liquide", "code": "EPA:AI", "quantite": 5, "pru": 170}], "date_maj": "2026-12-23", "origine": "main"}}


@pytest.mark.parametrize("autres,attendu", [
    ({}, "Rien à surveiller pour l'instant"),
    (LIGNES, "Pas encore de nouvelles du script Google"),
    ({**LIGNES, "journal/2026-12-24": {"date": "2026-12-24", "objet": "x", "script_alertes": {"active_le": "", "dernier_passage": ""}}}, "n'était pas encore en route"),
    ({**LIGNES, "journal/2026-12-24": {"date": "2026-12-24", "objet": "x", "script_alertes": {"active_le": "", "dernier_passage": "2026-12-24 07:02"}}}, "Le script Google tourne : dernier passage vu le 24 décembre à 7 h 02."),
    ({**LIGNES, "journal/2026-12-24": {"date": "2026-12-24", "objet": "x", "script_alertes": {"active_le": "", "dernier_passage": "2026-12-20 07:02"}}}, "ne passe plus depuis le 20 décembre"),
])
def test_l_onglet_alertes_dit_si_quelqu_un_surveille(navigateur, autres, attendu):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **autres}, avant=HEURE_FIXE, adresse="#alertes")
    assert attendu in page.inner_text("#surveillance").replace("\u00a0", " ")
    assert page.erreurs == []


def test_le_guide_d_envoi_du_mode_github(navigateur):  # noqa: F811
    page = ouvrir(navigateur, reliee=False)
    zone = page.locator("#branchement")
    assert "MAIL_MOT_DE_PASSE" in zone.inner_text() and "mot de passe d'application" in zone.inner_text()
    page.fill("#copie-github", " https://github.com/camille/ma-newsletter/tree/main ")
    page.locator("#copie-github").press("Tab")
    liens = zone.locator("a").evaluate_all("(tous) => tous.map((lien) => lien.href)")
    assert "https://github.com/camille/ma-newsletter/settings/secrets/actions/new" in liens
    assert "https://github.com/camille/ma-newsletter/actions/workflows/newsletter.yml" in liens
    page.locator('[id="envoi.mode-resend"]').check(force=True)
    assert "RESEND_CLE" in zone.inner_text() and "https://resend.com/api-keys" in zone.locator("a").evaluate_all("(tous) => tous.map((lien) => lien.href)")
    page.locator('[id="envoi.mode-brevo"]').check(force=True)
    assert "BREVO_CLE" in zone.inner_text() and "BREVO_EXPEDITEUR" in zone.inner_text()
    for lien in zone.locator("a").all():
        assert re.match(r"https://", lien.get_attribute("href")) and lien.get_attribute("rel") == "noopener"
    assert page.erreurs == []


def test_la_page_dit_sa_version(navigateur):  # noqa: F811
    page = ouvrir(navigateur, installation(installe_le="2026-12-20"), avant=AVEC_CONNECTEURS, adresse="#historique")
    assert page.inner_text("#a-propos").startswith(f"Mon PEA au quotidien, version {VERSION}, installée le 20 décembre 2026.")
    liens = page.locator("#a-propos a").evaluate_all("(tous) => tous.map((lien) => lien.href)")
    assert liens == [f"{DEPOT}/blob/main/NOUVEAUTES.md", f"{DEPOT}/issues/new/choose"]
    assert ouvrir(navigateur, reliee=False).inner_text("#a-propos").startswith(f"Mon PEA au quotidien, version {VERSION}.")


def test_tout_effacer_arrete_aussi_la_tache(navigateur, nouvelle):  # noqa: F811
    page = ouvrir(navigateur, {**installation(), **nouvelle}, avant=AVEC_CONNECTEURS, adresse="#historique")
    page.click("#tout-effacer")
    page.click("#tout-effacer")
    page.wait_for_selector("text=Tout est effacé")
    assert appels(page) == [{"server": "Claude Code Remote", "tool": "update_trigger", "input": {"trigger_id": "trig_a", "enabled": False}}]
    assert page.evaluate("() => [...BASE.keys()]") == []
    assert page.erreurs == []
