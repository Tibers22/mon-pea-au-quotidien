"""La version sans mise en forme de chaque mail.

Elle sert aux messageries qui n'affichent pas le HTML, elle aide le mail à éviter
les spams, et le tableau de bord la garde pour relire une ancienne édition.
"""

from moteur.adresses import REPERE_DES_REGLAGES
from moteur.blocs import achat_en_clair, fonds_sans_cotation, note_du_jour
from moteur.portefeuille import enumerer
from moteur.outils import (
    compter, cours_fr, date_courte, date_longue, en_titres, euros_fr, euros_signes_fr, lire_date, majuscule, nom_et_date, nombre_fr,
    pourcent_fr, prix_fr,
)
from moteur.tournures import dire


def ajouter_titre(lignes, titre):
    """Un titre de rubrique précédé d'une ligne vide."""
    lignes.append("")
    lignes.append(titre.upper())


def ecart_simple(donnees, montant, pourcent, decimales=2):
    """« +181 € (+0,73 %) », ou « +0,73 % » si la personne masque les montants."""
    if donnees["options"]["rubriques.montants"]:
        return f"{euros_signes_fr(montant)} ({pourcent_fr(pourcent, decimales)})"
    return pourcent_fr(pourcent, decimales)


def texte_newsletter(donnees, contenu):
    """La newsletter en texte simple."""
    options = donnees["options"]
    lignes = [donnees["titre"], majuscule(date_longue(lire_date(donnees["jour"]))) + ", " + donnees["nom_edition"]]
    if note_du_jour(donnees):
        lignes.append(note_du_jour(donnees))
    lignes.append("")
    if contenu.get("introduction") and options["apparence.style"] in ("lettre", "epure"):
        lignes.append(contenu["introduction"])
        lignes.append("")
    for phrase in contenu.get("essentiel", []):
        lignes.append(phrase)

    if options["rubriques.indices"]:
        ajouter_les_indices(lignes, donnees)
    if options["rubriques.pea_en_tete"]:
        ajouter_ce_qui_te_concerne(lignes, donnees, contenu)
    ajouter_les_actualites(lignes, donnees, contenu)
    if not options["rubriques.pea_en_tete"]:
        ajouter_ce_qui_te_concerne(lignes, donnees, contenu)

    if contenu.get("agenda") and options["rubriques.agenda"]:
        titre = "Au programme"
        if donnees["edition"] == "bilan":
            titre = "La semaine prochaine"
        ajouter_titre(lignes, titre)
        for rendez_vous in contenu["agenda"]:
            texte = f"{rendez_vous.get('quand', '')} {rendez_vous['quoi']}".strip()
            if rendez_vous["source_url"]:
                texte += f" ({rendez_vous['source_url']})"
            lignes.append(texte)

    lecon = contenu.get("mini_lecon")
    if lecon and options["rubriques.mini_lecon"]:
        ajouter_titre(lignes, lecon["titre"])
        lignes.append(lecon["texte"])

    if contenu.get("messages"):
        ajouter_titre(lignes, "C'est noté")
        for phrase in contenu["messages"]:
            lignes.append(phrase)
    if donnees.get("achat") is not None:
        achat = donnees["achat"]
        ajouter_titre(lignes, "Achat régulier")
        quoi = achat_en_clair(achat, options["rubriques.montants"])
        lignes.append(dire(donnees, "achat_regulier", jour=date_courte(lire_date(achat["prevu"])), quoi=quoi))
        if achat["restants"] and options["rubriques.montants"]:
            lignes.append(dire(donnees, "achat_restants", achats=compter(achat["restants"], "achat")))
        if achat["lien"].startswith("https://"):
            lignes.append(f"{dire(donnees, 'bouton_achat')} : {achat['lien']}")
    if donnees.get("rappel"):
        ajouter_titre(lignes, "Mise à jour")
        for phrase in phrases_du_rappel(donnees):
            lignes.append(phrase)
    if donnees.get("annonce") is not None:
        annonce = donnees["annonce"]
        ajouter_titre(lignes, "À propos de cette newsletter")
        lignes.append(dire(donnees, annonce["cle"], **annonce["valeurs"]))
        if annonce["lien"]:
            lignes.append(f"{dire(donnees, annonce['bouton'])} : {annonce['lien']}")
    if donnees.get("astuce") is not None and options["rubriques.astuces"]:
        lignes.append("")
        lignes.append("Astuce. " + donnees["astuce"]["texte"][1 if options["lecture.tu_ou_vous"] == "vous" else 0])
    if donnees.get("boite_relue"):
        lignes.append("")
        lignes.append(dire(donnees, "repondre"))
    ajouter_pied(lignes, donnees)
    return "\n".join(lignes) + "\n"


def phrases_du_rappel(donnees):
    """Le message de fin de newsletter, avec l'adresse des boutons."""
    rappel = donnees["rappel"]
    liens = rappel["liens"]
    manque = enumerer(rappel["manque"])
    jour = ""
    if rappel["jour"]:
        jour = date_courte(lire_date(rappel["jour"]))
    if rappel["genre"] == "questions":
        phrases = [dire(donnees, "questions", jour=jour)]
        for constat in rappel["questions"]:
            phrases.append("- " + constat)
        if rappel["ancien"]:
            phrases.append(dire(donnees, "questions_ancien"))
        bouton = "bouton_repondre"
    elif rappel["genre"] in ("incomplet", "pas_encore"):
        phrases = [dire(donnees, rappel["genre"], manque=manque)]
        bouton = "bouton_envoyer"
    elif rappel["genre"] == "vide":
        phrases = c_est_enregistre(donnees)
        phrases.append(dire(donnees, "vide"))
        if liens["mode"] in ("tableau", "github"):
            phrases.append(f"{dire(donnees, 'bouton_achat')} : {liens['achat']}")
            return phrases
        bouton = "bouton_achat"
    else:
        phrases = [dire(donnees, "rappel", jour=jour)]
        if manque:
            phrases.append(dire(donnees, "rappel_manque", manque=manque))
        bouton = "bouton_maj"
        if liens["mode"] in ("tableau", "github"):  # un lien « mailto » est illisible en texte
            phrases.append(f"{dire(donnees, 'bouton_rien')} : {liens['rien']}")
    if liens["mode"] in ("tableau", "github"):
        phrases.append(f"{dire(donnees, bouton)} : {liens['maj']}")
    aide = "aide_" + liens["mode"]
    if liens["mode"].startswith("mail"):
        aide = "aide_mail_texte"
    phrases.append(dire(donnees, aide))
    return phrases


def c_est_enregistre(donnees):
    """La phrase « C'est noté », dans une liste, ou une liste vide s'il n'y a rien de nouveau."""
    note = donnees.get("note")
    if note is None:
        return []
    jour = date_courte(lire_date(note["jour"]))
    if not note["changements"]:
        return [dire(donnees, "note_maj", jour=jour)]
    return [dire(donnees, "note_changements", jour=jour, changements=majuscule(" ; ".join(note["changements"])))]


def ajouter_les_indices(lignes, donnees):
    """Le nom, le niveau et la variation de chaque indice."""
    lus = []
    for indice in donnees["indices"]:
        if indice["cours"] is not None:
            lus.append(f"{nom_et_date(indice)} : {nombre_fr(indice['cours'])} ({pourcent_fr(indice['variation'])})")
    if not lus:
        return
    ajouter_titre(lignes, "Les marchés")
    for texte in lus:
        lignes.append(texte)
    lignes.append(donnees["legende_indices"])


def ajouter_ce_qui_te_concerne(lignes, donnees, contenu):
    """Tout ce qui touche au PEA, dans l'ordre du mail : alertes, notes, point du mois, lignes, calendrier, valeurs surveillées, conseiller."""
    options = donnees["options"]
    if donnees.get("alertes"):
        ajouter_titre(lignes, "Alertes récentes")
        for alerte in donnees["alertes"]:
            jour = date_courte(lire_date(alerte["date"]))
            lignes.append(f"{alerte['nom']} : {pourcent_fr(alerte['variation'], 1)} le {jour} à {alerte['heure']}")

    ajouter_les_notes(lignes, donnees)
    if donnees.get("point") is not None and options["rubriques.point_du_mois"]:
        ajouter_titre(lignes, donnees["point"]["titre"])
        for nom, texte in donnees["point"]["lignes"]:
            lignes.append(f"{nom} : {texte}")
    if donnees.get("pea") is not None and donnees["pea"]["lignes"]:
        ajouter_le_pea(lignes, donnees)
    if donnees.get("echeances") and options["rubriques.calendrier"]:
        ajouter_le_calendrier(lignes, donnees)

    suivies = []
    for valeur in donnees.get("suivies", []):
        if valeur["cours"] is not None:
            suivies.append(f"{nom_et_date(valeur)} : {cours_fr(valeur['cours'])} ({pourcent_fr(valeur['variation'])})")
    if suivies:
        ajouter_titre(lignes, dire(donnees, "surveillees"))
        for texte in suivies:
            lignes.append(texte)
    if donnees.get("conseiller") is not None:
        ajouter_titre(lignes, dire(donnees, "conseiller", quand=donnees["conseiller"]["quand"]))
        for question in contenu.get("questions_conseiller") or donnees["conseiller"]["questions"]:
            lignes.append("- " + question)


def ajouter_les_notes(lignes, donnees):
    """« À noter », puis la règle écrite à froid les jours de forte baisse."""
    if not donnees.get("a_noter") and not donnees.get("regle"):
        return
    ajouter_titre(lignes, "À noter")
    for note in donnees.get("a_noter") or []:
        texte = dire(donnees, note["cle"], **note["valeurs"])
        if note["source_url"]:
            texte += f" ({note['source_url']})"
        lignes.append(texte)
        if note["pourquoi"]:
            lignes.append(dire(donnees, "noter_pourquoi", pourquoi=note["pourquoi"]))
    if donnees.get("regle"):
        lignes.append(dire(donnees, "ma_regle", regle=donnees["regle"]))


def ajouter_le_calendrier(lignes, donnees):
    """Les rendez-vous des lignes, et ce que chaque dividende rapportera."""
    ajouter_titre(lignes, dire(donnees, "calendrier"))
    for evenement in donnees["echeances"]:
        jour = date_courte(lire_date(evenement["date"]))
        texte = f"{jour} : {evenement['nom']}, {evenement['quoi']}"
        pour_moi = evenement.get("pour_moi")
        if pour_moi and donnees["options"]["rubriques.montants"]:
            cle = "dividende_etranger" if pour_moi["etranger"] else "dividende_attendu"
            texte += ", " + dire(donnees, cle, montant=euros_fr(pour_moi["montant"]), titres=en_titres(pour_moi["quantite"]))
        lignes.append(f"{texte} ({evenement['source_url']})")


def ajouter_le_pea(lignes, donnees):
    """La valeur du PEA, son évolution, ce qui manque, puis chaque ligne."""
    options = donnees["options"]
    pea = donnees["pea"]
    ajouter_titre(lignes, dire(donnees, "ton_pea"))
    semaine = donnees.get("semaine")
    lignes.append(pea["legende"])
    if pea["total"] > 0:
        if options["rubriques.montants"]:
            lignes.append(euros_fr(pea["total"]))
        if semaine is not None and semaine["pourcent"] is not None:
            depuis = date_courte(lire_date(semaine["depuis"]))
            lignes.append(ecart_simple(donnees, semaine["montant"], semaine["pourcent"]) + f" sur la semaine, depuis le {depuis}")
        else:
            lignes.append(ecart_simple(donnees, pea["gain_jour"], pea["variation_jour"]) + " sur la séance")
    if donnees.get("derniere") is not None and semaine is None:
        derniere = donnees["derniere"]
        ecart = ecart_simple(donnees, derniere["montant"], derniere["pourcent"], 1)
        lignes.append(dire(donnees, "derniere", jour=date_courte(lire_date(derniere["depuis"])), ecart=ecart))
    graphique = donnees.get("graphique")
    if graphique is not None and options["rubriques.graphique"]:
        texte = dire(donnees, "graphique", jour=date_courte(lire_date(graphique["dates"][0]))) + " : " + pourcent_fr(graphique["pea"][-1], 1)
        if graphique["comparaison"] is not None:
            texte += f" ({graphique['comparaison']['nom']} : {pourcent_fr(graphique['comparaison']['points'][-1], 1)})"
        lignes.append(texte)
    if pea.get("evolution") and options["rubriques.evolution"]:
        evolution = pea["evolution"]
        ecart = ecart_simple(donnees, evolution["montant"], evolution["pourcent"], 1)
        lignes.append(dire(donnees, "mise_a_jour", jour=date_courte(lire_date(evolution["depuis"])), ecart=ecart))
    for phrase in c_est_enregistre(donnees):
        lignes.append(phrase)
    if donnees.get("suivi") == "partiel":
        lignes.append(dire(donnees, "suivi_partiel", manque=enumerer(donnees["manque"])))
    if donnees.get("suivi") == "noms":
        lignes.append(dire(donnees, "suivi_noms"))
    detail = pea["lignes"]
    if semaine is not None and semaine["lignes"]:
        detail = semaine["lignes"]
    for ligne in detail:
        if ligne["variation"] is not None or not ligne.get("prix_du"):  # un fonds sans cotation est dit juste après
            lignes.append(f"{ligne['nom']} : {pourcent_fr(ligne['variation'])}")
        elif ligne.get("bourse_fermee"):
            lignes.append(f"{ligne['nom']} : dernier cours le {date_courte(lire_date(ligne['prix_du']))}")
    if pea["absentes"]:
        lignes.append("Sans cours fiable aujourd'hui, donc hors du total : " + ", ".join(pea["absentes"]))
    fonds = fonds_sans_cotation(pea)
    if fonds is not None:
        lignes.append(dire(donnees, fonds["cle"], noms=fonds["noms"], jour=fonds["jour"]))
    if pea.get("plafond") and options["rubriques.plafond"]:
        lignes.append(f"Versements : {nombre_fr(pea['plafond']['pourcent'], 0)} % du plafond.")


def ajouter_les_actualites(lignes, donnees, contenu):
    """Les actualités de l'IA, ou les titres de presse du mode sans IA."""
    if contenu.get("actualites"):
        titre = "L'actualité"
        if donnees["edition"] == "bilan":
            titre = "Ce qui a compté"
        ajouter_titre(lignes, titre)
        for actualite in contenu["actualites"]:
            lignes.append("")
            lignes.append(actualite["titre"])
            lignes.append(actualite["fait"])
            if actualite.get("lecture"):
                lignes.append("Ce que ça change. " + actualite["lecture"])
            if actualite.get("pour_ton_pea") and donnees["avec_pea"]:
                lignes.append(dire(donnees, "pour_ton_pea") + " " + actualite["pour_ton_pea"])
            lignes.append(f"{actualite['source_nom']} : {actualite['source_url']}")

    if contenu.get("titres_presse"):
        ajouter_titre(lignes, "Dans la presse")
        for groupe in contenu["titres_presse"]:
            for titre in groupe["titres"]:
                lignes.append(f"{titre['titre']} ({titre['source']}) : {titre['url']}")

    if contenu.get("a_surveiller"):
        ajouter_titre(lignes, "À surveiller")
        for phrase in contenu["a_surveiller"]:
            lignes.append(phrase)


def texte_alerte(donnees, alertes):
    """L'alerte en texte simple."""
    lignes = []
    regle = str(donnees["options"].get("alertes.ma_regle") or "").strip()
    if regle and alertes[0]["variation"] < 0:
        lignes.append(dire(donnees, "ma_regle", regle=regle))
    for alerte in alertes:
        lignes.append(
            f"{alerte['nom']} : {pourcent_fr(alerte['variation'], 1)} à {alerte['heure']} "
            f"(cours {nombre_fr(alerte['cours'])}, clôture précédente {nombre_fr(alerte['veille'])})."
        )
        if alerte["franchi"] is not None:
            franchi = alerte["franchi"]
            lignes.append(dire(donnees, franchi["cle"], nom=alerte["nom"], cours=prix_fr(alerte["cours"]), prix=prix_fr(franchi["prix"])))
        if alerte["pourquoi"]:
            lignes.append(dire(donnees, "noter_pourquoi", pourquoi=alerte["pourquoi"]))
    lignes.append("Ce mail est écrit par un script : il ne connaît pas la cause.")
    ajouter_pied(lignes, donnees)
    return "\n".join(lignes) + "\n"


def texte_simple(donnees, phrases):
    """Pour le rappel et le mail de test."""
    lignes = []
    for phrase in phrases:
        lignes.append(phrase)
    ajouter_pied(lignes, donnees)
    return "\n".join(lignes) + "\n"


def ajouter_pied(lignes, donnees):
    """L'avertissement et le lien vers les réglages."""
    lignes.append("")
    lignes.append(dire(donnees, "avertissement"))
    adresse = donnees.get("lien_tableau_de_bord") or ""
    if adresse and REPERE_DES_REGLAGES not in adresse:  # ce lien-là porte tous les réglages : illisible en texte
        lignes.append("Modifier mes réglages : " + adresse)
