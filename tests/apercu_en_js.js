// Appelle les jumeaux JavaScript de l'aperçu (couleurs, tailles, jours d'envoi) hors du navigateur.
// Utilisation : node tests/apercu_en_js.js < demande.json
const fs = require("fs");
const path = require("path");
const vm = require("vm");

function charger(nom) {
  const boite = { module: { exports: {} } };
  vm.runInNewContext(fs.readFileSync(path.join(__dirname, "..", "tableau-de-bord", nom), "utf8"), boite);
  return boite.module.exports;
}
const apparence = charger("apparence.js");
const calendrier = charger("calendrier.js");

const demande = JSON.parse(fs.readFileSync(0, "utf8"));
console.log(JSON.stringify({
  couleurs: demande.couleurs.map(([principale, fond, mouvements]) => apparence.creerCouleurs(principale, fond, mouvements, demande.reference)),
  lisibles: demande.lisibles.map(apparence.rendreLisible),
  pages: demande.pages.map(([page, facteur]) => apparence.agrandir(page, facteur)),
  ouvertures: demande.jours.map(calendrier.bourseOuverte),
  envois: demande.envois.map((envoi) => ({
    editions: demande.jours.map((jour) => calendrier.editionPrevue(envoi, jour)),
    cron: calendrier.cronPrevu(envoi),
    en_clair: calendrier.joursEnClair(envoi),
  })),
}));
