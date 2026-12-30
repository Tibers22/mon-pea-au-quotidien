"""Le programme en petits documents, à ranger dans la base privée du tableau de bord.

La tâche planifiée reprend le programme là, sans rien télécharger : la version ne change que si
la personne le décide. Chaque document a son empreinte, vérifiée avant de servir.
"""

import base64
import gzip
import hashlib
import io
import lzma
import re
import subprocess
import tarfile
from pathlib import Path

from moteur.outils import ErreurClaire

# Ce dont une newsletter n'a pas besoin. Un nouveau dossier part donc avec le reste, sauf s'il est ajouté ici.
INUTILES = [
    ".git", ".github", "assistant", "docs", "exemples", "google-sheets", "installation", "mes-donnees", "sortie", "tableau-de-bord", "tests",
]
FORMAT = "archive tar.xz, encodée en base64 dans le champ archive"
TAILLE_MAX = 245_000  # la base refuse un document de plus de 256 Kio
MORCEAU = 180_000
CONSIGNES = Path("installation") / "taches"


def fichiers_du_programme(dossier):
    """Les fichiers que la tâche planifiée utilise, rangés par nom."""
    chemins = [dossier / "mes-donnees" / "LISEZMOI.md"]
    for chemin in dossier.rglob("*"):
        morceaux = chemin.relative_to(dossier).parts
        if not chemin.is_file() or morceaux[0] in INUTILES or "__pycache__" in morceaux:
            continue
        if chemin.name.startswith(".") or (len(morceaux) == 1 and chemin.suffix == ".md"):
            continue  # les guides et les fichiers cachés restent dans le dépôt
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
    """Le numéro du commit de cette copie, ou une erreur si ce n'est pas une copie du dépôt."""
    try:
        resultat = subprocess.run(["git", "-C", str(dossier), "rev-parse", "HEAD"], capture_output=True, text=True, timeout=30)
    except (OSError, subprocess.TimeoutExpired):
        resultat = None
    if resultat is None or resultat.returncode != 0:
        raise ErreurClaire("Lance cette commande dans une copie du dépôt, faite avec « git clone ».")
    return resultat.stdout.strip()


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
