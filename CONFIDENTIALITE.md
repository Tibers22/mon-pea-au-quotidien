# Tes données

Le projet n'a ni serveur, ni compte, ni statistiques. Personne ne reçoit tes données par son intermédiaire, et ses auteurs ne savent pas que tu l'utilises. Voici où elles se trouvent selon le mode.

## Avec ton IA

| Donnée | Où elle est | Qui la voit |
|---|---|---|
| Réglages, portefeuille et ses six dernières versions, historique, texte des anciennes newsletters | Avec Claude, la base du tableau de bord, sur ton compte. Avec ChatGPT, un fichier de ta bibliothèque | Toi et ton IA. Même si tu partages la page, les autres ne voient pas ces données |
| Captures d'écran, photos, PDF | Dans la conversation où tu les donnes. Déposées dans le tableau de bord, elles partent vers Claude pour être lues et la page n'en garde aucune copie | Toi et ton IA |
| Noms et codes de tes valeurs | Ta feuille de cours, dans ton Google Drive. Avec les alertes, elle contient aussi tes prix à surveiller, tes raisons et ta règle | Toi. Aucune quantité, aucun prix d'achat |
| Adresse mail | Le tableau de bord, et la feuille de cours si tu actives les alertes | Toi |
| Mot de passe ou clé d'envoi | Il n'y en a pas : la newsletter part du Gmail relié à ton IA | Personne |

Avant d'envoyer une capture, cache ton nom et ton numéro de compte : ils ne servent à rien ici.

La tâche du matin cherche dans ta boîte seulement les messages que tu t'es envoyés à propos de la newsletter. Ton IA, elle, a les droits que tu as donnés au connecteur : regarde-les dans ses réglages.

Avec Claude, ta page peut faire quatre choses en ton nom, quand tu cliques : changer l'heure de ta tâche planifiée, la lancer ou l'arrêter, t'envoyer un mail de test et se remplacer par une nouvelle version. Claude te demande ton accord la première fois.

Ton IA lit ton portefeuille pour écrire la newsletter, mais le résumé qu'on lui donne ne contient ni montant ni nombre de titres : le nom des lignes, leur poids, leur variation, et ta raison de les avoir si tu l'as écrite. Les conditions de son éditeur s'appliquent donc : regarde dans tes réglages si tes conversations servent à l'entraînement.

## Quand tu l'écoutes

C'est la voix de ton navigateur qui lit. La page choisit une voix installée sur ton appareil quand il y en a une : le texte n'en sort pas. À défaut, certaines voix de Chrome et d'Edge sont des services en ligne, et le texte lu passe alors par l'éditeur du navigateur.

## Les nouvelles versions

À chaque newsletter, le programme lit la page [NOUVEAUTES.md](NOUVEAUTES.md) de ce projet, sur GitHub, pour savoir s'il y a du nouveau. Il n'envoie rien sur toi. Si tu préfères qu'il ne regarde pas, coupe « Me prévenir d'une nouvelle version », dans « Recevoir les mails ». Une nouvelle version ne s'installe qu'avec ton accord.

## Avec GitHub

Tes réglages, ton portefeuille et le journal sont dans ta copie du projet. **Elle doit être privée.** Le programme refuse de démarrer si elle est publique. Une copie faite avec le bouton « Fork » reste publique : utilise « Use this template ». Ta clé ou ton mot de passe d'envoi va dans les secrets de cette copie, que GitHub ne montre plus ensuite.

Pour trouver des titres de presse, le script interroge Google Actualités avec le nom de tes valeurs, sans dire que tu les possèdes. Sans feuille de cours, il demande les cours à Yahoo Finance.

## Les services que tu choisis

- **Resend ou Brevo**, en mode GitHub, voient passer le contenu de tes mails, comme toute messagerie.
- **Google** connaît les valeurs de ta feuille de cours.

## Tout effacer

1. Tableau de bord, onglet Historique, « Tout effacer ». Avec Claude, ce bouton arrête aussi la tâche planifiée. Avec ChatGPT, supprime le dossier « Mon PEA au quotidien » de ta bibliothèque et les conversations où tu as donné des captures.
2. Supprime les tâches planifiées de ton IA, puis la page elle-même.
3. Supprime la feuille de cours dans Google Drive. Son script disparaît avec elle.
4. Avec GitHub, supprime ta copie du projet.
5. Supprime la clé chez Resend ou Brevo, ou le mot de passe d'application chez Google.
