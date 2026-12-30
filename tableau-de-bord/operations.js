// Un achat, une vente, un versement : le jumeau de moteur/operations.py.
// Mêmes règles, mêmes phrases. Le test tests/test_operations.py compare les deux sur des
// milliers d'opérations inventées : change toujours les deux fichiers ensemble.
//
// Il utilise les fonctions de portefeuille.js et de controle.js, chargés avant lui.

const CHAMPS_DES_OPERATIONS = {
  achat: ["nom", "quantite", "prix"],
  vente: ["nom", "quantite"],
  versement: ["montant"],
  retrait: ["montant"],
  dividende: ["nom", "montant"],
  division: ["nom", "facteur"],
  gratuites: ["nom", "quantite"],
  correction: ["nom"],
};
const SUR_UNE_LIGNE = ["achat", "vente", "division", "gratuites", "correction"];
const CHAMPS_EN_CLAIR = {
  nom: "le nom de la valeur", quantite: "le nombre de titres", prix: "le prix d'un titre",
  montant: "le montant", facteur: "le nombre de titres reçus pour un ancien",
};
const CHAMPS_EN_NOMBRES = ["quantite", "prix", "montant", "facteur"];
const OPERATIONS_MAX = 150;
const ECART_SUSPECT = 0.30;
const DIVIDENDE_SUSPECT = 0.20;
const PLAFOND_LE_PLUS_HAUT = 225000; // PEA et PEA-PME réunis

// « 520 € », « 512,40 € » : les centimes seulement quand il y en a.
const ecrirePrix = (valeur) => ecrireEuros(valeur, arrondi(valeur, 2) === arrondi(valeur, 0) ? 0 : 2);

function lireOperation(brute, jour) {
  const genre = String(brute.genre ?? "").trim().toLowerCase();
  if (!(genre in CHAMPS_DES_OPERATIONS)) throw new Error(`« ${genre} » n'est pas une opération connue : ${Object.keys(CHAMPS_DES_OPERATIONS).join(", ")}.`);
  const operation = {
    genre, nom: String(brute.nom ?? "").trim(), code: String(brute.code ?? "").trim().toUpperCase(),
    date: String(brute.date || jour), frais: lireNombre(brute.frais) ?? 0,
  };
  for (const champ of CHAMPS_EN_NOMBRES) operation[champ] = lireNombre(brute[champ]);
  operation.tout = genre === "vente" && ["tout", "tous", "toutes"].includes(simplifier(brute.quantite || ""));
  for (const champ of CHAMPS_DES_OPERATIONS[genre]) {
    if ((operation[champ] === "" || operation[champ] === null) && !(champ === "quantite" && operation.tout)) throw new Error(`Il manque ${CHAMPS_EN_CLAIR[champ]}.`);
  }
  if (genre === "correction" && operation.quantite === null && operation.prix === null && !operation.code) {
    throw new Error("Il manque ce qu'il faut corriger : le nombre de titres, le prix d'achat ou le code de cotation.");
  }
  for (const champ of CHAMPS_EN_NOMBRES) {
    const aRetirer = genre === "correction" && champ === "quantite" && operation[champ] === 0;
    if (operation[champ] !== null && operation[champ] <= 0 && !aRetirer) throw new Error(`Vérifie ${CHAMPS_EN_CLAIR[champ]} : il doit être plus grand que zéro.`);
  }
  if (operation.frais < 0) throw new Error("Les frais ne peuvent pas être négatifs.");
  const faiteLe = lireJour(operation.date);
  if (!faiteLe) throw new Error("La date s'écrit AAAA-MM-JJ.");
  if (faiteLe > jour) throw new Error("Cette date est dans le futur.");
  operation.date = faiteLe;
  return operation;
}

// ------------------------------------------------------------- trouver la ligne

function codeConnu(nom, valeurs) {
  const valeur = { nom, isin: "", code: "" };
  completerCodes([valeur], valeurs);
  return valeur.code;
}
const contientLesMots = (texte, morceau) => morceau !== "" && ` ${texte} `.includes(` ${morceau} `);

// Un achat est plus strict : « BNP Paribas », l'action, n'est pas l'ETF « BNP Paribas Easy S&P 500 ».
function trouverLaLigne(portefeuille, operation, valeurs) {
  const cherche = simplifier(operation.nom);
  let { code } = operation;
  if (code === "" || operation.genre === "correction") code = codeConnu(operation.nom, valeurs);
  const proches = [];
  for (const ligne of portefeuille.lignes) {
    const nom = simplifier(ligne.nom);
    const symbole = simplifier(ligne.code.split(":").at(-1));
    if (code && code === ligne.code) return ligne;
    if (nom === cherche || (symbole && symbole === cherche) || (ligne.isin && simplifier(ligne.isin) === cherche)) return ligne;
    if (operation.genre === "achat" && code) continue;
    if ((cherche.length >= 3 && nom.includes(cherche)) || (operation.genre !== "achat" && contientLesMots(cherche, nom))) proches.push(ligne);
  }
  if (proches.length === 1) return proches[0];
  if (proches.length > 1) throw new Error(`« ${operation.nom} » peut désigner plusieurs lignes : ${proches.map((ligne) => ligne.nom).join(", ")}.`);
  return null;
}

function ligneVoisine(portefeuille, operation, valeurs) {
  if (operation.code || codeConnu(operation.nom, valeurs)) return null;
  return portefeuille.lignes.find((ligne) => contientLesMots(simplifier(operation.nom), simplifier(ligne.nom))) ?? null;
}

// ------------------------------------------------------------- ce qui paraît étrange

function dejaFaite(operation, ligne, portefeuille) {
  const nom = ligne ? ligne.nom : operation.nom;
  return portefeuille.operations.some((ancienne) => ancienne.genre === operation.genre && ancienne.date === operation.date
    && simplifier(ancienne.nom ?? "") === simplifier(nom)
    && CHAMPS_EN_NOMBRES.every((champ) => (ancienne[champ] || null) === (operation[champ] || null)));
}

function douteSur(operation, ligne, portefeuille, cours, valeurs) {
  const { genre, quantite, prix, montant } = operation;
  if (dejaFaite(operation, ligne, portefeuille)) return "La même opération est déjà notée ce jour-là. C'en est bien une deuxième ?";
  if (genre === "achat" && !portefeuille.lignes.length && !peaVide(portefeuille)) {
    return "Aucune ligne n'est enregistrée. Est-ce le premier achat de ce PEA ? S'il contient déjà d'autres valeurs, il faut d'abord les donner.";
  }
  if (genre === "achat" && !ligne) {
    const voisine = ligneVoisine(portefeuille, operation, valeurs);
    if (voisine) return `« ${operation.nom} » est-elle une nouvelle valeur, ou la ligne « ${voisine.nom} » déjà en place ? Si c'est la même, reprends son nom exact.`;
  }
  if (["achat", "vente"].includes(genre) && prix !== null && cours) {
    if (quantite !== null && quantite >= 2 && Math.abs(prix / (cours * quantite) - 1) <= 0.15) {
      return `${ecrirePrix(prix)} ressemble au prix des ${ecrireQuantite(quantite)} titres ensemble, soit ${ecrirePrix(prix / quantite)} chacun. Il faut le prix d'un seul titre.`;
    }
    if (Math.abs(prix / cours - 1) > ECART_SUSPECT) return `Le dernier cours connu est de ${ecrirePrix(cours)}, et le prix donné de ${ecrirePrix(prix)}. Une virgule mal placée ?`;
  }
  if (genre === "dividende" && cours && ligne && connu(ligne.quantite) && montant > cours * ligne.quantite * DIVIDENDE_SUSPECT) {
    return `${ecrirePrix(montant)}, c'est beaucoup pour cette ligne, qui vaut environ ${ecrireEuros(cours * ligne.quantite)}. Une virgule mal placée ?`;
  }
  const luLe = portefeuille.lu_le ?? "";
  if (["achat", "vente", "gratuites", "division"].includes(genre) && luLe && operation.date < luLe && ligne) {
    return `Le portefeuille a été relu en entier le ${ecrireJour(luLe)}, après cette opération. Elle y est peut-être déjà comptée.`;
  }
  return "";
}

// Une banque refuse un versement au-dessus du plafond. Si le total le dépasse, un des chiffres est donc faux.
function douteSurLePlafond(montant, versements, plafond) {
  if (versements === null || versements + montant <= plafond) return "";
  return `Avec ce versement, le total serait de ${ecrireEuros(versements + montant)}, au-dessus du plafond de ${ecrireEuros(plafond)}. `
    + `Le total déjà noté (${ecrireEuros(versements)}) ou le plafond choisi est sans doute faux.`;
}

// ------------------------------------------------------------- refaire les calculs

// En dessous de zéro, le montant noté était périmé : on ne le connaît plus.
function bougerLesEspeces(portefeuille, montant) {
  if (!connu(portefeuille.especes)) return;
  const nouvelles = arrondi(portefeuille.especes + montant, 2);
  portefeuille.especes = nouvelles >= 0 ? nouvelles : null;
}

function acheter(portefeuille, operation, ligneTrouvee, valeurs) {
  const { quantite, prix, frais } = operation;
  const cout = quantite * prix + frais;
  let ligne = ligneTrouvee;
  if (!ligne) {
    ligne = {
      nom: operation.nom, isin: "", code: operation.code, quantite, pru: arrondi(cout / quantite, 4),
      cours_fichier: prix, valeur_fichier: null, date_achat: operation.date,
    };
    completerCodes([ligne], valeurs);
    portefeuille.lignes.push(ligne);
  } else {
    if (connu(ligne.quantite)) {
      if (connu(ligne.pru)) ligne.pru = arrondi((ligne.quantite * ligne.pru + cout) / (ligne.quantite + quantite), 4);
      ligne.quantite = arrondi(ligne.quantite + quantite, 6);
    }
    ligne.valeur_fichier = null;
  }
  bougerLesEspeces(portefeuille, -cout);
  let phrase = `achat de ${enTitres(quantite)} ${ligne.nom} à ${ecrirePrix(prix)}`;
  if (!ligneTrouvee) phrase += ", nouvelle ligne";
  else if (connu(ligne.quantite)) phrase += `, soit ${enTitres(ligne.quantite)} en tout${connu(ligne.pru) ? ` au prix moyen de ${ecrirePrix(ligne.pru)}` : ""}`;
  return [ligne, phrase];
}

function pasDansLePortefeuille(operation) {
  return new Error(`« ${operation.nom} » n'est pas dans le portefeuille.`);
}
const retirerLaLigne = (portefeuille, ligne) => portefeuille.lignes.splice(portefeuille.lignes.indexOf(ligne), 1);

function vendre(portefeuille, operation, ligne) {
  if (!ligne) throw pasDansLePortefeuille(operation);
  if (operation.tout) {
    operation.quantite = ligne.quantite;
    if (!connu(ligne.quantite)) { // on ne sait pas combien de titres sont partis, donc pas combien d'argent est entré
      portefeuille.especes = null;
      retirerLaLigne(portefeuille, ligne);
      return [ligne, `vente de toute la ligne ${ligne.nom}`];
    }
  }
  const { quantite, prix, frais } = operation;
  if (connu(ligne.quantite) && quantite > ligne.quantite + 0.000001) {
    throw new Error(`Vente de ${enTitres(quantite)} ${ligne.nom}, mais le portefeuille n'en compte que ${ecrireQuantite(ligne.quantite)}. Il faut d'abord le mettre à jour.`);
  }
  if (prix === null) {
    portefeuille.especes = null; // sans le prix de vente, les espèces ne sont plus connues
  } else {
    bougerLesEspeces(portefeuille, quantite * prix - frais);
    if (connu(ligne.pru)) operation.gain = arrondi((prix - ligne.pru) * quantite - frais, 2);
  }
  let phrase = `vente de ${enTitres(quantite)} ${ligne.nom}${prix === null ? "" : ` à ${ecrirePrix(prix)}`}`;
  if (connu(ligne.quantite)) {
    const reste = arrondi(ligne.quantite - quantite, 6);
    if (reste <= 0) {
      retirerLaLigne(portefeuille, ligne);
      return [ligne, `${phrase}, il n'en reste plus`];
    }
    ligne.quantite = reste;
    phrase += `, il en reste ${ecrireQuantite(reste)}`;
  }
  ligne.valeur_fichier = null;
  return [ligne, phrase];
}

// Une division, un regroupement ou des actions gratuites : plus de titres, chacun vaut moins, le total ne bouge pas.
function multiplier(portefeuille, ligne, facteur, jour) {
  if (connu(ligne.quantite)) ligne.quantite = arrondi(ligne.quantite * facteur, 6);
  for (const champ of ["pru", "cours_fichier", "cours_connu"]) if (connu(ligne[champ])) ligne[champ] = arrondi(ligne[champ] / facteur, 4);
  if (ligne.code) portefeuille.divisions.push({ code: ligne.code, facteur: arrondi(facteur, 6), date: jour });
}

function diviser(portefeuille, operation, ligne) {
  if (!ligne) throw pasDansLePortefeuille(operation);
  const { facteur } = operation;
  const avant = ligne.quantite;
  multiplier(portefeuille, ligne, facteur, operation.date);
  if (facteur === 1) return [ligne, `${ligne.nom} : ce n'est pas une division du titre, le cours a vraiment bougé`];
  let phrase = facteur > 1
    ? `division du titre ${ligne.nom} : un ancien en donne ${ecrireNombre(facteur, Number.isInteger(facteur) ? 0 : 2)}`
    : `regroupement du titre ${ligne.nom} : ${ecrireNombre(1 / facteur, 0)} anciens en donnent un`;
  if (connu(avant)) phrase += `, soit ${enTitres(ligne.quantite)}`;
  return [ligne, phrase];
}

function recevoirDesGratuites(portefeuille, operation, ligne) {
  if (!ligne) throw pasDansLePortefeuille(operation);
  if (!connu(ligne.quantite)) throw new Error(`Le nombre de titres ${ligne.nom} n'est pas connu : il faut d'abord le donner.`);
  const facteur = (ligne.quantite + operation.quantite) / ligne.quantite;
  operation.facteur = arrondi(facteur, 6);
  multiplier(portefeuille, ligne, facteur, operation.date);
  return [ligne, `actions gratuites ${ligne.nom} : ${enTitres(operation.quantite)} de plus, soit ${enTitres(ligne.quantite)}`];
}

// Un chiffre mal lu : la bonne valeur remplace l'ancienne. Zéro titre : la ligne n'a jamais existé.
function corriger(portefeuille, operation, ligne) {
  if (!ligne) throw pasDansLePortefeuille(operation);
  if (operation.quantite === 0) {
    retirerLaLigne(portefeuille, ligne);
    return [ligne, `ligne ${ligne.nom} retirée, elle n'est pas dans le PEA`];
  }
  const morceaux = [];
  if (operation.quantite !== null) {
    ligne.quantite = operation.quantite;
    ligne.valeur_fichier = null;
    for (const champ of ["estimee", "a_estimer", "cout"]) delete ligne[champ];
    morceaux.push(enTitres(operation.quantite));
  }
  if (operation.prix !== null) {
    ligne.pru = operation.prix;
    morceaux.push(`prix d'achat moyen de ${ecrirePrix(operation.prix)}`);
  }
  if (operation.code) {
    ligne.code = operation.code;
    morceaux.push(`code ${operation.code}`);
  }
  return [ligne, `correction : ${ligne.nom}, ${morceaux.join(", ")}`];
}

// Applique une opération à une copie du portefeuille. Avec un doute, rien ne change : il faut le lever, puis recommencer avec confirme.
function appliquerOperation(portefeuille, brute, jour, cours, confirme, valeurs) {
  const nouveau = JSON.parse(JSON.stringify(portefeuille));
  for (const champ of ["operations", "divisions"]) if (!Array.isArray(nouveau[champ])) nouveau[champ] = [];
  const operation = lireOperation(brute, jour);
  const { genre } = operation;
  if (nouveau.suivi === "aucun" && nouveau.lignes.length && SUR_UNE_LIGNE.includes(genre)) {
    throw new Error("Ce PEA n'est pas suivi, faute d'informations. Il faut d'abord donner toutes ses lignes.");
  }
  let ligne = CHAMPS_DES_OPERATIONS[genre].includes("nom") ? trouverLaLigne(nouveau, operation, valeurs) : null;
  const doute = douteSur(operation, ligne, nouveau, cours, valeurs);
  if (doute && !confirme) return { portefeuille, operation, phrase: "", doute };

  let phrase;
  if (genre === "achat") [ligne, phrase] = acheter(nouveau, operation, ligne, valeurs);
  else if (genre === "vente") [ligne, phrase] = vendre(nouveau, operation, ligne);
  else if (genre === "division") [ligne, phrase] = diviser(nouveau, operation, ligne);
  else if (genre === "gratuites") [ligne, phrase] = recevoirDesGratuites(nouveau, operation, ligne);
  else if (genre === "correction") [ligne, phrase] = corriger(nouveau, operation, ligne);
  else if (genre === "dividende") {
    bougerLesEspeces(nouveau, operation.montant);
    phrase = `dividende ${ligne ? ligne.nom : operation.nom} de ${ecrirePrix(operation.montant)}`;
  } else {
    bougerLesEspeces(nouveau, genre === "versement" ? operation.montant : -operation.montant);
    phrase = `${genre} de ${ecrirePrix(operation.montant)}`;
  }
  if (ligne) Object.assign(operation, { nom: ligne.nom, code: ligne.code });
  const premierAchat = genre === "achat" && !portefeuille.lignes.length;
  if (premierAchat) nouveau.manque = []; // la personne vient de le confirmer : il n'y a pas d'autre ligne
  if (premierAchat || (portefeuille.lignes.length && !nouveau.lignes.length)) {
    nouveau.lu_le = nouveau.lu_le || operation.date; // première ou dernière ligne : on connaît le PEA en entier
  }
  garderOperation(nouveau, operation, phrase, jour);
  return { portefeuille: nouveau, operation, phrase, doute: "" };
}

// Le versement qui ouvre le plan : un PEA tout neuf est vide, donc connu en entier. Le premier achat n'aura rien à confirmer.
function ouvrirLePea(portefeuille, operation) {
  if (operation.genre === "versement" && !portefeuille.lignes.length) Object.assign(portefeuille, { lu_le: operation.date, suivi: "", manque: [] });
}

function garderOperation(portefeuille, operation, phrase, jour) {
  const trace = Object.fromEntries(Object.entries(operation).filter(([, valeur]) => valeur));
  portefeuille.operations = [...portefeuille.operations, trace].slice(-OPERATIONS_MAX);
  portefeuille.changements = [...(portefeuille.date_maj === jour ? portefeuille.changements ?? [] : []), phrase];
  Object.assign(portefeuille, { date_maj: jour, confirme_le: "" });
  if (portefeuille.lignes.length && SUR_UNE_LIGNE.includes(operation.genre)) portefeuille.suivi = ""; // le niveau de suivi se déduit des lignes
}

// Après une division, un prix à surveiller se divise aussi.
function ajusterLesReperes(reperes, operation, facteur) {
  return reperes.map((repere) => {
    const copie = { ...repere };
    const meme = operation.code && copie.code === operation.code;
    if (meme || simplifier(copie.nom) === simplifier(operation.nom ?? "")) {
      for (const champ of ["sous", "au_dessus"]) if (copie[champ]) copie[champ] = arrondi(copie[champ] / facteur, 2);
    }
    return copie;
  });
}

// Les opérations de la première liste qui ne sont pas dans la deuxième.
function operationsEnPlus(une, autre) {
  const enClair = (operation) => JSON.stringify(Object.entries(operation).sort(([a], [b]) => (a < b ? -1 : 1)));
  const restantes = autre.map(enClair);
  return une.filter((operation) => {
    const place = restantes.indexOf(enClair(operation));
    if (place >= 0) restantes.splice(place, 1);
    return place < 0;
  });
}

// Revenir à une version précédente annule des opérations : le total versé et les prix surveillés suivent.
function suivreUnRetour(versements, reperes, remplacees, remises) {
  const changements = operationsEnPlus(remplacees, remises).map((operation) => [operation, -1]);
  // Au-delà du maximum, les plus anciennes ont été oubliées, pas annulées.
  if (remplacees.length < OPERATIONS_MAX) changements.push(...operationsEnPlus(remises, remplacees).map((operation) => [operation, 1]));
  for (const [operation, sens] of changements) {
    if (operation.genre === "versement" && versements !== null) versements = Math.min(PLAFOND_LE_PLUS_HAUT, Math.max(0, arrondi(versements + sens * operation.montant, 2)));
    const facteur = operation.facteur || 1;
    if (["division", "gratuites"].includes(operation.genre) && facteur !== 1) reperes = ajusterLesReperes(reperes, operation, sens === -1 ? 1 / facteur : facteur);
  }
  return { versements, reperes };
}

if (typeof module !== "undefined") module.exports = { appliquerOperation, ajusterLesReperes, douteSurLePlafond, suivreUnRetour };
