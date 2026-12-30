"""Le graphique et le bilan : les versements ne doivent jamais passer pour une performance."""

from datetime import date, datetime, timedelta

import pytest

from moteur.calculs import valoriser
from moteur.calendrier import PARIS
from moteur.cours import creer_cours
from moteur.historique import (
    creer_graphique, creer_releve, ecart_de_la_semaine, ecart_depuis_la_derniere, ecart_depuis_la_mise_a_jour,
    newsletters_avant_le_graphique,
)
from moteur.journal import journal_vide, noter_releve


def cours_du(jour, **prix):
    """Des cours de clôture : cours_du(date, TTE=78.5, PX1=8200)."""
    codes = {"TTE": "EPA:TTE", "AIR": "EPA:AIR", "PX1": "INDEXEURO:PX1"}
    moment = datetime(jour.year, jour.month, jour.day, 17, 35, tzinfo=PARIS)
    cours = {}
    for nom, valeur in prix.items():
        devise = "EUR"
        if nom == "PX1":
            devise = None
        cours[codes[nom]] = creer_cours(nom, codes[nom], valeur, valeur, moment, devise, "essai")
    return cours


def portefeuille(**quantites):
    lignes = []
    for nom, quantite in quantites.items():
        lignes.append({"nom": nom, "code": "EPA:" + nom, "quantite": quantite, "pru": None})
    return {"lignes": lignes, "especes": None}


def ajouter(journal, jour, lignes, **prix):
    """Fait le relevé d'un jour et le range, comme après un envoi."""
    cours = cours_du(jour, **prix)
    releve = creer_releve(journal, lignes, cours, valoriser(lignes, cours), jour)
    noter_releve(journal, releve)
    return releve


LUNDI = date(2026, 12, 14)


def test_un_versement_ne_fait_pas_monter_la_part():
    journal = journal_vide()
    ajouter(journal, LUNDI, portefeuille(TTE=10), TTE=100)
    releve = ajouter(journal, LUNDI + timedelta(days=1), portefeuille(TTE=50), TTE=100)  # 4 000 € de plus
    assert releve["part"] == 100
    assert "5000" not in str(releve)  # le journal ne garde aucun montant
    releve = ajouter(journal, LUNDI + timedelta(days=2), portefeuille(TTE=50), TTE=110)
    assert releve["part"] == pytest.approx(110)


def test_une_ligne_achetee_ou_vendue_ne_fausse_rien():
    journal = journal_vide()
    ajouter(journal, LUNDI, portefeuille(TTE=10), TTE=100)
    # Airbus arrive : il n'a pas de cours d'avant, il ne compte qu'à partir du lendemain.
    assert ajouter(journal, LUNDI + timedelta(days=1), portefeuille(TTE=10, AIR=5), TTE=102, AIR=200)["part"] == pytest.approx(102)
    releve = ajouter(journal, LUNDI + timedelta(days=2), portefeuille(TTE=10, AIR=5), TTE=102, AIR=210)
    assert releve["part"] == pytest.approx(102 * 2070 / 2020, abs=0.001)
    # TotalEnergies est vendu.
    releve = ajouter(journal, LUNDI + timedelta(days=3), portefeuille(AIR=5), AIR=210)
    assert releve["part"] == pytest.approx(102 * 2070 / 2020, abs=0.001)


def test_un_cours_manquant_n_est_pas_une_chute():
    journal = journal_vide()
    ajouter(journal, LUNDI, portefeuille(TTE=10, AIR=5), TTE=100, AIR=200)
    releve = ajouter(journal, LUNDI + timedelta(days=1), portefeuille(TTE=10, AIR=5), TTE=101)
    assert releve["part"] == pytest.approx(101)


def test_depuis_la_mise_a_jour():
    """Le cas le plus courant : la newsletter part à 7 h, et le portefeuille est mis à jour dans la journée."""
    journal = journal_vide()
    mise_a_jour = LUNDI + timedelta(days=1)
    ajouter(journal, LUNDI, portefeuille(TTE=10), TTE=95)
    ajouter(journal, mise_a_jour, portefeuille(TTE=10), TTE=100)

    # Quarante titres de plus, sur une ligne déjà suivie : 4 000 € versés ne sont pas 4 000 € gagnés.
    apres = portefeuille(TTE=50)
    jour = mise_a_jour + timedelta(days=1)
    releve = ajouter(journal, jour, apres, TTE=102)
    ecart = ecart_depuis_la_mise_a_jour(journal, releve, apres, mise_a_jour, jour)
    assert (ecart["depuis"], round(ecart["montant"]), round(ecart["pourcent"], 2)) == ("2026-12-15", 100, 2)

    # Une ligne nouvelle, elle, n'a pas de cours ce matin-là : on part du premier relevé qui la connaît.
    apres = portefeuille(TTE=10, AIR=5)
    releve = ajouter(journal, jour, apres, TTE=102, AIR=200)
    assert ecart_depuis_la_mise_a_jour(journal, releve, apres, mise_a_jour, jour) is None
    releve = ajouter(journal, jour + timedelta(days=1), apres, TTE=102, AIR=210)
    ecart = ecart_depuis_la_mise_a_jour(journal, releve, apres, mise_a_jour, jour + timedelta(days=1))
    assert (ecart["depuis"], round(ecart["montant"])) == ("2026-12-16", 50)


def test_mise_a_jour_du_week_end():
    """Le samedi, les derniers cours connus sont ceux du vendredi : la date affichée reste celle de la mise à jour."""
    journal = journal_vide()
    lignes = portefeuille(TTE=10)
    lundi = LUNDI + timedelta(days=7)
    cours = cours_du(LUNDI + timedelta(days=4), TTE=100)
    noter_releve(journal, creer_releve(journal, lignes, cours, valoriser(lignes, cours), lundi))
    releve = ajouter(journal, lundi + timedelta(days=2), lignes, TTE=101)
    ecart = ecart_depuis_la_mise_a_jour(journal, releve, lignes, lundi - timedelta(days=2), lundi + timedelta(days=2))
    assert (ecart["depuis"], round(ecart["pourcent"], 2)) == ("2026-12-19", 1)
    assert ecart_depuis_la_mise_a_jour(journal, releve, lignes, None, lundi) is None
    # Une mise à jour bien plus ancienne que l'historique : mieux vaut se taire que donner une autre période.
    assert ecart_depuis_la_mise_a_jour(journal, releve, lignes, lundi - timedelta(days=60), lundi + timedelta(days=2)) is None


def test_graphique_a_partir_de_trois_points():
    journal = journal_vide()
    lignes = portefeuille(TTE=10)
    for numero, prix in enumerate((100, 101)):
        releve = ajouter(journal, LUNDI + timedelta(days=numero), lignes, TTE=prix)
        assert creer_graphique(journal, releve, "aucun", LUNDI + timedelta(days=numero)) is None
        assert newsletters_avant_le_graphique(journal, releve, "aucun", LUNDI + timedelta(days=numero)) == 2 - numero
    releve = ajouter(journal, LUNDI + timedelta(days=2), lignes, TTE=104)
    graphique = creer_graphique(journal, releve, "aucun", LUNDI + timedelta(days=2))
    assert graphique["pea"] == pytest.approx([0, 1, 4])
    assert graphique["dates"] == ["2026-12-14", "2026-12-15", "2026-12-16"]
    assert graphique["comparaison"] is None
    assert newsletters_avant_le_graphique(journal, releve, "aucun", LUNDI + timedelta(days=2)) == 0


def test_la_comparaison_part_du_meme_jour():
    """L'indice n'est suivi que depuis le deuxième jour : les deux courbes commencent là."""
    journal = journal_vide()
    lignes = portefeuille(TTE=10)
    ajouter(journal, LUNDI, lignes, TTE=90)
    ajouter(journal, LUNDI + timedelta(days=1), lignes, TTE=100, PX1=8000)
    ajouter(journal, LUNDI + timedelta(days=2), lignes, TTE=101)  # l'indice manque ce jour-là
    jour = LUNDI + timedelta(days=3)
    releve = ajouter(journal, jour, lignes, TTE=102, PX1=8080)
    graphique = creer_graphique(journal, releve, "cac40", jour)
    assert graphique["pea"] == pytest.approx([0, 1, 2], abs=0.001)  # la part est gardée avec quatre décimales
    assert graphique["comparaison"]["points"] == pytest.approx([0, 0, 1], abs=0.001)
    assert graphique["comparaison"]["note"] == "hors dividendes"


def test_trente_points_au_plus():
    journal = journal_vide()
    for numero in range(45):
        releve = ajouter(journal, LUNDI + timedelta(days=numero), portefeuille(TTE=10), TTE=100 + numero)
    graphique = creer_graphique(journal, releve, "aucun", LUNDI + timedelta(days=44))
    assert len(graphique["pea"]) == 30
    assert graphique["pea"][0] == 0


def test_bilan_de_la_semaine():
    """Le samedi, on compare à la dernière séance de la semaine d'avant."""
    journal = journal_vide()
    lignes = portefeuille(TTE=10, AIR=5)
    ajouter(journal, date(2026, 12, 11), lignes, TTE=90, AIR=190, PX1=7900)
    # La newsletter du lundi matin donne encore les cours du vendredi 18.
    vendredi = date(2026, 12, 18)
    cours = cours_du(vendredi, TTE=100, AIR=200, PX1=8000)
    noter_releve(journal, creer_releve(journal, lignes, cours, valoriser(lignes, cours), date(2026, 12, 21)))
    ajouter(journal, date(2026, 12, 23), lignes, TTE=103, AIR=199, PX1=8010)
    samedi = date(2026, 12, 26)
    cours = cours_du(date(2026, 12, 24), TTE=104, AIR=198, PX1=8040)
    releve = creer_releve(journal, lignes, cours, valoriser(lignes, cours), samedi)
    semaine = ecart_de_la_semaine(journal, releve, lignes, {"INDEXEURO:PX1": "CAC 40"}, samedi)
    assert semaine["depuis"] == "2026-12-18"
    assert semaine["montant"] == pytest.approx(30)
    assert semaine["pourcent"] == pytest.approx(1.5)
    assert semaine["lignes"][0]["nom"] == "TTE"
    assert semaine["lignes"][1]["variation"] == pytest.approx(-1)
    assert semaine["autres"][0]["variation"] == pytest.approx(0.5)


def test_bilan_de_la_premiere_semaine():
    journal = journal_vide()
    lignes = portefeuille(TTE=10)
    cours = cours_du(LUNDI, TTE=100)
    releve = creer_releve(journal, lignes, cours, valoriser(lignes, cours), LUNDI)
    assert ecart_de_la_semaine(journal, releve, lignes, {}, date(2026, 12, 19)) is None  # rien à comparer
    noter_releve(journal, releve)
    ajouter(journal, date(2026, 12, 16), lignes, TTE=104)
    cours = cours_du(date(2026, 12, 18), TTE=105)
    releve = creer_releve(journal, lignes, cours, valoriser(lignes, cours), date(2026, 12, 19))
    semaine = ecart_de_la_semaine(journal, releve, lignes, {}, date(2026, 12, 19))
    assert (semaine["depuis"], round(semaine["pourcent"], 2)) == ("2026-12-14", 5)


def test_depuis_la_derniere_newsletter():
    """Seulement pour qui ne la reçoit pas tous les jours."""
    journal = journal_vide()
    lignes = portefeuille(TTE=10)
    ajouter(journal, LUNDI, lignes, TTE=100)
    for ecoules, attendu in ((3, None), (7, 2)):
        jour = LUNDI + timedelta(days=ecoules)
        cours = cours_du(jour, TTE=102)
        releve = creer_releve(journal, lignes, cours, valoriser(lignes, cours), jour)
        ecart = ecart_depuis_la_derniere(journal, releve, lignes, jour)
        if attendu is None:
            assert ecart is None
        else:
            assert ecart["pourcent"] == pytest.approx(attendu)
            assert ecart["depuis"] == "2026-12-14"
