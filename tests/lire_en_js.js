// Appelle le lecteur de portefeuille du tableau de bord hors du navigateur.
// Utilisation : node tests/lire_en_js.js < demande.json
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const dossier = path.join(__dirname, "..");
const lire = (nom) => JSON.parse(fs.readFileSync(path.join(dossier, "donnees", nom), "utf8"));
const boite = { module: { exports: {} } };
vm.runInNewContext(fs.readFileSync(path.join(dossier, "tableau-de-bord", "portefeuille.js"), "utf8"), boite);
const outils = boite.module.exports;

const demande = JSON.parse(fs.readFileSync(0, "utf8"));
const reponse = { nombres: [], simples: [], portefeuilles: [] };
for (const texte of demande.nombres) reponse.nombres.push(outils.lireNombre(texte));
for (const texte of demande.simples) reponse.simples.push(outils.simplifier(texte));
for (const texte of demande.textes) {
  try {
    const lu = outils.lirePortefeuille([outils.tableauDepuisTexte(texte)], lire("colonnes.json"), lire("valeurs.json").valeurs);
    reponse.portefeuilles.push(lu);
  } catch (erreur) {
    reponse.portefeuilles.push({ erreur: erreur.message });
  }
}
console.log(JSON.stringify(reponse));
