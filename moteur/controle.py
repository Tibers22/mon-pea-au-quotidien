"""Le contrôle d'un portefeuille avant de l'enregistrer, d'où qu'il vienne.

L'IA recopie ce qu'elle voit (captures d'écran, photo, PDF, texte dicté) dans une
« fiche de lecture », sans rien compléter ni calculer. Ici, on recoupe : quantité ×
cours = valeur, somme des lignes = total affiché, nombre de lignes, lignes de la
dernière fois. Ce qui ne colle pas devient une question, et chaque question accepte
« je ne peux pas ». Rien n'est deviné en silence.

Le jumeau en JavaScript est tableau-de-bord/controle.js : mêmes règles, mêmes phrases.
"""

from datetime import date

from moteur.outils import date_courte, en_titres, euros_fr, euros_signes_fr, lire_date, lire_json, quantite_fr, simplifier
from moteur.portefeuille import (
    CHEMIN_COLONNES, ce_qui_manque, chercher_isin, completer_codes, enumerer, lire_nombre, niveau_de_suivi,
)

ORIGINES_EN_IMAGES = ["captures", "photo", "pdf"]  # une image peut en cacher une autre
CHAMPS_CHIFFRES = ["quantite", "pru", "cours", "valeur", "gain", "gain_pct"]
AGE_MAX_EN_JOURS = 45
PART_MINIMALE = 0.5  # en dessous, mieux vaut ne pas suivre le PEA que mal le suivre
ECART_D_HORAIRE = 0.05  # cours et valeur relevés à deux moments différents
ZONE_DU_PEA = [
    "AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "ES", "FI", "FR", "GR", "HR", "HU", "IE", "IS", "IT", "LI", "LT",
    "LU", "LV", "MT", "NL", "NO", "PL", "PT", "RO", "SE", "SI", "SK",
]

ENVOYER = {"valeur": "envoyer", "libelle": "J'envoie une autre capture ou un fichier"}
CORRIGER = {"valeur": "corriger", "libelle": "Je corrige à la main"}
IMPOSSIBLE = {"valeur": "impossible", "libelle": "Je ne peux pas"}


# ---------------------------------------------------------------- petits outils

def choix(valeur, libelle):
    """Une réponse possible à une question."""
    return {"valeur": valeur, "libelle": libelle}


def en_lignes(nombre):
    """1 devient « 1 ligne », 3 devient « 3 lignes »."""
    if nombre > 1:
        return f"{nombre} lignes"
    return f"{nombre} ligne"


def nom_lisible(ligne):
    """Le nom de la ligne, ou son code ISIN."""
    return ligne["nom"] or ligne["isin"] or "Ligne sans nom lisible"


def cle(ligne):
    """L'identifiant d'une ligne dans une question : « air-liquide », ou « ligne-3 » si son nom est illisible."""
    return ligne.get("cle") or simplifier(nom_lisible(ligne)).replace(" ", "-")


def meme_valeur(une, autre):
    """Deux lignes parlent de la même valeur : même code ISIN, sinon même nom."""
    if une.get("isin") and autre.get("isin"):
        return une["isin"] == autre["isin"]
    return simplifier(une["nom"]) == simplifier(autre["nom"])


def chercher_la_meme(ligne, lignes):
    """La ligne qui parle de la même valeur, ou None."""
    for autre in lignes:
        if meme_valeur(ligne, autre):
            return autre
    return None


def ecart_permis(valeur, quantite):
    """Ce que les arrondis de l'écran peuvent expliquer, en euros."""
    return max(1.0, valeur * 0.003, quantite * 0.006)


class Controle:
    """Ce qu'on accumule pendant le contrôle : questions ouvertes, remarques, et ce qui manque."""

    def __init__(self, reponses):
        self.reponses = reponses
        self.questions = []
        self.deja_demandees = []
        self.notes = []
        self.manque = []

    def demander(self, identifiant, constat, demande, possibles, manque=""):
        """Pose une question. Renvoie la réponse déjà donnée, ou « impossible » en attendant."""
        reponse = self.reponses.get(identifiant)
        permises = []
        for possible in possibles:
            permises.append(possible["valeur"])
        if reponse not in permises or reponse in ("envoyer", "corriger"):
            if identifiant not in self.deja_demandees:
                self.questions.append({"id": identifiant, "constat": constat, "demande": demande, "choix": possibles})
                self.deja_demandees.append(identifiant)
            reponse = "impossible"
        if reponse == "impossible" and manque and manque not in self.manque:
            self.manque.append(manque)
        return reponse


# ------------------------------------------------------- lire la fiche de l'IA

def lire_une_ligne(brute, controle):
    """Une ligne recopiée par l'IA. Un chiffre illisible devient un doute, jamais un zéro."""
    ligne = {
        "nom": " ".join(str(brute.get("nom") or "").split()), "isin": "", "code": str(brute.get("code") or "").strip().upper(),
        "date_achat": str(brute.get("date_achat") or ""), "doutes": {}, "cout": None, "a_estimer": False,
    }
    lu = str(brute.get("isin") or "").strip()
    ligne["isin"] = chercher_isin(lu) or chercher_isin(ligne["nom"])
    if lu and not ligne["isin"]:
        controle.notes.append(f"{ligne['nom'] or lu} : le code ISIN lu ({lu}) est faux, un caractère a dû être mal lu. Il est laissé de côté.")
    if isinstance(brute.get("doutes"), dict):
        for champ, raison in brute["doutes"].items():
            ligne["doutes"][champ] = str(raison).strip().rstrip(".")
    for champ in CHAMPS_CHIFFRES:
        contenu = brute.get(champ)
        nombre = lire_nombre(contenu)
        if nombre is None and contenu is not None and str(contenu).strip() != "":
            ligne["doutes"][champ] = f"« {str(contenu).strip()} » n'est pas un nombre lisible"
        if nombre is not None and nombre <= 0 and champ not in ("gain", "gain_pct"):
            if champ == "quantite":
                ligne["doutes"][champ] = f"« {str(contenu).strip()} » n'est pas une quantité possible"
            nombre = None
        ligne[champ] = nombre
    return ligne


def est_un_total(ligne, noms):
    """« Total » avec une quantité est une vraie ligne (l'ancien nom de TotalEnergies), pas une somme."""
    if simplifier(ligne["nom"]) not in noms or ligne["isin"] or ligne["pru"] is not None:
        return False
    return ligne["quantite"] is None and "quantite" not in ligne["doutes"]


def trier_les_lignes(lecture, affiche, controle):
    """Sépare les vraies lignes des espèces et du total. Renvoie les lignes, puis celles dont le nom est illisible."""
    reference = lire_json(CHEMIN_COLONNES)
    lignes = []
    anonymes = []
    especes = None
    for rang, brute in enumerate(lecture.get("lignes") or []):
        if not isinstance(brute, dict):
            continue
        ligne = lire_une_ligne(brute, controle)
        ligne["rangs"] = [rang]
        nom = simplifier(ligne["nom"])
        montant = ligne["valeur"]
        if montant is None:
            montant = ligne["quantite"]
        if nom in reference["lignes_especes"]:
            if montant is not None:
                especes = (especes or 0.0) + montant
        elif est_un_total(ligne, reference["lignes_total"]):
            if affiche["total"] is None:
                affiche["total"] = ligne["valeur"]
        elif ligne["nom"] or ligne["isin"]:
            lignes.append(ligne)
        elif ligne["doutes"] or chiffres_en_clair(ligne):
            ligne["cle"] = f"ligne-{rang + 1}"
            anonymes.append(ligne)
    if affiche["especes"] is None:
        affiche["especes"] = especes
    return lignes, anonymes


def lire_ce_qui_est_affiche(lecture):
    """Le nombre de lignes et les totaux écrits à l'écran, quand il y en a."""
    donne = lecture.get("affiche")
    if not isinstance(donne, dict):
        donne = {}
    affiche = {}
    for champ in ("lignes", "titres", "especes", "total"):
        affiche[champ] = lire_nombre(donne.get(champ))
    return affiche


# ---------------------------------------------- les lignes dont le nom est illisible

def chiffres_en_clair(ligne):
    """Ce qu'on a lu d'une ligne sans nom, pour que la personne la reconnaisse : « 3 titres, cours 128,22 € »."""
    morceaux = []
    if ligne["quantite"] is not None:
        morceaux.append(en_titres(ligne["quantite"]))
    for champ, mot in (("pru", "prix d'achat"), ("cours", "cours"), ("valeur", "valeur")):
        if ligne[champ] is not None:
            morceaux.append(f"{mot} {euros_fr(ligne[champ], 2)}")
    return ", ".join(morceaux)


def memes_chiffres(une, autre):
    """Vrai si deux lignes portent les mêmes chiffres : la même ligne, dont une capture a coupé le nom."""
    communs = 0
    for champ in ("quantite", "pru", "cours", "valeur"):
        if une[champ] is None or autre[champ] is None:
            continue
        if une[champ] != autre[champ]:
            return False
        communs += 1
    return communs >= 2 or (une["valeur"] is not None and une["valeur"] == autre["valeur"])


def ecarter_les_reperees(anonymes, lignes):
    """Une ligne coupée en haut d'une capture est souvent entière sur l'autre : on la reconnaît à ses chiffres."""
    restantes = []
    for anonyme in anonymes:
        jumelle = None
        for ligne in lignes + restantes:
            if jumelle is None and memes_chiffres(anonyme, ligne):
                jumelle = ligne
        if jumelle is None:
            restantes.append(anonyme)
        else:
            jumelle["rangs"] = jumelle["rangs"] + anonyme["rangs"]
    return restantes


def demander_les_noms_absents(anonymes, controle):
    """Une ligne sans nom ne peut pas être suivie, mais elle existe : on le dit et on demande laquelle c'est."""
    gardees = []
    for ligne in anonymes:
        chiffres = chiffres_en_clair(ligne)
        constat = "Une ligne n'a pas de nom lisible"
        manque = "le nom d'une ligne"
        if chiffres:
            constat += f" : {chiffres}"
            manque += f" ({chiffres})"
        if "nom" in ligne["doutes"]:
            constat += f" ({ligne['doutes']['nom']})"
        reponse = controle.demander(
            "nom:" + cle(ligne), constat + ".", "De quelle valeur s'agit-il ?",
            [CORRIGER, ENVOYER, choix("ignorer", "Ce n'est pas une ligne de mon PEA"), IMPOSSIBLE], manque,
        )
        if reponse != "ignorer":
            ligne["sans_nom_sur"] = True
            gardees.append(ligne)
    return gardees


def part_nommee(lignes):
    """La part des lignes lues dont on connaît le nom : en valeur quand on peut, sinon en nombre."""
    nommees = []
    for ligne in lignes:
        if not ligne.get("sans_nom_sur"):
            nommees.append(ligne)
    if len(nommees) == len(lignes):
        return 1.0
    somme, inconnues = somme_des_valeurs(lignes)
    if inconnues == 0 and somme > 0:
        return somme_des_valeurs(nommees)[0] / somme
    return len(nommees) / len(lignes)


# ------------------------------------------------------------ ligne par ligne

def reunir(lignes, origine, controle):
    """Réunit les lignes d'une même valeur : deux captures qui se recouvrent, ou deux achats."""
    reunies = []
    for ligne in lignes:
        jumelle = chercher_la_meme(ligne, reunies)
        if jumelle is None:
            reunies.append(ligne)
            continue
        rangs = jumelle["rangs"] + ligne["rangs"]
        if origine in ORIGINES_EN_IMAGES:
            reunir_deux_captures(jumelle, ligne, controle)
        else:
            additionner(jumelle, ligne)
            controle.notes.append(f"« {nom_lisible(jumelle)} » apparaissait deux fois : les deux lignes sont réunies.")
        jumelle["rangs"] = rangs
    return reunies


def additionner(ligne, autre):
    """Deux achats de la même valeur : on ajoute les quantités, le prix d'achat devient une moyenne."""
    connues = ligne["quantite"] is not None and autre["quantite"] is not None
    if connues:
        total = ligne["quantite"] + autre["quantite"]
        if ligne["pru"] is not None and autre["pru"] is not None:
            investi = ligne["quantite"] * ligne["pru"] + autre["quantite"] * autre["pru"]
            ligne["pru"] = round(investi / total, 4)
        else:
            ligne["pru"] = None
        ligne["quantite"] = total
    else:
        ligne["quantite"] = None
        ligne["pru"] = None
    for champ in ("valeur", "gain"):
        if ligne[champ] is not None and autre[champ] is not None:
            ligne[champ] += autre[champ]
        else:
            ligne[champ] = None
    ligne["gain_pct"] = None
    ligne["doutes"].update(autre["doutes"])


def reunir_deux_captures(ligne, autre, controle):
    """La même ligne vue sur deux captures : l'une complète l'autre. Si elles se contredisent, on demande."""
    if ligne["quantite"] is not None and autre["quantite"] is not None and ligne["quantite"] != autre["quantite"]:
        nom = nom_lisible(ligne)
        if tombe_juste(ligne) != tombe_juste(autre):
            if tombe_juste(autre):
                ligne.update(autre)
            controle.notes.append(
                f"{nom} : deux quantités lues sur deux captures. Je garde {quantite_fr(ligne['quantite'])}, la seule qui donne la valeur affichée."
            )
            return
        une = quantite_fr(ligne["quantite"])
        deux = en_titres(autre["quantite"])
        ensemble = en_titres(ligne["quantite"] + autre["quantite"])
        reponse = controle.demander(
            "double:" + cle(ligne), f"{nom} apparaît deux fois, avec {une} puis {deux}.",
            "Deux achats à additionner, ou une seule ligne mal lue ?",
            [
                choix("additionner", f"À additionner : {ensemble}"), choix("premiere", f"Une seule ligne : {en_titres(ligne['quantite'])}"),
                choix("seconde", f"Une seule ligne : {deux}"), IMPOSSIBLE,
            ],
        )
        if reponse == "additionner":
            additionner(ligne, autre)
        elif reponse == "seconde":
            ligne.update(autre)
        elif reponse == "impossible":
            ligne["douteuse"] = True
        return
    for champ in CHAMPS_CHIFFRES + ["isin", "code", "nom"]:
        if ligne[champ] in (None, ""):
            ligne[champ] = autre[champ]
            if champ in ligne["doutes"] and champ not in autre["doutes"]:
                del ligne["doutes"][champ]  # la deuxième capture a levé le doute


def quantite_calculee(valeur, cours):
    """Le nombre de titres d'après la valeur et le cours affichés. Entier si les centimes expliquent l'écart."""
    brute = valeur / cours
    entiere = float(int(brute + 0.5))
    if entiere >= 1 and abs(entiere * cours - valeur) <= ecart_permis(valeur, entiere):
        return entiere
    return round(brute, 4)


def tombe_juste(ligne):
    """Vrai si quantité × cours donne bien la valeur affichée."""
    connus = ligne["quantite"] is not None and ligne["cours"] is not None and ligne["valeur"] is not None
    return connus and ne_colle_pas(ligne) is None


def ne_colle_pas(ligne):
    """L'écart entre quantité × cours et la valeur affichée, en part de la valeur. None si tout va bien."""
    if ligne["quantite"] is None or ligne["cours"] is None or ligne["valeur"] is None:
        return None
    ecart = abs(ligne["quantite"] * ligne["cours"] - ligne["valeur"])
    if ecart <= ecart_permis(ligne["valeur"], ligne["quantite"]):
        return None
    return ecart / ligne["valeur"]


def corriger_si_tout_concorde(ligne, controle):
    """Quantité mal lue, mais la valeur, le gain et le prix d'achat désignent le même nombre : on le prend, et on le dit."""
    if ligne["gain"] is None or ligne["pru"] is None:
        return False
    vraie = quantite_calculee(ligne["valeur"], ligne["cours"])
    cout = ligne["valeur"] - ligne["gain"]
    if abs(vraie * ligne["pru"] - cout) > ecart_permis(ligne["valeur"], vraie):
        return False
    controle.notes.append(
        f"{nom_lisible(ligne)} : {en_titres(ligne['quantite'])} à l'écran, mais la valeur et le gain affichés donnent "
        f"{quantite_fr(vraie)}. Je garde {quantite_fr(vraie)}."
    )
    ligne["quantite"] = vraie
    ligne["doutes"].pop("quantite", None)
    return True


def verifier_les_quantites(lignes, controle):
    """Quantité × cours doit donner la valeur affichée. Une quantité absente se calcule parfois."""
    petits_ecarts = 0
    comparables = 0
    for ligne in lignes:
        if ligne["quantite"] is not None and ligne["cours"] is not None and ligne["valeur"] is not None:
            comparables += 1
        ecart = ne_colle_pas(ligne)
        if ecart is not None and ecart <= ECART_D_HORAIRE:
            petits_ecarts += 1
    decalage = petits_ecarts >= 3 and petits_ecarts * 2 > comparables
    if decalage:
        controle.notes.append("Cours et valeurs n'ont pas été affichés au même moment : de petits écarts sont acceptés.")

    for ligne in lignes:
        nom = nom_lisible(ligne)
        if ligne["quantite"] is None and ligne["cours"] is not None and ligne["valeur"] is not None:
            ligne["quantite"] = quantite_calculee(ligne["valeur"], ligne["cours"])
            ligne["doutes"].pop("quantite", None)
            controle.notes.append(
                f"{nom} : quantité absente de l'écran, calculée d'après la valeur et le cours : {quantite_fr(ligne['quantite'])}."
            )
            continue
        ecart = ne_colle_pas(ligne)
        if ecart is not None and not (decalage and ecart <= ECART_D_HORAIRE):
            if corriger_si_tout_concorde(ligne, controle):
                continue
            quantite = en_titres(ligne["quantite"])
            produit = euros_fr(ligne["quantite"] * ligne["cours"], 2)
            autre = quantite_calculee(ligne["valeur"], ligne["cours"])
            possibles = [choix("oui", f"C'est bien {quantite}")]
            if autre == int(autre):
                possibles.append(choix("calculee", f"C'est {en_titres(autre)}"))
            reponse = controle.demander(
                "valeur:" + cle(ligne),
                f"{nom} : {quantite} à {euros_fr(ligne['cours'], 2)}, soit {produit}, mais la valeur lue est {euros_fr(ligne['valeur'], 2)}.",
                "Un de ces chiffres est mal lu. Quelle est la bonne quantité ?", possibles + [CORRIGER, ENVOYER, IMPOSSIBLE],
            )
            if reponse == "calculee":
                ligne["quantite"] = autre
            if reponse == "impossible":
                ligne["douteuse"] = True
            continue
        if tombe_juste(ligne):
            ligne["doutes"].pop("quantite", None)  # le calcul tombe juste : le doute est levé
        if "quantite" in ligne["doutes"]:
            possibles = [CORRIGER, ENVOYER, IMPOSSIBLE]
            if ligne["quantite"] is not None:
                possibles = [choix("oui", f"C'est bien {quantite_fr(ligne['quantite'])}"), CORRIGER, ENVOYER, IMPOSSIBLE]
            reponse = controle.demander(
                "quantite:" + cle(ligne), f"{nom}, quantité : {ligne['doutes']['quantite']}.", "Quelle est la bonne quantité ?",
                possibles,
            )
            if reponse == "impossible":
                ligne["douteuse"] = True


def verifier_les_noms(lignes, controle):
    """Un nom à moitié lisible peut désigner une autre valeur : on demande toujours."""
    for ligne in lignes:
        if "nom" in ligne["doutes"]:
            reponse = controle.demander(
                "nom:" + cle(ligne), f"« {nom_lisible(ligne)} » : {ligne['doutes']['nom']}.", "De quelle valeur s'agit-il ?",
                [CORRIGER, ENVOYER, choix("oui", "Le nom est juste"), IMPOSSIBLE], f"le nom exact de « {nom_lisible(ligne)} »",
            )
            if reponse == "impossible":
                ligne["douteuse"] = True
                ligne["sans_nom_sur"] = True


def demander_les_quantites_absentes(lignes, anciennes, controle):
    """Beaucoup d'applications n'affichent que la valeur : une seule question pour toutes ces lignes."""
    sans = []
    avec_valeur = []
    deja_connues = 0
    for ligne in lignes:
        if ligne["quantite"] is not None or "quantite" in ligne["doutes"]:
            continue
        sans.append(ligne)
        if ligne["valeur"] is not None:
            avec_valeur.append(ligne)
        ancienne = chercher_la_meme(ligne, anciennes)
        if ancienne is not None and ancienne.get("quantite"):
            deja_connues += 1
    if not sans:
        return
    noms = []
    for ligne in sans:
        noms.append(nom_lisible(ligne))
    possibles = []
    if deja_connues == len(sans):
        possibles.append(choix("garder", "Les mêmes que la dernière fois"))
    possibles += [CORRIGER, ENVOYER]
    if avec_valeur:
        possibles.append(choix("estimer", "Estime-les avec la valeur affichée et le cours du jour"))
    possibles.append(choix("impossible", "Je ne peux pas : suis ces valeurs sans montants"))
    reponse = controle.demander(
        "quantites", f"Le nombre de titres n'est pas visible pour {enumerer(noms)}.", "Combien de titres pour chacune ?", possibles,
    )
    if reponse == "garder":
        for ligne in sans:
            ligne["quantite"] = chercher_la_meme(ligne, anciennes)["quantite"]
    if reponse == "estimer":
        for ligne in avec_valeur:
            ligne["a_estimer"] = True


def verifier_les_prix_d_achat(lignes, anciennes, controle):
    """Le prix d'achat se vérifie avec le gain affiché. Il reste facultatif."""
    repris = []
    absents = []
    for ligne in lignes:
        nom = nom_lisible(ligne)
        valeur = ligne["valeur"]
        if valeur is None and ligne["quantite"] is not None and ligne["cours"] is not None:
            valeur = ligne["quantite"] * ligne["cours"]
        cout = None
        if valeur is not None and ligne["gain"] is not None:
            cout = valeur - ligne["gain"]
        elif valeur is not None and ligne["gain_pct"] is not None and ligne["gain_pct"] > -100:
            cout = valeur / (1 + ligne["gain_pct"] / 100)
        if cout is not None and cout <= 0:
            cout = None

        ancienne = chercher_la_meme(ligne, anciennes)
        if ligne["pru"] is None and "pru" not in ligne["doutes"]:
            if cout is not None and ligne["quantite"] is not None:
                ligne["pru"] = round(cout / ligne["quantite"], 4)
            elif ancienne is not None and ancienne.get("pru") and ancienne.get("quantite") and ligne["quantite"] is not None:
                if ligne["quantite"] <= ancienne["quantite"]:  # vendre ne change pas le prix d'achat, racheter si
                    ligne["pru"] = ancienne["pru"]
                    repris.append(nom)
        if ligne["quantite"] is None:
            ligne["cout"] = cout

        constat = ""
        if ligne.get("douteuse"):
            continue
        if "pru" in ligne["doutes"]:
            constat = f"{nom}, prix d'achat : {ligne['doutes']['pru']}."
        elif ligne["pru"] is not None and cout is not None and ligne["quantite"] is not None:
            investi = ligne["quantite"] * ligne["pru"]
            if abs(investi - cout) > max(2.0, cout * 0.01, ligne["quantite"] * 0.006):
                constat = (
                    f"{nom} : avec un prix d'achat de {euros_fr(ligne['pru'], 2)}, le gain serait de {euros_signes_fr(valeur - investi, 2)}, "
                    f"mais l'écran affiche {euros_signes_fr(valeur - cout, 2)}."
                )
        elif ligne["pru"] is not None and ligne["cours"] is not None:
            rapport = ligne["cours"] / ligne["pru"]
            if rapport > 30 or rapport < 1 / 30:
                constat = f"{nom} : acheté {euros_fr(ligne['pru'], 2)} et coté {euros_fr(ligne['cours'], 2)}, l'écart est énorme."
        if constat:
            possibles = [CORRIGER]
            if ligne["pru"] is not None:
                possibles.append(choix("oui", f"C'est bien {euros_fr(ligne['pru'], 2)}"))
            possibles.append(choix("impossible", "Je ne peux pas : continue sans prix d'achat"))
            if controle.demander("prix:" + cle(ligne), constat, "Quel est le bon prix d'achat ?", possibles) == "impossible":
                ligne["prix_douteux"] = True
        elif ligne["pru"] is None and cout is None:
            absents.append(nom)
    if repris:
        controle.notes.append(f"Prix d'achat repris de la dernière fois pour {enumerer(repris)}.")
    if absents:
        controle.notes.append(f"Pas de prix d'achat pour {enumerer(absents)} : la plus-value ne sera pas affichée. Il reste facultatif.")


# ------------------------------------------------------------ vue d'ensemble

def verifier_l_enveloppe(lignes, controle):
    """Un titre américain ou suisse dans un PEA : c'est sans doute le relevé d'un autre compte."""
    etrangeres = []
    for ligne in lignes:
        if ligne["isin"] and ligne["isin"][:2] not in ZONE_DU_PEA:
            etrangeres.append(ligne)
    if not etrangeres:
        return lignes
    noms = []
    for ligne in etrangeres:
        noms.append(f"{nom_lisible(ligne)} ({ligne['isin'][:2]})")
    reponse = controle.demander(
        "enveloppe", f"{enumerer(noms)} : le code de ces titres vient d'un pays dont les actions n'entrent pas dans un PEA, en principe.",
        "Est-ce bien le relevé du PEA, et pas celui d'un compte-titres ?",
        [choix("oui", "Oui, c'est mon PEA"), ENVOYER, choix("retirer", "Retire ces lignes"), choix("impossible", "Je ne sais pas")],
    )
    if reponse != "retirer":
        return lignes
    gardees = []
    for ligne in lignes:
        if ligne not in etrangeres:
            gardees.append(ligne)
    return gardees


def somme_des_valeurs(lignes):
    """La somme des lignes, et le nombre de lignes dont la valeur est inconnue."""
    somme = 0.0
    inconnues = 0
    for ligne in lignes:
        if ligne["valeur"] is not None:
            somme += ligne["valeur"]
        elif ligne["quantite"] is not None and ligne["cours"] is not None:
            somme += ligne["quantite"] * ligne["cours"]
        else:
            inconnues += 1
    return somme, inconnues


def ecart_avec_le_total(affiche, somme):
    """Ce qui manque pour arriver au total affiché. Le total compte parfois les espèces, parfois non."""
    if affiche["titres"] is not None:
        return affiche["titres"], affiche["titres"] - somme
    if affiche["total"] is None:
        return None, None
    ecart = affiche["total"] - somme
    if affiche["especes"] is not None and abs(ecart - affiche["especes"]) < abs(ecart):
        ecart -= affiche["especes"]
    return affiche["total"], ecart


def verifier_que_tout_y_est(lignes, lecture, affiche, controle):
    """Compare avec le nombre de lignes et le total affichés. Renvoie (vérifié, part lue)."""
    lues = len(lignes)
    somme, inconnues = somme_des_valeurs(lignes)
    total, ecart = ecart_avec_le_total(affiche, somme)
    constats = []
    manque = ""
    part = 1.0
    verifie = False
    if affiche["lignes"] is not None and affiche["lignes"] >= 1:
        annoncees = int(affiche["lignes"])
        verifie = annoncees == lues
        part = min(part, lues / annoncees)
        if annoncees > lues:
            constats.append(f"l'écran annonce {en_lignes(annoncees)}, j'en lis {lues}")
            manque = f"{en_lignes(annoncees - lues)} sur {annoncees}"
        elif annoncees < lues:
            constats.append(f"l'écran annonce {en_lignes(annoncees)}, j'en lis {lues}")
            manque = "une explication sur le nombre de lignes"
    if total is not None and total > 0:
        marge = max(2.0, total * 0.005)
        # Le total et les lignes n'ont pas toujours la même heure, d'où la marge. Mais s'il manque aussi une ligne
        # au compte, un petit écart est sans doute cette ligne : on ne le laisse pas passer.
        une_ligne_manque = affiche["lignes"] is not None and int(affiche["lignes"]) > lues and ecart > 2.0
        if abs(ecart) <= marge and inconnues == 0 and not une_ligne_manque:
            verifie = True
            constats = []  # le compte est bon en euros : le nombre annoncé parlait d'autre chose
            manque = ""
            part = 1.0
        elif (ecart > marge or une_ligne_manque) and inconnues == 0:
            part = min(part, somme / total)
            constats.append(f"les lignes lues font {euros_fr(somme, 2)}, il manque {euros_fr(ecart, 2)} pour arriver au total affiché")
            manque = f"des lignes pour environ {euros_fr(ecart)}"
        elif ecart < -marge:
            constats.append(f"les lignes lues font {euros_fr(somme, 2)}, soit {euros_fr(-ecart, 2)} de plus que le total affiché")
            manque = f"une explication sur {euros_fr(-ecart)} en trop"
    if not constats and not verifie and lues and lecture.get("origine") in ORIGINES_EN_IMAGES:
        constats.append(f"je lis {en_lignes(lues)}, mais rien à l'écran ne permet de vérifier que tout y est")
        manque = "la certitude que toutes les lignes y sont"
        demande = "Est-ce que tout y est ?"
        possibles = [choix("oui", "Oui, tout y est"), ENVOYER, choix("impossible", "Je ne sais pas")]
    else:
        demande = "Manque-t-il une ligne, ou un chiffre est-il mal lu ?"
        possibles = [ENVOYER, CORRIGER, choix("oui", "Le compte est bon quand même"), IMPOSSIBLE]
        if ecart is not None and ecart > 0 and affiche["especes"] is None and affiche["titres"] is None:
            possibles.insert(0, choix("especes", f"Ces {euros_fr(ecart, 2)} sont les espèces, pas encore investies"))
    if constats:
        constat = " ; ".join(constats) + "."
        reponse = controle.demander("complet", constat[0].upper() + constat[1:], demande, possibles, manque)
        if reponse == "especes":
            affiche["especes"] = round(ecart, 2)
        if reponse in ("oui", "especes"):
            return True, 1.0
        return False, part
    return verifie or lecture.get("origine") not in ORIGINES_EN_IMAGES, part


def verifier_qu_il_est_vide(affiche, controle):
    """Aucune ligne lue. Vrai si le PEA est vraiment vide : l'écran le dit, ou la personne le confirme.

    Un écran qui ne montre que des espèces ne suffit pas : les titres sont parfois sur une autre page.
    """
    if affiche["lignes"] == 0 or affiche["titres"] == 0 or controle.reponses.get("complet") == "especes":
        return True
    if affiche["especes"] is None:
        controle.manque.append("les lignes du PEA")
        return False
    reponse = controle.demander(
        "vide", f"Je ne vois aucune ligne, seulement {euros_fr(affiche['especes'], 2)} d'espèces.", "Ton PEA est-il vide pour l'instant ?",
        [choix("oui", "Oui, je n'ai encore rien acheté"), ENVOYER, IMPOSSIBLE], "les lignes du PEA",
    )
    return reponse == "oui"


def verifier_l_illisible(lecture, controle):
    """Ce que l'IA n'a pas réussi à lire, avec ses mots."""
    passages = []
    for passage in lecture.get("illisible") or []:
        if str(passage).strip():
            passages.append(str(passage).strip().rstrip("."))
    if passages:
        controle.demander(
            "illisible", "Illisible : " + " ; ".join(passages) + ".", "Cette partie peut-elle être renvoyée, ou tapée ?",
            [ENVOYER, CORRIGER, choix("oui", "Ce n'est pas une ligne de mon PEA"), IMPOSSIBLE], "ce qui est illisible sur les images",
        )


def verifier_la_date(lecture, jour, controle):
    """Un vieux relevé peut être juste, mais il faut le demander."""
    releve = lire_date(lecture.get("date") or "")
    if releve is None or (jour - releve).days <= AGE_MAX_EN_JOURS:
        return
    controle.demander(
        "date", f"Ce relevé date du {date_courte(releve)} {releve.year}.", "Des achats ou des ventes depuis ?",
        [choix("oui", "Rien n'a changé depuis"), CORRIGER, ENVOYER, IMPOSSIBLE], f"ce qui a changé depuis le {date_courte(releve)} {releve.year}",
    )


def comparer_a_la_derniere_fois(lignes, anciennes, tout_y_est, controle):
    """Ce qui a changé. Une ligne disparue est vendue si tout y est, sinon on demande."""
    changements = []
    for ligne in lignes:
        ancienne = chercher_la_meme(ligne, anciennes)
        if ancienne is None:
            if anciennes:
                texte = f"Nouvelle ligne : {nom_lisible(ligne)}"
                if ligne["quantite"] is not None:
                    texte += f", {en_titres(ligne['quantite'])}"
                changements.append(texte)
            continue
        if not ligne["code"]:
            ligne["code"] = ancienne.get("code") or ""
        avant = ancienne.get("quantite")
        apres = ligne["quantite"]
        if avant and apres and avant != apres:
            changements.append(f"{nom_lisible(ligne)} : {en_titres(avant)} avant, {quantite_fr(apres)} maintenant")
            rapport = max(avant, apres) / min(avant, apres)
            if rapport >= 9 and (ligne["cours"] is None or ligne["valeur"] is None) and not ligne.get("douteuse"):
                reponse = controle.demander(
                    "saut:" + cle(ligne), f"{nom_lisible(ligne)} passe de {quantite_fr(avant)} à {en_titres(apres)}.",
                    "Est-ce juste (gros achat, division du titre), ou une virgule est-elle mal lue ?",
                    [choix("oui", "C'est juste"), CORRIGER, IMPOSSIBLE],
                )
                if reponse == "impossible":
                    ligne["douteuse"] = True

    disparues = []
    for ancienne in anciennes:
        if chercher_la_meme(ancienne, lignes) is None:
            disparues.append(ancienne)
    if not disparues:
        return changements
    noms = []
    for ancienne in disparues:
        noms.append(nom_lisible(ancienne))
    reponse = "oui"
    if not tout_y_est:
        reponse = controle.demander(
            "disparues", f"Présentes la dernière fois, absentes cette fois : {enumerer(noms)}.", "Vendues, ou une capture manque-t-elle ?",
            [choix("oui", "Vendues"), ENVOYER, choix("garder", "Garde-les comme avant"), IMPOSSIBLE],
            f"ce que sont devenues ces lignes : {enumerer(noms)}",
        )
    if reponse == "garder":
        for ancienne in disparues:
            lignes.append(ligne_gardee(ancienne))
    else:
        for nom in noms:
            changements.append(f"{nom} n'y est plus")
    return changements


def ligne_gardee(ancienne):
    """Une ligne reprise telle quelle du portefeuille précédent."""
    ligne = {
        "nom": ancienne.get("nom") or "", "isin": ancienne.get("isin") or "", "code": ancienne.get("code") or "",
        "date_achat": ancienne.get("date_achat") or "", "doutes": {}, "cout": None, "a_estimer": False, "rangs": [],
        "cours": None, "valeur": None, "gain": None, "gain_pct": None,
    }
    ligne["quantite"] = ancienne.get("quantite")
    ligne["pru"] = ancienne.get("pru")
    return ligne


# ----------------------------------------------------------------- le bilan

def ligne_rangee(ligne):
    """La ligne telle qu'elle sera enregistrée : un chiffre douteux n'y entre pas."""
    quantite = ligne["quantite"]
    pru = ligne["pru"]
    a_estimer = ligne["a_estimer"]
    if ligne.get("douteuse"):
        quantite = None
        pru = None
        a_estimer = False
    if ligne.get("prix_douteux"):
        pru = None
    rangee = {
        "nom": ligne["nom"], "isin": ligne["isin"], "code": ligne["code"], "quantite": quantite, "pru": pru,
        "cours_fichier": ligne["cours"], "valeur_fichier": ligne["valeur"], "date_achat": ligne["date_achat"],
    }
    if a_estimer:
        rangee["a_estimer"] = True
        rangee["cout"] = ligne["cout"]
    return rangee


CONCLUSIONS = {
    "complet": "Rien ne manque : le PEA peut être suivi en entier.",
    "partiel": "Suivi partiel : la newsletter suivra ce qui est connu et rappellera ce qui manque.",
    "noms": "Suivi des noms seulement : cours et actualité de ces valeurs, sans poids ni montants.",
    "aucun": "Pas assez d'informations : la newsletter fera comme si tu n'avais pas de PEA, jusqu'à ce que tu en donnes plus.",
    "vide": "Ton PEA n'a encore aucune ligne : la newsletter le suivra dès ton premier achat.",
}


def controler(lecture, ancien=None, jour=None):
    """Contrôle une fiche de lecture. Renvoie les lignes, les questions, les remarques et le suivi possible.

    « suivi » dit où on en est si on s'arrête là : une question sans réponse compte comme « je ne peux pas ».
    """
    if jour is None:
        jour = date.today()
    anciennes = []
    if ancien is not None and ancien.get("origine") != "exemple":
        anciennes = ancien.get("lignes") or []
    reponses = lecture.get("reponses")
    if not isinstance(reponses, dict):
        reponses = {}
    controle = Controle(reponses)
    origine = lecture.get("origine") or "texte"

    affiche = lire_ce_qui_est_affiche(lecture)
    lignes, anonymes = trier_les_lignes(lecture, affiche, controle)
    completer_codes(lignes)
    lignes = reunir(lignes, origine, controle)
    anonymes = demander_les_noms_absents(ecarter_les_reperees(anonymes, lignes), controle)
    lignes = verifier_l_enveloppe(lignes, controle)
    verifier_les_noms(lignes, controle)
    verifier_les_quantites(lignes, controle)
    tout_y_est, part = verifier_que_tout_y_est(lignes + anonymes, lecture, affiche, controle)
    part *= part_nommee(lignes + anonymes)
    verifier_l_illisible(lecture, controle)
    demander_les_quantites_absentes(lignes, anciennes, controle)
    verifier_les_prix_d_achat(lignes, anciennes, controle)
    changements = comparer_a_la_derniere_fois(lignes, anciennes, tout_y_est and not anonymes, controle)
    verifier_la_date(lecture, jour, controle)

    rangees = []
    a_completer = []
    cles = []
    rangs = []
    toutes = lignes + anonymes
    for ligne in toutes:
        cles.append(cle(ligne))
        rangs.append(ligne["rangs"])
        if ligne.get("sans_nom_sur"):
            continue
        rangee = ligne_rangee(ligne)
        rangees.append(rangee)
        if not rangee["code"]:
            a_completer.append(nom_lisible(ligne))
    vide = False
    if not rangees and not controle.manque and lecture.get("suivi") != "aucun":
        vide = verifier_qu_il_est_vide(affiche, controle)
    suivi = niveau_de_suivi({"lignes": rangees, "manque": controle.manque})
    if suivi != "aucun" and part < PART_MINIMALE and lecture.get("suivi") != "partiel":
        suivi = "aucun"
    if lecture.get("suivi") == "aucun":
        suivi = "aucun"
    conclusion = CONCLUSIONS[suivi]
    if vide:
        conclusion = CONCLUSIONS["vide"]
    return {
        "lignes": rangees, "lues": resumer_les_lignes(toutes), "cles": cles, "rangs": rangs,  # rangs : les lignes de la fiche d'où vient chacune
        "especes": affiche["especes"], "questions": controle.questions,
        "notes": controle.notes, "changements": changements, "manque": controle.manque,
        "manque_en_clair": ce_qui_manque({"lignes": rangees, "manque": controle.manque}), "suivi": suivi, "vide": vide,
        "conclusion": conclusion, "a_completer": a_completer, "origine": origine, "date": str(lecture.get("date") or ""),
    }


def resumer_les_lignes(lignes):
    """Ce qui a été lu, en clair, pour que la personne relise : « Air Liquide : 15 titres, achetés 170,10 € »."""
    textes = []
    for ligne in lignes:
        texte = nom_lisible(ligne)
        if ligne.get("cle"):
            textes.append(f"{texte} : {chiffres_en_clair(ligne) or 'aucun chiffre lu'}")
            continue
        if ligne["quantite"] is not None:
            texte += f" : {en_titres(ligne['quantite'])}"
            if ligne["pru"] is not None:
                texte += f", acheté{'s' if ligne['quantite'] >= 2 else ''} {euros_fr(ligne['pru'], 2)}"
        elif ligne["valeur"] is not None:
            texte += f" : {euros_fr(ligne['valeur'], 2)}, nombre de titres inconnu"
        else:
            texte += " : nombre de titres inconnu"
        if ligne.get("douteuse"):
            texte += " (à confirmer)"
        textes.append(texte)
    return textes


def fiche_depuis_un_fichier(portefeuille, texte=False):
    """Met un fichier de courtier, déjà lu par portefeuille.py, sous la forme d'une fiche de lecture."""
    lignes = []
    for ligne in portefeuille["lignes"]:
        lignes.append({
            "nom": ligne["nom"], "isin": ligne["isin"], "code": ligne["code"], "quantite": ligne["quantite"], "pru": ligne["pru"],
            "cours": ligne.get("cours_fichier"), "valeur": ligne.get("valeur_fichier"), "date_achat": ligne.get("date_achat", ""),
        })
    origine = "fichier"
    if texte:
        origine = "texte"
    return {
        "origine": origine, "date": "", "lignes": lignes, "illisible": [],
        "affiche": {"especes": portefeuille.get("especes"), "total": portefeuille.get("total_fichier")},
    }
