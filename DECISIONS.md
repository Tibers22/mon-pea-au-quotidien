# Les choix du projet

Ce qui a été tranché, et pourquoi. Les limites et tarifs ont été vérifiés entre le 23 et le 31 décembre 2026 : ils peuvent changer.

## Les cours : Google Finance, par une feuille Google Sheets

Il fallait une source gratuite, sans compte développeur, qui connaisse les valeurs d'un PEA. [GOOGLEFINANCE](https://support.google.com/docs/answer/3093281) a répondu pour les 40 valeurs du CAC 40, 10 ETF courants des PEA et 5 indices, avec le bon nom à chaque fois. Le différé peut atteindre vingt minutes.

Hors de Paris, un essai du 24 décembre a donné les cours d'Amsterdam, Bruxelles, Lisbonne, Francfort, Milan, Madrid, Vienne, Helsinki, Stockholm, Copenhague, Varsovie et Reykjavik. Rien ne vient d'Oslo, de Prague, de Budapest, de Dublin ni d'Athènes : il faut alors passer par la cotation de Francfort.

La solution de secours est [yfinance](https://github.com/ranaroussi/yfinance), pour ceux qui n'ont pas de compte Google. Elle lit Yahoo Finance sans accès officiel, pour un usage personnel, et peut s'arrêter du jour au lendemain. Le 31 décembre 2026, elle a donné 8 cours sur 8 à une machine de GitHub.

Un cours sans date, trop ancien ou qui bouge de plus de 30 % est marqué comme douteux. Il n'entre pas dans les totaux et ne déclenche pas d'alerte.

## Lire un portefeuille : l'IA recopie, le programme vérifie

Une IA lit bien une capture d'écran, mais elle peut prendre un 1 pour un 7, et elle ne sait pas qu'il manque la troisième capture. Elle a donc interdiction de calculer ou de compléter : elle recopie ce qu'elle voit, avec ses doutes. Le programme recoupe ensuite. Quantité × cours doit donner la valeur affichée, et la somme des lignes le total. Un chiffre qui ne colle pas devient une question, sauf quand trois autres chiffres désignent la même erreur : il est alors corrigé, et c'est dit.

Essai du 24 décembre 2026 : Claude a relu cinq écrans inventés, dont une photo de travers et une liste avec une notification par-dessus. Quarante lignes, aucun chiffre faux, et le nom caché par la notification a été demandé au lieu d'être deviné. Ce ne sont pas les vrais écrans des courtiers : c'est le prochain essai à faire.

Un suivi faux est pire que pas de suivi. En dessous de la moitié du PEA, le programme propose de faire comme si la personne n'en avait pas. Entre les deux, il suit ce qui est connu et le rappelle dans chaque newsletter. La personne a le dernier mot, et les six dernières versions sont gardées.

## Un achat en une phrase : l'IA comprend, le programme calcule

« Acheté 5 Air Liquide à 172 € ». L'IA traduit la phrase, et le programme fait le reste : prix d'achat moyen, espèces, plus-value d'une vente, plafond des versements. Il refuse de vendre plus de titres qu'il n'y en a. Il demande avant d'écrire quand le prix s'écarte de plus de 30 % du dernier cours, quand il ressemble au total de la ligne, ou quand la même phrase arrive deux fois. Revenir à une version précédente annule l'opération et ce qu'elle avait changé.

## Tout le PEA doit compter

Un fonds de banque n'a pas de cours en Bourse. Le laisser de côté faussait le total et le poids de toutes les autres lignes. Il compte donc à son dernier prix connu, celui du relevé ou celui que l'IA trouve sur le site de la société de gestion, et le mail en donne la date. Une action en devise est convertie au taux du jour.

Un cours divisé par un nombre rond d'un jour à l'autre ressemble à une chute de 50 %. C'est presque toujours une division du titre. La ligne est mise de côté le temps de vérifier : une fausse chute fait plus de dégâts qu'une ligne absente un jour ou deux.

## « À noter » : le jour où ça compte

Chaque option de plus aurait allongé la newsletter. Celles-ci se taisent presque toujours : une date limite, un prix surveillé, une baisse lente, un poids qui dérive ou les cinq ans du plan apparaissent le jour venu, une fois, et cinq au plus à la fois.

Les dates limites sont là à cause d'un cas raconté par le médiateur de l'AMF : des droits de souscription laissés sans réponse [ont disparu du PEA sans rien rapporter](https://www.amf-france.org/fr/le-mediateur-de-lamf/journal-de-bord-du-mediateur/dossiers-du-mois/propos-de-la-disparition-dune-ligne-de-valeur-dans-un-pea-comment-mieux-comprendre-le-fonctionnement). Une banque peut aussi [demander la réponse avant la date officielle](https://www.amf-france.org/fr/le-mediateur/journal-de-bord-du-mediateur/dossiers-du-mois/droit-preferentiel-de-souscription-bien-informer-les-investisseurs-meme-non-actionnaires). Le mail le rappelle à chaque fois.

Les prix à surveiller, les poids visés et la règle des mauvais jours viennent de la personne. Le programme n'en propose jamais : ce serait un conseil.

## Écouter

La voix est celle du navigateur. Fabriquer un fichier audio aurait demandé un service de plus, une clé et des crédits. En échange, il faut toucher un bouton : un navigateur ne parle pas sans un geste de la personne.

## Claude et ChatGPT : deux chemins, un seul programme

Le programme ne connaît aucune IA. Il lit et écrit des fichiers, et chaque assistant les garde à sa façon : une base privée pour Claude, un fichier dans la bibliothèque pour ChatGPT. Passer de l'un à l'autre, c'est déplacer ce fichier.

Pour ChatGPT, ce qui a compté :
- Il faut les outils de Work, donc un abonnement Plus : sans eux, pas de programme.
- Son terminal n'a pas toujours Internet. C'est [un réglage du compte](https://learn.chatgpt.com/docs/sandboxing), et dans l'application pour ordinateur il arrive que [rien ne passe même quand il est activé](https://github.com/openai/codex/issues/57856). Le premier essai, le 31 décembre 2026, est tombé dessus : ni `git clone`, ni `pip`, ni Yahoo. Tout ce qui compte passe donc ailleurs : le programme est rangé dans la bibliothèque, il n'a besoin d'aucune bibliothèque Python, et les cours arrivent par le plugin Google Drive, comme avec Claude.
- Une tâche planifiée créée dans un projet [n'a pas accès aux fichiers](https://help.openai.com/en/articles/10291617-scheduled-tasks-in-chatgpt), et une action comme l'envoi d'un mail peut la mettre en attente d'un accord.
- Les [compétences](https://help.openai.com/en/articles/20001066-skills-in-chatgpt) ne sont pas ouvertes à tous les comptes, d'où le projet « Mon PEA au quotidien » proposé à la place.

**Des réglages sur une page, sans page à héberger.** Un « Site » ChatGPT peut être privé et garder des données, mais [sa documentation](https://learn.chatgpt.com/docs/sites/data-and-connections) ne dit pas comment une tâche planifiée les lirait, et c'est une deuxième page à écrire et à entretenir. Le plus simple marche mieux : chaque mail contient un lien vers la page ouverte à tous, avec les réglages actuels dans la fin de l'adresse, celle que le navigateur garde pour lui. La personne change ce qu'elle veut avec l'aperçu en direct, et un bouton ouvre ChatGPT avec ses changements, eux seulement. Rien n'est stocké nulle part. En échange, ce n'est pas instantané comme avec Claude : il faut envoyer le message.

Les liens vers Claude et ChatGPT remplissent la zone de message sans l'envoyer. Ce comportement [a été observé](https://dev.to/davidgomezdev/how-to-open-chatgpt-claude-gemini-perplexity-and-mistral-with-a-prompt-from-a-link-tested-5db), il n'est pas garanti par les deux éditeurs : la demande est donc toujours copiée en même temps. Pour ChatGPT, c'est `?prompt=` et non `?q=`, qui envoie tout seul quand on n'est pas connecté.

## « Rien n'a changé », en un bouton

Le lien du mail contient la date de la newsletter. Rouvrir un vieux message ne peut donc pas confirmer une date plus récente. Sans tableau de bord, le bouton prépare un mail que la personne s'envoie. La tâche du matin ne lit que ses messages **envoyés** : quelqu'un qui imiterait son adresse n'y apparaît pas. Et un message ne peut demander que cinq choses : confirmer, raconter une opération, mettre à jour le PEA, changer un réglage qui existe, dire ce qu'elle veut en plus ou en moins.

## Le portefeuille : chez la personne, jamais chez nous

Avec Claude, il est dans la base privée du tableau de bord, lisible par son propriétaire seulement. Avec ChatGPT, il est dans sa bibliothèque de fichiers. Avec GitHub, il est dans une copie privée du projet, et le programme refuse de travailler si elle est publique. Un fichier dans la feuille de cours aurait été plus simple, mais il aurait fallu y mettre les quantités.

## Qui réveille quoi

- **La newsletter** : une tâche planifiée de l'IA, seule capable de choisir et d'expliquer l'actualité.
- **Les alertes** : un script Google ou GitHub. Comparer deux nombres ne demande pas d'IA, donc pas de crédit.
- **Sans IA** : GitHub Actions, un passage par heure. L'horaire suit l'heure de Paris, mais [GitHub peut le retarder, et même sauter un passage](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).

Un seul passage par jour, à l'heure exacte, aurait coûté moins cher. Mais il aurait fallu changer l'heure dans un fichier technique, et un passage sauté aurait fait perdre la newsletter du jour. Avec un passage par heure, l'heure est un réglage comme les autres et les deux passages suivants rattrapent une panne. Le prix : une demi-heure d'écart au plus, et un tiers environ de ce que GitHub [offre chaque mois](https://docs.github.com/en/billing/concepts/product-billing/github-actions) aux dépôts privés.

L'IA n'écrit que du texte, dans un fichier. Le programme fait les chiffres, les contrôles et la mise en page. C'est moins de crédits, un mail identique d'un jour à l'autre, et aucun chiffre du portefeuille recopié par une IA.

## L'envoi : Gmail avec une IA, trois modes sans

Avec Claude ou ChatGPT, la newsletter part du Gmail relié à l'assistant. Une tâche planifiée de Claude n'a pas accès aux sites de Resend et de Brevo : la demande est bloquée avant de partir (essai du 28 décembre 2026). La page ne les propose donc pas, au lieu d'offrir un choix qui ne marcherait pas.

Sans IA, avec GitHub :

- **Sa messagerie** avec un mot de passe d'application, pour Gmail, Yahoo et iCloud.
- **Resend** pour quelqu'un qui n'a pas de nom de domaine : l'adresse d'essai `onboarding@resend.dev` écrit à l'adresse du compte, et à elle seule. C'est exactement ce qu'il faut ici.
- **Brevo** pour quelqu'un qui a son domaine. Sans domaine, Brevo prévient que les expéditeurs Gmail, Yahoo ou Outlook risquent le rejet ou les spams.

## La page commande la tâche planifiée

Une tâche qui tourne seule ne peut pas changer son propre horaire : Claude le refuse, puisque personne n'est là pour dire oui. C'est donc la page qui le fait, au moment où la personne choisit une autre heure. Même chose pour l'arrêter, la reprendre ou en demander une tout de suite. Si Claude refuse, la page dit pourquoi et garde un bouton pour réessayer, et la newsletter du lendemain le rappelle.

## Une nouvelle version : prévenir, jamais installer en douce

La tâche garde la version installée, dans la base ou la bibliothèque de la personne, et vérifie son empreinte chaque matin avant de s'en servir. Un changement dans ce dépôt ne peut donc rien changer chez quelqu'un sans son accord, même si le compte qui le publie était piraté.

Quand une version sort, la newsletter le dit, avec ce qu'elle change, puis une fois par semaine au plus. La tâche télécharge les fichiers sans les exécuter et les range dans la base de la personne. Un clic sur « Installer » vérifie leurs empreintes, change la consigne de la tâche, range le nouveau programme, puis remplace la page. Si un fichier manque ou s'il est abîmé, rien ne change.

En mode GitHub, la même chose se fait avec une automatisation à lancer à la main. GitHub interdit à un robot de toucher aux automatisations elles-mêmes. Elles contiennent donc le moins possible : toutes les décisions sont dans le programme, qui lui se remplace.

## La page d'essai : la vraie, pas une démonstration

Une page de démonstration à part aurait vieilli de son côté. Celle qui est ouverte à tous est donc la page des réglages, la même que chez Claude, sans rien derrière. Quand elle n'est reliée à aucune IA, l'onglet Historique laisse la place à un onglet Installer. Ce qu'on y a choisi n'est pas perdu : un clic ouvre Claude ou ChatGPT avec une demande qui contient tout, et le mode sans IA s'installe entièrement depuis cette page.

Au premier essai, la demande n'emportait qu'une partie des réglages et la page promettait des questions que ChatGPT n'a pas posées. La demande dit donc elle-même ce qui manque (« J'ai un PEA, mais je ne t'ai pas encore donné mes lignes : demande-les-moi »), et elle commence par faire vérifier les accès à Gmail et à Google Drive.

Le portefeuille, l'adresse et les textes écrits par la personne ne passent jamais dans un lien : une adresse de page reste dans l'historique du navigateur. Et une page ouverte à tous doit pouvoir être crue quand elle dit que rien n'est envoyé : le navigateur a l'interdiction de la laisser parler à d'autres sites que GitHub et celui du lecteur Excel, et les polices sont servies sur place plutôt que par Google.

## Le plafond des versements

[150 000 € pour un PEA](https://www.service-public.gouv.fr/particuliers/vosdroits/F2385), 225 000 € avec un PEA-PME. Un adulte encore rattaché au foyer fiscal de ses parents est limité à 20 000 € [tant que dure le rattachement](https://bofip.impots.gouv.fr/doctrine/pgp/1552-PGP). Le tableau de bord propose les trois. Le plafond porte sur l'argent versé, pas sur la valeur du PEA.

## Le graphique : une part, pas un montant

Tracer la valeur du PEA serait trompeur : verser 1 000 € ferait monter la courbe. Le programme suit donc une « part », comme un fonds. Elle vaut 100 le premier jour, puis ne bouge qu'avec les cours. Un versement ou un achat ne la change pas. C'est aussi la seule façon honnête de se comparer à un indice.

Trois limites, dites dans le mail ou ici : les dividendes reçus ne comptent pas, les indices sont eux aussi « hors dividendes » (sauf l'ETF Monde, qui les réinvestit), et le graphique commence à la troisième newsletter. Google Finance connaît les cours passés, mais ne les laisse pas sortir de la feuille.

Les barres sont des cases de tableau, pas une image : beaucoup de messageries bloquent les images. Le chiffre exact est toujours écrit à côté. Si le mail dépasse 63 Ko, le graphique se simplifie tout seul, puis l'écriture de la page se resserre, parce que certaines IA ne savent pas envoyer une page plus lourde sans la recopier, et que Gmail coupe les mails à 102 Ko. Aucune information ne disparaît.

## Le calendrier des lignes : une date, une source

Aucune base gratuite et fiable ne donne les résultats et les dividendes à venir. L'IA les cherche donc elle-même, sur le site des entreprises d'abord. Le programme refuse une date sans lien. Quatre valeurs par jour au plus, revues chaque mois : le coût en crédits reste faible et le premier jour n'est pas plus long que les autres. Une fois par an, elle relève aussi la zone, le secteur et les frais des fonds, pour le point du mois.

## L'agenda : ce qui est connu d'avance n'est pas à chercher

Les décisions de la [BCE](https://www.ecb.europa.eu/press/calendars/mgcgc/html/index.en.html) et de la [Fed](https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm) sont publiées un an ou deux à l'avance. Elles sont dans `donnees/rendez-vous.json`, avec les jours où la Bourse de Paris ferme, calculés par le programme. L'IA ne dépense donc rien pour les trouver, et le mode sans IA les annonce aussi. Le fichier est à revoir chaque année : en novembre 2026, la Fed a [modifié son calendrier de 2027](https://www.federalreserve.gov/newsevents/pressreleases/monetary20261112a.htm), et sa réunion d'octobre ne donnera pas de décision.

## Le bilan remplace, il ne s'ajoute pas

Le bilan part à la même heure que la newsletter et prend sa place ce jour-là. Deux mails le même matin, c'est un mail de trop. Il compare tes lignes à la dernière séance de la semaine d'avant.

## Vert et rouge, ou bleu et orange

Environ un homme sur douze distingue mal le vert du rouge. Le signe est toujours écrit, et une autre paire de couleurs est proposée. Les deux paires ont été contrôlées sur fond clair et sur fond sombre, avec un contraste d'au moins 4,5 pour le texte.

## Pas de conseil

En France, recommander un placement à une personne en tenant compte de sa situation est un service réglementé. La newsletter décrit donc des faits et leurs effets. Le programme refuse les formules comme « tu devrais vendre » ou « objectif de cours », et chaque mail le rappelle en bas de page.

## Le lecteur Excel du tableau de bord

SheetJS 0.20.3, chargé seulement quand on dépose un fichier Excel. La version 0.18.5, la plus répandue sur les sites de librairies, a deux failles connues. La version corrigée vient d'une [republication automatique](https://github.com/e965/sheetjs-npm-publisher) et le navigateur vérifie son empreinte avant de l'exécuter.

## La licence

MIT : chacun peut utiliser, copier et modifier le code, y compris pour un projet payant, en gardant la mention de la licence.

## Laissé de côté pour l'instant

- **D'autres langues.** Tout est en français, y compris les garde-fous sur les conseils.
- **Les dividendes reçus dans la performance.** On peut les noter, et le point du mois en donne le total. La courbe ne les compte pas : il suffirait d'en oublier un pour la fausser.
- **Le calendrier des lignes sans IA.** Un script ne sait pas vérifier une date sur le site d'une entreprise.
- **La synchronisation avec la banque.** Aucun moyen ouvert ne marche pour tous les courtiers, et il faudrait confier ses codes d'accès. Quelques captures par mois suffisent.
- **Noter un achat régulier tout seul.** La newsletter le rappelle et prépare le formulaire, mais n'inscrit rien sans la personne : l'ordre n'est peut-être pas passé.
- **Plusieurs comptes.** Un compte-titres, une assurance-vie ou un deuxième plan ont chacun leurs règles. La newsletter doit tenir en cinq minutes.
- **Des signaux d'achat, des simulations, une projection à dix ans.** Les premiers seraient des conseils. Les autres donnent une précision que personne n'a.
- **Les cours en temps réel.** Pour quelqu'un qui investit sur des années, vingt minutes de différé ne changent rien.
- **Plusieurs destinataires.** Usage individuel seulement : chacun installe la sienne.
