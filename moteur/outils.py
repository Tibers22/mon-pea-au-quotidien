"""Petites fonctions utilisées partout : textes, nombres, dates, fichiers."""

import html
import json
import unicodedata
from datetime import date, datetime
from pathlib import Path

DOSSIER_PROJET = Path(__file__).resolve().parent.parent
ESPACE_INSECABLE = "\u00a0"

MOIS_ABREGES = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."]
JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = [
    "janvier", "février", "mars", "avril", "mai", "juin",
    "juillet", "août", "septembre", "octobre", "novembre", "décembre",
]


class ErreurClaire(Exception):
    """Erreur dont le message est écrit pour l'utilisateur, pas pour un développeur."""


# ---------------------------------------------------------------- fichiers

def lire_json(chemin):
    """Lit un fichier JSON et renvoie son contenu."""
    with open(chemin, encoding="utf-8") as fichier:
        return json.load(fichier)


def ecrire_json(chemin, contenu):
    """Écrit un fichier JSON lisible par un humain."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        json.dump(contenu, fichier, ensure_ascii=False, indent=2)
        fichier.write("\n")


def ecrire_texte(chemin, texte):
    """Écrit un fichier texte en UTF-8."""
    chemin = Path(chemin)
    chemin.parent.mkdir(parents=True, exist_ok=True)
    with open(chemin, "w", encoding="utf-8") as fichier:
        fichier.write(texte)


# ----------------------------------------------------------------- textes

def sans_accent(texte):
    """« Qualité » devient « Qualite »."""
    decompose = unicodedata.normalize("NFD", texte)
    resultat = ""
    for caractere in decompose:
        if unicodedata.category(caractere) != "Mn":
            resultat += caractere
    return resultat


def simplifier(texte):
    """Minuscules, sans accent, ponctuation remplacée par des espaces.

    « Prix de revient unitaire (€) » devient « prix de revient unitaire ».
    Sert à comparer deux intitulés écrits différemment.
    """
    texte = sans_accent(str(texte)).lower()
    propre = ""
    for caractere in texte:
        if caractere.isalnum():
            propre += caractere
        else:
            propre += " "
    mots = propre.split()
    return " ".join(mots)


def echapper(texte):
    """Rend un texte sûr dans une page HTML (< devient &lt;, etc.).

    L'apostrophe reste telle quelle : les attributs de nos pages sont entre guillemets doubles,
    et il y en a des centaines dans un mail en français.
    """
    return html.escape(str(texte), quote=False).replace('"', "&quot;")


def compter(nombre, nom):
    """« 1 ligne », « 3 lignes ». Pour les noms dont le pluriel est un simple s."""
    return f"{nombre} {nom}{'s' if nombre > 1 else ''}"


def compter_mots(texte):
    """Compte les mots d'un texte."""
    return len(str(texte).split())


# ---------------------------------------------------------------- nombres

def nombre_fr(valeur, decimales=2):
    """1234.5 devient « 1 234,50 »."""
    if valeur is None:
        return "n/d"
    texte = f"{abs(valeur):,.{decimales}f}"
    texte = texte.replace(",", ESPACE_INSECABLE).replace(".", ",")
    arrondi = round(valeur, decimales)
    if arrondi < 0:
        texte = "\u2212" + texte
    return texte


def cours_fr(valeur):
    """58.1 devient « 58,10 » ; 2150.4 devient « 2 150 » : au-delà de mille, les centimes prennent de la place pour rien."""
    if valeur is not None and abs(valeur) >= 1000:
        return nombre_fr(valeur, 0)
    return nombre_fr(valeur)


def quantite_fr(valeur):
    """12.0 devient « 12 » ; 3.125 devient « 3,125 » (parts fractionnées)."""
    texte = nombre_fr(valeur, 4)
    if "," in texte:
        texte = texte.rstrip("0").rstrip(",")
    return texte


def en_titres(quantite):
    """« 1 titre », « 1,5 titre », « 15 titres » : en français, le pluriel commence à deux."""
    return f"{quantite_fr(quantite)} titre{'s' if quantite >= 2 else ''}"


def pourcent_fr(valeur, decimales=2):
    """1.07 devient « +1,07 % » ; -2 devient « −2,00 % »."""
    if valeur is None:
        return "n/d"
    texte = nombre_fr(valeur, decimales) + ESPACE_INSECABLE + "%"
    if round(valeur, decimales) > 0:
        texte = "+" + texte
    return texte


def euros_fr(valeur, decimales=0):
    """12480.3 devient « 12 480 € »."""
    if valeur is None:
        return "n/d"
    return nombre_fr(valeur, decimales) + ESPACE_INSECABLE + "€"


def prix_fr(valeur):
    """Le prix d'un titre : « 520 € », « 512,40 € ». Les centimes seulement quand il y en a."""
    if round(valeur, 2) == round(valeur):
        return euros_fr(valeur)
    return euros_fr(valeur, 2)


def euros_signes_fr(valeur, decimales=0):
    """Comme euros_fr, avec un + devant les gains."""
    texte = euros_fr(valeur, decimales)
    if valeur is not None and round(valeur, decimales) > 0:
        texte = "+" + texte
    return texte


# ------------------------------------------------------------------ dates

def date_longue(jour):
    """date(2026, 12, 23) devient « mercredi 23 décembre 2026 »."""
    numero = str(jour.day)
    if jour.day == 1:
        numero = "1er"
    return f"{JOURS[jour.weekday()]} {numero} {MOIS[jour.month - 1]} {jour.year}"


def date_courte(jour):
    """date(2026, 12, 23) devient « 23 décembre »."""
    numero = str(jour.day)
    if jour.day == 1:
        numero = "1er"
    return f"{numero} {MOIS[jour.month - 1]}"


def nom_et_date(valeur):
    """« DAX », ou « DAX (23/12) » quand son dernier cours n'est pas du même jour que les autres."""
    jour = lire_date(valeur.get("du") or "")
    if jour is None:
        return valeur["nom"]
    return f"{valeur['nom']} ({jour.day}/{jour.month:02d})"


def date_abregee(jour):
    """date(2026, 12, 23) devient « 23 déc. », pour les colonnes étroites."""
    numero = str(jour.day)
    if jour.day == 1:
        numero = "1er"
    return f"{numero}{ESPACE_INSECABLE}{MOIS_ABREGES[jour.month - 1]}"


def heure_fr(moment):
    """datetime(…, 14, 5) devient « 14 h 05 »."""
    return f"{moment.hour}{ESPACE_INSECABLE}h{ESPACE_INSECABLE}{moment.minute:02d}"


def lire_date(texte):
    """Lit une date écrite AAAA-MM-JJ ou JJ/MM/AAAA. Renvoie None si elle est illisible."""
    if isinstance(texte, datetime):
        return texte.date()
    if isinstance(texte, date):
        return texte
    texte = str(texte).strip()
    for modele in ("%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y", "%d-%m-%Y"):
        try:
            return datetime.strptime(texte[:10], modele).date()
        except ValueError:
            continue
    return None


def majuscule(texte):
    """Met une majuscule au premier caractère, sans toucher au reste."""
    if not texte:
        return texte
    return texte[0].upper() + texte[1:]
