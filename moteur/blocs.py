"""Les rubriques de la newsletter, une fonction par rubrique.

Chaque fonction renvoie du HTML, ou une chaîne vide quand il n'y a rien à dire :
une rubrique sans contenu disparaît, elle n'affiche jamais « aucune nouvelle ».
"""

from urllib.parse import quote

from moteur.briques import (
    ALLEGEMENT_DU_TEXTE, barre, boite, bouton, couleur_variation, dire_html, lien, occasionnel, paragraphe, petite_note, propre, rangee, selon,
    tableau, titre_section,
)
from moteur.graphiques import barres_de_la_semaine, graphique_d_evolution
from moteur.outils import (
    ESPACE_INSECABLE, compter, cours_fr, date_abregee, date_courte, date_longue, echapper, en_titres, euros_fr, euros_signes_fr,
    lire_date, majuscule, nom_et_date, nombre_fr, pourcent_fr,
)
from moteur.portefeuille import enumerer
from moteur.styles import BLANC, SANS
from moteur.tournures import dire

LIGNES_PEA_MAX = 8
EDITION_ORDINAIRE = "édition du "
# Les deux sites acceptent une question dans leur adresse et attendent que la personne l'envoie elle-même.
ASSISTANTS = {
    "claude": ("Claude", "https://claude.ai/new?q="),
    "chatgpt": ("ChatGPT", "https://chatgpt.com/?q="),
}


# ---------------------------------------------------------------- en-tête

def lien_ecouter(donnees, petit_mail, couleur):
    """« Écouter », à côté de la date. Il ouvre la page de la personne, qui lit la newsletter à voix haute."""
    if petit_mail or not donnees.get("lien_ecouter"):
        return ""
    adresse = echapper(donnees["lien_ecouter"])
    texte = f'&nbsp;&middot; <a href="{adresse}" style="color:{couleur};text-decoration:underline;">Écouter</a>'
    return selon(donnees, "lecture.ecouter", "oui", texte)


def entete_terminal(theme, donnees, edition, petit_mail):
    """Une barre de couleur, dense."""
    date_chiffres = lire_date(donnees["jour"]).strftime("%d/%m/%Y")
    if not edition.startswith(EDITION_ORDINAIRE):
        date_chiffres += " " + edition
    ligne = (
        f'<tr><td style="font-family:{SANS};font-size:18px;font-weight:bold;color:{BLANC};">{propre(donnees["titre"])}</td>'
        f'<td align="right" style="font-family:{theme["police_chiffres"]};font-size:12px;color:{BLANC};">'
        f"{propre(date_chiffres)}{lien_ecouter(donnees, petit_mail, BLANC)}</td></tr>"
    )
    return rangee(theme, tableau(ligne), 13, None, 13, theme["principale"])


def entete_quotidien(theme, donnees, edition, petit_mail):
    """La une d'un journal : la date, le titre centré, deux filets."""
    encre = theme["encre"]
    legende = f"font-family:{theme['police_texte']};font-size:13px;color:{theme['gris']};padding:7px 0;"
    a_droite = ""
    if duree_affichee(donnees, petit_mail):
        a_droite = f"{donnees['duree']}{ESPACE_INSECABLE}min"
        if not donnees.get("lien_ecouter"):
            a_droite += " de lecture"
    a_droite += lien_ecouter(donnees, petit_mail, theme["accent"])
    rien = 'font-size:0;line-height:0;">&nbsp;</td></tr>'
    lignes = (
        f'<tr><td colspan="2" style="border-top:3px solid {encre};border-bottom:1px solid {encre};height:3px;{rien}'
        f'<tr><td style="{legende}">{propre(majuscule(edition))}</td>'
        f'<td align="right" style="{legende}">{a_droite}</td></tr>'
        f'<tr><td colspan="2" style="border-top:1px solid {encre};{rien}'
    )
    contenu = (
        f'<p style="margin:0;text-align:center;font-family:{theme["police_texte"]};font-size:14px;'
        f'color:{theme["gris"]};">{propre(majuscule(date_longue(lire_date(donnees["jour"]))))}</p>'
        f'<p style="margin:4px 0 12px;text-align:center;font-family:{theme["police_titres"]};font-size:40px;'
        f'line-height:1.1;font-weight:bold;letter-spacing:-0.5px;color:{encre};">{propre(donnees["titre"])}</p>'
        + tableau(lignes)
    )
    return rangee(theme, contenu, 26)


def duree_affichee(donnees, petit_mail):
    """Le temps de lecture n'a de sens que pour un texte écrit par l'IA : des titres de presse se parcourent."""
    return not petit_mail and not donnees.get("sans_ia")


def bloc_entete(theme, donnees, edition, petit_mail=False):
    """Le haut du mail : le nom, la date, l'édition. Un petit mail n'affiche pas de durée de lecture."""
    if theme["style"] == "terminal":
        return entete_terminal(theme, donnees, edition, petit_mail)
    if theme["style"] == "quotidien":
        return entete_quotidien(theme, donnees, edition, petit_mail)

    a_droite = date_courte(lire_date(donnees["jour"]))
    if duree_affichee(donnees, petit_mail):
        a_droite += f", {donnees['duree']}{ESPACE_INSECABLE}min"
    ligne = (
        f'<tr><td style="font-family:{SANS};font-size:16px;font-weight:bold;color:{theme["accent"]};">{propre(donnees["titre"])}</td>'
        f'<td align="right" style="font-family:{SANS};font-size:13px;color:{theme["gris"]};">'
        f'{propre(a_droite)}{lien_ecouter(donnees, petit_mail, theme["accent"])}</td></tr>'
    )
    if theme["style"] == "epure":
        return rangee(theme, tableau(ligne), 28)
    bas = 0
    if petit_mail:
        bas = 22
    return rangee(theme, tableau(ligne), 24, None, bas, theme["claire"])


def note_du_jour(donnees):
    """Un jour particulier : la Bourse est fermée, ou ferme plus tôt."""
    if donnees["edition"] == "bilan":
        return ""
    if donnees.get("marche_ferme"):
        return f"La Bourse de Paris est fermée aujourd'hui : c'est {donnees['marche_ferme']}."
    if donnees.get("seance_courte"):
        return "Séance courte aujourd'hui : la Bourse de Paris ferme à 14 h 05."
    return ""


def bloc_essentiel(theme, donnees, contenu):
    """Le message principal du jour, en quelques phrases."""
    phrases = contenu.get("essentiel", [])
    note = note_du_jour(donnees)

    if theme["style"] in ("lettre", "epure"):
        return essentiel_en_lettre(theme, donnees, contenu, phrases, note)
    if theme["style"] == "quotidien":
        return essentiel_en_une(theme, phrases, note)

    lignes = ""
    if note:
        lignes += (
            f'<tr><td style="font-family:{SANS};font-size:14px;font-weight:bold;color:{theme["baisse"]};'
            f'padding:0 0 6px;">{propre(note)}</td></tr>'
        )
    for phrase in phrases:
        lignes += (
            f'<tr><td style="font-family:{SANS};font-size:14px;line-height:1.5;color:{theme["encre"]};'
            f'padding:4px 0;border-bottom:1px solid {theme["filet"]};">{propre(phrase)}</td></tr>'
        )
    return rangee(theme, tableau(lignes), 12)


def essentiel_en_lettre(theme, donnees, contenu, phrases, note):
    """« Bonjour Camille, » puis les phrases, comme dans une lettre."""
    bonjour = "Bonjour,"
    if donnees.get("prenom"):
        bonjour = f"Bonjour {donnees['prenom']},"
    if theme["style"] == "epure":
        bloc = paragraphe(theme, propre(bonjour), 0)
    else:
        bloc = (
            f'<p style="margin:0;font-family:{SANS};font-size:28px;line-height:1.2;font-weight:bold;'
            f'color:{theme["accent"]};">{propre(bonjour)}</p>'
        )
    if contenu.get("introduction"):
        bloc += paragraphe(theme, propre(contenu["introduction"]), 10)
    if note:
        bloc += paragraphe(theme, propre(note), 10)
    for phrase in phrases:
        bloc += paragraphe(theme, propre(phrase), 10)
    if theme["style"] == "epure":
        return rangee(theme, bloc, 20)
    return rangee(theme, bloc, 26, None, 28, theme["claire"])


def essentiel_en_une(theme, phrases, note):
    """La première phrase en grand, comme un titre de une."""
    bloc = ""
    if note:
        bloc += paragraphe(theme, f"<i>{propre(note)}</i>", 0, theme["gris"])
    for numero, phrase in enumerate(phrases):
        haut = 10
        taille = 17
        if numero == 0:
            haut = 8
            taille = 21
        bloc += (
            f'<p style="margin:{haut}px 0 0;font-family:{theme["police_titres"]};font-size:{taille}px;'
            f'line-height:1.42;color:{theme["encre"]};">{propre(phrase)}</p>'
        )
    return rangee(theme, bloc, 14)


# ------------------------------------------------------------ les marchés

def bloc_indices(theme, donnees):
    """Les cinq indices : une liste, une bande de chiffres ou une phrase selon le style."""
    indices = []
    for indice in donnees["indices"]:
        if indice["cours"] is not None:
            indices.append(indice)
    if not indices:
        return ""
    legende = donnees["legende_indices"]
    titre = titre_section(theme, "Les marchés", legende)

    if theme["style"] == "epure":
        morceaux = []
        for indice in indices:
            texte = f"{propre(nom_et_date(indice))} <b>{pourcent_fr(indice['variation'])}</b>"
            morceaux.append(f'<span style="white-space:nowrap;">{texte}</span>')  # le nom et son chiffre sur la même ligne
        return titre + rangee(theme, paragraphe(theme, ", ".join(morceaux) + ".", 0), 6)

    liste = titre + rangee(theme, liste_d_indices(theme, indices), 8)
    if theme["style"] == "lettre":
        return liste
    # Cinq colonnes de gros chiffres ne tiennent pas sur un téléphone : en gros caractères, on passe à la liste.
    resultat = selon(donnees, "apparence.taille_texte", "normale", bande_d_indices(theme, indices, legende))
    for taille in ("grande", "tres_grande"):
        resultat += selon(donnees, "apparence.taille_texte", taille, liste)
    return resultat


def liste_d_indices(theme, indices):
    """Un indice par ligne : son nom, son niveau, sa variation."""
    lignes = ""
    for indice in indices:
        case = (
            f"border-bottom:1px solid {theme['filet']};padding:{theme['ligne']}px 0;"
            f"font-family:{theme['police_texte']};font-size:{theme['taille_texte']}px;"
        )
        lignes += (
            f'<tr><td style="{case}color:{theme["encre"]};">{propre(nom_et_date(indice))}</td>'
            f'<td align="right" style="{case}color:{theme["encre"]};">{nombre_fr(indice["cours"], 0)}</td>'
            f'<td align="right" style="{case}padding-left:14px;font-weight:bold;white-space:nowrap;'
            f'color:{couleur_variation(theme, indice["variation"])};">{pourcent_fr(indice["variation"])}</td></tr>'
        )
    return tableau(lignes)


def bande_d_indices(theme, indices, legende):
    """Les indices côte à côte : sur fond noir pour le terminal, entre des filets pour le quotidien."""
    terminal = theme["style"] == "terminal"
    couleur_nom = theme["gris"]
    couleur_niveau = theme["encre"]
    taille_niveau = 17
    if terminal:
        couleur_nom = "#C9CCD1"
        couleur_niveau = BLANC
        taille_niveau = 14
    noms = ""
    niveaux = ""
    variations = ""
    largeur = round(100 / len(indices))
    for numero, indice in enumerate(indices):
        couleur = couleur_variation(theme, indice["variation"])
        if terminal:
            couleur = theme["bande_hausse"]
            if indice["variation"] is None or round(indice["variation"], 2) == 0:
                couleur = BLANC
            elif indice["variation"] < 0:
                couleur = theme["bande_baisse"]
        bordure = "padding-right:6px;"  # deux noms voisins ne doivent pas se toucher
        if numero > 0 and not terminal:
            bordure = f"border-left:1px solid {theme['filet']};padding-left:8px;"
        noms += (
            f'<td width="{largeur}%" valign="bottom" style="{bordure}font-family:{SANS};font-size:11px;'
            f'line-height:1.25;color:{couleur_nom};">{propre(nom_et_date(indice))}</td>'
        )
        niveaux += (
            f'<td style="{bordure}font-family:{theme["police_chiffres"]};font-size:{taille_niveau}px;'
            f'line-height:1.35;font-weight:bold;color:{couleur_niveau};">{nombre_fr(indice["cours"], 0)}</td>'
        )
        variations += (
            f'<td style="{bordure}font-family:{theme["police_chiffres"]};font-size:12px;line-height:1.3;'
            f'font-weight:bold;color:{couleur};">{pourcent_fr(indice["variation"])}</td>'
        )
    bande = tableau(f"<tr>{noms}</tr><tr>{niveaux}</tr><tr>{variations}</tr>")
    if terminal:
        date = f'<p style="margin:7px 0 0;font-family:{SANS};font-size:11px;line-height:1.3;color:{couleur_nom};">{propre(legende)}</p>'
        return rangee(theme, bande + date, 10, None, 11, theme["bande"])
    return rangee(theme, bande + petite_note(theme, propre(legende)), 18)


# ----------------------------------------------------------------- le PEA

TITRES_COLONNES = {"cours": "Cours", "variation": "Jour", "gain_pct": "Plus-value", "poids": "Poids"}


def texte_colonne(ligne, colonne):
    """Le contenu d'une case du tableau du PEA."""
    if colonne == "cours":
        return cours_fr(ligne["cours"])
    if colonne == "poids":
        if ligne["poids"] is None:
            return "n/d"
        return nombre_fr(ligne["poids"], 0) + ESPACE_INSECABLE + "%"
    if colonne == "gain_pct":
        return pourcent_fr(ligne["gain_pct"], 1)
    trouve_le = lire_date(ligne.get("prix_du") or "")
    if ligne["variation"] is None and trouve_le is not None:
        return f"au {trouve_le.day}/{trouve_le.month:02d}"  # un fonds sans cotation, ou une Bourse restée fermée : la date du prix
    return pourcent_fr(ligne["variation"])


def tableau_pea(theme, pea, avec_repartition):
    """Les lignes du PEA, la plus grosse en premier, avec une barre pour le poids."""
    colonnes = []
    for colonne in theme["colonnes_pea"]:
        if colonne != "poids" or avec_repartition:
            colonnes.append(colonne)
    if pea["titres"] <= 0:  # aucune quantité connue : ni poids ni plus-value, seulement le cours et sa variation
        colonnes = ["cours", "variation"]
        if theme["style"] == "terminal":
            colonnes = ["variation"]  # le cours est déjà à côté du nom

    petit = f"font-family:{SANS};font-size:12px;color:{theme['gris']};padding:0 0 4px;"
    lignes = f'<tr><td style="{petit}">Ligne</td>'
    for colonne in colonnes:
        lignes += f'<td align="right" style="{petit}">{TITRES_COLONNES[colonne]}</td>'
    lignes += "</tr>"

    filet = f"border-top:1px solid {theme['filet']};"
    if theme["style"] == "epure":
        filet = ""
    for ligne in pea["lignes"][:LIGNES_PEA_MAX]:
        bas = f"{filet}padding:{theme['ligne']}px 0;"
        cours = ""
        if theme["style"] == "terminal" and ligne["cours"] is not None:
            # À côté du nom plutôt que dans une colonne : quatre colonnes ne tiennent pas sur un téléphone.
            cours = (
                f' <span style="font-family:{theme["police_chiffres"]};font-size:{theme["taille_petit"]}px;'
                f'color:{theme["gris"]};">{cours_fr(ligne["cours"])}</span>'
            )
        nom = (
            f'<div style="font-family:{theme["police_texte"]};font-size:{theme["taille_texte"]}px;line-height:1.3;'
            f'color:{theme["encre"]};">{propre(ligne["nom"])}{cours}</div>'
        )
        if avec_repartition and ligne["poids"] is not None and theme["style"] != "epure":
            nom += f'<div style="padding-top:5px;">{barre(theme, ligne["poids"])}</div>'
        lignes += f'<tr><td valign="top" style="{bas}">{nom}</td>'
        for colonne in colonnes:
            couleur = theme["encre"]
            if colonne in ("variation", "gain_pct"):
                couleur = couleur_variation(theme, ligne[colonne])
            lignes += (
                f'<td align="right" valign="top" style="{bas}padding-left:{theme["entre_colonnes"]}px;white-space:nowrap;'
                f'font-family:{theme["police_chiffres"]};font-size:{theme["taille_texte"]}px;line-height:1.3;'
                f'color:{couleur};">{texte_colonne(ligne, colonne)}</td>'
            )
        lignes += "</tr>"
    return tableau(lignes)


def ecart_en_texte(donnees, montant, pourcent, decimales=2):
    """« +181 € (+0,73 %) », ou seulement « +0,73 % » si la personne masque les montants."""
    complet = f"{euros_signes_fr(montant)} ({pourcent_fr(pourcent, decimales)})"
    return (
        selon(donnees, "rubriques.montants", "oui", complet)
        + selon(donnees, "rubriques.montants", "non", pourcent_fr(pourcent, decimales))
    )


def chiffre_principal(theme, texte):
    """Le grand chiffre en tête de la rubrique du PEA."""
    taille = 34
    if theme["style"] == "terminal":
        taille = 22
    return (
        f'<p style="margin:0;font-family:{theme["police_chiffres"]};font-size:{taille}px;line-height:1.2;'
        f'font-weight:bold;color:{theme["encre"]};">{texte}</p>'
    )


def phrases_du_pea(theme, donnees):
    """La valeur du PEA et ce qui a changé."""
    pea = donnees["pea"]
    if pea["total"] <= 0:
        return ""
    semaine = donnees.get("semaine")
    montant = pea["gain_jour"]
    pourcent = pea["variation_jour"]
    periode = "sur la séance"
    if semaine is not None and semaine["pourcent"] is not None:
        montant = semaine["montant"]
        pourcent = semaine["pourcent"]
        periode = "sur la semaine"

    couleur = couleur_variation(theme, pourcent)
    ecart = f'<b style="color:{couleur};">{euros_signes_fr(montant)} ({pourcent_fr(pourcent)})</b> {periode}'
    if theme["style"] == "epure":  # une phrase, comme dans une lettre
        avec_montants = paragraphe(theme, f"<b>{euros_fr(pea['total'])}</b>, {ecart}.", 0)
        sans_montants = paragraphe(theme, f'<b style="color:{couleur};">{pourcent_fr(pourcent)}</b> {periode}.', 0)
    else:
        avec_montants = chiffre_principal(theme, euros_fr(pea["total"])) + paragraphe(theme, ecart, 4)
        sans_montants = chiffre_principal(theme, pourcent_fr(pourcent)) + paragraphe(theme, majuscule(periode), 4)
    phrases = selon(donnees, "rubriques.montants", "oui", avec_montants)
    phrases += selon(donnees, "rubriques.montants", "non", sans_montants)
    derniere = donnees.get("derniere")
    if derniere is not None and semaine is None:
        ecart = ecart_en_texte(donnees, derniere["montant"], derniere["pourcent"], 1)
        phrases += paragraphe(theme, dire_html(donnees, "derniere", jour=date_courte(lire_date(derniere["depuis"])), ecart=ecart), 4)
    if pea.get("evolution"):
        evolution = pea["evolution"]
        ecart = ecart_en_texte(donnees, evolution["montant"], evolution["pourcent"], 1)
        phrase = dire_html(donnees, "mise_a_jour", jour=date_courte(lire_date(evolution["depuis"])), ecart=ecart)
        phrases += selon(donnees, "rubriques.evolution", "oui", paragraphe(theme, phrase, 4))
    if pea["gain"] is not None:
        ecart = ecart_en_texte(donnees, pea["gain"], pea["gain_pct"], 1)
        phrases += petite_note(theme, f"{propre('Plus-value latente :')} {ecart}, sur les lignes dont le prix d'achat est connu.", 4)
    return phrases


def bloc_graphique(theme, donnees):
    """La progression du PEA, seule ou comparée à un indice."""
    graphique = donnees.get("graphique")
    if graphique is None:
        if not donnees.get("graphique_dans"):
            return ""
        quand = "à la prochaine newsletter"
        if donnees["graphique_dans"] > 1:
            quand = f"dans {donnees['graphique_dans']} newsletters"
        annonce = petite_note(theme, dire_html(donnees, "graphique_bientot", quand=quand), 0)
        return selon(donnees, "rubriques.graphique", "oui", rangee(theme, annonce, 8))
    legende = dire_html(donnees, "graphique", jour=date_courte(lire_date(graphique["dates"][0])))
    nom = dire_html(donnees, "ton_pea")
    if not donnees.get("reperes"):
        dessin = graphique_d_evolution(theme, legende, nom, graphique, graphique["comparaison"], donnees.get("allegement", 0))
    else:
        # Dans l'aperçu, la page choisit entre « seul » et « comparé », et remplace le nom de l'indice.
        dessin = selon(donnees, "pea.comparaison", "aucun", graphique_d_evolution(theme, legende, nom, graphique))
        dessin += selon(donnees, "pea.comparaison", "*", graphique_d_evolution(theme, legende, nom, graphique, graphique["comparaison"]))
    return selon(donnees, "rubriques.graphique", "oui", rangee(theme, dessin, 18))


def bloc_plafond(theme, donnees):
    """Où en sont les versements par rapport au plafond."""
    plafond = donnees["pea"].get("plafond")
    if plafond is None:
        return ""
    reste = dire_html(donnees, "reste", reste=euros_fr(plafond["reste"]))
    texte = propre(f"Versements : {euros_fr(plafond['verse'])} sur {euros_fr(plafond['plafond'])}.") + " " + reste
    en_pourcent = propre(f"Versements : {nombre_fr(plafond['pourcent'], 0)} % du plafond.")
    contenu = selon(donnees, "rubriques.montants", "oui", paragraphe(theme, texte, 0, None, theme["taille_petit"]))
    contenu += selon(donnees, "rubriques.montants", "non", paragraphe(theme, en_pourcent, 0, None, theme["taille_petit"]))
    if theme["style"] != "epure":
        contenu += f'<div style="padding-top:6px;">{barre(theme, plafond["pourcent"])}</div>'
    return selon(donnees, "rubriques.plafond", "oui", rangee(theme, contenu, 16))


def c_est_enregistre(theme, donnees, haut):
    """« C'est noté le 23 décembre. Achat de 5 titres… », une seule fois, juste après l'envoi de la personne."""
    note = donnees.get("note")
    if note is None:
        return ""
    jour = date_courte(lire_date(note["jour"]))
    if not note["changements"]:
        return paragraphe(theme, dire_html(donnees, "note_maj", jour=jour), haut)
    changements = propre(majuscule(" ; ".join(note["changements"])))
    return paragraphe(theme, dire_html(donnees, "note_changements", jour=jour, changements=changements), haut)


def notes_du_suivi(theme, donnees):
    """Ce qui vient d'être enregistré, puis ce que la newsletter ne sait pas. Dit chaque jour : un total partiel doit se voir."""
    notes = c_est_enregistre(theme, donnees, 8)
    if donnees.get("suivi") == "partiel":
        notes += petite_note(theme, dire_html(donnees, "suivi_partiel", manque=propre(enumerer(donnees["manque"]))), 8)
    if donnees.get("suivi") == "noms":
        notes += petite_note(theme, dire_html(donnees, "suivi_noms"), 8)
    return notes


def bloc_a_noter(theme, donnees):
    """Une date limite, un prix atteint, une baisse lente… Rien les autres jours."""
    lignes = ""
    for note in donnees.get("a_noter") or []:
        valeurs = {}
        for nom, valeur in note["valeurs"].items():
            valeurs[nom] = propre(valeur)
        texte = dire_html(donnees, note["cle"], **valeurs)
        if note["source_url"]:
            texte += f' <span style="font-size:{theme["taille_petit"]}px;">({lien(theme, note["source_url"], "source")})</span>'
        haut = 0 if not lignes else 10
        lignes += paragraphe(theme, texte, haut)
        if note["pourquoi"]:
            lignes += petite_note(theme, dire_html(donnees, "noter_pourquoi", pourquoi=propre(note["pourquoi"])), 3)
    if donnees.get("regle"):
        haut = 0 if not lignes else 12
        lignes += paragraphe(theme, "<b>" + dire_html(donnees, "ma_regle", regle=propre(donnees["regle"])) + "</b>", haut)
    if not lignes:
        return ""
    return occasionnel(donnees, titre_section(theme, "À noter") + rangee(theme, lignes, 10))


def bloc_point(theme, donnees):
    """Le mois en un coup d'œil : un petit tableau, une fois par mois."""
    point = donnees.get("point")
    if point is None:
        return ""
    if donnees.get("allegement", 0) >= ALLEGEMENT_DU_TEXTE:
        lignes = []
        for nom, texte in point["lignes"]:
            lignes.append(f"{propre(nom)}{ESPACE_INSECABLE}: <b>{propre(texte)}</b>")
        bloc = titre_section(theme, point["titre"]) + rangee(theme, paragraphe(theme, "<br>".join(lignes), 0), 10)
        return occasionnel(donnees, selon(donnees, "rubriques.point_du_mois", "oui", bloc))
    filet = f"border-top:1px solid {theme['filet']};"
    if theme["style"] == "epure":
        filet = ""
    lignes = ""
    for nom, texte in point["lignes"]:
        case = f"{filet}padding:{theme['ligne']}px 0;line-height:1.4;font-family:{theme['police_texte']};"
        lignes += (
            f'<tr><td width="40%" valign="top" style="{case}padding-right:12px;font-size:{theme["taille_petit"]}px;color:{theme["gris"]};">'
            f'{propre(nom)}</td><td valign="top" style="{case}font-size:{theme["taille_texte"]}px;color:{theme["encre"]};">{propre(texte)}</td></tr>'
        )
    bloc = titre_section(theme, point["titre"]) + rangee(theme, tableau(lignes), 10)
    return occasionnel(donnees, selon(donnees, "rubriques.point_du_mois", "oui", bloc))


def bloc_conseiller(theme, donnees, contenu):
    """Trois questions à poser au conseiller, dans la dernière newsletter avant son appel."""
    if donnees.get("conseiller") is None:
        return ""
    lignes = ""
    for question in contenu.get("questions_conseiller") or donnees["conseiller"]["questions"]:
        lignes += paragraphe(theme, "<b>&bull;</b> " + propre(question), 6)
    titre = dire(donnees, "conseiller", quand=donnees["conseiller"]["quand"])
    return occasionnel(donnees, titre_section(theme, titre) + rangee(theme, lignes, 6))


def bloc_astuce(theme, donnees):
    """Une phrase, une fois par semaine, sur une option qui n'est pas encore utilisée."""
    astuce = donnees.get("astuce")
    if astuce is None:
        return ""
    texte = selon(donnees, "lecture.tu_ou_vous", "tu", propre(astuce["texte"][0]))
    texte += selon(donnees, "lecture.tu_ou_vous", "vous", propre(astuce["texte"][1]))
    return selon(donnees, "rubriques.astuces", "oui", rangee(theme, petite_note(theme, "<b>Astuce.</b> " + texte, 0), 20))


def bloc_pea(theme, donnees):
    """La valeur du PEA, ses lignes, son évolution et le plafond."""
    pea = donnees.get("pea")
    if pea is None or not pea["lignes"]:
        return ""
    semaine = donnees.get("semaine")
    legende = pea["legende"]
    if semaine is not None:
        legende = "Depuis le " + date_courte(lire_date(semaine["depuis"]))
    bloc = titre_section(theme, dire_html(donnees, "ton_pea"), legende)
    bloc += rangee(theme, phrases_du_pea(theme, donnees) + notes_du_suivi(theme, donnees), 8)
    bloc += bloc_graphique(theme, donnees)

    if semaine is not None and semaine["lignes"]:
        lignes = barres_de_la_semaine(theme, semaine["lignes"])
    else:
        lignes = selon(donnees, "rubriques.repartition", "oui", tableau_pea(theme, pea, True))
        lignes += selon(donnees, "rubriques.repartition", "non", tableau_pea(theme, pea, False))
        reste = len(pea["lignes"]) - LIGNES_PEA_MAX
        if reste > 0:
            lignes += petite_note(theme, f"Et {reste} autres lignes.")
    if pea["absentes"]:
        texte = "Sans cours fiable aujourd'hui, donc hors du total : " + ", ".join(pea["absentes"]) + "."
        lignes += petite_note(theme, propre(texte))
    fonds = fonds_sans_cotation(pea)
    if fonds is not None:
        lignes += petite_note(theme, dire_html(donnees, fonds["cle"], noms=propre(fonds["noms"]), jour=fonds["jour"]))
    haut = 14
    if donnees.get("graphique") is not None:
        haut = 22
    bloc += rangee(theme, lignes, haut)
    return bloc + bloc_plafond(theme, donnees)


def fonds_sans_cotation(pea):
    """Les fonds comptés à leur dernier prix connu, prêts à être dits en une phrase. None s'il n'y en a pas."""
    fonds = pea.get("au_dernier_prix") or []
    if not fonds:
        return None
    noms = []
    for element in fonds:
        jour = lire_date(element["jour"])
        quand = "date inconnue"
        if jour is not None:
            quand = date_courte(jour)
        noms.append((element["nom"], quand))
    if len(noms) == 1:
        return {"cle": "dernier_prix", "noms": noms[0][0], "jour": noms[0][1]}
    morceaux = []
    for nom, quand in noms:
        morceaux.append(f"{nom} ({quand})")
    return {"cle": "derniers_prix", "noms": enumerer(morceaux), "jour": ""}


def bloc_suivies(theme, donnees):
    """Les valeurs surveillées qui ne sont pas dans le PEA."""
    filet = f"border-top:1px solid {theme['filet']};"
    if theme["style"] == "epure":
        filet = ""
    lignes = ""
    for valeur in donnees.get("suivies", []):
        if valeur["cours"] is None:
            continue
        bas = f"{filet}padding:{theme['ligne']}px 0;font-size:{theme['taille_texte']}px;"
        chiffres = f"{bas}font-family:{theme['police_chiffres']};white-space:nowrap;padding-left:{theme['entre_colonnes']}px;"
        lignes += (
            f'<tr><td style="{bas}font-family:{theme["police_texte"]};color:{theme["encre"]};">{propre(nom_et_date(valeur))}</td>'
            f'<td align="right" style="{chiffres}color:{theme["encre"]};">{cours_fr(valeur["cours"])}</td>'
            f'<td align="right" width="90" style="{chiffres}color:{couleur_variation(theme, valeur["variation"])};">'
            f'{pourcent_fr(valeur["variation"])}</td></tr>'
        )
    if not lignes:
        return ""
    return titre_section(theme, dire_html(donnees, "surveillees")) + rangee(theme, tableau(lignes), 10)


def bloc_alertes(theme, donnees):
    """Rappel des alertes parties depuis la dernière newsletter."""
    if not donnees.get("alertes"):
        return ""
    lignes = ""
    for alerte in donnees["alertes"]:
        jour = date_courte(lire_date(alerte["date"]))
        texte = f"{alerte['nom']} : {pourcent_fr(alerte['variation'], 1)} le {jour} à {alerte['heure'].replace(':', ' h ')}."
        lignes += paragraphe(theme, propre(texte), 4)
    titre = "Alertes de la dernière séance"
    if donnees["edition"] == "bilan":
        titre = "Alertes de la semaine"
    return titre_section(theme, titre) + rangee(theme, lignes, 6)


def bloc_calendrier(theme, donnees):
    """Résultats, dividendes et assemblées à venir pour les lignes du PEA."""
    if not donnees.get("echeances"):
        return ""
    lignes = ""
    for evenement in donnees["echeances"]:
        jour = lire_date(evenement["date"])
        reserve = ""
        if evenement.get("a_confirmer"):
            reserve = ", date à confirmer"
        texte = f"<b>{propre(evenement['nom'])}</b>{propre(' : ' + evenement['quoi'] + reserve)}"
        if evenement.get("pour_moi"):
            pour_moi = evenement["pour_moi"]
            cle = "dividende_etranger" if pour_moi["etranger"] else "dividende_attendu"
            montant = dire_html(donnees, cle, montant=propre(euros_fr(pour_moi["montant"])), titres=propre(en_titres(pour_moi["quantite"])))
            texte += selon(donnees, "rubriques.montants", "oui", ", " + montant)
        ligne = ligne_datee(theme, date_abregee(jour), texte, evenement["source_url"])
        if donnees.get("reperes"):
            # Dans l'aperçu, la page choisit selon le genre du rendez-vous et son éloignement.
            repere = f"echeance.{evenement['type']}.{(jour - lire_date(donnees['jour'])).days}"
            ligne = f"<!--[{repere}-->{ligne}<!--{repere}]-->"
        lignes += ligne
    titre = titre_section(theme, dire_html(donnees, "calendrier"))
    return selon(donnees, "rubriques.calendrier", "oui", titre + rangee(theme, tableau(lignes), 10))


def ligne_datee(theme, quand, texte, source, largeur=84):
    """Une date ou une heure à gauche, un rendez-vous et sa source à droite, s'il y en a une. Le texte doit déjà être sûr."""
    if source:
        texte += f' <span style="font-size:{theme["taille_petit"]}px;">({lien(theme, source, "source")})</span>'
    filet = f"border-top:1px solid {theme['filet']};"
    if theme["style"] == "epure":
        filet = ""
    case = f"{filet}padding:{theme['ligne']}px 0;font-size:{theme['taille_texte']}px;line-height:1.4;color:{theme['encre']};"
    return (
        f'<tr><td width="{largeur}" valign="top" style="{case}padding-right:8px;font-family:{theme["police_chiffres"]};font-weight:bold;">'
        f"{propre(quand)}</td>"
        f'<td valign="top" style="{case}font-family:{theme["police_texte"]};">{texte}</td></tr>'
    )


# --------------------------------------------------------- les actualités

def ligne_source(theme, actualite):
    """La source, avec son lien, et une réserve si l'information n'est pas confirmée."""
    jour = lire_date(actualite["date"])
    texte = lien(theme, actualite["source_url"], actualite["source_nom"]) + ", " + propre(date_courte(jour))
    if actualite.get("certitude") in ("probable", "incertain"):
        texte += ". Information à confirmer"
    if actualite.get("suite_de"):
        suite = lire_date(actualite["suite_de"])
        if suite is not None:
            texte += f". Suite de notre sujet du {propre(date_courte(suite))}"
    return texte + "."


def lien_pour_en_parler(theme, donnees, titre, adresse):
    """« En parler avec Claude » : une conversation s'ouvre avec la question déjà écrite. Rien sur le PEA n'y figure."""
    cle = "question_a_l_ia"
    if donnees.get("allegement", 0) >= ALLEGEMENT_DU_TEXTE:
        cle = "question_courte"
    question = quote(dire(donnees, cle, titre=titre, adresse=adresse), safe="")
    if donnees.get("reperes"):
        question = ""  # dans l'aperçu, les liens ne s'ouvrent pas : inutile de les répéter des centaines de fois
    texte = ""
    for valeur, (nom, debut) in ASSISTANTS.items():
        texte += selon(donnees, "lecture.en_parler", valeur, " " + lien(theme, debut + question, f"En parler avec {nom}"))
    return texte


def bloc_actualite(theme, donnees, actualite, premiere):
    """Une actualité : le fait, ce que ça change, et le lien avec le PEA."""
    haut = theme["actu"]
    if premiere:
        haut = 16
    bloc = ""
    if actualite.get("rubrique") and theme["style"] != "epure":
        bloc += (
            f'<p style="margin:0 0 3px;font-family:{SANS};font-size:13px;color:{theme["gris"]};">'
            f'{propre(actualite["rubrique"])}</p>'
        )
    bloc += (
        f'<p style="margin:0;font-family:{theme["police_titres"]};font-size:{theme["taille_titre"]}px;line-height:1.28;'
        f'font-weight:bold;"><a href="{echapper(actualite["source_url"])}" style="color:{theme["encre"]};'
        f'text-decoration:none;">{propre(actualite["titre"])}</a></p>'
    )
    bloc += paragraphe(theme, propre(actualite["fait"]))
    if actualite.get("lecture"):
        bloc += paragraphe(theme, f"<b>Ce que ça change.</b> {propre(actualite['lecture'])}")
    if actualite.get("pour_ton_pea") and donnees["avec_pea"]:
        texte = f"<b>{dire_html(donnees, 'pour_ton_pea')}</b> {propre(actualite['pour_ton_pea'])}"
        if theme["style"] == "epure":
            bloc += paragraphe(theme, texte)
        else:
            bloc += (
                f'<div style="background-color:{theme["claire"]};padding:10px 14px;margin:10px 0 0;border-radius:6px;">'
                f"{paragraphe(theme, texte, 0)}</div>"
            )
    suite = lien_pour_en_parler(theme, donnees, actualite["titre"], actualite["source_url"])
    bloc += petite_note(theme, ligne_source(theme, actualite) + suite)
    if not premiere and theme["style"] == "quotidien":
        filet = f'<div style="border-top:1px solid {theme["filet"]};font-size:0;line-height:0;">&nbsp;</div>'
        if theme.get("leger"):  # une seule rangée au lieu de deux
            return rangee(theme, filet.replace("line-height:0;", "line-height:0;margin:0 0 14px;") + bloc, theme["actu"])
        return rangee(theme, filet, theme["actu"]) + rangee(theme, bloc, 14)
    return rangee(theme, bloc, haut)


def bloc_actualites(theme, donnees, contenu):
    """Toutes les actualités. S'il n'y en a pas, la rubrique disparaît."""
    actualites = contenu.get("actualites", [])
    if not actualites:
        return ""
    titre = "L'actualité"
    if donnees["edition"] == "bilan":
        titre = "Ce qui a compté"
    bloc = titre_section(theme, titre)
    for numero, actualite in enumerate(actualites):
        texte = bloc_actualite(theme, donnees, actualite, numero == 0)
        if donnees.get("reperes"):
            texte = f"<!--[actu.{numero + 1}-->{texte}<!--actu.{numero + 1}]-->"
        bloc += texte
    return bloc


def bloc_titres_presse(theme, donnees, contenu):
    """Mode sans IA : des titres de presse, leur source et leur lien, rangés par sujet."""
    groupes = contenu.get("titres_presse", [])
    if not groupes:
        return ""
    bloc = titre_section(theme, "Dans la presse")
    for numero, groupe in enumerate(groupes):
        haut = theme["ligne"]
        if numero == 0:
            haut = 10
        lignes = (
            f'<p style="margin:0;font-family:{SANS};font-size:13px;color:{theme["gris"]};">{propre(groupe["sujet"])}</p>'
        )
        for titre in groupe["titres"]:
            jour = date_courte(lire_date(titre["date"]))
            texte = (
                f'<a href="{echapper(titre["url"])}" style="color:{theme["encre"]};text-decoration:none;">'
                f'<b>{propre(titre["titre"])}</b></a> '
                f'<span style="font-size:{theme["taille_petit"]}px;color:{theme["gris"]};">'
                f'{propre(titre["source"])}, {propre(jour)}'
                f'{lien_pour_en_parler(theme, donnees, titre["titre"], titre["url"])}</span>'
            )
            lignes += paragraphe(theme, texte, 5)
        bloc += rangee(theme, lignes, haut, None, theme["ligne"])
    return bloc


def bloc_a_surveiller(theme, contenu):
    """Les points à garder en tête."""
    if not contenu.get("a_surveiller"):
        return ""
    lignes = ""
    for phrase in contenu["a_surveiller"]:
        lignes += paragraphe(theme, propre(phrase), 8)
    return titre_section(theme, "À surveiller") + rangee(theme, lignes, 4)


def bloc_agenda(theme, donnees, contenu):
    """Les rendez-vous du jour, ou de la semaine suivante dans le bilan."""
    if not contenu.get("agenda"):
        return ""
    titre = "Au programme"
    largeur = 84
    if donnees["edition"] == "bilan":
        titre = "La semaine prochaine"
        largeur = 104
    lignes = ""
    for rendez_vous in contenu["agenda"]:
        lignes += ligne_datee(theme, rendez_vous.get("quand", ""), propre(rendez_vous["quoi"]), rendez_vous["source_url"], largeur)
    return selon(donnees, "rubriques.agenda", "oui", titre_section(theme, titre) + rangee(theme, tableau(lignes), 10))


def bloc_mini_lecon(theme, donnees, contenu):
    """Une notion expliquée simplement."""
    lecon = contenu.get("mini_lecon")
    if not lecon or not lecon.get("texte"):
        return ""
    interieur = (
        f'<p style="margin:0;font-family:{theme["police_titres"]};font-size:{theme["taille_titre"]}px;line-height:1.3;'
        f'font-weight:bold;color:{theme["accent"]};">{propre(lecon["titre"])}</p>'
        + paragraphe(theme, propre(lecon["texte"]), 6)
    )
    return selon(donnees, "rubriques.mini_lecon", "oui", boite(theme, interieur))


# ------------------------------------------------------------ bas de page

def bloc_messages(theme, contenu):
    """Les réponses de l'IA à ce que la personne lui a écrit : « C'est noté, la newsletter passe à dix minutes. »"""
    lignes = ""
    for phrase in contenu.get("messages") or []:
        lignes += paragraphe(theme, propre(phrase), 4)
    if not lignes:
        return ""
    return boite(theme, lignes, None, False)


def interieur_du_rappel(theme, donnees):
    """Le texte et les boutons du message de fin, selon ce qu'il y a à dire."""
    rappel = donnees["rappel"]
    liens = rappel["liens"]
    manque = propre(enumerer(rappel["manque"]))
    jour = ""
    if rappel["jour"]:
        jour = date_courte(lire_date(rappel["jour"]))
    boutons = ""
    if rappel["genre"] == "questions":
        texte = paragraphe(theme, dire_html(donnees, "questions", jour=jour), 0)
        for constat in rappel["questions"]:
            texte += paragraphe(theme, "<b>&bull;</b> " + propre(constat), 6)
        if rappel["ancien"]:
            texte += paragraphe(theme, dire_html(donnees, "questions_ancien"), 6)
        if liens["maj"]:
            boutons = bouton(theme, liens["maj"], dire(donnees, "bouton_repondre"))
    elif rappel["genre"] in ("incomplet", "pas_encore"):
        texte = paragraphe(theme, dire_html(donnees, rappel["genre"], manque=manque), 0)
        if liens["maj"]:
            boutons = bouton(theme, liens["maj"], dire(donnees, "bouton_envoyer"))
    elif rappel["genre"] == "vide":
        texte = c_est_enregistre(theme, donnees, 0)
        haut = 0
        if texte:
            haut = 8
        texte += paragraphe(theme, dire_html(donnees, "vide"), haut)
        if liens["achat"]:
            return texte + f'<div>{bouton(theme, liens["achat"], dire(donnees, "bouton_achat"))}</div>'
    else:
        texte = paragraphe(theme, dire_html(donnees, "rappel", jour=jour), 0)
        if manque:
            texte += paragraphe(theme, dire_html(donnees, "rappel_manque", manque=manque), 6)
        if liens["maj"]:
            boutons = bouton(theme, liens["rien"], dire(donnees, "bouton_rien"))
            boutons += " " + bouton(theme, liens["maj"], dire(donnees, "bouton_maj"), False)
    if boutons:
        texte += f"<div>{boutons}</div>"
    return texte + petite_note(theme, dire_html(donnees, "aide_" + liens["mode"]), 12)


def achat_en_clair(achat, avec_montant):
    """« 500 €, ETF Monde », « 500 € », « ETF Monde », ou « c'est le moment prévu »."""
    if avec_montant and achat["montant"] and achat["quoi"]:
        return f"{euros_fr(achat['montant'])}, {achat['quoi']}"
    if avec_montant and achat["montant"]:
        return euros_fr(achat["montant"])
    return achat["quoi"] or "c'est le moment prévu"


def bloc_achat(theme, donnees):
    """Le jour choisi par la personne : son achat régulier, et de quoi le raconter en une phrase."""
    achat = donnees.get("achat")
    if achat is None:
        return ""
    jour = date_courte(lire_date(achat["prevu"]))
    texte = ""
    for reponse in ("oui", "non"):
        quoi = propre(achat_en_clair(achat, reponse == "oui"))
        phrase = paragraphe(theme, dire_html(donnees, "achat_regulier", jour=jour, quoi=quoi), 0)
        texte += selon(donnees, "rubriques.montants", reponse, phrase)
    if achat["restants"]:
        restants = dire_html(donnees, "achat_restants", achats=propre(compter(achat["restants"], "achat")))
        texte += selon(donnees, "rubriques.montants", "oui", paragraphe(theme, restants, 6))
    if achat["lien"]:
        texte += f"<div>{bouton(theme, achat['lien'], dire(donnees, 'bouton_achat'))}</div>"
    return occasionnel(donnees, boite(theme, texte, None, False))


def bloc_rappel(theme, donnees):
    """En fin de newsletter, au rythme choisi : mettre le PEA à jour, ou dire ce qui manque pour le suivre."""
    if not donnees.get("rappel"):
        return ""
    return boite(theme, interieur_du_rappel(theme, donnees), None, False)


def bloc_annonce(theme, donnees):
    """Un horaire à appliquer, ou une nouvelle version à installer. Rien les autres jours."""
    annonce = donnees.get("annonce")
    if annonce is None:
        return ""
    valeurs = {}
    for nom, valeur in annonce["valeurs"].items():
        valeurs[nom] = propre(valeur)
    texte = paragraphe(theme, dire_html(donnees, annonce["cle"], **valeurs), 0)
    if annonce["lien"]:
        texte += f"<div>{bouton(theme, annonce['lien'], dire(donnees, annonce['bouton']))}</div>"
    return boite(theme, texte, None, False)


def bloc_pied(theme, donnees, avec_reponse=False):
    """Comment répondre (si l'IA lit les réponses), avertissement, origine des cours, lien vers les réglages."""
    texte = ""
    haut = 0
    if avec_reponse and donnees.get("boite_relue"):
        invitation = paragraphe(theme, dire_html(donnees, "repondre"), 0, None, theme["taille_petit"])
        texte += selon(donnees, "envoi.mode", "mail_perso", invitation)
        haut = 12
    texte += petite_note(theme, dire_html(donnees, "avertissement"), haut)
    if donnees.get("source_des_cours"):
        texte += petite_note(theme, propre(f"Cours : {donnees['source_des_cours']}, avec un différé qui peut atteindre 20 minutes."), 6)
    if donnees.get("lien_tableau_de_bord"):
        reglages = lien(theme, donnees["lien_tableau_de_bord"], "Modifier mes réglages")
        texte += paragraphe(theme, reglages, 6, None, theme["taille_petit"])
    bordure = f'<div style="border-top:1px solid {theme["filet"]};padding-top:16px;">{texte}</div>'
    return rangee(theme, bordure, theme["bloc"], None, 32)
