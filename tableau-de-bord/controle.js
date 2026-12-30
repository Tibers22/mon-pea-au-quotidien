// Le contrôle d'un portefeuille avant de l'enregistrer : le jumeau de moteur/controle.py.
// Mêmes règles, mêmes phrases. Le test tests/test_controle.py compare les deux sur des
// centaines de fiches inventées : change toujours les deux fichiers ensemble.
//
// Il utilise les fonctions de portefeuille.js, chargé avant lui.

const ORIGINES_EN_IMAGES = ["captures", "photo", "pdf"]; // une image peut en cacher une autre
const CHAMPS_CHIFFRES = ["quantite", "pru", "cours", "valeur", "gain", "gain_pct"];
const AGE_MAX_DU_RELEVE = 45;
const PART_MINIMALE = 0.5;
const ECART_D_HORAIRE = 0.05;
const ZONE_DU_PEA = "AT BE BG CY CZ DE DK EE ES FI FR GR HR HU IE IS IT LI LT LU LV MT NL NO PL PT RO SE SI SK".split(" ");
const MOIS_EN_LETTRES = "janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split(" ");

const choixPossible = (valeur, libelle) => ({ valeur, libelle });
const ENVOYER = choixPossible("envoyer", "J'envoie une autre capture ou un fichier");
const CORRIGER = choixPossible("corriger", "Je corrige à la main");
const IMPOSSIBLE = choixPossible("impossible", "Je ne peux pas");

// ------------------------------------------------ écrire les nombres comme le moteur

const connu = (nombre) => nombre !== null && nombre !== undefined;
// Python arrondit 2,5 à 2 et 3,5 à 4 ; toFixed arrondit toujours vers le haut. On suit Python.
function fixer(nombre, decimales) {
  const echelle = Math.abs(nombre) * 10 ** decimales;
  if (echelle % 1 !== 0.5 || (nombre * 1024) % 1 !== 0) return nombre.toFixed(decimales);
  const pair = Math.floor(echelle) + (Math.floor(echelle) % 2);
  return ((Math.sign(nombre) * pair) / 10 ** decimales).toFixed(decimales);
}
const arrondi = (nombre, decimales) => Number(fixer(nombre, decimales));
function ecrireNombre(valeur, decimales = 2) {
  const [entiers, reste] = fixer(Math.abs(valeur), decimales).split(".");
  const texte = entiers.replace(/\B(?=(\d{3})+$)/g, "\u00a0") + (reste ? `,${reste}` : "");
  return arrondi(valeur, decimales) < 0 ? `\u2212${texte}` : texte;
}
const ecrireQuantite = (valeur) => ecrireNombre(valeur, 4).replace(/,?0+$/, (fin) => (fin.startsWith(",") || ecrireNombre(valeur, 4).includes(",") ? "" : fin));
const enTitres = (quantite) => `${ecrireQuantite(quantite)} titre${quantite >= 2 ? "s" : ""}`; // en français, le pluriel commence à deux
const ecrireEuros = (valeur, decimales = 0) => `${ecrireNombre(valeur, decimales)}\u00a0€`;
const ecrireEurosSignes = (valeur, decimales = 0) => (arrondi(valeur, decimales) > 0 ? "+" : "") + ecrireEuros(valeur, decimales);
const ecrireJour = (jour) => `${Number(jour.slice(8, 10)) === 1 ? "1er" : Number(jour.slice(8, 10))} ${MOIS_EN_LETTRES[Number(jour.slice(5, 7)) - 1]}`;
const enLignes = (nombre) => `${nombre} ligne${nombre > 1 ? "s" : ""}`;
const enMajuscule = (texte) => texte.charAt(0).toUpperCase() + texte.slice(1);

// Une date AAAA-MM-JJ ou JJ/MM/AAAA, ou une chaîne vide si elle n'existe pas.
function lireJour(texte) {
  const brut = String(texte ?? "").trim().slice(0, 10);
  const francais = /^(\d{1,2})[/-](\d{1,2})[/-](\d{4})$/.exec(brut);
  const jour = francais ? `${francais[3]}-${francais[2].padStart(2, "0")}-${francais[1].padStart(2, "0")}` : brut;
  if (!/^\d{4}-\d{2}-\d{2}$/.test(jour)) return "";
  const date = new Date(`${jour}T12:00:00Z`);
  return !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === jour ? jour : "";
}

// ------------------------------------------------------------------- petits outils

const nomLisible = (ligne) => ligne.nom || ligne.isin || "Ligne sans nom lisible";
const cleDeLigne = (ligne) => ligne.cle || simplifier(nomLisible(ligne)).replaceAll(" ", "-");
const memeLigne = (une, autre) => (une.isin && autre.isin ? une.isin === autre.isin : simplifier(une.nom) === simplifier(autre.nom));
const chercherLaMeme = (ligne, lignes) => lignes.find((autre) => memeLigne(ligne, autre)) ?? null;
const ecartPermis = (valeur, quantite) => Math.max(1, valeur * 0.003, quantite * 0.006);

function nouveauControle(reponses) {
  const controle = { questions: [], notes: [], manque: [] };
  const dejaDemandees = new Set();
  controle.demander = (id, constat, demande, choix, manque = "") => {
    let reponse = reponses[id];
    if (!choix.some((possible) => possible.valeur === reponse) || reponse === "envoyer" || reponse === "corriger") {
      if (!dejaDemandees.has(id)) controle.questions.push({ id, constat, demande, choix });
      dejaDemandees.add(id);
      reponse = "impossible";
    }
    if (reponse === "impossible" && manque && !controle.manque.includes(manque)) controle.manque.push(manque);
    return reponse;
  };
  return controle;
}

// ---------------------------------------------------------- lire la fiche de l'IA

function lireUneLigne(brute, controle) {
  const ligne = {
    nom: String(brute.nom || "").split(/\s+/).filter(Boolean).join(" "), isin: "", code: String(brute.code || "").trim().toUpperCase(),
    date_achat: String(brute.date_achat || ""), doutes: {}, cout: null, a_estimer: false,
  };
  const lu = String(brute.isin || "").trim();
  ligne.isin = chercherIsin(lu) || chercherIsin(ligne.nom);
  if (lu && !ligne.isin) controle.notes.push(`${ligne.nom || lu} : le code ISIN lu (${lu}) est faux, un caractère a dû être mal lu. Il est laissé de côté.`);
  if (brute.doutes && typeof brute.doutes === "object" && !Array.isArray(brute.doutes)) {
    for (const [champ, raison] of Object.entries(brute.doutes)) ligne.doutes[champ] = String(raison).trim().replace(/\.+$/, "");
  }
  for (const champ of CHAMPS_CHIFFRES) {
    const contenu = brute[champ];
    const texte = connu(contenu) ? String(contenu).trim() : "";
    let nombre = lireNombre(contenu);
    if (nombre === null && texte !== "") ligne.doutes[champ] = `« ${texte} » n'est pas un nombre lisible`;
    if (nombre !== null && nombre <= 0 && champ !== "gain" && champ !== "gain_pct") {
      if (champ === "quantite") ligne.doutes[champ] = `« ${texte} » n'est pas une quantité possible`;
      nombre = null;
    }
    ligne[champ] = nombre;
  }
  return ligne;
}

// « Total » avec une quantité est une vraie ligne (l'ancien nom de TotalEnergies), pas une somme.
const estUnTotal = (ligne, noms) => noms.includes(simplifier(ligne.nom)) && !ligne.isin && ligne.pru === null
  && ligne.quantite === null && !("quantite" in ligne.doutes);

function trierLesLignes(lecture, affiche, reference, controle) {
  const lignes = [];
  const anonymes = [];
  let especes = null;
  for (const [rang, brute] of (lecture.lignes ?? []).entries()) {
    if (!brute || typeof brute !== "object") continue;
    const ligne = Object.assign(lireUneLigne(brute, controle), { rangs: [rang] });
    if (reference.lignes_especes.includes(simplifier(ligne.nom))) {
      const montant = ligne.valeur ?? ligne.quantite;
      if (montant !== null) especes = (especes ?? 0) + montant;
    } else if (estUnTotal(ligne, reference.lignes_total)) {
      affiche.total ??= ligne.valeur;
    } else if (ligne.nom || ligne.isin) lignes.push(ligne);
    else if (Object.keys(ligne.doutes).length || chiffresEnClair(ligne)) anonymes.push(Object.assign(ligne, { cle: `ligne-${rang + 1}` }));
  }
  affiche.especes ??= especes;
  return [lignes, anonymes];
}

// ---------------------------------------------- les lignes dont le nom est illisible

// Ce qu'on a lu d'une ligne sans nom, pour que la personne la reconnaisse : « 3 titres, cours 128,22 € ».
function chiffresEnClair(ligne) {
  const morceaux = ligne.quantite !== null ? [enTitres(ligne.quantite)] : [];
  for (const [champ, mot] of [["pru", "prix d'achat"], ["cours", "cours"], ["valeur", "valeur"]]) {
    if (ligne[champ] !== null) morceaux.push(`${mot} ${ecrireEuros(ligne[champ], 2)}`);
  }
  return morceaux.join(", ");
}

// Vrai si deux lignes portent les mêmes chiffres : la même ligne, dont une capture a coupé le nom.
function memesChiffres(une, autre) {
  const communs = ["quantite", "pru", "cours", "valeur"].filter((champ) => une[champ] !== null && autre[champ] !== null);
  if (communs.some((champ) => une[champ] !== autre[champ])) return false;
  return communs.length >= 2 || communs.includes("valeur");
}

// Une ligne coupée en haut d'une capture est souvent entière sur l'autre : on la reconnaît à ses chiffres.
function ecarterLesReperees(anonymes, lignes) {
  const restantes = [];
  for (const anonyme of anonymes) {
    const jumelle = [...lignes, ...restantes].find((ligne) => memesChiffres(anonyme, ligne));
    if (jumelle) jumelle.rangs = [...jumelle.rangs, ...anonyme.rangs];
    else restantes.push(anonyme);
  }
  return restantes;
}

// Une ligne sans nom ne peut pas être suivie, mais elle existe : on le dit et on demande laquelle c'est.
function demanderLesNomsAbsents(anonymes, controle) {
  return anonymes.filter((ligne) => {
    const chiffres = chiffresEnClair(ligne);
    const constat = `Une ligne n'a pas de nom lisible${chiffres ? ` : ${chiffres}` : ""}${"nom" in ligne.doutes ? ` (${ligne.doutes.nom})` : ""}.`;
    const reponse = controle.demander(`nom:${cleDeLigne(ligne)}`, constat, "De quelle valeur s'agit-il ?",
      [CORRIGER, ENVOYER, choixPossible("ignorer", "Ce n'est pas une ligne de mon PEA"), IMPOSSIBLE], `le nom d'une ligne${chiffres ? ` (${chiffres})` : ""}`);
    ligne.sans_nom_sur = true;
    return reponse !== "ignorer";
  });
}

// La part des lignes lues dont on connaît le nom : en valeur quand on peut, sinon en nombre.
function partNommee(lignes) {
  const nommees = lignes.filter((ligne) => !ligne.sans_nom_sur);
  if (nommees.length === lignes.length) return 1;
  const [somme, inconnues] = sommeDesValeurs(lignes);
  return inconnues === 0 && somme > 0 ? sommeDesValeurs(nommees)[0] / somme : nommees.length / lignes.length;
}

// ------------------------------------------------------------------ ligne par ligne

function reunir(lignes, origine, controle) {
  const reunies = [];
  for (const ligne of lignes) {
    const jumelle = chercherLaMeme(ligne, reunies);
    if (!jumelle) { reunies.push(ligne); continue; }
    const rangs = [...jumelle.rangs, ...ligne.rangs];
    if (ORIGINES_EN_IMAGES.includes(origine)) reunirDeuxCaptures(jumelle, ligne, controle);
    else {
      additionner(jumelle, ligne);
      controle.notes.push(`« ${nomLisible(jumelle)} » apparaissait deux fois : les deux lignes sont réunies.`);
    }
    jumelle.rangs = rangs;
  }
  return reunies;
}

function additionner(ligne, autre) {
  if (ligne.quantite !== null && autre.quantite !== null) {
    const total = ligne.quantite + autre.quantite;
    ligne.pru = ligne.pru !== null && autre.pru !== null
      ? arrondi((ligne.quantite * ligne.pru + autre.quantite * autre.pru) / total, 4) : null;
    ligne.quantite = total;
  } else {
    ligne.quantite = null;
    ligne.pru = null;
  }
  for (const champ of ["valeur", "gain"]) ligne[champ] = ligne[champ] !== null && autre[champ] !== null ? ligne[champ] + autre[champ] : null;
  ligne.gain_pct = null;
  Object.assign(ligne.doutes, autre.doutes);
}

function reunirDeuxCaptures(ligne, autre, controle) {
  if (ligne.quantite !== null && autre.quantite !== null && ligne.quantite !== autre.quantite) {
    const nom = nomLisible(ligne);
    if (tombeJuste(ligne) !== tombeJuste(autre)) {
      if (tombeJuste(autre)) Object.assign(ligne, autre);
      controle.notes.push(`${nom} : deux quantités lues sur deux captures. Je garde ${ecrireQuantite(ligne.quantite)}, la seule qui donne la valeur affichée.`);
      return;
    }
    const une = ecrireQuantite(ligne.quantite);
    const deux = enTitres(autre.quantite);
    const reponse = controle.demander(`double:${cleDeLigne(ligne)}`, `${nom} apparaît deux fois, avec ${une} puis ${deux}.`,
      "Deux achats à additionner, ou une seule ligne mal lue ?", [
        choixPossible("additionner", `À additionner : ${enTitres(ligne.quantite + autre.quantite)}`),
        choixPossible("premiere", `Une seule ligne : ${enTitres(ligne.quantite)}`), choixPossible("seconde", `Une seule ligne : ${deux}`), IMPOSSIBLE,
      ]);
    if (reponse === "additionner") additionner(ligne, autre);
    else if (reponse === "seconde") Object.assign(ligne, autre);
    else if (reponse === "impossible") ligne.douteuse = true;
    return;
  }
  for (const champ of [...CHAMPS_CHIFFRES, "isin", "code", "nom"]) {
    if (ligne[champ] !== null && ligne[champ] !== "") continue;
    ligne[champ] = autre[champ];
    if (champ in ligne.doutes && !(champ in autre.doutes)) delete ligne.doutes[champ]; // la deuxième capture a levé le doute
  }
}

function quantiteCalculee(valeur, cours) {
  const brute = valeur / cours;
  const entiere = Math.floor(brute + 0.5);
  return entiere >= 1 && Math.abs(entiere * cours - valeur) <= ecartPermis(valeur, entiere) ? entiere : arrondi(brute, 4);
}

// L'écart entre quantité × cours et la valeur affichée, en part de la valeur. null si tout va bien.
function neCollePas(ligne) {
  if (ligne.quantite === null || ligne.cours === null || ligne.valeur === null) return null;
  const ecart = Math.abs(ligne.quantite * ligne.cours - ligne.valeur);
  return ecart <= ecartPermis(ligne.valeur, ligne.quantite) ? null : ecart / ligne.valeur;
}
const tombeJuste = (ligne) => ligne.quantite !== null && ligne.cours !== null && ligne.valeur !== null && neCollePas(ligne) === null;

function corrigerSiToutConcorde(ligne, controle) {
  if (ligne.gain === null || ligne.pru === null) return false;
  const vraie = quantiteCalculee(ligne.valeur, ligne.cours);
  if (Math.abs(vraie * ligne.pru - (ligne.valeur - ligne.gain)) > ecartPermis(ligne.valeur, vraie)) return false;
  controle.notes.push(`${nomLisible(ligne)} : ${enTitres(ligne.quantite)} à l'écran, mais la valeur et le gain affichés donnent ${ecrireQuantite(vraie)}. Je garde ${ecrireQuantite(vraie)}.`);
  ligne.quantite = vraie;
  delete ligne.doutes.quantite;
  return true;
}

function verifierLesQuantites(lignes, controle) {
  const comparables = lignes.filter((l) => l.quantite !== null && l.cours !== null && l.valeur !== null).length;
  const petitsEcarts = lignes.filter((l) => neCollePas(l) !== null && neCollePas(l) <= ECART_D_HORAIRE).length;
  const decalage = petitsEcarts >= 3 && petitsEcarts * 2 > comparables;
  if (decalage) controle.notes.push("Cours et valeurs n'ont pas été affichés au même moment : de petits écarts sont acceptés.");

  for (const ligne of lignes) {
    const nom = nomLisible(ligne);
    if (ligne.quantite === null && ligne.cours !== null && ligne.valeur !== null) {
      ligne.quantite = quantiteCalculee(ligne.valeur, ligne.cours);
      delete ligne.doutes.quantite;
      controle.notes.push(`${nom} : quantité absente de l'écran, calculée d'après la valeur et le cours : ${ecrireQuantite(ligne.quantite)}.`);
      continue;
    }
    const ecart = neCollePas(ligne);
    if (ecart !== null && !(decalage && ecart <= ECART_D_HORAIRE)) {
      if (corrigerSiToutConcorde(ligne, controle)) continue;
      const quantite = enTitres(ligne.quantite);
      const autre = quantiteCalculee(ligne.valeur, ligne.cours);
      const possibles = [choixPossible("oui", `C'est bien ${quantite}`)];
      if (Number.isInteger(autre)) possibles.push(choixPossible("calculee", `C'est ${enTitres(autre)}`));
      const reponse = controle.demander(`valeur:${cleDeLigne(ligne)}`,
        `${nom} : ${quantite} à ${ecrireEuros(ligne.cours, 2)}, soit ${ecrireEuros(ligne.quantite * ligne.cours, 2)}, mais la valeur lue est ${ecrireEuros(ligne.valeur, 2)}.`,
        "Un de ces chiffres est mal lu. Quelle est la bonne quantité ?", [...possibles, CORRIGER, ENVOYER, IMPOSSIBLE]);
      if (reponse === "calculee") ligne.quantite = autre;
      if (reponse === "impossible") ligne.douteuse = true;
      continue;
    }
    if (tombeJuste(ligne)) delete ligne.doutes.quantite; // le calcul tombe juste : le doute est levé
    if ("quantite" in ligne.doutes) {
      const possibles = ligne.quantite === null ? [CORRIGER, ENVOYER, IMPOSSIBLE]
        : [choixPossible("oui", `C'est bien ${ecrireQuantite(ligne.quantite)}`), CORRIGER, ENVOYER, IMPOSSIBLE];
      const reponse = controle.demander(`quantite:${cleDeLigne(ligne)}`, `${nom}, quantité : ${ligne.doutes.quantite}.`, "Quelle est la bonne quantité ?", possibles);
      if (reponse === "impossible") ligne.douteuse = true;
    }
  }
}

function verifierLesNoms(lignes, controle) {
  for (const ligne of lignes) {
    if (!("nom" in ligne.doutes)) continue;
    const reponse = controle.demander(`nom:${cleDeLigne(ligne)}`, `« ${nomLisible(ligne)} » : ${ligne.doutes.nom}.`, "De quelle valeur s'agit-il ?",
      [CORRIGER, ENVOYER, choixPossible("oui", "Le nom est juste"), IMPOSSIBLE], `le nom exact de « ${nomLisible(ligne)} »`);
    if (reponse === "impossible") { ligne.douteuse = true; ligne.sans_nom_sur = true; }
  }
}

function demanderLesQuantitesAbsentes(lignes, anciennes, controle) {
  const sans = lignes.filter((l) => l.quantite === null && !("quantite" in l.doutes));
  if (!sans.length) return;
  const avecValeur = sans.filter((l) => l.valeur !== null);
  const possibles = [];
  if (sans.every((l) => chercherLaMeme(l, anciennes)?.quantite)) possibles.push(choixPossible("garder", "Les mêmes que la dernière fois"));
  possibles.push(CORRIGER, ENVOYER);
  if (avecValeur.length) possibles.push(choixPossible("estimer", "Estime-les avec la valeur affichée et le cours du jour"));
  possibles.push(choixPossible("impossible", "Je ne peux pas : suis ces valeurs sans montants"));
  const reponse = controle.demander("quantites", `Le nombre de titres n'est pas visible pour ${enumerer(sans.map(nomLisible))}.`, "Combien de titres pour chacune ?", possibles);
  if (reponse === "garder") for (const ligne of sans) ligne.quantite = chercherLaMeme(ligne, anciennes).quantite;
  if (reponse === "estimer") for (const ligne of avecValeur) ligne.a_estimer = true;
}

function verifierLesPrixDAchat(lignes, anciennes, controle) {
  const repris = [];
  const absents = [];
  for (const ligne of lignes) {
    const nom = nomLisible(ligne);
    const valeur = ligne.valeur ?? (ligne.quantite !== null && ligne.cours !== null ? ligne.quantite * ligne.cours : null);
    let cout = null;
    if (valeur !== null && ligne.gain !== null) cout = valeur - ligne.gain;
    else if (valeur !== null && ligne.gain_pct !== null && ligne.gain_pct > -100) cout = valeur / (1 + ligne.gain_pct / 100);
    if (cout !== null && cout <= 0) cout = null;

    const ancienne = chercherLaMeme(ligne, anciennes);
    if (ligne.pru === null && !("pru" in ligne.doutes)) {
      if (cout !== null && ligne.quantite !== null) ligne.pru = arrondi(cout / ligne.quantite, 4);
      else if (ancienne?.pru && ancienne.quantite && ligne.quantite !== null && ligne.quantite <= ancienne.quantite) {
        ligne.pru = ancienne.pru; // vendre ne change pas le prix d'achat, racheter si
        repris.push(nom);
      }
    }
    if (ligne.quantite === null) ligne.cout = cout;

    let constat = "";
    if (ligne.douteuse) continue;
    if ("pru" in ligne.doutes) constat = `${nom}, prix d'achat : ${ligne.doutes.pru}.`;
    else if (ligne.pru !== null && cout !== null && ligne.quantite !== null) {
      const investi = ligne.quantite * ligne.pru;
      if (Math.abs(investi - cout) > Math.max(2, cout * 0.01, ligne.quantite * 0.006)) {
        constat = `${nom} : avec un prix d'achat de ${ecrireEuros(ligne.pru, 2)}, le gain serait de ${ecrireEurosSignes(valeur - investi, 2)}, mais l'écran affiche ${ecrireEurosSignes(valeur - cout, 2)}.`;
      }
    } else if (ligne.pru !== null && ligne.cours !== null) {
      const rapport = ligne.cours / ligne.pru;
      if (rapport > 30 || rapport < 1 / 30) constat = `${nom} : acheté ${ecrireEuros(ligne.pru, 2)} et coté ${ecrireEuros(ligne.cours, 2)}, l'écart est énorme.`;
    }
    if (constat) {
      const possibles = [CORRIGER];
      if (ligne.pru !== null) possibles.push(choixPossible("oui", `C'est bien ${ecrireEuros(ligne.pru, 2)}`));
      possibles.push(choixPossible("impossible", "Je ne peux pas : continue sans prix d'achat"));
      if (controle.demander(`prix:${cleDeLigne(ligne)}`, constat, "Quel est le bon prix d'achat ?", possibles) === "impossible") ligne.prix_douteux = true;
    } else if (ligne.pru === null && cout === null) absents.push(nom);
  }
  if (repris.length) controle.notes.push(`Prix d'achat repris de la dernière fois pour ${enumerer(repris)}.`);
  if (absents.length) controle.notes.push(`Pas de prix d'achat pour ${enumerer(absents)} : la plus-value ne sera pas affichée. Il reste facultatif.`);
}

// ------------------------------------------------------------------- vue d'ensemble

function verifierLEnveloppe(lignes, controle) {
  const etrangeres = lignes.filter((l) => l.isin && !ZONE_DU_PEA.includes(l.isin.slice(0, 2)));
  if (!etrangeres.length) return lignes;
  const noms = etrangeres.map((l) => `${nomLisible(l)} (${l.isin.slice(0, 2)})`);
  const reponse = controle.demander("enveloppe", `${enumerer(noms)} : le code de ces titres vient d'un pays dont les actions n'entrent pas dans un PEA, en principe.`,
    "Est-ce bien le relevé du PEA, et pas celui d'un compte-titres ?",
    [choixPossible("oui", "Oui, c'est mon PEA"), ENVOYER, choixPossible("retirer", "Retire ces lignes"), choixPossible("impossible", "Je ne sais pas")]);
  return reponse === "retirer" ? lignes.filter((l) => !etrangeres.includes(l)) : lignes;
}

function sommeDesValeurs(lignes) {
  let somme = 0;
  let inconnues = 0;
  for (const ligne of lignes) {
    if (ligne.valeur !== null) somme += ligne.valeur;
    else if (ligne.quantite !== null && ligne.cours !== null) somme += ligne.quantite * ligne.cours;
    else inconnues += 1;
  }
  return [somme, inconnues];
}

// Ce qui manque pour arriver au total affiché. Le total compte parfois les espèces, parfois non.
function ecartAvecLeTotal(affiche, somme) {
  if (affiche.titres !== null) return [affiche.titres, affiche.titres - somme];
  if (affiche.total === null) return [null, null];
  let ecart = affiche.total - somme;
  if (affiche.especes !== null && Math.abs(ecart - affiche.especes) < Math.abs(ecart)) ecart -= affiche.especes;
  return [affiche.total, ecart];
}

function verifierQueToutYEst(lignes, lecture, affiche, controle) {
  const enImages = ORIGINES_EN_IMAGES.includes(lecture.origine);
  const lues = lignes.length;
  const [somme, inconnues] = sommeDesValeurs(lignes);
  const [total, ecart] = ecartAvecLeTotal(affiche, somme);
  let constats = [];
  let manque = "";
  let part = 1;
  let verifie = false;
  if (affiche.lignes !== null && affiche.lignes >= 1) {
    const annoncees = Math.trunc(affiche.lignes);
    verifie = annoncees === lues;
    part = Math.min(part, lues / annoncees);
    if (annoncees !== lues) {
      constats.push(`l'écran annonce ${enLignes(annoncees)}, j'en lis ${lues}`);
      manque = annoncees > lues ? `${enLignes(annoncees - lues)} sur ${annoncees}` : "une explication sur le nombre de lignes";
    }
  }
  if (total !== null && total > 0) {
    const marge = Math.max(2, total * 0.005);
    // Le total et les lignes n'ont pas toujours la même heure, d'où la marge. Mais s'il manque aussi une ligne
    // au compte, un petit écart est sans doute cette ligne : on ne le laisse pas passer.
    const uneLigneManque = affiche.lignes !== null && Math.trunc(affiche.lignes) > lues && ecart > 2;
    if (Math.abs(ecart) <= marge && inconnues === 0 && !uneLigneManque) {
      verifie = true;
      constats = []; // le compte est bon en euros : le nombre annoncé parlait d'autre chose
      manque = "";
      part = 1;
    } else if ((ecart > marge || uneLigneManque) && inconnues === 0) {
      part = Math.min(part, somme / total);
      constats.push(`les lignes lues font ${ecrireEuros(somme, 2)}, il manque ${ecrireEuros(ecart, 2)} pour arriver au total affiché`);
      manque = `des lignes pour environ ${ecrireEuros(ecart)}`;
    } else if (ecart < -marge) {
      constats.push(`les lignes lues font ${ecrireEuros(somme, 2)}, soit ${ecrireEuros(-ecart, 2)} de plus que le total affiché`);
      manque = `une explication sur ${ecrireEuros(-ecart)} en trop`;
    }
  }
  let demande = "Manque-t-il une ligne, ou un chiffre est-il mal lu ?";
  let possibles = [ENVOYER, CORRIGER, choixPossible("oui", "Le compte est bon quand même"), IMPOSSIBLE];
  if (!constats.length && !verifie && lues && enImages) {
    constats.push(`je lis ${enLignes(lues)}, mais rien à l'écran ne permet de vérifier que tout y est`);
    manque = "la certitude que toutes les lignes y sont";
    demande = "Est-ce que tout y est ?";
    possibles = [choixPossible("oui", "Oui, tout y est"), ENVOYER, choixPossible("impossible", "Je ne sais pas")];
  } else if (ecart !== null && ecart > 0 && affiche.especes === null && affiche.titres === null) {
    possibles.unshift(choixPossible("especes", `Ces ${ecrireEuros(ecart, 2)} sont les espèces, pas encore investies`));
  }
  if (constats.length) {
    const reponse = controle.demander("complet", `${enMajuscule(constats.join(" ; "))}.`, demande, possibles, manque);
    if (reponse === "especes") affiche.especes = arrondi(ecart, 2);
    return reponse === "oui" || reponse === "especes" ? [true, 1] : [false, part];
  }
  return [verifie || !enImages, part];
}

// Aucune ligne lue. Vrai si le PEA est vraiment vide : l'écran le dit, ou la personne le confirme.
// Un écran qui ne montre que des espèces ne suffit pas : les titres sont parfois sur une autre page.
function verifierQuIlEstVide(affiche, reponses, controle) {
  if (affiche.lignes === 0 || affiche.titres === 0 || reponses.complet === "especes") return true;
  if (affiche.especes === null) {
    controle.manque.push("les lignes du PEA");
    return false;
  }
  return controle.demander("vide", `Je ne vois aucune ligne, seulement ${ecrireEuros(affiche.especes, 2)} d'espèces.`, "Ton PEA est-il vide pour l'instant ?",
    [choixPossible("oui", "Oui, je n'ai encore rien acheté"), ENVOYER, IMPOSSIBLE], "les lignes du PEA") === "oui";
}

function verifierLIllisible(lecture, controle) {
  const passages = (Array.isArray(lecture.illisible) ? lecture.illisible : []).map((p) => String(p).trim().replace(/\.+$/, "")).filter(Boolean);
  if (!passages.length) return;
  controle.demander("illisible", `Illisible : ${passages.join(" ; ")}.`, "Cette partie peut-elle être renvoyée, ou tapée ?",
    [ENVOYER, CORRIGER, choixPossible("oui", "Ce n'est pas une ligne de mon PEA"), IMPOSSIBLE], "ce qui est illisible sur les images");
}

function verifierLaDate(lecture, jour, controle) {
  const releve = lireJour(lecture.date);
  if (!releve || (new Date(`${jour}T12:00:00Z`) - new Date(`${releve}T12:00:00Z`)) / 86400000 <= AGE_MAX_DU_RELEVE) return;
  const quand = `${ecrireJour(releve)} ${Number(releve.slice(0, 4))}`;
  controle.demander("date", `Ce relevé date du ${quand}.`, "Des achats ou des ventes depuis ?",
    [choixPossible("oui", "Rien n'a changé depuis"), CORRIGER, ENVOYER, IMPOSSIBLE], `ce qui a changé depuis le ${quand}`);
}

function comparerALaDerniereFois(lignes, anciennes, toutYEst, controle) {
  const changements = [];
  for (const ligne of lignes) {
    const ancienne = chercherLaMeme(ligne, anciennes);
    if (!ancienne) {
      if (anciennes.length) changements.push(`Nouvelle ligne : ${nomLisible(ligne)}${ligne.quantite !== null ? `, ${enTitres(ligne.quantite)}` : ""}`);
      continue;
    }
    if (!ligne.code) ligne.code = ancienne.code || "";
    const avant = ancienne.quantite;
    const apres = ligne.quantite;
    if (!avant || !apres || avant === apres) continue;
    changements.push(`${nomLisible(ligne)} : ${enTitres(avant)} avant, ${ecrireQuantite(apres)} maintenant`);
    if (Math.max(avant, apres) / Math.min(avant, apres) >= 9 && (ligne.cours === null || ligne.valeur === null) && !ligne.douteuse) {
      const reponse = controle.demander(`saut:${cleDeLigne(ligne)}`, `${nomLisible(ligne)} passe de ${ecrireQuantite(avant)} à ${enTitres(apres)}.`,
        "Est-ce juste (gros achat, division du titre), ou une virgule est-elle mal lue ?", [choixPossible("oui", "C'est juste"), CORRIGER, IMPOSSIBLE]);
      if (reponse === "impossible") ligne.douteuse = true;
    }
  }
  const disparues = anciennes.filter((ancienne) => !chercherLaMeme(ancienne, lignes));
  if (!disparues.length) return changements;
  const noms = disparues.map(nomLisible);
  const reponse = toutYEst ? "oui" : controle.demander("disparues", `Présentes la dernière fois, absentes cette fois : ${enumerer(noms)}.`,
    "Vendues, ou une capture manque-t-elle ?", [choixPossible("oui", "Vendues"), ENVOYER, choixPossible("garder", "Garde-les comme avant"), IMPOSSIBLE],
    `ce que sont devenues ces lignes : ${enumerer(noms)}`);
  if (reponse === "garder") {
    for (const ancienne of disparues) {
      lignes.push({
        nom: ancienne.nom || "", isin: ancienne.isin || "", code: ancienne.code || "", date_achat: ancienne.date_achat || "", doutes: {}, cout: null,
        a_estimer: false, rangs: [], cours: null, valeur: null, gain: null, gain_pct: null, quantite: ancienne.quantite ?? null, pru: ancienne.pru ?? null,
      });
    }
  } else changements.push(...noms.map((nom) => `${nom} n'y est plus`));
  return changements;
}

// ------------------------------------------------------------------------- le bilan

const CONCLUSIONS = {
  complet: "Rien ne manque : le PEA peut être suivi en entier.",
  partiel: "Suivi partiel : la newsletter suivra ce qui est connu et rappellera ce qui manque.",
  noms: "Suivi des noms seulement : cours et actualité de ces valeurs, sans poids ni montants.",
  aucun: "Pas assez d'informations : la newsletter fera comme si tu n'avais pas de PEA, jusqu'à ce que tu en donnes plus.",
  vide: "Ton PEA n'a encore aucune ligne : la newsletter le suivra dès ton premier achat.",
};

function ligneRangee(ligne) {
  const rangee = {
    nom: ligne.nom, isin: ligne.isin, code: ligne.code, quantite: ligne.douteuse ? null : ligne.quantite,
    pru: ligne.douteuse || ligne.prix_douteux ? null : ligne.pru, cours_fichier: ligne.cours, valeur_fichier: ligne.valeur, date_achat: ligne.date_achat,
  };
  if (ligne.a_estimer && !ligne.douteuse) Object.assign(rangee, { a_estimer: true, cout: ligne.cout });
  return rangee;
}

function resumerLaLigne(ligne) {
  let texte = nomLisible(ligne);
  if (ligne.cle) return `${texte} : ${chiffresEnClair(ligne) || "aucun chiffre lu"}`;
  if (ligne.quantite !== null) {
    texte += ` : ${enTitres(ligne.quantite)}${ligne.pru !== null ? `, acheté${ligne.quantite >= 2 ? "s" : ""} ${ecrireEuros(ligne.pru, 2)}` : ""}`;
  } else if (ligne.valeur !== null) texte += ` : ${ecrireEuros(ligne.valeur, 2)}, nombre de titres inconnu`;
  else texte += " : nombre de titres inconnu";
  return ligne.douteuse ? `${texte} (à confirmer)` : texte;
}

// « reference » est donnees/colonnes.json, « valeurs » la liste de donnees/valeurs.json, « jour » s'écrit AAAA-MM-JJ.
function controler(lecture, ancien, jour, reference, valeurs) {
  const anciennes = ancien && ancien.origine !== "exemple" ? ancien.lignes ?? [] : [];
  const reponses = lecture.reponses && typeof lecture.reponses === "object" ? lecture.reponses : {};
  const controle = nouveauControle(reponses);
  const origine = lecture.origine || "texte";
  const donne = lecture.affiche && typeof lecture.affiche === "object" ? lecture.affiche : {};
  const affiche = Object.fromEntries(["lignes", "titres", "especes", "total"].map((champ) => [champ, lireNombre(donne[champ])]));

  const [triees, sansNom] = trierLesLignes(lecture, affiche, reference, controle);
  completerCodes(triees, valeurs);
  let lignes = reunir(triees, origine, controle);
  const anonymes = demanderLesNomsAbsents(ecarterLesReperees(sansNom, lignes), controle);
  lignes = verifierLEnveloppe(lignes, controle);
  verifierLesNoms(lignes, controle);
  verifierLesQuantites(lignes, controle);
  const [toutYEst, partLue] = verifierQueToutYEst([...lignes, ...anonymes], lecture, affiche, controle);
  const part = partLue * partNommee([...lignes, ...anonymes]);
  verifierLIllisible(lecture, controle);
  demanderLesQuantitesAbsentes(lignes, anciennes, controle);
  verifierLesPrixDAchat(lignes, anciennes, controle);
  const changements = comparerALaDerniereFois(lignes, anciennes, toutYEst && !anonymes.length, controle);
  verifierLaDate(lecture, jour, controle);

  const toutes = [...lignes, ...anonymes];
  const gardees = toutes.filter((ligne) => !ligne.sans_nom_sur);
  const rangees = gardees.map(ligneRangee);
  const vide = !rangees.length && !controle.manque.length && lecture.suivi !== "aucun" && verifierQuIlEstVide(affiche, reponses, controle);
  let suivi = niveauDeSuivi({ lignes: rangees, manque: controle.manque });
  if (suivi !== "aucun" && part < PART_MINIMALE && lecture.suivi !== "partiel") suivi = "aucun";
  if (lecture.suivi === "aucun") suivi = "aucun";
  return {
    lignes: rangees, lues: toutes.map(resumerLaLigne), cles: toutes.map(cleDeLigne), rangs: toutes.map((ligne) => ligne.rangs), especes: affiche.especes, questions: controle.questions, notes: controle.notes, changements,
    manque: controle.manque, manque_en_clair: ceQuiManque({ lignes: rangees, manque: controle.manque }), suivi, vide, conclusion: CONCLUSIONS[vide ? "vide" : suivi],
    a_completer: gardees.filter((ligne) => !ligne.code).map(nomLisible), origine, date: String(lecture.date || ""),
  };
}

// Met un fichier ou un collage, déjà lu par portefeuille.js, sous la forme d'une fiche de lecture.
const ficheDepuisUnFichier = (lu, origine = "fichier") => ({
  origine, date: "", illisible: [], affiche: { especes: lu.especes, total: lu.total_fichier },
  lignes: lu.lignes.map((l) => ({
    nom: l.nom, isin: l.isin, code: l.code, quantite: l.quantite, pru: l.pru, cours: l.cours_fichier, valeur: l.valeur_fichier, date_achat: l.date_achat ?? "",
  })),
});

if (typeof module !== "undefined") {
  module.exports = { controler, ficheDepuisUnFichier, ecrireQuantite, ecrireEuros, lireJour };
}
