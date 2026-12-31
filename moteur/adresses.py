"""Les adresses fabriquées pour la personne : ouvrir son IA avec une phrase déjà écrite, revenir sur ses réglages.

Une adresse reste dans l'historique du navigateur. Rien de personnel n'y voyage : ni nom, ni adresse
mail, ni montant, ni texte écrit par la personne. Les questions concernées portent « prive » dans
questionnaire/questions.json.
"""

import base64
import json
from urllib.parse import quote

from moteur import PAGE_D_ESSAI
from moteur.reglages import charger_questions, lire_valeur

# Les deux sites remplissent la zone de message et attendent que la personne envoie elle-même. Chez ChatGPT, « prompt »
# le fait toujours ; « q » envoie tout seul si l'on n'est pas connecté. Vérifié le 31 décembre 2026.
ASSISTANTS = {
    "claude": ("Claude", "https://claude.ai/new?q="),
    "chatgpt": ("ChatGPT", "https://chatgpt.com/?prompt="),
}
SANS_OBJET = ["envoi.mode", "pea.mode_saisie"]  # une IA envoie toujours avec Gmail, et la façon de donner le PEA ne sert qu'à l'installation
REPERE_DES_REGLAGES = "#mes-reglages="


def demander(assistant, phrase):
    """Le lien qui ouvre cette IA avec la phrase dans la zone de message."""
    return ASSISTANTS[assistant][1] + quote(phrase, safe="")


def reglages_a_partager(reglages):
    """{question: réponse} pour ce que la personne a changé, sans rien qui parle d'elle."""
    partages = {}
    for question in charger_questions():
        if question.get("prive") or question["id"] in SANS_OBJET:
            continue
        valeur = lire_valeur(reglages, question["id"], question["defaut"])
        if valeur != question["defaut"]:
            partages[question["id"]] = valeur
    return partages


def adresse_des_reglages(reglages):
    """La page des réglages, ouverte sur les réglages actuels. La fin de l'adresse, après « # », ne quitte jamais le navigateur."""
    contenu = {"reglages": reglages_a_partager(reglages)}
    assistant = lire_valeur(reglages, "installation.assistant", "")
    if assistant:
        contenu["avec"] = assistant
    texte = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
    return PAGE_D_ESSAI + REPERE_DES_REGLAGES + base64.urlsafe_b64encode(texte.encode("utf-8")).decode("ascii").rstrip("=")
