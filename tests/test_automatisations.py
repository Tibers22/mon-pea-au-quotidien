"""Le mode GitHub, du premier réglage à la newsletter reçue, sans GitHub.

Un petit lecteur joue les étapes des fichiers .github/workflows comme le ferait GitHub : une copie
Git toute neuve à chaque passage, les mêmes commandes, les mêmes variables. Seuls l'heure, Internet
et la boîte mail sont inventés.
"""

import json
import random
import re
import shutil
import subprocess
import sys
import threading
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from conftest import DOSSIER

from moteur.calendrier import PARIS
from moteur.copie_github import c_est_l_heure, passages_du_jour
from moteur.reglages import completer

yaml = pytest.importorskip("yaml")
pytestmark = pytest.mark.skipif(shutil.which("bash") is None or shutil.which("git") is None, reason="demande bash et git")

DEPOT = "camille/ma-newsletter"
MOT_DE_PASSE = "abcdefghijklmnop"
HEURE_PAR_HEURE = "12 5-22 * * *"
MERCREDI = "2026-12-23"
JEUDI = "2026-12-24"

# Chargé par Python au démarrage : une boîte mail et un fil d'actualité qui n'existent pas.
FAUX_SERVICES = '''
import io, json, os, smtplib, urllib.request

class FausseMessagerie:
    def __init__(self, serveur, port, **options):
        self.serveur = serveur
    def __enter__(self):
        return self
    def __exit__(self, *erreur):
        return False
    def login(self, adresse, mot_de_passe):
        if mot_de_passe != "abcdefghijklmnop":
            raise smtplib.SMTPAuthenticationError(535, b"refus")
    def send_message(self, message):
        with open(os.environ["FAUSSE_POSTE"], "a", encoding="utf-8") as boite:
            boite.write(json.dumps({"objet": str(message["Subject"]), "vers": str(message["To"]), "serveur": self.serveur}) + "\\n")

smtplib.SMTP_SSL = FausseMessagerie
vraie_ouverture = urllib.request.urlopen
FLUX = """<rss version="2.0"><channel><item><title>L'inflation ralentit en zone euro - Le Journal</title><link>https://example.com/a</link>
<pubDate>Tue, 22 Dec 2026 17:30:00 GMT</pubDate><source url="https://example.com">Le Journal</source></item></channel></rss>"""

def ouvrir(demande, *autres, **options):
    adresse = getattr(demande, "full_url", demande)
    if "news.google.com" in adresse:
        return io.BytesIO(FLUX.encode())
    return vraie_ouverture(demande, *autres, **options)

urllib.request.urlopen = ouvrir
'''
FAUX_YFINANCE = '''
import os
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

class Cours(list):
    iloc = property(lambda self: self)
    def dropna(self):
        return self

class Ticker:
    def __init__(self, symbole):
        self.symbole = symbole
        moment = datetime.fromisoformat(os.environ["NEWSLETTER_MAINTENANT"]).replace(tzinfo=ZoneInfo("Europe/Paris")) - timedelta(minutes=10)
        self.history_metadata = {"currency": "EUR", "regularMarketTime": int(moment.timestamp())}
    def history(self, **options):
        dernier = 92.0 if self.symbole == os.environ.get("EN_CHUTE") else 101.0
        return {"Close": Cours([100.0, dernier])}
'''


class FauxGithub(BaseHTTPRequestHandler):
    """Répond comme l'API de GitHub à une seule question : cette copie est-elle privée ?"""

    privee = True

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(json.dumps({"full_name": self.path[len("/repos/"):], "private": FauxGithub.privee}).encode())

    def log_message(self, *arguments):
        pass


class Bureau:
    """La copie privée de Camille, sa boîte mail, et de quoi lancer une automatisation à l'heure voulue."""

    def __init__(self, dossier, api):
        self.dossier = dossier
        self.api = api
        self.origine = dossier / "origine.git"
        self.chez_elle = dossier / "chez-elle"
        self.poste = dossier / "poste.jsonl"
        self.secrets = {"MAIL_MOT_DE_PASSE": MOT_DE_PASSE}
        self.passages = 0
        self.en_chute = ""
        self.preparer_les_outils()
        modele = dossier / "modele"
        shutil.copytree(DOSSIER, modele, ignore=shutil.ignore_patterns(".git", "mes-donnees", "sortie", "__pycache__", ".*_cache", "docs", "tests", "exemples"))
        self.git("init", "--quiet", "--initial-branch=main", dossier=modele)
        self.git("add", "--all", dossier=modele)
        self.git("commit", "--quiet", "-m", "Copie du projet", dossier=modele)
        self.git("clone", "--quiet", "--bare", str(modele), str(self.origine), dossier=dossier)
        self.git("clone", "--quiet", str(self.origine), str(self.chez_elle), dossier=dossier)

    def preparer_les_outils(self):
        """Les commandes de la machine de GitHub. « python3 » n'a aucune bibliothèque, comme avant l'installation."""
        self.outils = self.dossier / "outils"
        services = self.dossier / "services"
        self.outils.mkdir()
        services.mkdir()
        (services / "sitecustomize.py").write_text(FAUX_SERVICES, encoding="utf-8")
        (services / "yfinance.py").write_text(FAUX_YFINANCE, encoding="utf-8")
        commandes = {
            "python3": f'exec "{sys.executable}" -S "$@"',
            "python": f'PYTHONPATH="{services}" exec "{sys.executable}" "$@"',
            "pip": "exit 0",
        }
        for nom, corps in commandes.items():
            chemin = self.outils / nom
            chemin.write_text(f"#!/bin/bash\n{corps}\n", encoding="utf-8")
            chemin.chmod(0o755)
        (self.dossier / "maison").mkdir()

    def environnement(self):
        return {
            "PATH": f"{self.outils}:/usr/local/bin:/usr/bin:/bin", "HOME": str(self.dossier / "maison"), "LANG": "C.UTF-8", "NO_PROXY": "127.0.0.1",
            "GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": f"url.{self.dossier / 'publie'}.insteadOf", "GIT_CONFIG_VALUE_0": "https://github.com/Tibers22/mon-pea-au-quotidien",
        }

    def git(self, *arguments, dossier=None):
        identite = ["-c", "user.name=Camille", "-c", "user.email=camille@example.com"]
        resultat = subprocess.run(["git", *identite, *arguments], cwd=dossier or self.chez_elle, capture_output=True, text=True, env=self.environnement())
        assert resultat.returncode == 0, resultat.stderr
        return resultat.stdout.strip()

    def ranger(self, **fichiers):
        """Camille colle un fichier sur GitHub et clique sur « Commit changes »."""
        self.git("pull", "--quiet")
        for nom, contenu in fichiers.items():
            chemin = self.chez_elle / "mes-donnees" / f"{nom}.json"
            chemin.parent.mkdir(exist_ok=True)
            chemin.write_text(json.dumps(contenu), encoding="utf-8")
            self.git("add", "--force", str(chemin))
        self.git("commit", "--quiet", "-m", "Create file")
        self.git("push", "--quiet")

    def lire(self, nom):
        """Un fichier de données, tel qu'il est dans la copie sur GitHub."""
        self.git("pull", "--quiet")
        return json.loads((self.chez_elle / "mes-donnees" / f"{nom}.json").read_text(encoding="utf-8"))

    def recus(self):
        """Les objets des mails arrivés depuis la dernière fois."""
        if not self.poste.exists():
            return []
        objets = []
        for ligne in self.poste.read_text(encoding="utf-8").splitlines():
            objets.append(json.loads(ligne)["objet"])
        self.poste.unlink()
        return objets

    def jouer(self, nom, evenement, moment, horaire="", entrees=None):
        """Joue une automatisation. Renvoie (réussie ou non, tout ce qui s'est affiché, le résumé de l'exécution)."""
        self.passages += 1
        travail = self.dossier / f"passage-{self.passages}"
        self.git("clone", "--quiet", str(self.origine), str(travail), dossier=self.dossier)
        fiche = yaml.safe_load((travail / ".github" / "workflows" / f"{nom}.yml").read_text(encoding="utf-8"))
        assert evenement in (fiche.get("on") or fiche[True])  # YAML lit « on » comme « vrai »
        contexte = {"inputs": {}, "vars": {}, "secrets": self.secrets, "steps": {}, "github": {"token": "jeton", "event": {"schedule": horaire}}}
        for cle, reglage in (fiche.get("on") or fiche[True])[evenement].get("inputs", {}).items() if evenement == "workflow_dispatch" and (fiche.get("on") or fiche[True])[evenement] else []:
            contexte["inputs"][cle] = (entrees or {}).get(cle, reglage.get("default", ""))
        resume = travail / "resume.md"
        affiche = ""
        tache = list(fiche["jobs"].values())[0]
        assert tache.get("if", "github.repository != 'Tibers22/mon-pea-au-quotidien'") == "github.repository != 'Tibers22/mon-pea-au-quotidien'"  # vrai dans toute copie
        for numero, etape in enumerate(tache["steps"]):
            if not self.condition(etape.get("if"), contexte) or "run" not in etape:
                continue
            resultats = travail / f"etape-{numero}"
            resultats.touch()
            environnement = self.environnement() | {
                "GITHUB_ACTIONS": "true", "GITHUB_EVENT_NAME": evenement, "GITHUB_REPOSITORY": DEPOT, "GITHUB_API_URL": self.api, "GITHUB_REF_NAME": "main",
                "GITHUB_OUTPUT": str(resultats), "GITHUB_STEP_SUMMARY": str(resume), "RUNNER_TEMP": str(self.dossier / f"temporaire-{self.passages}"),
                "NEWSLETTER_MAINTENANT": moment, "NEWSLETTER_DEPOT": "non", "FAUSSE_POSTE": str(self.poste), "EN_CHUTE": self.en_chute,
            }
            for variables in (tache.get("env", {}), etape.get("env", {})):
                for cle, valeur in variables.items():
                    environnement[cle] = self.remplacer(str(valeur), contexte)
            commande = ["bash", "-e", "-c", self.remplacer(etape["run"], contexte)]
            if etape.get("shell") == "bash":
                commande[1] = "-eo"
                commande.insert(2, "pipefail")
            resultat = subprocess.run(commande, cwd=travail, capture_output=True, text=True, env=environnement, timeout=120)
            affiche += resultat.stdout + resultat.stderr
            if resultat.returncode != 0:
                return False, affiche, resume.read_text(encoding="utf-8") if resume.exists() else ""
            if etape.get("id"):
                sorties = dict(ligne.split("=", 1) for ligne in resultats.read_text(encoding="utf-8").splitlines())
                contexte["steps"][etape["id"]] = {"outputs": sorties}
        return True, affiche, resume.read_text(encoding="utf-8") if resume.exists() else ""

    def valeur(self, chemin, contexte):
        """« steps.passage.outputs.faire » : la valeur, ou un texte vide."""
        position = contexte
        for morceau in chemin.split("."):
            position = position.get(morceau, "") if isinstance(position, dict) else ""
        if isinstance(position, bool):
            return str(position).lower()
        return "" if position is None or isinstance(position, dict) else str(position)

    def remplacer(self, texte, contexte):
        return re.sub(r"\$\{\{ ([\w.]+) \}\}", lambda trouve: self.valeur(trouve.group(1), contexte), texte)

    def condition(self, texte, contexte):
        if texte is None:
            return True
        trouve = re.fullmatch(r"([\w.]+) != ''", texte)
        assert trouve, f"condition inconnue : {texte}"
        return self.valeur(trouve.group(1), contexte) != ""

    def journee(self, jour, heures=range(5, 23)):
        """Tous les passages d'une journée. Renvoie les heures où un mail est parti."""
        parties = []
        for heure in heures:
            reussi, affiche, _ = self.jouer("newsletter", "schedule", f"{jour}T{heure:02d}:14:00", HEURE_PAR_HEURE)
            assert reussi, affiche
            if self.recus():
                parties.append(heure)
        return parties


@pytest.fixture
def bureau(tmp_path):
    FauxGithub.privee = True
    serveur = HTTPServer(("127.0.0.1", 0), FauxGithub)
    threading.Thread(target=serveur.serve_forever, daemon=True).start()
    yield Bureau(tmp_path, f"http://127.0.0.1:{serveur.server_port}")
    serveur.shutdown()


def reglages_de_camille(**changements):
    """Ce que copie la page « Installer »."""
    reglages = completer({"envoi": {"adresse": "camille@gmail.com"}, "pea": {"a_un_pea": True}, "alertes": {"moteur": "github"}})
    for groupe, valeurs in changements.items():
        reglages[groupe].update(valeurs)
    return reglages


PORTEFEUILLE = {"lignes": [{"nom": "TotalEnergies", "isin": "FR0000120271", "code": "EPA:TTE", "quantite": 20, "pru": 55.3}], "date_maj": MERCREDI, "origine": "main"}


def test_de_la_copie_vide_a_la_newsletter_de_chaque_matin(bureau):
    # Une copie qui vient d'être créée : les passages ne font rien, et n'écrivent à personne.
    for nom, horaire in (("newsletter", HEURE_PAR_HEURE), ("alertes", "7 14 * * 1-5")):
        reussi, affiche, _ = bureau.jouer(nom, "schedule", f"{MERCREDI}T14:12:00", horaire)
        assert reussi and "Pas encore de réglages" in affiche
    reussi, affiche, _ = bureau.jouer("newsletter", "workflow_dispatch", f"{MERCREDI}T14:12:00")
    assert not reussi and "::error title=Ce qu'il faut corriger::Il n'y a pas encore de réglages" in affiche and "#installer" in affiche

    # Le portefeuille, puis les réglages : le mail de test et la première newsletter partent dans la foulée.
    bureau.ranger(portefeuille=PORTEFEUILLE)
    bureau.ranger(reglages=reglages_de_camille())
    reussi, affiche, resume = bureau.jouer("newsletter", "push", f"{MERCREDI}T20:31:00")
    assert reussi, affiche
    test, premiere = bureau.recus()
    assert test == "Le Quotidien PEA : mail de test" and premiere.startswith("Le Quotidien PEA : ")
    assert "suivi de ta première newsletter" in resume
    assert [envoi["date"] for envoi in bureau.lire("journal")["envois"]] == [MERCREDI]  # le journal est revenu dans la copie

    # Le lendemain : une seule, au passage le plus proche de 7 h 15.
    assert bureau.journee(JEUDI) == [7]
    assert len(bureau.lire("journal")["envois"]) == 2


def test_changer_d_heure_dans_les_reglages_suffit(bureau):
    bureau.ranger(reglages=reglages_de_camille(envoi={"heure": "18:30", "jours": "tous"}), journal={"envois": [{"date": MERCREDI, "edition": "quotidienne", "objet": "x"}]})
    reussi, affiche, resume = bureau.jouer("newsletter", "push", f"{MERCREDI}T20:31:00")
    assert reussi and bureau.recus() == ["Le Quotidien PEA : mail de test"], affiche  # ce n'est pas la première fois : la confirmation suffit
    assert "mail de test est parti" in resume
    assert bureau.journee(JEUDI, heures=(7, 12, 17, 18, 19)) == [18]


def test_un_passage_saute_est_rattrape(bureau):
    """GitHub en panne à 7 h, puis un mot de passe refusé : le passage suivant réussit, et rien ne part deux fois."""
    bureau.ranger(reglages=reglages_de_camille())
    bureau.secrets["MAIL_MOT_DE_PASSE"] = "faux"
    reussi, affiche, _ = bureau.jouer("newsletter", "schedule", f"{JEUDI}T08:14:00", HEURE_PAR_HEURE)
    assert not reussi and "::error title=Ce qu'il faut corriger::Ta messagerie refuse la connexion" in affiche
    bureau.secrets["MAIL_MOT_DE_PASSE"] = MOT_DE_PASSE
    assert bureau.journee(JEUDI, heures=(9, 10, 11)) == [9]


def test_une_copie_publique_ne_recoit_rien(bureau):
    bureau.ranger(reglages=reglages_de_camille(), portefeuille=PORTEFEUILLE)
    FauxGithub.privee = False
    reussi, affiche, _ = bureau.jouer("newsletter", "schedule", f"{JEUDI}T07:14:00", HEURE_PAR_HEURE)
    assert reussi and "publique" in affiche  # un passage automatique se tait : il y en a dix-huit par jour
    for nom, evenement in (("newsletter", "push"), ("alertes", "workflow_dispatch"), ("operation", "workflow_dispatch"), ("mise-a-jour", "workflow_dispatch")):
        reussi, affiche, _ = bureau.jouer(nom, evenement, f"{JEUDI}T07:14:00")
        assert not reussi and "Cette copie est publique : tout le monde verrait ton portefeuille" in affiche, nom
    assert bureau.recus() == []


def test_sans_droit_d_ecrire_rien_ne_part(bureau):
    """Sans journal, la même newsletter repartirait à chaque passage."""
    bureau.ranger(reglages=reglages_de_camille())
    crochet = bureau.origine / "hooks" / "pre-receive"
    crochet.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    programme = bureau.dossier / "outils" / "git"
    vrai = shutil.which("git")
    programme.write_text(f'#!/bin/bash\nif [ "$1" = push ]; then echo "refus" >&2; exit 1; fi\nexec {vrai} "$@"\n', encoding="utf-8")
    programme.chmod(0o755)
    environnement = bureau.environnement()
    assert shutil.which("git", path=environnement["PATH"]) == str(programme)
    reussi, affiche, _ = bureau.jouer("newsletter", "schedule", f"{JEUDI}T07:14:00", HEURE_PAR_HEURE)
    assert not reussi and "Read and write permissions" in affiche
    assert bureau.recus() == []


def test_des_reglages_abimes_ne_font_qu_un_rappel_par_jour(bureau):
    bureau.ranger(reglages=reglages_de_camille(envoi={"heure": "midi"}))
    reussi, affiche, _ = bureau.jouer("newsletter", "push", f"{JEUDI}T06:14:00")
    assert not reussi and "l'heure s'écrit comme 07:15" in affiche
    echecs = []
    for heure in range(5, 23):
        if not bureau.jouer("newsletter", "schedule", f"{JEUDI}T{heure:02d}:14:00", HEURE_PAR_HEURE)[0]:
            echecs.append(heure)
    assert echecs == [7]


def test_les_alertes(bureau):
    bureau.ranger(reglages=reglages_de_camille(), portefeuille=PORTEFEUILLE)
    bureau.en_chute = "TTE.PA"
    for heure, horaire, attendus in ((14, "7 14 * * 1-5", 1), (16, "7 16 * * 1-5", 0), (17, "7 17 * * 1-5", 0)):
        reussi, affiche, _ = bureau.jouer("alertes", "schedule", f"{MERCREDI}T{heure}:09:00", horaire)
        assert reussi, affiche
        assert len(bureau.recus()) == attendus, affiche  # 16 h n'est pas un passage choisi, et à 17 h l'alerte est déjà partie
    assert bureau.lire("journal")["alertes"][0]["code"] == "EPA:TTE"


def test_noter_un_achat(bureau):
    bureau.ranger(reglages=reglages_de_camille(), portefeuille=PORTEFEUILLE)
    bureau.jouer("newsletter", "push", f"{MERCREDI}T11:00:00")  # la première newsletter note les cours du jour
    reussi, affiche, resume = bureau.jouer("operation", "workflow_dispatch", f"{MERCREDI}T12:00:00", entrees={"nom": "TotalEnergies", "quantite": "5", "prix": "101"})
    assert reussi, affiche
    assert "C'est noté" in resume and "::" not in resume and "/" not in resume  # ni commande de GitHub, ni chemin de fichier
    assert bureau.lire("portefeuille")["lignes"][0]["quantite"] == 25
    reussi, affiche, resume = bureau.jouer("operation", "workflow_dispatch", f"{MERCREDI}T12:00:00", entrees={"nom": "TotalEnergies", "quantite": "5", "prix": "9000"})
    assert reussi and "coch" in resume and "--confirme" not in resume
    assert bureau.lire("portefeuille")["lignes"][0]["quantite"] == 25
    reussi, affiche, resume = bureau.jouer("operation", "workflow_dispatch", f"{MERCREDI}T12:00:00", entrees={"nom": "", "quantite": "5"})
    assert not reussi and "::error" in affiche and "::error" not in resume


def test_rien_n_a_change(bureau):
    bureau.ranger(reglages=reglages_de_camille(), portefeuille={**PORTEFEUILLE, "date_maj": "2026-11-20"})
    reussi, affiche, resume = bureau.jouer("newsletter", "workflow_dispatch", f"{MERCREDI}T12:00:00", entrees={"mail": "rien-na-change"})
    assert reussi, affiche
    assert "C'est noté" in resume and bureau.recus() == []
    assert bureau.lire("portefeuille")["confirme_le"] == MERCREDI


def test_installer_une_nouvelle_version(bureau):
    """Le programme change, les données restent. La version d'après sait encore se mettre à jour."""
    bureau.ranger(reglages=reglages_de_camille(), portefeuille=PORTEFEUILLE)
    publie = bureau.dossier / "publie"
    shutil.copytree(bureau.dossier / "modele", publie)
    version = publie / "moteur" / "__init__.py"
    version.write_text(re.sub(r'VERSION = "[\d.]+"', 'VERSION = "9.0.0"', version.read_text(encoding="utf-8")), encoding="utf-8")
    bureau.git("commit", "--quiet", "--all", "-m", "9.0.0", dossier=publie)
    reussi, affiche, resume = bureau.jouer("mise-a-jour", "workflow_dispatch", f"{MERCREDI}T12:00:00")
    assert reussi, affiche
    assert "La version 9.0.0 est installée" in resume and "à la main" not in resume
    bureau.git("pull", "--quiet")
    assert 'VERSION = "9.0.0"' in (bureau.chez_elle / "moteur" / "__init__.py").read_text(encoding="utf-8")
    assert bureau.lire("portefeuille") == PORTEFEUILLE
    assert bureau.journee(JEUDI, heures=(6, 7, 8)) == [7]


# ------------------------------------------------------------------------ l'heure, sans GitHub

def test_les_passages_d_une_ligne_d_horaire():
    assert passages_du_jour("12 5-7 * * *") == [312, 372, 432]
    assert passages_du_jour("0,30 8,18 * * 1-5") == [480, 510, 1080, 1110]
    assert passages_du_jour("30 7 * * *") == [450]
    assert passages_du_jour("*/5 7 * * *") == [] and passages_du_jour("") == []
    fiche = yaml.safe_load((DOSSIER / ".github" / "workflows" / "newsletter.yml").read_text(encoding="utf-8"))
    assert fiche[True]["schedule"][0]["cron"] == HEURE_PAR_HEURE


def heures_d_envoi(heure_choisie, horaire, retards):
    """Joue une journée : chaque passage prévu arrive avec son retard. Renvoie les passages qui enverraient, s'ils ratent tous."""
    reglages = completer({"envoi": {"heure": heure_choisie}})
    envois = []
    for prevu, retard in zip(passages_du_jour(horaire), retards):
        moment = datetime(2026, 12, 23, tzinfo=PARIS) + timedelta(minutes=prevu + retard)
        if moment.day == 23 and c_est_l_heure(reglages, moment, horaire):
            envois.append(prevu)
    return envois


def test_elle_part_au_passage_le_plus_proche_de_l_heure_choisie():
    hasard = random.Random(2026)
    for minutes in range(300, 1321, 5):
        choisie = f"{minutes // 60:02d}:{minutes % 60:02d}"
        for essai in range(4):
            retards = [0] * 18
            if essai:
                retards = [hasard.randint(0, 45) for _ in range(18)]
            envois = heures_d_envoi(choisie, HEURE_PAR_HEURE, retards)
            assert envois, choisie
            assert abs(envois[0] - minutes) <= 43, choisie
            assert len(envois) <= 4 and envois[-1] <= envois[0] + 180, choisie  # le bon passage, puis le rattrapage
            if minutes < 540:
                assert envois[0] < 540, choisie  # demandée avant l'ouverture, elle ne part pas après
            if minutes >= 1055:
                assert envois[0] >= 1055, choisie  # demandée après la clôture, elle ne part pas avant


def test_un_horaire_ecrit_a_la_main_est_respecte():
    assert heures_d_envoi("07:15", "30 6 * * *", [0]) == [390]  # un seul passage : c'est le bon, quelle que soit l'heure des réglages
    assert heures_d_envoi("07:15", "30 6 * * *", [55]) == [390]
    reglages = completer({"envoi": {"heure": "07:15"}})
    for heure, minute, attendu in ((7, 10, False), (7, 20, True), (9, 14, True), (9, 20, False)):
        assert c_est_l_heure(reglages, datetime(2026, 12, 23, heure, minute, tzinfo=PARIS), "*/5 * * * *") is attendu


def test_un_faux_projet_ne_reste_pas(bureau):
    """La copie de Camille ne contient aucune donnée tant qu'elle n'en a pas mis."""
    assert not (bureau.chez_elle / "mes-donnees").exists()
    assert Path(bureau.origine).exists()
