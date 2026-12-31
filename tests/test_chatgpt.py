"""Le chemin de ChatGPT, rejoué dans les conditions du premier essai (31 décembre 2026).

Un ZIP de GitHub au lieu d'un clone, aucune bibliothèque Python, aucun accès à Internet, et des cours
lus par un connecteur Google Drive dont on ne connaît pas la forme exacte.
"""

import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import types
import zipfile
from urllib.parse import unquote

import pytest
from conftest import DOSSIER

from moteur import DEPOT, PAGE_D_ESSAI, VERSION
from moteur import cours as module_cours
from moteur.cours import lire_feuille_de_cours, lire_yfinance
from moteur.importation import importer
from moteur.nouveautes import lire_les_nouveautes
from moteur.outils import ErreurClaire
from moteur.paquet import commit_du_dossier, empaqueter_en_zip

FEUILLE = "https://docs.google.com/spreadsheets/d/" + "1AbCdEfGhIjKlMnOpQrStUvWxYz0123456789abcdefgh" + "/edit"  # inventée
TITRES = ["Nom", "Code", "Groupe", "Cours", "Clôture veille", "Variation", "Heure du cours", "Devise"]
LIGNES = [
    TITRES,
    ["CAC 40", "INDEXEURO:PX1", "indice", "8 355,68", "8 267,09", "+1,07%", "31/12/2026 14:05", "n/d"],
    ["Euro Stoxx 50", "INDEXSTOXX:SX5E", "indice", "6 241,50", "6 173,03", "+1,11%", "31/12/2026 14:00", "n/d"],
    ["DAX", "INDEXDB:DAX", "indice", "26 305,62", "25 939,93", "+1,41%", "30/12/2026 14:00", "n/d"],
    ["S&P 500", "INDEXSP:.INX", "indice", "7 361,60", "7 318,07", "+0,59%", "31/12/2026 12:29", "n/d"],
    ["Nasdaq-100", "INDEXNASDAQ:NDX", "indice", "27 763,15", "27 528,26", "+0,85%", "31/12/2026 12:29", "n/d"],
]
REGLAGES = {"envoi": {"heure": "07:30"}, "apparence": {"style": "terminal", "fond": "sombre", "couleur": "perso", "couleur_perso": "#7A1FA2"}, "pea": {"a_un_pea": False}}
DEMANDE = (
    f"Installe pour moi la newsletter « Mon PEA au quotidien » : {DEPOT}\nMes réglages sont déjà choisis, les voici.\n"
    + json.dumps({"sauvegarde_du": "2026-12-31", "documents": {"reglages": REGLAGES}}) + "\n"
)


class Isole:
    """Un dossier où l'on lance le programme comme dans un terminal coupé du monde."""

    def __init__(self, programme, maintenant):
        self.programme = programme
        self.maintenant = maintenant

    def lancer(self, *arguments, attendu=0):
        environnement = {
            "PATH": os.environ.get("PATH", ""), "HOME": str(self.programme), "PYTHONTZPATH": "", "PYTHONUTF8": "1", "NEWSLETTER_MAINTENANT": self.maintenant,
            "HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9",
        }
        if "SYSTEMROOT" in os.environ:
            environnement["SYSTEMROOT"] = os.environ["SYSTEMROOT"]
        commande = [sys.executable, "-S", "newsletter.py"]  # -S : sans les bibliothèques installées à côté
        for argument in arguments:
            commande.append(str(argument))
        resultat = subprocess.run(commande, cwd=self.programme, capture_output=True, text=True, encoding="utf-8", env=environnement, timeout=120)
        texte = resultat.stdout + resultat.stderr
        assert resultat.returncode == attendu and "Traceback" not in texte, texte
        return texte.replace("\u00a0", " ")

    def lire(self, nom):
        return json.loads((self.programme / nom).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def zip_de_github(tmp_path_factory):
    """Le fichier que GitHub donne pour la branche main : (chemin, numéro du commit)."""
    if shutil.which("git") is None:
        pytest.skip("git n'est pas installé")
    dossier = tmp_path_factory.mktemp("github")
    projet = dossier / "projet"
    shutil.copytree(DOSSIER, projet, ignore=shutil.ignore_patterns(".git", "__pycache__", "images", "sortie", "tests", "index.html"))
    for commande in (["init", "--quiet"], ["add", "--all"], ["-c", "user.name=E", "-c", "user.email=e@example.com", "commit", "--quiet", "-m", "x"]):
        subprocess.run(["git", "-C", str(projet), *commande], check=True)
    commit = subprocess.run(["git", "-C", str(projet), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
    chemin = dossier / "main.zip"
    subprocess.run(["git", "-C", str(projet), "archive", "--format=zip", "--prefix=mon-pea-au-quotidien-main/", "-o", str(chemin), "HEAD"], check=True)
    assert commit_du_dossier(projet) == commit  # avec Git aussi
    return chemin, commit


def decompresser(archive, ou):
    with zipfile.ZipFile(archive) as contenu:
        contenu.extractall(ou)


def test_installer_sans_internet_puis_ecrire_le_lendemain(zip_de_github, tmp_path):
    archive, commit = zip_de_github
    decompresser(archive, tmp_path)
    ici = Isole(tmp_path / "mon-pea-au-quotidien-main", "2026-12-31T18:30:00")

    # Les réglages de la page, puis l'adresse que l'IA lit dans le compte Gmail.
    demande = tmp_path / "demande.txt"
    demande.write_text(DEMANDE, encoding="utf-8")
    assert "Importé : reglages" in ici.lancer("importer", demande)
    assert "il manque l'adresse mail" in ici.lancer("verifier", attendu=1)
    adresse = tmp_path / "adresse.json"
    adresse.write_text('{"changements": {"envoi.adresse": "camille@example.com"}}', encoding="utf-8")
    assert "camille@example.com (avant : non précisé)" in ici.lancer("importer", adresse)
    assert "du lundi au vendredi, vers 7 h 30" in ici.lancer("verifier")
    assert "0 sur 5 attendus" in ici.lancer("preparer", "--forcer")

    # La feuille de cours : vide au début, puis remplie.
    vide = tmp_path / "vide.json"
    vide.write_text(json.dumps({"values": [TITRES, ["CAC 40", "INDEXEURO:PX1", "indice", "Loading...", "Loading...", "", "", ""]]}), encoding="utf-8")
    assert "relis-la dans dix secondes" in ici.lancer("importer", vide)
    lue = tmp_path / "cours.json"
    lue.write_text(json.dumps({"values": LIGNES}, ensure_ascii=False), encoding="utf-8")
    assert "Cours lus : 5 sur 5" in ici.lancer("importer", lue)
    ici.lancer("test")
    assert "Les cours arrivent-ils ? Oui, 5 sur 5. Clôture du 31 décembre" in (ici.programme / "sortie" / "test.txt").read_text(encoding="utf-8").replace("\u00a0", " ")

    # Deux fichiers pour la bibliothèque, et une consigne sans trou.
    texte = ici.lancer("installer", "--avec", "chatgpt", "--feuille", FEUILLE + "#gid=0")
    assert "du lundi au vendredi, à 7 h 12, heure de Paris" in texte and "« sauvegarde_du » doit valoir 2026-12-31" in texte
    prepares = ici.programme / "sortie" / "installation"
    assert sorted(chemin.name for chemin in prepares.iterdir()) == ["consigne.md", "mon-pea-donnees.json", "mon-pea-programme.zip"]
    consigne = (prepares / "consigne.md").read_text(encoding="utf-8")
    empreinte = hashlib.sha256((prepares / "mon-pea-programme.zip").read_bytes()).hexdigest()
    for attendu in ("camille@example.com", FEUILLE, commit, empreinte, f"v{VERSION}", DEPOT):
        assert attendu in consigne
    assert "{{" not in consigne and not consigne.startswith("---")

    # Le lendemain, un jour férié : la tâche n'a que ces deux fichiers.
    demain = tmp_path / "demain"
    decompresser(prepares / "mon-pea-programme.zip", demain)
    la_bas = Isole(demain / "mon-pea", "2027-01-01T07:12:00")
    assert commit_du_dossier(la_bas.programme) == commit
    assert "Cours lus : 5 sur 5" in la_bas.lancer("importer", prepares / "mon-pea-donnees.json", lue)
    assert "5 cours fiables sur 5" in la_bas.lancer("preparer")
    brief = la_bas.lire("sortie/brief.json")
    assert "camille" not in json.dumps(brief)
    contenu = {"introduction": "Bonjour. La Bourse de Paris est fermée.", "essentiel": ["La Bourse de Paris est fermée aujourd'hui."], "actualites": []}
    (la_bas.programme / "sortie" / "contenu.json").write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")
    la_bas.lancer("composer")
    page = (la_bas.programme / "sortie" / "newsletter.html").read_text(encoding="utf-8")
    assert f"{PAGE_D_ESSAI}#mes-reglages=" in page and "+1,07" in page
    la_bas.lancer("noter", "newsletter")
    la_bas.lancer("sauvegarder")
    garde = la_bas.lire("sortie/mon-pea-donnees.json")
    assert garde["sauvegarde_du"] == "2027-01-01" and garde["documents"]["journal"]["envois"][0]["date"] == "2027-01-01"
    assert garde["documents"]["reglages"]["liens"]["feuille_de_cours"] == FEUILLE

    # Un changement fait sur la page, envoyé dans une conversation.
    changements = tmp_path / "changements.txt"
    changements.write_text('Change ma newsletter.\n{"changements":{"envoi.heure":"18:00","lecture.duree":10}}\n', encoding="utf-8")
    texte = la_bas.lancer("importer", la_bas.programme / "sortie" / "mon-pea-donnees.json", changements)
    assert "18:00 (avant : 07:30)" in texte and "l'horaire de la tâche planifiée" in texte and "la feuille de cours" not in texte
    assert la_bas.lire("mes-donnees/journal.json")["envois"][0]["date"] == "2027-01-01"  # la mémoire reste


def test_le_paquet_est_complet_et_toujours_identique():
    """Une nouvelle conversation y trouve aussi les guides, le script des alertes et le modèle de la feuille."""
    octets, empreinte = empaqueter_en_zip(DOSSIER, "a" * 40)
    assert empaqueter_en_zip(DOSSIER, "a" * 40) == (octets, empreinte) and len(octets) < 1_000_000
    noms = zipfile.ZipFile(io.BytesIO(octets)).namelist()
    for attendu in ("newsletter.py", "AGENTS.md", "installation/avec-chatgpt.md", "installation/taches/newsletter-chatgpt.md", "google-sheets/alertes.gs",
                    "google-sheets/feuille-de-cours.xlsx", "redaction/consignes.md", "donnees/fuseaux/Europe/Paris", "moteur/origine.txt"):
        assert "mon-pea/" + attendu in noms
    for nom in noms:
        assert nom.startswith("mon-pea/") and "/tests/" not in nom and "/docs/" not in nom
        assert not nom.startswith("mon-pea/mes-donnees/") or nom.endswith("LISEZMOI.md")


def test_un_dossier_sans_numero_de_version(tmp_path):
    (tmp_path / "moteur").mkdir()
    (tmp_path / "moteur" / "origine.txt").write_text("$Format:%H$\n", encoding="utf-8")
    with pytest.raises(ErreurClaire, match="numéro de cette version"):
        commit_du_dossier(tmp_path)
    if shutil.which("git"):  # posé dans la copie d'un autre projet : ce numéro-là n'est pas le sien
        for commande in (["init", "--quiet"], ["-c", "user.name=E", "-c", "user.email=e@example.com", "commit", "--quiet", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", str(tmp_path), *commande], check=True)
        (tmp_path / "dedans").mkdir()
        with pytest.raises(ErreurClaire, match="un autre projet"):
            commit_du_dossier(tmp_path / "dedans")


# ------------------------------------------------------------- la lecture de la feuille

def en_csv(separateur):
    lignes = []
    for ligne in [["Mon PEA au quotidien"], []] + LIGNES:
        cases = []
        for case in ligne:
            cases.append(f'"{case}"' if separateur in case else case)
        lignes.append(separateur.join(cases))
    return "\n".join(lignes)


@pytest.mark.parametrize("texte", [
    json.dumps({"values": LIGNES}),
    json.dumps(LIGNES),
    json.dumps({"result": {"spreadsheetId": "x", "valueRanges": [{"range": "Cours!A4:H54", "values": LIGNES}]}}),
    json.dumps([{"type": "text", "content": {"range": "Cours!A4:H54", "values": LIGNES}}]),
    en_csv(","), en_csv(";"), en_csv("\t"),
], ids=["values", "lignes", "emballe", "liste", "virgules", "points-virgules", "tabulations"])
def test_toutes_les_formes_de_la_feuille_de_cours(tmp_path, texte):
    fichier = tmp_path / "cours"
    fichier.write_text(texte, encoding="utf-8")
    assert importer([fichier], tmp_path) == ["cours"]
    lus = lire_feuille_de_cours((tmp_path / "cours.json").read_text(encoding="utf-8"))
    assert len(lus) == 5 and lus["INDEXEURO:PX1"]["cours"] == 8355.68 and lus["INDEXDB:DAX"]["moment"].isoformat() == "2026-12-30T14:00:00+01:00"


def test_cours_et_alertes_dans_une_seule_reponse(tmp_path):
    alertes = json.loads((DOSSIER / "exemples" / "feuille-alertes.json").read_text(encoding="utf-8"))["values"]
    fichier = tmp_path / "tout.json"
    fichier.write_text(json.dumps({"valueRanges": [{"values": LIGNES}, {"values": alertes}]}), encoding="utf-8")
    assert importer([fichier], tmp_path) == ["cours", "feuille_alertes"]


def test_un_fichier_sans_rien_de_lisible_est_signale(atelier, reglages_sans_pea):
    atelier.ecrire("reglages.json", reglages_sans_pea)
    fichier = atelier.donnees.parent / "reponse.txt"
    fichier.write_text("Je n'ai pas pu ouvrir la feuille.", encoding="utf-8")
    code, texte = atelier.lancer("importer", fichier)
    assert code == 1 and "Je n'ai rien reconnu dans" in texte and "Traceback" not in texte


# ------------------------------------------------------------- des pannes qui se distinguent

def test_pas_d_internet_pas_de_bibliotheque_ou_pas_de_cours(monkeypatch):
    for nom in ("HTTPS_PROXY", "https_proxy", "HTTP_PROXY", "http_proxy", "ALL_PROXY", "all_proxy"):
        monkeypatch.delenv(nom, raising=False)

    def personne(*arguments, **options):
        raise OSError("Could not resolve host")

    monkeypatch.setattr(module_cours.socket, "getaddrinfo", personne)
    valeurs = [{"nom": "CAC 40", "code": "INDEXEURO:PX1"}]
    muette = types.SimpleNamespace(Ticker=lambda symbole: (_ for _ in ()).throw(OSError("pas de réponse")))
    for bibliotheque in (None, muette):
        monkeypatch.setitem(sys.modules, "yfinance", bibliotheque)
        with pytest.raises(ErreurClaire, match="n'a pas accès à Internet"):
            lire_yfinance(valeurs)
    monkeypatch.setattr(module_cours.socket, "getaddrinfo", lambda *arguments, **options: [])
    with pytest.raises(ErreurClaire, match="ne donne aucun cours"):
        lire_yfinance(valeurs)
    monkeypatch.setitem(sys.modules, "yfinance", None)
    with pytest.raises(ErreurClaire, match="requirements-yahoo.txt"):
        lire_yfinance(valeurs)


def test_lire_un_excel_sans_sa_bibliotheque(zip_de_github, tmp_path):
    decompresser(zip_de_github[0], tmp_path)
    ici = Isole(tmp_path / "mon-pea-au-quotidien-main", "2026-12-31T18:30:00")
    for fichier in ("portefeuille-3-excel.xlsx", "portefeuille-4-ancien.xls"):
        texte = ici.lancer("lire-portefeuille", f"exemples/{fichier}", attendu=1)
        assert "pip install -r requirements.txt" in texte and "écrire la fiche" in texte
    assert "Lecture :" in ici.lancer("lire-portefeuille", "exemples/portefeuille-1-csv-anglais.csv")  # un CSV n'en a pas besoin


@pytest.mark.parametrize("changements,extrait", [
    ({"envoi.heure": "25:00"}, "l'heure s'écrit comme 07:15"), ({"apparence.styles": "terminal"}, "cette question n'existe pas"), ({"lecture.duree": 7}, "n'est pas un choix possible"),
])
def test_un_changement_faux_ne_change_rien(atelier, reglages_sans_pea, changements, extrait):
    atelier.ecrire("reglages.json", reglages_sans_pea)
    fichier = atelier.donnees.parent / "c.json"
    fichier.write_text(json.dumps({"changements": {**changements, "apparence.fond": "sombre"}}), encoding="utf-8")
    code, texte = atelier.lancer("importer", fichier)
    assert code == 1 and "Rien n'est changé" in texte and extrait in texte.replace("\u00a0", " ")
    assert json.loads((atelier.donnees / "reglages.json").read_text(encoding="utf-8")) == reglages_sans_pea


def test_des_changements_sans_reglages(atelier):
    fichier = atelier.donnees.parent / "c.json"
    fichier.write_text('{"changements": {"apparence.fond": "sombre"}}', encoding="utf-8")
    assert "importe d'abord mon-pea-donnees.json" in atelier.lancer("importer", fichier)[1]


# ------------------------------------------------------------- les liens des mails

def test_les_liens_du_mail_menent_a_chatgpt(atelier, reglages_avec_pea):
    reglages_avec_pea["installation"] = {"assistant": "chatgpt"}
    atelier.ecrire("reglages.json", reglages_avec_pea)
    atelier.lancer("test")
    page, texte = atelier.lire("test.html"), atelier.lire("test.txt")
    assert f'href="{PAGE_D_ESSAI}#mes-reglages=' in page and "Modifier mes" in page and "#mes-reglages=" not in texte  # illisible sans mise en page
    assert "Avec quoi envoyer" not in texte  # il n'y a que Gmail


def test_sans_internet_l_ia_lit_les_nouveautes_une_fois_par_semaine(atelier, reglages_avec_pea):
    atelier.ecrire("reglages.json", reglages_avec_pea)
    cours = DOSSIER / "exemples" / "cours-google.json"
    injoignable = {"NEWSLETTER_DEPOT": "/dossier/qui/n/existe/pas"}
    assert "Nouvelle version ?" not in atelier.lancer("preparer", "--cours", cours, maintenant="2027-01-05T07:15:00", **injoignable)[1]
    texte = atelier.lancer("preparer", "--cours", cours, maintenant="2027-01-04T07:15:00", **injoignable)[1]  # un lundi
    assert "Nouvelle version ?" in texte and "NOUVEAUTES.md avec ton outil web" in texte
    (atelier.sortie / "nouveautes.md").write_text("## 99.0.0, le 1er janvier 2027\n\n- Un changement.\n", encoding="utf-8")
    assert "Nouvelle version ?" not in atelier.lancer("preparer", "--cours", cours, maintenant="2027-01-04T07:15:00", **injoignable)[1]
    assert atelier.lire("donnees.json")["annonce"]["valeurs"]["version"] == "99.0.0"


def test_une_nouvelle_version_se_demande_en_un_clic(atelier, reglages_avec_pea, tmp_path):
    depot = tmp_path / "depot"
    depot.mkdir()
    (depot / "NOUVEAUTES.md").write_text("# Nouveautés\n\n## 99.0.0, le 1er janvier 2027\n\n- Un changement.\n", encoding="utf-8")
    assert lire_les_nouveautes((depot / "NOUVEAUTES.md").read_text(encoding="utf-8"))[0]["version"] == "99.0.0"
    reglages_avec_pea["installation"] = {"assistant": "chatgpt"}
    atelier.ecrire("reglages.json", reglages_avec_pea)
    assert atelier.lancer("preparer", "--cours", DOSSIER / "exemples" / "cours-google.json", NEWSLETTER_DEPOT=str(depot))[0] == 0
    annonce = atelier.lire("donnees.json")["annonce"]
    assert annonce["cle"] == "version_a_demander" and annonce["valeurs"]["ia"] == "ChatGPT"
    demande = unquote(annonce["lien"])
    assert demande.startswith("https://chatgpt.com/?prompt=Installe la version 99.0.0") and "avec-chatgpt.md" in demande
