"""Les quatre mails : la newsletter (et son bilan), l'alerte, le rappel et le mail de test.

L'IA n'écrit jamais de HTML. Elle donne du texte, ce module fait la page : c'est
plus fiable, et ça ne coûte aucun crédit. Les rubriques sont dans blocs.py, les petits
morceaux dans briques.py.
"""

from urllib.parse import quote_plus

from moteur.alertes import fait_marquant
from moteur.blocs import (
    bloc_a_noter, bloc_a_surveiller, bloc_achat, bloc_actualites, bloc_agenda, bloc_alertes, bloc_annonce, bloc_astuce, bloc_calendrier,
    bloc_conseiller, bloc_entete, bloc_essentiel, bloc_indices, bloc_messages, bloc_mini_lecon, bloc_pea, bloc_pied, bloc_point,
    bloc_rappel, bloc_suivies, bloc_titres_presse, interieur_du_rappel,
)
from moteur.briques import (
    ALLEGEMENT_DU_TEXTE, assembler, couleur_variation, dire_html, grand_titre, lien, paragraphe, petite_note, propre, rangee, selon,
    tableau,
)
from moteur.outils import euros_fr, nombre_fr, pourcent_fr, prix_fr
from moteur.tournures import dire

# Certaines IA ne savent pas envoyer une page de plus de 64 Ko sans la recopier, et Gmail coupe à 102 Ko.
POIDS_MAX = 63_500


def composer_newsletter_legere(theme, donnees, contenu):
    """La newsletter, allégée par étapes si la page est trop lourde pour partir sans encombre.

    Le graphique se simplifie d'abord (1 à 3), puis c'est l'écriture du mail qui se resserre (4).
    Aucune information ne disparaît.
    """
    page = composer_newsletter(theme, donnees, contenu)
    for allegement in range(1, ALLEGEMENT_DU_TEXTE + 1):
        if len(page.encode("utf-8")) <= POIDS_MAX:
            break
        plus_leger = {**theme, "leger": allegement >= ALLEGEMENT_DU_TEXTE}
        page = composer_newsletter(plus_leger, {**donnees, "allegement": allegement}, contenu)
    return page


def composer_newsletter(theme, donnees, contenu):
    """La newsletter du jour, ou le bilan de la semaine."""
    indices = selon(donnees, "rubriques.indices", "oui", bloc_indices(theme, donnees))
    essentiel = bloc_essentiel(theme, donnees, contenu)
    sur_le_pea = (
        bloc_alertes(theme, donnees) + bloc_a_noter(theme, donnees) + bloc_point(theme, donnees) + bloc_pea(theme, donnees)
        + bloc_calendrier(theme, donnees) + bloc_suivies(theme, donnees) + bloc_conseiller(theme, donnees, contenu)
    )
    actualite = bloc_actualites(theme, donnees, contenu) + bloc_titres_presse(theme, donnees, contenu) + bloc_a_surveiller(theme, contenu)

    rangees = bloc_entete(theme, donnees, donnees["nom_edition"])
    if theme["style"] == "terminal":
        rangees += indices + essentiel  # sur un terminal, les chiffres d'abord
    else:
        rangees += essentiel + indices
    rangees += selon(donnees, "rubriques.pea_en_tete", "oui", sur_le_pea)
    rangees += actualite
    rangees += selon(donnees, "rubriques.pea_en_tete", "non", sur_le_pea)
    rangees += bloc_agenda(theme, donnees, contenu)
    rangees += bloc_mini_lecon(theme, donnees, contenu)
    rangees += bloc_messages(theme, contenu)
    rangees += bloc_achat(theme, donnees)
    rangees += bloc_rappel(theme, donnees)
    rangees += bloc_annonce(theme, donnees)
    rangees += bloc_astuce(theme, donnees)
    rangees += bloc_pied(theme, donnees, True)

    apercu = ""
    if contenu.get("essentiel"):
        apercu = contenu["essentiel"][0]
    return assembler(theme, donnees["titre"], apercu, rangees)


def verbe_du_mouvement(variation):
    """« perd » ou « gagne »."""
    if variation < 0:
        return "perd"
    return "gagne"


def composer_alerte(theme, donnees, alertes):
    """Le petit mail d'alerte : les faits, l'effet sur le PEA, et où chercher la cause."""
    rangees = bloc_entete(theme, donnees, "alerte de séance", True)
    regle = str(donnees["options"].get("alertes.ma_regle") or "").strip()
    if regle and alertes[0]["variation"] < 0:
        rangees += rangee(theme, paragraphe(theme, "<b>" + dire_html(donnees, "ma_regle", regle=propre(regle)) + "</b>", 0), 22)
    for alerte in alertes:
        verbe = verbe_du_mouvement(alerte["variation"])
        bloc = grand_titre(theme, propre(f"{alerte['nom']} {fait_marquant(alerte)}"), 28, couleur_variation(theme, alerte["variation"]))
        unite = " " + (alerte["devise"] or "")
        if alerte["devise"] == "EUR":
            unite = " €"
        texte = (
            f"Cours relevé à {alerte['heure']} : {nombre_fr(alerte['cours'])}{unite.rstrip()}, "
            f"contre {nombre_fr(alerte['veille'])} à la clôture précédente."
        )
        bloc += paragraphe(theme, propre(texte), 10)
        if alerte["franchi"] is not None:
            franchi = alerte["franchi"]
            phrase = dire_html(donnees, franchi["cle"], nom=propre(alerte["nom"]), cours=propre(prix_fr(alerte["cours"])), prix=propre(prix_fr(franchi["prix"])))
            bloc += paragraphe(theme, phrase, 6)
        if alerte["pourquoi"]:
            bloc += paragraphe(theme, dire_html(donnees, "noter_pourquoi", pourquoi=propre(alerte["pourquoi"])), 6)
        suite = ""
        if alerte.get("effet") is not None:
            phrase = dire_html(donnees, "effet", verbe=verbe, montant=euros_fr(abs(alerte["effet"])))
            suite += selon(donnees, "rubriques.montants", "oui", phrase + " ")
        if alerte.get("poids") is not None:
            tournure = "poids_partiel" if donnees["suivi"] == "partiel" else "poids"
            suite += dire_html(donnees, tournure, poids=nombre_fr(alerte["poids"], 0))
        if suite:
            bloc += paragraphe(theme, suite, 6)
        recherche = "https://news.google.com/search?q=" + quote_plus(alerte["nom"] + " bourse") + "&hl=fr&gl=FR&ceid=FR:fr"
        texte = "Ce mail est écrit par un script : il ne connaît pas la cause. " + lien(
            theme, recherche, f"Voir l'actualité de {alerte['nom']}"
        )
        rangees += rangee(theme, bloc + paragraphe(theme, texte + ".", 6), 26)

    note = dire_html(donnees, "horizon_" + donnees["horizon"])
    note += propre(f" Seuil réglé à {nombre_fr(donnees['seuil'], 1)} %, un seul mail par valeur et par jour.")
    rangees += rangee(theme, petite_note(theme, note, 0), 22)
    rangees += bloc_pied(theme, donnees)
    apercu = f"{alertes[0]['nom']} : {pourcent_fr(alertes[0]['variation'], 1)} à {alertes[0]['heure']}"
    return assembler(theme, "Alerte", apercu, rangees)


def composer_rappel(theme, donnees):
    """Le même message que dans la newsletter, mais seul dans son mail."""
    titre = dire(donnees, "rappel_titre")
    rangees = bloc_entete(theme, donnees, "mise à jour du portefeuille", True)
    bloc = grand_titre(theme, propre(titre), 26) + f'<div style="padding-top:12px;">{interieur_du_rappel(theme, donnees)}</div>'
    rangees += rangee(theme, bloc, 26) + bloc_pied(theme, donnees)
    return assembler(theme, "Mise à jour du portefeuille", titre, rangees)


def composer_test(theme, donnees, resume):
    """Le mail envoyé à la fin de l'installation."""
    titre = dire(donnees, "test_titre")
    rangees = bloc_entete(theme, donnees, "mail de test", True)
    bloc = grand_titre(theme, propre(titre), 26) + paragraphe(theme, dire_html(donnees, "test_texte"), 10)
    lignes = ""
    for nom, valeur in resume:
        case = f"border-top:1px solid {theme['filet']};padding:{theme['ligne']}px 0;font-family:{theme['police_texte']};"
        lignes += (
            f'<tr><td valign="top" style="{case}font-size:{theme["taille_petit"]}px;color:{theme["gris"]};" width="45%">'
            f'{propre(nom)}</td><td valign="top" style="{case}font-size:{theme["taille_texte"]}px;'
            f'color:{theme["encre"]};">{propre(valeur)}</td></tr>'
        )
    rangees += rangee(theme, bloc + '<div style="padding-top:16px;">' + tableau(lignes) + "</div>", 26)
    rangees += rangee(theme, paragraphe(theme, dire_html(donnees, "test_prudence"), 0), 18)
    rangees += bloc_pied(theme, donnees)
    return assembler(theme, "Mail de test", titre + ".", rangees)
