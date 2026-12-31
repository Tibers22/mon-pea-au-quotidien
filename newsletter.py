"""Mon PEA au quotidien : ta newsletter de Bourse, écrite pour toi.

Utilisation : python newsletter.py COMMANDE

  importer FICHIER...          range ce que l'IA a lu : tableau de bord, feuille de cours, sauvegarde ou changements
  sauvegarder                  met toutes les données de la personne dans un seul fichier
  feuille                      dit ce qu'il faut écrire dans la feuille de cours
  verifier                     contrôle les réglages
  horaire                      donne l'horaire de la tâche planifiée selon les réglages
  valeurs                      liste les codes dont il faut le cours

  lire-portefeuille FICHIER    lit un fichier de courtier ou une fiche écrite par l'IA, contrôle, pose les questions
  enregistrer-portefeuille     range la dernière lecture, et garde l'ancienne version
  rien-na-change               note que le portefeuille est toujours juste
  operation GENRE [NOM] …      note un achat, une vente, un versement… et refait les calculs
  prix NOM PRIX                note le dernier prix d'un fonds qui n'est pas coté en Bourse
  versions                     liste les portefeuilles précédents
  revenir [NUMERO]             remet un portefeuille précédent (1 : le plus récent)

  preparer [--cours FICHIER]   rassemble les chiffres du jour, écrit le brief de l'IA
  echeances [--contenu FICHIER] contrôle et range le calendrier des lignes trouvé par l'IA
  composer [--contenu FICHIER] contrôle le texte de l'IA et fabrique le mail
  alertes [--cours FICHIER]    cherche les forts mouvements et fabrique le mail d'alerte
  rappel                       fabrique le mail de mise à jour du portefeuille
  test                         fabrique le mail de test
  envoyer NOM                  envoie un mail fabriqué (newsletter, alerte, rappel, test)
  noter NOM                    inscrit l'envoi au journal (« noter message ID » pour une réponse traitée)
  messages                     donne la recherche qui trouve les réponses de la personne dans sa boîte mail
  quotidien [--cours FICHIER]  sans IA : tout d'un coup

  installer --page … --slug … --feuille …
                               avec Claude : les documents à ranger et la consigne de la tâche planifiée
  installer --avec chatgpt --feuille …
                               avec ChatGPT : les deux fichiers à ranger et la consigne de la tâche planifiée

  passage [--pour QUOI]        mode GitHub : dit ce qu'il y a à faire à ce passage, sans rien envoyer
  faire QUOI                   mode GitHub : le fait, puis range le journal dans la copie privée
  garder MESSAGE               mode GitHub : range les données changées dans la copie privée
  mettre-a-jour DOSSIER        mode GitHub : remplace le programme par la version de ce dossier

« lire-portefeuille » n'enregistre rien. Une question reçoit sa réponse avec
--reponse QUESTION=CHOIX. « enregistrer-portefeuille » refuse tant qu'il reste une question,
sauf avec --en-attente (on la posera plus tard) ou --sans-suivi (comme si la personne
n'avait pas de PEA).

« operation » connaît achat, vente, versement, retrait, dividende, division, gratuites et
correction. Exemple : operation achat "Air Liquide" --quantite 5 --prix 172. Si quelque chose
paraît étrange, rien n'est enregistré : --confirme passe outre, une fois la personne consultée.

« preparer » et « quotidien » ne font rien un jour sans newsletter, pendant une pause ou
si celle du jour est déjà partie. --forcer passe outre, --edition bilan demande le bilan
de la semaine. Les mails fabriqués vont dans le dossier « sortie ». Rien ne part sans
« envoyer » (ou sans l'option --envoyer).
"""

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
from datetime import datetime, timedelta
from pathlib import Path

from moteur import PAGE_D_ESSAI, VERSION
from moteur import alertes as module_alertes
from moteur import journal as module_journal
from moteur.annonces import annonce_du_jour
from moteur.calculs import PLAFONDS, valoriser
from moteur.calendrier import PARIS, maintenant, raison_fermeture
from moteur.contenu import nombre_de_mots, verifier_contenu
from moteur.controle import controler, fiche_depuis_un_fichier
from moteur.copie_github import c_est_l_heure, copie_privee, garder, verifier_le_droit_d_ecrire
from moteur.cours import CHANGE, PLACES_SANS_COURS, en_euros, lire_feuille_de_cours, lire_yfinance, telecharger_feuille
from moteur.echeances import ajouter_recherches, lire_echeances
from moteur.envoi import destinataire, envoyer
from moteur.historique import prix_fiables
from moteur.importation import ecritures_pour_la_feuille, etat_du_script, importer, valeurs_sans_code
from moteur.mise_en_page import composer_alerte, composer_newsletter_legere, composer_rappel, composer_test
from moteur.nouveautes import depot, plus_recente, preparer_l_installation, remplacer_le_programme, texte_en_ligne
from moteur.operations import (
    CHAMPS, PLAFOND_LE_PLUS_HAUT, ajuster_les_reperes, appliquer, code_connu, doute_sur_le_plafond, noter_un_prix, ouvrir_le_pea,
    suivre_un_retour, trouver_la_ligne,
)
from moteur.outils import (
    DOSSIER_PROJET, ErreurClaire, compter, date_courte, ecrire_json, ecrire_texte, euros_fr, lire_date, lire_json, majuscule, nombre_fr,
)
from moteur.paquet import commit_du_dossier, document_du_code, empaqueter_en_zip, modele_de_consigne, remplir_la_consigne
from moteur.portefeuille import (
    DOSSIER_DONNEES, ce_qui_manque, enumerer, estimer_les_quantites, lire_portefeuille, verifier_lignes,
)
from moteur.preparation import (
    contenu_automatique, creer_brief, objet_du_mail, preparer, regles_du_controle, valeurs_a_demander,
)
from moteur.rangement import (
    ATTENTE, PORTEFEUILLE, VERSIONS, charger_portefeuille, confirmer, enregistrer_portefeuille, lire_l_ancien, lire_l_attente,
    lire_le_portefeuille, lire_si_possible, lire_versions, mettre_en_attente, portefeuille_du_bilan, revenir, sauvegarder,
)
from moteur.rappel import objets_a_ignorer, recherche_des_reponses
from moteur.reglages import (
    a_un_pea, charger_questions, ecrire_valeur, lire_reglages, lire_valeur, question_concerne, titre_newsletter, verifier,
)
from moteur.rendez_vous import completer_agenda
from moteur.rythme import en_pause, horaire, raison_de_silence
from moteur.styles import creer_theme
from moteur.texte_brut import phrases_du_rappel, texte_alerte, texte_newsletter, texte_simple
from moteur.titres_presse import chercher_titres, jours_a_couvrir
from moteur.tournures import dire

SORTIE = Path(os.environ.get("NEWSLETTER_SORTIE", DOSSIER_PROJET / "sortie")).resolve()
MAILS = ["newsletter", "alerte", "rappel", "test"]
MINUTES_D_UNE_DEMANDE = 90  # « Recevoir une newsletter maintenant » ne vaut plus rien ensuite
JOUR_DES_NOUVEAUTES = 0  # le lundi : le seul jour où l'on demande à l'IA de regarder à notre place


# ---------------------------------------------------------------- outils

def moment_present():
    """L'heure de Paris. NEWSLETTER_MAINTENANT permet de simuler une autre date dans les tests."""
    simule = os.environ.get("NEWSLETTER_MAINTENANT", "")
    if simule:
        return datetime.fromisoformat(simule).replace(tzinfo=PARIS)
    return maintenant()


def charger_les_reglages():
    """Les réglages, complétés et vérifiés."""
    reglages = lire_reglages(DOSSIER_DONNEES / "reglages.json")
    erreurs = verifier(reglages)
    if erreurs:
        raise ErreurClaire("Il y a une erreur dans les réglages :\n  " + "\n  ".join(erreurs))
    return reglages


def charger_tout():
    """Réglages vérifiés, portefeuille et journal."""
    reglages = charger_les_reglages()
    portefeuille = verifier_lignes({})
    journal = module_journal.lire_journal(DOSSIER_DONNEES / "journal.json")
    if a_un_pea(reglages):
        portefeuille = charger_portefeuille(DOSSIER_DONNEES)
        if portefeuille.get("du_fichier"):  # mode GitHub : le fichier du courtier ne porte pas de date
            jour = moment_present().date()
            portefeuille["date_maj"] = module_journal.jour_du_fichier(journal, portefeuille["empreinte"], jour)
            portefeuille["confirme_le"] = journal["confirme_le"]
    return reglages, portefeuille, journal


def charger_cours(fichier, reglages, portefeuille):
    """Les cours du jour, tous en euros quand le taux de change est connu."""
    return en_euros(lire_les_cours(fichier, reglages, portefeuille))


def lire_les_cours(fichier, reglages, portefeuille):
    """Les cours : le fichier donné ou importé, sinon la feuille publiée, sinon yfinance."""
    importe = DOSSIER_DONNEES / "cours.json"
    if not fichier and importe.exists():
        fichier = importe
    if fichier:
        return lire_feuille_de_cours(Path(fichier).read_text(encoding="utf-8"))
    adresse = os.environ.get("FEUILLE_DE_COURS", "").strip() or lire_valeur(reglages, "liens.feuille_de_cours", "")
    if "output=csv" in adresse:
        try:
            return lire_feuille_de_cours(telecharger_feuille(adresse))
        except (OSError, ErreurClaire) as erreur:
            print(f"  La feuille de cours n'a pas répondu ({erreur}). J'essaie yfinance.")
    try:
        return lire_yfinance(valeurs_a_demander(reglages, portefeuille))
    except ErreurClaire as erreur:
        print(f"  {erreur}")
        return {}


def ranger_mail(nom, reglages, objet, page, texte):
    """Écrit un mail dans le dossier « sortie » avec sa fiche d'envoi."""
    ecrire_texte(SORTIE / f"{nom}.html", page)
    ecrire_texte(SORTIE / f"{nom}.txt", texte)
    empreinte = hashlib.sha256((SORTIE / f"{nom}.html").read_bytes()).hexdigest()
    fiche = {
        "objet": objet,
        "destinataire": destinataire(reglages),
        "page": str(SORTIE / f"{nom}.html"),
        "texte": str(SORTIE / f"{nom}.txt"),
        "reference_de_la_page": f"sha256:{empreinte}:{SORTIE / (nom + '.html')}",
        "taille_ko": round(len(page.encode("utf-8")) / 1024),
    }
    ecrire_json(SORTIE / f"{nom}.json", fiche)
    print(f"Mail prêt : {nom} ({fiche['taille_ko']} Ko)")
    print(f"  objet : {objet}")
    print(f"  fiche : {SORTIE / (nom + '.json')}")


def envoyer_mail(nom):
    """Envoie un mail déjà fabriqué."""
    chemin = SORTIE / f"{nom}.json"
    if not chemin.exists():
        raise ErreurClaire(f"Le mail « {nom} » n'est pas encore fabriqué.")
    reglages = lire_reglages(DOSSIER_DONNEES / "reglages.json")
    fiche = lire_json(chemin)
    page = Path(fiche["page"]).read_text(encoding="utf-8")
    texte = Path(fiche["texte"]).read_text(encoding="utf-8")
    envoyer(reglages, fiche["objet"], page, texte)
    print(f"Mail envoyé : {nom}")


def libelle(question, valeur):
    """La réponse telle qu'un humain la lit."""
    if isinstance(valeur, bool):
        if valeur:
            return "oui"
        return "non"
    if isinstance(valeur, list):
        noms = []
        for element in valeur:
            if isinstance(element, dict):
                noms.append(element["nom"])
            else:
                noms.append(libelle(question, element))
        return ", ".join(noms) or "toutes"
    for choix in question.get("choix", []):
        if choix["valeur"] == valeur:
            return choix["libelle"]
    if valeur in (None, ""):
        return "non précisé"
    texte = str(valeur)
    if isinstance(valeur, float):
        texte = texte.replace(".", ",")
    if question.get("unite"):
        texte += " " + question["unite"]
    return texte


# ------------------------------------------------------------- commandes

def commande_horaire(options):
    """Donne l'horaire que doit avoir la tâche planifiée."""
    reglages, _, _ = charger_tout()
    prevu = horaire(reglages)
    print(json.dumps(prevu, ensure_ascii=False))
    print(f"Newsletter {prevu['en_clair']}. La tâche démarre un peu avant, le temps d'écrire.")


def commande_verifier(options):
    """Contrôle les réglages et affiche le résumé."""
    reglages, portefeuille, _ = charger_tout()
    print("Réglages corrects.")
    print(f"  Newsletter : {titre_newsletter(reglages)}, {horaire(reglages)['en_clair']}")
    if a_un_pea(reglages):
        if portefeuille["suivi"] == "aucun":
            print("  Portefeuille : aucun suivi, la newsletter fait comme s'il n'y avait pas de PEA")
        else:
            print(f"  Portefeuille : {compter(len(portefeuille['lignes']), 'ligne')}, suivi {portefeuille['suivi']}")
        if ce_qui_manque(portefeuille):
            print(f"  Il manque {enumerer(ce_qui_manque(portefeuille))}.")
        for nom in portefeuille["a_completer"]:
            print(f"  À compléter : code de cotation de « {nom} » (à laisser vide pour un fonds de banque)")


def commande_importer(options):
    """Range les fichiers lus par l'IA."""
    changes = []
    trouves = importer(options.fichiers, DOSSIER_DONNEES, changes)
    if not trouves:
        raise ErreurClaire("Je n'ai rien reconnu dans " + enumerer(options.fichiers) + ". Il me faut du JSON, ou la feuille de cours en CSV.")
    print("Importé : " + ", ".join(trouves).replace("_", " "))
    if "cours" in trouves:
        dire_si_les_cours_sont_lus()
    if "changements" in trouves:
        dire_ce_qui_change(changes)
    if not (DOSSIER_DONNEES / "reglages.json").exists():
        print("  Attention : pas de réglages dans ces fichiers.")


def compter_les_cours(cours):
    """(valeurs dont le cours est fiable, valeurs demandées). Un taux de change sert aux calculs, ce n'est pas une valeur."""
    trouves = 0
    demandes = 0
    for fiche in cours.values():
        if fiche["code"].startswith(CHANGE):
            continue
        demandes += 1
        if fiche["reserve"] is None:
            trouves += 1
    return trouves, demandes


def dire_si_les_cours_sont_lus():
    """Juste après la lecture de la feuille : l'IA sait tout de suite s'il faut la relire."""
    trouves, demandes = compter_les_cours(lire_feuille_de_cours((DOSSIER_DONNEES / "cours.json").read_text(encoding="utf-8")))
    print(f"  Cours lus : {trouves} sur {demandes}.")
    if trouves == 0:
        print("  La feuille se remplit peut-être encore : relis-la dans dix secondes.")
        print("  Si rien ne vient, vérifie que c'est une feuille Google : dans un fichier Excel, les cours ne se calculent pas.")


HORAIRES = ["envoi.heure", "envoi.jours", "envoi.jours_choisis", "envoi.bilan"]
DANS_LA_FEUILLE = ("pea.", "alertes.", "apparence.couleur", "envoi.adresse", "envoi.reprise", "rubriques.graphique")


def dire_ce_qui_change(changes):
    """Ce que l'IA répète à la personne, et ce qu'il lui reste à changer ailleurs."""
    if not changes:
        print("  Rien ne change : ces réglages étaient déjà les tiens.")
        return
    questions = {}
    for question in charger_questions():
        questions[question["id"]] = question
    horaire_change = False
    feuille_change = False
    for identifiant, avant, apres in changes:
        question = questions[identifiant]
        print(f"  {question['question']} {libelle(question, apres)} (avant : {libelle(question, avant)})")
        if identifiant in HORAIRES:
            horaire_change = True
        if identifiant.startswith(DANS_LA_FEUILLE):
            feuille_change = True
    if horaire_change:
        print("À faire aussi : l'horaire de la tâche planifiée. La commande « horaire » donne le nouveau.")
    if feuille_change:
        print("À faire aussi : la feuille de cours. La commande « feuille » dit quoi y écrire.")


def commande_feuille(options):
    """Compare la feuille de cours aux réglages et prépare les écritures."""
    reglages, portefeuille, _ = charger_tout()
    cours_lus = {}
    feuille_alertes = None
    if (DOSSIER_DONNEES / "cours.json").exists():
        cours_lus = lire_json(DOSSIER_DONNEES / "cours.json")
    if (DOSSIER_DONNEES / "feuille-alertes.json").exists():
        feuille_alertes = lire_json(DOSSIER_DONNEES / "feuille-alertes.json")
    ecritures = ecritures_pour_la_feuille(reglages, portefeuille, cours_lus, feuille_alertes)
    if not ecritures:
        print("La feuille de cours est à jour.")
    for ecriture in ecritures:
        print(json.dumps(ecriture, ensure_ascii=False))
    for nom in valeurs_sans_code(reglages, portefeuille):
        print(f"Code à trouver : {nom}")


def lire_la_fiche(chemin):
    """Une fiche de lecture : celle que l'IA a écrite, ou celle qu'on tire d'un fichier de courtier."""
    chemin = Path(chemin)
    if chemin.suffix.lower() == ".json":
        try:
            fiche = lire_json(chemin)
        except FileNotFoundError:
            raise ErreurClaire(f"Je ne trouve pas le fichier {chemin}")
        except ValueError as erreur:
            raise ErreurClaire(f"La fiche n'est pas un JSON valide : {erreur}")
        if isinstance(fiche, dict) and isinstance(fiche.get("lecture"), dict):
            fiche = fiche["lecture"]  # le fichier « en attente » : on reprend la lecture là où elle s'était arrêtée
        if not isinstance(fiche, dict) or not isinstance(fiche.get("lignes"), list):
            raise ErreurClaire("La fiche doit contenir « lignes », une liste. Le modèle est dans redaction/lire-un-portefeuille.md")
        return fiche
    lu = lire_portefeuille(chemin)
    fiche = fiche_depuis_un_fichier(lu)
    fiche["empreinte"] = lu["empreinte"]
    fiche["remarques"] = list(lu["avertissements"])
    for champ, intitule in lu["colonnes"].items():
        fiche["remarques"].append(f"colonne {champ} : « {intitule} »")
    for ignoree in lu["ignorees"]:
        fiche["remarques"].append(f"Non lue : {ignoree['ligne']} ({ignoree['raison']})")
    return fiche


def noter_les_reponses(fiche, reponses):
    """Ajoute à la fiche les réponses données sur la ligne de commande : « complet=oui »."""
    if not isinstance(fiche.get("reponses"), dict):
        fiche["reponses"] = {}
    for texte in reponses:
        question, egal, valeur = texte.partition("=")
        if not egal or not valeur:
            raise ErreurClaire(f"Réponse illisible : « {texte} ». Écris QUESTION=CHOIX, par exemple complet=oui.")
        fiche["reponses"][question.strip()] = valeur.strip()


def controler_la_fiche(fiche):
    """Le bilan du contrôle, comparé au portefeuille en place."""
    bilan = controler(fiche, lire_l_ancien(DOSSIER_DONNEES), moment_present().date())
    if fiche.get("empreinte"):
        bilan["empreinte"] = fiche["empreinte"]
    return bilan


def afficher_le_bilan(fiche, bilan):
    """Ce que l'IA doit montrer à la personne, puis lui demander."""
    print(f"Lecture : {compter(len(bilan['lues']), 'ligne')}.")
    for texte in bilan["lues"]:
        print(f"  {texte}")
    if bilan["especes"] is not None:
        print(f"  Espèces : {euros_fr(bilan['especes'], 2)}")
    for titre, textes in (("Ce qui change", bilan["changements"]), ("Remarques", bilan["notes"] + fiche.get("remarques", []))):
        if textes:
            print(f"{titre} :")
        for texte in textes:
            print(f"  {texte}")
    if bilan["a_completer"]:
        print(f"Code de cotation à trouver : {enumerer(bilan['a_completer'])}. Un fonds de banque n'en a pas : laisse le code vide.")
    if bilan["questions"]:
        print(f"{len(bilan['questions'])} à poser avant d'enregistrer (relis d'abord l'image à cet endroit) :")
    for question in bilan["questions"]:
        print(f"  [{question['id']}] {question['constat']} {question['demande']}")
        for possible in question["choix"]:
            print(f"      {possible['valeur']} : {possible['libelle']}")
    if bilan["questions"]:
        print("Si on s'arrête là :")
    print(bilan["conclusion"])
    if bilan["manque_en_clair"]:
        print(f"  Il manque {enumerer(bilan['manque_en_clair'])}.")


def commande_lire_portefeuille(options):
    """Lit un portefeuille, le contrôle et pose les questions. N'enregistre rien."""
    fiche = lire_la_fiche(options.fichier)
    noter_les_reponses(fiche, options.reponse)
    bilan = controler_la_fiche(fiche)
    ecrire_json(SORTIE / "lecture.json", fiche)
    ecrire_json(SORTIE / "bilan-lecture.json", bilan)
    afficher_le_bilan(fiche, bilan)
    print(f"Fiche à corriger ou à compléter : {SORTIE / 'lecture.json'}")


def commande_enregistrer_portefeuille(options):
    """Range la dernière lecture, si plus rien n'est en suspens."""
    chemin = SORTIE / "lecture.json"
    if options.sans_suivi:
        fiche = {"origine": "texte", "lignes": []}
        if chemin.exists():
            fiche = lire_json(chemin)
        fiche["suivi"] = "aucun"
    elif not chemin.exists():
        raise ErreurClaire("Lance d'abord « lire-portefeuille ».")
    else:
        fiche = lire_json(chemin)
    noter_les_reponses(fiche, options.reponse)
    bilan = controler_la_fiche(fiche)
    jour = moment_present().date()
    if bilan["questions"] and options.en_attente:
        mettre_en_attente(fiche, bilan, jour, DOSSIER_DONNEES)
        print(f"Rien n'est enregistré. La prochaine newsletter posera {compter(len(bilan['questions']), 'question')}.")
        print(f"  à garder : portefeuille/en_attente : {DOSSIER_DONNEES / ATTENTE}")
        return
    if bilan["questions"] and not options.sans_suivi:
        noms = []
        for question in bilan["questions"]:
            noms.append(question["id"])
        raise ErreurClaire("Il reste des questions sans réponse : " + ", ".join(noms) + ". Pose-les, puis ajoute --reponse QUESTION=CHOIX.")
    enregistrer_portefeuille(portefeuille_du_bilan(bilan, jour), jour, DOSSIER_DONNEES)
    chemin.unlink(missing_ok=True)
    print(f"Portefeuille enregistré : {compter(len(bilan['lignes']), 'ligne')}. {bilan['conclusion']}")
    dire_ce_qu_il_faut_garder()


def dire_ce_qu_il_faut_garder(reglages_changes=False):
    """Les documents à recopier dans la mémoire de l'assistant après un changement de portefeuille."""
    if os.environ.get("GITHUB_REPOSITORY"):
        return  # « garder » s'en charge
    print("À garder dans ta mémoire :")
    for document, contenu in (("actuel", PORTEFEUILLE), ("versions", VERSIONS)):
        if (DOSSIER_DONNEES / contenu).exists():
            print(f"  portefeuille/{document} : {DOSSIER_DONNEES / contenu}")
    print("  portefeuille/en_attente : à supprimer s'il existe")
    if reglages_changes:
        print(f"  reglages/actuels : {DOSSIER_DONNEES / 'reglages.json'}")


def commande_rien_na_change(options):
    """La personne dit que son portefeuille est toujours juste."""
    jour = moment_present().date()
    if options.le:
        donne = lire_date(options.le)
        if donne is None or donne > jour:
            raise ErreurClaire("La date doit être passée et s'écrire AAAA-MM-JJ.")
        jour = donne
    if not confirmer(jour, DOSSIER_DONNEES):
        # Mode GitHub avec le fichier du courtier : la date se garde dans le journal.
        chemin = DOSSIER_DONNEES / "journal.json"
        journal = module_journal.lire_journal(chemin)
        journal["confirme_le"] = jour.isoformat()
        ecrire_json(chemin, journal)
    print(f"C'est noté : rien n'a changé au {date_courte(jour)}.")


def dernier_cours_de(nom, code, portefeuille, journal):
    """Le dernier cours connu d'une valeur, en euros, pour repérer une virgule mal placée. None si on n'en a pas."""
    ligne = None
    try:
        ligne = trouver_la_ligne(portefeuille, {"genre": "achat", "nom": nom, "code": code})
    except ErreurClaire:
        return None  # plusieurs lignes possibles : « appliquer » posera la question
    if ligne is not None:
        code = ligne["code"]
    code = code or code_connu(nom)
    if code and (DOSSIER_DONNEES / "cours.json").exists():
        prix = prix_fiables(en_euros(lire_feuille_de_cours((DOSSIER_DONNEES / "cours.json").read_text(encoding="utf-8"))))
        if prix.get(code):
            return prix[code]
    for releve in reversed(journal["releves"]):
        if code and code in releve.get("cours", {}):
            return releve["cours"][code]
    if ligne is not None:
        return ligne.get("cours_connu") or ligne["cours_fichier"]
    return None


def commande_operation(options):
    """Un achat, une vente, un versement… raconté par la personne. Le programme refait les calculs."""
    reglages, portefeuille, journal = charger_tout()
    if not a_un_pea(reglages):
        raise ErreurClaire("Les réglages disent qu'il n'y a pas de PEA.")
    if lire_l_attente(DOSSIER_DONNEES) is not None:
        raise ErreurClaire("Une lecture du PEA attend encore des réponses. Termine-la d'abord, puis note l'opération.")
    jour = moment_present().date()
    ancien = lire_le_portefeuille(DOSSIER_DONNEES)
    if ancien.pop("du_fichier", False):
        ancien["date_maj"] = module_journal.jour_du_fichier(journal, ancien["empreinte"], jour)
    brute = {"genre": options.genre, "nom": options.nom}
    for champ in ("quantite", "prix", "montant", "facteur", "frais", "code", "date"):
        brute[champ] = getattr(options, champ)
    cours = None
    if options.nom:
        cours = dernier_cours_de(options.nom, options.code.strip().upper(), ancien, journal)
    nouveau, operation, phrase, doute = appliquer(ancien, brute, jour, cours, options.confirme)
    if operation["genre"] == "versement" and not doute and not options.confirme:
        plafond = PLAFONDS[lire_valeur(reglages, "pea.plafond", "classique")]
        doute = doute_sur_le_plafond(operation["montant"], reglages["pea"].get("versements"), plafond)
    if doute:
        print(f"À confirmer : {doute}")
        if os.environ.get("GITHUB_REPOSITORY"):
            print("Rien n'est enregistré. Corrige, ou recommence en cochant « C'est juste ».")
        else:
            print("Rien n'est enregistré. Pose la question à la personne, puis relance la même commande avec --confirme si c'est juste.")
        return

    if ancien.get("empreinte") and ancien["lignes"]:
        ecrire_json(DOSSIER_DONNEES / PORTEFEUILLE, ancien)  # le fichier du courtier devient la version à laquelle on peut revenir
    nouveau.pop("a_completer", None)
    if options.premier:
        ouvrir_le_pea(nouveau, operation)
    enregistrer_portefeuille(nouveau, jour, DOSSIER_DONNEES, meme_vide=True)
    print(f"C'est noté : {phrase}.")
    if ancien["especes"] is not None and nouveau["especes"] is None:
        print("  Les espèces notées ne collent plus avec cette opération : elles ne sont plus comptées. Demande leur montant pour les suivre.")
    for nom in verifier_lignes(nouveau)["a_completer"]:
        if operation["genre"] == "achat" and nom == operation["nom"]:
            print(f"  Code de cotation à trouver : {nom}. Puis : operation correction \"{nom}\" --code PLACE:SYMBOLE")
    reglages_changes = suivre_les_reglages(reglages, operation, options.premier)
    dire_ce_qu_il_faut_garder(reglages_changes)


def suivre_les_reglages(reglages, operation, premier=False):
    """Un versement compte dans le plafond, une division change les prix surveillés. Renvoie vrai si les réglages ont changé."""
    genre = operation["genre"]
    pea = reglages.setdefault("pea", {})
    change = False
    if genre == "versement" and premier:
        pea["ouverture"] = operation["date"]
        pea["versements"] = operation["montant"]
        change = True
        print(f"  Premier versement : le plan date du {date_courte(lire_date(operation['date']))}, le plafond et les cinq ans sont suivis.")
    elif genre == "versement":
        if not pea.get("ouverture"):
            print("  La date du premier versement n'est pas connue. Si c'était celui-ci : revenir 1, puis la même commande avec --premier.")
        if pea.get("versements") is None:
            print("  Le total déjà versé n'est pas connu : le plafond n'est donc pas suivi.")
        else:
            pea["versements"] = min(PLAFOND_LE_PLUS_HAUT, round(pea["versements"] + operation["montant"], 2))
            change = True
            plafond = PLAFONDS[lire_valeur(reglages, "pea.plafond", "classique")]
            print(f"  Total versé : {euros_fr(pea['versements'])} sur {euros_fr(plafond)}.")
            if pea["versements"] > plafond:
                print("  C'est plus que le plafond du PEA : vérifie le total déjà versé avec la personne.")
    if genre in ("division", "gratuites") and operation["facteur"] != 1 and pea.get("reperes"):
        ajustes = ajuster_les_reperes(pea["reperes"], operation, operation["facteur"])
        if ajustes != pea["reperes"]:
            pea["reperes"] = ajustes
            change = True
            print("  Les prix surveillés de cette valeur ont été ajustés.")
    if change:
        ecrire_json(DOSSIER_DONNEES / "reglages.json", reglages)
    return change


def commande_prix(options):
    """Le dernier prix d'un fonds sans cotation, trouvé par l'IA sur le site de sa société de gestion."""
    jour = moment_present().date()
    trouve_le = jour
    if options.date:
        trouve_le = lire_date(options.date)
        if trouve_le is None or trouve_le > jour:
            raise ErreurClaire("La date doit être passée et s'écrire AAAA-MM-JJ.")
    portefeuille = lire_le_portefeuille(DOSSIER_DONNEES)
    portefeuille.pop("du_fichier", None)
    nouveau, nom, doute = noter_un_prix(portefeuille, options.nom, options.prix, trouve_le, options.source, options.confirme)
    if doute:
        print(f"À confirmer : {doute}")
        print("Rien n'est enregistré. Vérifie la source, puis relance avec --confirme si c'est juste.")
        return
    nouveau.pop("a_completer", None)
    ecrire_json(DOSSIER_DONNEES / PORTEFEUILLE, nouveau)
    print(f"Prix noté : {nom}, {date_courte(trouve_le)}. Relance « preparer » s'il a déjà tourné aujourd'hui.")
    print(f"  à garder : portefeuille/actuel : {DOSSIER_DONNEES / PORTEFEUILLE}")


def commande_versions(options):
    """Liste les portefeuilles précédents."""
    versions = lire_versions(DOSSIER_DONNEES)
    if not versions:
        print("Pas de version précédente.")
    for numero, version in enumerate(versions, start=1):
        contenu = "PEA vide"
        if version.get("lignes"):
            contenu = f"{len(version['lignes'])} lignes, à jour au {version.get('date_maj') or 'date inconnue'}"
        if version.get("operations"):
            derniere = version["operations"][-1]
            contenu += f", dernière opération : {derniere['genre']} {derniere.get('nom', '')}".rstrip() + f" du {derniere.get('date', '')}"
        print(f"{numero} : {contenu} (version remplacée le {version['archive_le']})")


def commande_revenir(options):
    """Remet un portefeuille précédent, et annule ce que ses opérations avaient changé dans les réglages."""
    quitte = lire_si_possible(DOSSIER_DONNEES / PORTEFEUILLE, {})
    remise = revenir(options.numero, moment_present().date(), DOSSIER_DONNEES)
    if remise.get("lignes"):
        print(f"Version remise : {len(remise['lignes'])} lignes, à jour au {remise.get('date_maj') or 'date inconnue'}.")
    else:
        print("Version remise : un PEA sans aucune ligne.")
    dire_ce_qu_il_faut_garder()
    reglages = lire_si_possible(DOSSIER_DONNEES / "reglages.json", {})
    pea = reglages.get("pea") or {}
    avant = (pea.get("versements"), pea.get("reperes") or [])
    apres = suivre_un_retour(*avant, quitte.get("operations") or [], remise.get("operations") or [])
    if apres != avant:
        pea["versements"], pea["reperes"] = apres
        ecrire_json(DOSSIER_DONNEES / "reglages.json", reglages)
        print("  Le total versé et les prix surveillés sont revenus comme avant, eux aussi.")
        print(f"  reglages/actuels : {DOSSIER_DONNEES / 'reglages.json'}")


def commande_sauvegarder(options):
    """Met toutes les données dans un seul fichier, pour les garder ou changer d'assistant."""
    contenu = sauvegarder(moment_present().date(), DOSSIER_DONNEES)
    chemin = SORTIE / "mon-pea-donnees.json"
    ecrire_json(chemin, contenu)
    print("Sauvegarde : " + ", ".join(contenu["documents"]).replace("_", " "))
    print(f"  {chemin}")


def commande_valeurs(options):
    """Affiche les codes à suivre, dans l'ordre de la feuille de cours."""
    reglages, portefeuille, _ = charger_tout()
    for valeur in valeurs_a_demander(reglages, portefeuille):
        print(f"{valeur['nom']};{valeur['code']};{valeur['groupe']}")


def demande_recente(moment):
    """Vrai si la personne vient de toucher « Recevoir une newsletter maintenant » sur son tableau de bord."""
    demande = lire_si_possible(DOSSIER_DONNEES / "demande.json", {})
    if demande.get("quoi") != "maintenant":
        return False
    try:
        faite_le = datetime.fromisoformat(str(demande.get("le")).replace("Z", "+00:00"))
        age = moment - faite_le
    except (ValueError, TypeError):
        return False
    return timedelta(minutes=-10) <= age <= timedelta(minutes=MINUTES_D_UNE_DEMANDE)


def silence(options, reglages, journal, moment):
    """Dit pourquoi il n'y a rien à envoyer, et efface l'ancien brief. Renvoie faux s'il faut écrire."""
    if options.forcer:
        return False
    raison = raison_de_silence(reglages, journal, moment.date(), demande_recente(moment))
    if raison is None:
        return False
    for ancien in ("brief.json", "donnees.json", "contenu.json", "newsletter.json"):
        (SORTIE / ancien).unlink(missing_ok=True)
    print(f"Rien à envoyer : {raison}.")
    return True


def completer_les_quantites(portefeuille, cours):
    """Estime, avec les cours du jour, les quantités que la personne a accepté de faire estimer."""
    estimees = estimer_les_quantites(portefeuille, cours)
    chemin = DOSSIER_DONNEES / PORTEFEUILLE
    if not estimees or not chemin.exists():
        return
    range_ = lire_json(chemin)
    range_["lignes"] = portefeuille["lignes"]
    ecrire_json(chemin, range_)
    print(f"Quantités estimées d'après la valeur affichée : {enumerer(estimees)}.")
    print(f"  à garder : portefeuille/actuel : {chemin}")


def chercher_une_nouvelle_version(reglages, journal, jour):
    """La fiche de la nouvelle version du programme, ou None.

    Avec un tableau de bord, elle est rangée une seule fois, prête à être installée d'un clic.
    """
    dossier = SORTIE / "nouvelle-version"
    shutil.rmtree(dossier, ignore_errors=True)
    if not lire_valeur(reglages, "envoi.nouveautes", True) or depot() == "non":
        return None
    texte = texte_en_ligne()
    copie = SORTIE / "nouveautes.md"
    if texte is None and copie.exists():
        texte = copie.read_text(encoding="utf-8")  # sans Internet dans le terminal, c'est l'IA qui a lu la page
    if texte is None:
        if jour.weekday() == JOUR_DES_NOUVEAUTES:
            print(f"  Nouvelle version ? Ce terminal ne joint pas GitHub. Une fois par semaine, ouvre {depot()}/blob/main/NOUVEAUTES.md avec ton outil web, "
                  f"copie le texte tel quel dans {copie}, puis relance cette commande.")
        return None
    fiche = plus_recente(texte=texte)
    if fiche is None:
        return None
    if lire_valeur(reglages, "liens.tableau_de_bord", "") and journal["version_prete"] != fiche["version"]:
        fichiers = preparer_l_installation(fiche, dossier, jour)
        ecrire_json(dossier / "a-garder.json", {"version": fiche["version"], "fichiers": fichiers})
    return fiche


def ajouter_l_annonce(donnees, reglages, journal, jour):
    """Un horaire à appliquer ou une nouvelle version : dit en fin de newsletter."""
    systeme = lire_si_possible(DOSSIER_DONNEES / "systeme.json", {})
    fiche = chercher_une_nouvelle_version(reglages, journal, jour)
    donnees["annonce"] = annonce_du_jour(reglages, journal, systeme, fiche, jour)
    if donnees["annonce"] is not None:
        donnees["astuce"] = None  # une chose à la fois : l'astuce attendra


def commande_preparer(options):
    """Rassemble les chiffres du jour."""
    reglages, portefeuille, journal = charger_tout()
    moment = moment_present()
    if silence(options, reglages, journal, moment):
        return
    cours = charger_cours(options.cours, reglages, portefeuille)
    completer_les_quantites(portefeuille, cours)
    calendrier = lire_echeances(DOSSIER_DONNEES / "echeances.json")
    attente = lire_l_attente(DOSSIER_DONNEES)
    donnees = preparer(reglages, portefeuille, cours, journal, moment, options.edition, calendrier, attente)
    ajouter_l_annonce(donnees, reglages, journal, moment.date())
    brief = creer_brief(reglages, donnees, journal, moment, portefeuille, calendrier)
    ecrire_json(SORTIE / "donnees.json", donnees)
    ecrire_json(SORTIE / "brief.json", brief)
    trouves, demandes = compter_les_cours(cours)
    if trouves:
        print(f"Chiffres prêts ({donnees['nom_edition']}) : {trouves} cours fiables sur {demandes}. {donnees['legende_cours']}.")
    else:
        attendus = 0
        for valeur in valeurs_a_demander(reglages, portefeuille):
            if not valeur["code"].startswith(CHANGE):
                attendus += 1
        print(f"Chiffres prêts ({donnees['nom_edition']}), mais sans aucun cours : 0 sur {attendus} attendus. "
              "La newsletter peut partir quand même : elle parle d'actualité et le dit.")
    for fiche in cours.values():
        if fiche["reserve"] is None:
            continue
        if fiche["code"].startswith(CHANGE):
            print(f"  Taux de change à vérifier : {fiche['code']} ({fiche['reserve']}). Les lignes dans cette devise ne sont pas converties.")
        else:
            print(f"  À vérifier : {fiche['nom']} ({fiche['reserve']})")
        place = PLACES_SANS_COURS.get(fiche["code"].split(":")[0])
        if place is not None and fiche["cours"] is None and fiche["source"] == "Google Finance":
            print(f"    Google Finance ne donne pas les cours de la Bourse {place}. Cherche la cotation de Francfort, en euros (FRA:…).")
    for division in donnees["divisions"]:
        print(f"  Division du titre à vérifier : {division['nom']}, facteur {nombre_fr(division['facteur'], 2)} depuis le {division['depuis']}")
    print(f"  brief de l'IA : {SORTIE / 'brief.json'}")


def commande_echeances(options):
    """Contrôle le calendrier trouvé par l'IA, puis le range."""
    reglages, portefeuille, _ = charger_tout()
    calendrier = lire_echeances(DOSSIER_DONNEES / "echeances.json")
    recherches = lire_json(options.contenu)
    ajouter_recherches(calendrier, recherches, reglages, portefeuille, moment_present().date())
    ecrire_json(DOSSIER_DONNEES / "echeances.json", calendrier)
    print(f"Calendrier à jour : {len(calendrier['evenements'])} rendez-vous. Relance « preparer » pour les afficher.")
    print(f"  à garder : echeances/actuelles : {DOSSIER_DONNEES / 'echeances.json'}")


def fabriquer_newsletter(reglages, donnees, contenu):
    """Ajoute les rendez-vous connus d'avance, puis fait la page et la version texte."""
    completer_agenda(contenu, donnees["rendez_vous"], lire_date(donnees["jour"]))
    page = composer_newsletter_legere(creer_theme(reglages), donnees, contenu)
    ranger_mail("newsletter", reglages, objet_du_mail(donnees, contenu), page, texte_newsletter(donnees, contenu))


def commande_composer(options):
    """Contrôle le texte de l'IA, puis fabrique le mail."""
    reglages, _, journal = charger_tout()
    if not (SORTIE / "donnees.json").exists():
        raise ErreurClaire("Lance d'abord « preparer ». S'il a répondu « rien à envoyer », il n'y a rien à composer.")
    donnees = lire_json(SORTIE / "donnees.json")
    contenu = lire_json(options.contenu)
    jour = moment_present().date()
    deja = module_journal.actualites_recentes(journal, jour)
    regles = regles_du_controle(reglages, donnees, journal, jour)
    problemes = verifier_contenu(contenu, jour, donnees["duree"], donnees["avec_pea"], deja, regles)
    if problemes:
        raise ErreurClaire("Le texte n'est pas prêt :\n  " + "\n  ".join(problemes))
    ecrire_json(SORTIE / "contenu.json", contenu)
    print(f"Texte accepté : {compter(nombre_de_mots(contenu), 'mot')}, {compter(len(contenu.get('actualites', [])), 'actualité')}.")
    fabriquer_newsletter(reglages, donnees, contenu)


def raison_de_ne_pas_surveiller(reglages, moment, horaire):
    """Pourquoi ne pas regarder les cours maintenant, ou None s'il faut le faire."""
    if not a_un_pea(reglages) or not lire_valeur(reglages, "alertes.actives"):
        return "Alertes désactivées."
    if en_pause(reglages, moment.date()):
        return "Alertes en pause, selon tes réglages."
    if horaire and lire_valeur(reglages, "alertes.moteur") != "github":
        return "Les alertes ne sont pas confiées à GitHub, selon tes réglages."
    if not module_alertes.passage_prevu(horaire, lire_valeur(reglages, "alertes.passages")):
        return "Pas de vérification prévue à cette heure, selon tes réglages."
    ferme = raison_fermeture(moment.date())
    if ferme is not None:
        return f"Bourse fermée : c'est {ferme}."
    return None


def commande_alertes(options):
    """Cherche les forts mouvements. Ne fait rien s'il n'y en a pas."""
    reglages, portefeuille, journal = charger_tout()
    moment = moment_present()
    raison = raison_de_ne_pas_surveiller(reglages, moment, options.horaire)
    if raison is not None:
        print(raison)
        return
    cours = charger_cours(options.cours, reglages, portefeuille)
    valeurs = valeurs_a_demander(reglages, portefeuille)
    valorisation = valoriser(portefeuille, cours)
    trouvees = module_alertes.chercher_alertes(valeurs, cours, reglages, journal, moment, valorisation)
    if not trouvees:
        print(f"Aucun mouvement de {nombre_fr(lire_valeur(reglages, 'alertes.seuil'), 1)} % ou plus à signaler.")
        return
    donnees = preparer(reglages, portefeuille, cours, journal, moment)
    page = composer_alerte(creer_theme(reglages), donnees, trouvees)
    ranger_mail("alerte", reglages, module_alertes.objet_alerte(trouvees), page, texte_alerte(donnees, trouvees))
    ecrire_json(SORTIE / "alertes.json", trouvees)
    if options.envoyer:
        envoyer_mail("alerte")
        noter_au_journal("alerte")


def commande_rappel(options):
    """Fabrique le mail qui demande de mettre le portefeuille à jour."""
    reglages, portefeuille, journal = charger_tout()
    if not a_un_pea(reglages):
        print("Pas de portefeuille à mettre à jour.")
        return
    donnees = preparer(reglages, portefeuille, {}, journal, moment_present(), attente=lire_l_attente(DOSSIER_DONNEES))
    if not donnees["rappel"]:
        print("Le portefeuille est à jour, selon le rythme choisi.")
        return
    page = composer_rappel(creer_theme(reglages), donnees)
    ranger_mail("rappel", reglages, f"{donnees['titre']} : {dire(donnees, 'rappel_objet')}", page, texte_simple(donnees, phrases_du_rappel(donnees)))
    if options.envoyer:
        envoyer_mail("rappel")
        noter_au_journal("rappel")


def dire_si_les_cours_arrivent(cours, legende):
    """Une ligne du mail de test : une panne de cours se voit tout de suite, pas le lendemain matin."""
    trouves, demandes = compter_les_cours(cours)
    if trouves == 0:
        return f"Pas encore : aucun sur {demandes}"
    debut = "Oui"
    if trouves < demandes:
        debut = "En partie"
    return f"{debut}, {trouves} sur {demandes}. {legende}"


def commande_test(options):
    """Fabrique le mail de fin d'installation, avec le résumé des réglages."""
    reglages, portefeuille, journal = charger_tout()
    cours = {}
    if (DOSSIER_DONNEES / "cours.json").exists():  # la feuille de cours vient d'être lue
        cours = charger_cours("", reglages, portefeuille)
    donnees = preparer(reglages, portefeuille, cours, journal, moment_present())
    resume = []
    for question in charger_questions():
        if question["id"] == "envoi.mode" and not os.environ.get("GITHUB_REPOSITORY"):
            continue  # avec une IA, il n'y a qu'une façon d'envoyer
        if question["moment"] == "installation" and question_concerne(question, reglages):
            resume.append((question["question"], libelle(question, lire_valeur(reglages, question["id"]))))
    resume.append(("Quand arrive-t-elle ?", majuscule(horaire(reglages)["en_clair"])))
    if cours:
        resume.append(("Les cours arrivent-ils ?", dire_si_les_cours_arrivent(cours, donnees["legende_cours"])))
    page = composer_test(creer_theme(reglages), donnees, resume)
    phrases = [dire(donnees, "test_titre") + ".", dire(donnees, "test_texte")]
    for nom, valeur in resume:
        phrases.append(f"{nom} {valeur}")
    phrases.append(dire(donnees, "test_prudence"))
    ranger_mail("test", reglages, f"{donnees['titre']} : mail de test", page, texte_simple(donnees, phrases))
    if options.envoyer:
        envoyer_mail("test")


def notes_du_jour(donnees):
    """Ce qui vient d'être dit une fois pour toutes : notes, achat régulier, astuce."""
    identifiants = []
    for note in donnees.get("a_noter") or []:
        if note["id"]:
            identifiants.append(note["id"])
    for champ in ("achat", "astuce", "annonce"):
        if donnees.get(champ) is not None and donnees[champ]["id"]:
            identifiants.append(donnees[champ]["id"])
    return identifiants


def noter_au_journal(nom):
    """Inscrit un envoi au journal. Renvoie la page du jour, à garder dans le tableau de bord."""
    if not (SORTIE / f"{nom}.json").exists():
        raise ErreurClaire(f"Rien à noter : le mail « {nom} » n'a pas été fabriqué.")
    chemin = DOSSIER_DONNEES / "journal.json"
    journal = module_journal.lire_journal(chemin)
    moment = moment_present()
    jour = moment.date()
    if nom == "newsletter":
        fiche = lire_json(SORTIE / "newsletter.json")
        donnees = lire_json(SORTIE / "donnees.json")
        contenu = lire_json(SORTIE / "contenu.json")
        actualites = []
        for actualite in contenu.get("actualites", []):
            actualites.append(actualite)
        for groupe in contenu.get("titres_presse", []):
            for titre in groupe["titres"]:
                actualites.append({"titre": titre["titre"], "source_url": titre["url"]})
        lecon = ""
        if donnees["options"]["rubriques.mini_lecon"] and contenu.get("mini_lecon"):
            lecon = contenu["mini_lecon"].get("titre", "")
        module_journal.noter_envoi(journal, jour, donnees["edition"], fiche["objet"], actualites, lecon)
        if donnees["releve"] is not None:
            module_journal.noter_releve(journal, donnees["releve"])
        if donnees.get("rappel"):
            module_journal.noter_rappel(journal, jour)
        if donnees.get("note") is not None:
            module_journal.noter_annonce(journal, jour, donnees["note"]["jour"])
        module_journal.noter_les_notes(journal, notes_du_jour(donnees), jour)
        if donnees.get("fichier"):
            journal["fichier"] = donnees["fichier"]
        nouvelle = nouvelle_version_a_garder()
        if nouvelle:
            journal["version_prete"] = nouvelle["version"]
        edition = {"date": jour.isoformat(), "objet": fiche["objet"], "texte": Path(fiche["texte"]).read_text(encoding="utf-8")}
        ecrire_json(SORTIE / "edition-du-jour.json", edition)
    elif nom == "alerte":
        for alerte in lire_json(SORTIE / "alertes.json"):
            module_journal.noter_alerte(journal, alerte, moment)
    elif nom == "rappel":
        module_journal.noter_rappel(journal, jour)
    ecrire_json(chemin, module_journal.alleger(journal))
    page = module_journal.page_du_jour(journal, jour)
    if (DOSSIER_DONNEES / "feuille-alertes.json").exists():
        page["script_alertes"] = etat_du_script(lire_json(DOSSIER_DONNEES / "feuille-alertes.json"))
    return page


def nouvelle_version_a_garder():
    """La version téléchargée aujourd'hui et ses fichiers, ou un dictionnaire vide."""
    return lire_si_possible(SORTIE / "nouvelle-version" / "a-garder.json", {})


def commande_envoyer(options):
    """Envoie un mail fabriqué."""
    envoyer_mail(options.nom)


def commande_messages(options):
    """Où chercher les réponses de la personne, et lesquelles sont déjà traitées."""
    reglages, _, journal = charger_tout()
    recherche = recherche_des_reponses(reglages, journal, moment_present().date())
    if recherche is None:
        print("La boîte mail n'est pas reliée : aucune réponse à chercher.")
        return
    print(json.dumps({
        "recherche": recherche,
        "objets_a_ignorer": objets_a_ignorer(reglages, journal),
        "deja_traites": module_journal.messages_traites(journal),
    }, ensure_ascii=False))


def commande_noter(options):
    """Inscrit un envoi au journal et range la page du jour pour le tableau de bord."""
    if options.nom == "message":
        if not options.identifiant:
            raise ErreurClaire("Donne l'identifiant du message : noter message ID")
        chemin = DOSSIER_DONNEES / "journal.json"
        journal = module_journal.lire_journal(chemin)
        module_journal.noter_message(journal, moment_present().date(), options.identifiant)
        ecrire_json(chemin, module_journal.alleger(journal))
        print("Message noté : il ne sera pas traité deux fois.")
        return
    page = noter_au_journal(options.nom)
    ecrire_json(SORTIE / "journal-du-jour.json", page)
    print("Journal à jour. À garder dans ta mémoire :")
    print(f"  journal/{page['date']} : {SORTIE / 'journal-du-jour.json'}")
    if options.nom == "newsletter":
        print(f"  editions/{page['date']} : {SORTIE / 'edition-du-jour.json'}")
        for document, fichier in nouvelle_version_a_garder().get("fichiers", {}).items():
            print(f"  {document} : {fichier}")


def commande_quotidien(options):
    """Mode GitHub : prépare, compose et envoie la newsletter sans IA."""
    reglages, portefeuille, journal = charger_tout()
    moment = moment_present()
    if silence(options, reglages, journal, moment):
        return
    cours = charger_cours(options.cours, reglages, portefeuille)
    completer_les_quantites(portefeuille, cours)
    calendrier = lire_echeances(DOSSIER_DONNEES / "echeances.json")
    attente = lire_l_attente(DOSSIER_DONNEES)
    donnees = preparer(reglages, portefeuille, cours, journal, moment, options.edition, calendrier, attente)
    ajouter_l_annonce(donnees, reglages, journal, moment.date())
    donnees["sans_ia"] = True
    bilan = donnees["edition"] == "bilan"
    deja = []
    if not bilan:  # le bilan peut redonner un titre de la semaine
        deja = module_journal.actualites_recentes(journal, moment.date())
    jours = jours_a_couvrir(journal, moment.date(), bilan)
    titres = chercher_titres(reglages, portefeuille, moment, deja, jours)
    contenu = contenu_automatique(donnees, titres, journal)
    ecrire_json(SORTIE / "donnees.json", donnees)
    ecrire_json(SORTIE / "contenu.json", contenu)
    fabriquer_newsletter(reglages, donnees, contenu)
    if options.envoyer:
        envoyer_mail("newsletter")
        noter_au_journal("newsletter")


# ------------------------------------------- installer, mettre à jour

def installer_avec_chatgpt(options):
    """Les deux fichiers à garder dans la bibliothèque de la personne, et la consigne de la tâche planifiée.

    Sert à l'installation, puis à chaque nouvelle version. Rien n'a besoin d'Internet.
    """
    feuille = re.search(r"(?:/d/)?([\w-]{25,})", options.feuille)
    adresse = ""
    if feuille is not None:
        adresse = f"https://docs.google.com/spreadsheets/d/{feuille.group(1)}/edit"
    elif options.feuille:
        raise ErreurClaire("Je ne reconnais pas l'adresse de la feuille Google Sheets.")
    chemin = DOSSIER_DONNEES / "reglages.json"
    reglages = lire_si_possible(chemin, {})
    ecrire_valeur(reglages, "liens.tableau_de_bord", "")
    ecrire_valeur(reglages, "liens.feuille_de_cours", adresse)
    ecrire_valeur(reglages, "envoi.mode", "mail_perso")  # ChatGPT envoie avec Gmail
    ecrire_valeur(reglages, "installation.assistant", "chatgpt")
    ecrire_json(chemin, reglages)
    reglages, _, _ = charger_tout()

    dossier = SORTIE / "installation"
    shutil.rmtree(dossier, ignore_errors=True)
    commit = commit_du_dossier(DOSSIER_PROJET)
    octets, empreinte = empaqueter_en_zip(DOSSIER_PROJET, commit)
    dossier.mkdir(parents=True)
    (dossier / "mon-pea-programme.zip").write_bytes(octets)
    jour = moment_present().date()
    ecrire_json(dossier / "mon-pea-donnees.json", sauvegarder(jour, DOSSIER_DONNEES))
    valeurs = {
        "ADRESSE": lire_valeur(reglages, "envoi.adresse"), "FEUILLE": adresse or "aucune, les cours viennent de Yahoo Finance",
        "VERSION": f"v{VERSION}", "COMMIT": commit, "EMPREINTE": empreinte, "DEPOT": depot(),
    }
    ecrire_texte(dossier / "consigne.md", remplir_la_consigne(modele_de_consigne(DOSSIER_PROJET, "newsletter-chatgpt"), valeurs))
    prevu = horaire(reglages)
    print("À ranger dans la bibliothèque, dossier « Mon PEA au quotidien », à la place des anciens s'il y en a :")
    print(f"  {dossier / 'mon-pea-programme.zip'} (le programme, version {VERSION})")
    print(f"  {dossier / 'mon-pea-donnees.json'} (les réglages, le portefeuille et la mémoire)")
    print(f"Rouvre ensuite le second dans la bibliothèque : « sauvegarde_du » doit valoir {jour.isoformat()}.")
    print("Tâche planifiée « Mon PEA au quotidien », hors de tout projet :")
    print(f"  horaire : {prevu['depart']}, heure de Paris (en cron : {prevu['cron']}). La newsletter arrive {prevu['en_clair']}.")
    print(f"  consigne : {dossier / 'consigne.md'}, à recopier en entier")


def commande_installer(options):
    """Avec Claude : tout ce que la base du tableau de bord doit contenir, et la consigne de la tâche planifiée.

    Sert à l'installation, puis à chaque nouvelle version installée dans une conversation (--mise-a-jour).
    """
    if options.avec == "chatgpt":
        installer_avec_chatgpt(options)
        return
    feuille = re.search(r"(?:/d/)?([\w-]{25,})", options.feuille)
    if not options.page.startswith("https://") or not options.slug or feuille is None:
        raise ErreurClaire("Il faut l'adresse de la page (https://…), son identifiant, et l'adresse de la feuille Google Sheets ou son identifiant.")
    chemin = DOSSIER_DONNEES / "reglages.json"
    reglages = lire_si_possible(chemin, {})
    ecrire_valeur(reglages, "liens.tableau_de_bord", options.page.split("#")[0])
    ecrire_valeur(reglages, "liens.feuille_de_cours", f"https://docs.google.com/spreadsheets/d/{feuille.group(1)}/edit")
    ecrire_valeur(reglages, "envoi.mode", "mail_perso")  # Claude envoie avec Gmail
    ecrire_valeur(reglages, "installation.assistant", "claude")
    ecrire_json(chemin, reglages)
    reglages, _, _ = charger_tout()

    dossier = SORTIE / "installation"
    shutil.rmtree(dossier, ignore_errors=True)
    code = document_du_code(DOSSIER_PROJET, VERSION, commit_du_dossier(DOSSIER_PROJET))
    ecrire_json(dossier / "code.json", code)
    prevu = horaire(reglages)
    ecrire_json(dossier / "etat.json", etat_de_l_installation(options, code, prevu["cron"]))
    documents = [("systeme/code", dossier / "code.json"), ("systeme/etat", dossier / "etat.json")]
    if not options.mise_a_jour:
        for nom, fichier in (("reglages/actuels", "reglages.json"), ("portefeuille/actuel", PORTEFEUILLE), ("echeances/actuelles", "echeances.json")):
            if (DOSSIER_DONNEES / fichier).exists():
                documents.append((nom, DOSSIER_DONNEES / fichier))
    ecritures = []
    for nom, fichier in documents:
        ecritures.append({"op": "set", "path": nom, "file_path": str(fichier)})
    print("À enregistrer dans la base du tableau de bord, à partir des fichiers (ajoute ifVersion à un document qui existe déjà) :")
    print(json.dumps(ecritures, ensure_ascii=False))

    valeurs = {
        "ADRESSE": lire_valeur(reglages, "envoi.adresse"), "PAGE": options.page.split("#")[0], "SLUG": options.slug, "FEUILLE": feuille.group(1),
        "VERSION": f"v{VERSION}", "COMMIT": code["commit"], "EMPREINTE": code["sha256"], "DEPOT": depot(),
    }
    ecrire_texte(dossier / "consigne.md", remplir_la_consigne(modele_de_consigne(DOSSIER_PROJET), valeurs))
    print("Tâche planifiée « Mon PEA au quotidien » :")
    print(f"  horaire : CRON_TZ={prevu['fuseau']} {prevu['cron']}")
    print(f"  consigne : {dossier / 'consigne.md'}")
    if a_un_pea(reglages) and lire_valeur(reglages, "alertes.actives") and lire_valeur(reglages, "alertes.moteur") == "ia":
        ecrire_texte(dossier / "consigne-alertes.md", remplir_la_consigne(modele_de_consigne(DOSSIER_PROJET, "alerte-claude"), valeurs))
        heures = []
        for heure in module_alertes.HEURES_DE_PASSAGE[lire_valeur(reglages, "alertes.passages")]:
            heures.append(str(heure))
        print("Tâche planifiée « Mon PEA au quotidien, alertes » :")
        print(f"  horaire : CRON_TZ={prevu['fuseau']} 5 {','.join(heures)} * * 1-5")
        print(f"  consigne : {dossier / 'consigne-alertes.md'}")
    if not options.tache:
        print("Une fois la tâche créée, complète « systeme/etat » : tache (son identifiant) et newsletter_active à true.")


def etat_de_l_installation(options, code, cron):
    """Le document « systeme/etat » : ce que la page doit savoir de l'installation."""
    ancien = lire_si_possible(DOSSIER_DONNEES / "systeme.json", {})
    jour = moment_present().date().isoformat()
    etat = {
        "newsletter_active": bool(options.tache), "version": code["version"], "commit": code["commit"], "empreinte": code["sha256"],
        "installe_le": ancien.get("installe_le") or jour, "mis_a_jour_le": "", "cron": cron, "slug": options.slug, "tache": options.tache,
        "tache_alertes": ancien.get("tache_alertes", ""),
    }
    if options.mise_a_jour:
        etat["mis_a_jour_le"] = jour
    return etat


# ------------------------------------------------------------- le mode GitHub

# Ce que « passage » peut décider, et les commandes que « faire » lance alors.
A_FAIRE = {
    "test": [["test", "--envoyer"]],
    "premiere": [["test", "--envoyer"], ["quotidien", "--envoyer", "--forcer"]],
    "newsletter": [["quotidien", "--envoyer", "--forcer"]],
    "du-jour": [["quotidien", "--envoyer"]],
    "rien-na-change": [["rien-na-change"]],
    "alertes": [["alertes", "--envoyer"]],
}
# Ce que la personne lit en haut de la page de l'exécution, sur GitHub.
RESULTATS = {
    "test": "Le mail de test est parti. Rien reçu ? Regarde dans les spams.",
    "premiere": "Le mail de test est parti, suivi de ta première newsletter. Rien reçu ? Regarde dans les spams.",
    "newsletter": "Ta newsletter est partie.",
    "du-jour": "Ta newsletter est partie.",
    "rien-na-change": "C'est noté : rien n'a changé dans ton PEA.",
    "alertes": "Les cours sont vérifiés.",
}


def commande_passage(options):
    """Dit ce qu'il y a à faire à ce passage. N'envoie rien, et n'a besoin d'aucune bibliothèque à installer."""
    faire, pourquoi = que_faire(options)
    print(pourquoi)
    ecrire_pour_github("GITHUB_OUTPUT", f"faire={faire}")
    if not faire:
        ecrire_pour_github("GITHUB_STEP_SUMMARY", pourquoi)


def ecrire_pour_github(variable, ligne):
    """Ajoute une ligne à un des fichiers que GitHub relit : le résumé de l'exécution, ou les résultats d'une étape."""
    chemin = os.environ.get(variable, "")
    if chemin:
        with open(chemin, "a", encoding="utf-8") as fichier:
            fichier.write(ligne + "\n")


def que_faire(options):
    """(ce qu'il faut faire, pourquoi). Rien à faire : un texte vide.

    Un passage automatique ne signale une erreur que si la personne peut la corriger : GitHub lui
    écrit à chaque échec, et il y a dix-huit passages par jour.
    """
    evenement = os.environ.get("GITHUB_EVENT_NAME", "workflow_dispatch")
    automatique = evenement == "schedule"
    privee = copie_privee()
    if privee == "non" and not automatique:
        raise ErreurClaire(
            "Cette copie est publique : tout le monde verrait ton portefeuille. Passe-la en privé dans Settings, "
            "tout en bas de la page, « Change visibility »."
        )
    if privee == "inconnu" and not automatique:
        raise ErreurClaire("GitHub ne répond pas : impossible de vérifier que ta copie est privée. Réessaie dans quelques minutes.")
    if privee != "oui":
        return "", "Cette copie est publique, ou GitHub ne répond pas : le programme ne fait rien."
    if options.pour == "mise-a-jour":
        return options.pour, "Cette copie est privée."
    if not (DOSSIER_DONNEES / "reglages.json").exists():
        if automatique:
            return "", "Pas encore de réglages dans cette copie : rien à faire."
        raise ErreurClaire(f"Il n'y a pas encore de réglages dans ta copie. Range-les d'abord : {PAGE_D_ESSAI}#sans-ia t'explique comment.")
    if options.pour == "operation" or options.demande == "rien-na-change":
        return options.demande or options.pour, "Demandé à la main."
    moment = moment_present()
    try:
        reglages = charger_les_reglages()
    except ErreurClaire as erreur:
        if automatique and moment.hour != 7:  # une fois par jour suffit pour le rappeler
            return "", f"Rien ne part tant que ce n'est pas corrigé. {erreur}"
        raise
    if options.pour == "alertes":
        raison = raison_de_ne_pas_surveiller(reglages, moment, options.horaire)
        if raison is not None:
            return "", raison
        return "alertes", "Les cours vont être vérifiés."
    journal = module_journal.lire_journal(DOSSIER_DONNEES / "journal.json")
    if evenement == "push":
        if journal["envois"]:
            return "test", "Tes réglages ont changé : un mail de test part."
        return "premiere", "Tes réglages sont là : un mail de test part, suivi de ta première newsletter."
    if not automatique:
        return options.demande or "test", "Demandé à la main."
    raison = raison_de_silence(reglages, journal, moment.date())
    if raison is not None:
        return "", f"Rien à envoyer : {raison}."
    if not c_est_l_heure(reglages, moment, options.horaire):
        return "", f"Ce n'est pas le moment : elle arrive {horaire(reglages)['en_clair']}."
    return "du-jour", "C'est l'heure."


def commande_faire(options):
    """Fait ce que « passage » a décidé, puis range le journal : sans lui, la même newsletter repartirait."""
    verifier_le_droit_d_ecrire()
    for arguments in A_FAIRE[options.quoi]:
        choix = lire_options(arguments)
        choix.action(choix)
    garder(f"Journal du {moment_present().date().isoformat()}")
    ecrire_pour_github("GITHUB_STEP_SUMMARY", RESULTATS[options.quoi])


def commande_garder(options):
    """Range dans la copie privée ce qui vient de changer."""
    if garder(options.message):
        print("Enregistré dans ta copie.")


def commande_mettre_a_jour(options):
    """Mode GitHub : le programme de cette copie est remplacé. Les données et les automatisations ne bougent pas."""
    avant, apres, a_recopier = remplacer_le_programme(Path(options.dossier).resolve(), DOSSIER_PROJET)
    if apres == avant:
        print(f"Tu as déjà la dernière version, la {avant}.")
        return
    print(f"La version {apres} est installée, à la place de la {avant}. Tes réglages, ton portefeuille et ton journal n'ont pas bougé.")
    if a_recopier:
        print("Une chose à faire à la main, car GitHub interdit à un robot de toucher aux automatisations : recopier depuis le projet, "
              f"dans .github/workflows, {enumerer(a_recopier)}. Garde ta ligne « cron » si tu as choisi ton heure.")


# ------------------------------------------------------- ligne de commande

def ajouter_options_d_edition(commande):
    """Pour essayer une édition un jour où elle n'est pas prévue."""
    commande.add_argument("--forcer", action="store_true")
    commande.add_argument("--edition", choices=["quotidienne", "bilan"])


def lire_options(arguments):
    """Décrit les commandes et leurs options."""
    lecteur = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    commandes = lecteur.add_subparsers(dest="commande", required=True, metavar="COMMANDE")

    importation = commandes.add_parser("importer")
    importation.add_argument("fichiers", nargs="+")
    importation.set_defaults(action=commande_importer)
    commandes.add_parser("feuille").set_defaults(action=commande_feuille)
    commandes.add_parser("verifier").set_defaults(action=commande_verifier)
    commandes.add_parser("horaire").set_defaults(action=commande_horaire)
    lire = commandes.add_parser("lire-portefeuille")
    lire.add_argument("fichier")
    lire.add_argument("--reponse", action="append", default=[], metavar="QUESTION=CHOIX")
    lire.set_defaults(action=commande_lire_portefeuille)
    ranger = commandes.add_parser("enregistrer-portefeuille")
    ranger.add_argument("--reponse", action="append", default=[], metavar="QUESTION=CHOIX")
    ranger.add_argument("--en-attente", action="store_true")
    ranger.add_argument("--sans-suivi", action="store_true")
    ranger.set_defaults(action=commande_enregistrer_portefeuille)
    confirmation = commandes.add_parser("rien-na-change")
    confirmation.add_argument("--le", default="", metavar="AAAA-MM-JJ")
    confirmation.set_defaults(action=commande_rien_na_change)
    operation = commandes.add_parser("operation")
    operation.add_argument("genre", choices=list(CHAMPS))
    operation.add_argument("nom", nargs="?", default="")
    for champ in ("quantite", "prix", "montant", "facteur", "frais", "code", "date"):
        operation.add_argument("--" + champ, default="")
    operation.add_argument("--premier", action="store_true", help="ce versement est celui qui ouvre le PEA")
    operation.add_argument("--confirme", action="store_true")
    operation.set_defaults(action=commande_operation)
    prix = commandes.add_parser("prix")
    prix.add_argument("nom")
    prix.add_argument("prix")
    prix.add_argument("--date", default="", metavar="AAAA-MM-JJ")
    prix.add_argument("--source", default="")
    prix.add_argument("--confirme", action="store_true")
    prix.set_defaults(action=commande_prix)
    commandes.add_parser("versions").set_defaults(action=commande_versions)
    retour = commandes.add_parser("revenir")
    retour.add_argument("numero", nargs="?", type=int, default=1)
    retour.set_defaults(action=commande_revenir)
    commandes.add_parser("sauvegarder").set_defaults(action=commande_sauvegarder)
    commandes.add_parser("valeurs").set_defaults(action=commande_valeurs)
    preparation = commandes.add_parser("preparer")
    preparation.add_argument("--cours")
    ajouter_options_d_edition(preparation)
    preparation.set_defaults(action=commande_preparer)
    echeances = commandes.add_parser("echeances")
    echeances.add_argument("--contenu", default=str(SORTIE / "echeances.json"))
    echeances.set_defaults(action=commande_echeances)
    composition = commandes.add_parser("composer")
    composition.add_argument("--contenu", default=str(SORTIE / "contenu.json"))
    composition.set_defaults(action=commande_composer)
    for nom, action in (("alertes", commande_alertes), ("quotidien", commande_quotidien)):
        commande = commandes.add_parser(nom)
        commande.add_argument("--cours")
        commande.add_argument("--envoyer", action="store_true")
        if nom == "alertes":
            commande.add_argument("--horaire", default="")
        else:
            ajouter_options_d_edition(commande)
        commande.set_defaults(action=action)
    for nom, action in (("rappel", commande_rappel), ("test", commande_test)):
        commande = commandes.add_parser(nom)
        commande.add_argument("--envoyer", action="store_true")
        commande.set_defaults(action=action)
    envoi = commandes.add_parser("envoyer")
    envoi.add_argument("nom", choices=MAILS)
    envoi.set_defaults(action=commande_envoyer)
    note = commandes.add_parser("noter")
    note.add_argument("nom", choices=MAILS + ["message"])
    note.add_argument("identifiant", nargs="?", default="")
    note.set_defaults(action=commande_noter)
    commandes.add_parser("messages").set_defaults(action=commande_messages)
    installation = commandes.add_parser("installer")
    installation.add_argument("--avec", choices=["claude", "chatgpt"], default="claude")
    installation.add_argument("--page", default="", help="avec Claude : l'adresse du tableau de bord")
    installation.add_argument("--slug", default="", help="avec Claude : son identifiant, pour lire et écrire dans sa base")
    installation.add_argument("--feuille", default="", help="l'adresse ou l'identifiant de la feuille de cours")
    installation.add_argument("--tache", default="", help="l'identifiant de la tâche planifiée, si elle existe déjà")
    installation.add_argument("--mise-a-jour", action="store_true", help="une nouvelle version : les données de la personne ne sont pas réécrites")
    installation.set_defaults(action=commande_installer)
    passage = commandes.add_parser("passage")
    passage.add_argument("--pour", choices=["newsletter", "alertes", "operation", "mise-a-jour"], default="newsletter")
    passage.add_argument("--demande", choices=["", "test", "newsletter", "rien-na-change"], default="")
    passage.add_argument("--horaire", default="")
    passage.set_defaults(action=commande_passage)
    travail = commandes.add_parser("faire")
    travail.add_argument("quoi", choices=list(A_FAIRE))
    travail.set_defaults(action=commande_faire)
    rangement = commandes.add_parser("garder")
    rangement.add_argument("message")
    rangement.set_defaults(action=commande_garder)
    copie = commandes.add_parser("mettre-a-jour")
    copie.add_argument("dossier", help="un dossier qui contient la nouvelle version")
    copie.set_defaults(action=commande_mettre_a_jour)
    return lecteur.parse_args(arguments)


def main(arguments=None):
    """Lance la commande demandée. Renvoie 0 si tout va bien, 1 sinon."""
    options = lire_options(arguments)
    try:
        options.action(options)
    except ErreurClaire as erreur:
        print(f"Arrêt : {erreur}", file=sys.stderr)
        if os.environ.get("GITHUB_ACTIONS") == "true":  # GitHub l'affiche alors en haut de la page de l'exécution
            print("::error title=Ce qu'il faut corriger::" + str(erreur).replace("%", "%25").replace("\n", "%0A"), file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
