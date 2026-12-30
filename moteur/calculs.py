"""Les calculs sur le portefeuille : valeur, gains, poids, plafond."""

from moteur.portefeuille import cle_de_prix, dernier_prix_connu
from moteur.reglages import lire_valeur

PLAFONDS = {"classique": 150000, "jeune": 20000, "avec_pme": 225000}


def valoriser(portefeuille, cours):
    """Calcule la valeur du PEA avec les cours du jour.

    Une ligne sans cours fiable en euros reste affichée mais ne compte pas dans
    les totaux : mieux vaut un total partiel et annoncé qu'un total faux. Un fonds
    qui n'est pas coté en Bourse compte au dernier prix connu, avec sa date.
    """
    lignes = []
    absentes = []
    au_dernier_prix = []
    valeur_totale = 0.0
    valeur_veille = 0.0
    valeur_avec_pru = 0.0
    investi = 0.0

    for ligne in portefeuille["lignes"]:
        fiche = cours.get(ligne["code"])
        resultat = {
            "nom": ligne["nom"], "code": ligne["code"], "cle": cle_de_prix(ligne), "quantite": ligne["quantite"], "pru": ligne["pru"],
            "cours": None, "variation": None, "valeur": None, "gain": None, "gain_pct": None,
            "gain_jour": None, "poids": None,
        }
        utilisable = (
            fiche is not None and fiche["cours"] is not None
            and fiche["reserve"] is None and fiche["devise"] in (None, "EUR")
        )
        connu = dernier_prix_connu(ligne, portefeuille)
        if not utilisable and connu is not None and ligne["quantite"] is not None:
            # Le prix d'hier vaut celui d'aujourd'hui : le fonds pèse dans le total, pas dans la variation du jour.
            fiche = {"cours": connu[0], "veille": connu[0], "variation": None}
            resultat["prix_du"] = connu[1]
            au_dernier_prix.append({"nom": ligne["nom"], "jour": connu[1]})
        elif not utilisable:
            absentes.append(ligne["nom"])
            lignes.append(resultat)
            continue
        elif fiche.get("ancien"):
            # Sa Bourse était fermée, ou personne n'a échangé ce titre : son dernier mouvement a déjà compté la fois d'avant.
            fiche = {"cours": fiche["cours"], "veille": fiche["cours"], "variation": None, "du": fiche["du"]}
            resultat["prix_du"] = fiche["du"]
            resultat["bourse_fermee"] = True
        if ligne["quantite"] is None:  # on suit son cours, sans rien pouvoir compter
            resultat["cours"] = fiche["cours"]
            resultat["variation"] = fiche["variation"]
            lignes.append(resultat)
            continue

        valeur = ligne["quantite"] * fiche["cours"]
        veille = ligne["quantite"] * fiche["veille"]
        resultat["cours"] = fiche["cours"]
        resultat["variation"] = fiche["variation"]
        resultat["valeur"] = valeur
        resultat["gain_jour"] = valeur - veille
        valeur_totale += valeur
        valeur_veille += veille
        if ligne["pru"]:  # ni inconnu, ni zéro (une action reçue gratuitement n'a pas de plus-value en %)
            cout = ligne["quantite"] * ligne["pru"]
            resultat["gain"] = valeur - cout
            resultat["gain_pct"] = (valeur / cout - 1) * 100
            investi += cout
            valeur_avec_pru += valeur
        lignes.append(resultat)

    for ligne in lignes:
        if ligne["valeur"] is not None and valeur_totale > 0:
            ligne["poids"] = ligne["valeur"] / valeur_totale * 100

    lignes.sort(key=valeur_pour_tri, reverse=True)

    especes = portefeuille.get("especes")
    total_avec_especes = valeur_totale
    if especes is not None:
        total_avec_especes += especes

    variation_jour = None
    if valeur_veille > 0:
        variation_jour = (valeur_totale / valeur_veille - 1) * 100
    gain = None
    gain_pct = None
    if investi > 0:
        gain = valeur_avec_pru - investi
        gain_pct = (valeur_avec_pru / investi - 1) * 100

    return {
        "lignes": lignes,
        "absentes": absentes,
        "au_dernier_prix": au_dernier_prix,
        "titres": valeur_totale,
        "especes": especes,
        "total": total_avec_especes,
        "gain_jour": valeur_totale - valeur_veille,
        "variation_jour": variation_jour,
        "gain": gain,
        "gain_pct": gain_pct,
    }


def valeur_pour_tri(ligne):
    """Les lignes sans valeur vont à la fin."""
    if ligne["valeur"] is None:
        return -1
    return ligne["valeur"]


def suivi_plafond(reglages):
    """Où en sont les versements par rapport au plafond légal. None si le total est inconnu."""
    verse = lire_valeur(reglages, "pea.versements")
    if verse is None:
        return None
    plafond = PLAFONDS[lire_valeur(reglages, "pea.plafond", "classique")]
    return {
        "verse": verse,
        "plafond": plafond,
        "reste": max(0, plafond - verse),
        "pourcent": min(100.0, verse / plafond * 100),
    }
