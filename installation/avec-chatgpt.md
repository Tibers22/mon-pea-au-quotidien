# Avec ChatGPT

Ce fichier s'adresse à l'IA, en complément de `AGENTS.md`.

**Où en est ce chemin.** Une première personne l'a suivi le 31 décembre 2026, avec un compte Plus : l'installation, le mail de test, la sauvegarde et la création de la tâche ont marché. Les cours manquaient, car ils venaient de Yahoo et son terminal n'avait pas Internet. Ils passent maintenant par une feuille Google, comme avec Claude, et cette partie est neuve. Si une étape échoue, dis laquelle, avec le message exact, puis regarde « Si ça bloque » à la fin.

## 1. Vérifie d'abord les accès

Avant toute question sur les réglages. S'il manque quelque chose, demande-le tout de suite, en une phrase, et attends que ce soit fait.

| Ce qu'il te faut | Comment le vérifier | S'il manque |
|---|---|---|
| Lancer des commandes | `python3 --version` : 3.11 ou plus | La conversation n'a pas les outils de Work. Avec deux onglets, Chat et Work, la personne renvoie sa demande dans Work. Avec un seul, elle clique sur le nom du modèle et choisit « Medium » ou plus. Work demande un abonnement Plus ou au-dessus |
| **Gmail** | Lis l'adresse du compte relié. C'est là que tu enverras la newsletter, si la personne n'a pas donné d'autre adresse | Plugins, Gmail, le bouton « + » |
| **Google Drive** | Demande la liste de ses fichiers récents, sans les ouvrir | Plugins, Google Drive, le bouton « + », avec le même compte Google que Gmail. OneDrive ne le remplace pas : la feuille va chercher les cours avec `GOOGLEFINANCE`, une fonction propre à Google |
| Savoir s'il y a déjà une newsletter | Cherche `mon-pea-donnees.json` dans la bibliothèque, et une tâche planifiée nommée « Mon PEA au quotidien » | S'il y en a une, dis-le et propose de la remplacer. Importe d'abord l'ancienne sauvegarde, puis les nouveaux réglages, et change la tâche au lieu d'en créer une deuxième : deux tâches, ce seraient deux mails chaque matin |

Le mieux est d'être sur chatgpt.com, dans un navigateur : tes commandes tournent alors au même endroit que la tâche de chaque matin. Dans l'application pour ordinateur, elles tournent sur la machine de la personne, souvent sans Internet. L'installation y marche aussi, avec le fichier ZIP décrit plus bas.

## 2. Le programme

Prends la première façon qui marche :

1. `git clone --depth 1 https://github.com/Tibers22/mon-pea-au-quotidien`
2. `curl -L -o projet.zip https://github.com/Tibers22/mon-pea-au-quotidien/archive/refs/heads/main.zip`, puis décompresse-le.
3. La même adresse ouverte dans ton navigateur : le fichier se télécharge.
4. Demande-le à la personne : « Je n'arrive pas à télécharger le programme. Ouvre ce lien, puis joins le fichier à notre conversation », avec l'adresse du ZIP.

« Could not resolve host » veut dire que ton terminal n'a pas Internet. Inutile de réessayer : passe à la façon 3. Tout le reste de l'installation s'en passe.

N'installe aucune bibliothèque. `requirements.txt` ne sert qu'à lire un fichier Excel de courtier, et `requirements-yahoo.txt` qu'à prendre les cours chez Yahoo.

## 3. Les réglages

Suis l'étape 2 d'`AGENTS.md`. Si la demande de la personne contient un texte entre accolades, elle a déjà tout choisi : mets ce texte dans un fichier, lance `python3 newsletter.py importer demande.json`, puis `verifier`. Il ne reste à demander que ce qu'elle dit elle-même ne pas avoir donné.

## 4. La feuille de cours

1. Avec l'outil d'importation de feuilles du plugin Google Drive, envoie `google-sheets/feuille-de-cours.xlsx` dans son Drive **en le convertissant en feuille Google** (`upload_mode` à `native_google_sheets`), sous le nom « Mon PEA au quotidien, cours ». Note son adresse. Elle ne contiendra que des noms et des codes : ni quantité, ni prix d'achat.
2. `python3 newsletter.py feuille` donne les cases à écrire. Écris-les avec le même plugin.
3. Relis les valeurs affichées de `Cours!A4:H54`. Écris la réponse dans `cours.json`, sous la forme `{"values": [["Nom", "Code", …], […]]}`, sans rien corriger, puis `python3 newsletter.py importer cours.json`. La commande répond « Cours lus : 5 sur 5 ». Si elle n'en trouve aucun, la feuille se remplit encore : attends dix secondes et relis-la.

La personne ne veut pas relier Google Drive ? Dis-lui franchement qu'elle n'aura pas de cours tant que ton terminal n'a pas accès à Yahoo, et continue : la newsletter parlera d'actualité. La feuille peut venir plus tard.

## 5. La bibliothèque

`python3 newsletter.py installer --avec chatgpt --feuille ADRESSE_DE_LA_FEUILLE` prépare deux fichiers et la consigne de la tâche :

- `mon-pea-programme.zip` : le programme, à cette version exacte. Grâce à lui, la tâche n'a rien à télécharger ;
- `mon-pea-donnees.json` : les réglages, le portefeuille et la mémoire.

Range-les dans la bibliothèque (« Library », ou « Space » selon le compte), dossier « Mon PEA au quotidien ». Rouvre aussitôt le second et vérifie sa date, `sauvegarde_du` : c'est la preuve que la tâche le retrouvera.

## 6. Le mail de test

`python3 newsletter.py test`, puis envoie `sortie/test.html` avec le plugin Gmail, comme corps HTML. Le mail résume les réglages et dit si les cours arrivent. Demande : « Tu l'as reçu ? Il est bien présenté ? » S'il n'accepte que du texte, envoie `sortie/test.txt` et dis à la personne qu'elle recevra une version sans mise en page.

## 7. Les autorisations

Avec « Always ask », la tâche attendra un accord chaque matin. « Allow all actions » la laisse travailler seule, mais ce droit vaut pour tout ce que le plugin sait faire, pas seulement pour cette newsletter. Il en faut un pour Gmail (envoyer le mail) et un pour Google Drive (lire la feuille de cours, et la compléter quand le portefeuille change). Explique les deux choix et laisse la personne décider. Même ainsi, un contrôle de sécurité d'OpenAI peut bloquer un envoi.

## 8. La tâche planifiée

Après le « oui » au mail de test. La commande de l'étape 5 a donné l'horaire et le fichier de la consigne : recopie-la en entier. Crée la tâche **hors de tout projet**, car une tâche créée dans un projet n'a pas accès aux fichiers. Elle démarre chaque fois dans une nouvelle conversation : tout ce qu'elle sait est dans sa consigne et dans la bibliothèque.

Propose ensuite de la lancer une fois tout de suite. La personne voit sa première newsletter sans attendre, et toi, si la tâche trouve ses fichiers, la feuille et Gmail quand elle est seule.

**Les alertes.** Si elle les veut par le script Google, suis avec elle « Installer le script Google », dans `installation/3-cours-et-alertes.md` : elle seule peut l'autoriser. Le script est dans `google-sheets/alertes.gs`.

Laisse `installation.pieces_jointes` à `false` dans les réglages, sauf si tu as réussi à ouvrir une pièce jointe avec le plugin Gmail.

## Ce qui change par rapport à Claude

| | Ici |
|---|---|
| Où sont les données | Deux fichiers, dans un dossier de la bibliothèque |
| Changer un réglage | « Modifier mes réglages », en bas de chaque mail, ouvre la page avec ses réglages actuels et l'aperçu en direct. Un bouton t'envoie ce qu'elle a changé. Elle peut aussi te le dire, ou répondre au mail |
| Donner des captures, noter un achat | Dans une conversation avec toi, ou en répondant au mail |
| Écouter la newsletter | Pas de lien « Écouter ». Un téléphone sait lire un mail à voix haute, dans ses réglages d'accessibilité |
| Les boutons des mails | Ils préparent un mail que la personne s'envoie, et que ta tâche lit le lendemain |

## Changer quelque chose

La demande vient de la page (« Change ma newsletter… », avec un texte entre accolades) ou d'une phrase (« passe à dix minutes », « j'ai acheté 5 Air Liquide à 172 € »).

1. Prends dans la bibliothèque les deux fichiers du dossier « Mon PEA au quotidien », décompresse le programme et place-toi dans `mon-pea`. Prends toujours la version de la bibliothèque, jamais une copie plus ancienne gardée dans la conversation.
2. `python3 newsletter.py importer mon-pea-donnees.json changements.json`. Le second fichier contient le texte entre accolades, tel quel. Pour une phrase, écris-le toi-même : `{"changements": {"lecture.duree": 10}}`, avec les noms de `questionnaire/questions.json`. Un achat, une vente ou un nouveau portefeuille : suis « Plus tard », dans `AGENTS.md`.
3. La commande dit ce qui a changé, et ce qu'il reste à faire : l'horaire de la tâche (`horaire`) ou la feuille de cours (`feuille`). Fais-le maintenant.
4. `python3 newsletter.py sauvegarder`, puis remplace `mon-pea-donnees.json` dans la bibliothèque. Une seule version doit y rester. Rouvre-la et vérifie sa date.
5. Dis en deux phrases ce qui a changé, et à partir de quel mail.

Pour qu'une nouvelle conversation sache de quoi elle parle, propose de garder `assistant/mon-pea-au-quotidien/SKILL.md` : comme compétence si son compte en a (« Skills », dans Plugins), sinon comme instructions d'un projet ChatGPT nommé « Mon PEA au quotidien ».

## Une nouvelle version

La newsletter prévient quand il y en a une, et la personne te demande de l'installer.

1. Prends le projet dans un nouveau dossier (étape 2). Lis dans `NOUVEAUTES.md` ce qui a changé depuis sa version, dis-le, et attends son accord.
2. Reprends la dernière sauvegarde de la bibliothèque : `importer`, puis `verifier`.
3. S'il n'y a pas encore de feuille de cours, crée-la (étape 4). Son adresse est sinon dans les réglages, `liens.feuille_de_cours`.
4. `python3 newsletter.py installer --avec chatgpt --feuille ADRESSE`. Remplace les deux fichiers de la bibliothèque, puis mets la nouvelle consigne à la place de celle de la tâche. Son horaire ne change pas.

## Si ça bloque

| Ce que tu vois | Pourquoi | Quoi faire |
|---|---|---|
| « Could not resolve host » | Le terminal n'a pas Internet | Le ZIP, par ton navigateur ou par la personne (étape 2). Elle peut aussi l'autoriser : Settings, Data controls, Work network access, « Allow public internet access » |
| « No matching distribution found » | La même chose : `pip` ne joint pas son catalogue | Rien. Le programme n'a besoin d'aucune bibliothèque |
| « Cours lus : 0 sur 5 » | La feuille se remplit encore, ou elle est restée au format Excel | Relis-la dix secondes plus tard. Sinon, recommence l'importation en la convertissant en feuille Google |
| « Yahoo Finance est injoignable » | Pas d'Internet, et pas de feuille de cours importée | Relis la feuille et importe-la avant `preparer` |
| La tâche ne trouve pas la bibliothèque | Elle a été créée dans un projet | Recrée-la hors de tout projet |
| Le mail attend un accord chaque matin | « Always ask » pour Gmail ou Google Drive | Étape 7 |

Rien ne marche ? Le [mode GitHub](4-mode-github.md) se passe d'IA : des cours et des titres de presse, sans explication. Et si la personne veut bien, elle peut [signaler le problème](https://github.com/Tibers22/mon-pea-au-quotidien/issues/new/choose), sans rien de personnel dedans.
