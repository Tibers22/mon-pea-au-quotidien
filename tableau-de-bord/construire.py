"""Assemble le tableau de bord en une seule page : tableau-de-bord/index.html.

À relancer après chaque changement dans le questionnaire, les données, les exemples de
contenu, la mise en page des mails ou les fichiers de ce dossier :

    python tableau-de-bord/construire.py

L'aperçu du mail n'est pas une imitation : il est fabriqué ici par le même code que
les vrais mails, à partir de chiffres inventés. Il contient des repères que la page
remplace quand on change un réglage :
- %%ACCENT%%, %%TITRE%%… : une couleur, un espace, un nom ;
- %%D-1:courte%% : une date, ici la veille, écrite « 22 décembre » ;
- <!--[rubriques.agenda=oui--> … <!--rubriques.agenda=oui]--> : un morceau à montrer ou non.
"""

import json
import re
import sys
from datetime import datetime, time, timedelta
from pathlib import Path

DOSSIER = Path(__file__).resolve().parent
sys.path.insert(0, str(DOSSIER.parent))

from moteur import DEPOT, VERSION  # noqa: E402
from moteur.adresses import ASSISTANTS  # noqa: E402
from moteur.briques import propre  # noqa: E402
from moteur.calendrier import PARIS, derniere_seance  # noqa: E402
from moteur.contenu import ACTUALITES_PAR_DUREE  # noqa: E402
from moteur.cours import DEVISES, INDICES, creer_cours  # noqa: E402
from moteur.historique import COMPARAISONS  # noqa: E402
from moteur.journal import journal_vide  # noqa: E402
from moteur.mise_en_page import composer_newsletter  # noqa: E402
from moteur.outils import (  # noqa: E402
    DOSSIER_PROJET, JOURS, date_abregee, date_courte, date_longue, lire_date, lire_json, majuscule,
)
from moteur.preparation import preparer  # noqa: E402
from moteur.reglages import completer  # noqa: E402
from moteur.styles import FONDS, MOUVEMENTS, STYLES, TAILLES  # noqa: E402

# ------------------------------------------------------------ un PEA inventé

PORTEFEUILLE_INVENTE = {
    "lignes": [
        {"nom": "ETF Monde", "code": "EPA:MONDE", "quantite": 380, "pru": 28.25},
        {"nom": "Valmont Énergie", "code": "EPA:VALMT", "quantite": 103, "pru": 49.90},
        {"nom": "Banque Lémane", "code": "EPA:LEMAN", "quantite": 89, "pru": 43.00},
        {"nom": "Orphée Luxe", "code": "EPA:ORPHE", "quantite": 14, "pru": 229.20},
    ],
    "especes": None,
    "date_maj": "2026-12-01",
}
# Pour chaque valeur : la dernière clôture, celle d'avant, celle de la semaine précédente, et celle du 1er décembre.
COURS_INVENTES = {
    "EPA:MONDE": (31.42, 31.30, 31.17, 30.85),
    "EPA:VALMT": (58.10, 56.35, 55.81, 55.20),
    "EPA:LEMAN": (44.75, 44.70, 44.62, 43.55),
    "EPA:ORPHE": (212.50, 216.00, 218.20, 214.20),
    "INDEXEURO:PX1": (8240.15, 8205.70, 8170.30),
    "INDEXSTOXX:SX5E": (6120.40, 6101.50, 6085.20),
    "INDEXDB:DAX": (25810.00, 25856.40, 25902.50),
    "INDEXSP:.INX": (7290.30, 7252.60, 7215.40),
    "INDEXNASDAQ:NDX": (27410.80, 27163.60, 27032.10),
}
# Le graphique : la progression du PEA et celle de l'indice, en %, avant le dernier point.
PEA_INVENTE = [0, 0.3, 0.1, -0.4, -0.2, 0.5, 0.9, 0.7, 1.2, 1.0, 0.6, 1.1, 1.6, 1.4, 1.9, 2.3, 2.0, 1.7, 2.2, 2.6, 2.4, 2.1, 2.5, 2.9, 2.7]
INDICE_INVENTE = [0, 0.2, 0.2, -0.3, -0.5, 0.0, 0.4, 0.5, 0.8, 0.5, 0.3, 0.7, 0.9, 1.0, 1.3, 1.5, 1.2, 1.0, 1.4, 1.6, 1.5, 1.3, 1.6, 1.8, 1.7]
DERNIER_INDICE = 2.1
JOURS_DES_APERCUS = {"quotidienne": "2026-12-23", "bilan": "2026-12-26"}  # un mercredi et un samedi


def journal_invente(jour):
    """Les relevés des séances précédentes, comme si la newsletter tournait depuis cinq semaines."""
    journal = journal_vide()
    lundi = jour - timedelta(days=jour.weekday())
    semaine_trouvee = False
    date_du_releve = jour
    for numero in range(len(PEA_INVENTE) - 1, -1, -1):
        date_du_releve = derniere_seance(date_du_releve)
        seance = derniere_seance(date_du_releve)
        releve = {
            "date": date_du_releve.isoformat(), "seance": seance.isoformat(), "part": 100 + PEA_INVENTE[numero],
            "cours": {"EPA:CW8": 700 + 7 * INDICE_INVENTE[numero]},
        }
        rang = None
        if numero == len(PEA_INVENTE) - 1:
            rang = 1  # la séance d'avant
        elif seance < lundi and not semaine_trouvee:
            rang = 2  # la dernière séance de la semaine précédente
        elif releve["date"] == PORTEFEUILLE_INVENTE["date_maj"]:
            rang = 3
        semaine_trouvee = semaine_trouvee or seance < lundi
        if rang is not None:
            for code, prix in COURS_INVENTES.items():
                if rang < len(prix):
                    releve["cours"][code] = prix[rang]
        journal["releves"].insert(0, releve)
    return journal


def cours_inventes(jour):
    """Les cours de la dernière séance."""
    noms = {}
    for valeur in INDICES + PORTEFEUILLE_INVENTE["lignes"]:
        noms[valeur["code"]] = valeur["nom"]
    moment = datetime.combine(derniere_seance(jour), time(17, 35), PARIS)
    cours = {}
    for code, prix in COURS_INVENTES.items():
        dernier, veille = prix[0], prix[1]
        devise = None
        if code.startswith("EPA:"):
            devise = "EUR"
        cours[code] = creer_cours(noms[code], code, dernier, veille, moment, devise, "Google Finance")
    niveau = 700 + 7 * DERNIER_INDICE
    cours["EPA:CW8"] = creer_cours("Actions du monde", "EPA:CW8", niveau, niveau, moment, "EUR", "Google Finance")
    return cours


def calendrier_invente(jour):
    """Trois rendez-vous, un de chaque sorte."""
    evenements = []
    for code, nom, ecart, genre, quoi in (
        ("EPA:ORPHE", "Orphée Luxe", 6, "resultats", "Résultats complets"),
        ("EPA:VALMT", "Valmont Énergie", 12, "dividendes", "Acompte de 0,85 € par action"),
        ("EPA:LEMAN", "Banque Lémane", 20, "assemblees", "Assemblée générale"),
    ):
        date_prevue = jour + timedelta(days=ecart)
        if jour.weekday() == 5:
            date_prevue -= timedelta(days=3)  # du samedi, on retombe sur le même jour de la semaine
        evenements.append({
            "code": code, "nom": nom, "date": date_prevue.isoformat(), "type": genre, "quoi": quoi,
            "source_url": "https://example.com/calendrier", "a_confirmer": genre == "resultats",
        })
    return {"faits": {}, "evenements": evenements}


def ajouter_un_jour_charge(donnees, jour):
    """Tout ce qui n'arrive que de temps en temps, réuni pour montrer à quoi ça ressemble."""
    limite = date_courte(jour + timedelta(days=12))
    donnees["a_noter"] = [
        {"id": "", "cle": "noter_limite", "source_url": "https://example.com/operation", "pourquoi": "",
         "valeurs": {"nom": "Valmont Énergie", "quoi": "dividende en argent ou en actions, au choix", "limite": limite}},
        {"id": "", "cle": "noter_sous", "source_url": "", "pourquoi": "des marques connues partout",
         "valeurs": {"nom": "Orphée Luxe", "cours": "212,50 €", "prix": "215 €"}},
    ]
    donnees["regle"] = "j'attends deux jours avant d'agir"
    donnees["point"] = {"mois": "", "titre": "Novembre en un coup d'œil", "lignes": [
        ("Progression, hors versements", "+2,4 % (Actions du monde : +1,9 %)"),
        ("Meilleure ligne", "Valmont Énergie, +5,3 %"),
        ("Moins bonne ligne", "Orphée Luxe, −0,8 %"),
        ("Par zone", "Monde 45 %, France 38 %, Europe 17 %"),
        ("Frais des ETF et fonds", "0,38 % par an"),
    ]}
    donnees["conseiller"] = {"quand": "de mardi", "questions": [
        "Quels frais précis mon PEA paie-t-il chaque année, et sur quoi ?",
        "Ce fonds a-t-il fait mieux que son indice sur dix ans, frais déduits ?",
    ]}
    donnees["achat"] = {"id": "", "prevu": jour.isoformat(), "montant": 300, "quoi": "ETF Monde", "restants": None, "lien": "https://example.com/achat"}


def donnees_inventees(avec_pea, edition="quotidienne", reglages=None):
    """Les chiffres d'une newsletter, calculés par le vrai moteur sur le PEA inventé."""
    jour = lire_date(JOURS_DES_APERCUS[edition])
    if reglages is None:
        reglages = {}
    complets = completer(reglages)
    complets["pea"].update({
        "a_un_pea": avec_pea, "comparaison": "monde", "frequence_maj": "jamais", "versements": 22000, "valeurs_suivies": [],
        "calendrier_types": ["resultats", "dividendes", "assemblees"], "calendrier_avance": 30,
    })
    portefeuille = PORTEFEUILLE_INVENTE
    if not avec_pea:
        portefeuille = {"lignes": []}
    moment = datetime.combine(jour, time(7, 15), PARIS)
    donnees = preparer(complets, portefeuille, cours_inventes(jour), journal_invente(jour), moment, edition, calendrier_invente(jour))
    donnees["lien_ecouter"] = "https://example.com/ecouter"
    donnees["lien_tableau_de_bord"] = "https://example.com/reglages"
    donnees["astuce"] = {"id": "", "texte": [
        "Après un achat, écris « acheté 5 Air Liquide à 172 € » : je recalcule tout.", "Après un achat, écrivez « acheté 5 Air Liquide à 172 € » : je recalcule tout.",
    ]}
    if avec_pea:
        ajouter_un_jour_charge(donnees, jour)
    return donnees


def contenu_d_exemple(avec_pea, edition):
    """Le texte de l'aperçu : le même exemple que celui donné à l'IA."""
    genre = "contenu"
    if edition == "bilan":
        genre = "bilan"
    branche = "sans"
    if avec_pea:
        branche = "avec"
    return lire_json(DOSSIER_PROJET / "redaction" / f"exemple-{genre}-{branche}-pea.json")


# ------------------------------------------------------------- les repères

def theme_a_reperes(style):
    """Un thème dont les couleurs et les espaces sont des repères à remplacer."""
    theme = {"style": style, "largeur": 640, "sombre": False, "agrandir": 1}
    for cle, valeur in STYLES[style].items():
        if cle != "espaces":
            theme[cle] = valeur
    for cle in ("bloc", "actu", "ligne"):
        theme[cle] = f"%%{cle.upper()}%%"
    for cle in list(FONDS["clair"]) + ["principale", "accent", "claire", "filet"]:
        theme[cle] = f"%%{cle.upper()}%%"
    for cle in ("hausse", "baisse", "barre_hausse", "barre_baisse", "bande_hausse", "bande_baisse"):
        theme[cle] = f"%%{cle.upper()}%%"
    return theme


def poser_les_dates(page, jour):
    """Remplace chaque date par sa distance au jour de l'édition : la page l'écrira au bon moment."""
    for ecart in range(-70, 41):
        autre = jour + timedelta(days=ecart)
        formes = (
            ("longue", majuscule(date_longue(autre))),
            ("chiffres", autre.strftime("%d/%m/%Y")),
            ("courte", date_courte(autre)),
            ("abregee", date_abregee(autre)),
            ("semaine", f"{JOURS[autre.weekday()]} {autre.day}"),
            ("axe", f"{autre.day}/{autre.month:02d}"),
        )
        for forme, texte in formes:
            page = re.sub(rf"(?<![\d/]){re.escape(texte)}(?![\d/])", f"%%D{ecart:+d}:{forme}%%", page)
    return page


def vouvoyer(texte):
    """« deux de tes lignes » devient « deux de vos lignes ». Suffit pour les exemples du dépôt."""
    for tutoiement, vouvoiement in (("ton", "votre"), ("ta", "votre"), ("tes", "vos")):
        texte = re.sub(rf"\b{tutoiement}\b", vouvoiement, texte)
        texte = re.sub(rf"\b{majuscule(tutoiement)}\b", majuscule(vouvoiement), texte)
    return texte


def textes_du_contenu(contenu):
    """Tous les textes d'un contenu, quel que soit leur niveau."""
    if isinstance(contenu, str):
        return [contenu]
    elements = []
    if isinstance(contenu, dict):
        elements = list(contenu.values())
    elif isinstance(contenu, list):
        elements = contenu
    textes = []
    for element in elements:
        textes += textes_du_contenu(element)
    return textes


def poser_le_vouvoiement(page, contenu):
    """Garde les deux versions des phrases de l'exemple qui s'adressent à la personne."""
    for texte in textes_du_contenu(contenu):
        autre = vouvoyer(texte)
        if autre != texte:
            morceaux = ""
            for reponse, version in (("tu", texte), ("vous", autre)):
                repere = f"lecture.tu_ou_vous={reponse}"
                morceaux += f"<!--[{repere}-->{propre(version)}<!--{repere}]-->"
            page = page.replace(propre(texte), morceaux)
    return page


def fabriquer_apercu(style, avec_pea, edition):
    """Le corps d'un mail, avec tous ses repères."""
    donnees = donnees_inventees(avec_pea, edition)
    donnees.update({"titre": "%%TITRE%%", "prenom": "%%PRENOM%%", "duree": "%%DUREE%%", "reperes": True})
    if edition == "quotidienne":
        donnees["nom_edition"] = "édition du %%MOMENT%%"
    if avec_pea:
        donnees["graphique"]["comparaison"].update({"nom": "%%COMPARAISON%%", "note": "%%COMPARAISON_NOTE%%"})
    if donnees["point"]:
        donnees["point"]["titre"] = "%%MOIS%% en un coup d'œil"
    contenu = contenu_d_exemple(avec_pea, edition)
    page = composer_newsletter(theme_a_reperes(style), donnees, contenu)
    debut = page.index('<table role="presentation" width="100%"')
    fin = page.rindex("</table>") + len("</table>")
    page = poser_le_vouvoiement(page[debut:fin], contenu)
    return poser_les_dates(page, lire_date(donnees["jour"]))


def separer_le_pea(page):
    """Le PEA figure deux fois dans l'aperçu, avant et après l'actualité. On ne le garde qu'une fois."""
    repere = "rubriques.pea_en_tete=oui"
    debut = page.index(f"<!--[{repere}-->") + len(f"<!--[{repere}-->")
    pea = page[debut:page.index(f"<!--{repere}]-->")]
    if pea == "":
        return page, ""
    return page.replace(pea, "%%PEA%%"), pea


def fabriquer_apercus():
    """Un aperçu par style, avec et sans PEA, pour chaque jour et pour le bilan de la semaine."""
    apercus = {}
    for style in STYLES:
        for branche, avec_pea in (("avec", True), ("sans", False)):
            for edition in JOURS_DES_APERCUS:
                page, pea = separer_le_pea(fabriquer_apercu(style, avec_pea, edition))
                apercus[f"{style}_{branche}_{edition}"] = {"page": page, "pea": pea}
    return apercus


# ------------------------------------------------------------- l'assemblage

def en_json_pour_page(contenu):
    """Du JSON sans risque dans une balise script."""
    texte = json.dumps(contenu, ensure_ascii=False, separators=(",", ":"))
    return texte.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")


def consigne_de_lecture():
    """Ce que la page demande à Claude quand on lui donne des captures : la même consigne que dans une conversation."""
    guide = (DOSSIER_PROJET / "redaction" / "lire-un-portefeuille.md").read_text(encoding="utf-8")
    debut = guide.index("<!-- consigne -->") + len("<!-- consigne -->")
    return guide[debut:guide.index("<!-- fin de la consigne -->")].strip()


def donnees_de_la_page():
    """Tout ce que la page a besoin de savoir, tiré des fichiers du projet."""
    espaces = {}
    for nom, style in STYLES.items():
        espaces[nom] = style["espaces"]
    mouvements = {}
    for (paire, fond), couleurs in MOUVEMENTS.items():
        mouvements[f"{paire}_{fond}"] = couleurs
    assistants = {}
    for cle, (nom, adresse) in ASSISTANTS.items():
        assistants[cle] = {"nom": nom, "adresse": adresse}
    return {
        "version": f"v{VERSION}",
        "depot": DEPOT,
        "assistants": assistants,
        "questions": lire_json(DOSSIER_PROJET / "questionnaire" / "questions.json")["questions"],
        "profils": lire_json(DOSSIER_PROJET / "questionnaire" / "profils.json")["profils"],
        "colonnes": lire_json(DOSSIER_PROJET / "donnees" / "colonnes.json"),
        "valeurs": lire_json(DOSSIER_PROJET / "donnees" / "valeurs.json")["valeurs"],
        "couleurs": {"fonds": FONDS, "mouvements": mouvements},
        "tailles": TAILLES,
        "espaces": espaces,
        "comparaisons": COMPARAISONS,
        "devises": DEVISES,
        "actualites": ACTUALITES_PAR_DUREE,
        "consigne_lecture": consigne_de_lecture(),
        "script_alertes": (DOSSIER_PROJET / "google-sheets" / "alertes.gs").read_text(encoding="utf-8"),
        "apercus": fabriquer_apercus(),
    }


def assembler():
    """Remplit le modèle avec le style, les données et les scripts."""
    page = (DOSSIER / "modele.html").read_text(encoding="utf-8")
    page = page.replace("« ", "«\u00a0").replace(" »", "\u00a0»")  # un guillemet ne reste pas seul en bout de ligne
    morceaux = {
        "/*STYLE*/": (DOSSIER / "style.css").read_text(encoding="utf-8"),
        "/*DONNEES*/": en_json_pour_page(donnees_de_la_page()),
    }
    for nom in ("portefeuille", "controle", "operations", "calendrier", "apparence", "lecture", "gestes", "voix", "branchements", "installer", "page"):
        morceaux[f"/*{nom.upper()}*/"] = (DOSSIER / f"{nom}.js").read_text(encoding="utf-8")
    for repere, contenu in morceaux.items():
        if page.count(repere) != 1:
            raise SystemExit(f"Le modèle doit contenir une fois {repere}")
        page = page.replace(repere, contenu)
    return page


if __name__ == "__main__":
    resultat = assembler()
    (DOSSIER / "index.html").write_text(resultat, encoding="utf-8")
    print(f"tableau-de-bord/index.html : {round(len(resultat.encode('utf-8')) / 1024)} Ko")
