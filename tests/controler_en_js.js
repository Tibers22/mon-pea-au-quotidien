// Appelle le contrôle de portefeuille du tableau de bord hors du navigateur.
// Utilisation : node tests/controler_en_js.js < demande.json
const fs = require("fs");
const path = require("path");
const vm = require("vm");

const dossier = path.join(__dirname, "..");
const donnee = (nom) => JSON.parse(fs.readFileSync(path.join(dossier, "donnees", nom), "utf8"));
const source = (nom) => fs.readFileSync(path.join(dossier, "tableau-de-bord", nom), "utf8");
const boite = { module: { exports: {} } };
// Dans la page, les deux fichiers se suivent dans le même bloc.
vm.runInNewContext(`${source("portefeuille.js")}\n${source("controle.js")}\nmodule.exports.lireTexte = (t, r, v) => lirePortefeuille([tableauDepuisTexte(t)], r, v);`, boite);
const { controler, ficheDepuisUnFichier, ecrireQuantite, lireTexte } = boite.module.exports;

const colonnes = donnee("colonnes.json");
const { valeurs } = donnee("valeurs.json");
const demande = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify({
  bilans: (demande.fiches ?? []).map(([fiche, ancien]) => controler(fiche, ancien, demande.jour, colonnes, valeurs)),
  quantites: (demande.quantites ?? []).map(ecrireQuantite),
  fichiers: (demande.textes ?? []).map((texte) => controler(ficheDepuisUnFichier(lireTexte(texte, colonnes, valeurs)), null, demande.jour, colonnes, valeurs)),
}));
