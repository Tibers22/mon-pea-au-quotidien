"""Réunit tout ce qu'il faut pour la newsletter du jour.

Deux résultats :
- « donnees » : tous les chiffres, pour la mise en page ;
- « brief » : l'essentiel en version courte, pour l'IA. Moins elle lit, moins ça
  coûte de crédits.
"""

import os
from datetime import timedelta

from moteur import PAGE_D_ESSAI
from moteur.a_noter import a_noter, regle_a_relire, repere_de
from moteur.adresses import adresse_des_reglages
from moteur.astuces import astuce_de_la_semaine
from moteur.calculs import suivi_plafond, valoriser
from moteur.calendrier import derniere_seance, raison_fermeture, seance_courte, seance_ouverte
from moteur.contenu import ACTUALITES_PAR_DUREE, MOTS_PAR_DUREE, age_maximum
from moteur.cours import INDICES, NEW_YORK, dater_les_cours, dernier_moment, est_du_jour, fuseau_du_code, liste_des_valeurs, reperer_les_divisions
from moteur.echeances import a_venir, calendrier_vide, fiche_de, lignes_a_chercher, pays_de
from moteur.historique import (
    COMPARAISONS, ajuster_les_divisions, creer_graphique, creer_releve, ecart_de_la_semaine, ecart_depuis_la_derniere,
    ecart_depuis_la_mise_a_jour, newsletters_avant_le_graphique, prix_fiables, releves_avant,
)
from moteur.journal import actualites_recentes, alertes_depuis, date_du_dernier_envoi
from moteur.lecons import lecon_du_jour, lecons_recentes
from moteur.outils import date_courte, date_longue, euros_fr, heure_fr, lire_date, nom_et_date, pourcent_fr, simplifier
from moteur.plan import achat_du_jour, appel_du_conseiller, questions_toutes_pretes
from moteur.point import point_du_mois
from moteur.portefeuille import ce_qui_manque, date_de_maj, dernier_prix_connu, niveau_de_suivi
from moteur.rappel import boite_relue, c_est_note, cacher_les_montants, liens_du_rappel, message_du_jour
from moteur.reglages import a_un_pea, charger_questions, lire_liste, lire_valeur, titre_newsletter
from moteur.rendez_vous import rendez_vous_connus
from moteur.rythme import edition_prevue, moment_de_la_journee
from moteur.tournures import dire

HEURE_CLOTURE_NEW_YORK = 22
SUIVIS_INCOMPLETS = {
    "partiel": "partiel : les poids portent seulement sur les lignes connues, n'écris rien sur le total du PEA",
    "noms": "noms seulement : ni quantité ni poids connus, n'écris rien sur la taille d'une ligne",
}
JOURS_AVANT_UN_NOUVEAU_PRIX = 6  # un fonds sans cotation publie son prix chaque jour ou chaque semaine


def legende_des_cours(cours, moment):
    """Dit de quand datent les cours : « Clôture du 22 décembre » ou « En séance, 14 h 05 »."""
    plus_recent = dernier_moment(cours)
    americain_du_jour = False
    for fiche in cours.values():
        if fuseau_du_code(fiche["code"]) == NEW_YORK and est_du_jour(fiche, moment.date()) and moment.hour < HEURE_CLOTURE_NEW_YORK:
            americain_du_jour = True
    if plus_recent is None:
        return "Date des cours inconnue"
    if plus_recent.date() == moment.date() and seance_ouverte(moment):
        return f"En séance, {heure_fr(plus_recent)}"
    legende = f"Clôture du {date_courte(plus_recent.date())}"
    if plus_recent.date() < derniere_seance(moment.date()):
        return legende + ", cours anciens"
    if americain_du_jour:
        legende += ", États-Unis encore ouverts"
    return legende


def source_des_cours(cours):
    """Le nom de la source, ou None s'il n'y a aucun cours."""
    for fiche in cours.values():
        if fiche["cours"] is not None:
            return fiche["source"]
    return None


def fiche_courte(nom, code, cours):
    """Un cours réduit à ce que la mise en page affiche."""
    fiche = cours.get(code)
    if fiche is None or fiche["reserve"] is not None:
        return {"nom": nom, "code": code, "cours": None, "variation": None, "du": ""}
    return {"nom": nom, "code": code, "cours": fiche["cours"], "variation": fiche["variation"], "du": fiche.get("du", "")}


def options_d_affichage(reglages):
    """Tous les réglages à plat ({"rubriques.agenda": True…}), pour la mise en page."""
    options = {}
    for question in charger_questions():
        options[question["id"]] = lire_valeur(reglages, question["id"], question["defaut"])
    return options


def nom_de_l_edition(reglages, edition, ferme):
    """Ce qui s'affiche en haut du mail : « édition du matin », « bilan de la semaine »…"""
    if edition == "bilan":
        return "bilan de la semaine"
    if ferme is not None:
        return "marchés fermés"
    return "édition du " + moment_de_la_journee(reglages)


def preparer(reglages, portefeuille, cours, journal, moment, edition=None, calendrier=None, attente=None):
    """Construit les données complètes de la newsletter, ou du bilan de la semaine.

    Sans assez d'informations sur le PEA, tout se passe comme si la personne n'en
    avait pas : pas de chiffre faux, pas de rubrique vide. Un mot, à la fin, dit pourquoi.
    """
    jour = moment.date()
    avec_pea = a_un_pea(reglages) and niveau_de_suivi(portefeuille) != "aucun"
    ferme = raison_fermeture(jour)
    if calendrier is None:
        calendrier = calendrier_vide()
    journal = ajuster_les_divisions(journal, portefeuille)
    cours, divisions = reperer_les_divisions(cours, releves_avant(journal, jour), portefeuille)
    cours = dater_les_cours(cours)
    if edition is None:
        edition = edition_prevue(reglages, jour) or "quotidienne"

    indices = []
    for indice in INDICES:
        indices.append(fiche_courte(indice["nom"], indice["code"], cours))

    legende = legende_des_cours(cours, moment)
    donnees = {
        "jour": jour.isoformat(),
        "edition": edition,
        "nom_edition": nom_de_l_edition(reglages, edition, ferme),
        "titre": titre_newsletter(reglages),
        "prenom": lire_valeur(reglages, "lecture.prenom", ""),
        "duree": lire_valeur(reglages, "lecture.duree", 5),
        "options": options_d_affichage(reglages),
        "avec_pea": avec_pea,
        "horizon": lire_valeur(reglages, "pea.horizon", "long"),
        "seuil": lire_valeur(reglages, "alertes.seuil", 5),
        "indices": indices,
        "legende_cours": legende,
        "legende_indices": legende,
        "source_des_cours": source_des_cours(cours),
        "marche_ferme": ferme,
        "seance_courte": seance_courte(jour),
        "rendez_vous": rendez_vous_connus(reglages, moment, edition == "bilan"),
        "lien_tableau_de_bord": lire_valeur(reglages, "liens.tableau_de_bord", ""),
        "pea": None,
        "semaine": None,
        "derniere": None,
        "graphique": None,
        "graphique_dans": 0,
        "echeances": [],
        "suivies": [],
        "alertes": [],
        "suivi": "aucun",
        "manque": [],
        "note": None,
        "rappel": message_du_jour(reglages, portefeuille, journal, attente, jour),
        "boite_relue": boite_relue(reglages),
        "lien_ecouter": "",
        "divisions": divisions,
        "a_noter": [],
        "regle": "",
        "achat": None,
        "conseiller": None,
        "point": None,
        "astuce": astuce_de_la_semaine(reglages, journal, jour, edition),
        "fichier": None,
        "releve": None,
    }
    if donnees["lien_tableau_de_bord"]:
        donnees["lien_ecouter"] = f"{donnees['lien_tableau_de_bord'].split('#')[0]}#ecouter-{jour.isoformat()}"
    elif os.environ.get("GITHUB_REPOSITORY"):  # mode GitHub : les réglages se changent sur la page ouverte à tous
        donnees["lien_tableau_de_bord"] = f"{PAGE_D_ESSAI}#sans-ia"
    else:  # ChatGPT ou une autre IA : la même page, ouverte sur les réglages actuels
        donnees["lien_tableau_de_bord"] = adresse_des_reglages(reglages)
    if a_un_pea(reglages):
        ajouter_les_valeurs_suivies(donnees, reglages, portefeuille, cours)
    if avec_pea or (donnees["rappel"] and donnees["rappel"]["genre"] == "vide"):
        donnees["note"] = c_est_note(portefeuille, journal, date_du_dernier_envoi(journal, jour))
        if donnees["note"] is not None:
            donnees["note"]["changements"] = cacher_les_montants(donnees["note"]["changements"], reglages)
    if avec_pea:
        ajouter_le_pea(donnees, reglages, portefeuille, cours, journal, moment, calendrier)
    else:
        donnees["releve"] = creer_releve(journal, portefeuille, cours, None, jour)
    if edition == "bilan":
        passer_a_la_semaine(donnees, portefeuille, journal, jour)
    if a_un_pea(reglages):
        ajouter_les_rendez_vous(donnees, reglages, portefeuille, cours, journal, calendrier, jour)
    return donnees


def ajouter_les_valeurs_suivies(donnees, reglages, portefeuille, cours):
    """Les valeurs que la personne surveille sans les avoir. Utile aussi à un PEA encore vide : on y prépare ses achats."""
    codes_du_pea = []
    for ligne in portefeuille["lignes"]:
        codes_du_pea.append(ligne["code"])
    for valeur in lire_valeur(reglages, "pea.valeurs_suivies", []) + lire_valeur(reglages, "pea.reperes", []):
        if valeur.get("code") and valeur["code"] not in codes_du_pea:
            codes_du_pea.append(valeur["code"])
            donnees["suivies"].append(fiche_courte(valeur["nom"], valeur["code"], cours))


def ajouter_les_rendez_vous(donnees, reglages, portefeuille, cours, journal, calendrier, jour):
    """Ce qui n'apparaît que certains jours : notes, règle à relire, achat régulier, conseiller, point du mois."""
    donnees["a_noter"] = a_noter(reglages, donnees, calendrier, journal, donnees["divisions"], prix_fiables(cours), jour)
    donnees["regle"] = regle_a_relire(reglages, donnees, donnees["a_noter"])
    donnees["achat"] = achat_du_jour(reglages, portefeuille, journal, jour)
    if donnees["achat"] is not None:
        donnees["achat"]["lien"] = liens_du_rappel(reglages, jour)["achat"]
        genre = ""
        if donnees["rappel"]:
            genre = donnees["rappel"]["genre"]
        if genre == "questions":
            donnees["achat"] = None  # la lecture en attente d'abord : l'achat sera rappelé à la prochaine newsletter
        elif genre == "mise_a_jour":
            donnees["rappel"] = False  # un seul message à la fois, l'autre attendra demain
    appel = appel_du_conseiller(reglages, jour)
    if appel is not None:
        quand = "d'aujourd'hui"
        if appel != jour:
            quand = "de " + date_longue(appel).split()[0]
        donnees["conseiller"] = {"quand": quand, "questions": questions_toutes_pretes(jour)}
    donnees["point"] = point_du_mois(reglages, portefeuille, donnees["pea"], calendrier, journal, jour)
    if donnees["a_noter"] or donnees["achat"] or donnees["conseiller"] or donnees["point"] or donnees["rappel"]:
        donnees["astuce"] = None  # le mail a déjà de quoi faire : l'astuce attendra un jour calme


def ajouter_le_pea(donnees, reglages, portefeuille, cours, journal, moment, calendrier):
    """Complète les données avec tout ce qui concerne le PEA."""
    jour = moment.date()
    if portefeuille.get("empreinte"):
        donnees["fichier"] = {"empreinte": portefeuille["empreinte"], "date": portefeuille["date_maj"]}

    donnees["suivi"] = niveau_de_suivi(portefeuille)
    donnees["manque"] = cacher_les_montants(ce_qui_manque(portefeuille), reglages)
    date_maj = date_de_maj(portefeuille)
    pea = valoriser(portefeuille, cours)
    pea["legende"] = donnees["legende_cours"]
    pea["date_maj"] = ""
    if date_maj is not None:
        pea["date_maj"] = date_maj.isoformat()
    pea["plafond"] = suivi_plafond(reglages)
    donnees["pea"] = pea

    releve = creer_releve(journal, portefeuille, cours, pea, jour)
    donnees["releve"] = releve
    pea["evolution"] = ecart_depuis_la_mise_a_jour(journal, releve, portefeuille, date_maj, jour)
    comparaison = lire_valeur(reglages, "pea.comparaison")
    donnees["graphique"] = creer_graphique(journal, releve, comparaison, jour)
    donnees["graphique_dans"] = newsletters_avant_le_graphique(journal, releve, comparaison, jour)
    donnees["derniere"] = ecart_depuis_la_derniere(journal, releve, portefeuille, jour)

    donnees["echeances"] = []
    for evenement in a_venir(calendrier, reglages, portefeuille, jour, donnees["edition"] == "bilan"):
        donnees["echeances"].append({**evenement, "pour_moi": dividende_en_euros(evenement, portefeuille, calendrier)})
    depuis = derniere_seance(jour)
    if donnees["edition"] == "bilan":
        depuis = jour - timedelta(days=jour.weekday())
    donnees["alertes"] = alertes_depuis(journal, depuis)


def dividende_en_euros(evenement, portefeuille, calendrier):
    """« 34 € pour 40 titres », à partir du dividende d'une action. None si on ne sait pas.

    Le pays d'une entreprise étrangère peut garder une part du dividende, perdue dans un PEA : il faut le dire.
    Un fonds irlandais ou luxembourgeois verse les siens en entier.
    """
    if evenement["type"] != "dividendes" or not evenement.get("montant"):
        return None
    for ligne in portefeuille["lignes"]:
        if ligne["code"] == evenement["code"] and ligne["quantite"] is not None:
            pays = pays_de(ligne)
            etranger = pays not in ("", "FR") or (pays == "" and not ligne["code"].startswith("EPA:"))
            if fiche_de(ligne, calendrier)["genre"] in ("ETF", "fonds"):
                etranger = False
            return {"montant": evenement["montant"] * ligne["quantite"], "quantite": ligne["quantite"], "etranger": etranger}
    return None


def passer_a_la_semaine(donnees, portefeuille, journal, jour):
    """Pour le bilan : remplace les variations du jour par celles de la semaine, quand on les connaît."""
    noms = {}
    for indice in donnees["indices"]:
        noms[indice["code"]] = indice["nom"]
    for valeur in donnees["suivies"]:
        noms[valeur["code"]] = valeur["nom"]
    semaine = ecart_de_la_semaine(journal, donnees["releve"], portefeuille, noms, jour)
    if semaine is None:
        return
    variations = {}
    for autre in semaine["autres"]:
        variations[autre["code"]] = autre["variation"]
    for valeur in donnees["indices"] + donnees["suivies"]:
        if valeur["cours"] is not None:
            valeur["variation"] = variations.get(valeur["code"])
            valeur["du"] = ""  # sur une semaine, un jour de décalage ne change rien
    donnees["semaine"] = semaine
    donnees["legende_indices"] = "Depuis le " + date_courte(lire_date(semaine["depuis"]))


def creer_brief(reglages, donnees, journal, moment, portefeuille=None, calendrier=None):
    """Le résumé donné à l'IA avant qu'elle écrive."""
    duree = donnees["duree"]
    jour = moment.date()
    bilan = donnees["edition"] == "bilan"
    rubriques = []
    for nom in ("economie", "agenda", "mini_lecon"):
        if donnees["options"]["rubriques." + nom]:
            rubriques.append(nom)

    brief = {
        "date": donnees["jour"],
        "date_en_lettres": date_longue(jour),
        "edition": donnees["edition"],
        "marche_ferme": donnees["marche_ferme"],
        "seance_courte": donnees["seance_courte"],
        "avec_pea": donnees["avec_pea"],
        "adresse": lire_valeur(reglages, "lecture.tu_ou_vous", "tu"),
        "niveau": lire_valeur(reglages, "lecture.niveau", "debutant"),
        "mots_au_plus": MOTS_PAR_DUREE[duree],
        "nombre_d_actualites": ACTUALITES_PAR_DUREE[duree],
        "recherches_au_plus": lire_valeur(reglages, "lecture.recherches", 10),
        "actualites_depuis": (jour - timedelta(days=age_du_jour(journal, jour, bilan))).isoformat(),
        "rubriques_a_ecrire": rubriques,
        "cours": donnees["legende_indices"],
        "indices": [],
        "deja_donne": [],
        "lecons_deja_donnees": [],
    }
    for reglage, cle in (("sources_aimees", "sources_preferees"), ("sources_evitees", "sources_interdites")):
        sources = lire_liste(lire_valeur(reglages, "actualites." + reglage, ""))
        if sources:
            brief[cle] = sources
    if lire_valeur(reglages, "actualites.sans_abonnement"):
        brief["articles"] = "gratuits de préférence"
    envies = lire_valeur(reglages, "actualites.envies", "").strip()
    if envies:
        brief["envies"] = envies
    for indice in donnees["indices"]:
        if indice["cours"] is not None:
            brief["indices"].append(f"{nom_et_date(indice)} {pourcent_fr(indice['variation'])}")
    for ancienne in actualites_recentes(journal, jour, 7):
        brief["deja_donne"].append(f"{ancienne['date']} : {ancienne['titre']}")
    if "agenda" in rubriques:
        brief["agenda_deja_rempli"] = []
        for rendez_vous in donnees["rendez_vous"]:
            brief["agenda_deja_rempli"].append(f"{rendez_vous['quand']} : {rendez_vous['quoi']}")
    if "mini_lecon" in rubriques:
        brief["lecons_deja_donnees"] = lecons_recentes(journal)
        brief["lecon_de_reserve"] = lecon_du_jour(journal, donnees["avec_pea"])

    if a_un_pea(reglages):
        ajouter_les_demandes(brief, reglages, donnees, portefeuille, jour)
    if not donnees["avec_pea"]:
        brief["sujets"] = list(lire_valeur(reglages, "actualites.domaines", ["general"]))
        if a_un_pea(reglages):  # un PEA vide ou impossible à suivre : ses sujets et ses valeurs surveillées restent valables
            brief["valeurs_prioritaires"] = noms_a_suivre(reglages)
            for sujet in lire_valeur(reglages, "actualites.en_plus", []):
                if sujet not in brief["sujets"]:
                    brief["sujets"].append(sujet)
        return brief

    brief["sujets_en_plus"] = lire_valeur(reglages, "actualites.en_plus", [])
    brief["horizon"] = donnees["horizon"]
    if donnees["suivi"] != "complet":
        brief["suivi_du_pea"] = SUIVIS_INCOMPLETS[donnees["suivi"]]
    ajouter_les_lignes(brief, reglages, donnees)
    brief["alertes_recentes"] = []
    for alerte in donnees["alertes"]:
        brief["alertes_recentes"].append(f"{alerte['date']} {alerte['heure']} : {alerte['nom']} {pourcent_fr(alerte['variation'], 1)}")
    if portefeuille is not None and calendrier is not None:
        brief["calendrier_a_chercher"] = lignes_a_chercher(calendrier, reglages, portefeuille, jour)
    return brief


def noms_a_suivre(reglages):
    """Les valeurs que la personne a désignées : surveillées, ou avec un repère."""
    noms = []
    for valeur in lire_valeur(reglages, "pea.valeurs_suivies", []) + lire_valeur(reglages, "pea.reperes", []):
        if valeur["nom"] not in noms:
            noms.append(valeur["nom"])
    return noms


def ajouter_les_demandes(brief, reglages, donnees, portefeuille, jour):
    """Ce que l'IA doit faire en plus certains jours : préparer l'appel, vérifier une division, trouver le prix d'un fonds."""
    if donnees["conseiller"] is not None:
        brief["appel_du_conseiller"] = donnees["conseiller"]["quand"]
    if donnees["a_noter"]:
        brief["a_noter"] = []
        for note in donnees["a_noter"]:
            brief["a_noter"].append(dire(donnees, note["cle"], **note["valeurs"]))
    if donnees["divisions"]:
        brief["divisions_a_verifier"] = []
        for division in donnees["divisions"]:
            brief["divisions_a_verifier"].append({"nom": division["nom"], "facteur": division["facteur"], "depuis": division["depuis"]})
    if portefeuille is None:
        return
    prix = []
    for ligne in portefeuille["lignes"]:
        connu = dernier_prix_connu(ligne, portefeuille)
        if ligne["code"] or connu is None:
            continue
        trouve_le = lire_date(connu[1])
        if trouve_le is None or (jour - trouve_le).days > JOURS_AVANT_UN_NOUVEAU_PRIX:
            prix.append({"nom": ligne["nom"], "isin": ligne["isin"], "dernier": euros_fr(connu[0], 2), "du": connu[1]})
    if prix:
        brief["prix_a_chercher"] = prix[:4]


def age_du_jour(journal, jour, bilan):
    """L'âge accepté pour les actualités du jour."""
    return age_maximum(jour, date_du_dernier_envoi(journal, jour), bilan)


def ajouter_les_lignes(brief, reglages, donnees):
    """Les lignes du PEA dans le brief : leur nom, leur poids, leur variation. Aucun montant."""
    brief["valeurs_prioritaires"] = noms_a_suivre(reglages)
    sur_la_semaine = {}
    if donnees["semaine"] is not None:
        for ligne in donnees["semaine"]["lignes"]:
            sur_la_semaine[ligne["code"]] = ligne["variation"]
    # Un poids calculé sur la moitié des lignes n'est pas un poids dans le PEA : l'IA le recopierait dans une phrase fausse.
    de_quoi = "des lignes connues" if donnees["suivi"] == "partiel" else "du PEA"
    brief["lignes_du_pea"] = []
    for ligne in donnees["pea"]["lignes"]:
        texte = ligne["nom"]
        if ligne["poids"] is not None:
            texte += f", {round(ligne['poids'])} % {de_quoi}"
        if ligne["code"] in sur_la_semaine:
            texte += f", {pourcent_fr(sur_la_semaine[ligne['code']])} sur la semaine"
        elif ligne["variation"] is not None:
            texte += f", {pourcent_fr(ligne['variation'])}"
        pourquoi = str(repere_de(reglages, ligne).get("pourquoi") or "").strip()
        if pourquoi:
            texte += f" ; sa raison de l'avoir : « {pourquoi} »"
        brief["lignes_du_pea"].append(texte)


def regles_du_controle(reglages, donnees, journal, jour):
    """Ce que le contrôle du texte doit savoir en plus : âge accepté, sources refusées, leçons données."""
    lecons = []
    for titre in lecons_recentes(journal):
        lecons.append(simplifier(titre))
    bilan = donnees["edition"] == "bilan"
    return {
        "bilan": bilan,
        "age_max": age_du_jour(journal, jour, bilan),
        "evitees": lire_liste(lire_valeur(reglages, "actualites.sources_evitees", "")),
        "vous": lire_valeur(reglages, "lecture.tu_ou_vous") == "vous",
        "lecons": lecons,
        "conseiller": donnees["conseiller"] is not None,
    }


def valeurs_a_demander(reglages, portefeuille):
    """La liste des codes dont il faut le cours."""
    if not a_un_pea(reglages):
        return liste_des_valeurs({"lignes": []}, [])
    suivies = lire_valeur(reglages, "pea.valeurs_suivies", []) + lire_valeur(reglages, "pea.reperes", [])
    valeurs = liste_des_valeurs(portefeuille, suivies)
    comparaison = COMPARAISONS.get(lire_valeur(reglages, "pea.comparaison"))
    if comparaison is not None and lire_valeur(reglages, "rubriques.graphique"):
        codes = []
        for valeur in valeurs:
            codes.append(valeur["code"])
        if comparaison["code"] not in codes:
            valeurs.append({"nom": comparaison["nom"], "code": comparaison["code"], "groupe": "comparaison"})
    return valeurs


def contenu_automatique(donnees, titres, journal):
    """Mode GitHub, sans IA : des chiffres, des titres de presse et une mini-leçon toute prête."""
    essentiel = []
    cac = donnees["indices"][0]
    if cac["variation"] is not None:
        chiffre = pourcent_fr(abs(cac["variation"])).replace("+", "")
        quand = donnees["legende_indices"]
        if cac["du"]:
            quand = "Clôture du " + date_courte(lire_date(cac["du"]))
        essentiel.append(f"Le CAC 40 {verbe(cac['variation'])} {chiffre}. {quand}.")
    semaine = donnees["semaine"]
    pea = donnees["pea"]
    lignes = []
    if semaine is not None and semaine["pourcent"] is not None:
        chiffre = pourcent_fr(abs(semaine["pourcent"])).replace("+", "")
        essentiel.append(dire(donnees, "semaine", verbe=verbe(semaine["pourcent"]), variation=chiffre))
        lignes = semaine["lignes"]
    elif pea is not None:
        lignes = pea["lignes"]
    extreme = None
    for ligne in lignes:
        if ligne["variation"] is None:
            continue
        if extreme is None or abs(ligne["variation"]) > abs(extreme["variation"]):
            extreme = ligne
    if extreme is not None:
        essentiel.append(dire(donnees, "plus_fort", nom=extreme["nom"], variation=pourcent_fr(extreme["variation"])))
    if not essentiel:
        essentiel.append("Les cours ne sont pas disponibles. Voici les titres de la presse.")
    contenu = {"essentiel": essentiel, "actualites": [], "titres_presse": titres}
    if donnees["options"]["rubriques.mini_lecon"]:
        contenu["mini_lecon"] = lecon_du_jour(journal, donnees["avec_pea"])
    return contenu


def verbe(variation):
    """« gagne » ou « perd »."""
    if variation < 0:
        return "perd"
    return "gagne"


def objet_du_mail(donnees, contenu):
    """L'objet : le nom de la newsletter, puis le sujet du jour."""
    resume = str(contenu.get("resume_objet") or "").strip()
    if not resume:
        cac = donnees["indices"][0]
        resume = "l'actualité du jour"
        if cac["variation"] is not None:
            resume = f"CAC 40 {pourcent_fr(cac['variation'])}"
        if donnees["edition"] == "bilan":
            resume = "le bilan de la semaine"
    titre = donnees["titre"]
    if donnees["edition"] == "bilan":
        titre += ", la semaine"
    return f"{titre} : {resume}"[:150]
