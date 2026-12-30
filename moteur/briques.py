"""Les petits morceaux d'un mail : rangées, paragraphes, liens, titres de rubrique.

Un mail n'est pas une page web : pas de feuille de style, pas de script, pas de
police à télécharger. Tout est écrit dans des tableaux avec des styles en ligne,
ce qui s'affiche de la même façon dans Gmail, Outlook, Apple Mail ou Yahoo.

Chaque messagerie retire les styles qu'elle ne connaît pas. Piège rencontré en vrai :
« background » disparaît en chemin, « background-color » passe. La liste des styles
permis est dans tests/test_mails.py.
"""

import re

from moteur.outils import ESPACE_INSECABLE, echapper
from moteur.styles import SANS, TITRE_DEJA_GRAND
from moteur.tournures import TOURNURES

ALLEGEMENT_DU_TEXTE = 4  # la dernière étape d'un mail trop lourd, après celles du graphique

# ------------------------------------------------------------------ textes

def propre(texte):
    """Rend un texte sûr et met les espaces insécables de la typographie française."""
    texte = echapper(texte)
    texte = re.sub(r" ([:;?!%»€])", ESPACE_INSECABLE + r"\1", texte)
    texte = re.sub(r"(\d) h (\d\d)\b", r"\1" + ESPACE_INSECABLE + "h" + ESPACE_INSECABLE + r"\2", texte)
    texte = texte.replace("« ", "«" + ESPACE_INSECABLE)
    return texte


def couleur_variation(theme, variation):
    """La couleur d'une hausse ou d'une baisse. Le signe est toujours écrit en plus."""
    if variation is None or round(variation, 2) == 0:
        return theme["gris"]
    if variation > 0:
        return theme["hausse"]
    return theme["baisse"]


def agrandir(page, facteur):
    """Grossit tous les textes d'un mail. Les très grands titres grossissent deux fois moins."""
    if facteur == 1:
        return page

    def nouvelle_taille(trouve):
        taille = int(trouve.group(1))
        applique = facteur
        if taille >= TITRE_DEJA_GRAND:
            applique = 1 + (facteur - 1) / 2
        return f"font-size:{int(taille * applique + 0.5)}px"

    return re.sub(r"font-size:(\d+)px", nouvelle_taille, page)


# ---------------------------------------------------- contenus au choix

def selon(donnees, option, valeur, contenu):
    """Montre un contenu seulement si l'option a cette valeur.

    Pour l'aperçu du tableau de bord, tout est gardé entre deux repères : la page
    montre ou cache le contenu quand on change le réglage.
    """
    if donnees.get("reperes"):
        nom = f"{option}={valeur}"
        return f"<!--[{nom}-->{contenu}<!--{nom}]-->"
    actuelle = donnees["options"][option]
    if isinstance(actuelle, bool):
        actuelle = "non"
        if donnees["options"][option]:
            actuelle = "oui"
    if str(actuelle) == str(valeur):
        return contenu
    return ""


def occasionnel(donnees, contenu):
    """Un bloc qui n'arrive que certains jours. L'aperçu du tableau de bord ne le montre que si on le demande."""
    if donnees.get("reperes") and contenu:
        return f"<!--[jour=charge-->{contenu}<!--jour=charge]-->"
    return contenu


def dire_html(donnees, cle, **valeurs):
    """Une phrase du moteur, prête à afficher, en « tu » ou en « vous ».

    Les valeurs glissées dans la phrase doivent déjà être sûres (un nom passe par « propre »).
    """
    tutoiement, vouvoiement = TOURNURES[cle]
    if tutoiement == vouvoiement:
        return propre(tutoiement).format(**valeurs)
    return (
        selon(donnees, "lecture.tu_ou_vous", "tu", propre(tutoiement).format(**valeurs))
        + selon(donnees, "lecture.tu_ou_vous", "vous", propre(vouvoiement).format(**valeurs))
    )


# ------------------------------------------------------------- morceaux

def rangee(theme, contenu, haut, cote=None, bas=0, fond=None):
    """Une rangée du mail, sur toute la largeur."""
    if cote is None:
        cote = theme["marge"]
    if fond is None:
        fond = theme["fond"]
    police = ""
    if theme.get("leger"):
        police = f"font-family:{theme['police_texte']};color:{theme['encre']};"
    return (
        f'<tr><td bgcolor="{fond}" style="background-color:{fond};{police}padding:{haut}px {cote}px {bas}px {cote}px;">'
        f"{contenu}</td></tr>\n"
    )


def tableau(lignes):
    """Un tableau sur toute la largeur."""
    return (
        '<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" '
        'style="border-collapse:collapse;">' + lignes + "</table>"
    )


def paragraphe(theme, texte, haut=8, couleur=None, taille=None):
    """Un paragraphe de texte courant. Le texte doit déjà être sûr.

    Dans un mail trop lourd (« leger »), la police et l'encre sont écrites une fois par rangée au lieu
    d'une fois par paragraphe. L'aspect est le même, mais de vieux Outlook peuvent changer la police.
    """
    if couleur is None:
        couleur = theme["encre"]
    if taille is None:
        taille = theme["taille_texte"]
    police = f"font-family:{theme['police_texte']};"
    encre = f"color:{couleur};"
    if theme.get("leger"):
        police = ""
        if couleur == theme["encre"]:
            encre = ""
    return f'<p style="margin:{haut}px 0 0;{police}font-size:{taille}px;line-height:1.55;{encre}">{texte}</p>'


def petite_note(theme, texte, haut=8):
    """Une précision en petit et en gris. Le texte doit déjà être sûr."""
    return paragraphe(theme, texte, haut, theme["gris"], theme["taille_petit"])


def grand_titre(theme, texte, taille, couleur=None):
    """Le titre principal d'un petit mail (alerte, rappel, test). Le texte doit déjà être sûr."""
    if couleur is None:
        couleur = theme["accent"]
    return (
        f'<p style="margin:0;font-family:{theme["police_titres"]};font-size:{taille}px;line-height:1.25;'
        f'font-weight:bold;color:{couleur};">{texte}</p>'
    )


def lien(theme, adresse, texte):
    """Un lien souligné dans la couleur principale."""
    return (
        f'<a href="{echapper(adresse)}" style="color:{theme["accent"]};'
        f'text-decoration:underline;">{propre(texte)}</a>'
    )


def bouton(theme, adresse, texte, plein=True):
    """Un bouton plein, ou un simple contour pour le deuxième choix."""
    couleurs = f"background-color:{theme['accent']};color:{theme['fond']};"
    if not plein:
        couleurs = f"color:{theme['accent']};"
    return (
        f'<a href="{echapper(adresse)}" style="display:inline-block;{couleurs}border:1px solid {theme["accent"]};'
        f"text-decoration:none;font-family:{SANS};font-size:15px;font-weight:bold;margin:12px 10px 0 0;"
        f'padding:11px 18px;border-radius:6px;">{propre(texte)}</a>'
    )


def barre(theme, pourcent):
    """Une barre horizontale faite de deux cellules : elle s'affiche partout, sans image."""
    largeur = max(1, min(100, round(pourcent)))
    vide = 'font-size:0;line-height:0;height:5px;">&nbsp;</td>'
    cellules = f'<td width="{largeur}%" bgcolor="{theme["accent"]}" style="background-color:{theme["accent"]};{vide}'
    if largeur < 100:
        cellules += f'<td width="{100 - largeur}%" bgcolor="{theme["filet"]}" style="background-color:{theme["filet"]};{vide}'
    return tableau("<tr>" + cellules + "</tr>")


def boite(theme, interieur, haut=None, pleine=True):
    """Un encadré : fond teinté, ou simple filet."""
    if haut is None:
        haut = theme["bloc"]
    if theme["style"] == "epure":
        return rangee(theme, interieur, haut)
    decor = f'border:1px solid {theme["filet"]};'
    if pleine:
        decor = f'background-color:{theme["claire"]};'
    return rangee(theme, f'<div style="{decor}padding:18px 20px;border-radius:6px;">{interieur}</div>', haut)


def titre_section(theme, texte, legende=""):
    """Le titre d'une rubrique, avec une légende facultative à droite. Le titre doit déjà être sûr."""
    petit = f"font-family:{SANS};font-size:12px;color:{theme['gris']};"
    entier = ""
    if legende:
        entier = "white-space:nowrap;"  # sur un téléphone, c'est la légende qui passe à la ligne, pas le titre
    legende = propre(legende)
    if theme["style"] == "terminal":
        ligne = (
            f'<tr><td style="{entier}font-family:{SANS};font-size:13px;font-weight:bold;color:{theme["accent"]};">'
            f'{texte}</td><td align="right" style="{petit}">{legende}</td></tr>'
        )
        interieur = (
            f'<div style="background-color:{theme["claire"]};border-top:2px solid {theme["accent"]};'
            f'padding:6px {theme["marge"]}px;">{tableau(ligne)}</div>'
        )
        return rangee(theme, interieur, theme["bloc"], 0)

    if theme["style"] == "quotidien":
        filet = f"border-top:1px solid {theme['encre']};padding-top:8px;"
        ligne = (
            f'<tr><td style="{filet}{entier}font-family:{SANS};font-size:14px;font-weight:bold;color:{theme["accent"]};">'
            f'{texte}</td><td align="right" style="{filet}{petit}">{legende}</td></tr>'
        )
        return rangee(theme, tableau(ligne), theme["bloc"])

    taille = 22
    if theme["style"] == "epure":
        taille = 16
    ligne = (
        f'<tr><td style="{entier}font-family:{SANS};font-size:{taille}px;font-weight:bold;line-height:1.25;'
        f'color:{theme["accent"]};">{texte}</td>'
        f'<td align="right" valign="bottom" style="{petit}">{legende}</td></tr>'
    )
    return rangee(theme, tableau(ligne), theme["bloc"])


def assembler(theme, titre_page, apercu, rangees):
    """La page complète, prête à envoyer."""
    schema = "light"
    if theme["sombre"]:
        schema = "dark"
    page = (
        '<!DOCTYPE html>\n<html lang="fr">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f'<meta name="color-scheme" content="{schema}">\n<meta name="supported-color-schemes" content="{schema}">\n'
        f"<title>{propre(titre_page)}</title>\n</head>\n"
        f'<body style="margin:0;padding:0;background-color:{theme["fond"]};">\n'
        f'<div style="display:none;max-height:0;overflow:hidden;opacity:0;">{propre(apercu)}</div>\n'
        f'<table role="presentation" width="100%" cellpadding="0" cellspacing="0" border="0" style="background-color:{theme["fond"]};">'
        '<tr><td align="center" style="padding:0;">\n'
        f'<table role="presentation" width="{theme["largeur"]}" cellpadding="0" cellspacing="0" border="0" '
        f'style="width:100%;max-width:{theme["largeur"]}px;background-color:{theme["fond"]};text-align:left;">\n'
        + rangees
        + "</table>\n</td></tr></table>\n</body>\n</html>\n"
    )
    return agrandir(page, theme["agrandir"])
