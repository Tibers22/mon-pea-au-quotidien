# Le mode sans IA, avec GitHub

GitHub est un site gratuit qui garde des programmes et sait les lancer à heure fixe. Dans ce mode, tu y as une copie privée de ce projet, avec tes réglages dedans. Le reste se passe sans toi :

1. Chaque heure, une machine de GitHub lit tes réglages. Si ce n'est pas le moment, elle s'arrête là.
2. À ton heure, elle demande les cours à Yahoo Finance et les titres du jour à Google Actualités.
3. Elle fabrique ton mail et te l'envoie depuis ta propre boîte.
4. Elle note dans ta copie ce qu'elle t'a envoyé, pour ne pas te le redonner.

Ton ordinateur peut rester éteint. Il ne faut aucun abonnement.

<img src="../docs/images/sans-ia.png" width="340" alt="Une newsletter sans IA : les indices, la valeur du PEA, un graphique, les lignes, des titres de presse avec leur source et une mini-leçon">

*Entreprises, journaux et chiffres inventés.*

Ce que tu perds sans IA : l'actualité n'est pas expliquée, tu reçois des titres de presse avec leur lien. Et personne ne cherche pour toi les prochains résultats et dividendes, les dates limites pour répondre à ta banque ou le prix récent d'un fonds qui n'est pas coté. Le graphique, le bilan de la semaine, la pause, les styles, les alertes et les prix à surveiller marchent comme avec une IA.

## Installer, en quatre étapes

**Le plus simple est de te laisser guider** : ouvre la [page des réglages](https://tibers22.github.io/mon-pea-au-quotidien/), choisis ce que tu veux, puis va dans l'onglet Installer, « Sans IA, avec GitHub », « Voir les étapes ». Ses boutons ouvrent chaque fois le bon écran et copient ce qu'il faut y coller. Compte dix minutes, une seule fois.

Voici les mêmes étapes, si tu veux les suivre à la main ou savoir ce que font les boutons.

### 1. Ta copie

1. Crée un compte sur [github.com](https://github.com) si tu n'en as pas.
2. [Ouvre cet écran déjà rempli](https://github.com/new?template_owner=Tibers22&template_name=mon-pea-au-quotidien&name=ma-newsletter&visibility=private), vérifie que **Private** est choisi, puis clique sur **Create repository**.

N'utilise pas « Fork » : la copie resterait publique, et ton portefeuille avec. Si ça arrive quand même, le programme refuse de travailler et te le dit.

### 2. De quoi t'écrire

Ta copie a besoin d'une clé pour envoyer un mail depuis ta boîte. Avec Gmail, c'est un [mot de passe d'application](https://myaccount.google.com/apppasswords) : seize lettres, à part de ton vrai mot de passe, que tu peux supprimer quand tu veux.

Dans ta copie, ouvre `Settings`, `Secrets and variables`, `Actions`, puis **New repository secret**. Mets `MAIL_MOT_DE_PASSE` dans « Name » et colle les seize lettres dans « Secret ». GitHub ne montre plus jamais ce que tu y as mis.

Tu n'as pas Gmail, Yahoo ou iCloud ? [L'envoi des mails](1-envoi-des-mails.md) explique comment passer par Resend ou Brevo.

### 3. Ton portefeuille, si tu as un PEA

Dans ta copie, ouvre le dossier `mes-donnees`, puis `Add file`. Deux possibilités, **une seule à la fois** :

- `Upload files` : dépose le fichier de ton courtier, renommé `portefeuille.xlsx` (ou `.xls`, `.csv`) ;
- `Create new file` : nomme-le `portefeuille.json` et colle ce que donne le bouton « Copier mon portefeuille » de la page des réglages.

Tu n'as que des captures ou un PDF ? N'importe quelle IA, même gratuite, peut les lire : donne-lui [ce fichier](../redaction/lire-un-portefeuille.md) et demande-lui le contenu de `portefeuille.json`. Et si tu n'as rien sous la main, saute l'étape : la newsletter fait comme si tu n'avais pas de PEA.

### 4. Tes réglages

Toujours dans `mes-donnees` : `Create new file`, nomme-le `reglages.json`, colle ce que donne « Copier mes réglages », puis clique deux fois sur **Commit changes**.

C'est ce geste qui met tout en route. Un mail de test part aussitôt, suivi de ta première newsletter : compte trois minutes. Ensuite, elle arrive toute seule.

## Et ensuite

| Tu veux | Fais ceci |
|---|---|
| Changer un réglage, même l'heure ou les jours | Change-le sur la page des réglages, puis remplace le contenu de `mes-donnees/reglages.json`. Un mail de test te confirme le changement |
| Noter un achat, une vente, un versement | Onglet **Actions**, « Noter une opération », `Run workflow`. La quantité, le prix moyen et les espèces sont recalculés. Ouvre l'exécution pour lire le résultat : s'il y a une question, rien n'est encore enregistré |
| Dire que rien n'a changé dans ton PEA | Le bouton de la newsletter ouvre « Newsletter » : `Run workflow`, choisis `rien-na-change` |
| Recevoir une newsletter tout de suite | Le même écran, avec `newsletter` |
| Installer une nouvelle version | La newsletter te prévient et son bouton ouvre le bon écran : `Run workflow`. Tes données ne bougent pas |
| Tout arrêter | `Settings`, tout en bas, « Delete this repository ». Pour une pause, mets une date de reprise dans les réglages |

La page des réglages se souvient de tes choix dans le navigateur où tu les as faits. Sur un autre appareil, colle d'abord le contenu de `reglages.json` dans « Reprendre des réglages copiés ».

Quand tu notes une opération, un fichier `portefeuille.json` apparaît à côté du fichier de ton courtier. Laisse-le : ton prochain export le remplacera.

## L'heure

GitHub passe une fois par heure, de 5 h 12 à 22 h 12. Ta newsletter part au passage le plus proche de l'heure choisie, donc une demi-heure plus tôt ou plus tard au maximum, plus le retard de GitHub, qui ne garantit pas l'horaire. Demandée avant l'ouverture de la Bourse, elle ne part pas après ; demandée après la clôture, elle attend les derniers cours. Si un passage échoue, les deux suivants réessaient.

Tu veux une heure précise ? Dans `.github/workflows/newsletter.yml`, remplace la ligne `cron` par la tienne, par exemple `"30 6 * * *"` pour 6 h 30. Le programme suit alors cette ligne.

## Ce que ça coûte

Rien, tant que tu restes dans la limite offerte par GitHub aux dépôts privés : environ trente-trois heures de calcul par mois. Ces passages en utilisent une dizaine.

## Des cours plus sûrs

Yahoo Finance n'offre pas d'accès officiel et refuse parfois de répondre. Une feuille Google Sheets peut prendre sa place :

1. Suis « Sans IA » dans [Les cours et les alertes](3-cours-et-alertes.md) pour créer la feuille. L'onglet Installer de la page des réglages te donne les lignes à y mettre.
2. Dans la feuille : Fichier, Partager, « Publier sur le Web ». Choisis l'onglet **Cours** et le format **CSV**, publie, puis copie l'adresse.
3. Dans ta copie sur GitHub : `Settings`, `Secrets and variables`, `Actions`, onglet **Variables**, `New repository variable`. Nom : `FEUILLE_DE_COURS`. Valeur : l'adresse.

Toute personne qui aurait cette adresse verrait la liste de tes valeurs, sans quantité ni montant. Elle est longue et impossible à deviner, mais ne la partage pas.

## Si rien n'arrive

GitHub t'écrit quand une exécution échoue. Ouvre l'onglet **Actions**, puis la ligne en rouge : ce qu'il faut corriger est écrit en français sur la page. Corrige, puis relance avec `Run workflow`. Pense aussi à regarder dans les spams.

Après une nouvelle version, GitHub interdit à un robot de toucher aux fichiers d'automatisation. Si l'un d'eux a changé, l'exécution te dit lequel recopier à la main.
