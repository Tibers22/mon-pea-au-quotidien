"""Le programme en un seul paquet, à ranger chez la personne : la base privée de sa page avec Claude, sa bibliothèque avec ChatGPT.

La tâche planifiée reprend le programme là, sans rien télécharger : la version ne change que si
la personne le décide. Chaque paquet a son empreinte, vérifiée avant de servir.
"""

import base64
import gzip
import hashlib
import io
import lzma
import re
import subprocess
import tarfile
import zipfile
from pathlib import Path

from moteur.outils import ErreurClaire

# Ce dont une newsletter n'a pas besoin. Un nouveau dossier part donc avec le reste, sauf s'il est ajouté ici.
INUTILES = [
    ".git", ".github", "assistant", "docs", "exemples", "google-sheets", "installation", "mes-donnees", "sortie", "tableau-de-bord", "tests",
]
# Avec ChatGPT, les guides partent aussi : une nouvelle conversation les retrouve sans Internet.
INUTILES_EN_ZIP = [".git", ".github", "docs", "mes-donnees", "sortie", "tableau-de-bord", "tests"]
ORIGINE = Path("moteur") / "origine.txt"  # GitHub y écrit le numéro du commit quand il fabrique un ZIP (voir .gitattributes)
MODELE_DE_COMMIT = re.compile(r"[0-9a-f]{40}")
FORMAT = "archive tar.xz, encodée en base64 dans le champ archive"
TAILLE_MAX = 245_000  # la base refuse un document de plus de 256 Kio
MORCEAU = 180_000
CONSIGNES = Path("installation") / "taches"


def fichiers_du_programme(dossier, inutiles=INUTILES, avec_les_guides=False):
    """Les fichiers que la tâche planifiée utilise, rangés par nom."""
    chemins = [dossier / "mes-donnees" / "LISEZMOI.md"]
    for chemin in dossier.rglob("*"):
        relatif = chemin.relative_to(dossier)
        if not chemin.is_file() or relatif.parts[0] in inutiles or "__pycache__" in relatif.parts:
            continue
        if chemin.name.startswith(".") or relatif == ORIGINE:
            continue
        if len(relatif.parts) == 1 and chemin.suffix == ".md" and not avec_les_guides:
            continue  # les guides restent dans le dépôt
        chemins.append(chemin)
    return sorted(chemins)


def empaqueter(dossier):
    """Le programme dans une archive, toujours identique pour les mêmes fichiers : (octets, empreinte)."""
    tampon = io.BytesIO()
    with tarfile.open(fileobj=tampon, mode="w", format=tarfile.PAX_FORMAT) as archive:
        for chemin in fichiers_du_programme(dossier):
            contenu = chemin.read_bytes()
            fiche = tarfile.TarInfo(chemin.relative_to(dossier).as_posix())
            fiche.size = len(contenu)
            fiche.mode = 0o644
            archive.addfile(fiche, io.BytesIO(contenu))
    octets = lzma.compress(tampon.getvalue(), preset=9)
    return octets, hashlib.sha256(octets).hexdigest()


def empaqueter_en_zip(dossier, commit):
    """Le même programme, avec ses guides, dans un fichier ZIP qui porte son numéro de commit : (octets, empreinte)."""
    tampon = io.BytesIO()
    with zipfile.ZipFile(tampon, "w") as archive:
        contenus = [(ORIGINE.as_posix(), (commit + "\n").encode("ascii"))]
        for chemin in fichiers_du_programme(dossier, INUTILES_EN_ZIP, True):
            contenus.append((chemin.relative_to(dossier).as_posix(), chemin.read_bytes()))
        for nom, contenu in contenus:
            fiche = zipfile.ZipInfo("mon-pea/" + nom, date_time=(2026, 1, 1, 0, 0, 0))
            fiche.compress_type = zipfile.ZIP_DEFLATED
            fiche.external_attr = 0o644 << 16
            archive.writestr(fiche, contenu, compresslevel=9)
    octets = tampon.getvalue()
    return octets, hashlib.sha256(octets).hexdigest()


def document_du_code(dossier, version, commit):
    """Le document « systeme/code » : le programme entier."""
    octets, empreinte = empaqueter(dossier)
    archive = base64.b64encode(octets).decode("ascii")
    if len(archive) > TAILLE_MAX:
        raise ErreurClaire("Le programme est devenu trop gros pour un seul document de la base.")
    return {"version": f"v{version}", "commit": commit, "format": FORMAT, "sha256": empreinte, "archive": archive}


def documents_de_la_page(dossier, version):
    """La page du tableau de bord, compressée et coupée en morceaux : (liste de documents, empreinte de la page)."""
    page = (dossier / "tableau-de-bord" / "index.html").read_bytes()
    texte = base64.b64encode(gzip.compress(page, 9, mtime=0)).decode("ascii")
    documents = []
    for debut in range(0, len(texte), MORCEAU):
        documents.append({"version": f"v{version}", "numero": len(documents) + 1, "texte": texte[debut:debut + MORCEAU]})
    return documents, hashlib.sha256(page).hexdigest()


def version_du_dossier(dossier):
    """Le numéro écrit dans moteur/__init__.py. Le fichier est lu, jamais exécuté."""
    trouve = re.search(r'^VERSION = "(\d+\.\d+\.\d+)"$', (dossier / "moteur" / "__init__.py").read_text(encoding="utf-8"), re.MULTILINE)
    if trouve is None:
        raise ErreurClaire("Je ne trouve pas le numéro de version.")
    return trouve.group(1)


def commit_du_dossier(dossier):
    """Le numéro du commit de cette copie : écrit dans le ZIP de GitHub, ou connu de Git après un « git clone »."""
    if (dossier / ORIGINE).exists():
        ecrit = (dossier / ORIGINE).read_text(encoding="utf-8").strip()
        if MODELE_DE_COMMIT.fullmatch(ecrit):
            return ecrit
    try:
        resultat = subprocess.run(
            ["git", "-C", str(dossier), "rev-parse", "--show-toplevel", "HEAD"], capture_output=True, text=True, timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        resultat = None
    if resultat is None or resultat.returncode != 0:
        raise ErreurClaire("Je ne trouve pas le numéro de cette version. Reprends le projet avec « git clone », ou avec le ZIP que donne GitHub.")
    lignes = resultat.stdout.splitlines()
    if Path(lignes[0]).resolve() != Path(dossier).resolve():
        # Un dossier posé dans une autre copie Git : ce numéro serait celui de l'autre projet.
        raise ErreurClaire("Ce dossier est posé dans la copie d'un autre projet. Mets-le à part, puis relance.")
    return lignes[-1]


# --------------------------------------------------- la consigne de la tâche planifiée

def modele_de_consigne(dossier, nom="newsletter-claude"):
    """Le texte d'une tâche planifiée, entre les deux lignes de tirets de son guide."""
    guide = (dossier / CONSIGNES / f"{nom}.md").read_text(encoding="utf-8")
    return guide.split("\n---\n")[1].strip() + "\n"


def remplir_la_consigne(modele, valeurs):
    """Remplace {{ADRESSE}}, {{VERSION}}… Refuse de laisser un trou. Le jumeau est dans tableau-de-bord/branchements.js."""
    texte = modele
    for nom, valeur in valeurs.items():
        texte = texte.replace("{{" + nom + "}}", valeur)
    oubliees = re.findall(r"\{\{(\w+)\}\}", texte)
    if oubliees:
        raise ErreurClaire("La consigne a encore des trous : " + ", ".join(sorted(set(oubliees))))
    return texte
