"""Le script d'alerte de Google Sheets, exécuté avec un faux tableur."""

import copy
import json
import re
import shutil
import subprocess

import pytest
from conftest import DOSSIER

from moteur import alertes, cours
from moteur.importation import etat_du_script, lire_feuille_alertes

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node n'est pas installé")

SCENARIO = json.loads((DOSSIER / "tests" / "scenario-alertes.json").read_text(encoding="utf-8"))


def jouer(dossier, **changements):
    """Lance le script avec le scénario, modifié si besoin."""
    scenario = copy.deepcopy(SCENARIO)
    for nom, valeur in changements.items():
        if nom == "reglages":
            for ligne in scenario["alertes"]:
                if ligne[0] in valeur:
                    ligne[1] = valeur[ligne[0]]
        else:
            scenario[nom] = valeur
    chemin = dossier / "scenario.json"
    chemin.write_text(json.dumps(scenario), encoding="utf-8")
    commande = ["node", str(DOSSIER / "tests" / "faux_google.js"), str(chemin)]
    resultat = json.loads(subprocess.run(commande, capture_output=True, text=True, timeout=60, check=True).stdout)
    resultat["essais"] = []
    vrais = []
    for mail in resultat["mails"]:
        if "(test)" in mail["subject"]:
            resultat["essais"].append(mail)
        else:
            vrais.append(mail)
    resultat["mails"] = vrais
    return resultat


def test_un_seul_mail_pour_la_bonne_valeur(tmp_path):
    resultat = jouer(tmp_path)
    assert len(resultat["mails"]) == 1  # deux passages, un seul mail
    mail = resultat["mails"][0]
    assert mail["to"] == "camille@example.com"
    assert mail["subject"] == "Alerte : TotalEnergies perd 7,3 %"
    assert "pas un conseil en investissement" in mail["htmlBody"]
    for nom in ("CAC 40", "Airbus", "Vieille", "Division", "Cassée", "Actions du monde"):
        assert nom not in mail["htmlBody"]
    assert resultat["declencheurs"] == 1  # « activer » deux fois ne crée pas deux réveils


def test_le_moteur_sait_relire_le_journal_du_script(tmp_path):
    lues = lire_feuille_alertes({"values": jouer(tmp_path)["journal"]})[1]
    assert lues == [{"date": "2026-12-28", "heure": "14:10", "nom": "TotalEnergies", "code": "EPA:TTE", "variation": -7.27}]


@pytest.mark.parametrize("changements", [
    {"reglages": {"Alertes actives": "non"}},
    {"reglages": {"Seuil (%)": 8}},
    {"reglages": {"En pause, reprise le": "2027-01-04"}},
    {"reglages": {"En pause, reprise le": "04/01/2027"}},
    {"reglages": {"En pause, reprise le": "@2027-01-04 00:00"}},  # Google Sheets en a fait une date
    {"reglages": {"Vérifications par séance": 2}},  # 11 h et 16 h : rien à 14 h
    {"maintenant": "2026-12-27T13:10:00Z"},  # un dimanche
    {"maintenant": "2026-12-28T12:10:00Z"},  # 13 h 10 à Paris
])
def test_silence(tmp_path, changements):
    assert jouer(tmp_path, **changements)["mails"] == []


def test_la_pause_finit_toute_seule(tmp_path):
    assert len(jouer(tmp_path, reglages={"En pause, reprise le": "2026-12-28"})["mails"]) == 1


def test_les_hausses_si_on_les_demande(tmp_path):
    mail = jouer(tmp_path, reglages={"Mouvements surveillés": "baisses et hausses"})["mails"][0]
    assert mail["subject"] == "Alerte : 2 forts mouvements, dont TotalEnergies qui perd 7,3 %"
    assert "Airbus gagne 6,3" in mail["htmlBody"]


TITRES_DES_PRIX = ["Réglage", "Valeur", "", "Date", "Heure", "Nom", "Code", "Variation (%)", "Cours", "", "Code suivi", "Prix bas (€)", "Prix haut (€)", "Raison"]


def avec_des_prix(*prix, regle=""):
    """L'onglet « Alertes » avec des prix à surveiller à droite, et la règle de la personne."""
    lignes = copy.deepcopy(SCENARIO["alertes"]) + [["Ma règle", regle]]
    lignes[2] = TITRES_DES_PRIX
    for numero, ligne in enumerate(prix):
        while len(lignes[3 + numero]) < 10:
            lignes[3 + numero].append("")
        lignes[3 + numero] += ligne
    return lignes


def test_un_prix_note_est_franchi(tmp_path):
    """Airbus monte de 6 %, sous le seuil des hausses demandées : seul le prix noté déclenche le mail."""
    alertes = avec_des_prix(["EPA:AIR", "", 215, "les avions, sur dix ans"], regle="j'attends deux jours")
    mail = jouer(tmp_path, alertes=alertes, cours=SCENARIO["cours"][:3] + [SCENARIO["cours"][5]])["mails"][0]
    assert mail["subject"] == "Alerte : Airbus passe au-dessus de 215\u00a0€"
    assert "Soit 220\u00a0€, au-dessus des 215\u00a0€ que tu avais notés." in mail["htmlBody"]
    assert "les avions, sur dix ans" in mail["htmlBody"]
    assert "j'attends deux jours" not in mail["htmlBody"]  # la règle est pour les mauvais jours

    deux = jouer(tmp_path, alertes=avec_des_prix(["EPA:AIR", "", 215, ""], ["EPA:TTE", "75,5", "", ""], regle="j'attends deux jours"))["mails"][0]
    assert deux["subject"] == "Alerte : 2 valeurs à regarder, dont TotalEnergies qui perd 7,3 %"
    assert "Soit 73,10\u00a0€, sous les 75,50\u00a0€ que tu avais notés." in deux["htmlBody"]
    assert "Ta règle, écrite à froid : « j'attends deux jours »." in deux["htmlBody"]


@pytest.mark.parametrize("prix", [
    ["EPA:AIR", "", 206, ""],  # déjà au-dessus la veille : la newsletter l'a dit
    ["EPA:AIR", "", 221, ""],  # pas encore atteint
    ["EPA:OLD", 55, "", ""],  # franchi, mais le cours n'est pas du jour
    ["EPA:DIV", 50, "", ""],  # division du titre probable
])
def test_prix_note_sans_mail(tmp_path, prix):
    cours = []
    for ligne in SCENARIO["cours"]:
        if ligne[0] != "TotalEnergies":
            cours.append(ligne)
    assert jouer(tmp_path, alertes=avec_des_prix(prix), cours=cours)["mails"] == []


def test_un_prix_en_euros_pour_une_valeur_en_couronnes(tmp_path):
    cours = SCENARIO["cours"][:3] + [
        ["Novo Nordisk", "CPH:NOVO-B", "portefeuille", 400, 410, "", "@2026-12-28 13:55", "DKK"],
        ["1 DKK en euros", "CURRENCY:DKKEUR", "change", 0.134, "n/d", "", "n/d", "n/d"],  # tout ce que Google en dit
    ]
    mail = jouer(tmp_path, cours=cours, alertes=avec_des_prix(["CPH:NOVO-B", 54, "", ""]))["mails"][0]
    assert "Soit 53,60\u00a0€, sous les 54\u00a0€ que tu avais notés." in mail["htmlBody"]
    # Le taux de change sert au calcul, il n'a pas sa place dans le mail.
    assert "DKK" not in mail["htmlBody"]
    assert jouer(tmp_path, cours=cours[:4], alertes=avec_des_prix(["CPH:NOVO-B", 54, "", ""]))["mails"] == []  # sans taux, on se tait


def test_un_indice_qui_chute(tmp_path):
    resultat = jouer(tmp_path, reglages={"Alerte sur les indices": "oui"})
    assert "CAC 40 perd 15,7" in resultat["mails"][0]["htmlBody"]


def test_un_indice_americain_garde_la_bonne_heure(tmp_path):
    """Google donne l'heure de New York : 10 h 40 là-bas, 16 h 40 à Paris."""
    cours = SCENARIO["cours"][:3] + [["S&P 500", "INDEXSP:.INX", "indice", 7000, 7290, "", "@2026-12-28 10:40", ""]]
    reglages = {"Alerte sur les indices": "oui", "Vérifications par séance": 2}
    resultat = jouer(tmp_path, cours=cours, maintenant="2026-12-28T15:50:00Z", reglages=reglages)
    assert "Cours relevé à 16:40" in resultat["mails"][0]["htmlBody"]
    # La clôture de la veille n'est pas une nouvelle du jour.
    cours[3][6] = "@2026-12-24 13:00"
    assert jouer(tmp_path, cours=cours, maintenant="2026-12-28T15:50:00Z", reglages=reglages)["mails"] == []


def test_sans_adresse_le_mail_va_au_proprietaire(tmp_path):
    resultat = jouer(tmp_path, reglages={"Adresse mail": ""})
    assert resultat["mails"][0]["to"] == "moi@example.com"


def test_le_mail_de_test_dit_si_la_surveillance_tourne(tmp_path):
    assert "n'est pas en route : choisis « activer »" in jouer(tmp_path, appels=["tester"])["essais"][0]["body"]
    active = jouer(tmp_path, appels=["activer"])["essais"]
    assert len(active) == 1 and "vérifiées vers 11 h, 14 h et 17 h" in active[0]["body"]
    coupees = jouer(tmp_path, appels=["activer"], reglages={"Alertes actives": "non"})["essais"][0]
    assert "les alertes sont coupées" in coupees["body"]
    sans_valeur = jouer(tmp_path, appels=["activer"], cours=SCENARIO["cours"][:4])["essais"][0]
    assert "aucune valeur à surveiller" in sans_valeur["body"]


def test_le_script_dit_qu_il_est_passe(tmp_path):
    """Même un dimanche, même sans alerte : la date sert à voir que le script vit."""
    dimanche = jouer(tmp_path, maintenant="2026-12-27T13:10:00Z", appels=["activer", "verifierLesCours"])
    assert etat_du_script({"values": dimanche["journal"]}) == {"active_le": "2026-12-27 14:10", "dernier_passage": "2026-12-27 14:10"}
    jamais = jouer(tmp_path, appels=["tester"])
    assert etat_du_script({"values": jamais["journal"]}) == {"active_le": "", "dernier_passage": ""}


def test_memes_regles_que_le_moteur():
    script = (DOSSIER / "google-sheets" / "alertes.gs").read_text(encoding="utf-8")
    page = (DOSSIER / "tableau-de-bord" / "page.js").read_text(encoding="utf-8")
    heures = "const HEURES_DE_PASSAGE = { 1: [14], 2: [11, 16], 3: [11, 14, 17] };"
    assert heures in script
    assert heures in page
    assert alertes.HEURES_DE_PASSAGE == {1: [14], 2: [11, 16], 3: [11, 14, 17]}
    assert f"const AGE_MAX_EN_MINUTES = {alertes.AGE_MAX_EN_MINUTES};" in script
    assert f"const SEUIL_DES_INDICES = {alertes.SEUIL_DES_INDICES};" in script
    fuseaux = script[script.index("const FUSEAUX = {"):script.index("};", script.index("const FUSEAUX = {"))]
    assert dict(re.findall(r'(\w+): "([\w/]+)"', fuseaux)) == cours.FUSEAUX
