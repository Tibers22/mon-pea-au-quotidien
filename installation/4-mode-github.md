# Le mode sans IA, avec GitHub

Chaque matin, GitHub lance un petit programme et t'envoie un mail avec tes chiffres, les titres de la presse, chacun avec son lien, et une mini-leçon toute prête. L'actualité n'est pas expliquée, puisqu'aucune IA n'écrit. Le graphique, le bilan de la semaine, la pause, les styles et les prix à surveiller marchent comme avec une IA, et l'agenda annonce les décisions des banques centrales et les jours de fermeture. Il manque ce qu'une IA doit chercher : les résultats et dividendes à venir, les dates limites pour répondre à ta banque, le prix récent d'un fonds qui n'est pas coté. C'est gratuit dans la limite offerte par GitHub, et tu en es loin : deux à quatre heures de calcul par mois, sur les trente-trois offertes aux dépôts privés.

Il y a six étapes, à faire une seule fois. Une IA, même gratuite, peut t'aider : donne-lui ce fichier et elle te guide pas à pas. Elle peut aussi lire les captures d'écran de ton PEA et te préparer le fichier à déposer.

## 1. Ta copie privée

1. Crée un compte sur [github.com](https://github.com).
2. Sur la page du projet, clique sur **Use this template**, puis **Create a new repository**.
3. Choisis **Private**, puis crée.

N'utilise pas « Fork » : la copie resterait publique, et ton portefeuille avec.

## 2. Tes réglages

1. Télécharge `tableau-de-bord/index.html` (ouvre le fichier sur GitHub, puis la flèche vers le bas, « Download raw file ») et ouvre-le dans ton navigateur.
2. Réponds aux questions. Tes réponses restent dans ce navigateur. Dans « Recevoir les mails », choisis avec quoi envoyer : la page affiche les étapes, avec les liens.
3. Si tu veux des alertes, choisis « GitHub Actions » dans l'onglet Alertes : il n'y a alors rien de plus à installer.
4. Onglet Historique, « Copier mes réglages ».
5. Sur GitHub, dans ta copie : `Add file`, `Create new file`. Nomme-le `mes-donnees/reglages.json`, colle, puis `Commit changes`.

## 3. Ton portefeuille (si tu as un PEA)

Dans le dossier `mes-donnees` de ta copie, dépose l'export de ton courtier en l'appelant `portefeuille.xlsx` (ou `.xls`, `.csv`). Si tu as tapé tes lignes dans le tableau de bord, crée plutôt `mes-donnees/portefeuille.json` avec « Copier mon portefeuille ».

**Un seul des deux.** Pour une mise à jour, remplace le fichier.

Tu n'as que des captures ou un PDF ? Donne-les à ton IA avec [redaction/lire-un-portefeuille.md](../redaction/lire-un-portefeuille.md) et demande-lui le contenu de `portefeuille.json`. Pas encore de portefeuille ? Laisse vide : la newsletter fait comme si tu n'avais pas de PEA, et te le rappelle de temps en temps.

Au rythme choisi, la newsletter te demande si quelque chose a changé. Le bouton « Rien n'a changé » ouvre l'onglet Actions de ta copie : `Run workflow`, choisis `rien-na-change`, valide.

Un achat, une vente, un versement ? Pas besoin de refaire ton fichier. Onglet **Actions**, « Noter une opération », `Run workflow` : choisis ce que tu as fait, remplis les cases, valide. La quantité, le prix d'achat moyen et les espèces sont recalculés. Ouvre ensuite l'exécution : le résultat est écrit en haut de la page. S'il y a une question, rien n'est encore enregistré : corrige, ou coche « C'est juste ». Un fichier `portefeuille.json` apparaît alors à côté du tien. Laisse-le : ton prochain export le remplacera.

## 4. Les cours

Suis « Sans IA » dans [Les cours et les alertes](3-cours-et-alertes.md), puis rends la feuille lisible par le programme :

1. Dans la feuille : Fichier, Partager, « Publier sur le Web ».
2. Choisis l'onglet **Cours** et le format **CSV**, puis « Publier ». Copie l'adresse.
3. Sur GitHub : `Settings`, `Secrets and variables`, `Actions`, onglet **Variables**, `New repository variable`. Nom : `FEUILLE_DE_COURS`. Valeur : l'adresse.

Toute personne qui aurait cette adresse verrait la liste de tes valeurs, sans quantité ni montant. L'adresse est longue et impossible à deviner, mais ne la partage pas.

Tu peux sauter cette étape. Le programme demande alors les cours à Yahoo Finance, qui n'offre pas d'accès officiel et refuse parfois de répondre.

## 5. L'envoi

La partie « Recevoir les mails » du tableau de bord te guide pas à pas : colle d'abord l'adresse de ta copie, et les liens ouvrent les bons écrans. Le même guide est dans [L'envoi des mails](1-envoi-des-mails.md). La clé ou le mot de passe se range dans `Settings`, `Secrets and variables`, `Actions`, onglet **Secrets** :

| Avec | Secrets |
|---|---|
| Ta messagerie | `MAIL_MOT_DE_PASSE` |
| Resend | `RESEND_CLE` |
| Brevo | `BREVO_CLE` et `BREVO_EXPEDITEUR` |

## 6. Démarrer

1. Dans l'onglet **Variables**, ajoute `NEWSLETTER_ACTIVE` avec la valeur `oui`.
2. Onglet **Actions** du dépôt : « Newsletter », `Run workflow`, choisis `test`. Le mail arrive à la fin de l'exécution.
3. Recommence avec `newsletter` pour en voir une vraie. Lancée à la main, elle part même un jour où rien n'est prévu.

La suite est automatique. L'heure peut glisser de quelques minutes, parfois plus : GitHub ne garantit pas l'horaire.

## Changer un réglage

Modifie-le dans le tableau de bord, puis remplace le contenu de `mes-donnees/reglages.json`. Sur un autre ordinateur, ouvre l'onglet Historique et « Reprendre des réglages copiés » pour repartir de ce fichier. Les jours, le bilan et la pause sont dans les réglages. L'heure d'envoi se règle à part, dans `.github/workflows/newsletter.yml`. Le tableau de bord te donne la ligne à y mettre.

## Installer une nouvelle version

La newsletter te prévient quand il y en a une, avec ce qu'elle change et un bouton. Il ouvre « Installer la nouvelle version », dans l'onglet **Actions** de ta copie : clique sur `Run workflow`, puis valide. Le programme est remplacé. Tes réglages, ton portefeuille, ton journal et ton heure d'envoi restent comme ils sont.

GitHub interdit à un robot de toucher aux automatisations. Si l'une d'elles a changé, l'exécution te dit laquelle recopier à la main, en haut de la page.

## Arrêter

Mets `non` dans la variable `NEWSLETTER_ACTIVE`, ou supprime ta copie.

## En cas de panne

GitHub t'écrit quand une exécution échoue. Ouvre l'onglet **Actions**, puis l'exécution en rouge : le programme dit en français ce qui manque.
