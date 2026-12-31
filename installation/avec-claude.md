# Avec Claude

Le chemin le plus complet : une page privée pour tout régler, une tâche planifiée qui écrit chaque matin, et des captures d'écran lues directement dans la page. Ce fichier s'adresse à l'IA, en complément de `AGENTS.md`.

Il faut un abonnement payant (les tâches planifiées n'existent pas dans l'offre gratuite) et trois connecteurs : **Gmail**, pour lire les réponses et envoyer, **Google Drive** et **Google Sheets**, pour la feuille de cours.

## 1. La page

Crée une page privée nommée « Mon PEA au quotidien » à partir du fichier `tableau-de-bord/index.html`, sans le modifier. Note son adresse et son identifiant (« slug »). Déclare, à la création ou juste après, ce qu'elle a le droit d'utiliser :

```json
{
  "db": {"rules": [{"path": "", "read": "owner", "write": "owner"}]},
  "sample": {"images": true},
  "artifact": {},
  "mcp": {"servers": [
    {"server": "Claude Code Remote", "tools": ["update_trigger", "fire_trigger"]},
    {"server": "Gmail", "tools": ["send_message"]}
  ]}
}
```

| Droit | À quoi il sert |
|---|---|
| `db` | Garder les données. La règle réserve la lecture et l'écriture à la personne, même si elle partage la page un jour |
| `sample` | Demander à Claude de lire des captures d'écran déposées dans la page |
| `artifact` | Se remplacer par une nouvelle version, quand la personne clique sur « Installer » |
| `mcp` | Changer l'heure de la tâche planifiée, la lancer ou l'arrêter, et envoyer un mail de test. Claude demande son accord à la personne la première fois |

Si l'un d'eux est refusé, garde les autres : la page dit alors comment faire autrement.

## 2. La feuille de cours

Envoie `google-sheets/feuille-de-cours.xlsx` dans son Google Drive en le convertissant au format Google Sheets, sous le nom « Mon PEA au quotidien, cours ». Donne à l'outil la référence du fichier, s'il l'accepte, au lieu de recopier son contenu. Note l'adresse de la feuille.

## 3. Ranger les données

Si ton connecteur Gmail sait ouvrir une pièce jointe, écris d'abord `"pieces_jointes": true` dans la partie `installation` de `reglages.json`. Puis :

```
python newsletter.py installer --page ADRESSE_DE_LA_PAGE --slug SLUG --feuille ADRESSE_DE_LA_FEUILLE
python newsletter.py feuille
```

La première commande donne la liste des documents à enregistrer dans la base de la page. Fais-le à partir des fichiers (`db_write_files`), sans recopier leur contenu. Elle écrit aussi la consigne de la tâche planifiée et donne son horaire.

La seconde donne les cases à écrire dans la feuille de cours. Relis ensuite `Cours!A4:H54`, copie la réponse dans un fichier et lance `python newsletter.py importer FICHIER` : la commande dit combien de cours elle a lus, et le mail de test le répétera. Un cours « n/d » veut dire que le code est faux. Sans PEA, la feuille ne contient que les indices.

| Document | Contenu | Qui l'écrit ensuite |
|---|---|---|
| `reglages/actuels` | Les réglages | La personne, depuis la page |
| `portefeuille/actuel` | Le PEA | La personne ou la tâche |
| `portefeuille/versions` | Les six portefeuilles précédents | La page ou la tâche |
| `portefeuille/en_attente` | Une lecture qui attend des réponses. À supprimer une fois la réponse reçue | La tâche |
| `journal/AAAA-MM-JJ`, `editions/AAAA-MM-JJ` | Ce qui a été envoyé, pour ne pas se répéter, et pour « Relire » et « Écouter » | La tâche |
| `echeances/actuelles` | Le calendrier des lignes | La tâche |
| `systeme/code` | Le programme, pour que la tâche n'ait rien à télécharger | La page, quand la personne installe une nouvelle version |
| `systeme/etat` | L'horaire, la version, l'identifiant de la tâche | La page |
| `systeme/demande` | « Recevoir une newsletter maintenant » | La page |
| `versions/…`, `paquets/…` | Une nouvelle version du programme, prête à être installée | La tâche. La page fait le ménage ensuite |

## 4. La tâche planifiée

Après le mail de test et l'accord de la personne, crée une tâche nommée « Mon PEA au quotidien » :

- **son horaire** est la ligne donnée par la commande, avec `CRON_TZ=Europe/Paris` devant, pour que l'heure d'été ne décale rien ;
- **sa consigne** est le texte entier de `sortie/installation/consigne.md`, sans rien changer.

Complète aussitôt `systeme/etat` : `tache` avec son identifiant, `newsletter_active` à `true`. Sans ça, la page ne peut pas changer l'horaire. Si la personne a choisi « Ton IA » pour les alertes, la commande a préparé une deuxième tâche : crée-la aussi, et note son identifiant dans `tache_alertes`.

Regarde ensuite dans la réponse si la tâche a l'approbation automatique (`permission_mode` à `auto`). Sinon, elle attendra un accord chaque matin : ouvre avec la personne la page des tâches planifiées, modifie la tâche, et laisse-la choisir ce réglage. Dis-lui deux choses :

- Anthropic déconseille de programmer des envois de messages en général. Ici, le seul destinataire est elle-même ;
- la tâche se sert de Gmail, de Google Sheets et de sa page. Elle peut lui retirer les autres connecteurs au même endroit.

Propose-lui enfin d'ouvrir sa page et de cliquer sur « Recevoir une newsletter maintenant », dans « Recevoir les mails » : elle n'a pas à attendre le lendemain pour voir le résultat.

## 5. Pour la suite

- **La page** : réglages, portefeuille, alertes, historique. Tout y est modifiable, et le mail suivant en tient compte. Changer l'heure change aussi la tâche. On y note un achat ou une vente, on y écoute la newsletter, et elle prévient quand plus rien n'est parti depuis deux éditions.
- **La conversation** : propose d'ajouter la compétence `assistant/mon-pea-au-quotidien/SKILL.md` à son compte, avec ton outil pour proposer une compétence. Ensuite, « mets à jour mon PEA » suffit, dans n'importe quelle conversation.
- **Les mails** : en fin de newsletter, au rythme choisi, « Rien n'a changé » ouvre la page et enregistre la réponse, « Mettre à jour mon PEA » ouvre l'onglet Portefeuille. Le jour d'un achat régulier, « Noter mon achat » ouvre un formulaire déjà rempli.

## 6. Une nouvelle version

Le plus souvent, tu n'as rien à faire : la newsletter prévient, la personne ouvre sa page et clique sur « Installer ». La page change elle-même la consigne de la tâche, le programme rangé dans la base, puis elle-même.

Si elle te le demande dans une conversation, ou si la page ne peut pas le faire :

1. Enregistre dans des fichiers `reglages/actuels`, `portefeuille/actuel` et `systeme/etat`, avec leur numéro de version.
2. Clone le dépôt dans un nouveau dossier. Lis dans `NOUVEAUTES.md` ce qui a changé depuis sa version, dis-le, et attends son accord.
3. `python newsletter.py importer FICHIERS`, puis `verifier`.
4. `python newsletter.py installer --page … --slug … --feuille … --tache IDENTIFIANT --mise-a-jour`. Tout est dans `systeme/etat` et dans `liens`, dans les réglages. Les données de la personne ne sont pas réécrites.
5. Enregistre les deux documents demandés, puis remplace la consigne de la tâche par celle de `sortie/installation/consigne.md` (et celle des alertes, s'il y en a une). Son horaire ne change pas.
6. Remplace la page par le nouveau `tableau-de-bord/index.html`, à la même adresse. Si l'outil refuse parce que le fichier a changé depuis ta dernière lecture, c'est que la page s'est déjà remplacée elle-même un jour : relis-la, puis renvoie le nouveau fichier. Vérifie ensuite que les droits déclarés sont toujours ceux du début de ce guide.
7. Dis ce qui est fait, et ce que la personne doit refaire elle-même s'il y a une ligne « À refaire après l'installation ».
