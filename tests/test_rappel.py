"""Le message de fin de newsletter, les niveaux de suivi, et le retour en arrière."""

import json
from datetime import date, datetime
from pathlib import Path

import pytest
from conftest import DOSSIER

from moteur.calendrier import PARIS
from moteur.cours import lire_feuille_de_cours
from moteur.journal import (
    deja_annoncee, explication_a_donner, journal_depuis_pages, journal_vide, messages_traites, noter_annonce, noter_message, page_du_jour,
    rappel_a_faire,
)
from moteur.mise_en_page import composer_newsletter
from moteur.outils import lire_json
from moteur.preparation import creer_brief, preparer
from moteur.rappel import boite_relue, cacher_les_montants, liens_du_rappel, message_du_jour
from moteur.reglages import completer, ecrire_valeur
from moteur.styles import STYLES, creer_theme
from moteur.texte_brut import texte_newsletter

MOMENT = datetime(2026, 12, 24, 7, 15, tzinfo=PARIS)
JOUR = date(2026, 12, 24)
COURS_GOOGLE = DOSSIER / "exemples" / "cours-google.json"
CONTENU = {"essentiel": ["Paris gagne un peu."], "actualites": []}
LECTURE = {
    "origine": "captures", "affiche": {"lignes": 2},
    "lignes": [
        {"nom": "TotalEnergies", "quantite": 40, "pru": "55,30", "cours": "79,00", "valeur": "3 160,00"},
        {"nom": "Air Liquide", "quantite": 15, "pru": "170,10", "cours": "172,34", "valeur": "2 585,10"},
    ],
}


def portefeuille(**autres):
    """Un portefeuille rangé, deux lignes."""
    resultat = {
        "lignes": [
            {"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 40.0, "pru": 55.3},
            {"nom": "Air Liquide", "isin": "FR0000120073", "code": "EPA:AI", "quantite": 15.0, "pru": 170.1},
        ],
        "especes": None, "date_maj": "2026-12-01", "manque": [],
    }
    resultat.update(autres)
    return resultat


def newsletter(reglages, contenu_du_pea, journal=None, attente=None):
    """La page, le texte et les données d'une newsletter avec ce portefeuille."""
    if journal is None:
        journal = journal_vide()
    cours = lire_feuille_de_cours((DOSSIER / "exemples" / "cours.csv").read_text(encoding="utf-8"))
    donnees = preparer(reglages, contenu_du_pea, cours, journal, MOMENT, attente=attente)
    return composer_newsletter(creer_theme(reglages), donnees, CONTENU), texte_newsletter(donnees, CONTENU), donnees


# ----------------------------------------------------------------- le rythme

def test_toutes_les_deux_semaines():
    journal = journal_vide()
    assert not rappel_a_faire(journal, "quinzaine", date(2026, 12, 11), JOUR)
    assert rappel_a_faire(journal, "quinzaine", date(2026, 12, 10), JOUR)
    assert not rappel_a_faire(journal, "jamais", date(2020, 1, 1), JOUR)
    journal["rappels"].append({"date": "2026-12-20"})
    assert not rappel_a_faire(journal, "quinzaine", date(2026, 12, 1), JOUR)  # pas deux fois la même semaine


def test_l_explication_revient_au_rythme_choisi():
    journal = journal_vide()
    assert explication_a_donner(journal, "jamais", JOUR)  # toujours une première fois
    journal["rappels"].append({"date": "2026-12-20"})
    assert not explication_a_donner(journal, "jamais", date(2027, 6, 1))
    assert not explication_a_donner(journal, "quinzaine", JOUR)
    assert explication_a_donner(journal, "quinzaine", date(2027, 1, 3))


# ---------------------------------------------------------------- les boutons

def test_liens_selon_l_installation(monkeypatch, reglages_avec_pea):
    monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "liens.tableau_de_bord", "https://claude.ai/artifact/abc#portefeuille")
    liens = liens_du_rappel(reglages, JOUR)
    assert liens["rien"] == "https://claude.ai/artifact/abc#rien-au-2026-12-24"
    assert liens["maj"] == "https://claude.ai/artifact/abc#portefeuille"

    ecrire_valeur(reglages, "liens.tableau_de_bord", "")
    liens = liens_du_rappel(reglages, JOUR)
    assert liens["mode"] == "mail"
    assert liens["rien"].startswith("mailto:camille@example.com?subject=Mon%20PEA%20%3A%20rien%20n%27a%20chang%C3%A9&body=")

    assert "pi%C3%A8ce%20jointe" not in liens["maj"]  # on ne propose pas ce que l'IA ne sait pas lire
    reglages_avec_pea["installation"] = {"pieces_jointes": True}
    avec_pieces = liens_du_rappel(completer(reglages_avec_pea), JOUR)
    assert avec_pieces["mode"] == "mail_avec_pieces" and "pi%C3%A8ce%20jointe" in avec_pieces["maj"]

    ecrire_valeur(reglages, "envoi.mode", "resend")  # la boîte mail n'est pas reliée : personne ne lirait la réponse
    assert liens_du_rappel(reglages, JOUR)["mode"] == "ia"

    reglages_avec_pea["installation"]["autre_boite"] = True  # elle la lit ailleurs que dans la boîte reliée à l'IA
    ailleurs = completer(reglages_avec_pea)
    assert liens_du_rappel(ailleurs, JOUR)["mode"] == "ia" and not boite_relue(ailleurs)

    monkeypatch.setenv("GITHUB_REPOSITORY", "camille/ma-newsletter")
    assert liens_du_rappel(reglages, JOUR)["maj"] == "https://github.com/camille/ma-newsletter/upload/main/mes-donnees"


# ------------------------------------------------------- ce que dit le mail

@pytest.mark.parametrize("style", list(STYLES))
def test_rappel_avec_deux_boutons(reglages_avec_pea, style):
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "apparence.style", style)
    ecrire_valeur(reglages, "pea.frequence_maj", "quinzaine")
    page, texte, donnees = newsletter(reglages, portefeuille())
    assert donnees["rappel"]["genre"] == "mise_a_jour"
    assert "As-tu acheté ou vendu depuis" in page
    assert page.count("Rien n'a changé") == 1 and page.count("Mettre à jour mon PEA") == 1
    assert page.index("Rien n'a changé") > page.index("Ton PEA")  # à la fin
    assert "1er décembre" in texte
    confirme = newsletter(reglages, portefeuille(confirme_le="2026-12-20"))[2]
    assert not confirme["rappel"]


@pytest.mark.parametrize("style", list(STYLES))
def test_sans_assez_d_informations_comme_sans_pea(reglages_avec_pea, style):
    """Ni rubrique vide ni chiffre faux : une newsletter générale, et un mot qui dit pourquoi."""
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "apparence.style", style)
    vide = portefeuille(lignes=[], manque=["des lignes pour environ 9\u00a0000\u00a0€"])
    page, texte, donnees = newsletter(reglages, vide)
    assert donnees["avec_pea"] is False and donnees["pea"] is None
    assert "je fais comme si tu n'en avais pas" in page and "9\u00a0000" in page
    assert "Envoyer mon PEA" in page and "je fais comme si tu n'en avais pas" in texte
    brief = creer_brief(reglages, donnees, journal_vide(), MOMENT)
    assert brief["sujets"] == ["general"] and "lignes_du_pea" not in brief
    journal = journal_vide()
    journal["rappels"].append({"date": "2026-12-23"})
    assert "comme si tu n'en avais pas" not in newsletter(reglages, vide, journal)[0]  # pas tous les matins


@pytest.mark.parametrize("style", list(STYLES))
def test_suivi_partiel_dit_chaque_jour(reglages_avec_pea, style):
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "apparence.style", style)
    partiel = portefeuille(date_maj="2026-12-23")
    partiel["lignes"][1]["quantite"] = None
    page, texte, donnees = newsletter(reglages, partiel)
    assert donnees["suivi"] == "partiel"
    assert "Suivi partiel" in page and "le nombre de titres pour Air Liquide" in page and "Suivi partiel" in texte
    brief = creer_brief(reglages, donnees, journal_vide(), MOMENT)
    assert brief["suivi_du_pea"].startswith("partiel")
    for texte_de_ligne in brief["lignes_du_pea"]:
        assert "du PEA" not in texte_de_ligne  # un poids calculé sur une partie du PEA doit le dire

    for ligne in partiel["lignes"]:
        ligne["quantite"] = None
    page, texte, donnees = newsletter(reglages, partiel)
    assert donnees["suivi"] == "noms"
    assert "Je ne connais pas tes quantités" in page and "Poids" not in page and "TotalEnergies" in page
    lignes_du_brief = creer_brief(reglages, donnees, journal_vide(), MOMENT)["lignes_du_pea"]
    assert "%" in lignes_du_brief[0] and "du PEA" not in lignes_du_brief[0]


def test_questions_en_attente(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    attente = {"le": "2026-12-23", "questions": [{"id": "complet", "constat": "Il manque 1\u00a0240,00\u00a0€ pour arriver au total affiché."}]}
    page = newsletter(reglages, portefeuille(date_maj="2026-12-20"), attente=attente)[0]
    assert "1\u00a0240,00" in page and "je garde la version d'avant" in page and "Répondre" in page
    ecrire_valeur(reglages, "rubriques.montants", False)
    page = newsletter(reglages, portefeuille(date_maj="2026-12-20"), attente=attente)[0]
    assert "240" not in page and "Il manque … pour arriver" in page
    journal = journal_vide()
    journal["rappels"].append({"date": "2026-12-30"})
    assert not message_du_jour(reglages, portefeuille(date_maj="2026-12-20"), journal, attente, date(2027, 1, 4))  # plus chaque matin


def test_montants_caches():
    reglages = {"rubriques": {"montants": False}}
    assert cacher_les_montants(["Il manque 2\u00a0540,57\u00a0€.", "le gain serait de \u22126\u00a0090,00\u00a0€, 3 lignes"], reglages) == [
        "Il manque ….", "le gain serait de …, 3 lignes",
    ]


def test_c_est_note_une_seule_fois(reglages_avec_pea):
    reglages = completer(reglages_avec_pea)
    journal = journal_vide()
    change = portefeuille(date_maj="2026-12-23", changements=["Air Liquide : 10 titres avant, 15 maintenant"])
    assert "C'est noté" not in newsletter(reglages, change, journal)[0]  # première newsletter : rien à confirmer
    journal["envois"].append({"date": "2026-12-23", "objet": "x", "actualites": []})
    page = newsletter(reglages, change, journal)[0]
    assert "C'est noté le 23 décembre. Air Liquide\u00a0: 10 titres avant, 15 maintenant." in page
    journal["annonces"].append({"date": "2026-12-24", "maj": "2026-12-23"})
    assert "C'est noté" not in newsletter(reglages, change, journal)[0]
    confirme = portefeuille(date_maj="2026-11-01", confirme_le="2026-12-24")
    assert "ton PEA est à jour au 24 décembre" in newsletter(reglages, confirme, journal)[0]


# ------------------------------------------------- les commandes, de bout en bout

def deposer(atelier, lecture):
    """Écrit la fiche de l'IA, puis la fait lire."""
    chemin = atelier.donnees / "fiche.json"
    chemin.write_text(json.dumps(lecture), encoding="utf-8")
    return atelier.lancer("lire-portefeuille", chemin)


def test_lire_repondre_enregistrer_revenir(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    code, texte = deposer(atelier, LECTURE)
    assert code == 0 and "TotalEnergies : 40 titres" in texte and "Rien ne manque" in texte
    assert not (atelier.donnees / "portefeuille.json").exists()  # lire n'enregistre rien
    assert atelier.lancer("enregistrer-portefeuille")[0] == 0

    suite = {"origine": "captures", "lignes": [{"nom": "TotalEnergies", "quantite": 50}]}
    texte = deposer(atelier, suite)[1]
    assert "[complet]" in texte and "[disparues]" in texte and "40 titres avant, 50 maintenant" in texte
    code, texte = atelier.lancer("enregistrer-portefeuille")
    assert code == 1 and "complet, disparues" in texte
    code, texte = atelier.lancer("enregistrer-portefeuille", "--reponse", "complet=oui", "--reponse", "disparues=oui")
    assert code == 0, texte
    assert lire_json(atelier.donnees / "portefeuille.json")["lignes"][0]["quantite"] == 50

    assert "2 lignes" in atelier.lancer("versions")[1]
    assert atelier.lancer("revenir")[0] == 0
    assert len(lire_json(atelier.donnees / "portefeuille.json")["lignes"]) == 2
    assert atelier.lancer("revenir")[0] == 0  # et on peut revenir du retour
    assert lire_json(atelier.donnees / "portefeuille.json")["lignes"][0]["quantite"] == 50
    assert atelier.lancer("revenir", "9")[0] == 1


def test_mettre_en_attente_puis_newsletter(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    deposer(atelier, LECTURE)
    atelier.lancer("enregistrer-portefeuille")
    deposer(atelier, {"origine": "captures", "lignes": [{"nom": "TotalEnergies", "quantite": 50}]})
    code, texte = atelier.lancer("enregistrer-portefeuille", "--en-attente")
    assert code == 0 and "portefeuille/en_attente" in texte
    assert atelier.lancer("preparer", "--cours", COURS_GOOGLE)[0] == 0
    donnees = atelier.lire("donnees.json")
    assert donnees["rappel"]["genre"] == "questions" and len(donnees["pea"]["lignes"]) == 2  # l'ancien reste en service
    deposer(atelier, LECTURE)
    atelier.lancer("enregistrer-portefeuille")
    assert not (atelier.donnees / "portefeuille-en-attente.json").exists()


def test_sans_suivi_puis_retour(atelier, reglages_avec_pea):
    """« Je ne peux pas t'en donner plus » : comme sans PEA. Puis de bonnes captures arrivent, et le suivi reprend."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    deposer(atelier, {"origine": "captures", "lignes": [{"nom": "TotalEnergies"}], "affiche": {"titres": "30 000"}})
    code, texte = atelier.lancer("enregistrer-portefeuille", "--sans-suivi")
    assert code == 0, texte
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    donnees = atelier.lire("donnees.json")
    assert donnees["avec_pea"] is False and donnees["rappel"]["genre"] == "incomplet"
    assert "aucun suivi" in atelier.lancer("verifier")[1]
    assert deposer(atelier, LECTURE)[0] == 0
    assert atelier.lancer("enregistrer-portefeuille")[0] == 0
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert atelier.lire("donnees.json")["avec_pea"] is True


def test_un_pea_pas_encore_donne_puis_ouvert_puis_garni(atelier, reglages_avec_pea):
    """« Il me manque les lignes du PEA » n'a pas de sens pour qui n'a rien donné, ni pour qui n'a encore rien acheté."""
    reglages_avec_pea["liens"] = {"tableau_de_bord": "https://claude.ai/artifact/x"}
    atelier.ecrire("reglages.json", reglages_avec_pea)

    def matin(jour):
        moment = f"{jour}T07:05:00"
        assert atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant=moment)[0] == 0
        (atelier.sortie / "contenu.json").write_text(json.dumps(CONTENU), encoding="utf-8")
        code, texte = atelier.lancer("composer", maintenant=moment)
        assert code == 0, texte
        atelier.lancer("noter", "newsletter", maintenant=moment)
        return atelier.lire("donnees.json"), atelier.lire("newsletter.txt")

    donnees, texte = matin("2026-12-23")
    assert donnees["rappel"]["genre"] == "pas_encore" and "Je ne connais pas encore ton PEA" in texte
    assert not matin("2026-12-24")[0]["rappel"]  # une fois, puis au rythme choisi

    code, texte = atelier.lancer("operation", "versement", "--montant", "10000", "--premier", "--date", "2026-12-24", maintenant="2026-12-24T18:00:00")
    assert code == 0, texte
    donnees, texte = matin("2026-12-28")
    assert donnees["rappel"]["genre"] == "vide" and not donnees["avec_pea"]
    assert "C'est noté le 24 décembre. Versement de 10" in texte and "Ton PEA n'a aucune ligne pour l'instant" in texte
    assert "#achat" in texte and "Il me manque" not in texte
    donnees, texte = matin("2026-12-29")
    assert not donnees["rappel"] and donnees["note"] is None  # dit une seule fois

    code, texte = atelier.lancer("operation", "achat", "TotalEnergies", "--quantite", "5", "--prix", "79", "--date", "2026-12-29", maintenant="2026-12-29T18:00:00")
    assert code == 0, texte
    donnees, texte = matin("2026-12-30")
    assert donnees["avec_pea"] is True and "chat de 5 titres TotalEnergies" in texte


def test_rien_n_a_change(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", portefeuille(date_maj="2026-11-01"))
    assert atelier.lancer("rien-na-change", "--le", "2027-02-01")[0] == 1  # pas dans le futur
    code, texte = atelier.lancer("rien-na-change", "--le", "2026-12-20")
    assert code == 0 and "20 décembre" in texte
    atelier.lancer("rien-na-change", "--le", "2026-12-02")
    range_ = lire_json(atelier.donnees / "portefeuille.json")
    assert (range_["date_maj"], range_["confirme_le"]) == ("2026-11-01", "2026-12-20")  # un vieux mail ne recule rien
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert not atelier.lire("donnees.json")["rappel"]


def test_rien_n_a_change_en_mode_github(atelier, reglages_avec_pea):
    """Avec le seul fichier du courtier, la confirmation se garde dans le journal."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    (atelier.donnees / "portefeuille.csv").write_text("Nom;ISIN;Quantité;PRU\nTotalEnergies;FR0000120271;40;55,30\n", encoding="utf-8")
    atelier.ecrire("journal.json", {"fichier": None})
    atelier.lancer("preparer", "--cours", COURS_GOOGLE, maintenant="2026-11-02T07:12:00")
    (atelier.sortie / "contenu.json").write_text(json.dumps(CONTENU), encoding="utf-8")
    atelier.lancer("composer", maintenant="2026-11-02T07:12:00")
    atelier.lancer("noter", "newsletter", maintenant="2026-11-02T07:12:00")
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert atelier.lire("donnees.json")["rappel"]["genre"] == "mise_a_jour"
    assert atelier.lancer("rien-na-change")[0] == 0
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert not atelier.lire("donnees.json")["rappel"]


def test_quantites_estimees_une_fois_les_cours_connus(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    deposer(atelier, {"origine": "captures", "affiche": {"lignes": 1}, "lignes": [{"nom": "TotalEnergies", "valeur": "3 161,00"}]})
    code, texte = atelier.lancer("enregistrer-portefeuille", "--reponse", "quantites=estimer")
    assert code == 0, texte
    code, texte = atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    assert "Quantités estimées d'après la valeur affichée : TotalEnergies" in texte
    ligne = lire_json(atelier.donnees / "portefeuille.json")["lignes"][0]
    assert (ligne["quantite"], ligne["estimee"]) == (40, True)
    assert "a_estimer" not in ligne
    assert "estimé" in atelier.lire("donnees.json")["manque"][0]


def test_une_sauvegarde_suffit_pour_changer_d_assistant(atelier, tmp_path, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    deposer(atelier, LECTURE)
    atelier.lancer("enregistrer-portefeuille")
    atelier.ecrire("journal.json", {"envois": [{"date": "2026-12-22", "objet": "x", "actualites": []}]})
    code, texte = atelier.lancer("sauvegarder")
    assert code == 0 and "reglages, portefeuille, journal" in texte
    sauvegarde = (atelier.sortie / "mon-pea-donnees.json").read_text(encoding="utf-8")

    dossier = tmp_path / "ailleurs"
    dossier.mkdir()
    ailleurs = type(atelier)(dossier)
    chemin = dossier / "mon-pea-donnees.json"
    chemin.write_text(sauvegarde, encoding="utf-8")
    code, texte = ailleurs.lancer("importer", chemin)
    assert code == 0 and "portefeuille" in texte
    for nom in ("reglages.json", "portefeuille.json", "journal.json"):
        assert lire_json(ailleurs.donnees / nom) == lire_json(atelier.donnees / nom), nom


def test_messages_de_l_ia(atelier, reglages_avec_pea):
    """La réponse de l'IA à un mail de la personne : « C'est noté, la newsletter passe à dix minutes. »"""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("portefeuille.json", portefeuille(date_maj="2026-12-20"))
    atelier.lancer("preparer", "--cours", COURS_GOOGLE)
    contenu = {**CONTENU, "messages": ["C'est noté : la newsletter passe à dix minutes."]}
    (atelier.sortie / "contenu.json").write_text(json.dumps(contenu), encoding="utf-8")
    code, texte = atelier.lancer("composer")
    assert code == 0, texte
    assert "passe à dix minutes" in atelier.lire("newsletter.html") and "passe à dix minutes" in atelier.lire("newsletter.txt")
    contenu["messages"] = ["a", "b", "c", "d"]
    (atelier.sortie / "contenu.json").write_text(json.dumps(contenu), encoding="utf-8")
    assert "« messages »" in atelier.lancer("composer")[1]


def test_les_reponses_de_la_personne(atelier, reglages_avec_pea):
    """La recherche ne vise que les messages envoyés par la personne, et un message traité ne l'est pas deux fois."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.ecrire("journal.json", {"envois": [{"date": "2026-12-22", "objet": "x", "actualites": []}]})
    demande = json.loads(atelier.lancer("messages")[1])
    assert demande["recherche"] == 'in:anywhere in:sent to:camille@example.com subject:("Mon PEA" OR "Le Quotidien PEA") after:2026/12/21'
    assert demande["deja_traites"] == []
    # La newsletter part de sa propre boîte : elle est aussi dans les messages envoyés.
    assert demande["objets_a_ignorer"] == ["Le Quotidien PEA : mail de test", "x"]
    assert atelier.lancer("noter", "message", "abc123")[0] == 0
    assert atelier.lancer("noter", "message", "abc123")[0] == 0
    assert atelier.lancer("noter", "message")[0] == 1
    assert json.loads(atelier.lancer("messages")[1])["deja_traites"] == ["abc123"]

    reglages_avec_pea["envoi"]["mode"] = "resend"
    atelier.ecrire("reglages.json", reglages_avec_pea)
    assert "n'est pas reliée" in atelier.lancer("messages")[1]


def test_le_journal_garde_les_messages_dans_la_page_du_jour():
    journal = journal_vide()
    noter_message(journal, JOUR, "abc")
    noter_annonce(journal, JOUR, "2026-12-23")
    page = page_du_jour(journal, JOUR)
    assert (page["messages"], page["annonce"]) == (["abc"], "2026-12-23")
    reconstruit = journal_depuis_pages([page])
    assert messages_traites(reconstruit) == ["abc"] and deja_annoncee(reconstruit, "2026-12-23")


def test_en_texte_simple_le_message_ne_parle_pas_de_bouton(reglages_avec_pea):
    """Sans mise en page, il n'y a pas de bouton : le texte dit quoi écrire et à qui."""
    reglages = completer(reglages_avec_pea)
    ecrire_valeur(reglages, "liens.tableau_de_bord", "")
    page, texte, donnees = newsletter(reglages, portefeuille(date_maj="2026-10-01"))
    assert donnees["rappel"]["liens"]["mode"] == "mail"
    assert "mailto:" in page and "Le bouton prépare" in page
    assert "bouton" not in texte and "avec « Mon PEA » dans l'objet" in texte and "mailto:" not in texte


def test_reprendre_une_lecture_en_attente(atelier, reglages_avec_pea):
    """La réponse arrive le lendemain : on repart de la même lecture, sans redemander les captures."""
    atelier.ecrire("reglages.json", reglages_avec_pea)
    fiche = {"origine": "captures", "affiche": {"lignes": 2}, "lignes": [
        {"nom": "TotalEnergies", "quantite": "50", "cours": "56,40", "valeur": "2 820,00"},
        {"nom": "Sanofi", "quantite": "2", "cours": "88,20", "valeur": "1 764,00", "doutes": {"quantite": "chiffre flou"}},
    ]}
    code, texte = deposer(atelier, fiche)
    assert "[valeur:sanofi]" in texte, texte
    atelier.lancer("enregistrer-portefeuille", "--en-attente")
    attente = str(atelier.donnees / "portefeuille-en-attente.json")
    code, texte = atelier.lancer("lire-portefeuille", attente, "--reponse", "valeur:sanofi=calculee")
    assert code == 0 and "Sanofi : 20 titres" in texte, texte
    assert atelier.lancer("enregistrer-portefeuille")[0] == 0
    quantites = {}
    for ligne in lire_json(atelier.donnees / "portefeuille.json")["lignes"]:
        quantites[ligne["nom"]] = ligne["quantite"]
    assert quantites == {"TotalEnergies": 50, "Sanofi": 20}
    assert not Path(attente).exists()


def test_les_envies_arrivent_dans_le_brief(reglages_avec_pea):
    """« Moins de pétrole, plus de techno » : ses mots, tels quels, pour l'IA qui écrit. Rien si elle n'a rien demandé."""
    reglages = completer(reglages_avec_pea)
    donnees = newsletter(reglages, portefeuille(date_maj="2026-12-23"))[2]
    assert "envies" not in creer_brief(reglages, donnees, journal_vide(), MOMENT)
    ecrire_valeur(reglages, "actualites.envies", "  Moins de pétrole, plus de techno.  ")
    assert creer_brief(reglages, donnees, journal_vide(), MOMENT)["envies"] == "Moins de pétrole, plus de techno."
