# La feuille de cours

`feuille-de-cours.xlsx` est un modèle à déposer dans Google Drive. Il ne fonctionne pas dans Excel : la fonction `GOOGLEFINANCE` n'existe que dans Google Sheets.

## Onglet « Cours »

Ligne 4 : les titres. Lignes 5 à 9 : cinq indices. À partir de la ligne 10 : tes valeurs, 45 au plus.

| Colonne | Contenu | Rempli par |
|---|---|---|
| Nom, Code, Groupe | `TotalEnergies`, `EPA:TTE`, `portefeuille`, `suivi`, `comparaison` ou `change` (un taux de change) | Ton IA, ou toi |
| Cours, Clôture veille, Variation, Heure du cours, Devise | « n/d » si le code est inconnu | Google |

L'heure est celle de la place de cotation : Paris pour Paris, New York pour New York.

## Onglet « Alertes »

À gauche, les réglages lus par le script : actives ou non, seuil, « baisses » ou « baisses et hausses », alerte sur les indices, nombre de vérifications, date de reprise après une pause, adresse, et la règle que tu t'es écrite. Au milieu, le journal des alertes envoyées. À droite, tes prix à surveiller, avec la raison à te rappeler. Sous les réglages, le script note quand il a été activé et quand il est passé pour la dernière fois. Ne change pas les titres : le script et le moteur s'en servent pour se repérer.

## Fichiers

- `alertes.gs` : le script d'alerte, à copier dans Apps Script.
- `construire_feuille.py` : fabrique le modèle. À relancer si tu changes une colonne.
