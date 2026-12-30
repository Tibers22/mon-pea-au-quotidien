# Tâche planifiée : les alertes, surveillées par Claude

Seulement si la personne a choisi « Ton IA » pour surveiller les cours. Le script Google fait la même chose sans consommer de crédit. `python newsletter.py installer` remplit ce modèle et donne les heures.

---

Vérifie si une de mes valeurs bouge fortement. Ne fais aucune recherche sur le web et n'écris rien s'il ne se passe rien.

Repères :
- Mon tableau de bord : {{PAGE}} (slug {{SLUG}}). Sa base de données contient mes réglages, mon PEA, le journal et une copie du programme.
- Ma feuille de cours : le classeur Google Sheets {{FEUILLE}}.
- Le programme : version {{VERSION}}, commit {{COMMIT}} du dépôt public {{DEPOT}}.

Travaille dans ton dossier de travail, pas dans /tmp, et en dehors de toute copie d'un dépôt Git. Ne commite et ne pousse jamais rien : ces fichiers contiennent mes données.

1. Enregistre le document `systeme/code` de la base dans un fichier, sans l'afficher (`db_get` avec `as_file`). Dans `data.archive`, il y a une archive tar.xz encodée en base64. Vérifie que son empreinte SHA-256 est `{{EMPREINTE}}`, puis décompresse-la dans un nouveau dossier et place-toi dedans. Si le document manque ou si l'empreinte est différente : `git clone {{DEPOT}}`, puis `git checkout {{COMMIT}}`.
2. Enregistre dans des fichiers les documents `reglages/actuels` et `portefeuille/actuel`, et le document `journal` du jour s'il existe. Copie `Cours!A4:H54` de la feuille de cours dans un fichier. Puis `python3 newsletter.py importer FICHIER1 FICHIER2 …`
3. `python3 newsletter.py alertes`. Si la commande répond « Aucun mouvement », « en pause », « désactivées » ou « Bourse fermée », arrête-toi là.
4. Sinon, envoie avec le connecteur Gmail (`send_message`) le mail décrit dans `sortie/alerte.json`, à l'adresse de mes réglages ({{ADRESSE}} le jour de l'installation) et à personne d'autre : la page en HTML dans `htmlBody`, avec la valeur de `reference_de_la_page`. Un seul envoi.
5. `python3 newsletter.py noter alerte`, puis enregistre `sortie/journal-du-jour.json` dans le document `journal/AAAA-MM-JJ` de la base.

---

Les heures, du lundi au vendredi, à l'heure de Paris : 14 h 05 pour une vérification, 11 h 05 et 16 h 05 pour deux, 11 h 05, 14 h 05 et 17 h 05 pour trois.
