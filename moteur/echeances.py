"""Le calendrier des lignes, et leur fiche : zone, secteur, frais annuels.

L'IA cherche les dates une fois par mois, valeur par valeur, et donne une source pour
chacune : résultats, dividendes, assemblées, et opérations auxquelles il faut répondre
(augmentation de capital, offre d'achat, dividende en actions). Une fois par an, elle
cherche aussi les frais des fonds. Ensuite, le moteur affiche tout ça sans elle : aucun
crédit n'est dépensé les autres jours.
"""

from datetime import timedelta

from moteur.contenu import adresse_correcte
from moteur.outils import ErreurClaire, lire_date, lire_json
from moteur.portefeuille import CHEMIN_VALEURS, cle_de_prix, lire_nombre
from moteur.reglages import lire_valeur

TYPES = ["resultats", "dividendes", "assemblees", "operations"]
GENRES_DE_VALEUR = ["action", "ETF", "fonds"]
ZONES = ["France", "Europe", "États-Unis", "Monde", "Pays émergents", "Asie"]
SECTEURS = [
    "Industrie", "Énergie et eau", "Matériaux", "Finance", "Luxe et beauté", "Santé", "Construction et immobilier",
    "Alimentation et distribution", "Technologie", "Télécoms et médias", "Automobile", "Tourisme et loisirs",
]
FRAIS_MAX = 5
JOURS_AVANT_DE_REFAIRE = 30
JOURS_AVANT_DE_REFAIRE_LA_FICHE = 365
LIGNES_PAR_JOUR = 4  # pour étaler le travail, donc les crédits
AVANCE_MAX_EN_JOURS = 400


def calendrier_vide():
    """Un calendrier où rien n'a encore été cherché."""
    return {"faits": {}, "evenements": [], "fiches": {}}


def lire_echeances(chemin):
    """Lit le calendrier rangé, ou en crée un vide."""
    try:
        calendrier = lire_json(chemin)
    except FileNotFoundError:
        return calendrier_vide()
    if not isinstance(calendrier.get("faits"), dict) or not isinstance(calendrier.get("evenements"), list):
        return calendrier_vide()
    if not isinstance(calendrier.get("fiches"), dict):
        calendrier["fiches"] = {}
    return calendrier


def valeurs_suivies(reglages, portefeuille):
    """Les lignes du PEA puis les valeurs surveillées, celles qui ont un code."""
    valeurs = []
    codes = []
    for valeur in portefeuille["lignes"] + lire_valeur(reglages, "pea.valeurs_suivies", []):
        code = valeur.get("code") or ""
        if code and code not in codes:
            codes.append(code)
            valeurs.append({"nom": valeur["nom"], "code": code})
    return valeurs


def codes_sans_rendez_vous():
    """Les ETF qui replacent leurs dividendes : ni résultat ni versement à annoncer, donc rien à chercher."""
    codes = []
    for valeur in lire_json(CHEMIN_VALEURS)["valeurs"]:
        if valeur.get("capitalisant"):
            codes.append(valeur["code"])
    return codes


def fiche_de(ligne, calendrier):
    """Ce qu'on sait d'une ligne : genre, zone, secteur, frais. La liste du dépôt d'abord, puis ce que l'IA a trouvé."""
    fiche = {"genre": "", "zone": "", "secteur": "", "frais": None}
    for valeur in lire_json(CHEMIN_VALEURS)["valeurs"]:
        if (ligne["code"] and ligne["code"] == valeur["code"]) or (ligne.get("isin") and ligne["isin"] == valeur["isin"]):
            fiche["genre"] = valeur["type"]
            fiche["zone"] = valeur["zone"]
            fiche["secteur"] = valeur.get("secteur", "")
    trouvee = calendrier["fiches"].get(cle_de_prix(ligne), {})
    for champ in fiche:
        if trouvee.get(champ) not in (None, ""):
            fiche[champ] = trouvee[champ]
    return fiche


def pays_de(ligne):
    """Le pays d'une valeur, d'après les deux premières lettres de son code ISIN. Une chaîne vide si on ne le connaît pas."""
    isin = ligne.get("isin") or ""
    for valeur in lire_json(CHEMIN_VALEURS)["valeurs"]:
        if isin == "" and ligne["code"] and valeur["code"] == ligne["code"]:
            isin = valeur["isin"]
    return isin[:2]


def fiche_a_chercher(ligne, calendrier, jour):
    """Vrai s'il manque la zone d'une ligne, ou les frais d'un ETF ou d'un fonds, et qu'on n'a pas cherché cette année."""
    faite = lire_date(calendrier["fiches"].get(cle_de_prix(ligne), {}).get("le", ""))
    if faite is not None and (jour - faite).days < JOURS_AVANT_DE_REFAIRE_LA_FICHE:
        return False
    fiche = fiche_de(ligne, calendrier)
    return fiche["zone"] == "" or fiche["genre"] == "" or (fiche["genre"] != "action" and fiche["frais"] is None) or faite is not None


def lignes_a_chercher(calendrier, reglages, portefeuille, jour):
    """Les valeurs dont le calendrier manque ou date de plus d'un mois, et les fiches à remplir. Quatre par jour au plus."""
    inutiles = codes_sans_rendez_vous()
    a_faire = {}
    if lire_valeur(reglages, "rubriques.calendrier"):
        for valeur in valeurs_suivies(reglages, portefeuille):
            fait = lire_date(calendrier["faits"].get(valeur["code"], ""))
            if valeur["code"] not in inutiles and (fait is None or (jour - fait).days >= JOURS_AVANT_DE_REFAIRE):
                a_faire[valeur["code"]] = {"nom": valeur["nom"], "code": valeur["code"], "cherche": ["rendez-vous"]}
    if lire_valeur(reglages, "rubriques.point_du_mois"):
        for ligne in portefeuille["lignes"]:
            cle = cle_de_prix(ligne)
            if fiche_a_chercher(ligne, calendrier, jour):
                if cle not in a_faire:
                    a_faire[cle] = {"nom": ligne["nom"], "code": cle, "cherche": []}
                a_faire[cle]["cherche"].append("fiche")
    return list(a_faire.values())[:LIGNES_PAR_JOUR]


def verifier_evenement(nom, evenement, jour):
    """Contrôle un rendez-vous. Renvoie la liste des problèmes."""
    problemes = []
    date_prevue = lire_date(evenement.get("date", ""))
    if date_prevue is None:
        problemes.append(f"{nom} : la date s'écrit AAAA-MM-JJ.")
    elif date_prevue < jour:
        problemes.append(f"{nom} : le {evenement['date']} est déjà passé.")
    elif date_prevue > jour + timedelta(days=AVANCE_MAX_EN_JOURS):
        problemes.append(f"{nom} : le {evenement['date']} est trop loin pour être sûr.")
    elif evenement.get("type") == "dividendes" and date_prevue.weekday() >= 5:
        problemes.append(f"{nom} : le {evenement['date']} tombe un week-end, un dividende est toujours détaché un jour de Bourse.")
    if evenement.get("type") not in TYPES:
        problemes.append(f"{nom} : « type » vaut resultats, dividendes, assemblees ou operations.")
    if not str(evenement.get("quoi") or "").strip():
        problemes.append(f"{nom} : il manque « quoi ».")
    if not adresse_correcte(evenement.get("source_url")):
        problemes.append(f"{nom} : il manque le lien de la source.")
    montant = evenement.get("montant")
    if montant is not None and (lire_nombre(montant) is None or not 0 < lire_nombre(montant) < 1000):
        problemes.append(f"{nom} : « montant » est le dividende d'une seule action, en euros.")
    limite = evenement.get("reponse_avant")
    if limite:
        limite_lue = lire_date(limite)
        if limite_lue is None:
            problemes.append(f"{nom} : « reponse_avant » s'écrit AAAA-MM-JJ.")
        elif limite_lue < jour:
            problemes.append(f"{nom} : la date limite du {limite} est passée, retire ce rendez-vous.")
    return problemes


def verifier_fiche(nom, fiche):
    """Contrôle la fiche d'une valeur. Ce que l'IA n'a pas trouvé reste vide : la valeur sera « non classée »."""
    problemes = []
    if fiche.get("genre") not in GENRES_DE_VALEUR:
        problemes.append(f"{nom} : « genre » vaut action, ETF ou fonds.")
    if fiche.get("zone") and fiche["zone"] not in ZONES:
        problemes.append(f"{nom} : « zone » vaut " + ", ".join(ZONES) + ".")
    if fiche.get("secteur") and fiche["secteur"] not in SECTEURS:
        problemes.append(f"{nom} : « secteur » vaut " + ", ".join(SECTEURS) + ".")
    frais = fiche.get("frais")
    if frais is not None:
        if lire_nombre(frais) is None or not 0 <= lire_nombre(frais) <= FRAIS_MAX:
            problemes.append(f"{nom} : « frais » est un pourcentage par an, par exemple 0.38.")
        if not adresse_correcte(fiche.get("source_url")):
            problemes.append(f"{nom} : il manque la source des frais (le document d'informations clés du fonds).")
    return problemes


def ajouter_recherches(calendrier, recherches, reglages, portefeuille, jour):
    """Range ce que l'IA a trouvé. Une valeur sans rendez-vous est notée comme vérifiée."""
    connues = {}
    for valeur in valeurs_suivies(reglages, portefeuille):
        connues[valeur["code"]] = valeur["nom"]
    for ligne in portefeuille["lignes"]:
        connues.setdefault(cle_de_prix(ligne), ligne["nom"])

    problemes = []
    for ligne in recherches.get("lignes", []):
        code = ligne.get("code")
        if code not in connues:
            problemes.append(f"« {code} » n'est pas une valeur suivie.")
            continue
        for evenement in ligne.get("evenements", []):
            for probleme in verifier_evenement(connues[code], evenement, jour):
                problemes.append(probleme)
        if ligne.get("fiche"):
            for probleme in verifier_fiche(connues[code], ligne["fiche"]):
                problemes.append(probleme)
    if not recherches.get("lignes"):
        problemes.append("il manque « lignes ».")
    if problemes:
        raise ErreurClaire("Le calendrier n'est pas prêt :\n  " + "\n  ".join(problemes))

    for ligne in recherches["lignes"]:
        code = ligne["code"]
        if ligne.get("fiche"):
            fiche = {"le": jour.isoformat(), "frais": lire_nombre(ligne["fiche"].get("frais"))}
            for champ in ("genre", "zone", "secteur", "source_url"):
                fiche[champ] = str(ligne["fiche"].get(champ) or "")
            calendrier["fiches"][code] = fiche
        if "evenements" not in ligne:
            continue
        gardes = []
        for evenement in calendrier["evenements"]:
            if evenement["code"] != code:
                gardes.append(evenement)
        for evenement in ligne.get("evenements", []):
            gardes.append({
                "code": code,
                "nom": connues[code],
                "date": lire_date(evenement["date"]).isoformat(),
                "type": evenement["type"],
                "quoi": str(evenement["quoi"]).strip(),
                "source_url": evenement["source_url"],
                "a_confirmer": bool(evenement.get("a_confirmer")),
                "montant": lire_nombre(evenement.get("montant")),
                "reponse_avant": str(evenement.get("reponse_avant") or ""),
            })
        calendrier["evenements"] = gardes
        calendrier["faits"][code] = jour.isoformat()
    nettoyer(calendrier, connues, jour)
    return calendrier


def nettoyer(calendrier, connues, jour):
    """Retire les rendez-vous passés et les valeurs vendues."""
    gardes = []
    for evenement in calendrier["evenements"]:
        if evenement["code"] in connues and evenement["date"] >= jour.isoformat():
            gardes.append(evenement)
    gardes.sort(key=date_pour_tri)
    calendrier["evenements"] = gardes
    faits = {}
    for code, date_faite in calendrier["faits"].items():
        if code in connues:
            faits[code] = date_faite
    calendrier["faits"] = faits
    fiches = {}
    for code, fiche in calendrier["fiches"].items():
        if code in connues:
            fiches[code] = fiche
    calendrier["fiches"] = fiches


def date_pour_tri(evenement):
    """Du plus proche au plus lointain."""
    return evenement["date"]


def a_venir(calendrier, reglages, portefeuille, jour, bilan=False):
    """Les rendez-vous à afficher aujourd'hui, selon les types et l'avance choisis."""
    if not lire_valeur(reglages, "rubriques.calendrier"):
        return []
    types = lire_valeur(reglages, "pea.calendrier_types", [])
    avance = lire_valeur(reglages, "pea.calendrier_avance", 14)
    if bilan:
        avance = max(avance, 9)  # le bilan couvre au moins toute la semaine suivante
    codes = []
    for valeur in valeurs_suivies(reglages, portefeuille):
        codes.append(valeur["code"])
    limite = (jour + timedelta(days=avance)).isoformat()
    proches = []
    for evenement in calendrier["evenements"]:
        if evenement["type"] in types and evenement["code"] in codes and jour.isoformat() <= evenement["date"] <= limite:
            proches.append(evenement)
    proches.sort(key=date_pour_tri)
    return proches
