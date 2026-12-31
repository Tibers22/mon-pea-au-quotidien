"""Les cours de Bourse.

Deux sources, dans cet ordre :
1. la feuille de cours Google Sheets (fonction GOOGLEFINANCE), gratuite et
   testée sur tout le CAC 40 et dix ETF du PEA ;
2. la bibliothèque yfinance, pour ceux qui n'ont pas de compte Google. Elle
   s'appuie sur Yahoo Finance, qui ne propose pas d'accès officiel : elle peut
   refuser de répondre à tout moment, et elle est réservée à un usage personnel.

Un cours sans heure, trop vieux ou qui bouge de plus de 30 % est marqué comme
douteux : il est affiché avec une réserve et ne déclenche jamais d'alerte.
"""

import csv
import io
import json
import socket
import urllib.request
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from moteur.calendrier import PARIS
from moteur.outils import ErreurClaire, simplifier
from moteur.portefeuille import lire_nombre

# Google donne l'heure de la place de cotation. Les places absentes de cette liste sont à l'heure de Paris.
FUSEAUX = {
    "INDEXSP": "America/New_York", "INDEXNASDAQ": "America/New_York", "INDEXDJX": "America/New_York",
    "NYSE": "America/New_York", "NASDAQ": "America/New_York", "NYSEARCA": "America/New_York",
    "HEL": "Europe/Helsinki", "ELI": "Europe/Lisbon", "LON": "Europe/London",
}
NEW_YORK = ZoneInfo("America/New_York")
SITE_DE_YAHOO = "query1.finance.yahoo.com"
SANS_INTERNET = "Yahoo Finance est injoignable : ce terminal n'a pas accès à Internet. Prends les cours dans la feuille Google."
VARIATION_SUSPECTE = 30.0

INDICES = [
    {"nom": "CAC 40", "code": "INDEXEURO:PX1"},
    {"nom": "Euro Stoxx 50", "code": "INDEXSTOXX:SX5E"},
    {"nom": "DAX", "code": "INDEXDB:DAX"},
    {"nom": "S&P 500", "code": "INDEXSP:.INX"},
    {"nom": "Nasdaq-100", "code": "INDEXNASDAQ:NDX"},
]

# Comment un code Google se traduit chez Yahoo.
SUFFIXES_YAHOO = {
    "EPA": ".PA", "AMS": ".AS", "EBR": ".BR", "ELI": ".LS", "ETR": ".DE",
    "FRA": ".F", "BIT": ".MI", "BME": ".MC", "HEL": ".HE", "STO": ".ST",
    "CPH": ".CO", "VIE": ".VI", "OSL": ".OL", "WSE": ".WA", "PRG": ".PR", "BUD": ".BD", "ICE": ".IC",
}
# Un PEA accepte les actions de l'Espace économique européen : certaines ne sont pas cotées en euros.
DEVISES = {"CPH": "DKK", "STO": "SEK", "OSL": "NOK", "WSE": "PLN", "PRG": "CZK", "BUD": "HUF", "ICE": "ISK"}
CHANGE = "CURRENCY:"
# Vérifié le 24 décembre 2026 : la fonction GOOGLEFINANCE ne répond rien pour ces Bourses. Yahoo, si.
PLACES_SANS_COURS = {"OSL": "d'Oslo", "PRG": "de Prague", "BUD": "de Budapest", "ISE": "de Dublin", "ATH": "d'Athènes"}
FACTEURS_DE_DIVISION = [2, 3, 4, 5, 6, 7, 8, 10, 15, 20, 25, 50, 100]
INDICES_YAHOO = {
    "INDEXEURO:PX1": "^FCHI", "INDEXSTOXX:SX5E": "^STOXX50E", "INDEXDB:DAX": "^GDAXI",
    "INDEXSP:.INX": "^GSPC", "INDEXNASDAQ:NDX": "^NDX",
}


# ---------------------------------------------------------- outils de date

def fuseau_du_code(code):
    """L'heure donnée par Google est celle de la place de cotation."""
    return ZoneInfo(FUSEAUX.get(code.split(":")[0], "Europe/Paris"))


def lire_moment(valeur, code):
    """Lit l'heure d'un cours : numéro de série de tableur ou « 23/12/2026 18:05 »."""
    nombre = lire_nombre(valeur)
    if nombre is not None and nombre > 20000:
        depart = datetime(1899, 12, 30, tzinfo=fuseau_du_code(code))
        local = depart.replace(tzinfo=None) + timedelta(days=nombre)
        local = local.replace(microsecond=0, tzinfo=fuseau_du_code(code))
        return local.astimezone(PARIS)
    texte = str(valeur).strip()
    for modele in ("%d/%m/%Y %H:%M:%S", "%d/%m/%Y %H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            local = datetime.strptime(texte[:19], modele)
        except ValueError:
            continue
        return local.replace(tzinfo=fuseau_du_code(code)).astimezone(PARIS)
    return None


# -------------------------------------------------------- fiche d'un cours

def creer_cours(nom, code, dernier, veille, moment, devise, source):
    """Range un cours dans une fiche et dit s'il est fiable."""
    variation = None
    if dernier is not None and veille is not None and veille > 0:
        variation = (dernier / veille - 1) * 100

    reserve = None
    if dernier is None:
        reserve = "cours introuvable"
    elif code.startswith(CHANGE):
        reserve = None  # d'un taux de change, Google ne donne que la valeur, sans la veille ni l'heure
    elif variation is None:
        reserve = "clôture de la veille introuvable"
    elif abs(variation) > VARIATION_SUSPECTE:
        reserve = "variation de plus de 30 % : division du titre ou erreur possible, à vérifier"

    return {
        "nom": nom,
        "code": code,
        "cours": dernier,
        "veille": veille,
        "variation": variation,
        "moment": moment,
        "devise": devise,
        "source": source,
        "reserve": reserve,
    }


# ------------------------------------------------- source 1 : Google Sheets

def tableaux_de(contenu):
    """Les tableaux cachés dans la réponse d'un outil, quel que soit son emballage. Un tableau est une liste de lignes.

    Le connecteur de Claude répond {"values": [[…]]}. Celui de ChatGPT peut l'emballer autrement, ou ne donner que les lignes.
    """
    if isinstance(contenu, dict):
        if isinstance(contenu.get("values"), list):
            return [contenu["values"]]
        contenu = list(contenu.values())
    elif not isinstance(contenu, list):
        return []
    elif contenu and isinstance(contenu[0], list):
        return [contenu]
    trouves = []
    for element in contenu:
        trouves += tableaux_de(element)
    return trouves


def lignes_du_csv(texte):
    """Un export en CSV, ou des cases copiées depuis un tableur (séparées par des tabulations ou des points-virgules)."""
    separateur = ","
    for autre in ("\t", ";"):
        if texte.count(autre) > texte.count(separateur):
            separateur = autre
    lignes = []
    for ligne in csv.reader(io.StringIO(texte), delimiter=separateur):
        lignes.append(ligne)
    return lignes


def lignes_de_la_feuille(texte):
    """Accepte la réponse JSON d'un connecteur Google Sheets ou un CSV."""
    texte = texte.strip()
    if texte.startswith("{") or texte.startswith("["):
        lignes = []
        for tableau in tableaux_de(json.loads(texte)):
            lignes += tableau
        return lignes
    return lignes_du_csv(texte)


def lire_feuille_de_cours(texte):
    """Lit l'onglet « Cours ». Renvoie {code: fiche}."""
    lignes = lignes_de_la_feuille(texte)
    attendues = {
        "nom": "nom", "code": "code", "cours": "cours", "cloture veille": "veille",
        "heure du cours": "moment", "devise": "devise",
    }
    positions = {}
    debut = None
    for numero, ligne in enumerate(lignes):
        trouvees = {}
        for colonne, contenu in enumerate(ligne):
            intitule = simplifier(contenu)
            if intitule in attendues:
                trouvees[attendues[intitule]] = colonne
        if "code" in trouvees and "cours" in trouvees:
            positions = trouvees
            debut = numero + 1
            break
    if debut is None:
        raise ErreurClaire("La feuille de cours n'a pas la bonne ligne de titres (Nom, Code, Cours, Clôture veille…).")

    resultat = {}
    for ligne in lignes[debut:]:
        fiche = {}
        for champ in ("nom", "code", "cours", "veille", "moment", "devise"):
            position = positions.get(champ)
            if position is not None and position < len(ligne):
                fiche[champ] = ligne[position]
            else:
                fiche[champ] = ""
        code = str(fiche["code"]).strip().upper()
        if not code:
            continue
        devise = str(fiche["devise"]).strip().upper()
        if devise in ("", "N/D"):
            devise = None
        resultat[code] = creer_cours(
            str(fiche["nom"]).strip(), code, lire_nombre(fiche["cours"]), lire_nombre(fiche["veille"]),
            lire_moment(fiche["moment"], code), devise, "Google Finance",
        )
    return resultat


def telecharger_feuille(adresse):
    """Télécharge la feuille de cours publiée en CSV (elle ne contient que des cours publics)."""
    if not adresse.startswith("https://docs.google.com/spreadsheets/"):
        raise ErreurClaire("L'adresse de la feuille de cours doit commencer par https://docs.google.com/spreadsheets/")
    with urllib.request.urlopen(adresse, timeout=30) as reponse:
        return reponse.read(2_000_000).decode("utf-8")


# ------------------------------------------------------ source 2 : yfinance

def code_yahoo(code):
    """« EPA:TTE » devient « TTE.PA ». Renvoie None si la place est inconnue."""
    if code in INDICES_YAHOO:
        return INDICES_YAHOO[code]
    if ":" not in code:
        return None
    place, symbole = code.split(":", 1)
    if code.startswith(CHANGE):
        return symbole + "=X"
    if place in ("NYSE", "NASDAQ", "NYSEARCA"):
        return symbole.replace(".", "-")
    if place in SUFFIXES_YAHOO:
        return symbole + SUFFIXES_YAHOO[place]
    return None


def moment_yahoo(valeur):
    """yfinance donne l'heure du cours en secondes ou en date selon les cas."""
    if valeur is None:
        return None
    if isinstance(valeur, (int, float)):
        return datetime.fromtimestamp(valeur, PARIS)
    return valeur.to_pydatetime().astimezone(PARIS)


def yahoo_est_joignable():
    """Faux si ce terminal n'a pas accès à Internet : inutile alors d'installer quoi que ce soit."""
    if urllib.request.getproxies().get("https"):
        return True  # derrière un relais, c'est lui qui trouve les adresses
    try:
        socket.getaddrinfo(SITE_DE_YAHOO, 443)
    except OSError:
        return False
    return True


def lire_yfinance(valeurs):
    """Demande les cours un par un à yfinance. Une valeur en échec n'arrête pas les autres."""
    try:
        import yfinance
    except ImportError:
        if not yahoo_est_joignable():
            raise ErreurClaire(SANS_INTERNET)
        raise ErreurClaire("Yahoo Finance est joignable, mais la bibliothèque yfinance n'est pas installée : pip install -r requirements-yahoo.txt")

    resultat = {}
    for valeur in valeurs:
        code = valeur["code"]
        symbole = code_yahoo(code)
        dernier = None
        veille = None
        moment = None
        devise = None
        if symbole is not None:
            try:
                titre = yfinance.Ticker(symbole)
                historique = titre.history(period="5d", interval="1d", auto_adjust=False)
                clotures = historique["Close"].dropna()
                if len(clotures) >= 2:
                    dernier = float(clotures.iloc[-1])
                    veille = float(clotures.iloc[-2])
                infos = titre.history_metadata
                devise = infos.get("currency")
                moment = moment_yahoo(infos.get("regularMarketTime"))
            except Exception as erreur:  # Yahoo change souvent : aucune panne ne doit bloquer l'envoi.
                print(f"  yfinance n'a pas répondu pour {valeur['nom']} : {type(erreur).__name__}")
        resultat[code] = creer_cours(valeur["nom"], code, dernier, veille, moment, devise, "Yahoo Finance")
    for fiche in resultat.values():
        if fiche["cours"] is not None:
            return resultat
    if not yahoo_est_joignable():
        raise ErreurClaire(SANS_INTERNET)
    raise ErreurClaire("Yahoo Finance répond, mais ne donne aucun cours. Réessaie plus tard, ou prends les cours dans la feuille Google.")


# ---------------------------------------------------------------- fraîcheur

def est_du_jour(fiche, jour):
    """Vrai si le cours date bien du jour demandé."""
    return fiche["moment"] is not None and fiche["moment"].date() == jour


def dernier_moment(cours):
    """L'heure du cours le plus récent, hors États-Unis et taux de change. C'est elle qui date la newsletter."""
    plus_recent = None
    for fiche in cours.values():
        if fiche["moment"] is None or fiche["code"].startswith(CHANGE):
            continue
        if fuseau_du_code(fiche["code"]) == NEW_YORK:
            continue
        if plus_recent is None or fiche["moment"] > plus_recent:
            plus_recent = fiche["moment"]
    return plus_recent


def dater_les_cours(cours):
    """Les Bourses ne ferment pas toutes les mêmes jours : le 24 décembre, Paris cote et Francfort non.

    Un cours d'un autre jour que les autres porte sa date dans « du ». « ancien » dit qu'il est en
    retard : son mouvement était déjà dans la newsletter d'avant, il ne doit pas compter deux fois.
    """
    commun = dernier_moment(cours)
    dates = {}
    for code, fiche in cours.items():
        dates[code] = fiche
        if commun is None or fiche["moment"] is None or code.startswith(CHANGE):
            continue
        jour = fiche["moment"].astimezone(fuseau_du_code(code)).date()  # la date vue de sa place de cotation
        if jour != commun.date():
            datee = dict(fiche)
            datee["du"] = jour.isoformat()
            datee["ancien"] = jour < commun.date()
            dates[code] = datee
    return dates


def age_en_minutes(fiche, moment):
    """Âge du cours en minutes, ou None si son heure est inconnue."""
    if fiche["moment"] is None:
        return None
    return (moment - fiche["moment"]).total_seconds() / 60


def en_euros(cours):
    """Convertit les cours étrangers avec le taux du jour. Sans taux, le cours reste dans sa devise et ne compte pas."""
    convertis = {}
    for code, fiche in cours.items():
        convertis[code] = fiche
        devise = fiche["devise"]
        if devise in (None, "EUR") or fiche["cours"] is None or code.startswith(CHANGE):
            continue
        taux = cours.get(f"{CHANGE}{devise}EUR")
        if taux is None or taux["cours"] is None:
            continue
        convertie = dict(fiche)
        convertie["cours"] = fiche["cours"] * taux["cours"]
        if fiche["veille"] is not None:
            convertie["veille"] = fiche["veille"] * taux["cours"]
        convertie["devise"] = "EUR"
        convertie["devise_d_origine"] = devise
        convertis[code] = convertie
    return convertis


def devises_utiles(lignes):
    """Les taux de change dont on a besoin pour ces lignes."""
    valeurs = []
    for ligne in lignes:
        devise = DEVISES.get((ligne.get("code") or "").split(":")[0])
        code = f"{CHANGE}{devise}EUR"
        if devise is not None and {"nom": f"1 {devise} en euros", "code": code, "groupe": "change"} not in valeurs:
            valeurs.append({"nom": f"1 {devise} en euros", "code": code, "groupe": "change"})
    return valeurs


def facteur_de_division(avant, apres):
    """2 si le cours a été divisé par deux, 0,1 s'il a été multiplié par dix, None si ça ne ressemble pas à une division."""
    if not avant or not apres:
        return None
    for facteur in FACTEURS_DE_DIVISION:
        if abs(avant / apres / facteur - 1) <= 0.06:
            return facteur
        if abs(apres / avant / facteur - 1) <= 0.06:
            return 1 / facteur
    return None


def reperer_les_divisions(cours, releves, portefeuille):
    """Un cours divisé par deux d'un jour à l'autre est presque toujours une division du titre.

    Tant que le nombre de titres n'est pas corrigé, la ligne sort des totaux : sinon la
    newsletter annoncerait une perte de moitié qui n'existe pas. Renvoie (cours, divisions).
    """
    corriges = dict(cours)
    trouvees = []
    lu_le = portefeuille.get("lu_le") or ""
    ecartees = []
    for division in portefeuille.get("divisions") or []:
        if division.get("facteur") == 1:
            ecartees.append((division["code"], division["date"]))
    for ligne in portefeuille["lignes"]:
        code = ligne["code"]
        fiche = cours.get(code)
        if fiche is None or fiche["cours"] is None or ligne["quantite"] is None:
            continue
        ancien = None
        for releve in reversed(releves):
            if code in releve.get("cours", {}):
                ancien = releve
                break
        if ancien is None or ancien["date"] < lu_le:
            continue
        facteur = facteur_de_division(ancien["cours"][code], fiche["cours"])
        verifiee = False
        for code_ecarte, date_ecartee in ecartees:
            if code_ecarte == code and date_ecartee >= ancien["date"]:
                verifiee = True
        if facteur is None or verifiee:
            continue
        corriges[code] = {**fiche, "reserve": "division du titre probable, à vérifier"}
        trouvees.append({"nom": ligne["nom"], "code": code, "facteur": facteur, "depuis": ancien["date"]})
    return corriges, trouvees


def liste_des_valeurs(portefeuille, suivies):
    """Réunit les indices, les lignes du PEA et les valeurs suivies, sans doublon."""
    valeurs = []
    deja_vus = []
    groupes = [("indice", INDICES), ("portefeuille", portefeuille["lignes"]), ("suivi", suivies)]
    for groupe, elements in groupes:
        for element in elements:
            code = element.get("code", "")
            if not code or code in deja_vus:
                continue
            deja_vus.append(code)
            valeurs.append({"nom": element["nom"], "code": code, "groupe": groupe})
    return valeurs + devises_utiles(portefeuille["lignes"])
