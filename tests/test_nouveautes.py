"""Une nouvelle version : la remarquer, la préparer sans l'installer, l'annoncer sans insister."""

import base64
import gzip
import hashlib
import io
import json
import lzma
import re
import shutil
import subprocess
import tarfile

import pytest
from conftest import DOSSIER

from moteur import VERSION
from moteur.nouveautes import depuis_la_version, lire_les_nouveautes, meme_automatisation, numero, plus_recente
from moteur.outils import ErreurClaire
from moteur.paquet import empaqueter, fichiers_du_programme, modele_de_consigne, remplir_la_consigne

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git n'est pas installé")

SUIVANTE = "9.10.0"
TABLEAU = "https://claude.ai/artifact/abc"
COURS = DOSSIER / "exemples" / "cours-google.json"
NOUVEAUTES = f"""# Nouveautés

Un texte d'introduction.
- une puce avant la première version ne compte pas

## {SUIVANTE}, le 2 février 2027

- Le graphique se lit mieux sur un téléphone.
- Les <b>PEA-PME</b> sont acceptés.
- Un troisième changement.

À refaire après l'installation : recopier le script d'alerte dans la feuille de cours.

## 9.9.0, le 15 janvier 2027

- Une correction.

À refaire après l'installation : recopier le script d'alerte dans la feuille de cours.

## {VERSION}, le 31 décembre 2026

- Première version publique.
"""


def test_les_versions_se_comparent_comme_des_nombres():
    assert numero("v1.10.2") == (1, 10, 2)
    assert numero("1.10.0") > numero("1.9.9")


def test_une_seule_fiche_reunit_ce_qui_a_change():
    fiches = lire_les_nouveautes(NOUVEAUTES)
    assert [fiches[0]["version"], fiches[1]["version"], fiches[2]["version"]] == [SUIVANTE, "9.9.0", VERSION]
    fiche = depuis_la_version(fiches, VERSION)
    assert fiche["version"] == SUIVANTE and fiche["date"] == "le 2 février 2027"
    assert len(fiche["changements"]) == 4 and fiche["changements"][-1] == "Une correction."
    assert len(fiche["a_refaire"]) == 1  # le même geste n'est demandé qu'une fois
    assert not fiche["avec_l_ia"]
    assert depuis_la_version(fiches, SUIVANTE) is None
    assert depuis_la_version(lire_les_nouveautes("## 9.9.9, demain\n\nCette version s'installe avec ton IA."), VERSION)["avec_l_ia"]


def test_le_vrai_fichier_se_lit():
    fiches = lire_les_nouveautes((DOSSIER / "NOUVEAUTES.md").read_text(encoding="utf-8"))
    assert fiches[0]["version"] == VERSION
    for fiche in fiches:
        assert fiche["date"].startswith("le ") and fiche["changements"]
        for texte in fiche["changements"] + fiche["a_refaire"]:
            assert texte.endswith(".") and len(texte) < 240  # au-delà, le mail la couperait


@pytest.fixture(scope="module")
def depot_en_avance(tmp_path_factory):
    """Une copie du projet avec une version de plus, dans un vrai dépôt Git : c'est ce que GitHub servira."""
    copie = tmp_path_factory.mktemp("github") / "projet"
    shutil.copytree(DOSSIER, copie, ignore=shutil.ignore_patterns(".git", "__pycache__", "sortie", "images", "node_modules", ".pytest_cache"))
    debut = copie / "moteur" / "__init__.py"
    debut.write_text(debut.read_text(encoding="utf-8").replace(f'VERSION = "{VERSION}"', f'VERSION = "{SUIVANTE}"'), encoding="utf-8")
    (copie / "NOUVEAUTES.md").write_text(NOUVEAUTES, encoding="utf-8")
    (copie / "moteur" / "nouveau_module.py").write_text("# un fichier de plus\n", encoding="utf-8")
    commandes = (
        ["init", "--quiet", "--initial-branch=main"], ["add", "--all"],
        ["-c", "user.name=Essai", "-c", "user.email=essai@example.com", "commit", "--quiet", "-m", "Nouvelle version"],
    )
    for commande in commandes:
        subprocess.run(["git", "-C", str(copie), *commande], check=True)
    return copie


def installer_chez_camille(atelier, reglages, **envoi):
    reglages["liens"] = {"tableau_de_bord": TABLEAU}
    reglages["lecture"]["duree"] = 15  # l'exemple de texte compte six actualités
    reglages["envoi"].update(envoi)
    atelier.ecrire("reglages.json", reglages)
    atelier.ecrire("portefeuille.json", {"lignes": [{"nom": "TotalEnergies", "code": "EPA:TTE", "quantite": 40, "pru": 55.3}], "date_maj": "2026-12-20"})


def contenu_du_jour(atelier, jour):
    """L'exemple de texte fourni avec le projet, daté du jour."""
    texte = (DOSSIER / "redaction" / "exemple-contenu-avec-pea.json").read_text(encoding="utf-8")
    contenu = json.loads(texte)
    for actualite in contenu["actualites"]:
        actualite["date"] = jour
        actualite["source_url"] += f"?{jour}"
        actualite["titre"] += f" ({jour})"
        actualite.pop("suite_de", None)
    contenu.pop("agenda", None)
    contenu["mini_lecon"]["titre"] += f" {jour}"
    chemin = atelier.sortie / "contenu.json"
    chemin.write_text(json.dumps(contenu, ensure_ascii=False), encoding="utf-8")


def une_matinee(atelier, jour, depot):
    """Prépare, compose et note une newsletter. Renvoie (page, ce que « noter » demande de garder)."""
    options = {"maintenant": f"{jour}T07:15:00", "NEWSLETTER_DEPOT": str(depot)}
    code, texte = atelier.lancer("preparer", "--cours", COURS, **options)
    assert code == 0, texte
    contenu_du_jour(atelier, jour)
    code, texte = atelier.lancer("composer", **options)
    assert code == 0, texte
    code, garder = atelier.lancer("noter", "newsletter", **options)
    assert code == 0, garder
    return atelier.lire("newsletter.html"), atelier.lire("newsletter.txt"), garder


def test_la_nouvelle_version_arrive_jusqu_au_tableau_de_bord(atelier, reglages_avec_pea, depot_en_avance):
    installer_chez_camille(atelier, reglages_avec_pea)
    page, texte, garder = une_matinee(atelier, "2026-12-23", depot_en_avance)
    assert f"Une nouvelle version de ta newsletter est prête, la {SUIVANTE}." in page
    assert "Les &lt;b&gt;PEA-PME&lt;/b&gt; sont acceptés." in page  # du texte, jamais du code
    assert "Un troisième changement" not in page  # la page dira le reste
    assert f'href="{TABLEAU}#nouvelle-version"' in page and "Voir et installer" in page
    assert f"Voir et installer : {TABLEAU}#nouvelle-version" in texte
    assert "Astuce." not in page

    documents = dict(re.findall(r"^  ((?:versions|paquets)/\S+) : (.+)$", garder, re.MULTILINE))
    assert list(documents)[:2] == ["versions/9-10-0", "paquets/9-10-0-code"]
    contenus = {}
    for nom, chemin in documents.items():
        texte = open(chemin, encoding="utf-8").read()
        contenus[nom] = json.loads(texte)
        assert len(json.dumps(contenus[nom], separators=(",", ":"))) < 250_000, nom  # la base refuse plus de 256 Kio

    fiche = contenus["versions/9-10-0"]
    code = contenus["paquets/9-10-0-code"]
    archive = base64.b64decode(code["archive"])
    assert hashlib.sha256(archive).hexdigest() == code["sha256"] == fiche["empreinte"]
    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(archive))) as fichiers:
        assert "moteur/nouveau_module.py" in fichiers.getnames()
        assert SUIVANTE in fichiers.extractfile("moteur/__init__.py").read().decode("utf-8")
    morceaux = ""
    for rang in range(1, fiche["morceaux"] + 1):
        morceaux += contenus[f"paquets/9-10-0-page-{rang}"]["texte"]
    page = gzip.decompress(base64.b64decode(morceaux))
    assert page == (depot_en_avance / "tableau-de-bord" / "index.html").read_bytes()
    assert hashlib.sha256(page).hexdigest() == fiche["empreinte_page"]
    assert "{{EMPREINTE}}" in fiche["consigne"] and "{{EMPREINTE}}" in fiche["consigne_alertes"]


def test_elle_n_est_telechargee_qu_une_fois_et_redite_chaque_semaine(atelier, reglages_avec_pea, depot_en_avance):
    installer_chez_camille(atelier, reglages_avec_pea)
    annonces = []
    telechargements = []
    for jour in ("2026-12-21", "2026-12-22", "2026-12-23", "2026-12-28", "2026-12-29", "2027-01-04"):
        page, _, garder = une_matinee(atelier, jour, depot_en_avance)
        annonces.append("Une nouvelle version" in page)
        telechargements.append("paquets/" in garder)
    assert annonces == [True, False, False, True, False, True]
    assert telechargements == [True, False, False, False, False, False]


def test_si_on_ne_veut_pas_le_savoir(atelier, reglages_avec_pea, depot_en_avance):
    installer_chez_camille(atelier, reglages_avec_pea, nouveautes=False)
    page, _, garder = une_matinee(atelier, "2026-12-23", depot_en_avance)
    assert "nouvelle version" not in page and "versions/" not in garder


@pytest.mark.parametrize("depot", ["non", "/un/dossier/qui/n/existe/pas"])
def test_sans_reponse_de_github_la_newsletter_part_quand_meme(atelier, reglages_avec_pea, depot):
    installer_chez_camille(atelier, reglages_avec_pea)
    page, _, garder = une_matinee(atelier, "2026-12-23", depot)
    assert "nouvelle version" not in page and "versions/" not in garder


@pytest.mark.parametrize("avec_l_ia", [False, True])
def test_quand_un_clic_ne_suffit_pas_il_reste_claude(atelier, reglages_avec_pea, tmp_path, avec_l_ia):
    """Le téléchargement est impossible, ou la version demande l'IA : la page saura quand même quoi proposer."""
    nouveautes = NOUVEAUTES
    if avec_l_ia:
        nouveautes = NOUVEAUTES.replace("- Une correction.", "- Une correction.\n\nCette version s'installe avec ton IA.")
    (tmp_path / "vide").mkdir()
    (tmp_path / "vide" / "NOUVEAUTES.md").write_text(nouveautes, encoding="utf-8")
    installer_chez_camille(atelier, reglages_avec_pea)
    page, _, garder = une_matinee(atelier, "2026-12-23", tmp_path / "vide")
    assert "Une nouvelle version" in page and "paquets/" not in garder
    chemin = re.search(r"^  versions/9-10-0 : (.+)$", garder, re.MULTILINE).group(1)
    fiche = json.loads(open(chemin, encoding="utf-8").read())
    assert fiche["version"] == f"v{SUIVANTE}" and fiche["morceaux"] == 0 and fiche["avec_l_ia"] is avec_l_ia
    assert "versions/" not in une_matinee(atelier, "2026-12-24", tmp_path / "vide")[2]  # rangée une seule fois


def test_avec_une_autre_ia_ou_avec_github(atelier, reglages_avec_pea, depot_en_avance):
    atelier.ecrire("reglages.json", reglages_avec_pea)  # pas de tableau de bord
    options = {"NEWSLETTER_DEPOT": str(depot_en_avance)}
    assert atelier.lancer("preparer", "--cours", COURS, **options)[0] == 0
    annonce = atelier.lire("donnees.json")["annonce"]
    assert annonce["cle"] == "version_ia" and annonce["lien"] == ""
    assert not (atelier.sortie / "nouvelle-version" / "a-garder.json").exists()  # rien à télécharger d'avance
    assert atelier.lancer("preparer", "--cours", COURS, GITHUB_REPOSITORY="camille/ma-newsletter", **options)[0] == 0
    annonce = atelier.lire("donnees.json")["annonce"]
    assert annonce["cle"] == "version_github"
    assert annonce["lien"] == "https://github.com/camille/ma-newsletter/actions/workflows/mise-a-jour.yml"


# ---------------------------------------------------------- le programme empaqueté

def test_l_archive_est_toujours_la_meme_et_suffit_pour_travailler(atelier, reglages_avec_pea, tmp_path):
    octets, empreinte = empaqueter(DOSSIER)
    assert empaqueter(DOSSIER)[1] == empreinte
    ailleurs = tmp_path / "ailleurs"
    with tarfile.open(fileobj=io.BytesIO(lzma.decompress(octets))) as archive:
        archive.extractall(ailleurs, filter="data")
    assert (ailleurs / "mes-donnees" / "LISEZMOI.md").exists()
    for inutile in ("tests", "docs", "tableau-de-bord", ".github", "README.md"):
        assert not (ailleurs / inutile).exists()
    installer_chez_camille(atelier, reglages_avec_pea)
    code, texte = atelier.lancer("preparer", "--cours", COURS, programme=ailleurs)
    assert code == 0, texte
    contenu_du_jour(atelier, "2026-12-23")
    for commande in (["composer"], ["noter", "newsletter"], ["messages"], ["feuille"], ["horaire"], ["test"], ["alertes", "--cours", COURS]):
        code, texte = atelier.lancer(*commande, programme=ailleurs)
        assert code == 0, texte


def test_aucune_donnee_personnelle_dans_l_archive(tmp_path):
    copie = tmp_path / "projet"
    shutil.copytree(DOSSIER, copie, ignore=shutil.ignore_patterns(".git", "__pycache__", "images"))
    (copie / "mes-donnees" / "reglages.json").write_text("{}", encoding="utf-8")
    (copie / "sortie").mkdir(exist_ok=True)
    (copie / "sortie" / "brief.json").write_text("{}", encoding="utf-8")
    (copie / ".env").write_text("CLE=1", encoding="utf-8")
    noms = []
    for chemin in fichiers_du_programme(copie):
        noms.append(chemin.relative_to(copie).as_posix())
    assert "mes-donnees/LISEZMOI.md" in noms and "moteur/envoi.py" in noms
    for nom in ("mes-donnees/reglages.json", "sortie/brief.json", ".env"):
        assert nom not in noms


def test_une_consigne_ne_part_jamais_avec_un_trou():
    modele = modele_de_consigne(DOSSIER)
    with pytest.raises(ErreurClaire, match="COMMIT"):
        remplir_la_consigne(modele, {"ADRESSE": "camille@example.com"})


# ------------------------------------------------------------- le mode GitHub

def test_une_copie_sur_github_se_met_a_jour(tmp_path, depot_en_avance):
    copie = tmp_path / "copie"
    shutil.copytree(DOSSIER, copie, ignore=shutil.ignore_patterns(".git", "__pycache__", "images", "sortie"))
    (copie / "mes-donnees" / "reglages.json").write_text('{"a": 1}', encoding="utf-8")
    (copie / "moteur" / "vieux_module.py").write_text("# disparu depuis\n", encoding="utf-8")
    automatisation = copie / ".github" / "workflows" / "newsletter.yml"
    a_l_heure_choisie = automatisation.read_text(encoding="utf-8").replace('cron: "12 7 * * *"', 'cron: "30 8 * * *"')
    automatisation.write_text(a_l_heure_choisie, encoding="utf-8")
    commande = ["python3", str(copie / "newsletter.py"), "mettre-a-jour", str(depot_en_avance)]

    resultat = subprocess.run(commande, capture_output=True, text=True, check=True).stdout
    assert f"La version {SUIVANTE} est installée, à la place de la {VERSION}." in resultat
    assert "à la main" not in resultat  # seule l'heure d'envoi change : rien à recopier
    assert (copie / "moteur" / "nouveau_module.py").exists() and not (copie / "moteur" / "vieux_module.py").exists()
    assert (copie / "mes-donnees" / "reglages.json").read_text(encoding="utf-8") == '{"a": 1}'
    assert automatisation.read_text(encoding="utf-8") == a_l_heure_choisie
    assert "déjà la dernière version" in subprocess.run(commande, capture_output=True, text=True, check=True).stdout


def test_une_automatisation_changee_est_signalee(tmp_path):
    ancienne = tmp_path / "a.yml"
    ancienne.write_text('- cron: "1 2 * * *"\nrun: x\n', encoding="utf-8")
    nouvelle = tmp_path / "b.yml"
    nouvelle.write_text('- cron: "9 9 * * *"\nrun: x\n', encoding="utf-8")
    assert meme_automatisation(nouvelle, ancienne)
    nouvelle.write_text('- cron: "9 9 * * *"\nrun: y\n', encoding="utf-8")
    assert not meme_automatisation(nouvelle, ancienne)
    assert not meme_automatisation(nouvelle, tmp_path / "absente.yml")


def test_hors_ligne_rien_ne_casse(monkeypatch):
    monkeypatch.setenv("NEWSLETTER_DEPOT", "https://github.com/exemple/projet-qui-n-existe-pas")

    def panne(*arguments, **options):
        raise OSError("pas de réseau")

    monkeypatch.setattr("urllib.request.urlopen", panne)
    assert plus_recente() is None
