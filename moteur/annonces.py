"""Ce que le programme dit de lui-même, en fin de newsletter : un horaire à appliquer, une nouvelle version.

Une seule annonce à la fois, et l'horaire d'abord. Les deux demandent un geste à la personne :
une tâche planifiée ne peut ni changer son heure ni se mettre à jour toute seule.
"""

import os
from datetime import timedelta

from moteur import DEPOT
from moteur.adresses import ASSISTANTS, demander
from moteur.journal import deja_note
from moteur.nouveautes import JOURS_ENTRE_DEUX
from moteur.rappel import liens_du_rappel
from moteur.reglages import lire_valeur
from moteur.rythme import horaire

CHANGEMENTS_CITES = 2
DEMANDE_DE_MISE_A_JOUR = (
    "Installe la version {version} de ma newsletter « Mon PEA au quotidien », déjà installée ici. "
    "Suis la partie « Une nouvelle version » de " + DEPOT + "/blob/main/installation/avec-{assistant}.md"
)


def annonce_du_jour(reglages, journal, systeme, fiche, jour):
    """L'annonce à mettre dans le mail d'aujourd'hui, ou None. « fiche » vient de moteur/nouveautes.py."""
    annonce = annonce_d_horaire(reglages, systeme)
    if annonce is None:
        annonce = annonce_de_version(reglages, journal, fiche, jour)
    return annonce


def annonce_d_horaire(reglages, systeme):
    """L'heure ou les jours ont changé, mais la tâche planifiée part encore à l'ancienne heure."""
    tableau = lire_valeur(reglages, "liens.tableau_de_bord", "").split("#")[0]
    prevu = horaire(reglages)
    if not tableau or not systeme.get("tache") or not systeme.get("cron") or systeme["cron"] == prevu["cron"]:
        return None
    return {
        "id": "", "cle": "horaire_en_attente", "valeurs": {"quand": prevu["en_clair"]},
        "lien": f"{tableau}#horaire", "bouton": "bouton_horaire",
    }


def annonce_de_version(reglages, journal, fiche, jour):
    """Une version plus récente existe. Dite le premier jour, puis une fois par semaine tant qu'elle n'est pas installée."""
    if fiche is None:
        return None
    identifiant = "version:" + fiche["version"]
    if deja_note(journal, identifiant, depuis=jour - timedelta(days=JOURS_ENTRE_DEUX - 1)):
        return None
    mode = liens_du_rappel(reglages, jour)["mode"]
    annonce = {"id": identifiant, "cle": "version_ia", "lien": "", "bouton": "bouton_version"}
    if mode == "tableau":
        annonce["cle"] = "version_tableau"
        annonce["lien"] = lire_valeur(reglages, "liens.tableau_de_bord").split("#")[0] + "#nouvelle-version"
    elif mode == "github":
        annonce["cle"] = "version_github"
        serveur = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
        annonce["lien"] = f"{serveur}/{os.environ['GITHUB_REPOSITORY']}/actions/workflows/mise-a-jour.yml"
    annonce["valeurs"] = {"version": fiche["version"], "quoi": " ".join(fiche["changements"][:CHANGEMENTS_CITES])}
    assistant = lire_valeur(reglages, "installation.assistant", "")
    if annonce["cle"] == "version_ia" and assistant:
        annonce["cle"] = "version_a_demander"
        annonce["valeurs"]["ia"] = ASSISTANTS[assistant][0]
        annonce["lien"] = demander(assistant, DEMANDE_DE_MISE_A_JOUR.format(version=fiche["version"], assistant=assistant))
    return annonce
