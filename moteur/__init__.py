"""Le moteur de « Mon PEA au quotidien » : tout ce qui se calcule sans IA."""

import zoneinfo
from pathlib import Path

VERSION = "1.2.0"
DEPOT = "https://github.com/Tibers22/mon-pea-au-quotidien"  # là où sont publiées les nouvelles versions
PAGE_D_ESSAI = "https://tibers22.github.io/mon-pea-au-quotidien/"  # la page des réglages, ouverte à tous et reliée à rien
NAVIGATEUR = f"MonPeaAuQuotidien/{VERSION} (newsletter personnelle)"  # le nom donné aux sites interrogés

# Windows n'a pas les fuseaux horaires. Le programme apporte les siens, lus après ceux de la machine : aucune bibliothèque à installer.
zoneinfo.reset_tzpath(to=[*zoneinfo.TZPATH, str(Path(__file__).resolve().parent.parent / "donnees" / "fuseaux")])
