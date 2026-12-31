# Mon PEA au quotidien

Une newsletter de Bourse écrite pour toi, dans ta boîte mail chaque matin avant l'ouverture des marchés.

Tu choisis tes réglages sur une page, un clic les envoie à ton IA, elle installe tout et t'écrit. Si tu as un PEA (plan d'épargne en actions), elle part de tes propres lignes. Sinon, elle parle de l'actualité financière qui t'intéresse. C'est gratuit, et le code est ouvert.

**[Essaie les réglages](https://tibers22.github.io/mon-pea-au-quotidien/)** dans ton navigateur, sans compte et sans rien installer : l'aperçu change en direct.

![Quatre styles de newsletter : la lettre, le terminal sur fond sombre, le quotidien et l'épuré](docs/images/styles.png)

*Aperçus avec des entreprises et des chiffres inventés.*

## Installer

1. **[Règle ta newsletter](https://tibers22.github.io/mon-pea-au-quotidien/)** : le style, les sujets, l'heure, et ton PEA si tu en as un.
2. **Ouvre l'onglet Installer**, puis clique sur « Installer avec Claude » ou « Installer avec ChatGPT ». La demande est déjà écrite, avec tous tes réglages : envoie-la.
3. **Regarde le mail de test.** S'il te convient, dis oui, et ton IA programme la suite.

Rien n'est programmé avant ton accord, et tout peut changer ensuite.

Tu préfères répondre à des questions ? Envoie directement cette phrase, [à Claude](https://claude.ai/new?q=Installe%20ce%20projet%20pour%20moi%20%3A%20https%3A%2F%2Fgithub.com%2FTibers22%2Fmon-pea-au-quotidien.%20Suis%20le%20fichier%20AGENTS.md%20du%20d%C3%A9p%C3%B4t.) ou [à ChatGPT](https://chatgpt.com/?prompt=Installe%20ce%20projet%20pour%20moi%20%3A%20https%3A%2F%2Fgithub.com%2FTibers22%2Fmon-pea-au-quotidien.%20Suis%20le%20fichier%20AGENTS.md%20du%20d%C3%A9p%C3%B4t.) :

> Installe ce projet pour moi : https://github.com/Tibers22/mon-pea-au-quotidien. Suis le fichier AGENTS.md du dépôt.

Avec ChatGPT, prends l'onglet Work si tu en vois un. Sinon, clique sur le nom du modèle et choisis « Medium » ou plus : il lui faut ça pour installer un programme.

| | Claude | ChatGPT | Sans IA, avec GitHub |
|---|---|---|---|
| Il te faut | Un abonnement payant, Gmail et Google Drive | Un abonnement Plus ou au-dessus, Gmail et Google Drive | Un compte GitHub gratuit |
| Ce que tu reçois | Des actualités choisies et expliquées | Pareil | Des chiffres, des titres de presse avec leur lien et une mini-leçon toute prête ([exemple](docs/images/sans-ia.png)) |
| Installer | Un clic depuis la page des réglages | Pareil | Quatre étapes guidées sur [la même page](https://tibers22.github.io/mon-pea-au-quotidien/#sans-ia), dix minutes |
| Changer quelque chose | Sur ta page privée, ou en le demandant | Un lien dans chaque mail ouvre la page sur tes réglages, un bouton envoie tes changements | Sur la page, puis tu recopies |
| Coût en plus | Une petite part de ton abonnement chaque matin | Pareil | Aucun, dans la limite gratuite de GitHub |
| Déjà essayé | Oui : partie seule trois matins de suite, fin décembre 2026 | En partie : installée et programmée le 31 décembre 2026. Les cours par Google Drive datent du même jour et n'ont pas encore servi | En partie : cours et titres de presse relevés par une machine de GitHub le 31 décembre 2026, sans envoyer de mail |

Le détail : [Claude](installation/avec-claude.md), [ChatGPT](installation/avec-chatgpt.md), [GitHub](installation/4-mode-github.md).

**Sans IA, comment ça marche ?** GitHub garde une copie privée du programme et de tes réglages. À ton heure, une de ses machines rassemble les cours et les titres de presse, fabrique ton mail et te l'envoie depuis ta propre boîte. Ton ordinateur peut rester éteint.

## Ton PEA, comme tu peux le donner

Dix captures d'écran, un export Excel, un PDF, une photo, une phrase dictée : tout marche. Les chiffres sont recopiés, puis recoupés (quantité × cours, total affiché, nombre de lignes, lignes de la dernière fois). Quand quelque chose ne colle pas, on te le demande, et « je ne peux pas » est toujours une réponse possible.

![Le tableau de bord a lu trois lignes et signale qu'il en manque une, avec le montant et les réponses possibles](docs/images/lecture.png)

Si on n'en sait pas assez, la newsletter te le dit et fait comme si tu n'avais pas de PEA. Le jour où tu as de meilleures captures, elle recommence à le suivre.

Ensuite, une phrase suffit : « acheté 5 Air Liquide à 172 € ». Le nombre de titres, le prix d'achat moyen et les espèces sont recalculés. Un prix qui paraît faux est demandé, pas enregistré. Les fonds de ta banque, qui ne sont pas cotés en Bourse, comptent aussi, à leur dernier prix connu. Et si ton PEA est tout neuf, commence par ton premier versement : c'est de là que partent les cinq ans.

Au rythme que tu choisis, elle se termine par une question : as-tu acheté ou vendu ? Un bouton suffit pour répondre que rien n'a changé.

![La fin de la newsletter, avec les boutons « Rien n'a changé » et « Mettre à jour mon PEA »](docs/images/rappel.png)

## Ce que tu reçois

- L'essentiel en quelques phrases, puis les actualités : le fait, ce qu'il change, la source et sa date.
- Les indices de la veille, les rendez-vous du jour et une mini-leçon tirée de l'actualité.
- Avec un PEA : sa valeur, le poids de chaque ligne, un graphique de sa progression, les prochains résultats et dividendes de tes lignes, et ce que l'actualité change pour toi.
- Si tu le veux, un bilan le week-end à la place de la newsletter du jour.
- Si tu le veux encore, un mail quand une de tes valeurs bouge fortement en cours de journée.

Une rubrique sans nouvelle intéressante n'apparaît pas. La newsletter se souvient de ce qu'elle a déjà dit, donc elle ne répète pas une actualité : elle en donne la suite. Et si tu préfères l'écouter, un lien ouvre ta page, qui la lit à voix haute.

Certaines choses ne se montrent que le jour où elles servent :

- une date limite pour répondre à ta banque, un prix que tu surveilles, une baisse lente, une action coupée en deux, les cinq ans de ton PEA ;
- le rappel de ton achat régulier, avec de quoi le noter tout de suite ;
- trois questions à poser, juste avant l'appel de ton conseiller ;
- le mois en un coup d'œil : la progression, la meilleure et la moins bonne ligne, les zones, les secteurs et les frais de tes fonds.

![Un jour où tout arrive en même temps : une date limite, un prix surveillé, le point du mois et l'achat régulier](docs/images/certains-jours.png)

## Tout est au choix

Avec Claude, tout se règle sur une page : l'aperçu change en direct et le mail suivant en tient compte. C'est là aussi que tu changes l'heure, que tu demandes une newsletter tout de suite ou que tu arrêtes tout. Avec ChatGPT, « Modifier mes réglages », en bas de chaque mail, ouvre la même page sur tes réglages actuels. Si ta messagerie est reliée, tu peux aussi répondre à la newsletter : « plus court », « pause jusqu'au 5 ». Quatre points de départ évitent de tout régler un par un.

![Le tableau de bord des réglages](docs/images/tableau-de-bord.png)

| | Tu choisis |
|---|---|
| **Le rythme** | Les jours et l'heure, un bilan le samedi ou le dimanche, une pause pendant les vacances |
| **L'apparence** | Quatre styles, n'importe quelle couleur, fond clair ou sombre, aéré ou compact, trois tailles de texte, vert et rouge ou bleu et orange (daltonisme) |
| **La lecture** | De 5 à 20 minutes, débutant ou confirmé, « tu » ou « vous », les sources que tu aimes et celles que tu évites, un lien sous chaque actualité pour en parler avec ton IA, un autre pour écouter |
| **Les sujets** | Une liste à cocher, puis tes propres mots : « plus de semi-conducteurs, moins de politique américaine » |
| **Ton PEA** | Avant ou après l'actualité, avec ou sans montants en euros, le graphique, comparé ou non à un indice, le calendrier, le plafond, le point du mois, le rythme des mises à jour |
| **Tes repères** | Pour chaque valeur : pourquoi tu l'as, le poids que tu vises, un prix à surveiller. C'est toi qui les écris, la newsletter te les rappelle au bon moment |
| **Tes rendez-vous** | L'achat que tu fais chaque semaine, chaque mois ou chaque trimestre, l'appel de ton conseiller |
| **Les alertes** | Le seuil, les baisses seules ou aussi les hausses, les baisses lentes, les grands indices, une à trois vérifications par séance, une règle écrite à froid pour les mauvais jours |

Les alertes peuvent tourner dans tous les cas avec un petit script Google, sans IA ni crédit.

## Quand le projet s'améliore

Ta newsletter te prévient qu'une nouvelle version est sortie et te dit ce qu'elle change. Avec Claude, tu cliques sur « Installer » et elle remplace l'ancienne. Avec ChatGPT, un bouton ouvre la conversation avec la demande déjà écrite. Tes réglages, ton portefeuille et ton historique restent comme ils sont. Tu peux aussi garder ta version, ou couper ces messages.

## Tes données

Ton portefeuille et tes réglages restent dans ton espace : la base privée de ton tableau de bord, ta bibliothèque ChatGPT, ou ta copie privée sur GitHub. Le projet n'a pas de serveur et ne reçoit rien. Le détail est dans [CONFIDENTIALITE.md](CONFIDENTIALITE.md).

## À savoir

- **Ce n'est pas du conseil en investissement.** La newsletter décrit des faits. Elle ne te dit pas d'acheter ou de vendre, et le programme refuse les phrases de ce genre.
- Une IA peut se tromper. Chaque actualité a un lien : ouvre-le avant de prendre une décision.
- Les cours viennent de Google Finance, avec un différé qui peut atteindre vingt minutes. Une alerte n'est pas instantanée : trois vérifications par séance au plus.
- Il n'existe pas de lien automatique avec ta banque. Tu mets ton portefeuille à jour toi-même, et la newsletter te le rappelle. Elle ne te demandera jamais tes identifiants : un mail qui le fait ne vient pas d'elle.
- En français, pour la Bourse de Paris. Pas d'autre langue pour l'instant.

## Où en est le projet

Version 1.2, décembre 2026. Le code est testé (lecture des fichiers, contrôle des portefeuilles, achats et ventes, cours, alertes, garde-fous, mise en page, tableau de bord) et, avec Claude et Gmail, la newsletter est partie seule trois matins de suite, ordinateur éteint.

Reste à éprouver en conditions réelles : une newsletter entière écrite et envoyée par ChatGPT, les vraies captures de chaque courtier (l'essai s'est fait sur des écrans inventés), et les envois du mode GitHub, par mot de passe d'application, Resend ou Brevo. Si quelque chose casse, ou si ça marche chez toi, [dis-le ici](https://github.com/Tibers22/mon-pea-au-quotidien/issues/new/choose), sans tes montants ni ton adresse : la page est publique.

## Pour aller plus loin

- [L'envoi des mails](installation/1-envoi-des-mails.md)
- [Donner ton PEA](installation/2-portefeuille.md)
- [Les cours et les alertes](installation/3-cours-et-alertes.md)
- [Ce que chaque version change](NOUVEAUTES.md)
- [Les choix du projet, avec leurs raisons](DECISIONS.md)
- [Modifier le code](CONTRIBUER.md)

Licence [MIT](LICENSE).
