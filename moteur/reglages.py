"""Les réglages : lecture, valeurs par défaut, vérification.

Tout part de questionnaire/questions.json. Ajouter une question là-bas suffit
pour qu'elle soit vérifiée ici.
"""

import re

from moteur.outils import DOSSIER_PROJET, ErreurClaire, lire_date, lire_json

CHEMIN_QUESTIONS = DOSSIER_PROJET / "questionnaire" / "questions.json"
CHEMIN_REGLAGES = DOSSIER_PROJET / "mes-donnees" / "reglages.json"

LIENS = ["tableau_de_bord", "feuille_de_cours"]
IA_CONNUES = ["claude", "chatgpt"]

MODELE_ADRESSE = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$")
MODELE_HEURE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
MODELE_COULEUR = re.compile(r"^#[0-9a-fA-F]{6}$")
MODELE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MODELE_CODE = re.compile(r"^[A-Z]+:[A-Z0-9.\-]+$")
POURQUOI_MAX = 160


def charger_questions():
    """Renvoie la liste des questions."""
    return lire_json(CHEMIN_QUESTIONS)["questions"]


def lire_valeur(reglages, identifiant, defaut=None):
    """lire_valeur(reglages, "envoi.mode") renvoie reglages["envoi"]["mode"]."""
    position = reglages
    for morceau in identifiant.split("."):
        if not isinstance(position, dict):
            return defaut
        if morceau not in position:
            return defaut
        position = position[morceau]
    return position


def ecrire_valeur(reglages, identifiant, valeur):
    """ecrire_valeur(reglages, "envoi.mode", "brevo") range la réponse au bon endroit."""
    morceaux = identifiant.split(".")
    position = reglages
    for morceau in morceaux[:-1]:
        if morceau not in position:
            position[morceau] = {}
        position = position[morceau]
    position[morceaux[-1]] = valeur


def completer(reglages):
    """Ajoute la valeur par défaut de chaque réglage absent. Ne modifie pas l'original."""
    complet = {}
    for question in charger_questions():
        identifiant = question["id"]
        valeur = lire_valeur(reglages, identifiant, question["defaut"])
        ecrire_valeur(complet, identifiant, valeur)
    # Deux adresses posées par l'installation, sans question à l'utilisateur.
    for nom in LIENS:
        adresse = lire_valeur(reglages, "liens." + nom, "")
        ecrire_valeur(complet, "liens." + nom, adresse)
    # L'IA qui installe dit si elle sait ouvrir une pièce jointe (sinon, le mail ne propose pas d'y joindre des captures),
    # et si la newsletter arrive dans une autre boîte que celle qu'elle relit (sinon, le mail propose d'y répondre).
    for nom in ("pieces_jointes", "autre_boite"):
        ecrire_valeur(complet, "installation." + nom, lire_valeur(reglages, "installation." + nom) is True)
    # Elle dit aussi qui elle est : les boutons des mails et de la page ouvrent alors la bonne.
    assistant = lire_valeur(reglages, "installation.assistant", "")
    if assistant not in IA_CONNUES:
        assistant = ""
    ecrire_valeur(complet, "installation.assistant", assistant)
    return complet


def lire_reglages(chemin=CHEMIN_REGLAGES):
    """Lit le fichier de réglages et le complète."""
    try:
        reglages = lire_json(chemin)
    except FileNotFoundError:
        raise ErreurClaire(f"Je ne trouve pas le fichier de réglages : {chemin}")
    except ValueError as erreur:
        raise ErreurClaire(f"Le fichier de réglages n'est pas un JSON valide : {erreur}")
    return completer(reglages)


def a_un_pea(reglages):
    """Vrai si la personne a répondu qu'elle a un PEA."""
    return lire_valeur(reglages, "pea.a_un_pea") is True


def question_concerne(question, reglages):
    """Dit si une question concerne cette personne (branche avec ou sans PEA)."""
    branche = question["branche"]
    if branche == "avec_pea" and not a_un_pea(reglages):
        return False
    if branche == "sans_pea" and a_un_pea(reglages):
        return False
    condition = question.get("visible_si")
    if condition is not None:
        attendues = condition.get("parmi", [condition.get("valeur")])
        return lire_valeur(reglages, condition["id"]) in attendues
    return True


def valeurs_permises(question):
    """Liste les réponses possibles d'une question à choix."""
    permises = []
    for choix in question.get("choix", []):
        permises.append(choix["valeur"])
    return permises


def verifier_reponse(question, valeur):
    """Vérifie une réponse. Renvoie un message d'erreur, ou None si tout va bien."""
    genre = question["type"]
    nom = question["id"]

    if genre in ("choix", "couleur"):
        if valeur not in valeurs_permises(question):
            return f"{nom} : « {valeur} » n'est pas un choix possible ({valeurs_permises(question)})."

    elif genre == "choix_multiple":
        if not isinstance(valeur, list):
            return f"{nom} : il faut une liste de choix."
        if len(valeur) == 0 and not question.get("vide_permis"):
            return f"{nom} : il faut au moins un choix."
        for element in valeur:
            if element not in valeurs_permises(question):
                return f"{nom} : « {element} » n'est pas un choix possible."

    elif genre == "oui_non":
        if not isinstance(valeur, bool):
            return f"{nom} : il faut répondre true (oui) ou false (non)."

    elif genre == "adresse":
        if valeur == "":
            return f"{nom} : il manque l'adresse mail où envoyer la newsletter. Avec Gmail relié, prends celle du compte."
        if not isinstance(valeur, str) or not MODELE_ADRESSE.match(valeur):
            return f"{nom} : « {valeur} » n'est pas une adresse mail valide."

    elif genre == "heure":
        if not isinstance(valeur, str) or not MODELE_HEURE.match(valeur):
            return f"{nom} : l'heure s'écrit comme 07:15."

    elif genre == "date":
        if valeur != "" and (not isinstance(valeur, str) or not MODELE_DATE.match(valeur) or lire_date(valeur) is None):
            return f"{nom} : la date s'écrit comme 2027-01-05, ou reste vide."

    elif genre == "code_couleur":
        if not isinstance(valeur, str) or not MODELE_COULEUR.match(valeur):
            return f"{nom} : la couleur s'écrit comme #16284F."

    elif genre in ("nombre", "montant"):
        if valeur is None and question["defaut"] is None:
            return None
        if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
            return f"{nom} : il faut un nombre."
        if valeur < question["minimum"] or valeur > question["maximum"]:
            return f"{nom} : le nombre doit être entre {question['minimum']} et {question['maximum']}."

    elif genre == "texte":
        if not isinstance(valeur, str):
            return f"{nom} : il faut un texte."
        if len(valeur) > question["longueur_max"]:
            return f"{nom} : {question['longueur_max']} caractères au maximum."

    elif genre == "valeurs":
        if not isinstance(valeur, list):
            return f"{nom} : il faut une liste de valeurs."
        for element in valeur:
            if not isinstance(element, dict) or not element.get("nom"):
                return f"{nom} : chaque valeur doit avoir un nom."
            code = element.get("code") or ""
            if code and not MODELE_CODE.match(code):
                return f"{nom} : le code « {code} » s'écrit comme EPA:TTE."

    elif genre == "reperes":
        if not isinstance(valeur, list):
            return f"{nom} : il faut une liste de repères."
        for repere in valeur:
            erreur = erreur_du_repere(repere)
            if erreur:
                return f"{nom} : {erreur}"

    return None


def erreur_du_repere(repere):
    """Ce qui ne va pas dans les repères d'une valeur, ou une chaîne vide."""
    if not isinstance(repere, dict) or not repere.get("nom"):
        return "chaque repère doit avoir le nom de sa valeur."
    if len(str(repere.get("pourquoi") or "")) > POURQUOI_MAX:
        return f"{repere['nom']}, « pourquoi » : {POURQUOI_MAX} caractères au maximum."
    for champ, maximum in (("poids_vise", 100), ("sous", 1000000), ("au_dessus", 1000000)):
        nombre = repere.get(champ)
        if nombre in (None, ""):
            continue
        if isinstance(nombre, bool) or not isinstance(nombre, (int, float)) or not 0 < nombre <= maximum:
            return f"{repere['nom']}, « {champ} » : il faut un nombre plus grand que zéro."
    if repere.get("sous") and repere.get("au_dessus") and repere["sous"] >= repere["au_dessus"]:
        return f"{repere['nom']} : le prix bas doit être sous le prix haut."
    return ""


def verifier(reglages):
    """Vérifie toutes les réponses qui concernent la personne. Renvoie la liste des erreurs."""
    erreurs = []
    for question in charger_questions():
        if not question_concerne(question, reglages):
            continue
        valeur = lire_valeur(reglages, question["id"], question["defaut"])
        erreur = verifier_reponse(question, valeur)
        if erreur is not None:
            erreurs.append(erreur)
    for nom in LIENS:
        adresse = lire_valeur(reglages, "liens." + nom, "")
        if adresse and not str(adresse).startswith("https://"):
            erreurs.append(f"liens.{nom} : l'adresse doit commencer par https://.")
    return erreurs


def titre_newsletter(reglages):
    """Le nom choisi, ou celui par défaut selon la branche."""
    titre = lire_valeur(reglages, "apparence.titre", "").strip()
    if titre:
        return titre
    if a_un_pea(reglages):
        return "Le Quotidien PEA"
    return "Le Quotidien Éco"


def lire_liste(texte):
    """« Les Échos, Reuters » devient ["Les Échos", "Reuters"]."""
    elements = []
    for morceau in texte.replace(";", ",").split(","):
        if morceau.strip():
            elements.append(morceau.strip())
    return elements
