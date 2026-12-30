"""Le point du mois, en tête du premier mail de chaque mois, et celui de l'année en janvier.

Un petit tableau : la progression, les extrêmes, les dividendes, les espèces, où va l'argent, ce
que coûtent les fonds. Rien que des chiffres déjà connus, donc aucun crédit dépensé.
"""

from moteur.a_noter import cinq_ans_du_plan, repere_de
from moteur.echeances import fiche_de
from moteur.historique import comparer
from moteur.journal import date_du_dernier_envoi
from moteur.outils import compter, date_courte, euros_fr, euros_signes_fr, lire_date, majuscule, nombre_fr, pourcent_fr
from moteur.portefeuille import cle_de_prix
from moteur.reglages import lire_valeur

MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
CAC = "INDEXEURO:PX1"
RELEVES_MIN = 3
ZONES_AFFICHEES = 4
SECTEURS_AFFICHES = 3


def mois_precedent(jour):
    """« 2026-11 » pour un jour de décembre 2026."""
    if jour.month == 1:
        return f"{jour.year - 1}-12"
    return f"{jour.year}-{jour.month - 1:02d}"


def releves_du_mois(journal, mois):
    """Le dernier relevé d'avant ce mois, puis ceux du mois."""
    avant = None
    dedans = []
    for releve in journal["releves"]:
        if releve["date"][:7] < mois:
            avant = releve
        elif releve["date"][:7] == mois:
            dedans.append(releve)
    if avant is not None and dedans:
        dedans = [avant] + dedans
    return dedans


def est_le_moment(reglages, journal, jour):
    """Vrai pour la première newsletter du mois, si on a suivi assez de jours du mois d'avant."""
    if not lire_valeur(reglages, "rubriques.point_du_mois", True):
        return False
    dernier = date_du_dernier_envoi(journal, jour)
    if dernier is None or dernier.isoformat()[:7] >= jour.isoformat()[:7]:
        return False
    return len(releves_du_mois(journal, mois_precedent(jour))) >= RELEVES_MIN


def progression(debut, fin):
    """« +1,8 %, CAC 40 +0,9 % » entre deux relevés, sans compter les versements."""
    texte = pourcent_fr((fin["part"] / debut["part"] - 1) * 100, 1)
    if debut["cours"].get(CAC) and fin["cours"].get(CAC):
        texte += f" (CAC 40 : {pourcent_fr((fin['cours'][CAC] / debut['cours'][CAC] - 1) * 100, 1)})"
    return texte


def extremes(portefeuille, debut, fin):
    """La meilleure et la moins bonne ligne du mois."""
    variations = []
    for ligne in portefeuille["lignes"]:
        cle = cle_de_prix(ligne)
        if cle in debut["cours"] and cle in fin["cours"]:
            variations.append(((fin["cours"][cle] / debut["cours"][cle] - 1) * 100, ligne["nom"]))
    if len(variations) < 2:
        return []
    variations.sort()
    meilleure = variations[-1]
    pire = variations[0]
    return [
        ("Meilleure ligne", f"{meilleure[1]}, {pourcent_fr(meilleure[0], 1)}"),
        ("Moins bonne ligne", f"{pire[1]}, {pourcent_fr(pire[0], 1)}"),
    ]


def somme_des_operations(portefeuille, genre, debut, montants):
    """Le total d'une sorte d'opération (toutes si « genre » vaut None) pendant un mois (« 2026-11 ») ou une année (« 2026 »)."""
    total = 0.0
    for operation in portefeuille.get("operations") or []:
        if genre in (None, operation.get("genre")) and str(operation.get("date", "")).startswith(debut):
            total += operation.get(montants) or 0.0
    return total


def parts(lignes, valeur_totale):
    """[(« Monde », 45.2), …] de la plus grande part à la plus petite, à partir de [(nom, valeur), …]."""
    sommes = {}
    for nom, valeur in lignes:
        sommes[nom] = sommes.get(nom, 0.0) + valeur
    resultat = []
    for nom, valeur in sommes.items():
        resultat.append((valeur / valeur_totale * 100, nom))
    resultat.sort(reverse=True)
    return resultat


def en_une_ligne(liste, maximum):
    """« Monde 45 %, France 38 %, autres 17 % ». Les arrondis tombent toujours sur 100."""
    noms = []
    entiers = []
    for part, nom in liste[:maximum]:
        noms.append(nom)
        entiers.append(round(part))
    if len(liste) > maximum:
        noms.append("autres")
        entiers.append(100 - sum(entiers))
    else:
        entiers[0] += 100 - sum(entiers)
    morceaux = []
    for nom, entier in zip(noms, entiers):
        if entier > 0:
            morceaux.append(f"{nom} {entier} %")
    return ", ".join(morceaux)


def ou_va_l_argent(portefeuille, pea, calendrier, avec_montants):
    """Les zones, les secteurs des actions et les frais annuels des fonds."""
    fiches = {}
    for ligne in portefeuille["lignes"]:
        fiches[cle_de_prix(ligne)] = fiche_de(ligne, calendrier)
    zones = []
    secteurs = []
    actions = 0.0
    fonds = 0.0
    frais = 0.0
    fonds_connus = 0.0
    for ligne in pea["lignes"]:
        if ligne["valeur"] is None:
            continue
        fiche = fiches.get(ligne["cle"], {"genre": "", "zone": "", "secteur": "", "frais": None})
        zones.append((fiche["zone"] or "non classé", ligne["valeur"]))
        if fiche["genre"] == "action":
            actions += ligne["valeur"]
            secteurs.append((fiche["secteur"] or "non classé", ligne["valeur"]))
        elif fiche["genre"]:
            fonds += ligne["valeur"]
            if fiche["frais"] is not None:
                fonds_connus += ligne["valeur"]
                frais += ligne["valeur"] * fiche["frais"] / 100
    lignes = []
    if zones and pea["titres"] > 0:
        lignes.append(("Par zone", en_une_ligne(parts(zones, pea["titres"]), ZONES_AFFICHEES)))
    if len(secteurs) >= 2:
        lignes.append(("Secteurs des actions", en_une_ligne(parts(secteurs, actions), SECTEURS_AFFICHES)))
    if fonds_connus > 0:
        taux = f"{nombre_fr(frais / fonds_connus * 100, 2)} % par an"
        if avec_montants:
            taux = f"environ {euros_fr(frais)} par an, soit {nombre_fr(frais / fonds_connus * 100, 2)} %"
        if fonds_connus < fonds * 0.99:
            taux += ", sans compter ceux dont les frais ne sont pas connus"
        lignes.append(("Frais des ETF et fonds", taux))
    return lignes


def poids_vises(reglages, pea):
    """« Air Liquide 14 % (visé 10 %) » pour les lignes dont la personne a fixé le poids."""
    morceaux = []
    for ligne in pea["lignes"]:
        vise = repere_de(reglages, ligne).get("poids_vise")
        if vise and ligne["poids"] is not None:
            morceaux.append(f"{ligne['nom']} {nombre_fr(ligne['poids'], 0)} % (visé {nombre_fr(vise, 0)} %)")
    return ", ".join(morceaux)


def age_du_plan(reglages, jour):
    """« 1 an et 3 mois, cinq ans le 17 décembre 2031 », ou une chaîne vide."""
    ouverture = lire_date(lire_valeur(reglages, "pea.ouverture", ""))
    if ouverture is None or ouverture > jour:
        return ""
    mois = (jour.year - ouverture.year) * 12 + jour.month - ouverture.month
    if jour.day < ouverture.day:
        mois -= 1
    morceaux = []
    if mois >= 12:
        morceaux.append(compter(mois // 12, "an"))
    if mois % 12 or mois < 12:
        morceaux.append(f"{mois % 12} mois")
    texte = " et ".join(morceaux)
    cinq_ans = cinq_ans_du_plan(ouverture)
    if cinq_ans > jour:
        texte += f", cinq ans le {date_courte(cinq_ans)} {cinq_ans.year}"
    return texte


def bilan_de_l_annee(portefeuille, dernier, annee, avec_montants):
    """Les lignes du point de janvier : la progression de l'année et ce qui est entré ou sorti."""
    lignes = []
    depart = dernier.get("annee")
    if depart is not None and depart["part"] and dernier["part"]:
        texte = pourcent_fr((dernier["part"] / depart["part"] - 1) * 100, 1)
        if depart.get("cac40") and dernier["cours"].get(CAC):
            texte += f" (CAC 40 : {pourcent_fr((dernier['cours'][CAC] / depart['cac40'] - 1) * 100, 1)})"
        debut = lire_date(depart["date"])
        if debut.isoformat()[:4] == annee:
            texte += f", depuis le {date_courte(debut)}"
        lignes.append((f"Année {annee}", texte))
    if not avec_montants:
        return lignes
    dividendes = somme_des_operations(portefeuille, "dividende", annee, "montant")
    if dividendes:
        lignes.append((f"Dividendes notés en {annee}", euros_fr(dividendes)))
    gains = somme_des_operations(portefeuille, "vente", annee, "gain")
    if gains:
        lignes.append((f"Plus-values des ventes en {annee}", euros_signes_fr(gains)))
    frais = somme_des_operations(portefeuille, None, annee, "frais")
    if frais:
        lignes.append((f"Frais d'ordre notés en {annee}", euros_fr(frais, 2)))
    return lignes


def point_du_mois(reglages, portefeuille, pea, calendrier, journal, jour):
    """Le tableau du mois qui vient de finir, ou None si ce n'est pas le moment."""
    if pea is None or not est_le_moment(reglages, journal, jour):
        return None
    mois = mois_precedent(jour)
    releves = releves_du_mois(journal, mois)
    debut = releves[0]
    fin = releves[-1]
    avec_montants = lire_valeur(reglages, "rubriques.montants", True)
    lignes = []
    if debut["part"] and fin["part"]:
        texte = progression(debut, fin)
        if debut["date"][:7] == mois:
            texte += f", depuis le {date_courte(lire_date(debut['date']))}"
        lignes.append(("Progression, hors versements", texte))
    avant, apres = comparer(portefeuille["lignes"], debut["cours"], fin["cours"])
    if avec_montants and avant > 0 and round(apres - avant) != 0:
        lignes.append(("En euros, avec les lignes actuelles", euros_signes_fr(apres - avant)))
    lignes += extremes(portefeuille, debut, fin)
    if jour.month == 1:
        lignes += bilan_de_l_annee(portefeuille, fin, mois[:4], avec_montants)
    dividendes = somme_des_operations(portefeuille, "dividende", mois, "montant")
    if dividendes and avec_montants:
        lignes.append(("Dividendes notés", euros_fr(dividendes)))
    if pea["especes"] is not None and pea["total"] > 0:
        texte = f"{nombre_fr(pea['especes'] / pea['total'] * 100, 0)} % du PEA"
        if avec_montants:
            texte = f"{euros_fr(pea['especes'])}, {texte}"
        lignes.append(("Espèces", texte))
    lignes += ou_va_l_argent(portefeuille, pea, calendrier, avec_montants)
    vises = poids_vises(reglages, pea)
    if vises:
        lignes.append(("Poids visés", vises))
    age = age_du_plan(reglages, jour)
    if age:
        lignes.append(("Âge du plan", age))
    if not lignes:
        return None
    titre = f"{majuscule(MOIS[int(mois[5:]) - 1])} en un coup d'œil"
    if jour.month == 1:
        titre = f"Décembre et l'année {mois[:4]} en un coup d'œil"
    return {"mois": mois, "titre": titre, "lignes": lignes}
