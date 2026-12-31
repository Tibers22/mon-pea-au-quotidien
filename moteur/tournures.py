"""Les phrases du moteur qui s'adressent à la personne, en « tu » et en « vous ».

Chaque phrase est écrite deux fois : (tutoiement, vouvoiement). Les mots entre
accolades sont remplacés au moment d'écrire.
"""

TOURNURES = {
    "avertissement": (
        "Information générale, produite automatiquement. Ce n'est pas un conseil en investissement : "
        "vérifie les chiffres à la source avant toute décision.",
        "Information générale, produite automatiquement. Ce n'est pas un conseil en investissement : "
        "vérifiez les chiffres à la source avant toute décision.",
    ),
    # ---- le PEA
    "ton_pea": ("Ton PEA", "Votre PEA"),
    "pour_ton_pea": ("Pour ton PEA.", "Pour votre PEA."),
    "mise_a_jour": ("Depuis ta mise à jour du {jour} : {ecart}.", "Depuis votre mise à jour du {jour} : {ecart}."),
    "derniere": ("Depuis ta dernière newsletter, le {jour} : {ecart}.", "Depuis votre dernière newsletter, le {jour} : {ecart}."),
    "graphique": ("Depuis le {jour}, sans compter tes versements", "Depuis le {jour}, sans compter vos versements"),
    "graphique_bientot": (
        "Le graphique de ton PEA apparaîtra {quand}. Il a besoin de trois relevés.",
        "Le graphique de votre PEA apparaîtra {quand}. Il a besoin de trois relevés.",
    ),
    "reste": ("Il te reste {reste} avant le plafond.", "Il vous reste {reste} avant le plafond."),
    "surveillees": ("Tes valeurs surveillées", "Vos valeurs surveillées"),
    "calendrier": ("Le calendrier de tes lignes", "Le calendrier de vos lignes"),
    "plus_fort": ("Dans ton PEA, le plus fort mouvement est {nom} : {variation}.", "Dans votre PEA, le plus fort mouvement est {nom} : {variation}."),
    "semaine": ("Sur la semaine, ton PEA {verbe} {variation}.", "Sur la semaine, votre PEA {verbe} {variation}."),
    # ---- ce que la newsletter sait, et ne sait pas, du PEA
    "suivi_partiel": (
        "Suivi partiel. Il me manque {manque}. Les totaux et les poids comptent seulement ce que je connais.",
        "Suivi partiel. Il me manque {manque}. Les totaux et les poids comptent seulement ce que je connais.",
    ),
    "suivi_noms": (
        "Je ne connais pas tes quantités : je suis le cours et l'actualité de ces valeurs, sans montant ni total.",
        "Je ne connais pas vos quantités : je suis le cours et l'actualité de ces valeurs, sans montant ni total.",
    ),
    "note_maj": ("C'est noté, ton PEA est à jour au {jour}.", "C'est noté, votre PEA est à jour au {jour}."),
    "note_changements": ("C'est noté le {jour}. {changements}.", "C'est noté le {jour}. {changements}."),
    "dernier_prix": (
        "{noms} n'est pas coté en Bourse : je compte son dernier prix connu ({jour}).",
        "{noms} n'est pas coté en Bourse : je compte son dernier prix connu ({jour}).",
    ),
    "derniers_prix": (
        "Pas de cotation en Bourse pour {noms} : je compte leur dernier prix connu.",
        "Pas de cotation en Bourse pour {noms} : je compte leur dernier prix connu.",
    ),
    "dividende_attendu": ("soit environ {montant} pour tes {titres}", "soit environ {montant} pour vos {titres}"),
    "dividende_etranger": (
        "soit environ {montant} pour tes {titres}, avant la part que son pays peut garder",
        "soit environ {montant} pour vos {titres}, avant la part que son pays peut garder",
    ),
    # ---- « À noter »
    "noter_limite": (
        "{nom} : {quoi}. Réponse attendue avant le {limite}. Ta banque peut fixer une date plus proche, vérifie chez elle.",
        "{nom} : {quoi}. Réponse attendue avant le {limite}. Votre banque peut fixer une date plus proche, vérifiez chez elle.",
    ),
    "noter_division": (
        "{nom} : le cours a été divisé par {facteur} depuis le {jour}. C'est sans doute une division du titre, pas une chute. "
        "En attendant de savoir combien de titres tu as maintenant, je ne compte plus cette ligne.",
        "{nom} : le cours a été divisé par {facteur} depuis le {jour}. C'est sans doute une division du titre, pas une chute. "
        "En attendant de savoir combien de titres vous avez maintenant, je ne compte plus cette ligne.",
    ),
    "noter_regroupement": (
        "{nom} : le cours a été multiplié par {facteur} depuis le {jour}. C'est sans doute un regroupement d'actions, pas une envolée. "
        "En attendant de savoir combien de titres tu as maintenant, je ne compte plus cette ligne.",
        "{nom} : le cours a été multiplié par {facteur} depuis le {jour}. C'est sans doute un regroupement d'actions, pas une envolée. "
        "En attendant de savoir combien de titres vous avez maintenant, je ne compte plus cette ligne.",
    ),
    "noter_sous": ("{nom} est à {cours}, sous les {prix} que tu avais notés.", "{nom} est à {cours}, sous les {prix} que vous aviez notés."),
    "noter_dessus": (
        "{nom} est à {cours}, au-dessus des {prix} que tu avais notés.", "{nom} est à {cours}, au-dessus des {prix} que vous aviez notés.",
    ),
    "noter_baisse": ("{nom} a perdu {baisse} % depuis son plus haut du {jour}.", "{nom} a perdu {baisse} % depuis son plus haut du {jour}."),
    "noter_poids": ("{nom} pèse {poids} % de ton PEA, et tu visais {vise} %.", "{nom} pèse {poids} % de votre PEA, et vous visiez {vise} %."),
    "noter_cinq_ans_bientot": (
        "Ton PEA aura cinq ans le {jour}. Ensuite, un retrait ne ferme plus le plan, et les gains retirés ne paient plus que les prélèvements sociaux.",
        "Votre PEA aura cinq ans le {jour}. Ensuite, un retrait ne ferme plus le plan, et les gains retirés ne paient plus que les prélèvements sociaux.",
    ),
    "noter_cinq_ans": (
        "Ton PEA a cinq ans depuis le {jour}. Un retrait ne ferme plus le plan, et les gains retirés ne paient plus que les prélèvements sociaux.",
        "Votre PEA a cinq ans depuis le {jour}. Un retrait ne ferme plus le plan, et les gains retirés ne paient plus que les prélèvements sociaux.",
    ),
    "noter_pourquoi": ("Ta raison de l'avoir : « {pourquoi} ».", "Votre raison de l'avoir : « {pourquoi} »."),
    "ma_regle": ("Ta règle, écrite à froid : « {regle} ».", "Votre règle, écrite à froid : « {regle} »."),
    # ---- l'achat régulier et l'appel du conseiller
    "achat_regulier": (
        "Ton achat régulier du {jour} : {quoi}. Une fois l'ordre passé, raconte-le en une phrase (« acheté 5 titres à 98 € »), je refais les calculs.",
        "Votre achat régulier du {jour} : {quoi}. Une fois l'ordre passé, racontez-le en une phrase (« acheté 5 titres à 98 € »), je refais les calculs.",
    ),
    "achat_restants": ("À ce rythme, tes espèces couvrent encore {achats}.", "À ce rythme, vos espèces couvrent encore {achats}."),
    "bouton_achat": ("Noter mon achat", "Noter mon achat"),
    "conseiller": ("Pour ton appel {quand}", "Pour votre appel {quand}"),
    # ---- le message de fin de newsletter
    "rappel": (
        "Ton PEA a été vérifié le {jour}. As-tu acheté ou vendu depuis ?",
        "Votre PEA a été vérifié le {jour}. Avez-vous acheté ou vendu depuis ?",
    ),
    "rappel_manque": ("Il me manque toujours {manque}.", "Il me manque toujours {manque}."),
    "rappel_titre": ("Ton PEA est-il à jour ?", "Votre PEA est-il à jour ?"),
    "rappel_objet": ("ton PEA est-il à jour ?", "votre PEA est-il à jour ?"),
    "incomplet": (
        "Je n'ai pas assez d'informations sur ton PEA, alors je fais comme si tu n'en avais pas. Il me manque {manque}. "
        "Dès que je l'ai, la newsletter suivante en tient compte.",
        "Je n'ai pas assez d'informations sur votre PEA, alors je fais comme si vous n'en aviez pas. Il me manque {manque}. "
        "Dès que je l'ai, la newsletter suivante en tient compte.",
    ),
    "pas_encore": (
        "Je ne connais pas encore ton PEA, alors je fais comme si tu n'en avais pas. "
        "Envoie-le quand tu veux : la newsletter suivante en tiendra compte.",
        "Je ne connais pas encore votre PEA, alors je fais comme si vous n'en aviez pas. "
        "Envoyez-le quand vous voulez : la newsletter suivante en tiendra compte.",
    ),
    "vide": (
        "Ton PEA n'a aucune ligne pour l'instant. Après ton premier achat, une phrase suffit (« acheté 5 titres à 98 € »), "
        "et la newsletter commence à le suivre.",
        "Votre PEA n'a aucune ligne pour l'instant. Après votre premier achat, une phrase suffit (« acheté 5 titres à 98 € »), "
        "et la newsletter commence à le suivre.",
    ),
    "questions": (
        "J'ai lu ce que tu m'as envoyé le {jour}, mais je ne l'enregistre pas encore, car quelque chose ne colle pas.",
        "J'ai lu ce que vous m'avez envoyé le {jour}, mais je ne l'enregistre pas encore, car quelque chose ne colle pas.",
    ),
    "questions_ancien": (
        "En attendant ta réponse, je garde la version d'avant.", "En attendant votre réponse, je garde la version d'avant.",
    ),
    "bouton_rien": ("Rien n'a changé", "Rien n'a changé"),
    "bouton_maj": ("Mettre à jour mon PEA", "Mettre à jour mon PEA"),
    "bouton_envoyer": ("Envoyer mon PEA", "Envoyer mon PEA"),
    "bouton_repondre": ("Répondre", "Répondre"),
    "aide_tableau": (
        "Fichier, captures d'écran ou quelques mots, tout se dépose sur ta page.",
        "Fichier, captures d'écran ou quelques mots, tout se dépose sur votre page.",
    ),
    "aide_mail": (
        "Le bouton prépare un mail à ta propre adresse, que je lirai avant la prochaine newsletter. "
        "Pour des captures ou un fichier, passe plutôt par une conversation avec ton IA.",
        "Le bouton prépare un mail à votre propre adresse, que je lirai avant la prochaine newsletter. "
        "Pour des captures ou un fichier, passez plutôt par une conversation avec votre IA.",
    ),
    "aide_mail_avec_pieces": (
        "Le bouton prépare un mail à ta propre adresse. Joins-y tes captures ou ton fichier, ou écris ce qui a changé : "
        "je le lirai avant la prochaine newsletter.",
        "Le bouton prépare un mail à votre propre adresse. Joignez-y vos captures ou votre fichier, ou écrivez ce qui a changé : "
        "je le lirai avant la prochaine newsletter.",
    ),
    # En texte simple, il n'y a pas de bouton : on dit quoi écrire.
    "aide_mail_texte": (
        "Pour me répondre, envoie-toi un mail avec « Mon PEA » dans l'objet : « rien n'a changé », ou ce qui a changé. "
        "Je le lirai avant la prochaine newsletter.",
        "Pour me répondre, envoyez-vous un mail avec « Mon PEA » dans l'objet : « rien n'a changé », ou ce qui a changé. "
        "Je le lirai avant la prochaine newsletter.",
    ),
    "aide_github": (
        "Pour confirmer : « Run workflow », puis « rien-na-change ». Pour changer : dépose ton nouveau fichier.",
        "Pour confirmer : « Run workflow », puis « rien-na-change ». Pour changer : déposez votre nouveau fichier.",
    ),
    "aide_ia": (
        "Dis-le à ton IA : « rien n'a changé », ou donne-lui tes captures, ton fichier ou quelques mots.",
        "Dites-le à votre IA : « rien n'a changé », ou donnez-lui vos captures, votre fichier ou quelques mots.",
    ),
    # ---- ce que le programme dit de lui-même
    "horaire_en_attente": (
        "Ton nouvel horaire ({quand}) n'est pas encore appliqué : Claude ne change pas une tâche planifiée sans toi. Un clic suffit.",
        "Votre nouvel horaire ({quand}) n'est pas encore appliqué : Claude ne change pas une tâche planifiée sans vous. Un clic suffit.",
    ),
    "bouton_horaire": ("Appliquer cet horaire", "Appliquer cet horaire"),
    "version_tableau": (
        "Une nouvelle version de ta newsletter est prête, la {version}. {quoi} Rien ne s'installe sans ton accord.",
        "Une nouvelle version de votre newsletter est prête, la {version}. {quoi} Rien ne s'installe sans votre accord.",
    ),
    "version_ia": (
        "Une nouvelle version de ta newsletter est sortie, la {version}. {quoi} Pour l'installer, dis à ton IA : "
        "« installe la nouvelle version de ma newsletter ».",
        "Une nouvelle version de votre newsletter est sortie, la {version}. {quoi} Pour l'installer, dites à votre IA : "
        "« installe la nouvelle version de ma newsletter ».",
    ),
    "version_a_demander": (
        "Une nouvelle version de ta newsletter est sortie, la {version}. {quoi} Le bouton ouvre {ia} avec la demande déjà écrite. "
        "Rien ne s'installe sans ton accord.",
        "Une nouvelle version de votre newsletter est sortie, la {version}. {quoi} Le bouton ouvre {ia} avec la demande déjà écrite. "
        "Rien ne s'installe sans votre accord.",
    ),
    "version_github": (
        "Une nouvelle version de ta newsletter est sortie, la {version}. {quoi} Pour l'installer, ouvre la page puis choisis « Run workflow ».",
        "Une nouvelle version de votre newsletter est sortie, la {version}. {quoi} Pour l'installer, ouvrez la page puis choisissez « Run workflow ».",
    ),
    "bouton_version": ("Voir et installer", "Voir et installer"),
    # ---- en parler, répondre
    "question_a_l_ia": (
        "Explique-moi cette actualité avec des mots simples, et ce qu'elle peut changer pour un particulier qui investit : « {titre} » {adresse}",
        "Explique-moi cette actualité avec des mots simples, et ce qu'elle peut changer pour un particulier qui investit : « {titre} » {adresse}",
    ),
    "question_courte": ("Explique-moi simplement : « {titre} » {adresse}", "Explique-moi simplement : « {titre} » {adresse}"),
    "repondre": (
        "Une remarque, un réglage à changer ? Réponds à ce mail : « plus court », « moins de pétrole », « pause jusqu'au 5 ». "
        "J'en tiens compte à la newsletter suivante.",
        "Une remarque, un réglage à changer ? Répondez à ce mail : « plus court », « moins de pétrole », « pause jusqu'au 5 ». "
        "J'en tiens compte à la newsletter suivante.",
    ),
    # ---- les alertes
    "effet": ("Sur ton PEA, cette ligne {verbe} {montant} depuis la veille.", "Sur votre PEA, cette ligne {verbe} {montant} depuis la veille."),
    "poids": ("Elle pèse {poids} % de ton PEA.", "Elle pèse {poids} % de votre PEA."),
    "poids_partiel": ("Elle pèse {poids} % des lignes que je connais.", "Elle pèse {poids} % des lignes que je connais."),
    "horizon_long": (
        "Tu as indiqué un horizon de cinq ans et plus : ce mouvement est à replacer dans cette durée.",
        "Vous avez indiqué un horizon de cinq ans et plus : ce mouvement est à replacer dans cette durée.",
    ),
    "horizon_court": (
        "Tu as indiqué un horizon de moins de cinq ans : regarde aussi les prochaines échéances de la valeur.",
        "Vous avez indiqué un horizon de moins de cinq ans : regardez aussi les prochaines échéances de la valeur.",
    ),
    # ---- le mail de test
    "test_titre": ("Si tu lis ce mail, tout fonctionne", "Si vous lisez ce mail, tout fonctionne"),
    "test_texte": (
        "Voici tes réglages. Tu peux les changer à tout moment, le mail suivant en tient compte.",
        "Voici vos réglages. Vous pouvez les changer à tout moment, le mail suivant en tient compte.",
    ),
    "test_prudence": (
        "Cette newsletter ne te demandera jamais les identifiants de ta banque, ni de virement. Un mail qui le fait ne vient pas d'elle.",
        "Cette newsletter ne vous demandera jamais les identifiants de votre banque, ni de virement. Un mail qui le fait ne vient pas d'elle.",
    ),
}


def dire(donnees, cle, **valeurs):
    """La phrase demandée, en « tu » ou en « vous » selon le réglage."""
    tutoiement, vouvoiement = TOURNURES[cle]
    phrase = tutoiement
    if donnees["options"]["lecture.tu_ou_vous"] == "vous":
        phrase = vouvoiement
    return phrase.format(**valeurs)
