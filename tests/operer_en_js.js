// Applique des opérations avec le code du tableau de bord, hors du navigateur.
// Utilisation : node tests/operer_en_js.js < demande.json
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const dossier = path.join(__dirname, "..");
const source = (nom) => fs.readFileSync(path.join(dossier, "tableau-de-bord", nom), "utf8");
const boite = { module: { exports: {} } };
vm.runInNewContext(["portefeuille.js", "controle.js", "operations.js"].map(source).join("\n"), boite);
const { appliquerOperation, ajusterLesReperes, douteSurLePlafond, suivreUnRetour } = boite.module.exports;

const { valeurs } = JSON.parse(fs.readFileSync(path.join(dossier, "donnees", "valeurs.json"), "utf8"));
const demande = JSON.parse(fs.readFileSync(0, "utf8"));
// Chaque suite part d'un portefeuille et enchaîne ses opérations, comme une personne au fil des semaines.
const resultats = demande.suites.map(({ portefeuille, operations }) => {
  let actuel = portefeuille;
  return operations.map(({ brute, cours, confirme }) => {
    try {
      const resultat = appliquerOperation(actuel, brute, demande.jour, cours, confirme, valeurs);
      actuel = resultat.portefeuille;
      return resultat;
    } catch (erreur) {
      return { erreur: erreur.message };
    }
  });
});
const reperes = (demande.reperes ?? []).map(([liste, operation, facteur]) => ajusterLesReperes(liste, operation, facteur));
const retours = (demande.retours ?? []).map((retour) => suivreUnRetour(...retour));
const plafonds = (demande.plafonds ?? []).map((essai) => douteSurLePlafond(...essai));
console.log(JSON.stringify({ resultats, reperes, retours, plafonds }));
