# Avec ChatGPT

Ce fichier s'adresse à l'IA, en complément de `AGENTS.md`.

**À dire à la personne avant de commencer** : ce chemin suit la documentation d'OpenAI de décembre 2026, mais personne ne l'a encore essayé de bout en bout. Le mail de test et la première semaine diront ce qui marche. Si une étape échoue, dis laquelle, et propose le [mode GitHub](4-mode-github.md) au lieu d'insister.

## Ce qu'il faut

- Un abonnement Plus ou au-dessus, et les outils de **Work**, sur le web ou le téléphone : sans eux, tu ne peux pas télécharger le programme. Depuis la mi-décembre 2026, OpenAI réunit peu à peu Chat et Work. Si la personne voit encore deux onglets, la conversation doit être dans Work. Si elle n'en voit qu'un, elle clique sur le nom du modèle, dans la zone de message, et choisit « Medium » ou plus. Si tu n'arrives pas à lancer de commande, demande-lui de vérifier ça avant tout le reste.
- Le plugin **Gmail** (Settings, Plugins). Les autres messageries n'ont pas été regardées.
- La **bibliothèque** de fichiers (« Library », ou « Space » selon le compte), pour garder les données d'un jour à l'autre.

Avec une offre gratuite, les tâches n'ont pas d'heure précise et Work n'est pas disponible : prends le mode GitHub.

## Ce qui change par rapport à Claude

| | Ici |
|---|---|
| Où sont les données | Un seul fichier, `mon-pea-donnees.json`, dans un dossier « Mon PEA au quotidien » de la bibliothèque |
| Régler quelque chose | En te le demandant. Il n'y a pas de tableau de bord relié. La personne peut aussi repasser par la page d'essai et te coller ce que donne « Copier mes réglages » : garde alors ce que tu sais de plus récent, et dis ce que tu changes |
| Voir les styles avant de choisir | La page d'essai, https://tibers22.github.io/mon-pea-au-quotidien/, où l'aperçu change en direct. Son onglet Installer prépare la demande à t'envoyer, avec les réglages choisis |
| Donner des captures, noter un achat | Dans une conversation avec toi |
| Écouter la newsletter | Pas de lien « Écouter ». Un téléphone sait lire un mail à voix haute, dans ses réglages d'accessibilité |
| Les boutons des mails | Ils préparent un mail que la personne s'envoie, et que ta tâche lit le lendemain |
| Les cours | Yahoo Finance, directement, ou la feuille Google publiée |

## Installer

1. **Le programme.** Lance les commandes de l'étape 3 d'`AGENTS.md`, et note ce que répond `git rev-parse HEAD`. Si `git clone` échoue faute d'accès à Internet, dis-le et demande à la personne de recommencer avec les outils de Work, comme expliqué plus haut.
2. **Les cours.** `pip install -r requirements-yahoo.txt`, puis `python newsletter.py preparer --forcer` : la commande dit combien de cours elle a trouvés. Si Yahoo refuse, suis « Des cours plus sûrs » dans `installation/4-mode-github.md` : la feuille publiée en CSV marche ici aussi, avec son adresse dans `liens.feuille_de_cours`.
3. **La mémoire.** `python newsletter.py sauvegarder`, puis enregistre `sortie/mon-pea-donnees.json` dans la bibliothèque, dossier « Mon PEA au quotidien ». Rouvre-le aussitôt et vérifie sa date (`sauvegarde_du`) : c'est la preuve que la tâche le retrouvera.
4. **Le mail de test.** Envoie `sortie/test.html` avec le plugin Gmail, comme corps HTML. S'il n'accepte que du texte, envoie `sortie/test.txt` et dis franchement à la personne qu'elle recevra une version sans mise en page. Elle peut alors préférer Claude ou le mode GitHub, qui gardent la mise en page.
5. **L'autorisation d'envoyer.** Avec « Always ask », la tâche attendra un accord chaque matin. « Allow all actions », pour Gmail seulement, la laisse envoyer sans demander, mais ce droit vaut pour tous les envois de mails, pas seulement celui-ci. Explique les deux et laisse la personne choisir. Même ainsi, un contrôle de sécurité d'OpenAI peut bloquer un envoi.
6. **La tâche planifiée.** Remplis `installation/taches/newsletter-chatgpt.md` (les parties entre doubles accolades) et crée la tâche **hors de tout projet** : une tâche créée dans un projet n'a pas accès aux fichiers. `python newsletter.py horaire` donne l'heure et les jours. Elle démarre chaque fois dans une nouvelle conversation : tout ce qu'elle doit savoir est dans son texte et dans la sauvegarde.

**Les alertes.** Le script Google a besoin de la feuille de cours. Si tu ne peux pas la créer toi-même, guide la personne avec la partie « Sans IA » d'`installation/3-cours-et-alertes.md` : `python newsletter.py feuille` donne les lignes à coller. Si elle change son seuil plus tard, il faudra le changer aussi dans la feuille : dis-le-lui.

Laisse `installation.pieces_jointes` à `false` dans les réglages, sauf si tu as réussi à ouvrir une pièce jointe avec le plugin Gmail.

## Pour la suite

Les compétences ne sont pas ouvertes aux comptes Plus. Propose plutôt un projet ChatGPT nommé « Mon PEA au quotidien », avec le texte de `assistant/mon-pea-au-quotidien/SKILL.md` comme instructions. La personne y ouvre une conversation et dit « mets à jour mon PEA », avec ses captures, ou « passe à dix minutes ».

Après chaque changement : `sauvegarder`, puis remplace le fichier de la bibliothèque. Une seule version doit y rester. Avant chaque changement, relis celle de la bibliothèque, jamais une copie plus ancienne gardée dans la conversation.

## Une nouvelle version

La newsletter prévient quand il y en a une, et la personne te demande de l'installer.

1. Clone le dépôt dans un nouveau dossier, lis dans `NOUVEAUTES.md` ce qui a changé depuis sa version, dis-le, et attends son accord. Note ce que répond `git rev-parse HEAD`.
2. Reprends la dernière sauvegarde de la bibliothèque : `importer`, `verifier`, puis `sauvegarder`, et remplace le fichier.
3. Remplis de nouveau `installation/taches/newsletter-chatgpt.md`, avec la nouvelle version et le nouveau commit, et mets ce texte à la place de celui de la tâche. Son horaire ne change pas.
