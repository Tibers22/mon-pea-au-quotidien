# Modifier le code

## Le plan du dépôt

| Dossier | Rôle |
|---|---|
| `AGENTS.md` | Le guide suivi par l'IA qui installe |
| `questionnaire/` | Toutes les questions (`questions.json`) et les points de départ du tableau de bord (`profils.json`). L'IA, le tableau de bord et le moteur lisent les mêmes fichiers |
| `moteur/` | Le programme : portefeuille, cours, alertes, contrôles, mise en page, envoi |
| `newsletter.py` | Les commandes. `python newsletter.py --help` les liste |
| `tableau-de-bord/` | La page des réglages. `index.html` est fabriqué, ne le modifie pas. `fabriquer_le_site.py` en fait la page d'essai publique, déposée par GitHub Pages |
| `google-sheets/` | La feuille de cours et le script d'alerte |
| `redaction/` | Les consignes d'écriture, la consigne pour lire un portefeuille (le tableau de bord utilise la même) et quatre exemples, qui servent aussi à l'aperçu |
| `installation/` | Les guides, un chemin par assistant et les modèles de tâches planifiées |
| `assistant/` | La petite compétence à garder dans son IA pour les changements ultérieurs |
| `donnees/` | Colonnes des courtiers, codes de cotation, recherches de presse, mini-leçons et questions toutes prêtes, astuces, dates des banques centrales |
| `exemples/`, `tests/` | Fichiers inventés et tests |

## Essayer sans rien envoyer

Python 3.11 ou plus suffit. `requirements.txt` n'est là que pour lire un portefeuille en Excel, comme dans cet exemple :

```
pip install -r requirements.txt
cp exemples/reglages-avec-pea.json mes-donnees/reglages.json
cp exemples/portefeuille-3-excel.xlsx mes-donnees/portefeuille.xlsx
python newsletter.py preparer --cours exemples/cours.csv
python newsletter.py test
```

Ouvre `sortie/test.html` dans un navigateur. Rien ne part sans la commande `envoyer` ou l'option `--envoyer`.

`python tests/essai_reel.py` fabrique une newsletter sans IA avec les vrais cours et la vraie presse, sans l'envoyer. Il faut `requirements-yahoo.txt`.

## Lancer les tests

```
pip install -r requirements.txt -r requirements-tests.txt
python -m playwright install chromium
python -m pytest tests
```

Sans Node ou sans Playwright, les tests concernés sont sautés. Pour tester la lecture d'Excel dans le navigateur, donne le chemin de `xlsx.full.min.js` dans la variable `LECTEUR_EXCEL` (paquet npm `@e965/xlsx`, version 0.20.3).

## Les changements les plus courants

- **Un courtier n'est pas reconnu** : ajoute son titre de colonne dans `donnees/colonnes.json`.
- **Une valeur manque** : ajoute son nom, son ISIN et son code dans `donnees/valeurs.json`.
- **Une mini-leçon de plus** : ajoute-la dans `donnees/lecons.json`, sans « tu » ni « vous ». Un test vérifie sa longueur et son ton. Si elle dépend de la loi, ajoute `source` et `verifie_le` : ces leçons-là sont à relire une fois par an.
- **Une astuce de plus** : dans `donnees/astuces.json`, avec la condition qui la rend utile. Elle ne part qu'une fois, un jour calme.
- **Les dates des banques centrales** : une fois par an, complète `donnees/rendez-vous.json` d'après leurs sites. Attention, la Fed change parfois son calendrier en cours d'année.
- **Une nouvelle question** : ajoute-la dans `questionnaire/questions.json`. Elle apparaît dans le tableau de bord et elle est vérifiée par le moteur. `"avance": true` la range dans « Plus d'options ». Si la réponse parle de la personne (un texte libre, un montant, une date), ajoute `"prive": true` : elle ne passera jamais dans un lien.
- **Un nouveau style** : copie un style dans `moteur/styles.py`, puis ajoute-le aux choix de `apparence.style`.
- **Un contrôle de plus sur les portefeuilles** : dans `moteur/controle.py` et `tableau-de-bord/controle.js`. Une question donne toujours une issue à celui qui ne sait pas.
- **Une phrase du mail** : si elle s'adresse à la personne, elle va dans `moteur/tournures.py`, en « tu » et en « vous ».
- **Un style CSS dans un mail** : Gmail en retire certains en chemin, comme `background` (écris `background-color`). La liste de ceux qui passent est dans `tests/test_mails.py`, et un test refuse les autres.
- **Un morceau facultatif du mail** : entoure-le avec `selon(...)`, dans `moteur/blocs.py`. L'aperçu du tableau de bord saura le montrer ou le cacher tout seul. S'il n'arrive que certains jours, ajoute `occasionnel(...)` : il se range sous « Jour chargé ».
- **Une note de plus dans « À noter »** : dans `moteur/a_noter.py`, avec un identifiant pour ne la dire qu'une fois. Elle doit partir d'un fait ou d'un repère de la personne, jamais d'un avis.

Après un changement dans les questions, les données, la mise en page ou le script Google, relance `python tableau-de-bord/construire.py`. Un test échoue si tu l'oublies.

## Publier une version

Tout part de la branche `main` : ce qui y est, avec un nouveau numéro, est proposé à tout le monde dès la newsletter suivante. Travaille donc sur une autre branche, et ne fusionne que quand c'est prêt.

1. Change `VERSION` dans `moteur/__init__.py` : le dernier nombre pour une correction, celui du milieu pour une nouveauté.
2. Ajoute la version en haut de `NOUVEAUTES.md`, avec la même forme que les autres. Une ligne par changement, en français courant : c'est ce que les gens lisent dans leur mail et sur leur page. S'ils doivent refaire quelque chose à la main, écris une ligne « À refaire après l'installation : », par exemple recopier le script Google.
3. Relance `python tableau-de-bord/construire.py`, puis tous les tests, et `python docs/fabriquer_images.py` si l'apparence a changé.
4. Fusionne dans `main`. C'est ce qui prévient tout le monde. Une « Release » sur GitHub n'est là que pour ceux qui regardent le dépôt : reprends-y les lignes de `NOUVEAUTES.md`.

Les personnes déjà installées gardent leur version tant qu'elles n'ont pas dit oui. Une nouvelle version doit donc savoir lire les données de l'ancienne : ne renomme pas un réglage, ajoute-en un.

L'installation en un clic remplace le programme, la page et la consigne de la tâche. Si une version demande davantage (un nouveau droit pour la page, une autre forme de données), ajoute la ligne « Cette version s'installe avec ton IA. » sous ses changements : la page propose alors de le demander à Claude, et « Une nouvelle version », dans `installation/avec-claude.md`, dit comment faire.

La page d'essai suit toute seule : chaque changement de la page des réglages, une fois dans `main`, la remet en ligne en quelques minutes.

Dans une copie du projet que tu publies toi-même, change `DEPOT` et `PAGE_D_ESSAI` dans `moteur/__init__.py`, le nom du dépôt partout dans `.github/workflows/`, et les adresses des guides.

## Le style du code

- Des boucles simples plutôt que des écritures condensées : le code doit rester lisible par quelqu'un qui débute en Python.
- Une fonction, une tâche, une phrase qui dit pourquoi.
- Un message d'erreur dit quoi faire, en français courant.
- Cinq fichiers du tableau de bord ont un jumeau en Python : `portefeuille.js` (`moteur/portefeuille.py`), `controle.js` (`moteur/controle.py`), `operations.js` (`moteur/operations.py`), `apparence.js` (`moteur/styles.py`) et `calendrier.js` (`moteur/rythme.py`). Change les deux, un test compare leurs résultats. Dans `branchements.js`, deux fonctions en ont un aussi : celle qui remplit la consigne (`moteur/paquet.py`) et celle qui compare deux versions (`moteur/nouveautes.py`). Dans `installer.js`, celle qui relit les réglages d'un lien écrit par `moteur/adresses.py`.
- Jamais de vrai portefeuille, d'adresse ou de clé dans un exemple ou un test.
