"""« À noter », le point du mois, l'achat régulier, le conseiller, l'astuce : le bon jour, une seule fois."""

import copy
from datetime import date, datetime, time, timedelta

import pytest

from moteur.astuces import CHEMIN_ASTUCES
from moteur.calendrier import PARIS, derniere_seance, raison_fermeture
from moteur.cours import creer_cours, en_euros, facteur_de_division
from moteur.echeances import calendrier_vide
from moteur.historique import creer_releve
from moteur.journal import deja_note, journal_depuis_pages, journal_vide, noter_envoi, noter_les_notes, noter_releve, page_du_jour
from moteur.outils import lire_json
from moteur.plan import CHEMIN_QUESTIONS_CONSEILLER, achat_du_jour, appel_du_conseiller
from moteur.portefeuille import verifier_lignes
from moteur.preparation import creer_brief, preparer
from moteur.reglages import charger_questions, completer
from moteur.tournures import TOURNURES, dire
from newsletter import notes_du_jour

LIGNES = [
    {"nom": "Amundi MSCI World", "code": "EPA:CW8", "quantite": 10, "pru": 500},
    {"nom": "LVMH", "code": "EPA:MC", "quantite": 5, "pru": 600},
    {"nom": "Air Liquide", "code": "EPA:AI", "quantite": 20, "pru": 160},
]
PRIX = {"EPA:CW8": 600.0, "EPA:MC": 600.0, "EPA:AI": 170.0, "INDEXEURO:PX1": 8000.0}


def portefeuille(**changements):
    document = {"lignes": copy.deepcopy(LIGNES), "especes": 2000, "date_maj": "2026-12-01", "lu_le": "2026-12-01"}
    document.update(changements)
    return verifier_lignes(document)


def reglages(**groupes):
    choix = completer({"pea": {"a_un_pea": True, "frequence_maj": "jamais"}, "envoi": {"mode": "mail_perso", "adresse": "camille@example.com"}})
    for groupe, valeurs in groupes.items():
        choix[groupe].update(valeurs)
    return choix


def cours_du(jour, prix, veille=None):
    """Les cours de la dernière séance avant ce jour."""
    moment = datetime.combine(derniere_seance(jour), time(17, 35), PARIS)
    cours = {}
    for code, valeur in prix.items():
        devise = None if code.startswith("INDEX") else "EUR"
        cours[code] = creer_cours(code, code, valeur, (veille or prix)[code], moment, devise, "essai")
    return cours


def suivre(debut, fin, prix_du_jour, lignes=None, journal=None):
    """Un journal rempli comme si la newsletter tournait chaque jour de Bourse, avec prix_du_jour(numéro, code)."""
    journal = journal or journal_vide()
    lignes = lignes or portefeuille()
    jour, numero = debut, 0
    while jour < fin:
        if raison_fermeture(jour) is None:
            prix = {}
            for code in PRIX:
                prix[code] = prix_du_jour(numero, code)
            noter_envoi(journal, jour, "quotidienne", "Essai", [])
            noter_releve(journal, creer_releve(journal, lignes, cours_du(jour, prix), {"titres": 1}, jour))
            numero += 1
        jour += timedelta(days=1)
    return journal


def stable(numero, code):
    return PRIX[code]


def newsletter(jour, choix, prix=None, journal=None, lignes=None, calendrier=None, veille=None):
    moment = datetime.combine(jour, time(7, 5), PARIS)
    return preparer(choix, lignes or portefeuille(), cours_du(jour, prix or PRIX, veille), journal or journal_vide(), moment, None, calendrier)


def cles(donnees):
    trouvees = []
    for note in donnees["a_noter"]:
        trouvees.append(note["cle"])
    return trouvees


def envoyer(donnees, journal):
    """Ce que « noter newsletter » retient des notes du jour."""
    noter_les_notes(journal, notes_du_jour(donnees), date.fromisoformat(donnees["jour"]))


JOUR = date(2027, 1, 13)  # un mercredi


# ------------------------------------------------------------------ les notes

def test_un_jour_ordinaire_n_a_rien_de_plus():
    journal = suivre(date(2026, 12, 1), JOUR, stable)
    donnees = newsletter(JOUR, reglages(rubriques={"astuces": False}), journal=journal)
    for champ in ("a_noter", "regle", "achat", "conseiller", "point", "astuce"):
        assert not donnees[champ], champ


def test_un_prix_note_est_dit_une_fois_puis_au_prochain_passage():
    choix = reglages(pea={"reperes": [{"nom": "LVMH", "code": "EPA:MC", "sous": 580, "pourquoi": "les marques"}]})
    journal = suivre(date(2026, 12, 1), JOUR, stable)
    bas = {**PRIX, "EPA:MC": 575.5}
    donnees = newsletter(JOUR, choix, bas, journal)
    assert dire(donnees, donnees["a_noter"][0]["cle"], **donnees["a_noter"][0]["valeurs"]) == "LVMH est à 575,50\u00a0€, sous les 580\u00a0€ que tu avais notés."
    assert donnees["a_noter"][0]["pourquoi"] == "les marques"
    envoyer(donnees, journal)
    noter_releve(journal, donnees["releve"])

    lendemain = JOUR + timedelta(days=1)
    assert cles(newsletter(lendemain, choix, bas, journal)) == []  # toujours dessous : déjà dit
    noter_releve(journal, {"date": "2027-01-25", "seance": "2027-01-24", "part": 100, "cours": {"EPA:MC": 590}})
    assert cles(newsletter(date(2027, 1, 26), choix, bas, journal)) == []  # repassé au-dessus, mais dit il y a treize jours
    noter_releve(journal, {"date": "2027-01-27", "seance": "2027-01-26", "part": 100, "cours": {"EPA:MC": 590}})
    assert cles(newsletter(date(2027, 1, 28), choix, bas, journal)) == ["noter_sous"]


def test_un_prix_surveille_sans_avoir_la_valeur():
    """Pour préparer un achat : la valeur n'est pas dans le PEA, ni même le PEA rempli."""
    choix = reglages(pea={"reperes": [{"nom": "LVMH", "code": "EPA:MC", "sous": 580}]})
    donnees = newsletter(JOUR, choix, {**PRIX, "EPA:MC": 570}, lignes=verifier_lignes({}))
    assert cles(donnees) == ["noter_sous"] and donnees["suivies"][0]["nom"] == "LVMH"


def test_une_baisse_lente_que_l_alerte_ne_voit_pas():
    """1 % par jour ne déclenche jamais l'alerte à 5 %, mais au bout d'un mois ça compte."""
    def glisse(numero, code):
        return PRIX[code] * (0.99 ** numero if code == "EPA:MC" else 1)

    choix = reglages(alertes={"ma_regle": "j'attends deux jours"}, pea={"reperes": [{"nom": "LVMH", "code": "EPA:MC", "pourquoi": "les marques"}]})
    journal = suivre(date(2026, 12, 1), JOUR, glisse)
    dernier = journal["releves"][-1]["cours"]["EPA:MC"]
    donnees = newsletter(JOUR, choix, {**PRIX, "EPA:MC": dernier * 0.99}, journal)
    note = donnees["a_noter"][0]
    assert (note["cle"], note["valeurs"]["baisse"], note["valeurs"]["jour"], note["pourquoi"]) == ("noter_baisse", "25", "30 novembre", "les marques")  # la séance du plus haut, pas le jour du mail
    assert donnees["regle"] == "j'attends deux jours"  # c'est le moment de la relire
    envoyer(donnees, journal)
    assert cles(newsletter(JOUR + timedelta(days=1), choix, {**PRIX, "EPA:MC": dernier * 0.98}, journal)) == []
    assert cles(newsletter(JOUR + timedelta(days=1), choix, {**PRIX, "EPA:MC": 415}, journal)) == ["noter_baisse"]  # un palier de plus
    choix["alertes"]["baisse_lente"] = 0
    assert cles(newsletter(JOUR, choix, {**PRIX, "EPA:MC": 300}, journal)) == []


def test_la_regle_ressort_les_jours_de_forte_baisse_seulement():
    choix = reglages(alertes={"ma_regle": "j'attends deux jours"})
    calme = newsletter(JOUR, choix, {**PRIX, "EPA:MC": 595}, veille=PRIX)
    secoue = newsletter(JOUR, choix, {**PRIX, "EPA:MC": 560}, veille=PRIX)
    assert (calme["regle"], secoue["regle"]) == ("", "j'attends deux jours")


def test_un_poids_qui_a_derive():
    choix = reglages(pea={"reperes": [{"nom": "Air Liquide", "code": "EPA:AI", "poids_vise": 20}]})
    journal = journal_vide()
    donnees = newsletter(JOUR, choix, journal=journal)  # 3 400 € sur 12 400 € : 27 %
    assert donnees["a_noter"][0]["valeurs"] == {"nom": "Air Liquide", "poids": "27", "vise": "20"}
    envoyer(donnees, journal)
    assert cles(newsletter(JOUR + timedelta(days=20), choix, journal=journal)) == []
    assert cles(newsletter(JOUR + timedelta(days=31), choix, journal=journal)) == ["noter_poids"]
    choix["pea"]["reperes"][0]["poids_vise"] = 24
    assert cles(newsletter(JOUR, choix)) == []  # trois points d'écart ne méritent pas un mot


@pytest.mark.parametrize("ouverture,attendu", [
    ("2022-02-10", ["noter_cinq_ans_bientot"]), ("2022-01-13", ["noter_cinq_ans"]), ("2022-01-08", ["noter_cinq_ans"]),
    ("2022-03-20", []), ("2021-12-20", []), ("", []), ("2020-02-29", []),
])
def test_les_cinq_ans_du_plan(ouverture, attendu):
    journal = journal_vide()
    donnees = newsletter(JOUR, reglages(pea={"ouverture": ouverture}), journal=journal)
    assert cles(donnees) == attendu
    envoyer(donnees, journal)
    assert cles(newsletter(JOUR + timedelta(days=1), reglages(pea={"ouverture": ouverture}), journal=journal)) == []


def test_une_reponse_a_donner_avant_une_date():
    """Dite à la découverte, à une semaine, à deux jours et le jour même. Jamais pour une valeur seulement surveillée."""
    calendrier = calendrier_vide()
    calendrier["evenements"] = [{
        "code": "EPA:AI", "nom": "Air Liquide", "date": "2027-02-20", "type": "operations", "quoi": "dividende en actions, au choix",
        "reponse_avant": "2027-02-10", "source_url": "https://example.com/ost",
    }]
    choix = reglages(pea={"valeurs_suivies": [{"nom": "Schneider", "code": "EPA:SU"}]})
    calendrier["evenements"].append({**calendrier["evenements"][0], "code": "EPA:SU", "nom": "Schneider"})
    journal = journal_vide()
    vus = []
    for numero in range(35):
        jour = JOUR + timedelta(days=numero)
        donnees = newsletter(jour, choix, journal=journal, calendrier=calendrier)
        for note in donnees["a_noter"]:
            assert note["valeurs"]["nom"] == "Air Liquide" and note["source_url"] == "https://example.com/ost"
            vus.append(jour.isoformat())
        envoyer(donnees, journal)
    assert vus == ["2027-01-13", "2027-02-03", "2027-02-08", "2027-02-10"]
    choix["pea"]["calendrier_types"] = ["resultats"]
    assert cles(newsletter(JOUR, choix, calendrier=calendrier)) == []


# ------------------------------------------------- divisions, devises, fonds sans cotation

def test_une_division_n_est_pas_une_perte_de_moitie():
    journal = suivre(date(2026, 12, 1), JOUR, stable)
    moitie = {**PRIX, "EPA:AI": 85.4}
    donnees = newsletter(JOUR, reglages(), moitie, journal)
    assert cles(donnees) == ["noter_division"] and donnees["a_noter"][0]["valeurs"]["facteur"] == "2"
    assert donnees["pea"]["absentes"] == ["Air Liquide"]  # la ligne sort du total tant que le nombre de titres n'est pas sûr
    assert "EPA:AI" not in donnees["releve"]["cours"]
    brief = creer_brief(reglages(), donnees, journal, datetime.combine(JOUR, time(7), PARIS), portefeuille(), calendrier_vide())
    assert brief["divisions_a_verifier"] == [{"nom": "Air Liquide", "facteur": 2, "depuis": "2027-01-12"}]

    # La personne confirme : deux fois plus de titres, et la courbe ne bouge presque pas.
    corrige = portefeuille(divisions=[{"code": "EPA:AI", "facteur": 2, "date": JOUR.isoformat()}])
    corrige["lignes"][2].update({"quantite": 40, "pru": 80})
    apres = newsletter(JOUR, reglages(), moitie, journal, corrige)
    assert cles(apres) == [] and abs(apres["releve"]["part"] - 100) < 0.3
    assert journal["releves"][0]["cours"]["EPA:AI"] == 170  # le journal lui-même n'est jamais réécrit
    # Ou bien c'était une vraie chute : facteur 1.
    chute = portefeuille(divisions=[{"code": "EPA:AI", "facteur": 1, "date": JOUR.isoformat()}])
    assert newsletter(JOUR, reglages(), moitie, journal, chute)["pea"]["absentes"] == []


@pytest.mark.parametrize("avant,apres,facteur", [(170, 85, 2), (170, 84, 2), (100, 1000, 0.1), (170, 160, None), (170, 100, None), (0, 5, None), (300, 98, 3)])
def test_facteurs_de_division(avant, apres, facteur):
    assert facteur_de_division(avant, apres) == facteur


def test_une_valeur_en_couronnes_compte_en_euros():
    moment = datetime(2027, 1, 12, 17, 0, tzinfo=PARIS)
    cours = {
        "CPH:NOVO-B": creer_cours("Novo Nordisk", "CPH:NOVO-B", 400, 390, moment, "DKK", "essai"),
        "STO:VOLV-B": creer_cours("Volvo", "STO:VOLV-B", 300, 300, moment, "SEK", "essai"),
        "CURRENCY:DKKEUR": creer_cours("1 DKK en euros", "CURRENCY:DKKEUR", 0.134, 0.134, moment, None, "essai"),
    }
    convertis = en_euros(cours)
    assert (convertis["CPH:NOVO-B"]["cours"], convertis["CPH:NOVO-B"]["devise"]) == (pytest.approx(53.6), "EUR")
    assert convertis["CPH:NOVO-B"]["variation"] == cours["CPH:NOVO-B"]["variation"]
    assert convertis["STO:VOLV-B"]["devise"] == "SEK"  # pas de taux : la ligne ne comptera pas, plutôt qu'un total faux


def test_un_fonds_de_la_banque_compte_a_son_dernier_prix():
    lignes = portefeuille()
    lignes["lignes"].append({"nom": "Fonds Avenir", "isin": "", "code": "", "quantite": 2.0, "pru": 100, "cours_fichier": 110, "valeur_fichier": None})
    donnees = newsletter(JOUR, reglages(), lignes=lignes)
    assert donnees["pea"]["titres"] == 12400 + 220
    assert donnees["pea"]["au_dernier_prix"] == [{"nom": "Fonds Avenir", "jour": "2026-12-01"}]
    brief = creer_brief(reglages(), donnees, journal_vide(), datetime.combine(JOUR, time(7), PARIS), lignes, calendrier_vide())
    assert brief["prix_a_chercher"][0]["nom"] == "Fonds Avenir"
    lignes["lignes"][-1].update({"cours_connu": 115, "cours_connu_le": "2027-01-11"})
    donnees = newsletter(JOUR, reglages(), lignes=lignes)
    assert donnees["pea"]["titres"] == 12400 + 230
    assert "prix_a_chercher" not in creer_brief(reglages(), donnees, journal_vide(), datetime.combine(JOUR, time(7), PARIS), lignes, calendrier_vide())


@pytest.mark.parametrize("code,isin,etranger", [
    ("EPA:AI", "FR0000120073", False), ("EPA:AI", "", False), ("EPA:AIR", "NL0000235190", True), ("EPA:AIR", "", True), ("ETR:SAP", "", True),
    ("EPA:CW8", "LU1681043599", False),  # un fonds, même luxembourgeois, verse ses dividendes en entier
])
def test_un_dividende_etranger_n_arrive_pas_entier(code, isin, etranger):
    lignes = portefeuille(lignes=[{"nom": "Essai", "code": code, "isin": isin, "quantite": 30, "pru": 100}])
    calendrier = calendrier_vide()
    calendrier["evenements"] = [{
        "code": code, "nom": "Essai", "date": "2027-01-20", "type": "dividendes", "quoi": "détachement", "montant": 1.05, "source_url": "https://example.com",
    }]
    pour_moi = newsletter(JOUR, reglages(), lignes=lignes, calendrier=calendrier)["echeances"][0]["pour_moi"]
    assert (round(pour_moi["montant"], 2), pour_moi["etranger"]) == (31.5, etranger)


# ---------------------------------------------------------- achat régulier et conseiller

def test_l_achat_regulier_est_rappele_une_fois():
    choix = reglages(pea={"achat_regulier": "mois", "achat_jour": 9, "achat_montant": 500, "achat_quoi": "ETF Monde"})
    journal = journal_vide()
    assert newsletter(date(2027, 1, 8), choix, journal=journal)["achat"] is None
    donnees = newsletter(date(2027, 1, 11), choix, journal=journal)  # le 9 est un samedi : rappel le lundi
    assert (donnees["achat"]["prevu"], donnees["achat"]["restants"]) == ("2027-01-09", 4)
    assert donnees["achat"]["lien"].startswith("mailto:")
    envoyer(donnees, journal)
    assert newsletter(date(2027, 1, 12), choix, journal=journal)["achat"] is None
    assert newsletter(date(2027, 2, 9), choix, journal=journal)["achat"]["prevu"] == "2027-02-09"


def test_un_achat_deja_raconte_n_est_pas_rappele():
    choix = reglages(pea={"achat_regulier": "mois", "achat_jour": 9})
    fait = portefeuille(operations=[{"genre": "achat", "nom": "Amundi MSCI World", "date": "2027-01-08"}])
    assert achat_du_jour(choix, fait, journal_vide(), date(2027, 1, 11)) is None
    ancien = portefeuille(operations=[{"genre": "achat", "nom": "Amundi MSCI World", "date": "2026-12-09"}])
    assert achat_du_jour(choix, ancien, journal_vide(), date(2027, 1, 11)) is not None


def test_un_seul_message_a_la_fois():
    choix = reglages(pea={"achat_regulier": "mois", "achat_jour": 13, "frequence_maj": "semaine"})
    donnees = newsletter(JOUR, choix)
    assert donnees["achat"] is not None and donnees["rappel"] is False  # « as-tu acheté ou vendu ? » attendra demain


@pytest.mark.parametrize("rythme,envoi,jours", [
    ("semaine", {}, ["2027-01-05", "2027-01-12", "2027-01-19", "2027-01-26"]),
    ("mois", {}, ["2027-01-05"]),
    ("semaine", {"heure": "18:30"}, ["2027-01-04", "2027-01-11", "2027-01-18", "2027-01-25"]),  # le soir d'avant
    ("semaine", {"jours": "choisis", "jours_choisis": ["samedi"]}, ["2027-01-02", "2027-01-09", "2027-01-16", "2027-01-23", "2027-01-30"]),
])
def test_les_questions_arrivent_juste_avant_l_appel(rythme, envoi, jours):
    choix = reglages(pea={"conseiller": rythme, "conseiller_jour": "mardi"}, envoi=envoi)
    trouves = []
    for numero in range(31):
        jour = date(2027, 1, 1) + timedelta(days=numero)
        prevues = envoi.get("jours_choisis", ["lundi", "mardi", "mercredi", "jeudi", "vendredi"])
        if ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"][jour.weekday()] in prevues and appel_du_conseiller(choix, jour):
            trouves.append(jour.isoformat())
    assert trouves == jours


def test_questions_toutes_pretes():
    questions = lire_json(CHEMIN_QUESTIONS_CONSEILLER)["questions"]
    assert len(set(questions)) == len(questions) >= 12
    for question in questions:
        assert question.endswith("?") and len(question) < 160
        assert " ton " not in question and " tes " not in question  # la personne les lit à voix haute : « mon », « mes »
    donnees = newsletter(date(2027, 1, 12), reglages(pea={"conseiller": "semaine"}))
    assert donnees["conseiller"]["quand"] == "d'aujourd'hui" and len(donnees["conseiller"]["questions"]) == 3


# ------------------------------------------------------------------ le point du mois

def grimpe(numero, code):
    return PRIX[code] * (1 + numero * {"EPA:CW8": 0.002, "EPA:MC": -0.004, "EPA:AI": 0.001, "INDEXEURO:PX1": 0.001}[code])


def test_le_point_du_mois_dans_la_premiere_newsletter():
    operations = [
        {"genre": "dividende", "nom": "LVMH", "montant": 28, "date": "2027-02-10"},
        {"genre": "dividende", "nom": "LVMH", "montant": 99, "date": "2027-01-10"},
    ]
    lignes = portefeuille(operations=operations)
    journal = suivre(date(2027, 1, 4), date(2027, 3, 1), grimpe, lignes)
    choix = reglages(pea={"ouverture": "2025-11-20", "reperes": [{"nom": "Air Liquide", "code": "EPA:AI", "poids_vise": 25}]})
    donnees = newsletter(date(2027, 3, 1), choix, journal=journal, lignes=lignes)
    point = dict(donnees["point"]["lignes"])
    assert donnees["point"]["titre"] == "Février en un coup d'œil"
    assert point["Meilleure ligne"].startswith("Amundi MSCI World") and point["Moins bonne ligne"].startswith("LVMH")
    assert point["Dividendes notés"] == "28\u00a0€"
    assert point["Espèces"].startswith("2\u00a0000\u00a0€")
    assert point["Par zone"] == "France 52 %, Monde 48 %"
    assert point["Poids visés"] == "Air Liquide 27 % (visé 25 %)"
    assert point["Âge du plan"] == "1 an et 3 mois, cinq ans le 20 novembre 2030"
    assert newsletter(date(2027, 3, 2), choix, journal=suivre(date(2027, 1, 4), date(2027, 3, 2), grimpe, lignes), lignes=lignes)["point"] is None
    choix["rubriques"]["point_du_mois"] = False
    assert newsletter(date(2027, 3, 1), choix, journal=journal, lignes=lignes)["point"] is None


def test_en_janvier_le_point_de_l_annee():
    lignes = portefeuille(operations=[
        {"genre": "vente", "nom": "LVMH", "gain": 120.0, "frais": 4.5, "date": "2026-11-20"}, {"genre": "achat", "nom": "LVMH", "frais": 3.25, "date": "2026-12-05"},
        {"genre": "achat", "nom": "LVMH", "frais": 99, "date": "2025-12-05"},
    ])
    journal = suivre(date(2026, 10, 1), date(2027, 1, 4), grimpe, lignes)
    donnees = newsletter(date(2027, 1, 4), reglages(), journal=journal, lignes=lignes)
    point = dict(donnees["point"]["lignes"])
    assert donnees["point"]["titre"] == "Décembre et l'année 2026 en un coup d'œil"
    assert "depuis le 1er octobre" in point["Année 2026"]
    assert point["Plus-values des ventes en 2026"] == "+120\u00a0€"
    assert point["Frais d'ordre notés en 2026"] == "7,75\u00a0€"


def test_le_point_sans_montants():
    lignes = portefeuille(operations=[{"genre": "dividende", "nom": "LVMH", "montant": 28, "date": "2027-02-10"}])
    journal = suivre(date(2027, 1, 4), date(2027, 3, 1), grimpe, lignes)
    donnees = newsletter(date(2027, 3, 1), reglages(rubriques={"montants": False}), journal=journal, lignes=lignes)
    for nom, texte in donnees["point"]["lignes"]:
        assert "€" not in texte, nom


# --------------------------------------------------------------------- les astuces

def test_une_astuce_par_semaine_puis_plus_rien():
    choix = reglages()
    choix["liens"] = {"tableau_de_bord": "https://claude.ai/artifact/exemple"}
    journal = suivre(date(2027, 1, 4), date(2027, 1, 6), stable)
    vues = []
    for numero in range(150):
        jour = date(2027, 1, 6) + timedelta(days=numero)
        donnees = newsletter(jour, choix, journal=journal)
        if donnees["astuce"]:
            vues.append((jour, donnees["astuce"]["id"]))
            envoyer(donnees, journal)
            # Avec Claude, le journal revient de la base : seules les cent dernières pages sont relues.
            journal = {**journal_depuis_pages([page_du_jour(journal, jour)]), "envois": journal["envois"]}
    identifiants = []
    for numero, (jour, identifiant) in enumerate(vues):
        identifiants.append(identifiant)
        assert numero == 0 or (jour - vues[numero - 1][0]).days >= 7
    assert len(set(identifiants)) == len(identifiants) >= 10


def test_pas_d_astuce_sur_une_option_deja_utilisee():
    journal = suivre(date(2027, 1, 4), date(2027, 1, 6), stable)
    for astuce in lire_json(CHEMIN_ASTUCES)["astuces"]:
        if astuce["id"] != "regle":
            journal["notes"].append({"id": "astuce:" + astuce["id"], "date": "2026-01-01"})
    assert newsletter(date(2027, 1, 6), reglages(), journal=journal)["astuce"]["id"] == "astuce:regle"
    assert newsletter(date(2027, 1, 6), reglages(alertes={"ma_regle": "j'attends"}), journal=journal)["astuce"] is None
    assert newsletter(date(2027, 1, 6), reglages(rubriques={"astuces": False}), journal=journal)["astuce"] is None
    assert not deja_note(journal, "astuce:regle")


def test_les_astuces_parlent_de_vraies_options():
    connues = []
    for question in charger_questions():
        connues.append(question["id"])
    for astuce in lire_json(CHEMIN_ASTUCES)["astuces"]:
        tutoiement, vouvoiement = astuce["texte"]
        assert max(len(tutoiement), len(vouvoiement)) < 170, astuce["id"]
        for mot in (" ton ", " ta ", " tes ", " toi", "-moi si ", " te "):
            assert mot not in f" {vouvoiement.lower()} " or mot == "-moi si ", (astuce["id"], mot)
        for identifiant in astuce["si"]:
            assert identifiant in connues, astuce["id"]


def test_chaque_note_a_sa_phrase():
    for cle in ("noter_limite", "noter_division", "noter_regroupement", "noter_sous", "noter_dessus", "noter_baisse", "noter_poids", "noter_cinq_ans_bientot", "noter_cinq_ans"):
        assert len(TOURNURES[cle]) == 2
