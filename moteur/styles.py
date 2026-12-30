"""Les styles de newsletter et leurs couleurs.

Un style est un dictionnaire de polices, de tailles et d'espaces. Pour créer le
tien, copie un style, change son nom, puis ajoute-le aux choix de
« apparence.style » dans questionnaire/questions.json.

Les calculs de couleur ont un jumeau dans tableau-de-bord/apparence.js, pour l'aperçu.
"""

import colorsys

from moteur.reglages import lire_valeur

# Des listes courtes : elles sont répétées dans chaque balise, donc elles pèsent dans la taille du mail.
SANS = "Helvetica,Arial,sans-serif"
SERIF = "Georgia,serif"
CHIFFRES = "Menlo,Consolas,monospace"

BLANC = "#FFFFFF"

STYLES = {
    "lettre": {
        "police_titres": SANS,
        "police_texte": SANS,
        "police_chiffres": SANS,
        "taille_texte": 16,
        "taille_titre": 20,
        "taille_petit": 13,
        "marge": 28,
        "entre_colonnes": 12,
        "colonnes_pea": ["variation", "poids"],
        "espaces": {
            "aeree": {"bloc": 40, "actu": 34, "ligne": 11},
            "compacte": {"bloc": 26, "actu": 22, "ligne": 7},
        },
    },
    "terminal": {
        "police_titres": SANS,
        "police_texte": SANS,
        "police_chiffres": CHIFFRES,
        "taille_texte": 14,
        "taille_titre": 16,
        "taille_petit": 12,
        "marge": 16,
        "entre_colonnes": 8,
        "colonnes_pea": ["variation", "gain_pct", "poids"],
        "espaces": {
            "aeree": {"bloc": 24, "actu": 20, "ligne": 6},
            "compacte": {"bloc": 14, "actu": 13, "ligne": 3},
        },
    },
    "quotidien": {
        "police_titres": SERIF,
        "police_texte": SERIF,
        "police_chiffres": SERIF,
        "taille_texte": 16,
        "taille_titre": 23,
        "taille_petit": 13,
        "marge": 24,
        "entre_colonnes": 9,
        "colonnes_pea": ["cours", "variation", "poids"],
        "espaces": {
            "aeree": {"bloc": 36, "actu": 30, "ligne": 9},
            "compacte": {"bloc": 22, "actu": 18, "ligne": 5},
        },
    },
    "epure": {
        "police_titres": SANS,
        "police_texte": SANS,
        "police_chiffres": SANS,
        "taille_texte": 16,
        "taille_titre": 16,
        "taille_petit": 13,
        "marge": 24,
        "entre_colonnes": 12,
        "largeur": 560,
        "colonnes_pea": ["variation", "poids"],
        "espaces": {
            "aeree": {"bloc": 34, "actu": 26, "ligne": 4},
            "compacte": {"bloc": 22, "actu": 17, "ligne": 2},
        },
    },
}

COULEURS = {
    "bleu_nuit": "#16284F",
    "vert_sapin": "#1D4D3A",
    "bordeaux": "#7A1F33",
    "petrole": "#0E5A6B",
    "encre": "#1C1C1C",
}

# Les couleurs du texte et des surfaces, selon le fond choisi.
FONDS = {
    "clair": {
        "fond": "#FFFFFF", "encre": "#1B1B1B", "gris": "#5C6166", "contexte": "#868D98", "bande": "#111111",
    },
    "sombre": {
        "fond": "#14171C", "encre": "#ECEEF2", "gris": "#A9AFB8", "contexte": "#7C8490", "bande": "#0A0C0F",
    },
}

# Pour chaque paire : (chiffre en hausse, chiffre en baisse, barre en hausse, barre en baisse).
# Les barres ont été contrôlées pour les principales formes de daltonisme. Le signe est toujours écrit en plus.
MOUVEMENTS = {
    ("vert_rouge", "clair"): ("#19764A", "#B3261E", "#19764A", "#B3261E"),
    ("vert_rouge", "sombre"): ("#7FD6A4", "#FF9C93", "#46B07E", "#D24435"),
    ("bleu_orange", "clair"): ("#1D5FBF", "#B04C0A", "#1D5FBF", "#B04C0A"),
    ("bleu_orange", "sombre"): ("#8DB9F7", "#F2A65E", "#4F93EE", "#DE8433"),
}

# Agrandissement du texte. Les très grands titres grossissent moins, pour tenir sur un téléphone.
TAILLES = {"normale": 1.0, "grande": 1.15, "tres_grande": 1.3}
TITRE_DEJA_GRAND = 26


def composantes(couleur):
    """« #16284F » devient [22, 40, 79]."""
    return [int(couleur[1:3], 16), int(couleur[3:5], 16), int(couleur[5:7], 16)]


def vers_code(rouge, vert, bleu):
    """[22, 40, 79] devient « #16284F »."""
    return f"#{int(rouge):02X}{int(vert):02X}{int(bleu):02X}"


def melanger(couleur, autre, part):
    """Mélange deux couleurs (0 = la première, 1 = la seconde)."""
    resultat = []
    for valeur, visee in zip(composantes(couleur), composantes(autre)):
        resultat.append(int(valeur + (visee - valeur) * part + 0.5))
    return vers_code(resultat[0], resultat[1], resultat[2])


def eclaircir(couleur, part_de_blanc):
    """Mélange une couleur avec du blanc."""
    return melanger(couleur, BLANC, part_de_blanc)


def accent_sur_fond_sombre(couleur):
    """La même teinte, assez claire pour servir de texte sur un fond sombre."""
    valeurs = []
    for valeur in composantes(couleur):
        valeurs.append(valeur / 255)
    teinte, _, saturation = colorsys.rgb_to_hls(valeurs[0], valeurs[1], valeurs[2])
    if saturation > 0.02:  # un gris reste gris
        saturation = min(0.75, max(0.45, saturation))
    rouge, vert, bleu = colorsys.hls_to_rgb(teinte, 0.76, saturation)
    return vers_code(int(rouge * 255 + 0.5), int(vert * 255 + 0.5), int(bleu * 255 + 0.5))


def luminosite(couleur):
    """Luminance relative, comme dans les règles d'accessibilité du web (WCAG)."""
    lineaires = []
    for valeur in composantes(couleur):
        part = valeur / 255
        if part <= 0.03928:
            lineaires.append(part / 12.92)
        else:
            lineaires.append(((part + 0.055) / 1.055) ** 2.4)
    return 0.2126 * lineaires[0] + 0.7152 * lineaires[1] + 0.0722 * lineaires[2]


def contraste_avec_blanc(couleur):
    """Contraste entre la couleur et le blanc : 4,5 au moins pour rester lisible."""
    return 1.05 / (luminosite(couleur) + 0.05)


def rendre_lisible(couleur):
    """Fonce une couleur trop claire jusqu'à ce que du texte blanc y soit lisible."""
    actuelle = couleur
    while contraste_avec_blanc(actuelle) < 5.5:
        foncee = []
        for valeur in composantes(actuelle):
            foncee.append(int(valeur * 0.93))
        actuelle = vers_code(foncee[0], foncee[1], foncee[2])
    return actuelle


def couleur_choisie(reglages):
    """La couleur principale, toujours assez foncée."""
    nom = lire_valeur(reglages, "apparence.couleur", "bleu_nuit")
    if nom == "perso":
        return rendre_lisible(lire_valeur(reglages, "apparence.couleur_perso", "#5A3E8C"))
    return COULEURS[nom]


def creer_couleurs(principale, fond, mouvements):
    """Toutes les couleurs d'un mail à partir de la couleur principale et du fond."""
    couleurs = {"principale": principale}
    for cle, valeur in FONDS[fond].items():
        couleurs[cle] = valeur
    if fond == "sombre":
        accent = accent_sur_fond_sombre(principale)
        couleurs["accent"] = accent
        couleurs["claire"] = melanger(couleurs["fond"], accent, 0.11)
        couleurs["filet"] = melanger(couleurs["fond"], accent, 0.27)
    else:
        couleurs["accent"] = principale
        couleurs["claire"] = eclaircir(principale, 0.93)
        couleurs["filet"] = eclaircir(principale, 0.78)
    for cle, valeur in zip(("hausse", "baisse", "barre_hausse", "barre_baisse"), MOUVEMENTS[(mouvements, fond)]):
        couleurs[cle] = valeur
    # La bande des indices du style terminal est noire quel que soit le fond.
    for cle, valeur in zip(("bande_hausse", "bande_baisse"), MOUVEMENTS[(mouvements, "sombre")]):
        couleurs[cle] = valeur
    return couleurs


def creer_theme(reglages):
    """Réunit tout ce dont la mise en page a besoin."""
    nom = lire_valeur(reglages, "apparence.style", "lettre")
    mise_en_page = lire_valeur(reglages, "apparence.mise_en_page", "aeree")
    fond = lire_valeur(reglages, "apparence.fond", "clair")
    mouvements = lire_valeur(reglages, "apparence.hausse_baisse", "vert_rouge")
    style = STYLES[nom]

    theme = {"style": nom, "largeur": 640}
    for cle, valeur in style.items():
        if cle != "espaces":
            theme[cle] = valeur
    for cle, valeur in style["espaces"][mise_en_page].items():
        theme[cle] = valeur
    for cle, valeur in creer_couleurs(couleur_choisie(reglages), fond, mouvements).items():
        theme[cle] = valeur
    theme["sombre"] = fond == "sombre"
    theme["agrandir"] = TAILLES[lire_valeur(reglages, "apparence.taille_texte", "normale")]
    return theme
