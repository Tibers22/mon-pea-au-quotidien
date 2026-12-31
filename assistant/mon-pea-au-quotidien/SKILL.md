---
name: mon-pea-au-quotidien
description: Gère la newsletter de Bourse « Mon PEA au quotidien » de la personne. À utiliser quand elle veut l'installer, installer sa nouvelle version, mettre à jour son PEA (captures d'écran, fichier, texte), noter un achat, une vente, un versement ou un dividende, dire que rien n'a changé, surveiller un prix, changer un réglage ou un horaire, faire une pause, revenir en arrière ou tout arrêter, et quand elle dit que sa newsletter n'arrive plus.
---

# Mon PEA au quotidien

La newsletter de Bourse que la personne reçoit par mail. Le programme et son guide sont sur https://github.com/Tibers22/mon-pea-au-quotidien.

1. **Retrouve l'installation.** Avec Claude : la page privée « Mon PEA au quotidien » (sa base contient `reglages/actuels`, `portefeuille/actuel` et `systeme/etat`). Avec ChatGPT : les fichiers `mon-pea-donnees.json` et `mon-pea-programme.zip`, dans le dossier « Mon PEA au quotidien » de la bibliothèque. S'il n'y a rien, propose de l'installer en suivant `AGENTS.md` du dépôt.
2. **Prends le programme à la version installée**, jamais à une plus récente sans demander. Avec Claude, il est dans le document `systeme/code` de la base : une archive tar.xz en base64, dans le champ `archive`, avec son empreinte dans `sha256`. Avec ChatGPT, c'est `mon-pea-programme.zip`. Sinon : `git clone https://github.com/Tibers22/mon-pea-au-quotidien`, puis `git checkout` du commit noté dans `systeme/etat` ou dans la consigne de la tâche planifiée. Travaille en dehors de toute autre copie d'un dépôt, et ne commite jamais rien. Enregistre ensuite les données dans des fichiers et lance `python newsletter.py importer FICHIERS`.
3. **Fais ce qui est demandé** en suivant la partie « Plus tard » d'`AGENTS.md`. Un message qui contient `"changements"` vient de la page des réglages : mets le texte entre accolades dans un fichier et importe-le. Pour un portefeuille, quelle que soit sa forme, suis `redaction/lire-un-portefeuille.md`. Pour un achat ou une vente racontés en une phrase, la commande `operation` refait les calculs à ta place.
4. **Range le résultat** là où tu l'as trouvé, et relis-le une fois pour être sûr qu'il est enregistré.
5. **Dis en deux phrases** ce qui a changé et à partir de quand.

Accepte tout : dix captures, un Excel, une phrase dictée. Recopie sans deviner : le programme recoupe les chiffres et te dit quoi demander. S'il manque quelque chose et que la personne ne peut pas te le donner, dis-le franchement. La newsletter suivra ce qui est connu en le rappelant, ou fera comme si elle n'avait pas de PEA, et tout pourra changer plus tard.

Ne donne aucun conseil d'achat ou de vente, n'écris qu'à son adresse, et ne mets jamais son portefeuille dans une recherche web ou un dépôt public.
