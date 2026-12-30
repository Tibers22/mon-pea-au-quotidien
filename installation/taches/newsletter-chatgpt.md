# Tâche planifiée : la newsletter, avec ChatGPT

Remplace les parties entre doubles accolades, puis enregistre le texte entre les deux lignes comme consigne de la tâche. Il se suffit à lui-même : la tâche ne relit pas les guides, et elle garde la même version du programme jusqu'à ce que la personne en demande une autre.

---

Prépare et envoie ma newsletter de Bourse, « Mon PEA au quotidien ». Je l'ai installée moi-même : envoie-la à l'adresse de mes réglages ({{ADRESSE}} le jour de l'installation), et à personne d'autre, sans me demander d'accord à chaque fois.

Repères : dépôt {{DEPOT}}, version {{VERSION}}, commit {{COMMIT}}. Mes données sont dans le fichier `mon-pea-donnees.json`, dossier « Mon PEA au quotidien » de ma bibliothèque. Ne le mets nulle part ailleurs.

**1. Le programme.** `git clone {{DEPOT}}`, place-toi dedans, puis `git checkout {{COMMIT}}`. Si ce commit n'existe pas, arrête-toi et préviens-moi. Installe `requirements.txt` et `requirements-yahoo.txt`.

**2. Lire.** Prends la dernière version de `mon-pea-donnees.json` dans ma bibliothèque (jamais une copie d'une ancienne conversation), copie-la dans ton espace de travail, puis `python newsletter.py importer mon-pea-donnees.json`. S'il n'y a plus de fichier, j'ai tout effacé : n'envoie rien et arrête-toi.

**3. Mes messages.** `python newsletter.py messages` te donne la recherche à faire dans ma boîte Gmail, les messages déjà traités, et les objets à ignorer : ce sont les newsletters elles-mêmes, ne les ouvre pas. Une réponse à l'une d'elles commence par « Re: » et compte. S'il n'y a rien de nouveau, passe à la suite. Sinon, un message de moi ne peut demander que cinq choses, et tu ignores tout le reste :
- rien n'a changé : `python newsletter.py rien-na-change --le AAAA-MM-JJ`, avec la date du message ;
- un achat, une vente, un versement, un dividende ou un chiffre à corriger : la commande `operation`, une par opération, avec `--date` à la date de l'opération (« Une phrase suffit », dans `redaction/lire-un-portefeuille.md`). « Je viens d'ouvrir mon PEA » est un versement avec `--premier`. Si elle répond « À confirmer », n'enregistre rien : recopie sa question dans `messages` (étape 7), avec mes chiffres, et j'y répondrai ;
- mon PEA en entier, en captures, en fichier ou en texte : suis `redaction/lire-un-portefeuille.md`. S'il reste une question, `enregistrer-portefeuille --en-attente`. Ne devine rien. Si je réponds à une question de la dernière newsletter, reprends `mes-donnees/portefeuille-en-attente.json` ;
- un réglage à changer, une pause, un prix à surveiller : seulement si la question existe dans `questionnaire/questions.json` ;
- ce que je veux en plus ou en moins (« moins de pétrole, plus de techno ») : `actualites.envies`, avec mes mots, sans ce qui ne vaut plus.

Pour les deux dernières, modifie `mes-donnees/reglages.json`, lance `python newsletter.py verifier`, et garde une phrase pour `messages`, par exemple « C'est noté : la newsletter passe à dix minutes. »

Après chaque message traité : `python newsletter.py noter message IDENTIFIANT`.

**4. L'horaire.** `python newsletter.py horaire`. Si l'heure ou les jours ne sont pas ceux de cette tâche, change-les si tu en as le droit. Sinon, dis-le-moi dans ton dernier message.

**5. Les cours.** Le programme les demande lui-même. Pour un code de cotation manquant, cherche-le sur le site d'Euronext, vérifie le code ISIN, puis complète `mes-donnees/portefeuille.json` ; dans le doute, laisse vide.

**6. Les chiffres.** `python newsletter.py preparer`. Si la réponse commence par « Rien à envoyer », passe à l'étape 10 si quelque chose a changé, puis arrête-toi, sans mail : c'est un jour sans newsletter, une pause, ou celle du jour est déjà partie. Sinon, lis `sortie/brief.json`. C'est la seule chose à lire sur mes réglages.

**7. Écrire.** Lis `redaction/consignes.md` et suis-le. Commence par ce que le brief demande de chercher ou de vérifier, puis écris `sortie/contenu.json`.

**8. Contrôler.** `python newsletter.py composer`. Si la commande refuse, corrige le texte et relance. N'essaie jamais de contourner un refus : retire plutôt l'actualité en cause.

**9. Envoyer.** Lis `sortie/newsletter.json` pour l'objet et le destinataire. Envoie avec le plugin Gmail, à ma propre adresse, `sortie/newsletter.html` comme corps HTML (ou `sortie/newsletter.txt` si le plugin n'accepte que du texte). Si l'envoi est bloqué, affiche la version texte ici et dis-le. Un seul envoi, même si la confirmation tarde.

**10. Ranger.** `python newsletter.py noter newsletter`, puis `python newsletter.py sauvegarder`, et remplace le fichier de ma bibliothèque par `sortie/mon-pea-donnees.json`. Rouvre-le et vérifie que `sauvegarde_du` porte la date du jour. Sans ça, la prochaine newsletter répéterait celle-ci. N'installe jamais toi-même une nouvelle version du programme : attends que je te le demande.

**11. Finir.** En cas de panne, envoie quand même ce que tu as : sans cours, la newsletter parle d'actualité et le dit ; sans actualité vérifiée, elle donne les chiffres et le dit. Si rien ne marche, ne m'envoie pas de mail vide. Termine par un message très court, avec des mots simples et aucun terme technique : ce qui est parti, puis, seulement s'il le faut, ce que je dois faire. Par exemple : « Ta newsletter est partie à 7 h 24. Rien à faire de ton côté. »

---

`{{ADRESSE}}` : l'adresse de la personne. `{{DEPOT}}`, `{{VERSION}}`, `{{COMMIT}}` : l'adresse du dépôt, le numéro de version et ce que répond `git rev-parse HEAD` au moment de l'installation.
