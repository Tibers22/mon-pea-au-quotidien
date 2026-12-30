# Les cours et les alertes

## La feuille de cours

Les cours viennent d'une feuille Google Sheets qui les demande à Google Finance. Elle ne contient que des noms et des codes : ni quantité, ni prix d'achat.

**Avec ton IA**, elle la crée et la tient à jour. Tu n'as rien à faire.

**Sans IA** :

1. Télécharge [`google-sheets/feuille-de-cours.xlsx`](../google-sheets/feuille-de-cours.xlsx) et dépose-le dans [Google Drive](https://drive.google.com).
2. Ouvre-le, puis Fichier, « Enregistrer au format Google Sheets ». Les cours se remplissent en quelques secondes.
3. Dans l'onglet « Cours », remplis les cases jaunes à partir de la ligne 10 : le nom, le code, et le groupe (`portefeuille`, `suivi`, ou `comparaison` pour l'indice auquel tu compares ton PEA). Une valeur cotée dans une autre monnaie demande une ligne de plus, pour le taux de change : `CURRENCY:DKKEUR`, groupe `change`, pour des couronnes danoises. L'onglet Installer de la [page des réglages](https://tibers22.github.io/mon-pea-au-quotidien/#installer) te donne toutes ces lignes à copier.

Les cours ont un différé qui peut atteindre vingt minutes. Un cours introuvable affiche « n/d » : vérifie le code. La feuille ne reçoit rien des Bourses d'Oslo, de Prague, de Budapest, de Dublin et d'Athènes : pour une valeur cotée là-bas, prends la cotation de Francfort, en euros, quand elle existe (`FRA:DNQ` pour Equinor).

## Les alertes

Tu reçois un mail si une de tes valeurs perd plus que ton seuil (5 % par défaut) par rapport à la clôture de la veille. Deux options en plus, coupées au départ : prévenir aussi des hausses, et prévenir quand un grand indice perd 3 % ou plus dans la journée. Pendant une pause, aucune alerte ne part.

Tu peux aussi noter :

- **un prix à surveiller.** Tu es prévenu quand le cours passe dessous, ou dessus, même s'il n'a bougé que de 1 % ce jour-là ;
- **ta raison d'avoir cette valeur.** L'alerte te la rappelle ;
- **ta règle pour les mauvais jours**, écrite à froid, comme « j'attends deux jours avant d'agir ». Elle revient dans l'alerte, avec tes mots.

Une baisse lente échappe à ces alertes : 2 % par jour pendant deux semaines, ça n'atteint jamais 5 %. La newsletter s'en charge. Elle te le dit quand une ligne a perdu 15 % depuis son plus haut des trois derniers mois.

Trois moyens de surveiller :

| | Crédit d'IA | À installer |
|---|---|---|
| **Un script Google** (conseillé) | Aucun | Un copier-coller, une fois |
| **GitHub** | Aucun | Rien, si tu es en mode GitHub : c'est réglé d'office |
| **Ton IA** | Un peu à chaque passage | Rien |

Une alerte ne part que si le cours date du jour et de moins de deux heures, et une seule fois par valeur et par jour. Au-delà de 30 % de variation, le script se tait : c'est presque toujours une division du titre ou une erreur de cours.

Ce mail est écrit par un script. Il ne connaît pas la cause du mouvement, il te donne un lien pour la chercher. Avec ton IA, la newsletter du lendemain y revient.

### Installer le script Google

1. Dans le tableau de bord, onglet Alertes, clique sur « Copier le script ». Sinon, copie le contenu de [`google-sheets/alertes.gs`](../google-sheets/alertes.gs).
2. Dans ta feuille de cours : Extensions, Apps Script.
3. Efface le texte affiché, colle le script, enregistre.
4. En haut, choisis la fonction `activer`, puis « Exécuter ».
5. Google demande une autorisation et prévient que l'application n'est pas validée. C'est normal : c'est ton propre script, et tu peux le lire en entier. Clique sur « Paramètres avancés », puis « Accéder ».
6. Un mail arrive. Il dit que la surveillance est en route, ou ce qui manque.

Le script lit ta feuille et t'écrit. Il ne fait rien d'autre. Il t'écrit toujours depuis ton compte Google, même si la newsletter part par Resend ou Brevo.

**Tourne-t-il vraiment ?** L'onglet Alertes du tableau de bord dit combien de valeurs sont surveillées et quand le script est passé pour la dernière fois. Sans tableau de bord, regarde sous les réglages, dans l'onglet « Alertes » de la feuille.

**Tes réglages** (seuil, sens des mouvements, nombre de passages, pause, adresse, règle, prix à surveiller) sont dans l'onglet « Alertes » de la feuille. Ton IA les recopie du tableau de bord à chaque newsletter. Sans IA, change-les directement dans la feuille.

**Arrêter** : exécute `desactiver`, ou mets « non » dans la case « Alertes actives ». Pour revoir le mail d'exemple, exécute `tester`.
