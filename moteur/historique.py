"""L'évolution du PEA dans le temps, sans être trompé par les versements.

À chaque newsletter, le journal garde un relevé : la date, les cours, et la « part »
du PEA. La part vaut 100 le premier jour, puis elle suit seulement les cours. Verser
1 000 € ou acheter une action ne la fait pas monter : c'est la bonne mesure pour
tracer un graphique ou se comparer à un indice. Le relevé ne contient aucun montant.
"""

from datetime import timedelta

from moteur.cours import CHANGE, NEW_YORK, fuseau_du_code
from moteur.outils import lire_date
from moteur.portefeuille import cle_de_prix, dernier_prix_connu

POINTS_MAX = 30
POINTS_MIN = 3
RETARD_MAX_EN_JOURS = 10  # entre une mise à jour du portefeuille et le premier relevé qui suit

COMPARAISONS = {
    "cac40": {"nom": "CAC 40", "code": "INDEXEURO:PX1", "note": "hors dividendes"},
    "stoxx50": {"nom": "Euro Stoxx 50", "code": "INDEXSTOXX:SX5E", "note": "hors dividendes"},
    "sp500": {"nom": "S&P 500", "code": "INDEXSP:.INX", "note": "en dollars, hors dividendes"},
    "monde": {"nom": "Actions du monde", "code": "EPA:CW8", "note": "ETF MSCI World, dividendes compris"},
}


# ------------------------------------------------------------- les relevés

def jour_de_seance(cours):
    """La séance à laquelle se rapportent les cours européens, ou None."""
    plus_recent = None
    for fiche in cours.values():
        if fiche["moment"] is None or fiche["code"].startswith(CHANGE) or fuseau_du_code(fiche["code"]) == NEW_YORK:
            continue
        if plus_recent is None or fiche["moment"] > plus_recent:
            plus_recent = fiche["moment"]
    if plus_recent is None:
        return None
    return plus_recent.date()


def prix_fiables(cours):
    """{code: cours} pour les cours sans réserve, en euros (les indices n'ont pas de devise)."""
    prix = {}
    for code, fiche in cours.items():
        if fiche["reserve"] is None and fiche["devise"] in (None, "EUR") and not code.startswith(CHANGE):
            prix[code] = fiche["cours"]
    return prix


def comparer(lignes, prix_avant, prix_apres):
    """Valeur des mêmes lignes à deux dates. Une ligne sans l'un des deux prix est ignorée."""
    avant = 0.0
    apres = 0.0
    for ligne in lignes:
        code = cle_de_prix(ligne)
        if ligne["quantite"] is not None and code in prix_avant and code in prix_apres:
            avant += ligne["quantite"] * prix_avant[code]
            apres += ligne["quantite"] * prix_apres[code]
    return avant, apres


def releves_avant(journal, jour):
    """Les relevés des jours précédents, du plus ancien au plus récent."""
    releves = []
    for releve in journal["releves"]:
        if releve["date"] < jour.isoformat():
            releves.append(releve)
    return releves


def ajuster_les_divisions(journal, portefeuille):
    """Le journal, avec les anciens cours divisés comme le titre l'a été. L'original ne change pas."""
    divisions = portefeuille.get("divisions") or []
    if not divisions:
        return journal
    releves = []
    for releve in journal["releves"]:
        prix = dict(releve.get("cours", {}))
        for division in divisions:
            if releve["date"] < division["date"] and division["code"] in prix:
                prix[division["code"]] = prix[division["code"]] / division["facteur"]
        releves.append({**releve, "cours": prix})
    return {**journal, "releves": releves}


def debut_de_l_annee(precedent, jour):
    """Le point de départ de l'année, recopié d'un relevé à l'autre : le bilan de janvier n'a pas à relire 250 jours."""
    if precedent is None:
        return None
    annee = precedent.get("annee")
    if annee is not None and precedent["date"][:4] == jour.isoformat()[:4]:
        return annee
    return {"date": precedent["date"], "part": precedent["part"], "cac40": precedent.get("cours", {}).get("INDEXEURO:PX1")}


def creer_releve(journal, portefeuille, cours, valorisation, jour):
    """Le relevé du jour, à garder dans le journal après l'envoi."""
    prix = prix_fiables(cours)
    for ligne in portefeuille["lignes"]:
        connu = dernier_prix_connu(ligne, portefeuille)
        if connu is not None:
            prix[cle_de_prix(ligne)] = connu[0]
    seance = jour_de_seance(cours)
    releve = {"date": jour.isoformat(), "seance": "", "part": None, "cours": prix}
    if seance is not None:
        releve["seance"] = seance.isoformat()
    if valorisation is None or valorisation["titres"] <= 0:
        return releve

    releve["part"] = 100.0
    for precedent in reversed(releves_avant(journal, jour)):
        if precedent.get("part") is None:
            continue
        avant, apres = comparer(portefeuille["lignes"], precedent.get("cours", {}), prix)
        if avant > 0:
            releve["part"] = round(precedent["part"] * apres / avant, 4)
        else:
            releve["part"] = precedent["part"]  # plus aucune ligne commune : rien à comparer
        annee = debut_de_l_annee(precedent, jour)
        if annee is not None:
            releve["annee"] = annee
        break
    return releve


# ------------------------------------------------------------ le graphique

def releves_du_graphique(journal, releve, comparaison, jour):
    """Les relevés à dessiner, celui du jour compris. Une liste vide si le PEA n'a pas de valeur."""
    if releve["part"] is None:
        return []
    releves = []
    for ancien in releves_avant(journal, jour):
        if ancien.get("part") is not None:
            releves.append(ancien)
    releves.append(releve)
    releves = releves[-POINTS_MAX:]
    reference = COMPARAISONS.get(comparaison)
    if reference is not None:
        # Les deux courbes doivent partir du même jour : on coupe ce qui précède.
        while releves and reference["code"] not in releves[0].get("cours", {}):
            releves = releves[1:]
    return releves


def newsletters_avant_le_graphique(journal, releve, comparaison, jour):
    """Combien d'éditions il manque pour avoir trois points : 2 le premier jour, 0 quand il est là."""
    if releve["part"] is None:
        return 0
    return max(0, POINTS_MIN - len(releves_du_graphique(journal, releve, comparaison, jour)))


def creer_graphique(journal, releve, comparaison, jour):
    """La progression en %, relevé par relevé. None s'il y a moins de trois points."""
    releves = releves_du_graphique(journal, releve, comparaison, jour)
    if len(releves) < POINTS_MIN:
        return None
    reference = COMPARAISONS.get(comparaison)

    points = []
    dates = []
    autres = []
    dernier = None
    for ancien in releves:
        dates.append(ancien["date"])
        points.append((ancien["part"] / releves[0]["part"] - 1) * 100)
        if reference is not None:
            dernier = ancien.get("cours", {}).get(reference["code"], dernier)
            autres.append((dernier / releves[0]["cours"][reference["code"]] - 1) * 100)
    graphique = {"dates": dates, "pea": points, "comparaison": None}
    if reference is not None:
        graphique["comparaison"] = {"nom": reference["nom"], "note": reference["note"], "points": autres}
    return graphique


# ------------------------------------------------------- depuis une date

def ecart_depuis(reference, releve, portefeuille, noms):
    """Ce qui a bougé entre deux relevés : le PEA, chaque ligne, chaque indice."""
    avant = reference.get("cours", {})
    apres = releve["cours"]
    resultat = {"depuis": reference["seance"] or reference["date"], "montant": None, "pourcent": None, "lignes": [], "autres": []}
    valeur_avant, valeur_apres = comparer(portefeuille["lignes"], avant, apres)
    if valeur_avant > 0:
        resultat["montant"] = valeur_apres - valeur_avant
        resultat["pourcent"] = (valeur_apres / valeur_avant - 1) * 100
    codes_du_pea = []
    for ligne in portefeuille["lignes"]:
        code = cle_de_prix(ligne)
        codes_du_pea.append(code)
        if code in avant and code in apres:
            resultat["lignes"].append({"nom": ligne["nom"], "code": code, "variation": (apres[code] / avant[code] - 1) * 100})
    for code, nom in noms.items():
        if code in avant and code in apres and code not in codes_du_pea:
            resultat["autres"].append({"nom": nom, "code": code, "variation": (apres[code] / avant[code] - 1) * 100})
    resultat["lignes"].sort(key=variation_pour_tri, reverse=True)
    return resultat


def ecart_depuis_la_mise_a_jour(journal, releve, portefeuille, date_maj, jour):
    """Ce que les lignes d'aujourd'hui ont gagné ou perdu depuis la dernière mise à jour du portefeuille.

    On part du premier relevé qui connaît toutes les lignes. Celui du matin même ne connaît
    pas encore une action achetée dans la journée : dans ce cas, on prend le suivant.
    """
    if date_maj is None:
        return None
    for ancien in releves_avant(journal, jour):
        if ancien["date"] < date_maj.isoformat():
            continue
        connus = ancien.get("cours", {})
        complet = True
        for ligne in portefeuille["lignes"]:
            if cle_de_prix(ligne) in releve["cours"] and cle_de_prix(ligne) not in connus:
                complet = False
        avant, apres = comparer(portefeuille["lignes"], connus, releve["cours"])
        if not complet or avant <= 0:
            continue
        depuis = ancien.get("seance") or ancien["date"]
        if depuis < date_maj.isoformat():  # les cours de la veille au soir sont ceux du jour de la mise à jour
            depuis = date_maj.isoformat()
        if (lire_date(depuis) - date_maj).days > RETARD_MAX_EN_JOURS:
            return None  # l'historique ne remonte pas assez loin : ce serait une autre période
        return {"depuis": depuis, "montant": apres - avant, "pourcent": (apres / avant - 1) * 100}
    return None


def variation_pour_tri(ligne):
    """De la plus forte hausse à la plus forte baisse."""
    return ligne["variation"]


def ecart_de_la_semaine(journal, releve, portefeuille, noms, jour):
    """Le bilan chiffré de la semaine, par rapport à la dernière séance de la semaine d'avant.

    La première semaine, le point de départ est le premier relevé disponible, et le
    mail dit depuis quand.
    """
    lundi = (jour - timedelta(days=jour.weekday())).isoformat()
    reference = None
    for ancien in releves_avant(journal, jour):
        seance = ancien.get("seance") or ancien["date"]
        if seance < lundi or reference is None:
            reference = ancien
    if reference is None or not reference.get("cours"):
        return None
    return ecart_depuis(reference, releve, portefeuille, noms)


def ecart_depuis_la_derniere(journal, releve, portefeuille, jour):
    """Pour qui ne lit pas tous les jours : ce qui a changé depuis la dernière newsletter."""
    releves = releves_avant(journal, jour)
    if not releves:
        return None
    dernier = releves[-1]
    if (jour - lire_date(dernier["date"])).days <= 3:
        return None  # du vendredi au lundi, la séance suffit
    ecart = ecart_depuis(dernier, releve, portefeuille, {})
    if ecart["pourcent"] is None:
        return None
    ecart["depuis"] = dernier["date"]
    return ecart
