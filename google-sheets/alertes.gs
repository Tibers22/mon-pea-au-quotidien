/**
 * Mon PEA au quotidien : les alertes en cours de séance, sans IA et sans crédit.
 *
 * Installation :
 *   1. Dans ta feuille de cours, ouvre Extensions > Apps Script.
 *   2. Efface ce qui s'y trouve, colle ce script et enregistre.
 *   3. Choisis la fonction « activer » en haut, clique sur Exécuter et autorise.
 *      Google prévient que l'application n'est pas validée : c'est normal, c'est
 *      ton propre script. Il lit cette feuille et t'écrit à toi, rien d'autre.
 *   4. Un mail arrive : il dit que la surveillance est en route.
 *
 * Pour recevoir ce mail une autre fois, exécute « tester ». Pour arrêter, « desactiver ».
 *
 * Les réglages et les prix à surveiller sont lus dans l'onglet « Alertes » à chaque passage.
 * Tu peux donc changer un seuil ou un prix sans toucher au script.
 */

const HEURES_DE_PASSAGE = { 1: [14], 2: [11, 16], 3: [11, 14, 17] };
const AGE_MAX_EN_MINUTES = 120;
const VARIATION_SUSPECTE = 30;
const SEUIL_DES_INDICES = 3;
const PARIS = "Europe/Paris";
// Google donne l'heure de la place de cotation. Les places absentes de cette liste sont à l'heure de Paris.
const FUSEAUX = {
  INDEXSP: "America/New_York", INDEXNASDAQ: "America/New_York", INDEXDJX: "America/New_York",
  NYSE: "America/New_York", NASDAQ: "America/New_York", NYSEARCA: "America/New_York",
  HEL: "Europe/Helsinki", ELI: "Europe/Lisbon", LON: "Europe/London",
};
const PREMIERE_COLONNE_JOURNAL = 4; // colonne D de l'onglet « Alertes »
const PREMIERE_LIGNE_JOURNAL = 4;
const PREMIERE_COLONNE_PRIX = 11; // colonne K : code, prix bas, prix haut, raison d'achat
const PRIX_SURVEILLES_MAX = 50;
const LIGNE_ACTIVATION = 15; // sous les réglages : ce que le tableau de bord affiche dans l'onglet Alertes
const LIGNE_PASSAGE = 16;

/** À exécuter une fois : met la surveillance en route et t'envoie un mail pour le dire. */
function activer() {
  desactiver();
  ScriptApp.newTrigger("verifierLesCours").timeBased().everyHours(1).create();
  noterLEtat(LIGNE_ACTIVATION, "Script activé le");
  tester();
}

function desactiver() {
  for (const declencheur of declencheursDuScript()) ScriptApp.deleteTrigger(declencheur);
}

function declencheursDuScript() {
  return ScriptApp.getProjectTriggers().filter((declencheur) => declencheur.getHandlerFunction() === "verifierLesCours");
}

/** Un mail d'exemple, qui dit aussi si la surveillance est vraiment en route. */
function tester() {
  const reglages = lireReglages();
  const exemple = {
    nom: "Exemple SA (test)", code: "TEST", cours: 93.8, veille: 100, variation: -6.2, heure: "14:05",
    devise: "EUR", fort: true, franchi: null, raison: "",
  };
  envoyerAlerte([exemple], reglages, direOuEnEstLaSurveillance(reglages));
  console.log("Mail de test envoyé à " + reglages.adresse);
}

function direOuEnEstLaSurveillance(reglages) {
  if (declencheursDuScript().length === 0) return "Attention, la surveillance n'est pas en route : choisis « activer », puis Exécuter.";
  if (!reglages.actives) return "Le script tourne, mais tes réglages disent que les alertes sont coupées. Change-les dans ton tableau de bord.";
  const suivies = lireCours().filter((valeur) => valeur.groupe === "portefeuille" || valeur.groupe === "suivi");
  if (suivies.length === 0 && !reglages.indices) {
    return "Le script tourne, mais ta feuille ne contient encore aucune valeur à surveiller. Ajoute ton PEA : la surveillance commencera toute seule.";
  }
  const heures = HEURES_DE_PASSAGE[reglages.passages].map((heure) => heure + " h").join(", ").replace(/, ([^,]*)$/, " et $1");
  return "La surveillance est en route : tes valeurs sont vérifiées vers " + heures + ", les jours de Bourse. Voici à quoi ressemblera une alerte.";
}

/** Écrit la date et l'heure de Paris sous les réglages, pour qu'on voie d'un coup d'œil que le script vit. */
function noterLEtat(ligne, nom) {
  const maintenant = heureDeParis(new Date());
  const zone = SpreadsheetApp.getActive().getSheetByName("Alertes").getRange(ligne, 1, 1, 2);
  zone.setNumberFormat("@"); // du texte : une date écrite ici ne doit pas être réinterprétée
  zone.setValues([[nom, maintenant.jour + " " + maintenant.texte]]);
}

/** Fonction appelée chaque heure par Google. */
function verifierLesCours() {
  noterLEtat(LIGNE_PASSAGE, "Dernier passage du script");
  const maintenant = heureDeParis(new Date());
  const reglages = lireReglages();
  if (!reglages.actives) return;
  if (reglages.reprise && maintenant.jour < reglages.reprise) return; // en pause
  if (!estUnJourDeBourse(maintenant.jour)) return;
  if (!HEURES_DE_PASSAGE[reglages.passages].includes(maintenant.heure)) return;

  const dejaPrevenues = valeursDejaPrevenues(maintenant.jour);
  const prixNotes = lirePrixNotes();
  const cours = lireCours();
  const taux = tauxDeChange(cours);
  const alertes = [];
  for (const valeur of cours) {
    if (!estFiable(valeur, maintenant) || dejaPrevenues.includes(valeur.code)) continue;
    const repere = prixNotes[valeur.code] || { bas: 0, haut: 0, raison: "" };
    valeur.fort = mouvementASignaler(valeur, reglages);
    valeur.franchi = prixFranchi(repere, valeur, taux);
    valeur.raison = repere.raison;
    if (valeur.fort || valeur.franchi) alertes.push(valeur);
  }
  if (alertes.length === 0) return;
  alertes.sort((a, b) => Math.abs(b.variation) - Math.abs(a.variation));
  envoyerAlerte(alertes, reglages);
  noterAuJournal(alertes, maintenant);
}

/** Un cours du jour, récent, sans saut suspect. Un taux de change ou l'ETF de comparaison ne déclenche rien. */
function estFiable(valeur, maintenant) {
  if (valeur.variation === null || valeur.groupe === "comparaison" || valeur.groupe === "change") return false;
  if (Math.abs(valeur.variation) > VARIATION_SUSPECTE) return false; // division du titre ou erreur : à vérifier à la main
  if (valeur.jour !== maintenant.jour) return false;
  return maintenant.minutes - valeur.minutes <= AGE_MAX_EN_MINUTES;
}

function mouvementASignaler(valeur, reglages) {
  if (valeur.groupe === "indice") return reglages.indices && valeur.variation <= -SEUIL_DES_INDICES;
  if (valeur.variation <= -reglages.seuil) return true;
  return reglages.deuxSens && valeur.variation >= reglages.seuil;
}

/** Le prix noté que le cours a franchi depuis la clôture précédente, ou null. Les prix notés sont en euros. */
function prixFranchi(repere, valeur, taux) {
  let change = 1;
  if (valeur.devise && valeur.devise !== "EUR") change = taux[valeur.devise];
  if (!change) return null;
  const cours = valeur.cours * change;
  const veille = valeur.veille * change;
  if (repere.bas && cours <= repere.bas && veille > repere.bas) return { sens: "sous", prix: repere.bas, cours: cours };
  if (repere.haut && cours >= repere.haut && veille < repere.haut) return { sens: "au-dessus de", prix: repere.haut, cours: cours };
  return null;
}

/** { DKK: 0.134 } : les taux de la feuille, écrits « CURRENCY:DKKEUR ». */
function tauxDeChange(cours) {
  const taux = {};
  for (const valeur of cours) {
    if (valeur.code.startsWith("CURRENCY:") && typeof valeur.cours === "number") taux[valeur.code.slice(9, 12)] = valeur.cours;
  }
  return taux;
}

// ------------------------------------------------------------------ lecture

function lireReglages() {
  const classeur = SpreadsheetApp.getActive();
  const lignes = classeur.getSheetByName("Alertes").getRange("A1:B20").getValues();
  const reponses = {};
  for (const ligne of lignes) {
    reponses[String(ligne[0]).trim().toLowerCase()] = ligne[1];
  }
  const texte = (nom) => String(reponses[nom] || "").trim();
  const passages = Number(reponses["vérifications par séance"]);
  return {
    actives: texte("alertes actives").toLowerCase() === "oui",
    seuil: Number(texte("seuil (%)").replace(",", ".")) || 5,
    deuxSens: texte("mouvements surveillés").toLowerCase().includes("hausses"),
    indices: texte("alerte sur les indices").toLowerCase() === "oui",
    passages: HEURES_DE_PASSAGE[passages] ? passages : 3,
    reprise: jourDeReprise(reponses["en pause, reprise le"], classeur.getSpreadsheetTimeZone()),
    regle: texte("ma règle"),
    adresse: texte("adresse mail") || Session.getEffectiveUser().getEmail(),
    lien: texte("tableau de bord"),
    couleur: /^#[0-9a-f]{6}$/i.test(texte("couleur")) ? texte("couleur") : "#16284F",
  };
}

/** Les prix à surveiller, valeur par valeur : { "EPA:MC": { bas: 520, haut: 0, raison: "…" } }. */
function lirePrixNotes() {
  const feuille = SpreadsheetApp.getActive().getSheetByName("Alertes");
  const lignes = feuille.getRange(PREMIERE_LIGNE_JOURNAL, PREMIERE_COLONNE_PRIX, PRIX_SURVEILLES_MAX, 4).getValues();
  const prix = {};
  for (const ligne of lignes) {
    const code = String(ligne[0]).trim();
    if (code) prix[code] = { bas: enNombre(ligne[1]), haut: enNombre(ligne[2]), raison: String(ligne[3] || "").trim() };
  }
  return prix;
}

function enNombre(contenu) {
  return Number(String(contenu).replace(/\s/g, "").replace(",", ".")) || 0;
}

/** La date de reprise peut être une date de tableur, « 2027-01-05 » ou « 05/01/2027 ». */
function jourDeReprise(valeur, fuseau) {
  if (valeur instanceof Date) return Utilities.formatDate(valeur, fuseau, "yyyy-MM-dd");
  const texte = String(valeur || "").trim();
  const francaise = texte.match(/^(\d{1,2})\/(\d{1,2})\/(\d{4})$/);
  if (francaise) return francaise[3] + "-" + francaise[2].padStart(2, "0") + "-" + francaise[1].padStart(2, "0");
  return /^\d{4}-\d{2}-\d{2}$/.test(texte) ? texte : "";
}

function lireCours() {
  const classeur = SpreadsheetApp.getActive();
  const lignes = classeur.getSheetByName("Cours").getDataRange().getValues();
  const numeroTitres = lignes.findIndex((ligne) => ligne.includes("Code") && ligne.includes("Cours"));
  if (numeroTitres < 0) throw new Error("La ligne de titres de l'onglet « Cours » a disparu.");
  const colonne = (nom) => lignes[numeroTitres].indexOf(nom);

  const valeurs = [];
  for (const ligne of lignes.slice(numeroTitres + 1)) {
    const code = String(ligne[colonne("Code")]).trim();
    if (!code) continue;
    const cours = ligne[colonne("Cours")];
    const veille = ligne[colonne("Clôture veille")];
    const lisible = typeof cours === "number" && typeof veille === "number" && veille > 0;
    const moment = momentDuCours(ligne[colonne("Heure du cours")], classeur.getSpreadsheetTimeZone(), FUSEAUX[code.split(":")[0]] || PARIS);
    valeurs.push({
      nom: String(ligne[colonne("Nom")]).trim() || code,
      code: code,
      groupe: String(ligne[colonne("Groupe")]).trim(),
      cours: cours,
      veille: veille,
      variation: lisible ? (cours / veille - 1) * 100 : null,
      jour: moment.jour,
      minutes: moment.minutes,
      heure: moment.texte,
      devise: String(ligne[colonne("Devise")] || "").trim().toUpperCase().replace("N/D", ""),
    });
  }
  return valeurs;
}

/**
 * L'heure d'un cours est une date de tableur, ou un nombre si la cellule n'est pas formatée.
 * Elle est donnée dans le fuseau de la place de cotation, et ramenée ici à l'heure de Paris.
 */
function momentDuCours(valeur, fuseau, place) {
  let texte = "";
  if (valeur instanceof Date) {
    texte = Utilities.formatDate(valeur, fuseau, "yyyy-MM-dd HH:mm");
  } else if (typeof valeur === "number" && valeur > 20000) {
    texte = Utilities.formatDate(new Date(Math.round((valeur - 25569) * 86400000)), "GMT", "yyyy-MM-dd HH:mm");
  }
  if (!texte) return { jour: "", minutes: -1, texte: "" };
  return heureDeParis(Utilities.parseDate(texte, place, "yyyy-MM-dd HH:mm"));
}

function heureDeParis(date) {
  const texte = Utilities.formatDate(date, PARIS, "yyyy-MM-dd HH:mm");
  return { jour: texte.slice(0, 10), heure: Number(texte.slice(11, 13)), minutes: enMinutes(texte.slice(11)), texte: texte.slice(11) };
}

function enMinutes(texte) {
  return Number(texte.slice(0, 2)) * 60 + Number(texte.slice(3, 5));
}

/** Les jours fériés n'ont pas besoin d'être listés : ces jours-là, aucun cours n'est du jour. */
function estUnJourDeBourse(jour) {
  const numero = new Date(jour + "T12:00:00Z").getUTCDay();
  return numero >= 1 && numero <= 5;
}

// ------------------------------------------------------------------ journal

function valeursDejaPrevenues(jour) {
  const feuille = SpreadsheetApp.getActive().getSheetByName("Alertes");
  const nombre = feuille.getLastRow() - PREMIERE_LIGNE_JOURNAL + 1;
  if (nombre < 1) return [];
  const lignes = feuille.getRange(PREMIERE_LIGNE_JOURNAL, PREMIERE_COLONNE_JOURNAL, nombre, 6).getValues();
  const codes = [];
  for (const ligne of lignes) {
    if (String(ligne[0]) === jour) codes.push(String(ligne[3]));
  }
  return codes;
}

function noterAuJournal(alertes, maintenant) {
  const feuille = SpreadsheetApp.getActive().getSheetByName("Alertes");
  const nombre = Math.max(1, feuille.getLastRow() - PREMIERE_LIGNE_JOURNAL + 1);
  const dates = feuille.getRange(PREMIERE_LIGNE_JOURNAL, PREMIERE_COLONNE_JOURNAL, nombre, 1).getValues();
  const libre = dates.findIndex((contenu) => String(contenu[0]) === "");
  let ligne = PREMIERE_LIGNE_JOURNAL + (libre < 0 ? nombre : libre); // la première ligne vide sous les titres
  for (const alerte of alertes) {
    const zone = feuille.getRange(ligne, PREMIERE_COLONNE_JOURNAL, 1, 6);
    zone.setNumberFormat("@"); // du texte : une date écrite ici ne doit pas être réinterprétée
    zone.setValues([[
      maintenant.jour, maintenant.texte, alerte.nom, alerte.code, nombreFr(alerte.variation, 2), nombreFr(alerte.cours, 2),
    ]]);
    ligne += 1;
  }
}

// --------------------------------------------------------------------- mail

function nombreFr(nombre, decimales) {
  return nombre.toFixed(decimales).replace(".", ",").replace("-", "\u2212");
}

function echapper(texte) {
  return String(texte).replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
}

function verbe(variation) {
  return variation < 0 ? "perd" : "gagne";
}

/** Le prix que tu avais noté, puis ta raison d'avoir cette valeur. */
function notesPersonnelles(alerte) {
  let page = "";
  if (alerte.franchi) {
    page += '<p style="margin:8px 0 0;">Soit ' + prixFr(alerte.franchi.cours) + ", " + alerte.franchi.sens.replace(" de", "") + " "
      + (alerte.franchi.sens === "sous" ? "les " : "des ") + prixFr(alerte.franchi.prix) + " que tu avais notés.</p>";
  }
  if (alerte.raison) page += '<p style="margin:8px 0 0;">Ta raison de l\'avoir : « ' + echapper(alerte.raison) + " ».</p>";
  return page;
}

/** 520 devient « 520 € », 512.4 devient « 512,40 € ». */
function prixFr(nombre) {
  const entier = Math.abs(nombre - Math.round(nombre)) < 0.005;
  return nombreFr(nombre, entier ? 0 : 2) + "\u00a0€";
}

/** « perd 6,2 % », ou « passe sous 520 € » quand c'est le prix noté qui a déclenché l'alerte. */
function faitMarquant(alerte) {
  if (!alerte.fort) return "passe " + alerte.franchi.sens + " " + prixFr(alerte.franchi.prix);
  return verbe(alerte.variation) + " " + nombreFr(Math.abs(alerte.variation), 1) + " %";
}

function envoyerAlerte(alertes, reglages, introduction) {
  const premiere = alertes[0];
  let objet = "Alerte : " + premiere.nom + " " + faitMarquant(premiere);
  if (alertes.length > 1) {
    const quoi = alertes.every((alerte) => alerte.fort) ? "forts mouvements" : "valeurs à regarder";
    objet = "Alerte : " + alertes.length + " " + quoi + ", dont " + premiere.nom + " qui " + faitMarquant(premiere);
  }

  let page = '<div style="max-width:600px;font-family:Helvetica,Arial,sans-serif;font-size:16px;line-height:1.55;color:#1B1B1B;">';
  let texte = "";
  if (introduction) {
    page += '<p style="margin:0 0 14px;">' + echapper(introduction) + "</p>";
    texte += introduction + "\n";
  }
  if (reglages.regle && premiere.variation < 0) {
    page += '<p style="margin:0;font-weight:bold;">Ta règle, écrite à froid : « ' + echapper(reglages.regle) + " ».</p>";
    texte += "Ta règle, écrite à froid : « " + reglages.regle + " ».\n";
  }
  for (const alerte of alertes) {
    const couleur = alerte.variation < 0 ? "#B3261E" : "#19764A";
    const recherche = "https://news.google.com/search?q=" + encodeURIComponent(alerte.nom + " bourse") + "&hl=fr&gl=FR&ceid=FR:fr";
    page += '<p style="margin:22px 0 0;font-size:26px;line-height:1.25;font-weight:bold;color:' + couleur + ';">'
      + echapper(alerte.nom + " " + faitMarquant(alerte)).replace(/ %/g, "&nbsp;%") + "</p>"
      + '<p style="margin:8px 0 0;">Cours relevé à ' + alerte.heure + " : " + nombreFr(alerte.cours, 2)
      + ", contre " + nombreFr(alerte.veille, 2) + " à la clôture précédente.</p>"
      + notesPersonnelles(alerte)
      + '<p style="margin:8px 0 0;">Ce mail est écrit par un script : il ne connaît pas la cause. '
      + '<a style="color:' + reglages.couleur + ';" href="' + recherche + '">Voir l\'actualité de ' + echapper(alerte.nom) + "</a>.</p>";
    texte += alerte.nom + " " + faitMarquant(alerte) + " à " + alerte.heure + " (cours " + nombreFr(alerte.cours, 2) + ").\n";
  }
  page += '<p style="margin:24px 0 0;padding-top:14px;border-top:1px solid #D5D8DD;font-size:13px;color:#5C6166;">'
    + "Seuil réglé à " + nombreFr(reglages.seuil, 1) + " %, un seul mail par valeur et par jour. Cours : Google Finance, "
    + "avec un différé qui peut atteindre 20 minutes. Information générale, pas un conseil en investissement.";
  if (reglages.lien.startsWith("https://")) {
    page += '<br><a style="color:' + reglages.couleur + ';" href="' + echapper(reglages.lien) + '">Modifier mes réglages</a>';
  }
  page += "</p></div>";
  MailApp.sendEmail({ to: reglages.adresse, subject: objet, body: texte, htmlBody: page, name: "Mon PEA au quotidien" });
}
