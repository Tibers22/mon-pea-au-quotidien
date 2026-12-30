"""Noter un achat, une vente, un prix à surveiller, et écouter la newsletter, depuis le tableau de bord."""

import pytest

pytest.importorskip("playwright.sync_api")

from test_tableau_de_bord import HEURE_FIXE, lire_base, navigateur, ouvrir  # noqa: E402, F401

REGLAGES = {"pea": {"a_un_pea": True, "frequence_maj": "jamais", "versements": 12000}, "liens": {"tableau_de_bord": "https://claude.ai/x"}}
PORTEFEUILLE = {
    "lignes": [
        {"nom": "Air Liquide", "isin": "FR0000120073", "code": "EPA:AI", "quantite": 10, "pru": 160, "cours_fichier": None, "valeur_fichier": None, "date_achat": ""},
        {"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 12, "pru": 50, "cours_fichier": None, "valeur_fichier": None, "date_achat": ""},
    ],
    "especes": 2000, "date_maj": "2026-12-10", "lu_le": "2026-12-10", "origine": "captures", "operations": [], "divisions": [],
}
JOURNAL = {"date": "2026-12-23", "objet": "Essai", "actualites": [], "alertes": [], "releve": {"date": "2026-12-23", "seance": "2026-12-22", "part": 100, "cours": {"EPA:AI": 172, "EPA:TTE": 55}}}
FAUSSE_VOIX = """
globalThis.DIT = [];
globalThis.SpeechSynthesisUtterance = class { constructor(texte) { this.text = texte; } };
Object.defineProperty(globalThis, "speechSynthesis", { configurable: true, value: {
  getVoices: () => [
    { lang: "en-US", name: "Anglaise", localService: true }, { lang: "fr-FR", name: "Française en ligne", localService: false },
    { lang: "fr-FR", name: "Française installée", localService: true },
  ],
  cancel() { this.enCours = null; },
  speak(phrase) { this.enCours = phrase; DIT.push(phrase); },
  finir() { const phrase = this.enCours; phrase?.onend?.(); },
} });
"""


def ouvrir_mon_pea(navigateur, contenu=None, adresse="#portefeuille", avant="", **changements):  # noqa: F811
    base = {
        "reglages/actuels": {**REGLAGES, "pea": {**REGLAGES["pea"], **changements}}, "portefeuille/actuel": PORTEFEUILLE,
        "journal/2026-12-23": JOURNAL, "systeme/etat": {"newsletter_active": True},
    }
    base.update(contenu or {})
    page = ouvrir(navigateur, base, avant=HEURE_FIXE + avant, adresse=adresse)
    page.wait_for_timeout(100)
    return page


def remplir(page, **valeurs):
    for champ, valeur in valeurs.items():
        page.fill(f"#geste-{champ}", valeur)
    page.click("#enregistrer-geste")


def enregistre(page, chemin="portefeuille/actuel"):
    page.wait_for_timeout(900)
    return lire_base(page, chemin)


def simple(texte):
    return texte.replace("\u00a0", " ").replace("\u202f", " ")


def test_un_achat_avec_une_erreur_de_prix_puis_un_regret(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    page.click('[data-geste="achat"]')
    remplir(page, nom="Air Liquide", quantite="5", prix="860")
    assert "860 € ressemble au prix des 5 titres ensemble, soit 172 € chacun" in simple(page.inner_text("#operation"))
    assert enregistre(page)["lignes"][0]["quantite"] == 10  # rien n'est enregistré tant que le doute n'est pas levé
    page.click("#operation >> text=Corriger")
    remplir(page, prix="172")
    assert "soit 15 titres en tout au prix moyen de 164 €" in simple(page.inner_text("#operation"))
    range_ = enregistre(page)
    assert (range_["lignes"][0]["quantite"], range_["lignes"][0]["pru"], range_["especes"], range_["date_maj"]) == (15, 164, 1140, "2026-12-24")
    assert range_["operations"][0]["genre"] == "achat"
    page.click("#operations summary")
    assert "Achat de 5 titres Air Liquide à 172 €" in simple(page.inner_text("#liste-operations"))
    page.click("#operation >> text=Annuler")
    remis = enregistre(page)
    assert (remis["lignes"][0]["quantite"], remis["especes"], remis["operations"]) == (10, 2000, [])
    assert lire_base(page, "portefeuille/versions")["versions"] == []
    assert page.erreurs == []


def test_un_versement_compte_dans_le_plafond_et_s_annule(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    page.click('[data-geste="versement"]')
    remplir(page, montant="1 000")
    assert enregistre(page)["especes"] == 3000
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 13000
    page.click("#operation >> text=Annuler")
    assert enregistre(page)["especes"] == 2000
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 12000


def test_remettre_une_version_annule_aussi_les_versements(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    for montant in ("1 000", "500"):
        page.click('[data-geste="versement"]')
        remplir(page, montant=montant)
        page.wait_for_timeout(700)
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 13500
    page.click("#versions summary")
    assert "dernière opération : versement de 1 000 €" in simple(page.locator("#liste-versions li").first.inner_text())
    page.locator("text=Remettre celle-ci").nth(1).click()  # la version d'avant les deux versements
    remis = enregistre(page)
    assert (remis["especes"], remis["operations"], remis["divisions"]) == (2000, [], [])
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 12000
    page.locator("text=Remettre celle-ci").first.click()  # et on peut revenir du retour
    assert len(enregistre(page)["operations"]) == 2
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 13500
    assert page.erreurs == []


def test_un_versement_au_dessus_du_plafond_est_demande(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    page.click('[data-geste="versement"]')
    remplir(page, montant="140 000")
    assert "au-dessus du plafond de 150 000 €" in simple(page.inner_text("#operation"))
    page.wait_for_timeout(700)
    assert lire_base(page, "reglages/actuels")["pea"]["versements"] == 12000
    assert page.erreurs == []


def test_annuler_la_premiere_operation_garde_les_vieilles_versions(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, {
        "portefeuille/actuel": {"lignes": [], "especes": None, "date_maj": "", "origine": "main"},
        "portefeuille/versions": {"versions": [{**PORTEFEUILLE, "archive_le": "2026-12-01"}]},
    })
    page.click("text=Noter un versement")
    remplir(page, montant="500")
    page.wait_for_timeout(700)
    page.click("#versions summary")
    assert page.locator("text=Remettre celle-ci").count() == 2
    assert "PEA vide" in page.inner_text("#versions")
    page.locator("#operation >> text=Annuler").click()
    page.wait_for_timeout(700)
    assert len(lire_base(page, "portefeuille/versions")["versions"]) == 1  # celle du 1er décembre est toujours là
    assert page.erreurs == []


def test_le_premier_versement_ouvre_le_plan(navigateur):  # noqa: F811
    """Le premier versement ouvre le plan : sa date et son montant se rangent tout seuls."""
    page = ouvrir_mon_pea(navigateur, {"portefeuille/actuel": {"lignes": [], "especes": None, "date_maj": "", "origine": "main"}}, versements=None)
    page.click("text=Noter mon premier versement")
    remplir(page, montant="5 000")
    assert "les cinq ans sont suivis" in page.inner_text("#operation")
    page.wait_for_timeout(700)
    pea = lire_base(page, "reglages/actuels")["pea"]
    assert (pea["versements"], pea["ouverture"]) == (5000, "2026-12-24")
    page.click("#operation >> text=Annuler")
    page.wait_for_timeout(700)
    pea = lire_base(page, "reglages/actuels")["pea"]
    assert (pea.get("versements"), pea.get("ouverture") or "") == (None, "")
    page.click("text=Noter mon premier achat")
    remplir(page, nom="Air Liquide", quantite="3", prix="170")
    page.click("text=C'est juste, enregistrer")
    assert enregistre(page)["lignes"][0]["quantite"] == 3
    assert page.erreurs == []


def test_ouvrir_son_pea_puis_acheter_sans_rien_confirmer(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, {"portefeuille/actuel": {"lignes": [], "especes": None, "date_maj": "", "origine": "main"}}, versements=None)
    page.click("text=Noter mon premier versement")
    remplir(page, montant="5 000")
    assert enregistre(page)["lu_le"] == "2026-12-24"  # un PEA qui vient d'ouvrir est connu en entier : il est vide
    page.click("text=Noter mon premier achat")
    remplir(page, nom="Air Liquide", quantite="3", prix="170")
    assert "C'est juste" not in page.inner_text("#operation")
    assert enregistre(page)["lignes"][0]["quantite"] == 3
    assert page.erreurs == []


def test_tout_vendre_puis_une_division(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, reperes=[{"nom": "Air Liquide", "code": "EPA:AI", "sous": 150}])
    page.click('[data-geste="vente"]')
    remplir(page, nom="total", quantite="tout", prix="56")
    assert "il n'en reste plus" in page.inner_text("#operation")
    page.click('[data-geste="dividende"]')
    page.click("#operation >> text=Une division du titre")
    remplir(page, nom="Air Liquide", facteur="2")
    range_ = enregistre(page)
    assert [(ligne["nom"], ligne["quantite"]) for ligne in range_["lignes"]] == [("Air Liquide", 20)]
    assert range_["divisions"][0]["facteur"] == 2
    assert lire_base(page, "reglages/actuels")["pea"]["reperes"][0]["sous"] == 75  # le prix à surveiller suit
    assert page.erreurs == []


def test_un_pea_tout_neuf(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, {"portefeuille/actuel": {"lignes": [], "especes": None}})
    assert page.locator("#gestes").is_hidden()  # rien à mettre à jour : on propose d'abord de donner son PEA
    page.click("text=Noter mon premier achat")
    remplir(page, nom="Safran", quantite="1", prix="200")
    assert "premier achat" in page.inner_text("#operation")
    page.click("text=C'est juste, enregistrer")
    range_ = enregistre(page)
    assert (range_["lignes"][0]["code"], range_["suivi"]) == ("EPA:SAF", "")
    assert page.locator("#gestes").is_visible()


def test_un_fonds_sans_code_n_est_pas_une_erreur(navigateur):  # noqa: F811
    fonds = {"nom": "Fonds Maison Europe", "isin": "FR0010037341", "code": "", "quantite": 2.5, "pru": 40, "cours_fichier": 42.1, "valeur_fichier": None, "date_achat": ""}
    inconnue = {"nom": "Petite Biotech", "isin": "", "code": "", "quantite": 3, "pru": None, "cours_fichier": None, "valeur_fichier": None, "date_achat": ""}
    page = ouvrir_mon_pea(navigateur, {"portefeuille/actuel": {**PORTEFEUILLE, "lignes": [*PORTEFEUILLE["lignes"], fonds, inconnue]}})
    texte = simple(page.inner_text("#lignes"))
    assert "Pas de code de cotation pour Fonds Maison Europe. C'est normal pour un fonds de banque" in texte
    assert "Code manquant pour Petite Biotech" in texte
    assert page.locator("#lignes input.manque, #lignes input[aria-invalid=true]").count() <= 1
    assert page.erreurs == []


def test_une_lecture_en_attente_passe_avant(navigateur):  # noqa: F811
    attente = {"le": "2026-12-23", "lecture": {"lignes": []}, "questions": [{"id": "complet", "constat": "x", "demande": "y", "choix": []}]}
    page = ouvrir_mon_pea(navigateur, {"portefeuille/en_attente": attente})
    page.click('[data-geste="versement"]')
    remplir(page, montant="1000")
    assert "attend encore une réponse" in page.inner_text("#operation")
    assert enregistre(page)["especes"] == 2000


def test_le_bouton_du_mail_ouvre_le_bon_formulaire(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, adresse="#achat", achat_regulier="mois", achat_quoi="total")
    page.wait_for_timeout(300)
    assert page.locator("#portefeuille").is_visible()
    assert page.input_value("#geste-nom") == "TotalEnergies"  # la valeur habituelle est reconnue
    assert page.input_value("#geste-date") == "2026-12-24"


def test_une_nouvelle_lecture_garde_l_historique(navigateur):  # noqa: F811
    avec = {**PORTEFEUILLE, "operations": [{"genre": "dividende", "nom": "TotalEnergies", "montant": 9.4, "date": "2026-12-15"}]}
    page = ouvrir_mon_pea(navigateur, {"portefeuille/actuel": avec})
    page.click('#facons label:has-text("Du texte")')
    page.fill("#collage", "Air Liquide ; 11 ; 161\nTotalEnergies ; 12 ; 50")
    page.click("#lire-collage")
    assert page.locator("#gestes").is_hidden()  # pas d'achat au milieu d'une lecture
    for bouton in page.locator(".doute button").all_inner_texts():
        assert bouton
    while page.locator(".doute").count():
        page.locator(".doute button").first.click()
    page.click("#accepter")
    range_ = enregistre(page)
    assert (range_["lignes"][0]["quantite"], range_["lu_le"], len(range_["operations"])) == (11, "2026-12-24", 1)


# ------------------------------------------------------------------ les repères

def test_noter_pourquoi_et_un_prix(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    page.click('[aria-label="Mes repères pour Air Liquide"]')
    zone = page.locator(".repere")
    assert "dernier cours relevé 172 € le 22 décembre" in simple(zone.inner_text())
    champs = zone.locator("input")
    champs.nth(0).fill("le dividende")
    champs.nth(1).fill("20")
    champs.nth(2).fill("190")
    champs.nth(3).fill("180")
    zone.locator("text=Enregistrer").click()
    assert "plus petit que le prix haut" in zone.inner_text()
    champs.nth(2).fill("150,5")
    zone.locator("text=Enregistrer").click()
    assert enregistre(page, "reglages/actuels")["pea"]["reperes"] == [
        {"nom": "Air Liquide", "code": "EPA:AI", "pourquoi": "le dividende", "poids_vise": 20, "sous": 150.5, "au_dessus": 180},
    ]
    assert "« le dividende », poids visé 20 %, prévenir sous 150,50 €, prévenir au-dessus de 180 €" in simple(page.inner_text("#lignes"))
    page.click('[aria-label="Mes repères pour Air Liquide"]')
    page.locator(".repere >> text=Effacer").click()
    assert enregistre(page, "reglages/actuels")["pea"]["reperes"] == []
    assert page.erreurs == []


def test_un_prix_pour_une_valeur_que_je_n_ai_pas(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, adresse="#alertes", valeurs_suivies=[{"nom": "LVMH", "code": "EPA:MC"}])
    page.click(".nom-suivie:has-text('LVMH')")
    zone = page.locator("#repere-suivie .repere")
    assert "Poids visé" not in zone.inner_text()  # elle n'est pas dans le PEA
    zone.locator("input").nth(1).fill("500")
    zone.locator("text=Enregistrer").click()
    assert enregistre(page, "reglages/actuels")["pea"]["reperes"] == [{"nom": "LVMH", "code": "EPA:MC", "sous": 500}]
    assert "prévenir sous 500 €" in simple(page.inner_text("#liste-suivies"))
    page.click('[aria-label="Ne plus surveiller LVMH"]')
    reglages = enregistre(page, "reglages/actuels")
    assert (reglages["pea"]["reperes"], reglages["pea"]["valeurs_suivies"]) == ([], [])


def test_le_formulaire_suit_l_onglet(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, valeurs_suivies=[{"nom": "Air Liquide", "code": "EPA:AI"}])
    page.click('[aria-label="Mes repères pour Air Liquide"]')
    page.locator(".repere input").first.fill("à garder")
    page.click("#onglet-alertes")
    assert page.locator(".repere").count() == 1
    assert page.locator("#repere-suivie .repere input").first.input_value() == "à garder"  # ce qui est tapé n'est pas perdu


# ------------------------------------------------------------------ les réglages et l'aperçu

def test_les_questions_liees_apparaissent_au_bon_moment(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur)
    zone = page.locator('[data-question="pea.achat_jour"]')
    assert zone.is_hidden()
    page.click('[data-question="pea.achat_regulier"] label:has-text("Chaque semaine")')
    assert zone.is_hidden() and page.locator('[data-question="pea.achat_montant"]').is_visible()
    page.click('[data-question="pea.achat_regulier"] label:has-text("Chaque mois")')
    assert "le 5" in zone.inner_text()
    champ = page.locator('[id="pea.ouverture"]')
    champ.fill("2024-02-29")
    champ.blur()
    assert "Cinq ans le 28 février 2029." in page.inner_text('[data-question="pea.ouverture"]')


def test_un_jour_charge_dans_l_apercu(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, adresse="#reglages")

    def apercu():
        return page.evaluate("() => document.getElementById('papier').shadowRoot.textContent")

    ordinaire = apercu()
    for titre in ("À noter", "en un coup d'œil", "Pour ton appel", "Noter mon achat"):
        assert titre not in ordinaire
    page.click('#jours-montres label:has-text("Jour chargé")')
    charge = apercu()
    for titre in ("À noter", "Novembre en un coup d'œil", "Pour ton appel", "Noter mon achat"):
        assert titre in charge
    page.click('[data-question="rubriques.point_du_mois"]')
    assert "en un coup d'œil" not in apercu()
    assert "Écouter" in ordinaire
    page.click('[data-question="lecture.ecouter"]')
    assert "Écouter" not in apercu()
    assert "%%" not in apercu()


# ------------------------------------------------------------------ écouter

EDITION = {"date": "2026-12-23", "objet": "Essai", "texte": "Le Quotidien PEA\n\nLES MARCHÉS\nCAC 40 : 8\u00a0205,70 (−0,42\u00a0%)\n\nLa BCE attend. Rien ne change.\nLe Journal : https://example.com/bce\n\nModifier mes réglages : https://claude.ai/x\n"}


def phrases_dites(page):
    return page.evaluate("() => DIT.map((phrase) => phrase.text)")


def test_ecouter_depuis_le_mail(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, {"editions/2026-12-23": EDITION}, "#ecouter-2026-12-23", FAUSSE_VOIX)
    page.wait_for_timeout(300)
    assert page.locator("#historique").is_visible()
    assert phrases_dites(page) == []  # un navigateur ne parle qu'après un geste
    page.click("#parler")
    for _ in range(3):
        page.evaluate("() => speechSynthesis.finir()")
    assert [simple(phrase) for phrase in phrases_dites(page)] == ["Le Quotidien PEA.", "Les marchés.", "CAC 40, moins 0,42 %.", "La BCE attend."]
    assert page.evaluate("() => DIT[0].voice.name") == "Française installée"  # le texte ne quitte pas l'appareil
    assert page.inner_text(".paroles .lue") == "La BCE attend."
    page.click("#parler")  # pause
    assert page.inner_text("#parler") == "Reprendre"
    page.click("#parler")
    assert phrases_dites(page)[-1] == "La BCE attend."  # reprend au début de la phrase
    page.click('#lecteur-voix label:has-text("Rapide")')
    assert page.evaluate("() => DIT.at(-1).rate") == 1.3
    for _ in range(3):
        page.evaluate("() => speechSynthesis.finir()")
    assert phrases_dites(page)[-1] == "Le Journal."  # ni adresse, ni lien de réglages
    assert page.inner_text("#parler") == "Écouter"
    assert page.erreurs == []


def test_le_texte_arrive_apres_le_mail(navigateur):  # noqa: F811
    page = ouvrir_mon_pea(navigateur, None, "#ecouter-2026-12-24", FAUSSE_VOIX)
    page.wait_for_timeout(300)
    assert "pas encore là" in page.inner_text("#lecteur-voix")
    page.evaluate("async (edition) => { const base = await claude.use('db'); await base.doc('editions/2026-12-24').set(edition); }", EDITION)
    page.wait_for_timeout(200)
    assert page.locator("#parler").is_visible()


def test_un_navigateur_muet(navigateur):  # noqa: F811
    muet = "delete globalThis.speechSynthesis; delete Window.prototype.speechSynthesis; delete globalThis.SpeechSynthesisUtterance;"
    page = ouvrir_mon_pea(navigateur, {"editions/2026-12-23": EDITION}, "#ecouter-2026-12-23", muet)
    page.wait_for_timeout(300)
    assert page.evaluate("() => 'SpeechSynthesisUtterance' in globalThis") is False
    assert "ne sait pas lire à voix haute" in page.inner_text("#lecteur-voix")
    assert "La BCE attend." in page.inner_text("#lecteur-voix")  # le texte reste lisible
