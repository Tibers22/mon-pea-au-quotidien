"""Prépare la page d'essai publique. GitHub Pages la dépose à chaque changement de la page des réglages.

    python tableau-de-bord/fabriquer_le_site.py DOSSIER

C'est la même page que chez Claude. Trois choses changent, puisqu'elle est ouverte à tout le monde :
- les polices viennent du site lui-même, pas de Google ;
- le navigateur a l'interdiction de parler à d'autres sites, sauf deux : GitHub, pour savoir si une copie
  est publique, et jsDelivr, pour le lecteur de fichiers Excel ;
- les réseaux sociaux trouvent un titre, une phrase et une image à montrer.
"""

import re
import shutil
import sys
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER.parent))

from moteur import PAGE_D_ESSAI  # noqa: E402

TITRE = "Mon PEA au quotidien"
PHRASE = "Une newsletter de Bourse gratuite, écrite chaque matin à partir de ton PEA. Essaie les réglages, sans compte et sans rien installer."
INTERDITS = (
    "default-src 'none'; script-src 'unsafe-inline' https://cdn.jsdelivr.net; style-src 'unsafe-inline'; font-src 'self'; "
    "img-src 'self' data: blob:; connect-src https://api.github.com; base-uri 'none'; form-action 'none'"
)
ICONE = (
    "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 24 24'%3E%3Crect width='24' height='24' rx='5' fill='%2316284F'/%3E"
    "%3Cpath d='M5 7.5h14v9.5H5zM5 8l7 5.2L19 8' fill='none' stroke='%23fff' stroke-width='1.6' stroke-linejoin='round'/%3E%3C/svg%3E"
)
POLICES = [("Libre Franklin", "100 900", "libre-franklin.woff2"), ("Spectral", "600", "spectral-600.woff2"), ("Spectral", "700", "spectral-700.woff2")]


def entete():
    """Ce qui remplace, en tête de page, les liens vers les polices de Google."""
    lignes = [
        f'<meta http-equiv="Content-Security-Policy" content="{INTERDITS}">',
        '<meta name="referrer" content="no-referrer">',
        f'<meta name="description" content="{PHRASE}">',
        f'<link rel="canonical" href="{PAGE_D_ESSAI}">',
        f'<link rel="icon" href="{ICONE}">',
    ]
    partage = {
        "og:type": "website", "og:locale": "fr_FR", "og:url": PAGE_D_ESSAI, "og:title": TITRE, "og:description": PHRASE,
        "og:image": f"{PAGE_D_ESSAI}partage.png", "og:image:width": "1200", "og:image:height": "630",
    }
    for nom, valeur in partage.items():
        lignes.append(f'<meta property="{nom}" content="{valeur}">')
    lignes.append('<meta name="twitter:card" content="summary_large_image">')
    lignes.append("<style>")
    for famille, graisse, fichier in POLICES:
        lignes.append(f'@font-face{{font-family:"{famille}";font-weight:{graisse};font-display:swap;src:url(polices/{fichier}) format("woff2")}}')
    lignes.append("</style>")
    return "\n".join(lignes)


def fabriquer(sortie):
    """Écrit le site dans ce dossier : la page, ses polices et l'image des partages."""
    page = (DOSSIER / "index.html").read_text(encoding="utf-8")
    debut = page.index('<meta name="claude:search"')
    fin = page.index("<style>", debut)
    ancienne = page[debut:fin]
    if ancienne.count("<link") != 3 or "fonts.googleapis.com" not in ancienne:
        raise SystemExit("La tête de la page a changé : revois « fabriquer » dans tableau-de-bord/fabriquer_le_site.py.")
    page = page[:debut] + entete() + "\n" + page[fin:]
    ailleurs = re.findall(r"https://fonts\.\w+\.com", page)
    if ailleurs:
        raise SystemExit("La page demande encore des polices à Google.")
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / "index.html").write_text(page, encoding="utf-8")
    shutil.copytree(DOSSIER / "polices", sortie / "polices", dirs_exist_ok=True)
    shutil.copyfile(DOSSIER.parent / "docs" / "images" / "partage.png", sortie / "partage.png")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    fabriquer(Path(sys.argv[1]))
    print(f"Site prêt dans {sys.argv[1]}")
