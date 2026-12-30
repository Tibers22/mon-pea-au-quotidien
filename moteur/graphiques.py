"""Des graphiques faits de cellules de tableau.

Beaucoup de messageries bloquent les images. Ici, chaque barre est une cellule colorée :
le graphique s'affiche partout, tout de suite, et le texte à côté donne toujours le
chiffre exact.
"""

from moteur.briques import paragraphe, petite_note, propre, tableau
from moteur.outils import lire_date, pourcent_fr
from moteur.styles import SANS

HAUTEUR = 54
EMPLACEMENTS_MIN = 24  # avec peu de points, les colonnes restent fines et la place se remplit peu à peu
EMPLACEMENTS_ALLEGES = 12  # un point sur deux : deux fois moins de place à remplir
PART_POUR_DEUX_DATES = 45  # en dessous, le graphique est trop étroit pour une date à chaque bout
LIGNES_MAX = 12


def pave(couleur, hauteur, coins, largeur="100%", cote="left"):
    """Un rectangle plein. Une cellule de tableau, car Outlook ignore la hauteur des autres balises.

    Il y en a jusqu'à soixante par mail : chaque attribut inutile compte dans le poids de la page.
    """
    return (
        f'<table width="{largeur}" align="{cote}" cellpadding="0" cellspacing="0"><tr>'
        f'<td height="{hauteur}" bgcolor="{couleur}" style="font-size:0;line-height:0;border-radius:{coins}">&nbsp;</td></tr></table>'
    )


def nombre_d_emplacements(valeurs, allegement):
    """La largeur du graphique, en nombre de colonnes."""
    if allegement:
        return max(len(valeurs), EMPLACEMENTS_ALLEGES)
    return max(len(valeurs), EMPLACEMENTS_MIN)


def colonnes(theme, valeurs, bornes, couleur, emplacements):
    """Une colonne par valeur, au-dessus ou au-dessous de la ligne du zéro."""
    plus_haut = max(bornes[1], 0)
    etendue = plus_haut - min(bornes[0], 0)
    if etendue == 0:
        etendue = 1
    hauteur_haut = round(HAUTEUR * plus_haut / etendue)
    hauteur_bas = HAUTEUR - hauteur_haut
    largeur = f"{100 / emplacements:.2f}%"
    vides = emplacements - len(valeurs)
    zero = f"border-bottom:1px solid {theme['contexte']}"

    haut = ""
    bas = ""
    for valeur in valeurs:
        taille = round(HAUTEUR * abs(valeur) / etendue)
        dessus = ""
        dessous = ""
        if taille > 0 and valeur > 0:
            dessus = pave(couleur, taille, "3px 3px 0 0")
        elif taille > 0:
            dessous = pave(couleur, taille, "0 0 3px 3px")
        haut += f'<td width="{largeur}" height="{hauteur_haut}" valign="bottom" style="{zero};padding:0 2px">{dessus}</td>'
        if dessous:
            bas += f'<td height="{hauteur_bas}" valign="top" style="padding:0 2px">{dessous}</td>'
        else:
            bas += f'<td height="{hauteur_bas}"></td>'
    if vides:
        haut += f'<td colspan="{vides}" style="{zero}"></td>'
        bas += f'<td colspan="{vides}"></td>'
    lignes = f"<tr>{haut}</tr>"
    if hauteur_bas > 0:
        lignes += f"<tr>{bas}</tr>"
    return tableau(lignes)


def dates_du_graphique(theme, dates, emplacements):
    """La première et la dernière date, sous la première et la dernière colonne."""
    style = f"font-family:{SANS};font-size:11px;color:{theme['gris']};padding-top:3px;"
    premiere = lire_date(dates[0])
    derniere = lire_date(dates[-1])
    debut = f"{premiere.day}/{premiere.month:02d}"
    fin = f"{derniere.day}/{derniere.month:02d}"
    part = round(100 * len(dates) / emplacements)
    if part < PART_POUR_DEUX_DATES:
        return tableau(f'<tr><td style="{style}">{debut} au {fin}</td></tr>')
    ligne = (
        f'<td width="{part // 2}%" style="{style}">{debut}</td>'
        f'<td width="{part - part // 2}%" align="right" style="{style}">{fin}</td>'
    )
    if part < 100:
        ligne += f'<td width="{100 - part}%"></td>'
    return tableau(f"<tr>{ligne}</tr>")


def un_sur_deux(valeurs):
    """Une valeur sur deux, en gardant toujours la première et la dernière."""
    gardees = []
    for numero, valeur in enumerate(valeurs):
        if numero == 0 or (len(valeurs) - 1 - numero) % 2 == 0:
            gardees.append(valeur)
    return gardees


def une_courbe(theme, nom, note, points, bornes, couleur, emplacements):
    """Le nom et le chiffre d'arrivée, puis les colonnes. Avec zéro emplacement, le texte seul."""
    texte = f"{nom} <b>{pourcent_fr(points[-1], 1)}</b>"
    if note:
        texte += f' <span style="font-size:{theme["taille_petit"]}px;color:{theme["gris"]};">{propre(note)}</span>'
    bloc = paragraphe(theme, texte, 10)
    if emplacements:
        bloc += colonnes(theme, points, bornes, couleur, emplacements)
    return bloc


def graphique_d_evolution(theme, legende, nom_du_pea, graphique, comparaison=None, allegement=0):
    """La progression du PEA, et en dessous celle de l'indice, à la même échelle.

    « allegement » sert aux mails trop lourds : 1 garde un point sur deux, 2 retire aussi les
    colonnes de l'indice, 3 toutes les colonnes. Les chiffres, eux, restent toujours.
    """
    dates = graphique["dates"]
    points = graphique["pea"]
    autres = []
    if comparaison is not None:
        autres = comparaison["points"]
    if allegement >= 1:
        dates = un_sur_deux(dates)
        points = un_sur_deux(points)
        autres = un_sur_deux(autres)
    bornes = (min(points + autres), max(points + autres))
    pour_le_pea = nombre_d_emplacements(points, allegement)
    pour_l_indice = pour_le_pea
    axe = dates_du_graphique(theme, dates, pour_le_pea)
    if allegement >= 2:
        pour_l_indice = 0
    if allegement >= 3:
        pour_le_pea = 0
        axe = ""

    bloc = petite_note(theme, legende, 0)
    bloc += une_courbe(theme, nom_du_pea, "", points, bornes, theme["accent"], pour_le_pea)
    if comparaison is None:
        return bloc + axe
    indice = une_courbe(theme, propre(comparaison["nom"]), comparaison["note"], autres, bornes, theme["contexte"], pour_l_indice)
    if pour_l_indice:
        return bloc + indice + axe
    return bloc + axe + indice  # les dates restent sous les seules colonnes dessinées


def barres_de_la_semaine(theme, lignes):
    """Une barre par ligne : à droite du trait si elle monte, à gauche si elle baisse."""
    lignes = lignes[:LIGNES_MAX]
    plus_haute = 0.0
    plus_basse = 0.0
    for ligne in lignes:
        plus_haute = max(plus_haute, ligne["variation"])
        plus_basse = max(plus_basse, -ligne["variation"])
    etendue = plus_haute + plus_basse
    if etendue == 0:
        etendue = 1
        plus_haute = 1
    part_gauche = round(100 * plus_basse / etendue)

    corps = ""
    for ligne in lignes:
        variation = ligne["variation"]
        a_gauche = ""
        a_droite = ""
        if variation < 0:
            longueur = max(2, round(100 * -variation / plus_basse))
            a_gauche = pave(theme["barre_baisse"], 10, "4px 0 0 4px", f"{longueur}%", "right")
        elif variation > 0:
            longueur = max(2, round(100 * variation / plus_haute))
            a_droite = pave(theme["barre_hausse"], 10, "0 4px 4px 0", f"{longueur}%")
        cellules = ""
        if part_gauche > 0:
            cellules += f'<td width="{part_gauche}%" align="right" valign="middle">{a_gauche}</td>'
        if part_gauche < 100:
            cellules += (
                f'<td width="{100 - part_gauche}%" valign="middle" style="border-left:1px solid {theme["contexte"]};">'
                f"{a_droite}</td>"
            )
        ecart = f"padding:{theme['ligne']}px 0;"
        police = f"font-size:{theme['taille_texte']}px;line-height:1.3;color:{theme['encre']};"
        corps += (
            f'<tr><td width="38%" style="{ecart}{police}font-family:{theme["police_texte"]};">{propre(ligne["nom"])}</td>'
            f'<td style="{ecart}padding-left:10px;">{tableau(f"<tr>{cellules}</tr>")}</td>'
            f'<td width="76" align="right" style="{ecart}{police}white-space:nowrap;font-family:{theme["police_chiffres"]};">'
            f'{pourcent_fr(variation, 1)}</td></tr>'
        )
    return tableau(corps)
