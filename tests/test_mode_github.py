"""Le mode sans IA, d'un bout à l'autre, sans Internet et sans envoyer de mail."""

import json
from datetime import date, datetime
from http.client import IncompleteRead

import pytest
from conftest import DOSSIER

import newsletter
from moteur import titres_presse
from moteur.calendrier import PARIS
from moteur.outils import ErreurClaire, simplifier

FLUX = """<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0"><channel>
<item><title>L'inflation ralentit en zone euro - Le Journal</title><link>https://example.com/{cle}/1</link>
<pubDate>Tue, 22 Dec 2026 17:30:00 GMT</pubDate><source url="https://example.com">Le Journal</source></item>
<item><title>Un vieil article - Le Journal</title><link>https://example.com/{cle}/2</link>
<pubDate>Tue, 15 Dec 2026 08:00:00 GMT</pubDate><source url="https://example.com">Le Journal</source></item>
<item><title>Lien douteux - Ailleurs</title><link>javascript:alert(1)</link>
<pubDate>Tue, 22 Dec 2026 18:00:00 GMT</pubDate><source url="https://example.com">Ailleurs</source></item>
<item><title>Nouvelle de {cle} - Le Quotidien Test</title><link>https://example.com/{cle}/3</link>
<pubDate>Tue, 22 Dec 2026 20:00:00 GMT</pubDate><source url="https://example.com">Le Quotidien Test</source></item>
</channel></rss>"""


@pytest.fixture
def bureau(tmp_path, monkeypatch):
    """Remplace Internet et la boîte mail. Renvoie la liste des mails qui seraient partis."""
    donnees = tmp_path / "donnees"
    donnees.mkdir()
    monkeypatch.setattr(newsletter, "DOSSIER_DONNEES", donnees)
    monkeypatch.setattr(newsletter, "SORTIE", tmp_path / "sortie")
    monkeypatch.setenv("NEWSLETTER_MAINTENANT", "2026-12-23T07:12:00")
    recherches = []

    def faux_telechargement(recherche, jours):
        recherches.append(f"{recherche} sur {jours} jours")
        return titres_presse.lire_flux(FLUX.format(cle=f"sujet{len(recherches)}"))

    def faux_chercher(reglages, portefeuille, moment, deja, jours):
        return titres_presse.chercher_titres(reglages, portefeuille, moment, deja, jours, faux_telechargement)

    partis = []

    def fausse_poste(reglages, objet, page, texte):
        partis.append({"objet": objet, "page": page, "texte": texte})

    monkeypatch.setattr(newsletter, "chercher_titres", faux_chercher)
    monkeypatch.setattr(newsletter, "envoyer", fausse_poste)
    return {"donnees": donnees, "partis": partis, "recherches": recherches}


def lancer_quotidien():
    cours = str(DOSSIER / "exemples" / "cours-google.json")
    return newsletter.main(["quotidien", "--cours", cours, "--envoyer"])


def installer(bureau, nom, **changements):
    """Range les réglages d'exemple, avec des changements comme envoi={"bilan": "samedi"}."""
    reglages = json.loads((DOSSIER / "exemples" / nom).read_text(encoding="utf-8"))
    for etape, valeurs in changements.items():
        reglages.setdefault(etape, {}).update(valeurs)
    (bureau["donnees"] / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")


def test_newsletter_avec_pea(bureau):
    installer(bureau, "reglages-avec-pea.json")
    source = DOSSIER / "exemples" / "portefeuille-3-excel.xlsx"
    (bureau["donnees"] / "portefeuille.xlsx").write_bytes(source.read_bytes())
    assert lancer_quotidien() == 0
    mail = bureau["partis"][0]
    assert mail["objet"].startswith("Le Quotidien PEA : CAC 40 +1,07")
    assert "Nouvelle de sujet1" in mail["page"]
    assert "Un vieil article" not in mail["page"]
    assert "javascript:" not in mail["page"]
    assert mail["page"].count("inflation ralentit en zone euro") == 1  # le même titre dans deux recherches
    assert any_contient(bureau["recherches"], "TotalEnergies")

    journal = json.loads((bureau["donnees"] / "journal.json").read_text(encoding="utf-8"))
    assert journal["envois"][0]["date"] == "2026-12-23"
    assert journal["fichier"]["date"] == "2026-12-23"
    assert journal["releves"][0]["part"] == 100


def any_contient(textes, morceau):
    """Vrai si un des textes contient ce morceau."""
    for texte in textes:
        if morceau in texte:
            return True
    return False


def test_newsletter_sans_pea(bureau):
    installer(bureau, "reglages-sans-pea.json")
    assert lancer_quotidien() == 0
    assert "Ton PEA" not in bureau["partis"][0]["page"]
    assert "\u00a0min" not in bureau["partis"][0]["page"]  # des titres à parcourir : pas de temps de lecture
    assert not any_contient(bureau["recherches"], "TotalEnergies")


def test_une_lecon_par_jour_jamais_la_meme(bureau, monkeypatch):
    installer(bureau, "reglages-avec-pea.json")
    assert lancer_quotidien() == 0
    monkeypatch.setenv("NEWSLETTER_MAINTENANT", "2026-12-24T07:12:00")
    assert lancer_quotidien() == 0
    journal = json.loads((bureau["donnees"] / "journal.json").read_text(encoding="utf-8"))
    premiere, seconde = journal["lecons"]
    assert premiere["titre"] != seconde["titre"]
    assert simplifier(premiere["titre"]) in simplifier(bureau["partis"][0]["texte"])
    assert simplifier(seconde["titre"]) in simplifier(bureau["partis"][1]["texte"])


def test_sans_mini_lecon(bureau):
    installer(bureau, "reglages-avec-pea.json", rubriques={"mini_lecon": False})
    assert lancer_quotidien() == 0
    journal = json.loads((bureau["donnees"] / "journal.json").read_text(encoding="utf-8"))
    assert journal["lecons"] == []


def test_pas_d_envoi_le_week_end(bureau, monkeypatch):
    installer(bureau, "reglages-avec-pea.json")
    monkeypatch.setenv("NEWSLETTER_MAINTENANT", "2026-12-26T07:12:00")
    assert lancer_quotidien() == 0
    assert bureau["partis"] == []


def test_jamais_deux_fois_le_meme_jour(bureau):
    installer(bureau, "reglages-avec-pea.json")
    assert lancer_quotidien() == 0
    assert lancer_quotidien() == 0  # GitHub relance parfois une tâche
    assert len(bureau["partis"]) == 1


def test_le_bilan_du_samedi(bureau, monkeypatch):
    installer(bureau, "reglages-avec-pea.json", envoi={"bilan": "samedi"})
    monkeypatch.setenv("NEWSLETTER_MAINTENANT", "2026-12-26T07:12:00")
    assert lancer_quotidien() == 0
    assert bureau["partis"][0]["objet"].startswith("Le Quotidien PEA, la semaine : ")
    assert any_contient(bureau["recherches"], "sur 7 jours")


def test_en_pause(bureau):
    installer(bureau, "reglages-avec-pea.json", envoi={"reprise": "2027-01-04"})
    assert lancer_quotidien() == 0
    assert bureau["partis"] == []


def test_une_source_refusee_n_apparait_pas(bureau):
    installer(bureau, "reglages-avec-pea.json", actualites={"sources_evitees": "quotidien test", "en_plus": ["crypto"]})
    assert lancer_quotidien() == 0
    page = bureau["partis"][0]["page"]
    assert "Nouvelle de sujet" not in page
    assert "inflation ralentit" in page
    assert any_contient(bureau["recherches"], "bitcoin")


def test_un_envoi_rate_n_est_pas_note(bureau, monkeypatch):
    installer(bureau, "reglages-avec-pea.json")

    def panne(reglages, objet, page, texte):
        raise ErreurClaire("La clé a été refusée.")

    monkeypatch.setattr(newsletter, "envoyer", panne)
    assert lancer_quotidien() == 1  # GitHub prévient la personne quand une exécution échoue
    assert not (bureau["donnees"] / "journal.json").exists()


def test_presse_en_panne_la_newsletter_part_quand_meme(bureau, monkeypatch):
    installer(bureau, "reglages-avec-pea.json")
    monkeypatch.setattr(newsletter, "chercher_titres", lambda *arguments: [])
    assert lancer_quotidien() == 0
    assert "Le CAC 40 gagne" in bureau["partis"][0]["texte"]


def test_les_etf_ne_sont_pas_cherches_dans_la_presse():
    reglages = {"pea": {"valeurs_suivies": [{"nom": "Airbus", "code": "EPA:AIR"}, {"nom": "Un ETF inconnu", "code": "EPA:ZZZ"}]}}
    lignes = {"lignes": [
        {"nom": "Amundi MSCI World Swap", "code": "EPA:CW8"}, {"nom": "TotalEnergies", "code": "EPA:TTE"}, {"nom": "Airbus", "code": "EPA:AIR"},
        {"nom": "iShares Core UCITS EUR", "code": ""},
    ]}
    assert titres_presse.noms_a_chercher(reglages, lignes) == ["Airbus", "TotalEnergies"]


def test_google_actualites_en_panne(monkeypatch):
    for panne in (TimeoutError("trop long"), ConnectionResetError("coupé"), IncompleteRead(b"")):
        def fausse_ouverture(*arguments, panne=panne, **options):
            raise panne
        monkeypatch.setattr(titres_presse.urllib.request, "urlopen", fausse_ouverture)
        assert titres_presse.telecharger("CAC 40", 1) == []


def test_un_flux_abime_ne_bloque_rien():
    assert titres_presse.lire_flux("<rss><pas fini") == []
    assert titres_presse.lire_flux("<!DOCTYPE x [<!ENTITY a 'b'>]><rss/>") == []


def test_fraicheur_des_titres():
    moment = datetime(2026, 12, 23, 7, 12, tzinfo=PARIS)
    titres = titres_presse.lire_flux(FLUX.format(cle="x"))
    assert len(titres) == 3  # le lien douteux est déjà écarté
    gardes = titres_presse.trier_titres(titres, moment, [], 10)
    assert len(gardes) == 2
    gardes = titres_presse.trier_titres(titres, moment, [], 10, jours=8)
    assert len(gardes) == 3


def test_periode_couverte():
    journal = {"envois": [{"date": "2026-12-18"}]}
    assert titres_presse.jours_a_couvrir(journal, date(2026, 12, 21), False) == 3  # du vendredi au lundi
    assert titres_presse.jours_a_couvrir(journal, date(2027, 1, 20), False) == 7
    assert titres_presse.jours_a_couvrir({"envois": []}, date(2026, 12, 21), False) == 1
    assert titres_presse.jours_a_couvrir(journal, date(2026, 12, 19), True) == 7


def test_une_operation_sur_le_fichier_du_courtier(bureau, monkeypatch, capsys):
    """Un achat noté sur GitHub s'ajoute au fichier déposé. Un nouveau fichier reprend la main, sans perdre l'historique."""
    installer(bureau, "reglages-avec-pea.json")
    donnees = bureau["donnees"]
    (donnees / "portefeuille.xlsx").write_bytes((DOSSIER / "exemples" / "portefeuille-3-excel.xlsx").read_bytes())
    avant = newsletter.charger_portefeuille(donnees)
    nom = avant["lignes"][0]["nom"]
    quantite = avant["lignes"][0]["quantite"]
    assert newsletter.main(["operation", "--quantite=5", "--prix=50", "--montant=", "--facteur=", "--confirme", "--", "achat", nom]) == 0
    assert "C'est noté" in capsys.readouterr().out
    assert newsletter.charger_portefeuille(donnees)["lignes"][0]["quantite"] == quantite + 5
    assert lancer_quotidien() == 0
    assert newsletter.main(["revenir"]) == 0
    assert newsletter.charger_portefeuille(donnees)["lignes"][0]["quantite"] == quantite
    newsletter.main(["operation", "--montant=9", "--confirme", "--", "dividende", nom])

    # La personne dépose un nouvel export, sans rien effacer.
    (donnees / "portefeuille.xlsx").unlink()
    (donnees / "portefeuille.csv").write_bytes((DOSSIER / "exemples" / "portefeuille-1-csv-anglais.csv").read_bytes())
    apres = newsletter.charger_portefeuille(donnees)
    assert apres["origine"] == "fichier" and apres["operations"][-1]["montant"] == 9
    monkeypatch.setenv("NEWSLETTER_MAINTENANT", "2026-12-24T07:12:00")
    assert lancer_quotidien() == 0


def test_le_bouton_d_achat_mene_au_bon_formulaire(bureau, monkeypatch):
    monkeypatch.setenv("GITHUB_REPOSITORY", "camille/ma-newsletter")
    installer(bureau, "reglages-avec-pea.json", pea={"achat_regulier": "mois", "achat_jour": 23, "achat_montant": 300})
    (bureau["donnees"] / "portefeuille.xlsx").write_bytes((DOSSIER / "exemples" / "portefeuille-3-excel.xlsx").read_bytes())
    assert lancer_quotidien() == 0
    assert "https://github.com/camille/ma-newsletter/actions/workflows/operation.yml" in bureau["partis"][0]["page"]
