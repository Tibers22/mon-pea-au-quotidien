# L'envoi des mails

## Avec Claude ou ChatGPT

Il n'y a rien à choisir : la newsletter part de ton Gmail, relié à ton IA, et arrive à l'adresse que tu donnes. Avec Claude, la page a un bouton « Envoyer un mail de test », dans « Recevoir les mails ». S'il échoue, elle dit pourquoi et quoi faire.

Tu n'as pas Gmail, ou tu ne veux pas le relier ? Prends le [mode GitHub](4-mode-github.md), avec l'un des trois envois ci-dessous. Resend et Brevo ne marchent pas depuis Claude : une tâche planifiée n'a pas accès à leurs sites.

## Avec GitHub

| | Ta messagerie | Resend | Brevo |
|---|---|---|---|
| Le plus simple si | tu as Gmail, Yahoo ou iCloud | tu as Outlook ou Hotmail, ou tu ne veux pas relier ta boîte | tu as ton propre nom de domaine |
| Pour | Aucun compte à créer. Arrive presque toujours en boîte de réception | Ta boîte n'est jamais connectée. Marche sans nom de domaine pour t'écrire à toi-même | Service français, interface en français |
| Contre | Il faut un mot de passe d'application | Un compte à créer. Sans domaine, l'envoi ne marche que vers l'adresse de ton compte Resend | Avec une adresse d'expéditeur gratuite (Gmail, Yahoo, Outlook), les mails risquent d'être rejetés ou classés en spam |
| Gratuit jusqu'à | la limite de ta messagerie | 100 mails par jour, 3 000 par mois | 300 mails par jour |

Une newsletter et quelques alertes font moins de cinq mails par jour. Les trois suffisent largement.

**Une règle pour tous** : une clé ou un mot de passe se range dans les secrets de ta copie sur GitHub (`Settings`, `Secrets and variables`, `Actions`), jamais dans une conversation ni dans un fichier.

La [page des réglages](https://tibers22.github.io/mon-pea-au-quotidien/#installer) affiche ces étapes avec les liens et des boutons pour copier chaque nom : onglet Installer, « sans IA, avec GitHub ».

### Ta messagerie

Il faut un mot de passe d'application : un mot de passe à part, que tu peux supprimer sans toucher au tien.

1. Sur ton compte Google, active la validation en deux étapes.
2. Ouvre [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords), donne un nom (« Mon PEA au quotidien ») et copie les seize lettres.
3. Range-les dans le secret `MAIL_MOT_DE_PASSE`.

Yahoo et iCloud proposent la même chose dans leurs réglages de sécurité. Outlook et Hotmail n'acceptent plus ces mots de passe : choisis Resend. Pour une autre messagerie, ajoute les secrets `MAIL_SERVEUR` et `MAIL_PORT`.

Si la newsletter doit partir d'une adresse et arriver sur une autre, mets l'adresse de départ dans le secret `MAIL_EXPEDITEUR`.

### Resend

1. Crée un compte sur [resend.com](https://resend.com) **avec l'adresse où tu veux lire la newsletter**.
2. Dans « API Keys », crée une clé qui a seulement le droit d'envoyer (« Sending access »).
3. Range-la dans le secret `RESEND_CLE`.

Si tu as un nom de domaine vérifié chez Resend, mets ton adresse d'expéditeur dans `RESEND_EXPEDITEUR`. Tu pourras alors écrire à n'importe laquelle de tes adresses.

### Brevo

1. Crée un compte sur [brevo.com](https://www.brevo.com/fr/).
2. Valide ton expéditeur, de préférence sur ton propre domaine.
3. Crée une clé API et range-la dans `BREVO_CLE`. Mets l'expéditeur dans `BREVO_EXPEDITEUR`.

## Le mail n'arrive pas

- Regarde dans les spams, puis marque le mail comme fiable.
- « La clé a été refusée » : elle est incomplète ou supprimée. Refais-en une.
- « Resend refuse l'envoi » : l'adresse de tes réglages n'est pas celle de ton compte Resend.
- Avec Claude, si le test marche mais que rien n'arrive le matin : ouvre la tâche planifiée. Si elle attend un accord, passe-la en approbation automatique.
