"""Mode GitHub, sans IA : des titres de presse avec leur source et leur lien.

Le script ne copie pas les articles. Il affiche le titre et renvoie vers le site
du journal.
"""

import urllib.request
from datetime import timedelta
from email.utils import parsedate_to_datetime
from http.client import HTTPException
from urllib.parse import quote_plus
from xml.etree import ElementTree

from moteur import NAVIGATEUR
from moteur.calendrier import PARIS
from moteur.contenu import source_evitee
from moteur.journal import date_du_dernier_envoi
from moteur.outils import DOSSIER_PROJET, lire_json, simplifier
from moteur.portefeuille import CHEMIN_VALEURS
from moteur.reglages import a_un_pea, lire_liste, lire_valeur

CHEMIN_RECHERCHES = DOSSIER_PROJET / "donnees" / "recherches.json"
ADRESSE = "https://news.google.com/rss/search?q={recherche}&hl=fr&gl=FR&ceid=FR:fr"
TAILLE_MAX = 2_000_000
JOURS_MAX = 7
VALEURS_MAX = 8


def lire_flux(texte):
    """Lit un flux RSS. Renvoie une liste de titres."""
    if "<!DOCTYPE" in texte or "<!ENTITY" in texte:
        return []  # Un flux normal n'en contient pas : on refuse par prudence.
    try:
        racine = ElementTree.fromstring(texte)
    except ElementTree.ParseError:
        return []
    titres = []
    for element in racine.iter("item"):
        titre = (element.findtext("title") or "").strip()
        adresse = (element.findtext("link") or "").strip()
        source = (element.findtext("source") or "").strip()
        publication = element.findtext("pubDate")
        if not titre or not adresse.startswith("https://") or not publication:
            continue
        try:
            moment = parsedate_to_datetime(publication).astimezone(PARIS)
        except (TypeError, ValueError):
            continue
        fin = " - " + source
        if source and titre.endswith(fin):
            titre = titre[:-len(fin)]
        titres.append({"titre": titre, "url": adresse, "source": source or "Presse", "moment": moment})
    return titres


def telecharger(recherche, jours):
    """Interroge Google Actualités. Une panne renvoie une liste vide, jamais une erreur."""
    adresse = ADRESSE.format(recherche=quote_plus(f"{recherche} when:{jours}d"))
    demande = urllib.request.Request(adresse, headers={"User-Agent": NAVIGATEUR})
    try:
        with urllib.request.urlopen(demande, timeout=20) as reponse:
            return lire_flux(reponse.read(TAILLE_MAX).decode("utf-8", "replace"))
    except (OSError, HTTPException) as erreur:
        print(f"  Pas de titres pour « {recherche} » : {erreur}")
        return []


def noms_a_chercher(reglages, portefeuille):
    """Les valeurs suivies, puis les lignes du PEA. Les ETF n'ont pas d'actualité propre : on les laisse de côté."""
    codes_des_etf = []
    for valeur in lire_json(CHEMIN_VALEURS)["valeurs"]:
        if valeur["type"] == "ETF":
            codes_des_etf.append(valeur["code"])
    noms = []
    for valeur in lire_valeur(reglages, "pea.valeurs_suivies", []) + portefeuille["lignes"]:
        mots = simplifier(valeur["nom"]).split()
        if valeur.get("code") in codes_des_etf or "etf" in mots or "ucits" in mots:
            continue
        if valeur["nom"] not in noms:
            noms.append(valeur["nom"])
    return noms


def recherches_utiles(reglages, portefeuille):
    """La liste des recherches à faire selon la personne."""
    reference = lire_json(CHEMIN_RECHERCHES)
    recherches = []
    if a_un_pea(reglages) and portefeuille.get("suivi") != "aucun":
        for recherche in reference["avec_pea"]:
            if recherche["sujet"] == "Économie" and not lire_valeur(reglages, "rubriques.economie", True):
                continue
            recherches.append(recherche)
        for nom in noms_a_chercher(reglages, portefeuille)[:VALEURS_MAX]:
            recherches.append({"sujet": nom, "recherche": f'"{nom}" bourse OR action OR résultats', "nombre": 2})
        for domaine in lire_valeur(reglages, "actualites.en_plus", []):
            for recherche in reference["domaines"][domaine]:
                recherches.append({"sujet": recherche["sujet"], "recherche": recherche["recherche"], "nombre": 2})
    else:
        domaines = list(lire_valeur(reglages, "actualites.domaines", ["general"]))
        if a_un_pea(reglages):  # un PEA qu'on ne peut pas suivre : les sujets en plus restent valables
            for domaine in lire_valeur(reglages, "actualites.en_plus", []):
                if domaine not in domaines:
                    domaines.append(domaine)
        for domaine in domaines:
            for recherche in reference["domaines"][domaine]:
                recherches.append(recherche)
    return recherches


def jours_a_couvrir(journal, jour, bilan):
    """Depuis combien de jours chercher : depuis la dernière newsletter, ou toute la semaine pour le bilan."""
    if bilan:
        return JOURS_MAX
    derniere = date_du_dernier_envoi(journal, jour)
    if derniere is None:
        return 1
    return min(JOURS_MAX, (jour - derniere).days)


def trier_titres(titres, moment, deja_vus, nombre, jours=1, evitees=()):
    """Garde les titres récents, pas encore donnés, et dont la personne accepte la source."""
    debut = moment - timedelta(days=jours, hours=12)
    gardes = []
    for titre in titres:
        if len(gardes) >= nombre:
            break
        if titre["moment"] < debut or titre["moment"] > moment + timedelta(hours=1):
            continue
        if source_evitee({"source_nom": titre["source"], "source_url": titre["url"]}, evitees) is not None:
            continue
        cle = simplifier(titre["titre"])
        if cle in deja_vus or titre["url"] in deja_vus:
            continue
        deja_vus.append(cle)
        deja_vus.append(titre["url"])
        gardes.append(titre)
    return gardes


def chercher_titres(reglages, portefeuille, moment, deja_donnees, jours=1, lecteur=telecharger):
    """Renvoie des groupes {sujet, titres} pour la rubrique « Dans la presse »."""
    evitees = lire_liste(lire_valeur(reglages, "actualites.sources_evitees", ""))
    duree = lire_valeur(reglages, "lecture.duree", 5)
    maximum = {5: 10, 10: 18, 15: 26, 20: 34}[duree]
    deja_vus = []
    for ancienne in deja_donnees:
        deja_vus.append(simplifier(ancienne["titre"]))
        deja_vus.append(ancienne["url"])

    groupes = []
    total = 0
    for recherche in recherches_utiles(reglages, portefeuille):
        if total >= maximum:
            break
        nombre = min(recherche["nombre"], maximum - total)
        titres = []
        for titre in trier_titres(lecteur(recherche["recherche"], jours), moment, deja_vus, nombre, jours, evitees):
            titres.append({
                "titre": titre["titre"], "url": titre["url"], "source": titre["source"],
                "date": titre["moment"].date().isoformat(),
            })
        if titres:
            groupes.append({"sujet": recherche["sujet"], "titres": titres})
            total += len(titres)
    return groupes
