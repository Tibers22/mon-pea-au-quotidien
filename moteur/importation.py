"""Le pont entre l'IA et le moteur.

L'IA lit le tableau de bord et la feuille de cours avec ses propres outils, puis
donne ici les fichiers obtenus, dans n'importe quel ordre. Chaque contenu est
reconnu à sa forme. Rien n'est à recopier à la main, donc rien ne coûte de crédit.
"""

import json
import re
from pathlib import Path

from moteur.cours import INDICES, devises_utiles, lignes_du_csv, tableaux_de
from moteur.historique import COMPARAISONS
from moteur.journal import journal_depuis_pages, lire_journal
from moteur.outils import ErreurClaire, ecrire_json, lire_date, lire_json, simplifier
from moteur.portefeuille import lire_nombre
from moteur.rangement import PARTIES, restaurer
from moteur.reglages import a_un_pea, charger_questions, ecrire_valeur, lire_valeur, verifier_reponse
from moteur.styles import couleur_choisie

LIGNES_DE_LA_FEUILLE = 50


# --------------------------------------------------------- lire les fichiers

def lire_documents(texte):
    """Découpe un fichier en documents : un JSON entier, un JSON par ligne, ou la feuille de cours en CSV.

    Les lignes qui ne sont pas du JSON (balises, rappels ajoutés par l'outil de
    l'IA) sont ignorées.
    """
    texte = texte.strip()
    try:
        return deballer(json.loads(texte))
    except ValueError:
        pass
    tableau = {"values": lignes_du_csv(texte)}
    if reconnaitre(tableau)[0] != "inconnu":
        return [tableau]
    documents = []
    for ligne in texte.splitlines():
        if not ligne.strip().startswith("{"):
            continue
        try:
            contenu = json.loads(ligne)
        except ValueError:
            raise ErreurClaire("Un des fichiers contient du JSON abîmé ou coupé.")
        for document in deballer(contenu):
            documents.append(document)
    return documents


def deballer(contenu):
    """Retire l'emballage de l'outil : une liste « docs », une fiche « exists » sans contenu, ou des tableaux enfouis."""
    if isinstance(contenu, dict) and isinstance(contenu.get("docs"), list):
        return contenu["docs"]
    if isinstance(contenu, dict) and "exists" in contenu and "data" not in contenu:
        return []
    if reconnaitre(contenu)[0] == "inconnu":
        tableaux = []
        for lignes in tableaux_de(contenu):
            tableaux.append({"values": lignes})
        if tableaux:
            return tableaux
    return [contenu]


def reconnaitre(document):
    """Dit ce que contient un document : (genre, contenu)."""
    if not isinstance(document, dict):
        return "inconnu", document
    if "values" in document:
        for ligne in document["values"]:
            if not isinstance(ligne, list):
                continue
            titres = []
            for contenu in ligne:
                titres.append(simplifier(contenu))
            if "cloture veille" in titres and "code" in titres:
                return "cours", document
            if "variation" in titres and "heure" in titres and "date" in titres:
                return "feuille_alertes", document
        return "inconnu", document
    contenu = document
    if isinstance(document.get("data"), dict) and "id" in document:
        contenu = document["data"]
    if "sauvegarde_du" in contenu and isinstance(contenu.get("documents"), dict):
        return "sauvegarde", contenu
    if isinstance(contenu.get("changements"), dict):
        return "changements", contenu["changements"]
    if "evenements" in contenu and "faits" in contenu:
        return "calendrier", contenu
    if isinstance(contenu.get("versions"), list):
        return "versions", contenu
    if "lecture" in contenu and "questions" in contenu:
        return "en_attente", contenu
    if "newsletter_active" in contenu:
        return "systeme", contenu
    if "quoi" in contenu and "le" in contenu:
        return "demande", contenu
    if "lignes" in contenu:
        return "portefeuille", contenu
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(contenu.get("date", ""))):
        return "page_de_journal", contenu
    if "pea" in contenu or "envoi" in contenu or "apparence" in contenu:
        return "reglages", contenu
    return "inconnu", contenu


def lire_feuille_alertes(document):
    """Lit l'onglet « Alertes » : les réglages recopiés à gauche, le journal à droite."""
    reglages = {}
    alertes = []
    positions = {}
    for ligne in document["values"]:
        titres = []
        for contenu in ligne:
            titres.append(simplifier(contenu))
        if "date" in titres and "heure" in titres:
            for nom in ("date", "heure", "nom", "code", "variation"):
                positions[nom] = titres.index(nom)
            continue
        if not positions:
            continue
        if ligne and str(ligne[0]).strip() and positions["date"] > 1:
            valeur = ""
            if len(ligne) > 1:
                valeur = str(ligne[1]).strip()
            reglages[simplifier(ligne[0])] = valeur
        if len(ligne) <= positions["variation"]:
            continue
        variation = lire_nombre(ligne[positions["variation"]])
        jour = str(ligne[positions["date"]]).strip()
        if variation is None or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", jour):
            continue
        alertes.append({
            "date": jour,
            "heure": str(ligne[positions["heure"]]).strip(),
            "nom": str(ligne[positions["nom"]]).strip(),
            "code": str(ligne[positions["code"]]).strip(),
            "variation": variation,
        })
    return reglages, alertes


def importer(chemins, dossier, changes=None):
    """Range les fichiers donnés dans le dossier de données. Renvoie un résumé.

    « changes » : une liste, à remplir avec les réglages changés, (question, avant, après).
    """
    dossier = Path(dossier)
    if changes is None:
        changes = []
    pages = []
    alertes_du_script = []
    trouves = []
    for chemin in chemins:
        try:
            texte = Path(chemin).read_text(encoding="utf-8")
        except FileNotFoundError:
            raise ErreurClaire(f"Je ne trouve pas le fichier {chemin}")
        for document in lire_documents(texte):
            genre, contenu = reconnaitre(document)
            if genre == "sauvegarde":
                for nom in restaurer(contenu, dossier):
                    if nom not in trouves:
                        trouves.append(nom)
                continue
            if genre == "changements":
                changes += changer_les_reglages(dossier, contenu)
            elif genre == "reglages":
                ecrire_json(dossier / "reglages.json", contenu)
            elif genre in ("portefeuille", "versions", "en_attente", "systeme"):
                ecrire_json(dossier / PARTIES[genre], contenu)
            elif genre == "calendrier":
                ecrire_json(dossier / "echeances.json", contenu)
            elif genre == "demande":
                ecrire_json(dossier / "demande.json", contenu)
            elif genre == "cours":
                ecrire_json(dossier / "cours.json", contenu)
            elif genre == "page_de_journal":
                pages.append(contenu)
            elif genre == "feuille_alertes":
                ecrire_json(dossier / "feuille-alertes.json", contenu)
                alertes_du_script = lire_feuille_alertes(contenu)[1]
            else:
                raise ErreurClaire(f"Je ne reconnais pas le contenu de {chemin}")
            if genre not in trouves:
                trouves.append(genre)

    if pages:
        ecrire_json(dossier / "journal.json", journal_depuis_pages(pages))
    if alertes_du_script:
        journal = lire_journal(dossier / "journal.json")
        ajouter_alertes(journal, alertes_du_script)
        ecrire_json(dossier / "journal.json", journal)
    return trouves


def changer_les_reglages(dossier, changements):
    """Change les réponses données, {question: réponse}, et ne touche pas aux autres. Refuse tout si l'une est mauvaise.

    Renvoie ce qui a changé : [(question, avant, après)].
    """
    chemin = Path(dossier) / "reglages.json"
    if not chemin.exists():
        raise ErreurClaire("Des changements, mais aucun réglage à changer : importe d'abord mon-pea-donnees.json.")
    reglages = lire_json(chemin)
    questions = {}
    for question in charger_questions():
        questions[question["id"]] = question
    erreurs = []
    changes = []
    for identifiant, valeur in changements.items():
        if identifiant not in questions:
            erreurs.append(f"{identifiant} : cette question n'existe pas.")
            continue
        erreur = verifier_reponse(questions[identifiant], valeur)
        if erreur is not None:
            erreurs.append(erreur)
        avant = lire_valeur(reglages, identifiant, questions[identifiant]["defaut"])
        if avant != valeur:
            changes.append((identifiant, avant, valeur))
        ecrire_valeur(reglages, identifiant, valeur)
    if erreurs:
        raise ErreurClaire("Rien n'est changé :\n  " + "\n  ".join(erreurs))
    ecrire_json(chemin, reglages)
    return changes


def ajouter_alertes(journal, alertes):
    """Ajoute au journal les alertes envoyées par le script Google, sans doublon."""
    connues = []
    for alerte in journal["alertes"]:
        connues.append((alerte["date"], alerte["code"]))
    for alerte in alertes:
        if (alerte["date"], alerte["code"]) not in connues:
            journal["alertes"].append(alerte)
            connues.append((alerte["date"], alerte["code"]))


# ------------------------------------------- tenir la feuille de cours à jour

def lignes_attendues(reglages, portefeuille):
    """Ce que la feuille de cours doit contenir : nom, code, groupe."""
    lignes = []
    codes = []
    for indice in INDICES:
        lignes.append([indice["nom"], indice["code"], "indice"])
        codes.append(indice["code"])
    if not a_un_pea(reglages):
        return lignes
    suivies = lire_valeur(reglages, "pea.valeurs_suivies", []) + lire_valeur(reglages, "pea.reperes", [])
    groupes = [("portefeuille", portefeuille["lignes"]), ("suivi", suivies)]
    comparaison = COMPARAISONS.get(lire_valeur(reglages, "pea.comparaison"))
    if comparaison is not None and lire_valeur(reglages, "rubriques.graphique"):
        groupes.append(("comparaison", [comparaison]))
    groupes.append(("change", devises_utiles(portefeuille["lignes"] + suivies)))
    for groupe, valeurs in groupes:
        for valeur in valeurs:
            code = valeur.get("code") or ""
            if code and code not in codes and len(lignes) < LIGNES_DE_LA_FEUILLE:
                lignes.append([valeur["nom"], code, groupe])
                codes.append(code)
    return lignes


def valeurs_sans_code(reglages, portefeuille):
    """Les noms dont il faut encore trouver le code de cotation."""
    noms = []
    for valeur in portefeuille["lignes"] + lire_valeur(reglages, "pea.valeurs_suivies", []):
        if not valeur.get("code") and valeur["nom"] not in noms:
            noms.append(valeur["nom"])
    return noms


def etat_du_script(document):
    """Ce que le script Google écrit sous les réglages : quand il a été activé, et son dernier passage. Vide s'il n'a rien écrit."""
    reglages = lire_feuille_alertes(document)[0]
    return {"active_le": reglages.get("script active le", ""), "dernier_passage": reglages.get("dernier passage du script", "")}


REGLAGES_D_ALERTE = [
    "alertes actives", "seuil", "mouvements surveilles", "alerte sur les indices", "verifications par seance",
    "en pause reprise le", "adresse mail", "tableau de bord", "couleur", "ma regle",
]
TITRES_DES_PRIX = ["Code suivi", "Prix bas (€)", "Prix haut (€)", "Raison"]
PRIX_SURVEILLES_MAX = 50


def oui_ou_non(vrai):
    """Un booléen écrit pour un humain."""
    if vrai:
        return "oui"
    return "non"


def reglages_d_alerte(reglages):
    """La colonne « Valeur » de l'onglet « Alertes », dans l'ordre de la feuille."""
    actives = a_un_pea(reglages) and lire_valeur(reglages, "alertes.actives") and lire_valeur(reglages, "alertes.moteur") == "google"
    sens = "baisses"
    if lire_valeur(reglages, "alertes.sens") == "deux":
        sens = "baisses et hausses"
    return [
        [oui_ou_non(actives)],
        [lire_valeur(reglages, "alertes.seuil")],
        [sens],
        [oui_ou_non(lire_valeur(reglages, "alertes.indices"))],
        [lire_valeur(reglages, "alertes.passages")],
        [lire_valeur(reglages, "envoi.reprise")],
        [lire_valeur(reglages, "envoi.adresse")],
        [lire_valeur(reglages, "liens.tableau_de_bord", "")],
        [couleur_choisie(reglages)],
        [lire_valeur(reglages, "alertes.ma_regle", "").strip()],
    ]


def prix_a_surveiller(reglages):
    """Le tableau de droite de l'onglet « Alertes » : code, prix bas, prix haut, raison d'achat."""
    lignes = []
    if not a_un_pea(reglages):
        return lignes
    for repere in lire_valeur(reglages, "pea.reperes", []):
        if repere.get("code") and (repere.get("sous") or repere.get("au_dessus") or repere.get("pourquoi")):
            lignes.append([
                repere["code"], repere.get("sous") or "", repere.get("au_dessus") or "", str(repere.get("pourquoi") or "").strip(),
            ])
    return lignes[:PRIX_SURVEILLES_MAX]


def prix_de_la_feuille(document):
    """Ce que contient déjà ce tableau dans la feuille."""
    debut = None
    lignes = []
    for ligne in document["values"]:
        titres = []
        for contenu in ligne:
            titres.append(simplifier(contenu))
        if "code suivi" in titres:
            debut = titres.index("code suivi")
            continue
        if debut is None or len(ligne) <= debut or not str(ligne[debut]).strip():
            continue
        cases = list(ligne[debut:debut + 4])
        while len(cases) < 4:
            cases.append("")
        lignes.append([str(cases[0]).strip(), lire_nombre(cases[1]) or "", lire_nombre(cases[2]) or "", str(cases[3]).strip()])
    return lignes


def ecritures_pour_la_feuille(reglages, portefeuille, cours_lus, feuille_alertes):
    """Compare la feuille aux réglages. Renvoie les écritures à faire, ou une liste vide."""
    ecritures = []
    attendues = lignes_attendues(reglages, portefeuille)
    presentes = []
    for ligne in cours_lus.get("values", []):
        if len(ligne) >= 3 and ":" in str(ligne[1]):
            presentes.append([str(ligne[0]).strip(), str(ligne[1]).strip(), str(ligne[2]).strip()])
    if presentes != attendues:
        valeurs = list(attendues)
        while len(valeurs) < len(presentes):
            valeurs.append(["", "", ""])  # efface les valeurs qui ne sont plus suivies
        ecritures.append({"plage": f"Cours!A5:C{4 + len(valeurs)}", "valeurs": valeurs})

    voulus = reglages_d_alerte(reglages)
    actuels = {}
    if feuille_alertes is not None:
        actuels = lire_feuille_alertes(feuille_alertes)[0]
    differents = False
    for nom, voulu in zip(REGLAGES_D_ALERTE, voulus):
        actuel = actuels.get(nom, "")
        if isinstance(voulu[0], (int, float)):
            pareil = lire_nombre(actuel) == voulu[0]  # « 5 », « 5,0 » et 5 : même seuil
        elif lire_date(voulu[0]) is not None:
            pareil = lire_date(actuel) == lire_date(voulu[0])  # Google Sheets peut réécrire la date à sa façon
        else:
            pareil = actuel == voulu[0]
        if not pareil:
            differents = True
    if differents:
        ecritures.append({"plage": f"Alertes!B4:B{3 + len(voulus)}", "valeurs": voulus})

    prix_voulus = prix_a_surveiller(reglages)
    prix_en_place = []
    if feuille_alertes is not None:
        prix_en_place = prix_de_la_feuille(feuille_alertes)
    if prix_voulus != prix_en_place:
        valeurs = list(prix_voulus)
        while len(valeurs) < len(prix_en_place):
            valeurs.append(["", "", "", ""])
        ecritures.append({"plage": f"Alertes!K3:N{3 + len(valeurs)}", "valeurs": [TITRES_DES_PRIX] + valeurs})
    return ecritures
