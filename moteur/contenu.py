"""Le contrôle de ce que l'IA a écrit, avant tout envoi.

L'IA rend un fichier JSON avec le texte seul. Ce module refuse une actualité
sans source, trop vieille ou déjà donnée, une citation trop longue, un texte
trop long pour la durée choisie, et tout conseil d'achat ou de vente.
"""

import re
from datetime import timedelta

from moteur.outils import compter_mots, lire_date, simplifier

MOTS_PAR_DUREE = {5: 900, 10: 1800, 15: 2700, 20: 3600}
ACTUALITES_PAR_DUREE = {5: [3, 4], 10: [5, 7], 15: [7, 9], 20: [9, 12]}
AGE_MIN_EN_JOURS = 4  # une nouvelle du vendredi se lit encore le mardi d'un week-end prolongé
AGE_DU_BILAN_EN_JOURS = 8
CITATION_MAX_EN_MOTS = 14
MESSAGES_MAX = 3  # les réponses de l'IA à un message de la personne
CERTITUDES = ["confirmé", "probable", "incertain"]

# Des ordres ou des conseils personnels. « TotalEnergies achète une start-up » reste permis.
QUESTIONS_AU_CONSEILLER = 3
CONSEILS_INTERDITS = [
    r"\b(tu|vous) (dois|devez|devrais|devriez|peux|pouvez|pourrais|pourriez) (acheter|vendre|renforcer|alléger|arbitrer)\b",
    r"\bil (faut|faudrait|est temps d[e'’]?|vaut mieux) ?(acheter|vendre|renforcer|alléger)\b",
    r"\b(c['’]est|voilà) (le|un bon) moment (d['’]acheter|de vendre|pour acheter|pour vendre|de renforcer)\b",
    r"\b(achète|achetez|vends|vendez|renforce|renforcez|allège|allégez) (maintenant|vite|tes|ta|ton|vos|votre)\b",
    r"\b(je|nous) (te|vous) (conseille|conseillons|recommande|recommandons) (d['’]acheter|de vendre|de renforcer)\b",
    r"\bobjectif de cours\b",
]


# Avec le vouvoiement, un « tu » oublié se voit tout de suite. « Ton » seul est aussi un nom, on le laisse passer.
TUTOIEMENT = r"\b(tu|toi|tes)\b|\bt['’](as|es|en)\b|\bton (pea|portefeuille|etf)\b|\bta (ligne|première|deuxième|troisième|journée)\b"


def age_maximum(jour, derniere, bilan):
    """L'âge accepté pour une actualité : la période depuis la dernière newsletter, entre 4 et 8 jours."""
    if bilan:
        return AGE_DU_BILAN_EN_JOURS
    if derniere is None:
        return AGE_MIN_EN_JOURS
    return min(AGE_DU_BILAN_EN_JOURS, max(AGE_MIN_EN_JOURS, (jour - derniere).days + 1))


def textes_de_l_actualite(actualite):
    """Tous les textes d'une actualité, dans l'ordre de lecture."""
    textes = []
    for champ in ("titre", "fait", "lecture", "pour_ton_pea"):
        if actualite.get(champ):
            textes.append(str(actualite[champ]))
    return textes


def tous_les_textes(contenu):
    """Tous les textes écrits par l'IA."""
    textes = []
    if contenu.get("introduction"):
        textes.append(str(contenu["introduction"]))
    for phrase in contenu.get("essentiel", []):
        textes.append(str(phrase))
    for actualite in contenu.get("actualites", []):
        for texte in textes_de_l_actualite(actualite):
            textes.append(texte)
    for phrase in contenu.get("a_surveiller", []):
        textes.append(str(phrase))
    for rendez_vous in contenu.get("agenda", []):
        textes.append(str(rendez_vous.get("quoi", "")))
    lecon = contenu.get("mini_lecon")
    if isinstance(lecon, dict):
        textes.append(str(lecon.get("titre", "")))
        textes.append(str(lecon.get("texte", "")))
    for phrase in (contenu.get("messages") or []) + (contenu.get("questions_conseiller") or []):
        textes.append(str(phrase))
    return textes


def nombre_de_mots(contenu):
    """Longueur totale du texte de l'IA."""
    total = 0
    for texte in tous_les_textes(contenu):
        total += compter_mots(texte)
    return total


def adresse_correcte(adresse):
    """Un lien de source doit être une vraie adresse https."""
    return isinstance(adresse, str) and re.match(r"^https://[^\s/]+\.[^\s/]+(/\S*)?$", adresse) is not None


def source_evitee(actualite, evitees):
    """Le nom de la source refusée par la personne, ou None. Compare le nom et l'adresse."""
    nom = simplifier(actualite.get("source_nom", ""))
    morceaux = str(actualite.get("source_url", "")).split("/")
    domaine = ""
    if len(morceaux) > 2:
        domaine = simplifier(morceaux[2]).replace(" ", "")
    for evitee in evitees:
        simple = simplifier(evitee)
        if len(simple) >= 2 and (simple in nom or simple.replace(" ", "") in domaine):
            return evitee
    return None


def verifier_actualite(numero, actualite, jour, avec_pea, age_max=AGE_MIN_EN_JOURS, evitees=()):
    """Contrôle une actualité. Renvoie la liste des problèmes."""
    problemes = []
    nom = f"actualité {numero}"
    for champ in ("titre", "fait", "source_nom", "source_url", "date"):
        if not actualite.get(champ):
            problemes.append(f"{nom} : il manque « {champ} ».")
    if actualite.get("source_url") and not adresse_correcte(actualite["source_url"]):
        problemes.append(f"{nom} : le lien de la source doit commencer par https://.")

    date_actualite = lire_date(actualite.get("date", ""))
    if actualite.get("date") and date_actualite is None:
        problemes.append(f"{nom} : la date s'écrit AAAA-MM-JJ.")
    if date_actualite is not None:
        if date_actualite > jour:
            problemes.append(f"{nom} : la date est dans le futur ({actualite['date']}).")
        if date_actualite < jour - timedelta(days=age_max):
            problemes.append(f"{nom} : l'article date du {actualite['date']}, c'est trop vieux.")

    refusee = source_evitee(actualite, evitees)
    if refusee is not None:
        problemes.append(f"{nom} : la personne ne veut pas de la source « {refusee} ».")

    certitude = actualite.get("certitude")
    if certitude and certitude not in CERTITUDES:
        problemes.append(f"{nom} : « certitude » vaut confirmé, probable ou incertain.")
    if actualite.get("pour_ton_pea") and not avec_pea:
        problemes.append(f"{nom} : « pour_ton_pea » n'a de sens qu'avec un PEA suivi, retire-le.")
    return problemes


def verifier_citations(texte):
    """Une citation reste courte : au-delà, il faut reformuler."""
    problemes = []
    for citation in re.findall(r"[«“\"]([^»”\"]+)[»”\"]", texte):
        if compter_mots(citation) > CITATION_MAX_EN_MOTS:
            debut = " ".join(citation.split()[:6])
            problemes.append(f"citation trop longue (« {debut}… ») : {CITATION_MAX_EN_MOTS} mots au plus, sinon reformule.")
    return problemes


def verifier_conseils(texte):
    """Repère les ordres d'achat ou de vente."""
    problemes = []
    for modele in CONSEILS_INTERDITS:
        trouve = re.search(modele, texte, flags=re.IGNORECASE)
        if trouve:
            problemes.append(f"« {trouve.group(0)} » : pas de conseil d'achat ou de vente, décris le fait et ses effets.")
    return problemes


def verifier_adresse(texte):
    """Avec le vouvoiement, repère un tutoiement oublié (hors des citations)."""
    sans_citation = re.sub(r"[«“\"][^»”\"]*[»”\"]", " ", texte)
    trouve = re.search(TUTOIEMENT, sans_citation, flags=re.IGNORECASE)
    if trouve:
        return [f"« {trouve.group(0)} » : la personne a choisi le vouvoiement."]
    return []


def verifier_contenu(contenu, jour, duree, avec_pea, deja_donnees, regles=None):
    """Contrôle tout le contenu. Une liste vide veut dire que l'envoi est possible.

    « regles » précise le cas du jour : age_max, sources évitées, bilan, vouvoiement.
    """
    if regles is None:
        regles = {}
    bilan = regles.get("bilan", False)
    problemes = []
    actualites = contenu.get("actualites", [])

    if not contenu.get("essentiel"):
        problemes.append("il manque « essentiel » (une à quatre phrases).")
    elif len(contenu["essentiel"]) > 4:
        problemes.append("« essentiel » : quatre phrases au plus.")

    maximum = ACTUALITES_PAR_DUREE[duree][1]
    if len(actualites) > maximum:
        problemes.append(f"{len(actualites)} actualités : {maximum} au plus pour {duree} minutes.")

    titres_vus = []
    adresses_vues = []
    pages_du_jour = {}
    if not bilan:  # le bilan revient exprès sur les nouvelles de la semaine
        for ancienne in deja_donnees:
            adresses_vues.append(ancienne["url"])
            titres_vus.append(simplifier(ancienne["titre"]))
    for numero, actualite in enumerate(actualites, start=1):
        controle = verifier_actualite(
            numero, actualite, jour, avec_pea, regles.get("age_max", AGE_MIN_EN_JOURS), regles.get("evitees", [])
        )
        for probleme in controle:
            problemes.append(probleme)
        deja_vue = (
            actualite.get("source_url") in adresses_vues
            or simplifier(actualite.get("titre", "")) in titres_vus
        )
        if deja_vue and not actualite.get("suite_de"):
            problemes.append(f"actualité {numero} : déjà donnée. Retire-la, ou remplis « suite_de » si elle a évolué.")
        page = actualite.get("source_url")
        if page and page in pages_du_jour:
            problemes.append(f"actualité {numero} : même page que l'actualité {pages_du_jour[page]}. Trouve une autre source, ou réunis les deux.")
        elif page:
            pages_du_jour[page] = numero

    for rendez_vous in contenu.get("agenda", []):
        if not rendez_vous.get("quoi"):
            problemes.append("agenda : chaque rendez-vous a besoin de « quoi ».")
        if not adresse_correcte(rendez_vous.get("source_url")):
            problemes.append(f"agenda : il manque la source de « {rendez_vous.get('quoi', '')} ».")

    for texte in tous_les_textes(contenu):
        for probleme in verifier_citations(texte):
            problemes.append(probleme)
        for probleme in verifier_conseils(texte):
            problemes.append(probleme)
        if regles.get("vous"):
            for probleme in verifier_adresse(texte):
                problemes.append(probleme)

    lecon = contenu.get("mini_lecon")
    if isinstance(lecon, dict) and simplifier(lecon.get("titre", "")) in regles.get("lecons", []):
        problemes.append(f"mini-leçon « {lecon['titre']} » : déjà donnée, choisis une autre notion.")

    messages = contenu.get("messages") or []
    if not isinstance(messages, list) or len(messages) > MESSAGES_MAX:
        problemes.append(f"« messages » : une liste de {MESSAGES_MAX} phrases au plus.")

    questions = contenu.get("questions_conseiller") or []
    if questions:
        if not regles.get("conseiller"):
            problemes.append("« questions_conseiller » : pas d'appel prévu, retire-les.")
        if len(questions) > QUESTIONS_AU_CONSEILLER:
            problemes.append(f"« questions_conseiller » : {QUESTIONS_AU_CONSEILLER} questions au plus.")
        for question in questions:
            if not str(question).strip().endswith("?"):
                problemes.append(f"« {question} » : une question au conseiller finit par un point d'interrogation.")

    mots = nombre_de_mots(contenu)
    limite = int(MOTS_PAR_DUREE[duree] * 1.1)
    if mots > limite:
        problemes.append(f"{mots} mots : c'est {mots - limite} de trop pour {duree} minutes.")
    return problemes
