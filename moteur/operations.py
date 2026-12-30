"""Un achat, une vente, un versement : la personne dit ce qu'elle a fait, le programme refait les calculs.

« J'ai acheté 5 Air Liquide à 172 € » suffit. La quantité, le prix d'achat moyen et les espèces
sont recalculés ici, jamais par l'IA. Les opérations sont gardées avec le portefeuille : revenir
à une version précédente les annule aussi.

Ce module a un jumeau dans tableau-de-bord/operations.js : change les deux.
"""

import copy

from moteur.outils import (
    ErreurClaire, date_courte, en_titres, euros_fr, lire_date, nombre_fr, prix_fr, quantite_fr, simplifier,
)
from moteur.portefeuille import completer_codes, dernier_prix_connu, lire_nombre, pea_vide

# Ce qu'il faut dire pour chaque opération.
CHAMPS = {
    "achat": ["nom", "quantite", "prix"],
    "vente": ["nom", "quantite"],
    "versement": ["montant"],
    "retrait": ["montant"],
    "dividende": ["nom", "montant"],
    "division": ["nom", "facteur"],
    "gratuites": ["nom", "quantite"],
    "correction": ["nom"],
}
SUR_UNE_LIGNE = ["achat", "vente", "division", "gratuites", "correction"]
EN_CLAIR = {
    "nom": "le nom de la valeur", "quantite": "le nombre de titres", "prix": "le prix d'un titre",
    "montant": "le montant", "facteur": "le nombre de titres reçus pour un ancien",
}
OPERATIONS_MAX = 150  # plus d'une année d'achats, de versements et de dividendes
ECART_SUSPECT = 0.30
PLAFOND_LE_PLUS_HAUT = 225000  # PEA et PEA-PME réunis
DIVIDENDE_SUSPECT = 0.20  # un dividende qui dépasse 20 % de la valeur de la ligne : sans doute une faute de frappe


def lire_operation(brute, jour):
    """Range une opération et vérifie qu'il ne manque rien."""
    genre = str(brute.get("genre") or "").strip().lower()
    if genre not in CHAMPS:
        raise ErreurClaire(f"« {genre} » n'est pas une opération connue : " + ", ".join(CHAMPS) + ".")
    operation = {
        "genre": genre, "nom": str(brute.get("nom") or "").strip(), "code": str(brute.get("code") or "").strip().upper(),
        "date": str(brute.get("date") or jour.isoformat()), "frais": lire_nombre(brute.get("frais")) or 0.0,
    }
    for champ in ("quantite", "prix", "montant", "facteur"):
        operation[champ] = lire_nombre(brute.get(champ))
    operation["tout"] = genre == "vente" and simplifier(brute.get("quantite") or "") in ("tout", "tous", "toutes")
    for champ in CHAMPS[genre]:
        if operation[champ] in ("", None) and not (champ == "quantite" and operation["tout"]):
            raise ErreurClaire(f"Il manque {EN_CLAIR[champ]}.")
    if genre == "correction" and operation["quantite"] is None and operation["prix"] is None and not operation["code"]:
        raise ErreurClaire("Il manque ce qu'il faut corriger : le nombre de titres, le prix d'achat ou le code de cotation.")
    for champ in ("quantite", "prix", "montant", "facteur"):
        a_retirer = genre == "correction" and champ == "quantite" and operation[champ] == 0
        if operation[champ] is not None and operation[champ] <= 0 and not a_retirer:
            raise ErreurClaire(f"Vérifie {EN_CLAIR[champ]} : il doit être plus grand que zéro.")
    if operation["frais"] < 0:
        raise ErreurClaire("Les frais ne peuvent pas être négatifs.")
    faite_le = lire_date(operation["date"])
    if faite_le is None:
        raise ErreurClaire("La date s'écrit AAAA-MM-JJ.")
    if faite_le > jour:
        raise ErreurClaire("Cette date est dans le futur.")
    operation["date"] = faite_le.isoformat()
    return operation


def code_connu(nom):
    """Le code de cotation d'une valeur du dossier « donnees », ou une chaîne vide."""
    valeur = {"nom": nom, "isin": "", "code": ""}
    completer_codes([valeur])
    return valeur["code"]


def contient_les_mots(texte, morceau):
    """Vrai si « air liquide » se trouve, en mots entiers, dans « air liquide sa »."""
    return morceau != "" and f" {morceau} " in f" {texte} "


def trouver_la_ligne(portefeuille, operation):
    """La ligne concernée : même code, même symbole, même nom, ou un seul nom proche de celui qu'on a donné.

    Un achat est plus strict : « BNP Paribas », l'action, n'est pas l'ETF « BNP Paribas Easy S&P 500 ».
    """
    cherche = simplifier(operation["nom"])
    code = operation["code"]
    if code == "" or operation["genre"] == "correction":
        code = code_connu(operation["nom"])
    proches = []
    for ligne in portefeuille["lignes"]:
        nom = simplifier(ligne["nom"])
        symbole = simplifier(ligne["code"].split(":")[-1])
        if code and code == ligne["code"]:
            return ligne
        if nom == cherche or (symbole and symbole == cherche) or (ligne["isin"] and simplifier(ligne["isin"]) == cherche):
            return ligne
        if operation["genre"] == "achat" and code:
            continue
        if (len(cherche) >= 3 and cherche in nom) or (operation["genre"] != "achat" and contient_les_mots(cherche, nom)):
            proches.append(ligne)
    if len(proches) == 1:
        return proches[0]
    if len(proches) > 1:
        noms = []
        for ligne in proches:
            noms.append(ligne["nom"])
        raise ErreurClaire(f"« {operation['nom']} » peut désigner plusieurs lignes : " + ", ".join(noms) + ".")
    return None


def ligne_voisine(portefeuille, operation):
    """Pour un achat : une ligne dont le nom entier est dans celui qu'on a donné. Peut-être la même valeur, peut-être pas."""
    if operation["code"] or code_connu(operation["nom"]):
        return None
    for ligne in portefeuille["lignes"]:
        if contient_les_mots(simplifier(operation["nom"]), simplifier(ligne["nom"])):
            return ligne
    return None


def deja_faite(operation, ligne, portefeuille):
    """Vrai si la même opération est déjà notée ce jour-là : la personne l'a peut-être racontée deux fois."""
    nom = operation["nom"]
    if ligne is not None:
        nom = ligne["nom"]
    for ancienne in portefeuille["operations"]:
        if ancienne.get("genre") != operation["genre"] or ancienne.get("date") != operation["date"]:
            continue
        pareille = simplifier(ancienne.get("nom") or "") == simplifier(nom)
        for champ in ("quantite", "prix", "montant", "facteur"):
            if (ancienne.get(champ) or None) != (operation[champ] or None):
                pareille = False
        if pareille:
            return True
    return False


def doute_sur(operation, ligne, portefeuille, cours):
    """Ce qui paraît étrange, à confirmer avant d'enregistrer. Une chaîne vide si tout va bien."""
    genre = operation["genre"]
    if deja_faite(operation, ligne, portefeuille):
        return "La même opération est déjà notée ce jour-là. C'en est bien une deuxième ?"
    if genre == "achat" and not portefeuille["lignes"] and not pea_vide(portefeuille):
        return "Aucune ligne n'est enregistrée. Est-ce le premier achat de ce PEA ? S'il contient déjà d'autres valeurs, il faut d'abord les donner."
    if genre == "achat" and ligne is None:
        voisine = ligne_voisine(portefeuille, operation)
        if voisine is not None:
            return f"« {operation['nom']} » est-elle une nouvelle valeur, ou la ligne « {voisine['nom']} » déjà en place ? Si c'est la même, reprends son nom exact."
    if genre in ("achat", "vente") and operation["prix"] is not None and cours:
        quantite = operation["quantite"]
        if quantite is not None and quantite >= 2 and abs(operation["prix"] / (cours * quantite) - 1) <= 0.15:
            return (
                f"{prix_fr(operation['prix'])} ressemble au prix des {quantite_fr(quantite)} titres ensemble, "
                f"soit {prix_fr(operation['prix'] / quantite)} chacun. Il faut le prix d'un seul titre."
            )
        if abs(operation["prix"] / cours - 1) > ECART_SUSPECT:
            return f"Le dernier cours connu est de {prix_fr(cours)}, et le prix donné de {prix_fr(operation['prix'])}. Une virgule mal placée ?"
    if genre == "dividende" and cours and ligne is not None and ligne["quantite"] is not None:
        if operation["montant"] > cours * ligne["quantite"] * DIVIDENDE_SUSPECT:
            return f"{prix_fr(operation['montant'])}, c'est beaucoup pour cette ligne, qui vaut environ {euros_fr(cours * ligne['quantite'])}. Une virgule mal placée ?"
    lu_le = portefeuille.get("lu_le") or ""
    if genre in ("achat", "vente", "gratuites", "division") and lu_le and operation["date"] < lu_le and ligne is not None:
        return f"Le portefeuille a été relu en entier le {date_courte(lire_date(lu_le))}, après cette opération. Elle y est peut-être déjà comptée."
    return ""


def doute_sur_le_plafond(montant, versements, plafond):
    """Une banque refuse un versement au-dessus du plafond. Si le total le dépasse, un des chiffres est donc faux."""
    if versements is None or versements + montant <= plafond:
        return ""
    return (
        f"Avec ce versement, le total serait de {euros_fr(versements + montant)}, au-dessus du plafond de {euros_fr(plafond)}. "
        f"Le total déjà noté ({euros_fr(versements)}) ou le plafond choisi est sans doute faux."
    )


def bouger_les_especes(portefeuille, montant):
    """Ajoute ou retire des espèces. En dessous de zéro, le montant noté était périmé : on ne le connaît plus."""
    if portefeuille["especes"] is None:
        return
    nouvelles = round(portefeuille["especes"] + montant, 2)
    portefeuille["especes"] = nouvelles if nouvelles >= 0 else None


def acheter(portefeuille, operation, ligne):
    """Ajoute des titres. Le prix d'achat devient la moyenne, frais compris."""
    quantite = operation["quantite"]
    cout = quantite * operation["prix"] + operation["frais"]
    nouvelle = ligne is None
    if nouvelle:
        ligne = {
            "nom": operation["nom"], "isin": "", "code": operation["code"], "quantite": quantite, "pru": round(cout / quantite, 4),
            "cours_fichier": operation["prix"], "valeur_fichier": None, "date_achat": operation["date"],
        }
        completer_codes([ligne])
        portefeuille["lignes"].append(ligne)
    else:
        if ligne["quantite"] is not None:
            if ligne["pru"] is not None:
                ligne["pru"] = round((ligne["quantite"] * ligne["pru"] + cout) / (ligne["quantite"] + quantite), 4)
            ligne["quantite"] = round(ligne["quantite"] + quantite, 6)
        ligne["valeur_fichier"] = None
    bouger_les_especes(portefeuille, -cout)
    phrase = f"achat de {en_titres(quantite)} {ligne['nom']} à {prix_fr(operation['prix'])}"
    if nouvelle:
        phrase += ", nouvelle ligne"
    elif ligne["quantite"] is not None:
        phrase += f", soit {en_titres(ligne['quantite'])} en tout"
        if ligne["pru"] is not None:
            phrase += f" au prix moyen de {prix_fr(ligne['pru'])}"
    return ligne, phrase


def vendre(portefeuille, operation, ligne):
    """Retire des titres. Le prix d'achat moyen ne change pas, et on calcule la plus-value réalisée."""
    if ligne is None:
        raise ErreurClaire(f"« {operation['nom']} » n'est pas dans le portefeuille.")
    if operation["tout"]:
        operation["quantite"] = ligne["quantite"]
        if ligne["quantite"] is None:  # on ne sait pas combien de titres sont partis, donc pas combien d'argent est entré
            portefeuille["especes"] = None
            portefeuille["lignes"].remove(ligne)
            return ligne, f"vente de toute la ligne {ligne['nom']}"
    quantite = operation["quantite"]
    if ligne["quantite"] is not None and quantite > ligne["quantite"] + 0.000001:
        raise ErreurClaire(
            f"Vente de {en_titres(quantite)} {ligne['nom']}, mais le portefeuille n'en compte que {quantite_fr(ligne['quantite'])}. "
            "Il faut d'abord le mettre à jour."
        )
    if operation["prix"] is None:
        portefeuille["especes"] = None  # sans le prix de vente, les espèces ne sont plus connues
    else:
        bouger_les_especes(portefeuille, quantite * operation["prix"] - operation["frais"])
        if ligne["pru"] is not None:
            operation["gain"] = round((operation["prix"] - ligne["pru"]) * quantite - operation["frais"], 2)
    phrase = f"vente de {en_titres(quantite)} {ligne['nom']}"
    if operation["prix"] is not None:
        phrase += f" à {prix_fr(operation['prix'])}"
    if ligne["quantite"] is not None:
        reste = round(ligne["quantite"] - quantite, 6)
        if reste <= 0:
            portefeuille["lignes"].remove(ligne)
            return ligne, phrase + ", il n'en reste plus"
        ligne["quantite"] = reste
        phrase += f", il en reste {quantite_fr(reste)}"
    ligne["valeur_fichier"] = None
    return ligne, phrase


def multiplier(portefeuille, ligne, facteur, jour):
    """Une division, un regroupement ou des actions gratuites : plus de titres, chacun vaut moins, le total ne bouge pas."""
    if ligne["quantite"] is not None:
        ligne["quantite"] = round(ligne["quantite"] * facteur, 6)
    for champ in ("pru", "cours_fichier", "cours_connu"):
        if ligne.get(champ) is not None:
            ligne[champ] = round(ligne[champ] / facteur, 4)
    if ligne["code"]:
        # L'historique des cours sera divisé d'autant : sans ça, la courbe du PEA s'effondrerait.
        portefeuille["divisions"].append({"code": ligne["code"], "facteur": round(facteur, 6), "date": jour})


def diviser(portefeuille, operation, ligne):
    """« Un titre devient deux » : facteur 2. Dix titres regroupés en un : facteur 0,1. Facteur 1 : ce n'en était pas une."""
    if ligne is None:
        raise ErreurClaire(f"« {operation['nom']} » n'est pas dans le portefeuille.")
    facteur = operation["facteur"]
    avant = ligne["quantite"]
    multiplier(portefeuille, ligne, facteur, operation["date"])
    if facteur == 1:
        return ligne, f"{ligne['nom']} : ce n'est pas une division du titre, le cours a vraiment bougé"
    if facteur > 1:
        phrase = f"division du titre {ligne['nom']} : un ancien en donne {nombre_fr(facteur, 0) if facteur == int(facteur) else nombre_fr(facteur, 2)}"
    else:
        phrase = f"regroupement du titre {ligne['nom']} : {nombre_fr(1 / facteur, 0)} anciens en donnent un"
    if avant is not None:
        phrase += f", soit {en_titres(ligne['quantite'])}"
    return ligne, phrase


def recevoir_des_gratuites(portefeuille, operation, ligne):
    """Des actions offertes : la quantité monte, le prix moyen baisse, le coût total reste le même."""
    if ligne is None:
        raise ErreurClaire(f"« {operation['nom']} » n'est pas dans le portefeuille.")
    if ligne["quantite"] is None:
        raise ErreurClaire(f"Le nombre de titres {ligne['nom']} n'est pas connu : il faut d'abord le donner.")
    facteur = (ligne["quantite"] + operation["quantite"]) / ligne["quantite"]
    operation["facteur"] = round(facteur, 6)
    multiplier(portefeuille, ligne, facteur, operation["date"])
    return ligne, f"actions gratuites {ligne['nom']} : {en_titres(operation['quantite'])} de plus, soit {en_titres(ligne['quantite'])}"


def corriger(portefeuille, operation, ligne):
    """Un chiffre mal lu : la bonne valeur remplace l'ancienne. Zéro titre : la ligne n'a jamais existé."""
    if ligne is None:
        raise ErreurClaire(f"« {operation['nom']} » n'est pas dans le portefeuille.")
    if operation["quantite"] == 0:
        portefeuille["lignes"].remove(ligne)
        return ligne, f"ligne {ligne['nom']} retirée, elle n'est pas dans le PEA"
    morceaux = []
    if operation["quantite"] is not None:
        ligne["quantite"] = operation["quantite"]
        ligne["valeur_fichier"] = None
        for champ in ("estimee", "a_estimer", "cout"):
            ligne.pop(champ, None)
        morceaux.append(en_titres(operation["quantite"]))
    if operation["prix"] is not None:
        ligne["pru"] = operation["prix"]
        morceaux.append(f"prix d'achat moyen de {prix_fr(operation['prix'])}")
    if operation["code"]:
        ligne["code"] = operation["code"]
        morceaux.append(f"code {operation['code']}")
    return ligne, f"correction : {ligne['nom']}, " + ", ".join(morceaux)


def appliquer(portefeuille, brute, jour, cours=None, confirme=False):
    """Applique une opération à une copie du portefeuille. Renvoie (portefeuille, opération, phrase, doute).

    Avec un doute, rien n'est changé : il faut le lever, puis recommencer avec confirme=True.
    « cours » est le dernier cours connu de la valeur, en euros, ou None.
    """
    nouveau = copy.deepcopy(portefeuille)
    for champ in ("operations", "divisions"):
        if not isinstance(nouveau.get(champ), list):
            nouveau[champ] = []
    operation = lire_operation(brute, jour)
    genre = operation["genre"]
    if nouveau.get("suivi") == "aucun" and nouveau["lignes"] and genre in SUR_UNE_LIGNE:
        raise ErreurClaire("Ce PEA n'est pas suivi, faute d'informations. Il faut d'abord donner toutes ses lignes.")
    ligne = None
    if "nom" in CHAMPS[genre]:
        ligne = trouver_la_ligne(nouveau, operation)
    doute = doute_sur(operation, ligne, nouveau, cours)
    if doute and not confirme:
        return portefeuille, operation, "", doute

    if genre == "achat":
        ligne, phrase = acheter(nouveau, operation, ligne)
    elif genre == "vente":
        ligne, phrase = vendre(nouveau, operation, ligne)
    elif genre == "division":
        ligne, phrase = diviser(nouveau, operation, ligne)
    elif genre == "gratuites":
        ligne, phrase = recevoir_des_gratuites(nouveau, operation, ligne)
    elif genre == "correction":
        ligne, phrase = corriger(nouveau, operation, ligne)
    elif genre == "versement":
        bouger_les_especes(nouveau, operation["montant"])
        phrase = f"versement de {prix_fr(operation['montant'])}"
    elif genre == "retrait":
        bouger_les_especes(nouveau, -operation["montant"])
        phrase = f"retrait de {prix_fr(operation['montant'])}"
    else:
        bouger_les_especes(nouveau, operation["montant"])
        nom = ligne["nom"] if ligne is not None else operation["nom"]
        phrase = f"dividende {nom} de {prix_fr(operation['montant'])}"

    if ligne is not None:
        operation["nom"] = ligne["nom"]
        operation["code"] = ligne["code"]
    premier_achat = genre == "achat" and not portefeuille["lignes"]
    if premier_achat:
        nouveau["manque"] = []  # la personne vient de le confirmer : il n'y a pas d'autre ligne
    if premier_achat or (portefeuille["lignes"] and not nouveau["lignes"]):
        nouveau["lu_le"] = nouveau.get("lu_le") or operation["date"]  # première ou dernière ligne : on connaît le PEA en entier
    garder(nouveau, operation, phrase, jour)
    return nouveau, operation, phrase, ""


def ouvrir_le_pea(portefeuille, operation):
    """Le versement qui ouvre le plan : un PEA tout neuf est vide, donc connu en entier. Le premier achat n'aura rien à confirmer."""
    if operation["genre"] == "versement" and not portefeuille["lignes"]:
        portefeuille.update({"lu_le": operation["date"], "suivi": "", "manque": []})


def garder(portefeuille, operation, phrase, jour):
    """Note l'opération, et dit que le portefeuille est à jour aujourd'hui."""
    trace = {}
    for champ, valeur in operation.items():
        if valeur not in ("", None, 0.0, False):
            trace[champ] = valeur
    portefeuille["operations"] = (portefeuille["operations"] + [trace])[-OPERATIONS_MAX:]
    changements = []
    if portefeuille.get("date_maj") == jour.isoformat():
        changements = list(portefeuille.get("changements") or [])
    portefeuille["changements"] = changements + [phrase]
    portefeuille["date_maj"] = jour.isoformat()
    portefeuille["confirme_le"] = ""
    if portefeuille["lignes"] and operation["genre"] in SUR_UNE_LIGNE:
        portefeuille["suivi"] = ""  # le niveau de suivi se déduit des lignes


def ajuster_les_reperes(reperes, operation, facteur):
    """Après une division, un prix à surveiller se divise aussi. Renvoie la nouvelle liste."""
    ajustes = []
    for repere in reperes:
        copie = dict(repere)
        meme = operation.get("code") and copie.get("code") == operation["code"]
        if meme or simplifier(copie["nom"]) == simplifier(operation.get("nom") or ""):
            for champ in ("sous", "au_dessus"):
                if copie.get(champ):
                    copie[champ] = round(copie[champ] / facteur, 2)
        ajustes.append(copie)
    return ajustes


def operations_en_plus(une, autre):
    """Les opérations de la première liste qui ne sont pas dans la deuxième."""
    restantes = list(autre)
    en_plus = []
    for operation in une:
        if operation in restantes:
            restantes.remove(operation)
        else:
            en_plus.append(operation)
    return en_plus


def suivre_un_retour(versements, reperes, remplacees, remises):
    """Revenir à une version précédente annule des opérations : le total versé et les prix surveillés suivent.

    « remplacees » sont les opérations du portefeuille qu'on quitte, « remises » celles de la version qui
    prend sa place. Renvoie (versements, reperes).
    """
    changements = []
    for operation in operations_en_plus(remplacees, remises):
        changements.append((operation, -1))
    if len(remplacees) < OPERATIONS_MAX:  # au-delà, les plus anciennes ont été oubliées, pas annulées
        for operation in operations_en_plus(remises, remplacees):
            changements.append((operation, 1))
    for operation, sens in changements:
        if operation["genre"] == "versement" and versements is not None:
            versements = min(PLAFOND_LE_PLUS_HAUT, max(0, round(versements + sens * operation["montant"], 2)))
        facteur = operation.get("facteur") or 1
        if operation["genre"] in ("division", "gratuites") and facteur != 1:
            if sens == -1:
                facteur = 1 / facteur
            reperes = ajuster_les_reperes(reperes, operation, facteur)
    return versements, reperes


def noter_un_prix(portefeuille, nom, prix, jour, source="", confirme=False):
    """Le dernier prix d'un fonds qui n'est pas coté en Bourse. Renvoie (portefeuille, nom de la ligne, doute)."""
    nouveau = copy.deepcopy(portefeuille)
    ligne = trouver_la_ligne(nouveau, {"genre": "prix", "nom": nom, "code": ""})
    if ligne is None:
        raise ErreurClaire(f"« {nom} » n'est pas dans le portefeuille.")
    if ligne["code"]:
        raise ErreurClaire(f"{ligne['nom']} est cotée en Bourse : son cours vient de la feuille de cours.")
    prix = lire_nombre(prix)
    if prix is None or prix <= 0:
        raise ErreurClaire("Le prix d'un titre doit être plus grand que zéro.")
    connu = dernier_prix_connu(ligne, nouveau)
    if connu is not None and abs(prix / connu[0] - 1) > ECART_SUSPECT and not confirme:
        return portefeuille, ligne["nom"], (
            f"Le dernier prix connu de {ligne['nom']} est de {prix_fr(connu[0])}, et le nouveau de {prix_fr(prix)}. Est-ce bien le même fonds ?"
        )
    ligne["cours_connu"] = prix
    ligne["cours_connu_le"] = jour.isoformat()
    ligne["cours_source"] = source
    return nouveau, ligne["nom"], ""
