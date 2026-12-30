# Donner ton PEA

Donne-le comme tu peux. Tout marche, et tu peux changer de façon à chaque fois.

| Tu as | Fais |
|---|---|
| L'application de ta banque | Des captures d'écran de la liste de tes lignes, autant qu'il en faut |
| Un export Excel, CSV ou XLS | Donne le fichier. Les colonnes sont reconnues toutes seules |
| Un relevé en PDF ou sur papier | Donne le PDF ou une photo à ton IA |
| Rien de tout ça | Écris ou dicte : « 15 Air Liquide achetées 170 €, 40 TotalEnergies » |

Tu le donnes à ton IA dans la conversation, ou dans l'onglet Portefeuille du tableau de bord si tu en as un.

## De bonnes captures

- Ouvre ton PEA, puis « Mes positions » ou « Portefeuille », et fais défiler la liste en entier.
- Fais se recouvrir un peu les captures : une ligne vue deux fois n'est comptée qu'une fois.
- Prends aussi **le total** ou le nombre de lignes. C'est lui qui prouve qu'il ne manque rien.
- Vérifie qu'on voit la quantité (« Qté » ou « titres »). Certaines applications la montrent seulement dans le détail de chaque ligne.
- Le prix d'achat (« PRU ») est facultatif. Sans lui, pas de plus-value affichée.
- Cache ton nom et ton numéro de compte. Ils ne servent à rien ici.

## Ce qui est vérifié

Les chiffres sont recopiés, puis recoupés : quantité × cours = valeur, somme des lignes = total affiché, nombre de lignes, lignes de la dernière fois. Quand quelque chose ne colle pas, on te le demande, avec toujours une issue : envoyer autre chose, corriger, dire que c'est normal, ou dire que tu ne peux pas.

Rien n'est enregistré avant que tu aies vu les lignes lues.

## S'il manque quelque chose

| Ce qu'on sait | Ce que fait la newsletter |
|---|---|
| Presque tout | Elle suit ce qui est connu, et rappelle chaque jour ce qui manque |
| Les noms, pas les quantités | Elle suit les cours et l'actualité de tes valeurs, sans aucun montant |
| La valeur de chaque ligne, pas la quantité | Avec ton accord, elle estime la quantité avec le cours du jour, et le dit |
| Trop peu | Elle le dit, et fait comme si tu n'avais pas de PEA |

C'est toi qui choisis en dernier. Et ce n'est jamais définitif : le jour où tu as de meilleures captures, donne-les et le suivi reprend.

## Mettre à jour

Au rythme choisi (chaque semaine, toutes les deux semaines, chaque mois ou chaque trimestre), la newsletter se termine par une question : as-tu acheté ou vendu ? Deux boutons :

- **Rien n'a changé** : c'est noté, tu n'as rien à renvoyer.
- **Mettre à jour mon PEA** : donne des captures, un fichier, ou écris seulement ce qui a changé.

Tu peux aussi le faire n'importe quand, sans attendre la question. Les cours, eux, se mettent à jour chaque jour sans toi.

**Un achat, une vente, un versement, un dividende : une phrase suffit.** « Acheté 5 Air Liquide à 172 € », à ton IA, en réponse à la newsletter ou sur ta page. Le nombre de titres, le prix d'achat moyen et les espèces sont recalculés. Un prix étrange, une vente de plus de titres que tu n'en as, la même phrase envoyée deux fois : on te demande avant de noter.

Une erreur ? Les six dernières versions sont gardées. « Revenir à une version précédente » est dans le tableau de bord, ou demande-le à ton IA.

## Les cas particuliers

- **Un PEA tout neuf.** « Je viens d'ouvrir mon PEA, j'ai versé 5 000 € » : la date et le montant sont notés, le plafond et les cinq ans sont suivis. Avant ton premier achat, la newsletter parle de l'actualité et des valeurs que tu surveilles.
- **Un fonds de ta banque.** Il n'est pas coté en Bourse, mais il compte quand même, à son dernier prix connu. Ton IA cherche un prix plus récent de temps en temps, et la newsletter dit de quel jour il date.
- **Une action cotée en couronnes ou en zlotys.** Elle est convertie en euros au taux du jour.
- **Une action coupée en deux.** Le cours est divisé par deux du jour au lendemain, et ce n'est pas une chute. La newsletter le remarque, met la ligne de côté et te demande combien de titres tu as maintenant.

## Les codes de cotation

Pour suivre un cours, il faut un code comme `EPA:TTE` (TotalEnergies à Paris). Il se remplit tout seul pour une cinquantaine de valeurs : le CAC 40 et les ETF les plus répandus dans les PEA. Pour les autres, ton IA le cherche. À la main : tape le nom de la valeur dans [Google Finance](https://www.google.com/finance/) et lis le code affiché. `TTE:EPA` sur Google Finance s'écrit `EPA:TTE` ici.

## Ton courtier n'est pas reconnu ?

[Dis-le ici](https://github.com/Tibers22/mon-pea-au-quotidien/issues/new/choose), avec **la ligne de titres du fichier seulement**, sans tes montants : la page est publique. Un mot à ajouter dans `donnees/colonnes.json` suffit presque toujours.
