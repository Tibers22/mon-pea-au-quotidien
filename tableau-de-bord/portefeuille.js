// Lecture d'un portefeuille dans le navigateur : fichier, collage ou saisie.
// C'est le jumeau de moteur/portefeuille.py : mêmes règles, même liste de colonnes
// (donnees/colonnes.json). Le test tests/test_jumeaux.py vérifie qu'ils donnent
// le même résultat sur tous les fichiers du dossier « exemples ».

const MODELE_ISIN = /\b[A-Z]{2}[A-Z0-9]{9}[0-9]\b/g;
const LIGNES_ENTETE_MAX = 40;

function simplifier(texte) {
  return String(texte ?? "")
    .normalize("NFD")
    .replace(/\p{Mn}/gu, "")
    .toLowerCase()
    .replace(/[^\p{L}\p{N}]+/gu, " ")
    .trim();
}

function lireNombre(valeur) {
  if (typeof valeur === "number") return Number.isFinite(valeur) ? valeur : null;
  if (valeur === null || valeur === undefined || typeof valeur === "boolean" || valeur instanceof Date) return null;
  let texte = String(valeur).trim().toLowerCase();
  if (!texte) return null;
  for (const monnaie of ["euros", "euro", "eur", "usd", "gbp", "chf", "€", "$", "£", "%"]) {
    texte = texte.split(monnaie).join("");
  }
  texte = texte.trim();
  let negatif = false;
  if (texte.startsWith("(") && texte.endsWith(")")) {
    negatif = true;
    texte = texte.slice(1, -1);
  }
  if (/[\u2212\u2013-]/.test(texte)) {
    negatif = true;
    texte = texte.replace(/[\u2212\u2013-]/g, "");
  }
  texte = texte.replace(/[+'\u2019\s]/g, "");

  const virgules = texte.split(",").length - 1;
  const points = texte.split(".").length - 1;
  if (virgules && points) {
    if (texte.lastIndexOf(",") > texte.lastIndexOf(".")) {
      texte = texte.replace(/\./g, "").replace(/,/g, ".");
    } else {
      texte = texte.replace(/,/g, "");
    }
  } else if (virgules === 1) {
    texte = texte.replace(",", ".");
  } else if (virgules > 1) {
    texte = texte.replace(/,/g, "");
  } else if (points > 1) {
    texte = texte.replace(/\./g, "");
  }
  if (!/^(\d+(\.\d*)?|\.\d+)$/.test(texte)) return null;
  const nombre = parseFloat(texte);
  return negatif ? -nombre : nombre;
}

function isinValide(isin) {
  if (!/^[A-Z]{2}[A-Z0-9]{9}[0-9]$/.test(isin)) return false;
  let chiffres = "";
  for (const caractere of isin.slice(0, -1)) chiffres += parseInt(caractere, 36);
  let total = 0;
  let doubler = true;
  for (let position = chiffres.length - 1; position >= 0; position -= 1) {
    let chiffre = Number(chiffres[position]);
    if (doubler) {
      chiffre *= 2;
      if (chiffre > 9) chiffre -= 9;
    }
    total += chiffre;
    doubler = !doubler;
  }
  return (10 - (total % 10)) % 10 === Number(isin.slice(-1));
}

function chercherIsin(texte) {
  for (const candidat of String(texte ?? "").toUpperCase().match(MODELE_ISIN) ?? []) {
    if (isinValide(candidat)) return candidat;
  }
  return "";
}

// ------------------------------------------------------------ découper un texte

function choisirSeparateur(texte) {
  const lignes = texte.split(/\r\n|\r|\n/).slice(0, LIGNES_ENTETE_MAX);
  let meilleur = ";";
  let meilleurScore = 0;
  for (const separateur of ["\t", ";", "|", ","]) {
    let score = 0;
    for (const ligne of lignes) if (ligne.includes(separateur)) score += 1;
    if (score > meilleurScore) {
      meilleur = separateur;
      meilleurScore = score;
    }
  }
  return meilleur;
}

function tableauDepuisTexte(texte) {
  const separateur = choisirSeparateur(texte);
  const lignes = [];
  let ligne = [];
  let cellule = "";
  let entreGuillemets = false;
  const propre = texte.replace(/^\uFEFF/, "").replace(/\r\n?/g, "\n");
  for (let i = 0; i < propre.length; i += 1) {
    const caractere = propre[i];
    if (entreGuillemets) {
      if (caractere === '"' && propre[i + 1] === '"') {
        cellule += '"';
        i += 1;
      } else if (caractere === '"') {
        entreGuillemets = false;
      } else {
        cellule += caractere;
      }
    } else if (caractere === '"' && cellule === "") {
      entreGuillemets = true;
    } else if (caractere === separateur) {
      ligne.push(cellule.trim());
      cellule = "";
    } else if (caractere === "\n") {
      ligne.push(cellule.trim());
      lignes.push(ligne);
      ligne = [];
      cellule = "";
    } else {
      cellule += caractere;
    }
  }
  if (cellule !== "" || ligne.length) {
    ligne.push(cellule.trim());
    lignes.push(ligne);
  }
  return lignes;
}

// --------------------------------------------------------- reconnaître les colonnes

function celluleDe(ligne, numero) {
  if (numero === undefined || numero >= ligne.length || ligne[numero] === null || ligne[numero] === undefined) return "";
  return ligne[numero];
}

function colonneConvient(champ, numero, lignes) {
  let remplies = 0;
  let nombres = 0;
  for (const ligne of lignes) {
    const contenu = celluleDe(ligne, numero);
    if (String(contenu).trim() === "") continue;
    remplies += 1;
    if (lireNombre(contenu) !== null) nombres += 1;
  }
  if (remplies === 0) return ["isin", "code", "date_achat", "pru"].includes(champ);
  if (["quantite", "pru", "cours", "valorisation"].includes(champ)) return nombres * 2 >= remplies;
  if (champ === "nom") return nombres * 2 < remplies;
  return true;
}

function reconnaitreColonnes(entete, lignes, champs) {
  const intitules = Array.from(entete, simplifier);
  const colonnes = {};
  const prises = new Set();
  for (const [champ, synonymes] of Object.entries(champs)) {
    for (const exact of [true, false]) {
      for (const synonyme of synonymes) {
        intitules.forEach((intitule, numero) => {
          if (champ in colonnes || prises.has(numero) || intitule === "") return;
          const ressemble = exact ? intitule === synonyme : intitule.startsWith(synonyme + " ");
          if (ressemble && colonneConvient(champ, numero, lignes)) {
            colonnes[champ] = numero;
            prises.add(numero);
          }
        });
      }
    }
  }
  return colonnes;
}

function trouverEntete(tableau, champs) {
  let numeroEntete = -1;
  let meilleures = {};
  tableau.slice(0, LIGNES_ENTETE_MAX).forEach((ligne, numero) => {
    const colonnes = reconnaitreColonnes(ligne, tableau.slice(numero + 1, numero + 60), champs);
    const identifiable = "nom" in colonnes || "isin" in colonnes;
    if (identifiable && "quantite" in colonnes && Object.keys(colonnes).length > Object.keys(meilleures).length) {
      numeroEntete = numero;
      meilleures = colonnes;
    }
  });
  return [numeroEntete, meilleures];
}

// ------------------------------------------------------------- extraire les lignes

function lireLigne(ligne, colonnes) {
  let nom = String(celluleDe(ligne, colonnes.nom)).split(/\s+/).filter(Boolean).join(" ");
  let isin = chercherIsin(celluleDe(ligne, colonnes.isin));
  if (!isin) {
    for (const contenu of ligne) {
      isin = chercherIsin(contenu);
      if (isin) break;
    }
  }
  if (isin && nom.toUpperCase().includes(isin)) {
    nom = nom.replace(new RegExp(isin, "gi"), "").replace(/^[\s()\-–/]+|[\s()\-–/]+$/g, "");
  }
  return {
    nom,
    isin,
    code: "",
    quantite: lireNombre(celluleDe(ligne, colonnes.quantite)),
    pru: lireNombre(celluleDe(ligne, colonnes.pru)),
    cours_fichier: lireNombre(celluleDe(ligne, colonnes.cours)),
    valeur_fichier: lireNombre(celluleDe(ligne, colonnes.valorisation)),
  };
}

function fusionner(lignes, avertissements) {
  const resultat = [];
  for (const ligne of lignes) {
    const jumelle = resultat.findLast((deja) =>
      ligne.isin ? ligne.isin === deja.isin : simplifier(ligne.nom) === simplifier(deja.nom));
    if (!jumelle) {
      resultat.push(ligne);
      continue;
    }
    const total = jumelle.quantite === null || ligne.quantite === null ? null : jumelle.quantite + ligne.quantite;
    if (total !== null && jumelle.pru !== null && ligne.pru !== null) {
      const investi = jumelle.quantite * jumelle.pru + ligne.quantite * ligne.pru;
      jumelle.pru = Math.round((investi / total) * 10000) / 10000;
    } else {
      jumelle.pru = null;
    }
    jumelle.quantite = total;
    jumelle.valeur_fichier = (jumelle.valeur_fichier ?? null) === null || (ligne.valeur_fichier ?? null) === null
      ? null : jumelle.valeur_fichier + ligne.valeur_fichier;
    avertissements.push(`« ${jumelle.nom} » apparaissait deux fois : les deux lignes sont réunies.`);
  }
  return resultat;
}

function extraire(tableau, reference) {
  const avertissements = [];
  const ignorees = [];
  const intitules = {};
  let lignes = [];
  let especes = null;
  let total = null;
  let corps;

  let [numeroEntete, colonnes] = trouverEntete(tableau, reference.champs);
  if (numeroEntete < 0) {
    corps = tableau.filter((ligne) =>
      ligne.length >= 2 && String(ligne[0] ?? "").trim() !== "" && lireNombre(ligne[0]) === null && lireNombre(ligne[1]) !== null);
    if (!corps.length) return null;
    colonnes = { nom: 0, quantite: 1, pru: 2 };
    avertissements.push("Pas de ligne de titres : j'ai lu nom, quantité, prix d'achat. À confirmer.");
  } else {
    corps = tableau.slice(numeroEntete + 1);
    for (const [champ, numero] of Object.entries(colonnes)) {
      intitules[champ] = String(tableau[numeroEntete][numero]).trim();
    }
  }

  for (const ligne of corps) {
    if (ligne.every((contenu) => contenu === null || contenu === undefined || String(contenu).trim() === "")) continue;
    const fiche = lireLigne(ligne, colonnes);
    const nomSimple = simplifier(fiche.nom);
    if (reference.lignes_total.includes(nomSimple) && !fiche.isin && fiche.pru === null) {
      if (fiche.valeur_fichier !== null && !nomSimple.startsWith("sous ")) total = fiche.valeur_fichier;
      continue;
    }
    if (reference.lignes_especes.includes(nomSimple)) {
      const montant = fiche.valeur_fichier ?? fiche.quantite;
      if (montant !== null) especes = (especes ?? 0) + montant;
      continue;
    }
    if (!fiche.nom && !fiche.isin) continue;
    if (fiche.pru !== null && fiche.pru <= 0) fiche.pru = null;
    if (fiche.quantite === null || fiche.quantite <= 0) {
      if (!fiche.isin && fiche.pru === null && fiche.valeur_fichier === null) {
        ignorees.push({ ligne: fiche.nom, raison: "pas de quantité lisible" });
        continue;
      }
      fiche.quantite = null; // une vraie ligne, à compléter : le contrôle posera la question
    }
    lignes.push(fiche);
  }
  if (!lignes.length) return null;
  lignes = fusionner(lignes, avertissements);
  return { lignes, especes, total_fichier: total, colonnes: intitules, avertissements, ignorees };
}

function completerCodes(lignes, valeurs) {
  for (const ligne of lignes) {
    const connue = valeurs.find((valeur) =>
      ligne.isin ? ligne.isin === valeur.isin : simplifier(ligne.nom) === simplifier(valeur.nom));
    if (!connue) continue;
    ligne.isin = connue.isin;
    ligne.code = ligne.code || connue.code;
    if (!ligne.nom || (ligne.nom === ligne.nom.toUpperCase() && ligne.nom !== ligne.nom.toLowerCase())) ligne.nom = connue.nom;
  }
  return lignes.filter((ligne) => !ligne.code).map((ligne) => ligne.nom || ligne.isin);
}

function lirePortefeuille(tableaux, reference, valeurs) {
  let meilleur = null;
  for (const tableau of tableaux) {
    const resultat = extraire(tableau, reference);
    if (resultat && (!meilleur || resultat.lignes.length > meilleur.lignes.length)) meilleur = resultat;
  }
  if (!meilleur) {
    throw new Error("Je ne reconnais pas de lignes ici. Il faut au moins un nom (ou un code ISIN) et une quantité par ligne.");
  }
  meilleur.a_completer = completerCodes(meilleur.lignes, valeurs);
  return meilleur;
}

// ------------------------------------------------- ce qui manque, dit en clair

function enumerer(noms, maximum = 8) {
  if (noms.length <= 1) return noms.join("");
  if (noms.length > maximum) return `${noms.slice(0, maximum - 1).join(", ")} et ${noms.length - maximum + 1} autres`;
  return `${noms.slice(0, -1).join(", ")} et ${noms.at(-1)}`;
}

function ceQuiManque(portefeuille) {
  const nom = (ligne) => ligne.nom || ligne.isin;
  const estimees = portefeuille.lignes.filter((l) => l.a_estimer || l.estimee).map(nom);
  const inconnues = portefeuille.lignes.filter((l) => !l.a_estimer && !l.estimee && (l.quantite ?? null) === null).map(nom);
  const manque = [...(portefeuille.manque ?? [])];
  if (inconnues.length) manque.push(`le nombre de titres pour ${enumerer(inconnues)}`);
  if (estimees.length) manque.push(`le nombre exact de titres pour ${enumerer(estimees)}, estimé d'après la valeur affichée`);
  return manque;
}

function niveauDeSuivi(portefeuille) {
  if (portefeuille.suivi === "aucun" || !portefeuille.lignes.length) return "aucun";
  if (!portefeuille.lignes.some((l) => (l.quantite ?? null) !== null || l.a_estimer)) return "noms";
  return ceQuiManque(portefeuille).length ? "partiel" : "complet";
}

// Vrai si on sait que le PEA n'a aucune ligne : tout neuf, ou tout vendu. « lu_le » dit qu'il a été donné en entier.
function peaVide(portefeuille) {
  if (portefeuille.suivi === "aucun" || !portefeuille.lu_le) return false;
  return !portefeuille.lignes.length && !ceQuiManque(portefeuille).length;
}

if (typeof module !== "undefined") {
  module.exports = {
    simplifier, lireNombre, isinValide, chercherIsin, tableauDepuisTexte, lirePortefeuille, completerCodes, enumerer, ceQuiManque, niveauDeSuivi, peaVide,
  };
}
