"""Le petit message en fin de newsletter : mettre le PEA à jour, répondre à une question, ou dire ce qui manque.

Ses boutons mènent là où la personne peut agir : son tableau de bord, un mail déjà
écrit qu'elle s'envoie et que son IA lira avant l'édition suivante, ou GitHub.
"""

import os
import re
from datetime import timedelta
from urllib.parse import quote

from moteur.journal import date_du_dernier_envoi, deja_annoncee, explication_a_donner, rappel_a_faire
from moteur.outils import date_courte, lire_date
from moteur.portefeuille import ce_qui_manque, date_de_maj, date_de_verification, niveau_de_suivi
from moteur.reglages import a_un_pea, lire_valeur, titre_newsletter

JOURS_DE_REPONSES = 10  # une réponse plus vieille ne correspond plus à rien
JOURS_D_ATTENTE = 7  # au-delà, une question sans réponse n'est plus reposée chaque matin
CHANGEMENTS_MAX = 5
MONTANT = re.compile("[\u2212+]?\\d[\\d\u00a0]*(,\\d+)?\u00a0€")


def cacher_les_montants(textes, reglages):
    """Si la personne masque ses montants dans la newsletter, les questions et les manques les masquent aussi."""
    if lire_valeur(reglages, "rubriques.montants", True):
        return list(textes)
    caches = []
    for texte in textes:
        caches.append(MONTANT.sub("…", texte))
    return caches


def mail_a_soi_meme(adresse, objet, corps):
    """Un lien qui ouvre un mail déjà rempli."""
    return f"mailto:{quote(adresse, safe='@')}?subject={quote(objet, safe='')}&body={quote(corps, safe='')}"


def liens_du_rappel(reglages, jour):
    """Où mènent les deux boutons. « mode » dit laquelle des façons est utilisée."""
    tableau = lire_valeur(reglages, "liens.tableau_de_bord", "").split("#")[0]
    if tableau:
        # Le jour est dans l'adresse : rouvrir un vieux mail ne confirme jamais une date plus récente.
        return {
            "mode": "tableau", "rien": f"{tableau}#rien-au-{jour.isoformat()}", "maj": f"{tableau}#portefeuille", "achat": f"{tableau}#achat",
        }
    depot = os.environ.get("GITHUB_REPOSITORY", "")
    if depot:
        base = os.environ.get("GITHUB_SERVER_URL", "https://github.com") + "/" + depot
        branche = os.environ.get("GITHUB_REF_NAME", "main")
        return {
            "mode": "github", "rien": f"{base}/actions/workflows/newsletter.yml", "maj": f"{base}/upload/{branche}/mes-donnees",
            "achat": f"{base}/actions/workflows/operation.yml",
        }
    adresse = lire_valeur(reglages, "envoi.adresse", "")
    if boite_relue(reglages) and adresse:
        quand = date_courte(jour)
        rien = mail_a_soi_meme(adresse, "Mon PEA : rien n'a changé", f"Rien n'a changé dans mon PEA au {quand}.")
        mode = "mail"
        corps = "Ce qui a changé dans mon PEA (exemple : acheté 5 Air Liquide à 172 €, vendu toutes les Stellantis) :\n\n"
        if lire_valeur(reglages, "installation.pieces_jointes"):
            mode = "mail_avec_pieces"
            corps = "Mon PEA à jour est en pièce jointe, ou voici ce qui a changé (exemple : acheté 5 Air Liquide à 172 €) :\n\n"
        achat = mail_a_soi_meme(adresse, "Mon PEA : un achat", "J'ai acheté … titres de … à … € chacun.")
        return {"mode": mode, "rien": rien, "maj": mail_a_soi_meme(adresse, "Mon PEA : mise à jour", corps), "achat": achat}
    return {"mode": "ia", "rien": "", "maj": "", "achat": ""}


def boite_relue(reglages):
    """Vrai si l'IA lit les réponses de la personne : la boîte où elle lit la newsletter est reliée, et ce n'est pas GitHub qui écrit."""
    if os.environ.get("GITHUB_REPOSITORY") or lire_valeur(reglages, "installation.autre_boite"):
        return False
    return lire_valeur(reglages, "envoi.mode") == "mail_perso"


def recherche_des_reponses(reglages, journal, jour):
    """La recherche à faire dans la boîte mail de la personne, pour trouver ses réponses. None si elle n'est pas reliée.

    « in:sent » ne trouve que ce qu'elle a envoyé elle-même : un inconnu ne peut pas
    glisser une consigne en imitant son adresse. « in:anywhere » ajoute la corbeille : beaucoup de gens
    jettent la newsletter une fois lue, et leur réponse part avec elle. On remonte à la veille du
    dernier envoi, car Gmail compte les jours à l'heure de la Californie : une réponse envoyée à 7 h 30,
    juste après la lecture, porterait sinon la date de la veille. Les messages déjà traités sont écartés.
    """
    if not boite_relue(reglages):
        return None
    depuis = date_du_dernier_envoi(journal, jour)
    if depuis is None or (jour - depuis).days > JOURS_DE_REPONSES:
        depuis = jour - timedelta(days=JOURS_DE_REPONSES)
    depuis -= timedelta(days=1)
    adresse = lire_valeur(reglages, "envoi.adresse", "")
    titre = titre_newsletter(reglages).replace('"', " ")
    return f'in:anywhere in:sent to:{adresse} subject:("Mon PEA" OR "{titre}") after:{depuis.strftime("%Y/%m/%d")}'


def objets_a_ignorer(reglages, journal):
    """Les newsletters partent de la boîte de la personne : la recherche les trouve aussi, mais ce ne sont pas des réponses."""
    objets = [f"{titre_newsletter(reglages)} : mail de test"]
    for envoi in journal["envois"][-JOURS_DE_REPONSES:]:
        if envoi.get("objet") and envoi["objet"] not in objets:
            objets.append(envoi["objet"])
    return objets


def message_du_jour(reglages, portefeuille, journal, attente, jour):
    """Le message à afficher aujourd'hui, ou faux s'il n'y a rien à dire."""
    if not a_un_pea(reglages):
        return False
    frequence = lire_valeur(reglages, "pea.frequence_maj")
    verifie_le = date_de_verification(portefeuille)
    message = {
        "genre": "", "jour": "", "manque": cacher_les_montants(ce_qui_manque(portefeuille), reglages), "questions": [],
        "liens": liens_du_rappel(reglages, jour), "ancien": bool(portefeuille["lignes"]),
    }
    if verifie_le is not None:
        message["jour"] = verifie_le.isoformat()

    if attente is not None:
        recu = lire_date(attente.get("le") or "") or jour
        if (jour - recu).days <= JOURS_D_ATTENTE or explication_a_donner(journal, frequence, jour):
            message["genre"] = "questions"
            message["jour"] = recu.isoformat()
            constats = []
            for question in attente["questions"]:
                constats.append(question["constat"])
            message["questions"] = cacher_les_montants(constats, reglages)
            return message
    if niveau_de_suivi(portefeuille) == "aucun":
        vide = bool(portefeuille.get("vide"))
        du_nouveau = vide and c_est_note(portefeuille, journal, date_du_dernier_envoi(journal, jour)) is not None
        if not du_nouveau and not explication_a_donner(journal, frequence, jour):
            return False
        message["genre"] = "incomplet"
        if vide:
            message["genre"] = "vide"
        elif not message["manque"]:
            message["genre"] = "pas_encore"
        return message
    if rappel_a_faire(journal, frequence, verifie_le, jour):
        message["genre"] = "mise_a_jour"
        return message
    return False


def c_est_note(portefeuille, journal, derniere_edition):
    """Ce qui a été enregistré depuis la dernière newsletter : (date à noter au journal, changements).

    La newsletter le répète une fois. C'est la seule façon, pour la personne, de voir
    que son envoi a bien été compris.
    """
    maj = date_de_maj(portefeuille)
    verifie_le = date_de_verification(portefeuille)
    if verifie_le is None or derniere_edition is None or verifie_le < derniere_edition:
        return None
    if deja_annoncee(journal, verifie_le.isoformat()):
        return None
    changements = []
    if maj == verifie_le:
        changements = list(portefeuille.get("changements") or [])
        if len(changements) > CHANGEMENTS_MAX:
            autres = len(changements) - CHANGEMENTS_MAX + 1
            changements = changements[:CHANGEMENTS_MAX - 1] + [f"{autres} autres changements"]
    return {"jour": verifie_le.isoformat(), "confirme": maj != verifie_le, "changements": changements}
