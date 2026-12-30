// Un faux Google Sheets, juste assez pour exécuter alertes.gs hors de Google.
// Utilisation : node tests/faux_google.js scenario.json
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const scenario = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
// « new Date() » sans argument renvoie l'heure du scénario.
class FausseDate extends Date {
  constructor(...args) { super(...(args.length ? args : [scenario.maintenant])); }
}
const mails = [];
const declencheurs = [];
const onglets = { Cours: scenario.cours, Alertes: scenario.alertes };

function date(texte) {
  // « @2026-12-28 13:55 » : une date de tableur, exprimée dans le fuseau du classeur (ici GMT).
  return typeof texte === "string" && texte.startsWith("@") ? new FausseDate(texte.slice(1).replace(" ", "T") + ":00Z") : texte;
}

function feuille(nom) {
  const lignes = onglets[nom];
  const lire = (l, c) => date((lignes[l] ?? [])[c] ?? "");
  return {
    getLastRow: () => lignes.length,
    getDataRange: () => ({ getValues: () => lignes.map((ligne) => ligne.map(date)) }),
    getRange(a, b, c = 1, d = 1) {
      if (typeof a === "string") { a = 1; b = 1; c = 20; d = 2; }
      return {
        getValue: () => lire(a - 1, b - 1),
        getValues: () => Array.from({ length: c }, (_, i) => Array.from({ length: d }, (_, j) => lire(a - 1 + i, b - 1 + j))),
        setNumberFormat() {},
        setValues(valeurs) {
          valeurs.forEach((ligne, i) => ligne.forEach((valeur, j) => {
            while (lignes.length <= a - 1 + i) lignes.push([]);
            while (lignes[a - 1 + i].length <= b - 1 + j) lignes[a - 1 + i].push("");
            lignes[a - 1 + i][b - 1 + j] = valeur;
          }));
        },
      };
    },
  };
}

function ecrireLHeure(valeur, fuseau) {
  return new Intl.DateTimeFormat("sv-SE", {
    timeZone: fuseau, year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
  }).format(valeur);
}

const monde = {
  console: { log() {} }, Number, String, Math, encodeURIComponent, Error, Date: FausseDate,
  SpreadsheetApp: { getActive: () => ({ getSheetByName: feuille, getSpreadsheetTimeZone: () => "GMT" }) },
  Session: { getEffectiveUser: () => ({ getEmail: () => "moi@example.com" }) },
  MailApp: { sendEmail: (mail) => mails.push(mail) },
  Utilities: {
    formatDate: (valeur, fuseau, modele) => ecrireLHeure(valeur, fuseau).slice(0, modele.length),
    parseDate(texte, fuseau) {
      const enUtc = new FausseDate(texte.replace(" ", "T") + ":00Z").getTime();
      const decalage = new FausseDate(ecrireLHeure(enUtc, fuseau).replace(" ", "T") + ":00Z").getTime() - enUtc;
      return new FausseDate(enUtc - decalage);
    },
  },
  ScriptApp: {
    getProjectTriggers: () => declencheurs.slice(),
    deleteTrigger: (d) => declencheurs.splice(declencheurs.indexOf(d), 1),
    newTrigger: (nom) => ({ timeBased: () => ({ everyHours: () => ({ create: () => declencheurs.push({ getHandlerFunction: () => nom }) }) }) }),
  },
};
vm.createContext(monde);
vm.runInContext(fs.readFileSync(path.join(__dirname, "..", "google-sheets", "alertes.gs"), "utf8"), monde);
for (const fonction of scenario.appels) vm.runInContext(fonction + "()", monde);
console.log(JSON.stringify({ mails, declencheurs: declencheurs.length, journal: onglets.Alertes }));
