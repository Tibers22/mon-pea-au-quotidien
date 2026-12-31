"""Lecture du portefeuille, quel que soit le courtier qui a fait le fichier.

Formats lus ici : .xlsx, .xls, .csv, .tsv, .txt, et les faux .xls des banques
(une page HTML ou un texte renommé en .xls). Le type est reconnu d'après le
contenu du fichier, jamais d'après son nom. Les captures d'écran, les photos, les
PDF et les textes dictés passent par l'IA, puis par controle.py.
"""

import csv
import hashlib
import io
import os
import re
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path

from moteur.outils import DOSSIER_PROJET, ErreurClaire, lire_date, lire_json, simplifier

CHEMIN_COLONNES = DOSSIER_PROJET / "donnees" / "colonnes.json"
CHEMIN_VALEURS = DOSSIER_PROJET / "donnees" / "valeurs.json"
DOSSIER_DONNEES = Path(os.environ.get("NEWSLETTER_DONNEES", DOSSIER_PROJET / "mes-donnees")).resolve()

MODELE_ISIN = re.compile(r"\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b")
MONNAIES = ["euros", "euro", "eur", "usd", "gbp", "chf", "€", "$", "£", "%"]  # du plus long au plus court
LU_PAR_UNE_IA = (
    "Ton IA sait le lire : elle suit redaction/lire-un-portefeuille.md. "
    "Sans IA, demande un export Excel ou CSV à ton courtier, ou tape tes lignes."
)
SANS_EXCEL = "Si c'est impossible, une IA peut ouvrir le fichier elle-même et écrire la fiche décrite dans redaction/lire-un-portefeuille.md."
LIGNES_ENTETE_MAX = 40
TAILLE_MAX = 5_000_000


# ------------------------------------------------------- nombres et codes

def lire_nombre(valeur):
    """Transforme « 1 234,56 € » en 1234.56. Renvoie None si ce n'est pas un nombre."""
    if valeur is None or isinstance(valeur, (bool, date)):
        return None
    if isinstance(valeur, (int, float)):
        return float(valeur)

    texte = str(valeur).strip().lower()
    if not texte:
        return None
    for monnaie in MONNAIES:
        texte = texte.replace(monnaie, "")

    negatif = False
    if texte.startswith("(") and texte.endswith(")"):
        negatif = True
        texte = texte[1:-1]
    for signe_moins in ("\u2212", "\u2013", "-"):
        if signe_moins in texte:
            negatif = True
            texte = texte.replace(signe_moins, "")
    texte = texte.replace("+", "").replace("'", "").replace("\u2019", "")
    texte = "".join(texte.split())

    virgules = texte.count(",")
    points = texte.count(".")
    if virgules and points:
        # Les deux sont là : le dernier est le séparateur décimal.
        if texte.rfind(",") > texte.rfind("."):
            texte = texte.replace(".", "").replace(",", ".")
        else:
            texte = texte.replace(",", "")
    elif virgules == 1:
        texte = texte.replace(",", ".")
    elif virgules > 1:
        texte = texte.replace(",", "")
    elif points > 1:
        texte = texte.replace(".", "")

    if not re.fullmatch(r"[0-9]+(\.[0-9]*)?|\.[0-9]+", texte):
        return None
    nombre = float(texte)
    if negatif:
        nombre = -nombre
    return nombre


def isin_valide(isin):
    """Vérifie la clé de contrôle d'un code ISIN (le dernier chiffre)."""
    if not re.fullmatch(MODELE_ISIN, isin):
        return False
    chiffres = ""
    for caractere in isin[:-1]:
        chiffres += str(int(caractere, 36))
    total = 0
    doubler = True
    for position in range(len(chiffres) - 1, -1, -1):
        chiffre = int(chiffres[position])
        if doubler:
            chiffre = chiffre * 2
            if chiffre > 9:
                chiffre = chiffre - 9
        total += chiffre
        doubler = not doubler
    cle = (10 - total % 10) % 10
    return cle == int(isin[-1])


def chercher_isin(texte):
    """Trouve un ISIN valide dans une cellule, même entouré de texte."""
    for candidat in re.findall(MODELE_ISIN, str(texte).upper()):
        if isin_valide(candidat):
            return candidat
    return ""


# ------------------------------------------------------- lecture du fichier

class LecteurDeTableaux(HTMLParser):
    """Récupère les cellules des tableaux d'une page HTML."""

    def __init__(self):
        super().__init__()
        self.lignes = []
        self.ligne = None
        self.cellule = None

    def handle_starttag(self, balise, attributs):
        if balise == "tr":
            self.ligne = []
        elif balise in ("td", "th") and self.ligne is not None:
            self.cellule = ""

    def handle_data(self, texte):
        if self.cellule is not None:
            self.cellule += texte

    def handle_endtag(self, balise):
        if balise in ("td", "th") and self.cellule is not None:
            self.ligne.append(" ".join(self.cellule.split()))
            self.cellule = None
        elif balise == "tr" and self.ligne is not None:
            self.lignes.append(self.ligne)
            self.ligne = None


def decoder(contenu):
    """Transforme des octets en texte, en essayant les encodages des banques."""
    if contenu.startswith((b"\xff\xfe", b"\xfe\xff")):
        return contenu.decode("utf-16")
    for encodage in ("utf-8-sig", "cp1252"):
        try:
            return contenu.decode(encodage)
        except UnicodeDecodeError:
            continue
    return contenu.decode("latin-1")


def choisir_separateur(texte):
    """Trouve le séparateur qui découpe le plus de lignes en plusieurs colonnes."""
    lignes = texte.splitlines()[:LIGNES_ENTETE_MAX]
    meilleur = ";"
    meilleur_score = 0
    for separateur in ("\t", ";", "|", ","):
        score = 0
        for ligne in lignes:
            if separateur in ligne:
                score += 1
        if score > meilleur_score:
            meilleur = separateur
            meilleur_score = score
    return meilleur


def tableau_depuis_texte(texte):
    """Découpe un CSV, un TSV ou un collage depuis Excel."""
    separateur = choisir_separateur(texte)
    lecteur = csv.reader(io.StringIO(texte), delimiter=separateur)
    lignes = []
    for ligne in lecteur:
        propre = []
        for cellule in ligne:
            propre.append(cellule.strip())
        lignes.append(propre)
    return lignes


def tableaux_depuis_xlsx(contenu):
    """Lit toutes les feuilles d'un fichier .xlsx."""
    try:
        from openpyxl import load_workbook
    except ImportError:
        raise ErreurClaire("Pour lire un fichier Excel, installe openpyxl : pip install -r requirements.txt. " + SANS_EXCEL)

    classeur = load_workbook(io.BytesIO(contenu), read_only=True, data_only=True)
    tableaux = []
    for feuille in classeur.worksheets:
        lignes = []
        for ligne in feuille.iter_rows(values_only=True):
            lignes.append(list(ligne))
        tableaux.append(lignes)
    return tableaux


def tableaux_depuis_xls(contenu):
    """Lit toutes les feuilles d'un ancien fichier .xls."""
    try:
        import xlrd
    except ImportError:
        raise ErreurClaire("Pour lire un ancien fichier .xls, installe xlrd : pip install -r requirements.txt. " + SANS_EXCEL)

    classeur = xlrd.open_workbook(file_contents=contenu)
    tableaux = []
    for feuille in classeur.sheets():
        lignes = []
        for numero in range(feuille.nrows):
            lignes.append(feuille.row_values(numero))
        tableaux.append(lignes)
    return tableaux


def lire_tableaux(contenu):
    """Reconnaît le type du fichier d'après son contenu et renvoie ses tableaux."""
    if len(contenu) > TAILLE_MAX:
        raise ErreurClaire("Ce fichier dépasse 5 Mo : ce n'est sans doute pas un relevé de portefeuille.")
    if contenu.startswith(b"PK"):
        return tableaux_depuis_xlsx(contenu)
    if contenu.startswith(b"\xd0\xcf\x11\xe0"):
        return tableaux_depuis_xls(contenu)
    if contenu.startswith(b"%PDF"):
        raise ErreurClaire("C'est un PDF. " + LU_PAR_UNE_IA)
    if contenu.startswith((b"\x89PNG", b"\xff\xd8\xff", b"GIF8", b"RIFF")) or contenu[4:8] == b"ftyp":
        raise ErreurClaire("C'est une image. " + LU_PAR_UNE_IA)
    texte = decoder(contenu)
    if "<table" in texte.lower():
        lecteur = LecteurDeTableaux()
        lecteur.feed(texte)
        return [lecteur.lignes]
    return [tableau_depuis_texte(texte)]


# ------------------------------------------------- reconnaître les colonnes

def cellule(ligne, numero):
    """Renvoie la cellule demandée, ou une chaîne vide si la ligne est trop courte."""
    if numero is None or numero >= len(ligne):
        return ""
    if ligne[numero] is None:
        return ""
    return ligne[numero]


def colonne_convient(champ, numero, lignes):
    """Vérifie que le contenu d'une colonne ressemble à ce qu'on attend.

    Utile pour « Valeur », qui désigne un nom chez un courtier et un montant
    chez un autre.
    """
    remplies = 0
    nombres = 0
    for ligne in lignes:
        contenu = cellule(ligne, numero)
        if str(contenu).strip() == "":
            continue
        remplies += 1
        if lire_nombre(contenu) is not None:
            nombres += 1
    if remplies == 0:
        return champ in ("isin", "code", "date_achat", "pru")
    if champ in ("quantite", "pru", "cours", "valorisation"):
        return nombres * 2 >= remplies
    if champ == "nom":
        return nombres * 2 < remplies
    return True


def reconnaitre_colonnes(entete, lignes, champs):
    """Associe chaque champ (nom, quantité…) à un numéro de colonne."""
    intitules = []
    for contenu in entete:
        if contenu is None:
            intitules.append("")
        else:
            intitules.append(simplifier(contenu))

    colonnes = {}
    prises = []
    for champ, synonymes in champs.items():
        for exact in (True, False):
            for synonyme in synonymes:
                for numero, intitule in enumerate(intitules):
                    if champ in colonnes or numero in prises or intitule == "":
                        continue
                    if exact:
                        ressemble = intitule == synonyme
                    else:
                        ressemble = intitule.startswith(synonyme + " ")
                    if ressemble and colonne_convient(champ, numero, lignes):
                        colonnes[champ] = numero
                        prises.append(numero)
    return colonnes


def trouver_entete(tableau, champs):
    """Cherche la ligne de titres. Renvoie (numéro de ligne, colonnes) ou (None, {})."""
    meilleure_ligne = None
    meilleures_colonnes = {}
    for numero, ligne in enumerate(tableau[:LIGNES_ENTETE_MAX]):
        suivantes = tableau[numero + 1:numero + 60]
        colonnes = reconnaitre_colonnes(ligne, suivantes, champs)
        identifiable = "nom" in colonnes or "isin" in colonnes
        if identifiable and "quantite" in colonnes and len(colonnes) > len(meilleures_colonnes):
            meilleure_ligne = numero
            meilleures_colonnes = colonnes
    return meilleure_ligne, meilleures_colonnes


def deviner_sans_entete(tableau):
    """Pour un texte tapé à la main : nom, quantité, puis prix d'achat."""
    corps = []
    for ligne in tableau:
        if len(ligne) < 2:
            continue
        debut_est_un_nom = str(ligne[0]).strip() != "" and lire_nombre(ligne[0]) is None
        if debut_est_un_nom and lire_nombre(ligne[1]) is not None:
            corps.append(ligne)
    return corps


# ---------------------------------------------------- extraire les lignes

def lire_ligne(ligne, colonnes):
    """Transforme une ligne du fichier en fiche."""
    nom = " ".join(str(cellule(ligne, colonnes.get("nom"))).split())
    isin = chercher_isin(cellule(ligne, colonnes.get("isin")))
    if not isin:
        # Certains courtiers glissent l'ISIN dans une autre colonne.
        for contenu in ligne:
            isin = chercher_isin(contenu)
            if isin:
                break
    if isin and isin in nom.upper():
        nom = re.sub(isin, "", nom, flags=re.IGNORECASE).strip(" ()-–/")
    achat = lire_date(cellule(ligne, colonnes.get("date_achat")))
    texte_achat = ""
    if achat is not None:
        texte_achat = achat.isoformat()
    return {
        "nom": nom,
        "isin": isin,
        "code": "",
        "quantite": lire_nombre(cellule(ligne, colonnes.get("quantite"))),
        "pru": lire_nombre(cellule(ligne, colonnes.get("pru"))),
        "cours_fichier": lire_nombre(cellule(ligne, colonnes.get("cours"))),
        "valeur_fichier": lire_nombre(cellule(ligne, colonnes.get("valorisation"))),
        "date_achat": texte_achat,
    }


def fusionner(lignes, avertissements):
    """Réunit les lignes qui portent sur la même valeur (deux achats du même titre)."""
    resultat = []
    for ligne in lignes:
        jumelle = None
        for deja in resultat:
            meme_isin = ligne["isin"] != "" and ligne["isin"] == deja["isin"]
            meme_nom = ligne["isin"] == "" and simplifier(ligne["nom"]) == simplifier(deja["nom"])
            if meme_isin or meme_nom:
                jumelle = deja
        if jumelle is None:
            resultat.append(ligne)
            continue
        total = None
        if jumelle["quantite"] is not None and ligne["quantite"] is not None:
            total = jumelle["quantite"] + ligne["quantite"]
        if total is not None and jumelle["pru"] is not None and ligne["pru"] is not None:
            investi = jumelle["quantite"] * jumelle["pru"] + ligne["quantite"] * ligne["pru"]
            jumelle["pru"] = round(investi / total, 4)
        else:
            jumelle["pru"] = None
        jumelle["quantite"] = total
        if jumelle["valeur_fichier"] is not None and ligne["valeur_fichier"] is not None:
            jumelle["valeur_fichier"] += ligne["valeur_fichier"]
        else:
            jumelle["valeur_fichier"] = None
        avertissements.append(f"« {jumelle['nom']} » apparaissait deux fois : les deux lignes sont réunies.")
    return resultat


def extraire(tableau, champs, noms_especes, noms_total):
    """Lit un tableau entier. Renvoie None si aucune ligne n'est reconnue."""
    avertissements = []
    ignorees = []
    lignes = []
    especes = None
    total = None
    devine = False
    intitules = {}

    numero_entete, colonnes = trouver_entete(tableau, champs)
    if numero_entete is None:
        corps = deviner_sans_entete(tableau)
        if not corps:
            return None
        devine = True
        colonnes = {"nom": 0, "quantite": 1, "pru": 2}
        avertissements.append("Pas de ligne de titres : j'ai lu nom, quantité, prix d'achat. À confirmer.")
    else:
        corps = tableau[numero_entete + 1:]
        for champ, numero in colonnes.items():
            intitules[champ] = str(tableau[numero_entete][numero]).strip()

    for ligne in corps:
        vide = True
        for contenu in ligne:
            if contenu is not None and str(contenu).strip() != "":
                vide = False
        if vide:
            continue

        fiche = lire_ligne(ligne, colonnes)
        nom_simple = simplifier(fiche["nom"])
        if nom_simple in noms_total and fiche["isin"] == "" and fiche["pru"] is None:
            # Une vraie ligne « Total » (l'ancien nom de TotalEnergies) a un ISIN ou un prix d'achat.
            if fiche["valeur_fichier"] is not None and not nom_simple.startswith("sous "):
                total = fiche["valeur_fichier"]
            continue
        if nom_simple in noms_especes:
            montant = fiche["valeur_fichier"]
            if montant is None:
                montant = fiche["quantite"]
            if montant is not None:
                especes = (especes or 0.0) + montant
            continue
        if fiche["nom"] == "" and fiche["isin"] == "":
            continue
        if fiche["pru"] is not None and fiche["pru"] <= 0:
            fiche["pru"] = None
        if fiche["quantite"] is None or fiche["quantite"] <= 0:
            if fiche["isin"] == "" and fiche["pru"] is None and fiche["valeur_fichier"] is None:
                ignorees.append({"ligne": fiche["nom"], "raison": "pas de quantité lisible"})
                continue
            fiche["quantite"] = None  # une vraie ligne, à compléter : le contrôle posera la question
        lignes.append(fiche)

    if not lignes:
        return None
    return {
        "lignes": fusionner(lignes, avertissements),
        "especes": especes,
        "total_fichier": total,
        "colonnes": intitules,
        "colonnes_devinees": devine,
        "avertissements": avertissements,
        "ignorees": ignorees,
    }


def completer_codes(lignes):
    """Remplit l'ISIN et le code de cotation des valeurs connues. Renvoie les noms restants."""
    valeurs = lire_json(CHEMIN_VALEURS)["valeurs"]
    sans_code = []
    for ligne in lignes:
        for valeur in valeurs:
            meme_isin = ligne["isin"] != "" and ligne["isin"] == valeur["isin"]
            meme_nom = ligne["isin"] == "" and simplifier(ligne["nom"]) == simplifier(valeur["nom"])
            if meme_isin or meme_nom:
                ligne["isin"] = valeur["isin"]
                if not ligne.get("code"):
                    ligne["code"] = valeur["code"]
                if ligne["nom"] == "" or ligne["nom"].isupper():
                    ligne["nom"] = valeur["nom"]  # Les courtiers écrivent souvent tout en majuscules.
        if not ligne.get("code"):
            sans_code.append(ligne["nom"] or ligne["isin"])
    return sans_code


def lire_portefeuille_octets(contenu):
    """Lit un relevé de portefeuille à partir du contenu du fichier."""
    reference = lire_json(CHEMIN_COLONNES)
    meilleur = None
    for tableau in lire_tableaux(contenu):
        resultat = extraire(
            tableau, reference["champs"], reference["lignes_especes"], reference["lignes_total"]
        )
        if resultat is None:
            continue
        if meilleur is None or len(resultat["lignes"]) > len(meilleur["lignes"]):
            meilleur = resultat
    if meilleur is None:
        raise ErreurClaire(
            "Je ne reconnais pas de lignes dans ce fichier. Il faut au moins un nom (ou un code ISIN) "
            "et une quantité par ligne. Tu peux aussi taper tes lignes : nom ; quantité ; prix d'achat."
        )
    meilleur["a_completer"] = completer_codes(meilleur["lignes"])
    meilleur["date_maj"] = date.today().isoformat()
    return meilleur


def lire_portefeuille(chemin):
    """Lit un relevé de portefeuille depuis un fichier."""
    try:
        contenu = Path(chemin).read_bytes()
    except FileNotFoundError:
        raise ErreurClaire(f"Je ne trouve pas le fichier {chemin}")
    portefeuille = lire_portefeuille_octets(contenu)
    portefeuille["empreinte"] = hashlib.sha256(contenu).hexdigest()
    return portefeuille


def verifier_lignes(portefeuille):
    """Relit un portefeuille déjà rangé (celui du tableau de bord, par exemple).

    Une ligne sans quantité est gardée : la newsletter suit alors son cours et son
    actualité, sans montant. Une quantité à zéro veut dire que la ligne est vendue.
    """
    propres = []
    for ligne in portefeuille.get("lignes") or []:
        quantite = lire_nombre(ligne.get("quantite"))
        if quantite is not None and quantite <= 0:
            continue
        nom = str(ligne.get("nom") or ligne.get("isin") or "").strip()
        if nom == "":
            continue
        pru = lire_nombre(ligne.get("pru"))
        if pru is not None and pru <= 0:
            pru = None
        propre = {
            "nom": nom,
            "isin": str(ligne.get("isin") or "").strip().upper(),
            "code": str(ligne.get("code") or "").strip().upper(),
            "quantite": quantite,
            "pru": pru,
            "cours_fichier": lire_nombre(ligne.get("cours_fichier")),
            "valeur_fichier": lire_nombre(ligne.get("valeur_fichier")),
            "date_achat": str(ligne.get("date_achat") or ""),
        }
        if lire_nombre(ligne.get("cours_connu")):  # un fonds sans cotation : le dernier prix trouvé, avec sa date
            propre["cours_connu"] = lire_nombre(ligne["cours_connu"])
            propre["cours_connu_le"] = str(ligne.get("cours_connu_le") or "")
            propre["cours_source"] = str(ligne.get("cours_source") or "")
        if ligne.get("estimee") is True and quantite is not None:
            propre["estimee"] = True
        if ligne.get("a_estimer") is True and quantite is None and propre["valeur_fichier"] is not None:
            propre["a_estimer"] = True
            propre["cout"] = lire_nombre(ligne.get("cout"))
        propres.append(propre)
    manque = []
    for texte in portefeuille.get("manque") or []:
        if str(texte).strip():
            manque.append(str(texte).strip())
    changements = []
    for texte in portefeuille.get("changements") or []:
        changements.append(str(texte))
    listes = {}
    for champ in ("operations", "divisions"):
        listes[champ] = []
        for element in portefeuille.get(champ) or []:
            if isinstance(element, dict):
                listes[champ].append(element)
    return {
        "lignes": propres,
        "especes": lire_nombre(portefeuille.get("especes")),
        "date_maj": str(portefeuille.get("date_maj") or ""),
        "confirme_le": str(portefeuille.get("confirme_le") or ""),
        "lu_le": str(portefeuille.get("lu_le") or ""),
        "operations": listes["operations"],
        "divisions": listes["divisions"],
        "date": str(portefeuille.get("date") or ""),
        "origine": str(portefeuille.get("origine") or ""),
        "suivi": str(portefeuille.get("suivi") or ""),
        "manque": manque,
        "changements": changements,
        "a_completer": completer_codes(propres),
    }


# ------------------------------------------------- ce qui manque, dit en clair

def enumerer(noms, maximum=8):
    """["A", "B", "C"] devient « A, B et C ». Une longue liste est raccourcie."""
    if len(noms) <= 1:
        return "".join(noms)
    if len(noms) > maximum:
        return ", ".join(noms[:maximum - 1]) + f" et {len(noms) - maximum + 1} autres"
    return ", ".join(noms[:-1]) + " et " + noms[-1]


def ce_qui_manque(portefeuille):
    """La liste, en clair, de ce qu'il faudrait pour un suivi complet. Vide si tout y est."""
    inconnues = []
    estimees = []
    for ligne in portefeuille["lignes"]:
        nom = ligne["nom"] or ligne["isin"]
        if ligne.get("a_estimer") or ligne.get("estimee"):
            estimees.append(nom)
        elif ligne["quantite"] is None:
            inconnues.append(nom)
    manque = list(portefeuille.get("manque") or [])
    if inconnues:
        manque.append(f"le nombre de titres pour {enumerer(inconnues)}")
    if estimees:
        manque.append(f"le nombre exact de titres pour {enumerer(estimees)}, estimé d'après la valeur affichée")
    return manque


def niveau_de_suivi(portefeuille):
    """Ce que la newsletter peut suivre : « complet », « partiel », « noms » (sans montants) ou « aucun »."""
    if portefeuille.get("suivi") == "aucun" or not portefeuille["lignes"]:
        return "aucun"
    avec_quantite = 0
    for ligne in portefeuille["lignes"]:
        if ligne["quantite"] is not None or ligne.get("a_estimer"):
            avec_quantite += 1
    if avec_quantite == 0:
        return "noms"
    if ce_qui_manque(portefeuille):
        return "partiel"
    return "complet"


def pea_vide(portefeuille):
    """Vrai si on sait que le PEA n'a aucune ligne : tout neuf, ou tout vendu. Il ne manque rien, il n'y a rien à suivre.

    « lu_le » fait la différence : il dit que le PEA a été donné en entier. Un versement noté tout seul ne le dit pas,
    la personne a peut-être des lignes dont elle n'a jamais parlé.
    """
    if portefeuille.get("suivi") == "aucun" or not portefeuille.get("lu_le"):
        return False
    return not portefeuille["lignes"] and not ce_qui_manque(portefeuille)


def estimer_les_quantites(portefeuille, cours):
    """Remplace « 2 585 € d'Air Liquide » par un nombre de titres, avec le cours du jour. Renvoie les noms estimés.

    Ça ne sert qu'aux lignes dont la personne a accepté l'estimation. Le résultat est
    marqué « estimee » pour que la newsletter le dise.
    """
    estimees = []
    for ligne in portefeuille["lignes"]:
        if not ligne.get("a_estimer") or ligne["quantite"] is not None:
            continue
        fiche = cours.get(ligne["code"])
        if fiche is None or fiche["cours"] is None or fiche["reserve"] is not None or fiche["devise"] not in (None, "EUR"):
            continue
        brute = ligne["valeur_fichier"] / fiche["cours"]
        entiere = float(int(brute + 0.5))
        ligne["quantite"] = round(brute, 3)
        if entiere >= 3 and abs(entiere - brute) <= entiere * 0.03:
            ligne["quantite"] = entiere  # les actions s'achètent presque toujours à l'unité
        if ligne["pru"] is None and ligne.get("cout"):
            ligne["pru"] = round(ligne["cout"] / ligne["quantite"], 4)
        ligne["estimee"] = True
        ligne.pop("a_estimer")
        ligne.pop("cout", None)
        estimees.append(ligne["nom"])
    return estimees


# ---------------------------------------------------------------------- dates

def cle_de_prix(ligne):
    """Ce qui désigne une ligne dans l'historique des cours : son code, sinon son ISIN ou son nom."""
    return ligne["code"] or "SANS:" + (ligne.get("isin") or simplifier(ligne["nom"]))


def dernier_prix_connu(ligne, portefeuille):
    """Pour un fonds sans cotation : (prix, date) du dernier prix trouvé, ou de celui lu dans le portefeuille. None sinon."""
    if ligne["code"]:
        return None
    if ligne.get("cours_connu"):
        return ligne["cours_connu"], ligne.get("cours_connu_le") or ""
    lu_le = portefeuille.get("date") or portefeuille.get("lu_le") or portefeuille.get("date_maj") or ""
    if ligne.get("cours_fichier"):
        return ligne["cours_fichier"], lu_le
    if ligne.get("valeur_fichier") and ligne["quantite"]:
        return ligne["valeur_fichier"] / ligne["quantite"], lu_le
    return None


def date_de_maj(portefeuille):
    """Date de la dernière mise à jour des lignes, ou None."""
    jour = lire_date(portefeuille.get("date_maj") or "")
    if isinstance(jour, datetime):
        return jour.date()
    return jour


def date_de_verification(portefeuille):
    """La dernière fois que la personne a dit « c'est à jour » : en changeant une ligne, ou avec « Rien n'a changé »."""
    maj = date_de_maj(portefeuille)
    confirme = lire_date(portefeuille.get("confirme_le") or "")
    if confirme is not None and (maj is None or confirme > maj):
        return confirme
    return maj
