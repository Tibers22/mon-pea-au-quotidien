"""Fabrique une newsletter sans IA avec les vrais cours et la vraie presse, sans l'envoyer.

    python tests/essai_reel.py

À lancer à la main, ou par GitHub à chaque version : les autres tests n'utilisent jamais Internet.
"""

import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent.parent


def fabriquer(dossier):
    """Lance la commande du matin sur un PEA inventé. Renvoie ce qu'elle a trouvé."""
    reglages = json.loads((DOSSIER / "exemples" / "reglages-avec-pea.json").read_text(encoding="utf-8"))
    donnees = dossier / "donnees"
    donnees.mkdir()
    (donnees / "reglages.json").write_text(json.dumps(reglages), encoding="utf-8")
    (donnees / "portefeuille.xlsx").write_bytes((DOSSIER / "exemples" / "portefeuille-3-excel.xlsx").read_bytes())
    environnement = {**os.environ, "NEWSLETTER_DONNEES": str(donnees), "NEWSLETTER_SORTIE": str(dossier / "sortie")}
    for nom in ("GITHUB_REPOSITORY", "NEWSLETTER_MAINTENANT"):
        environnement.pop(nom, None)
    resultat = subprocess.run([sys.executable, str(DOSSIER / "newsletter.py"), "quotidien", "--forcer"], env=environnement, capture_output=True, text=True, timeout=600)
    if resultat.returncode != 0:
        raise SystemExit(resultat.stdout + resultat.stderr)
    sortie = dossier / "sortie"
    return json.loads((sortie / "donnees.json").read_text(encoding="utf-8")), json.loads((sortie / "contenu.json").read_text(encoding="utf-8"))


def compter_les_cours(donnees):
    """Combien d'indices et de lignes ont un cours, et combien il en fallait."""
    trouves = 0
    attendus = 0
    for valeur in donnees["indices"] + donnees["pea"]["lignes"]:
        attendus += 1
        if valeur["variation"] is not None:
            trouves += 1
    return trouves, attendus


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as temporaire:
        donnees_du_jour, contenu = fabriquer(Path(temporaire))
    trouves, attendus = compter_les_cours(donnees_du_jour)
    titres = 0
    for groupe in contenu["titres_presse"]:
        titres += len(groupe["titres"])
    print(f"{trouves} cours sur {attendus}, {titres} titres de presse.")
    if trouves < attendus or titres == 0:
        sys.exit(1)
