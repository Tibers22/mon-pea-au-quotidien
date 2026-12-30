"""Le calendrier des lignes : une date sans source ne s'affiche jamais."""

import copy
import json
from datetime import date

import pytest
from conftest import DOSSIER

from moteur.echeances import a_venir, ajouter_recherches, calendrier_vide, fiche_a_chercher, fiche_de, lignes_a_chercher
from moteur.outils import ErreurClaire
from moteur.reglages import completer

JOUR = date(2026, 12, 23)
PORTEFEUILLE = {"lignes": [
    {"nom": "TotalEnergies", "code": "EPA:TTE"}, {"nom": "Airbus", "code": "EPA:AIR"},
    {"nom": "Sans code", "code": ""}, {"nom": "Air Liquide", "code": "EPA:AI"},
]}
RESULTATS = {
    "date": "2027-01-05", "type": "resultats", "quoi": "Résultats annuels", "source_url": "https://example.com/agenda",
}


def reglages(**rubriques):
    return completer({"pea": {"a_un_pea": True, "valeurs_suivies": [{"nom": "LVMH", "code": "EPA:MC"}, {"nom": "Danone", "code": "EPA:BN"}]},
                      "rubriques": rubriques})


def trouve(code, *evenements):
    return {"lignes": [{"code": code, "evenements": list(evenements)}]}


def test_un_etf_capitalisant_n_a_rien_a_annoncer():
    lignes = {"lignes": [{"nom": "ETF Monde", "code": "EPA:CW8"}, {"nom": "ETF CAC 40 distribuant", "code": "EPA:CAC"}]}
    choix = completer({"pea": {"a_un_pea": True}})
    assert lignes_a_chercher(calendrier_vide(), choix, lignes, JOUR) == [
        {"nom": "ETF CAC 40 distribuant", "code": "EPA:CAC", "cherche": ["rendez-vous", "fiche"]},
        {"nom": "ETF Monde", "code": "EPA:CW8", "cherche": ["fiche"]},  # ses frais, une fois par an
    ]
    choix["rubriques"]["point_du_mois"] = False  # sans point du mois, les frais ne servent à rien
    assert lignes_a_chercher(calendrier_vide(), choix, lignes, JOUR) == [
        {"nom": "ETF CAC 40 distribuant", "code": "EPA:CAC", "cherche": ["rendez-vous"]},
    ]


def test_quatre_valeurs_par_jour_puis_une_fois_par_mois():
    calendrier = calendrier_vide()
    a_faire = lignes_a_chercher(calendrier, reglages(), PORTEFEUILLE, JOUR)
    codes = []
    for valeur in a_faire:
        codes.append(valeur["code"])
    assert codes == ["EPA:TTE", "EPA:AIR", "EPA:AI", "EPA:MC"]
    for code in codes:
        ajouter_recherches(calendrier, trouve(code), reglages(), PORTEFEUILLE, JOUR)  # rien trouvé : c'est noté aussi
    assert lignes_a_chercher(calendrier, reglages(), PORTEFEUILLE, JOUR) == [
        {"nom": "Danone", "code": "EPA:BN", "cherche": ["rendez-vous"]},
        {"nom": "Sans code", "code": "SANS:sans code", "cherche": ["fiche"]},  # un fonds sans cotation : sa zone et ses frais
    ]
    assert len(lignes_a_chercher(calendrier, reglages(), PORTEFEUILLE, date(2027, 1, 21))) == 2
    assert len(lignes_a_chercher(calendrier, reglages(), PORTEFEUILLE, date(2027, 1, 22))) == 4
    assert lignes_a_chercher(calendrier_vide(), reglages(calendrier=False, point_du_mois=False), PORTEFEUILLE, JOUR) == []


def test_fiche_d_un_fonds():
    """Les frais sont sourcés, l'inconnu reste inconnu, et la recherche n'est refaite qu'au bout d'un an."""
    calendrier = calendrier_vide()
    fiche = {"genre": "fonds", "zone": "Europe", "frais": 1.8, "source_url": "https://example.com/dic.pdf"}
    ajouter_recherches(calendrier, {"lignes": [{"code": "SANS:sans code", "fiche": fiche}]}, reglages(), PORTEFEUILLE, JOUR)
    assert fiche_de(PORTEFEUILLE["lignes"][2], calendrier) == {"genre": "fonds", "zone": "Europe", "secteur": "", "frais": 1.8}
    assert calendrier["faits"] == {}  # la fiche seule ne vaut pas recherche de rendez-vous
    assert not fiche_a_chercher(PORTEFEUILLE["lignes"][2], calendrier, date(2027, 12, 1))
    assert fiche_a_chercher(PORTEFEUILLE["lignes"][2], calendrier, date(2027, 12, 24))
    rien = {"lignes": [{"code": "SANS:sans code", "fiche": {"genre": "fonds"}}]}
    ajouter_recherches(calendrier, rien, reglages(), PORTEFEUILLE, JOUR)  # rien trouvé : mieux vaut vide que deviné
    assert fiche_de(PORTEFEUILLE["lignes"][2], calendrier)["frais"] is None


@pytest.mark.parametrize("champ,valeur,attendu", [
    ("genre", "obligation", "« genre » vaut"),
    ("zone", "Mars", "« zone » vaut"),
    ("frais", 38, "un pourcentage par an"),
    ("source_url", "", "la source des frais"),
])
def test_fiche_refusee(champ, valeur, attendu):
    fiche = {"genre": "fonds", "zone": "Europe", "frais": 1.8, "source_url": "https://example.com/dic.pdf"}
    fiche[champ] = valeur
    with pytest.raises(ErreurClaire, match=attendu):
        ajouter_recherches(calendrier_vide(), {"lignes": [{"code": "SANS:sans code", "fiche": fiche}]}, reglages(), PORTEFEUILLE, JOUR)


@pytest.mark.parametrize("champ,valeur,attendu", [
    ("source_url", "", "le lien de la source"),
    ("source_url", "http://example.com", "le lien de la source"),
    ("date", "2026-12-22", "déjà passé"),
    ("date", "2029-01-01", "trop loin"),
    ("date", "début janvier", "AAAA-MM-JJ"),
    ("type", "rumeur", "resultats, dividendes, assemblees ou operations"),
    ("montant", 0, "le dividende d'une seule action"),
    ("reponse_avant", "2026-12-01", "la date limite du 2026-12-01 est passée"),
    ("quoi", " ", "il manque « quoi »"),
])
def test_rendez_vous_refuse(champ, valeur, attendu):
    evenement = dict(RESULTATS)
    evenement[champ] = valeur
    calendrier = calendrier_vide()
    with pytest.raises(ErreurClaire, match=attendu):
        ajouter_recherches(calendrier, trouve("EPA:TTE", evenement), reglages(), PORTEFEUILLE, JOUR)
    assert calendrier == calendrier_vide()  # tout ou rien


def test_un_dividende_n_est_pas_detache_un_samedi():
    samedi = dict(RESULTATS)
    samedi["date"] = "2027-01-02"
    ajouter_recherches(calendrier_vide(), trouve("EPA:TTE", samedi), reglages(), PORTEFEUILLE, JOUR)  # des résultats, à la rigueur
    samedi["type"] = "dividendes"
    with pytest.raises(ErreurClaire, match="tombe un week-end"):
        ajouter_recherches(calendrier_vide(), trouve("EPA:TTE", samedi), reglages(), PORTEFEUILLE, JOUR)


def test_valeur_inconnue_ou_fichier_vide():
    with pytest.raises(ErreurClaire, match="n'est pas une valeur suivie"):
        ajouter_recherches(calendrier_vide(), trouve("EPA:XX", RESULTATS), reglages(), PORTEFEUILLE, JOUR)
    with pytest.raises(ErreurClaire, match="il manque « lignes »"):
        ajouter_recherches(calendrier_vide(), {}, reglages(), PORTEFEUILLE, JOUR)


def test_l_exemple_donne_a_l_ia_est_accepte():
    """Le JSON montré dans redaction/consignes.md doit passer tous les contrôles."""
    consignes = (DOSSIER / "redaction" / "consignes.md").read_text(encoding="utf-8")
    exemple = consignes.split("```json\n")[1].split("```")[0]
    exemple = json.loads(exemple.replace("EPA:XXX", "EPA:AI").replace("EPA:YYY", "EPA:TTE").replace("https://…", "https://example.com"))
    calendrier = calendrier_vide()
    ajouter_recherches(calendrier, exemple, reglages(), PORTEFEUILLE, date(2026, 12, 24))
    types = []
    for evenement in calendrier["evenements"]:
        types.append(evenement["type"])
    assert types == ["resultats", "dividendes", "operations"]


def test_une_nouvelle_recherche_remplace_l_ancienne():
    calendrier = calendrier_vide()
    ajouter_recherches(calendrier, trouve("EPA:TTE", RESULTATS), reglages(), PORTEFEUILLE, JOUR)
    ajouter_recherches(calendrier, trouve("EPA:AIR", RESULTATS), reglages(), PORTEFEUILLE, JOUR)
    decale = dict(RESULTATS)
    decale["date"] = "2027-01-07"
    ajouter_recherches(calendrier, trouve("EPA:TTE", decale), reglages(), PORTEFEUILLE, JOUR)
    dates = []
    for evenement in calendrier["evenements"]:
        dates.append((evenement["code"], evenement["date"]))
    assert dates == [("EPA:AIR", "2027-01-05"), ("EPA:TTE", "2027-01-07")]
    # Airbus est vendu : ses rendez-vous disparaissent au prochain passage.
    reste = {"lignes": [PORTEFEUILLE["lignes"][0]]}
    ajouter_recherches(calendrier, trouve("EPA:TTE", decale), reglages(), reste, JOUR)
    assert len(calendrier["evenements"]) == 1
    assert list(calendrier["faits"]) == ["EPA:TTE"]


def test_affichage_selon_les_choix():
    calendrier = calendrier_vide()
    dividende = {"date": "2026-12-30", "type": "dividendes", "quoi": "Détachement de 0,85 €", "source_url": "https://example.com/d", "a_confirmer": True}
    assemblee = {"date": "2026-12-29", "type": "assemblees", "quoi": "Assemblée générale", "source_url": "https://example.com/ag"}
    ajouter_recherches(calendrier, trouve("EPA:TTE", RESULTATS, dividende, assemblee), reglages(), PORTEFEUILLE, JOUR)

    def affiches(jour, bilan=False, **pea):
        choix = reglages()
        choix["pea"].update(pea)
        types = []
        for evenement in a_venir(copy.deepcopy(calendrier), choix, PORTEFEUILLE, jour, bilan):
            types.append(evenement["type"])
        return types

    assert affiches(JOUR) == ["dividendes", "resultats"]
    assert affiches(JOUR, calendrier_avance=7) == ["dividendes"]
    assert affiches(JOUR, calendrier_types=["assemblees"]) == ["assemblees"]
    assert affiches(date(2026, 12, 27), bilan=True, calendrier_avance=7) == ["dividendes", "resultats"]  # toute la semaine suivante
    assert affiches(date(2027, 1, 6)) == []
