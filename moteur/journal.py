"""La mémoire de la newsletter : ce qui a été envoyé, les alertes, les relevés du PEA.

Le journal évite de répéter une actualité ou une mini-leçon, d'envoyer deux fois le
même mail et de rappeler trop souvent la mise à jour du portefeuille.
"""

from datetime import timedelta

from moteur.outils import DOSSIER_PROJET, lire_date, lire_json

CHEMIN_JOURNAL = DOSSIER_PROJET / "mes-donnees" / "journal.json"
ENVOIS_MAX = 60
ALERTES_MAX = 200
RELEVES_MAX = 400
LECONS_MAX = 150
MESSAGES_GARDES = 60
NOTES_GARDEES = 200

JOURS_PAR_FREQUENCE = {"semaine": 7, "quinzaine": 14, "mois": 30, "trimestre": 91}


def journal_vide():
    """Le journal d'une installation toute neuve."""
    return {
        "envois": [], "alertes": [], "releves": [], "rappels": [], "lecons": [], "annonces": [],
        "messages": [], "notes": [], "fichier": None, "confirme_le": "", "version_prete": "",
    }


def lire_journal(chemin=CHEMIN_JOURNAL):
    """Lit le journal, ou en crée un vide."""
    journal = journal_vide()
    try:
        enregistre = lire_json(chemin)
    except FileNotFoundError:
        return journal
    for rubrique in ("envois", "alertes", "releves", "rappels", "lecons", "annonces", "messages", "notes"):
        if isinstance(enregistre.get(rubrique), list):
            journal[rubrique] = enregistre[rubrique]
    if isinstance(enregistre.get("fichier"), dict):
        journal["fichier"] = enregistre["fichier"]
    journal["confirme_le"] = str(enregistre.get("confirme_le") or "")
    journal["version_prete"] = str(enregistre.get("version_prete") or "")
    return journal


def alleger(journal):
    """Garde les entrées récentes pour que le journal ne grossisse pas sans fin."""
    journal["envois"] = journal["envois"][-ENVOIS_MAX:]
    journal["alertes"] = journal["alertes"][-ALERTES_MAX:]
    journal["releves"] = journal["releves"][-RELEVES_MAX:]
    journal["lecons"] = journal["lecons"][-LECONS_MAX:]
    journal["rappels"] = journal["rappels"][-12:]
    journal["annonces"] = journal["annonces"][-12:]
    journal["messages"] = journal["messages"][-MESSAGES_GARDES:]
    journal["notes"] = journal["notes"][-NOTES_GARDEES:]
    return journal


def noter_les_notes(journal, identifiants, jour):
    """Se souvient de ce qui a été dit une fois (« prix atteint », « achat régulier »…) pour ne pas le répéter."""
    for identifiant in identifiants:
        journal["notes"].append({"id": identifiant, "date": jour.isoformat()})


def deja_note(journal, identifiant, depuis=None):
    """Vrai si cette chose a déjà été dite, depuis ce jour s'il est donné."""
    for note in journal["notes"]:
        if note["id"] == identifiant and (depuis is None or note["date"] >= depuis.isoformat()):
            return True
    return False


def noter_envoi(journal, jour, edition, objet, actualites, lecon=""):
    """Note une newsletter envoyée, ses actualités et sa mini-leçon."""
    titres = []
    for actualite in actualites:
        titres.append({"titre": actualite["titre"], "url": actualite["source_url"]})
    journal["envois"].append({"date": jour.isoformat(), "edition": edition, "objet": objet, "actualites": titres})
    if lecon:
        journal["lecons"].append({"date": jour.isoformat(), "titre": lecon})


def noter_releve(journal, releve):
    """Note le relevé du jour. S'il y en a déjà un pour cette date, il est remplacé."""
    for numero, entree in enumerate(journal["releves"]):
        if entree["date"] == releve["date"]:
            journal["releves"][numero] = releve
            return
    journal["releves"].append(releve)


def noter_alerte(journal, alerte, moment):
    """Note une alerte envoyée."""
    journal["alertes"].append({
        "date": moment.date().isoformat(),
        "heure": moment.strftime("%H:%M"),
        "nom": alerte["nom"],
        "code": alerte["code"],
        "variation": round(alerte["variation"], 2),
    })


def deja_alerte(journal, code, jour):
    """Vrai si cette valeur a déjà déclenché un mail aujourd'hui."""
    for entree in journal["alertes"]:
        if entree["code"] == code and entree["date"] == jour.isoformat():
            return True
    return False


def actualites_recentes(journal, jour, nombre_de_jours=14):
    """Les actualités déjà données ces derniers jours."""
    limite = jour - timedelta(days=nombre_de_jours)
    recentes = []
    for envoi in journal["envois"]:
        date_envoi = lire_date(envoi["date"])
        if date_envoi is None or date_envoi < limite:
            continue
        for actualite in envoi.get("actualites", []):
            recentes.append({
                "date": envoi["date"], "titre": actualite["titre"], "url": actualite["url"],
            })
    return recentes


def alertes_depuis(journal, jour):
    """Les alertes parties depuis ce jour inclus."""
    resultat = []
    for entree in journal["alertes"]:
        date_alerte = lire_date(entree["date"])
        if date_alerte is not None and date_alerte >= jour:
            resultat.append(entree)
    return resultat


def date_du_dernier_envoi(journal, jour):
    """La date de la newsletter précédente, ou None."""
    dernier = None
    for envoi in journal["envois"]:
        date_envoi = lire_date(envoi["date"])
        if date_envoi is not None and date_envoi < jour:
            dernier = date_envoi
    return dernier


def rappel_a_faire(journal, frequence, date_maj, jour):
    """Dit s'il faut rappeler de mettre le portefeuille à jour.

    On rappelle quand le portefeuille est plus vieux que la fréquence choisie, et
    pas plus d'une fois par semaine tant que la personne ne l'a pas fait.
    """
    if frequence not in JOURS_PAR_FREQUENCE:
        return False
    if date_maj is None:
        return False
    if (jour - date_maj).days < JOURS_PAR_FREQUENCE[frequence]:
        return False
    dernier = date_du_dernier_rappel(journal)
    return dernier is None or dernier <= date_maj or (jour - dernier).days >= 7


def date_du_dernier_rappel(journal):
    """Le jour du dernier rappel envoyé, ou None."""
    dernier = None
    for entree in journal["rappels"]:
        date_rappel = lire_date(entree["date"])
        if date_rappel is not None and (dernier is None or date_rappel > dernier):
            dernier = date_rappel
    return dernier


def explication_a_donner(journal, frequence, jour):
    """Sans assez d'informations sur le PEA, la newsletter dit pourquoi elle n'en parle pas.

    Une première fois tout de suite, puis au rythme choisi pour les mises à jour. Jamais
    plus d'une fois si la personne ne veut pas de rappel.
    """
    dernier = date_du_dernier_rappel(journal)
    if dernier is None:
        return True
    if frequence not in JOURS_PAR_FREQUENCE:
        return False
    return (jour - dernier).days >= JOURS_PAR_FREQUENCE[frequence]


def deja_annoncee(journal, date_annonce):
    """Vrai si une newsletter a déjà dit « c'est noté » pour cette mise à jour."""
    for entree in journal["annonces"]:
        if entree["maj"] == date_annonce:
            return True
    return False


def noter_message(journal, jour, identifiant):
    """Note qu'un message de la personne a été traité : il ne le sera pas une deuxième fois."""
    if identifiant not in messages_traites(journal):
        journal["messages"].append({"date": jour.isoformat(), "id": identifiant})


def messages_traites(journal):
    """Les identifiants des messages déjà traités."""
    identifiants = []
    for message in journal["messages"]:
        identifiants.append(message["id"])
    return identifiants


def noter_annonce(journal, jour, date_annonce):
    """Note que la newsletter a confirmé une mise à jour du portefeuille."""
    journal["annonces"].append({"date": jour.isoformat(), "maj": date_annonce})


def jour_du_fichier(journal, empreinte, jour):
    """Mode GitHub : le jour où ce fichier de portefeuille a été vu pour la première fois.

    Un fichier déposé sur GitHub ne porte pas de date fiable. On reconnaît donc un
    nouveau fichier à son contenu.
    """
    connu = journal.get("fichier")
    if connu is not None and connu.get("empreinte") == empreinte:
        return connu["date"]
    return jour.isoformat()


def noter_rappel(journal, jour):
    """Note qu'un rappel est parti."""
    journal["rappels"].append({"date": jour.isoformat()})


def page_du_jour(journal, jour):
    """Tout ce que le journal sait d'une journée, en un petit document.

    Le tableau de bord garde un document par jour : il reste léger, et l'IA n'a
    qu'une petite page à enregistrer après chaque envoi.
    """
    page = {"date": jour.isoformat(), "edition": "", "objet": "", "actualites": [], "lecon": "",
            "releve": None, "alertes": [], "rappel": False, "annonce": "", "messages": [], "notes": [], "astuces_vues": [],
            "version_prete": journal["version_prete"]}
    for envoi in journal["envois"]:
        if envoi["date"] == page["date"]:
            page["edition"] = envoi.get("edition", "quotidienne")
            page["objet"] = envoi["objet"]
            page["actualites"] = envoi["actualites"]
    for lecon in journal["lecons"]:
        if lecon["date"] == page["date"]:
            page["lecon"] = lecon["titre"]
    for releve in journal["releves"]:
        if releve["date"] == page["date"]:
            page["releve"] = releve
    for alerte in journal["alertes"]:
        if alerte["date"] == page["date"]:
            page["alertes"].append(alerte)
    for rappel in journal["rappels"]:
        if rappel["date"] == page["date"]:
            page["rappel"] = True
    for annonce in journal["annonces"]:
        if annonce["date"] == page["date"]:
            page["annonce"] = annonce["maj"]
    for message in journal["messages"]:
        if message["date"] == page["date"]:
            page["messages"].append(message["id"])
    for note in journal["notes"]:
        if note["date"] == page["date"]:
            page["notes"].append(note["id"])
        if note["id"].startswith("astuce:"):  # recopiées de page en page : la première date d'il y a longtemps
            page["astuces_vues"].append(note["id"])
    return page


def journal_depuis_pages(pages):
    """Reconstruit le journal à partir des pages gardées par le tableau de bord."""
    journal = journal_vide()
    pages = sorted(pages, key=date_de_la_page)
    for page in pages:
        jour = page.get("date", "")
        if lire_date(jour) is None:
            continue
        if page.get("objet"):
            journal["envois"].append({
                "date": jour, "edition": page.get("edition") or "quotidienne", "objet": page["objet"],
                "actualites": page.get("actualites") or [],
            })
        if page.get("lecon"):
            journal["lecons"].append({"date": jour, "titre": page["lecon"]})
        if isinstance(page.get("releve"), dict):
            journal["releves"].append(page["releve"])
        for alerte in page.get("alertes") or []:
            journal["alertes"].append(alerte)
        if page.get("rappel"):
            journal["rappels"].append({"date": jour})
        if page.get("annonce"):
            journal["annonces"].append({"date": jour, "maj": page["annonce"]})
        for identifiant in page.get("messages") or []:
            journal["messages"].append({"date": jour, "id": identifiant})
        for identifiant in page.get("notes") or []:
            journal["notes"].append({"date": jour, "id": identifiant})
        if page.get("version_prete"):
            journal["version_prete"] = str(page["version_prete"])
        for identifiant in page.get("astuces_vues") or []:
            if not deja_note(journal, identifiant):
                journal["notes"].append({"date": "", "id": identifiant})
    return alleger(journal)


def date_de_la_page(page):
    """Pour ranger les pages dans l'ordre."""
    return str(page.get("date", ""))
