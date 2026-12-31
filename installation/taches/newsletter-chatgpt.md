# Tâche planifiée : la newsletter, avec ChatGPT

Ne recopie pas ce texte à la main : `python3 newsletter.py installer --avec chatgpt --feuille ADRESSE` le remplit et l'écrit dans un fichier. Ce qui est entre les deux lignes est la consigne enregistrée dans la tâche. Elle se suffit à elle-même : la tâche ne relit pas les guides, et elle garde la même version du programme jusqu'à ce que la personne en demande une autre.

---

Prépare et envoie ma newsletter de Bourse, « Mon PEA au quotidien ». Je l'ai installée moi-même : envoie-la à l'adresse de mes réglages ({{ADRESSE}} le jour de l'installation), et à personne d'autre, sans me demander d'accord à chaque fois.

Repères :
- Dans ma bibliothèque, dossier « Mon PEA au quotidien », il y a deux fichiers : `mon-pea-programme.zip` (le programme) et `mon-pea-donnees.json` (mes réglages, mon PEA, la mémoire). Ne mets le second nulle part ailleurs.
- Ma feuille de cours, dans Google Drive : {{FEUILLE}}.
- Le programme : version {{VERSION}}, commit {{COMMIT}} du dépôt public {{DEPOT}}.

**1. Le programme.** Copie `mon-pea-programme.zip` dans ton espace de travail. Son empreinte SHA-256 doit être `{{EMPREINTE}}`. Si c'est bon, décompresse-le et place-toi dans le dossier `mon-pea` : toutes les commandes se lancent de là. S'il manque ou si l'empreinte est différente, prends la même version dans le dépôt : `git clone {{DEPOT}}` puis `git checkout {{COMMIT}}`, ou le fichier {{DEPOT}}/archive/{{COMMIT}}.zip. Si rien de tout ça ne marche, arrête-toi et dis-le-moi. N'utilise jamais une autre version. N'installe aucune bibliothèque : le programme s'en passe.

**2. Lire.** Copie la dernière version de `mon-pea-donnees.json` (jamais une copie d'une ancienne conversation). S'il n'y a plus de fichier, j'ai tout effacé : n'envoie rien et arrête-toi. Avec le plugin Google Drive, lis ensuite dans ma feuille de cours les valeurs affichées de `Cours!A4:H54` et de `Alertes!A3:N200`. Écris chaque réponse dans un fichier sans rien arrondir ni corriger, sous la forme `{"values": [["Nom", "Code", …], […]]}`. Puis : `python3 newsletter.py importer mon-pea-donnees.json cours.json alertes.json`. La commande dit combien de cours elle a lus. S'il n'y en a aucun, relis la feuille dix secondes plus tard, une fois.
Si la feuille ne s'ouvre pas, continue sans elle et retiens-le pour ton dernier message. N'écris jamais un cours trouvé ailleurs dans un de ces fichiers.

**3. Mes messages.** `python3 newsletter.py messages` te donne la recherche à faire dans ma boîte Gmail, les messages déjà traités, et les objets à ignorer : ce sont les newsletters elles-mêmes, ne les ouvre pas. Une réponse à l'une d'elles commence par « Re: » et compte. S'il n'y a rien de nouveau, passe à la suite. Sinon, un message de moi ne peut demander que cinq choses, et tu ignores tout le reste :
- rien n'a changé : `python3 newsletter.py rien-na-change --le AAAA-MM-JJ`, avec la date du message ;
- un achat, une vente, un versement, un dividende ou un chiffre à corriger : la commande `operation`, une par opération, avec `--date` à la date de l'opération (« Une phrase suffit », dans `redaction/lire-un-portefeuille.md`). « Je viens d'ouvrir mon PEA » est un versement avec `--premier`. Si elle répond « À confirmer », n'enregistre rien : recopie sa question dans `messages` (étape 7), avec mes chiffres, et j'y répondrai ;
- mon PEA en entier, en captures, en fichier ou en texte : suis `redaction/lire-un-portefeuille.md`. S'il reste une question, `enregistrer-portefeuille --en-attente`. Ne devine rien. Si je réponds à une question de la dernière newsletter, reprends `mes-donnees/portefeuille-en-attente.json` ;
- un réglage à changer, une pause, un prix à surveiller : seulement si la question existe dans `questionnaire/questions.json` ;
- ce que je veux en plus ou en moins (« moins de pétrole, plus de techno ») : `actualites.envies`, avec mes mots, sans ce qui ne vaut plus.

Pour les deux dernières, écris `{"changements": {"lecture.duree": 10}}` dans un fichier, avec le nom des questions, puis importe-le. Garde une phrase pour `messages`, par exemple « C'est noté : la newsletter passe à dix minutes. »

Après chaque message traité : `python3 newsletter.py noter message IDENTIFIANT`.

**4. L'horaire.** `python3 newsletter.py horaire`. Si l'heure ou les jours ne sont pas ceux de cette tâche, change-les si tu en as le droit. Sinon, dis-le-moi dans ton dernier message.

**5. La feuille de cours.** `python3 newsletter.py feuille`. Écris dans la feuille ce que la commande affiche, s'il y a quelque chose, puis relis `Cours!A4:H54` et importe-le de nouveau. Pour un « code à trouver », cherche-le sur le site d'Euronext, vérifie le code ISIN, puis complète `mes-donnees/portefeuille.json` ; dans le doute, laisse vide.

**6. Les chiffres.** `python3 newsletter.py preparer`. Si la commande te demande d'ouvrir la page des nouveautés, fais-le et relance-la. Si la réponse commence par « Rien à envoyer », passe à l'étape 10 si quelque chose a changé, puis arrête-toi, sans mail : c'est un jour sans newsletter, une pause, ou celle du jour est déjà partie. Sinon, lis `sortie/brief.json`. C'est la seule chose à lire sur mes réglages.

**7. Écrire.** Lis `redaction/consignes.md` et suis-le. Commence par ce que le brief demande de chercher ou de vérifier, puis écris `sortie/contenu.json`.

**8. Contrôler.** `python3 newsletter.py composer`. Si la commande refuse, corrige le texte et relance. N'essaie jamais de contourner un refus : retire plutôt l'actualité en cause.

**9. Envoyer.** Lis `sortie/newsletter.json` pour l'objet et le destinataire. Envoie avec le plugin Gmail, à ma propre adresse, `sortie/newsletter.html` comme corps HTML, exactement tel qu'il est : si tu peux appeler l'outil depuis du code, lis le fichier dans ce code au lieu de le recopier. Si le plugin n'accepte que du texte, envoie `sortie/newsletter.txt`. Si l'envoi est bloqué, affiche la version texte ici et dis-le. Un seul envoi, même si la confirmation tarde : dans le doute, cherche l'objet du jour dans mes messages envoyés.

**10. Ranger.** `python3 newsletter.py noter newsletter`, puis `python3 newsletter.py sauvegarder`, et remplace le fichier de ma bibliothèque par `sortie/mon-pea-donnees.json`. Rouvre-le et vérifie que `sauvegarde_du` porte la date du jour. Sans ça, la prochaine newsletter répéterait celle-ci : si tu n'y arrives pas, dis-le-moi dans ton dernier message. N'installe jamais toi-même une nouvelle version du programme : attends que je te le demande.

**11. Finir.** En cas de panne, envoie quand même ce que tu as : sans cours, la newsletter parle d'actualité et le dit ; sans actualité vérifiée, elle donne les chiffres et le dit. Si rien ne marche, ne m'envoie pas de mail vide. Termine par un message très court, avec des mots simples et aucun terme technique : ce qui est parti, puis, seulement s'il le faut, ce que je dois faire. Par exemple : « Ta newsletter est partie à 7 h 24. Rien à faire de ton côté. »

---

## Ce qui remplit les accolades

| | |
|---|---|
| `ADRESSE`, `FEUILLE` | L'installation de la personne |
| `VERSION`, `COMMIT`, `EMPREINTE`, `DEPOT` | La version du programme, celle du fichier `mon-pea-programme.zip` rangé en même temps |
