"""« À noter » : ce qui mérite un mot aujourd'hui, et rien les autres jours.

Une date limite, un prix que la personne attendait, une baisse lente, un poids qui dérive, les
cinq ans du plan. Tout est calculé ici, à partir de ses propres repères et de faits publics :
aucun avis, aucun conseil. Chaque chose est dite une fois, et le journal s'en souvient.
"""

from datetime import date, timedelta

from moteur.journal import deja_note
from moteur.outils import date_courte, lire_date, nombre_fr, prix_fr, simplifier
from moteur.reglages import lire_valeur

LIGNES_MAX = 5
JOURS_DE_GLISSADE = 90
RELEVES_MIN = 5
JOURS_AVANT_DE_REDIRE_UN_PRIX = 14
JOURS_AVANT_DE_REDIRE_UN_POIDS = 30
ECART_DE_POIDS = 5  # en points : « 14 % au lieu de 10 % » ne mérite pas un mot, « 16 % » si
DUREE_DU_PLAN = 5
FORTE_BAISSE_DU_PEA = -3


def meme_valeur(repere, ligne):
    """Vrai si ce repère parle de cette valeur."""
    if repere.get("code") and ligne.get("code"):
        return repere["code"] == ligne["code"]
    return simplifier(repere["nom"]) == simplifier(ligne["nom"])


def repere_de(reglages, ligne):
    """Les repères de la personne pour une valeur : pourquoi, poids visé, prix à surveiller. Vide s'il n'y en a pas."""
    for repere in lire_valeur(reglages, "pea.reperes", []):
        if meme_valeur(repere, ligne):
            return repere
    return {}


def prix_d_avant(journal, code):
    """Le cours noté lors de la newsletter précédente, ou None."""
    for releve in reversed(journal["releves"]):
        if code in releve.get("cours", {}):
            return releve["cours"][code]
    return None


# ------------------------------------------------------------ chaque sorte de note

def dates_limites(reglages, calendrier, codes, jour):
    """Les opérations auxquelles il faut répondre. Dites à la découverte, puis à une semaine, deux jours et le jour même."""
    if not lire_valeur(reglages, "rubriques.calendrier"):
        return []
    types = lire_valeur(reglages, "pea.calendrier_types", [])
    notes = []
    for evenement in calendrier["evenements"]:
        limite = lire_date(evenement.get("reponse_avant") or "")
        if limite is None or limite < jour or evenement["code"] not in codes or evenement["type"] not in types:
            continue
        reste = (limite - jour).days
        etape = "vu"
        for palier in (7, 2, 0):
            if reste <= palier:
                etape = str(palier)
        notes.append({
            "id": f"limite:{evenement['code']}:{limite.isoformat()}:{etape}", "genre": "limite", "cle": "noter_limite", "code": evenement["code"],
            "valeurs": {"nom": evenement["nom"], "quoi": evenement["quoi"], "limite": date_courte(limite)}, "source_url": evenement["source_url"],
        })
    return notes


def divisions_probables(divisions):
    """Un cours divisé par deux : la ligne est mise de côté tant que le nombre de titres n'est pas corrigé."""
    notes = []
    for division in divisions:
        cle = "noter_division"
        facteur = division["facteur"]
        if facteur < 1:
            cle = "noter_regroupement"
            facteur = 1 / facteur
        notes.append({
            "id": "", "genre": "division", "cle": cle, "code": division["code"], "source_url": "",
            "valeurs": {"nom": division["nom"], "facteur": nombre_fr(facteur, 0), "jour": date_courte(lire_date(division["depuis"]))},
        })
    return notes


def prix_atteints(reglages, prix, journal, jour):
    """Les prix que la personne a notés, quand le cours les franchit."""
    notes = []
    for repere in lire_valeur(reglages, "pea.reperes", []):
        cours = prix.get(repere.get("code"))
        if cours is None:
            continue
        avant = prix_d_avant(journal, repere["code"])
        for champ, cle in (("sous", "noter_sous"), ("au_dessus", "noter_dessus")):
            seuil = repere.get(champ)
            if not seuil:
                continue
            franchi = cours <= seuil if champ == "sous" else cours >= seuil
            if not franchi:
                continue
            identifiant = f"{champ}:{repere['code']}:{seuil}"
            deja_au_dela = avant is not None and (avant <= seuil if champ == "sous" else avant >= seuil)
            if deja_note(journal, identifiant) and (
                deja_au_dela or deja_note(journal, identifiant, jour - timedelta(days=JOURS_AVANT_DE_REDIRE_UN_PRIX))
            ):
                continue
            notes.append({
                "id": identifiant, "genre": "prix", "cle": cle, "code": repere["code"], "source_url": "",
                "valeurs": {"nom": repere["nom"], "prix": prix_fr(seuil), "cours": prix_fr(cours)},
            })
    return notes


def baisses_lentes(reglages, lignes, prix, journal, jour):
    """Une valeur qui perd 2 % par jour n'atteint jamais le seuil d'alerte. On la compare à son plus haut de trois mois."""
    seuil = lire_valeur(reglages, "alertes.baisse_lente", 15)
    if not seuil:
        return []
    debut = (jour - timedelta(days=JOURS_DE_GLISSADE)).isoformat()
    notes = []
    for ligne in lignes:
        code = ligne["code"]
        if code not in prix:
            continue
        connus = 0
        plus_haut = None
        for releve in journal["releves"]:
            if releve["date"] < debut or code not in releve.get("cours", {}):
                continue
            connus += 1
            if plus_haut is None or releve["cours"][code] >= plus_haut[0]:
                plus_haut = (releve["cours"][code], releve.get("seance") or releve["date"])
        if connus < RELEVES_MIN:
            continue
        baisse = (1 - prix[code] / plus_haut[0]) * 100
        palier = int(baisse // seuil)
        if palier < 1 or deja_note(journal, f"baisse:{code}:{plus_haut[1]}:{palier}"):
            continue
        notes.append({
            "id": f"baisse:{code}:{plus_haut[1]}:{palier}", "genre": "baisse", "cle": "noter_baisse", "code": code, "source_url": "",
            "valeurs": {"nom": ligne["nom"], "baisse": nombre_fr(baisse, 0), "jour": date_courte(lire_date(plus_haut[1]))},
        })
    return notes


def poids_a_revoir(reglages, lignes, journal, jour):
    """Une ligne qui s'est éloignée d'au moins cinq points du poids que la personne visait."""
    notes = []
    for ligne in lignes:
        vise = repere_de(reglages, ligne).get("poids_vise")
        if not vise or ligne["poids"] is None or abs(ligne["poids"] - vise) < ECART_DE_POIDS:
            continue
        identifiant = f"poids:{ligne['code'] or simplifier(ligne['nom'])}:{vise}"
        if deja_note(journal, identifiant, jour - timedelta(days=JOURS_AVANT_DE_REDIRE_UN_POIDS)):
            continue
        notes.append({
            "id": identifiant, "genre": "poids", "cle": "noter_poids", "code": ligne["code"], "source_url": "",
            "valeurs": {"nom": ligne["nom"], "poids": nombre_fr(ligne["poids"], 0), "vise": nombre_fr(vise, 0)},
        })
    return notes


def cinq_ans_du_plan(ouverture):
    """La date des cinq ans du PEA, ou None si on ne connaît pas son ouverture."""
    if ouverture is None:
        return None
    jour_du_mois = ouverture.day
    if ouverture.month == 2 and ouverture.day == 29:
        jour_du_mois = 28
    return date(ouverture.year + DUREE_DU_PLAN, ouverture.month, jour_du_mois)


def anniversaire(reglages, journal, jour):
    """Les cinq ans du PEA changent les règles de retrait : un mot un mois avant, un autre le jour venu."""
    cinq_ans = cinq_ans_du_plan(lire_date(lire_valeur(reglages, "pea.ouverture", "")))
    if cinq_ans is None or not -7 <= (jour - cinq_ans).days <= 7 and not 0 <= (cinq_ans - jour).days <= 31:
        return []
    cle = "noter_cinq_ans_bientot"
    if jour >= cinq_ans:
        cle = "noter_cinq_ans"
    if deja_note(journal, cle):
        return []
    return [{"id": cle, "genre": "cinq_ans", "cle": cle, "code": "", "source_url": "", "valeurs": {"jour": date_courte(cinq_ans)}}]


# ------------------------------------------------------------------ l'ensemble

def a_noter(reglages, donnees, calendrier, journal, divisions, prix, jour):
    """Les notes du jour, les plus urgentes d'abord. Presque toujours une liste vide.

    « prix » donne les cours fiables en euros. Le journal reçu ici a déjà ses anciens cours
    corrigés des divisions.
    """
    lignes = []
    if donnees["pea"] is not None:
        lignes = donnees["pea"]["lignes"]
    codes = []
    for ligne in lignes:  # une valeur seulement surveillée n'attend aucune réponse
        codes.append(ligne["code"])
    notes = []
    for note in dates_limites(reglages, calendrier, codes, jour) + divisions_probables(divisions):
        if note["id"] == "" or not deja_note(journal, note["id"]):
            notes.append(note)
    notes += prix_atteints(reglages, prix, journal, jour)
    notes += baisses_lentes(reglages, lignes, prix, journal, jour)
    notes += anniversaire(reglages, journal, jour)
    notes += poids_a_revoir(reglages, lignes, journal, jour)
    notes = regrouper(notes)[:LIGNES_MAX]
    a_relire = []  # les valeurs dont la raison d'achat mérite d'être relue aujourd'hui
    for note in notes:
        note["pourquoi"] = ""
        if note["genre"] in ("prix", "baisse", "limite"):
            a_relire.append(note["code"])
    for numero, note in enumerate(notes):
        derniere = numero == len(notes) - 1 or notes[numero + 1]["code"] != note["code"]
        if derniere and note["code"] in a_relire:
            note["pourquoi"] = raison_de(reglages, note, lignes)
    return notes


def regrouper(notes):
    """Met côte à côte les notes d'une même valeur, sans changer l'ordre des autres."""
    rangees = []
    for note in notes:
        place = len(rangees)
        for numero, deja_rangee in enumerate(rangees):
            if note["code"] and deja_rangee["code"] == note["code"]:
                place = numero + 1
        rangees.insert(place, note)
    return rangees


def raison_de(reglages, note, lignes):
    """Pourquoi la personne a cette valeur, avec ses mots. C'est le moment de les relire."""
    for ligne in lignes:
        if ligne["code"] == note["code"]:
            return str(repere_de(reglages, ligne).get("pourquoi") or "").strip()
    return ""


def regle_a_relire(reglages, donnees, notes):
    """La règle que la personne s'est écrite à froid, les jours où ça secoue seulement."""
    regle = lire_valeur(reglages, "alertes.ma_regle", "").strip()
    if not regle:
        return ""
    for note in notes:
        if note["genre"] == "baisse":
            return regle
    pea = donnees["pea"]
    if pea is None:
        return ""
    if pea["variation_jour"] is not None and pea["variation_jour"] <= FORTE_BAISSE_DU_PEA:
        return regle
    for ligne in pea["lignes"]:
        if ligne["variation"] is not None and ligne["variation"] <= -donnees["seuil"]:
            return regle
    return ""
