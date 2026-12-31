"""Le dépôt est cohérent : liens, questions, fichiers fabriqués, secrets."""

import importlib.util
import re
import shutil
import subprocess

import pytest
from conftest import DOSSIER
from openpyxl import load_workbook

from moteur import VERSION
from moteur.importation import REGLAGES_D_ALERTE, etat_du_script, importer, lire_feuille_alertes, reglages_d_alerte
from moteur.nouveautes import SEULEMENT_DANS_LE_PROJET, lire_les_nouveautes
from moteur.outils import lire_json
from moteur.reglages import charger_questions, completer, question_concerne, verifier, verifier_reponse

TEXTES = [".md", ".py", ".js", ".json", ".gs", ".html", ".css", ".yml", ".txt", ".csv"]
DOSSIERS_IGNORES = [".git", "sortie", "__pycache__", ".pytest_cache", "node_modules"]


def fichiers_de_texte():
    """Tous les fichiers lisibles du dépôt."""
    chemins = []
    for chemin in sorted(DOSSIER.rglob("*")):
        ignore = False
        for morceau in chemin.relative_to(DOSSIER).parts:
            if morceau in DOSSIERS_IGNORES:
                ignore = True
        if not ignore and chemin.is_file() and chemin.suffix in TEXTES:
            chemins.append(chemin)
    return chemins


def lire(chemin):
    try:
        return chemin.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return chemin.read_text(encoding="cp1252")


def charger_script(chemin):
    """Importe un script rangé hors du moteur."""
    description = importlib.util.spec_from_file_location(chemin.stem, chemin)
    module = importlib.util.module_from_spec(description)
    description.loader.exec_module(module)
    return module


def test_le_tableau_de_bord_est_a_jour():
    construire = charger_script(DOSSIER / "tableau-de-bord" / "construire.py")
    page = (DOSSIER / "tableau-de-bord" / "index.html").read_text(encoding="utf-8")
    a_jour = construire.assembler() == page  # à part : pytest mettrait des minutes à comparer deux pages d'un mégaoctet
    assert a_jour, "Relance : python tableau-de-bord/construire.py"


def test_la_meme_version_partout():
    citees = set()
    for nom in ("AGENTS.md", "installation/avec-claude.md", "installation/avec-chatgpt.md"):
        citees |= set(re.findall(r"v(\d+\.\d+\.\d+)", (DOSSIER / nom).read_text(encoding="utf-8")))
    assert citees <= {VERSION}
    derniere = lire_les_nouveautes((DOSSIER / "NOUVEAUTES.md").read_text(encoding="utf-8"))[0]
    assert derniere["version"] == VERSION and derniere["changements"], "Ajoute ta version en haut de NOUVEAUTES.md"


def test_les_liens_des_guides_existent():
    for chemin in fichiers_de_texte():
        if chemin.suffix != ".md":
            continue
        for adresse in re.findall(r"\]\(([^)]+)\)", lire(chemin)):
            if adresse.startswith(("https://", "#")):
                continue
            assert (chemin.parent / adresse).exists(), f"{chemin.name} : {adresse}"


def test_les_fichiers_cites_par_les_guides_existent():
    modele = re.compile(r"`((?:installation|assistant|tableau-de-bord|google-sheets|questionnaire|redaction|exemples|donnees|moteur|docs/images|\.github)/[\w./-]*)`")
    for chemin in fichiers_de_texte():
        if chemin.suffix == ".md":
            for cite in modele.findall(lire(chemin)):
                assert (DOSSIER / cite).exists(), f"{chemin.name} : {cite}"


def test_aucune_donnee_personnelle_ni_cle():
    permises = ["example.com", "example.org", "resend.dev", "users.noreply.github.com", "mon-domaine.fr"]
    adresse = re.compile(r"[\w.+-]+@([\w-]+\.[\w.-]*\w)")
    cle = re.compile(r"\bre_[A-Za-z0-9]{16,}|xkeysib-[a-f0-9]{16,}|\bsk-[A-Za-z0-9-]{16,}|ghp_[A-Za-z0-9]{20,}|spreadsheets/d/[\w-]{25,}")
    for chemin in fichiers_de_texte():
        texte = lire(chemin)
        assert cle.search(texte) is None, chemin.name
        if chemin.parent.name == "tests":
            continue  # les tests inventent des adresses pour les vérifier
        for domaine in adresse.findall(texte):
            assert domaine in permises or domaine.startswith(("0.", "3.")), f"{chemin.name} : {domaine}"


def test_les_reponses_personnelles_ne_vont_pas_dans_un_lien():
    """Un texte libre, une adresse, un montant, une date ou une liste de valeurs parle de la personne."""
    for question in charger_questions():
        if question["type"] in ("texte", "adresse", "montant", "date", "valeurs", "reperes"):
            assert question.get("prive") is True, question["id"]


def test_la_licence_ne_donne_le_nom_de_personne():
    assert "Copyright (c) 2026 Les auteurs de Mon PEA au quotidien" in (DOSSIER / "LICENSE").read_text(encoding="utf-8")


def test_mes_donnees_est_vide():
    presents = []
    for chemin in (DOSSIER / "mes-donnees").iterdir():
        presents.append(chemin.name)
    assert presents == ["LISEZMOI.md"]


@pytest.mark.parametrize("avec_pea", [True, False])
def test_les_reponses_par_defaut_sont_valables(avec_pea):
    reglages = completer({"envoi": {"adresse": "camille@example.com"}, "pea": {"a_un_pea": avec_pea}})
    assert verifier(reglages) == []


def test_les_questions_posees_a_l_installation():
    """La branche sans PEA ne parle ni d'actions, ni d'alertes, ni de fichier."""
    posees = {True: [], False: []}
    for avec_pea in (True, False):
        reglages = completer({"pea": {"a_un_pea": avec_pea}})
        for question in charger_questions():
            if question["moment"] == "installation" and question_concerne(question, reglages):
                posees[avec_pea].append(question["id"])
    communes = [
        "envoi.mode", "envoi.adresse", "apparence.style", "apparence.couleur",
        "apparence.mise_en_page", "lecture.duree", "pea.a_un_pea",
    ]
    assert posees[True] == communes + [
        "pea.mode_saisie", "pea.frequence_maj", "pea.valeurs_suivies", "alertes.actives", "alertes.moteur",
    ]
    assert posees[False] == communes + ["actualites.domaines"]


def test_chaque_question_est_complete():
    identifiants = []
    for question in charger_questions():
        assert question["id"] not in identifiants
        identifiants.append(question["id"])
        assert question["question"]
        assert question["branche"] in ("tous", "avec_pea", "sans_pea")
        assert question["moment"] in ("installation", "plus_tard")
        for choix in question.get("choix", []):
            assert choix["libelle"]
    for question in charger_questions():
        if question.get("visible_si"):
            assert question["visible_si"]["id"] in identifiants
    for choix in charger_questions()[0]["choix"]:
        assert choix["pour"] and choix["contre"]  # chaque mode d'envoi dit ses plus et ses moins


def test_chaque_sujet_a_ses_recherches():
    recherches = lire_json(DOSSIER / "donnees" / "recherches.json")
    for question in charger_questions():
        if question["id"] in ("actualites.domaines", "actualites.en_plus"):
            for choix in question["choix"]:
                assert recherches["domaines"][choix["valeur"]]


def test_les_points_de_depart_sont_valables():
    questions = {}
    for question in charger_questions():
        questions[question["id"]] = question
    for profil in lire_json(DOSSIER / "questionnaire" / "profils.json")["profils"]:
        assert profil["nom"] and profil["resume"]
        for identifiant, valeur in profil["reglages"].items():
            assert verifier_reponse(questions[identifiant], valeur) is None, (profil["id"], identifiant)


def test_les_exemples_sont_valables():
    for nom in ("reglages-avec-pea.json", "reglages-sans-pea.json"):
        assert verifier(completer(lire_json(DOSSIER / "exemples" / nom))) == []


def test_la_feuille_de_cours_et_le_moteur_parlent_la_meme_langue(tmp_path):
    classeur = load_workbook(DOSSIER / "google-sheets" / "feuille-de-cours.xlsx")
    script = (DOSSIER / "google-sheets" / "alertes.gs").read_text(encoding="utf-8")
    titres = []
    for cellule in classeur["Cours"][4]:
        titres.append(cellule.value)
    for titre in ("Nom", "Code", "Groupe", "Cours", "Clôture veille", "Heure du cours"):
        assert titre in titres
        assert f'"{titre}"' in script
    lignes = []
    for ligne in classeur["Alertes"].iter_rows(min_row=3, values_only=True):
        propre = []
        for valeur in ligne:
            propre.append("" if valeur is None else str(valeur))
        lignes.append(propre)
    reglages = lire_feuille_alertes({"values": lignes})[0]
    assert list(reglages) == REGLAGES_D_ALERTE + ["script active le", "dernier passage du script"]
    voulus = reglages_d_alerte(completer(lire_json(DOSSIER / "exemples" / "reglages-avec-pea.json")))
    assert len(voulus) == len(REGLAGES_D_ALERTE)
    assert etat_du_script({"values": lignes}) == {"active_le": "", "dernier_passage": ""}
    for nom in ("Script activé le", "Dernier passage du script"):
        assert f'"{nom}"' in script
    assert importer([DOSSIER / "exemples" / "cours-google.json"], tmp_path) == ["cours"]


def test_les_automatisations_github():
    yaml = pytest.importorskip("yaml")
    envoi = (DOSSIER / "moteur" / "envoi.py").read_text(encoding="utf-8")
    dossier = DOSSIER / ".github" / "workflows"
    assert sorted(chemin.stem for chemin in dossier.glob("*.yml")) == ["alertes", "mise-a-jour", "newsletter", "operation", "page-d-essai", "tests"]
    for chemin in dossier.glob("*.yml"):
        texte = chemin.read_text(encoding="utf-8")
        for tache in yaml.safe_load(texte)["jobs"].values():
            for etape in tache["steps"]:
                assert "${{" not in etape.get("run", ""), etape  # une saisie n'est jamais collée dans une commande
        for action in re.findall(r"uses: (\S+)", texte):
            assert re.fullmatch(r"[\w/-]+@[0-9a-f]{40}", action), f"{action} doit être figée par son commit"
        for secret in re.findall(r"secrets\.(\w+)", texte):
            assert secret in envoi, secret
        if chemin.name in SEULEMENT_DANS_LE_PROJET:
            assert "github.repository == 'Tibers22/mon-pea-au-quotidien'" in texte or "!github.event.repository.private" in texte
        else:
            assert "newsletter.py passage" in texte.split("actions/setup-python")[0]  # d'abord la vérification que la copie est privée
        assert texte.count("- cron:") == texte.count('timezone: "Europe/Paris"')


def test_la_competence_est_acceptee_par_les_assistants():
    """Un nom en minuscules, une description de moins de 1 024 caractères : les règles communes à Claude et à ChatGPT."""
    texte = (DOSSIER / "assistant" / "mon-pea-au-quotidien" / "SKILL.md").read_text(encoding="utf-8")
    entete = texte.split("---")[1]
    nom = re.search(r"^name: (.+)$", entete, re.MULTILINE).group(1)
    description = re.search(r"^description: (.+)$", entete, re.MULTILINE).group(1)
    assert nom == "mon-pea-au-quotidien" and re.fullmatch(r"[a-z0-9-]{1,64}", nom)
    assert len(description) < 1024 and "<" not in description


def test_chaque_commande_citee_par_les_guides_existe():
    """Un guide qui cite une commande disparue ferait échouer toutes les installations."""
    programme = (DOSSIER / "newsletter.py").read_text(encoding="utf-8")
    guides = [DOSSIER / "AGENTS.md", *sorted((DOSSIER / "installation").rglob("*.md")), *sorted((DOSSIER / "redaction").glob("*.md"))]
    for chemin in guides:
        for commande in re.findall(r"newsletter\.py ([a-z][a-z-]+)", chemin.read_text(encoding="utf-8")):
            assert f'"{commande}"' in programme, f"{chemin.name} : {commande}"


def test_chaque_modele_de_tache_dit_comment_se_remplir():
    for chemin in sorted((DOSSIER / "installation" / "taches").glob("*.md")):
        avant, consigne, apres = chemin.read_text(encoding="utf-8").split("\n---\n")
        parties = set(re.findall(r"\{\{(\w+)\}\}", consigne))
        permises = {"ADRESSE", "DEPOT", "VERSION", "COMMIT", "FEUILLE", "EMPREINTE"}
        assert "newsletter.py installer" in avant  # le programme remplit la consigne, personne ne la recopie
        if "claude" in chemin.name:
            permises |= {"PAGE", "SLUG"}
        assert parties <= permises and {"DEPOT", "VERSION", "COMMIT"} <= parties, chemin.name
        assert "Ne commite et ne pousse jamais rien" in consigne or "chatgpt" in chemin.name


def test_un_dossier_de_donnees_est_ignore_partout(tmp_path):
    """Même copié dans un sous-dossier d'un autre dépôt, le programme ne laisse pas partir les données de la personne."""
    if shutil.which("git") is None:
        pytest.skip("git n'est pas installé")
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    shutil.copyfile(DOSSIER / ".gitignore", tmp_path / ".gitignore")
    ignores = ["mes-donnees/reglages.json", "copie/mes-donnees/portefeuille.xlsx", "a/b/mes-donnees/x/y.json", "copie/sortie/brief.json", "sortie/x.html", "copie/mon-pea-donnees.json"]
    gardes = ["mes-donnees/LISEZMOI.md", "copie/mes-donnees/LISEZMOI.md", "moteur/envoi.py"]
    for nom in ignores + gardes:
        (tmp_path / nom).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / nom).write_text("x", encoding="utf-8")
    for dossier in ("copie", "a/b"):  # une copie du programme apporte aussi son propre .gitignore
        shutil.copyfile(DOSSIER / ".gitignore", tmp_path / dossier / ".gitignore")
    visibles = subprocess.run(["git", "-C", str(tmp_path), "ls-files", "--others", "--exclude-standard"], capture_output=True, text=True, check=True).stdout.split()
    for nom in ignores:
        assert nom not in visibles
    for nom in gardes:
        assert nom in visibles
