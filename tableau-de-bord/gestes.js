// Raconter un achat, une vente, un versement. Et noter ses repères : pourquoi cette valeur, quel poids, quel prix.
//
// Les calculs sont dans operations.js, le jumeau du moteur. Ici, seulement les formulaires.
// Ce fichier ne contient que des fonctions : page.js les branche au démarrage.

const AUTRES_GESTES = [["dividende", "Un dividende reçu"], ["retrait", "Un retrait"], ["division", "Une division du titre"], ["gratuites", "Des actions gratuites"]];
const GESTES = {
  achat: ["Qu'as-tu acheté ?", ["nom", "quantite", "prix", "frais", "date"]],
  vente: ["Qu'as-tu vendu ?", ["nom", "quantite", "prix", "frais", "date"]],
  versement: ["Combien as-tu versé ?", ["montant", "date"]],
  dividende: ["Que s'est-il passé ?", ["nom", "montant", "date"]],
  retrait: ["Que s'est-il passé ?", ["montant", "date"]],
  division: ["Que s'est-il passé ?", ["nom", "facteur", "date"]],
  gratuites: ["Que s'est-il passé ?", ["nom", "quantite", "date"]],
};
const CHAMPS_DU_GESTE = {
  nom: "Valeur", quantite: "Nombre de titres", prix: "Prix d'un titre (€)", frais: "Frais (€), facultatif",
  montant: "Montant (€)", facteur: "Titres reçus pour un ancien", date: "Date",
};

// ------------------------------------------------------------- achats, ventes, versements

// « premier » : c'est le versement qui ouvre le plan, donc la date des cinq ans et le début du total versé.
function ouvrirLeGeste(genre, valeurs = {}, premier = false) {
  etat.geste = { genre, premier, valeurs: { date: maintenantAParis().jour, ...valeurs }, doute: "", erreur: "", fait: null };
  dessinerGeste();
  $("operation").scrollIntoView({ block: "nearest" });
  $("operation").querySelector("input:not([type=radio])")?.focus({ preventScroll: true });
}
function fermerLeGeste() {
  etat.geste = null;
  dessinerGeste();
}

// Le lien « Noter mon achat » d'un mail : le formulaire s'ouvre, avec la valeur habituelle si on la reconnaît.
function ouvrirLAchatRegulier() {
  const nom = reponse("pea.achat_quoi").trim();
  let connue = "";
  try { connue = trouverLaLigne(etat.portefeuille, { genre: "vente", nom, code: "" }, D.valeurs)?.nom ?? trouverValeur(nom)?.nom ?? ""; } catch { /* plusieurs lignes possibles : elle choisira */ }
  ouvrirLeGeste("achat", { nom: nom ? connue : "" });
}

// Le dernier cours relevé par la newsletter, pour repérer une virgule mal placée.
function dernierCours(code) {
  for (const page of etat.journal) {
    const cours = page.releve?.cours?.[code];
    if (code && typeof cours === "number") return { cours, jour: page.releve.seance || page.date };
  }
  return null;
}
function coursDuGeste(nom) {
  let code = "";
  try { code = trouverLaLigne(etat.portefeuille, { genre: "achat", nom, code: "" }, D.valeurs)?.code ?? ""; } catch { return null; }
  return dernierCours(code || codeConnu(nom, D.valeurs))?.cours ?? null;
}

function faireLeGeste(confirme = false) {
  const { geste } = etat;
  Object.assign(geste, { doute: "", erreur: "" });
  if (etat.portefeuille.origine === "exemple") etat.portefeuille = { ...PORTEFEUILLE_VIDE };
  const { jour } = maintenantAParis();
  let resultat;
  try {
    if (etat.attente) throw new Error("Une lecture de ton PEA attend encore une réponse, en haut de la page. Règle-la d'abord, sinon ton opération serait perdue.");
    resultat = appliquerOperation(etat.portefeuille, { genre: geste.genre, ...geste.valeurs }, jour, geste.valeurs.nom ? coursDuGeste(geste.valeurs.nom) : null, confirme, D.valeurs);
  } catch (erreur) {
    geste.erreur = erreur.message;
    dessinerGeste();
    return;
  }
  if (geste.genre === "versement" && !resultat.doute && !confirme) {
    resultat.doute = douteSurLePlafond(resultat.operation.montant, reponse("pea.versements"), PLAFONDS[reponse("pea.plafond")]);
  }
  if (resultat.doute) {
    geste.doute = resultat.doute;
    dessinerGeste();
    return;
  }
  const avant = {
    portefeuille: copie(etat.portefeuille),
    reglages: { "pea.versements": reponse("pea.versements"), "pea.reperes": reponse("pea.reperes"), "pea.ouverture": reponse("pea.ouverture") },
  };
  const especesPerdues = connu(etat.portefeuille.especes) && !connu(resultat.portefeuille.especes);
  garderUneVersion(avant.portefeuille, true);
  if (geste.premier) ouvrirLePea(resultat.portefeuille, resultat.operation);
  etat.portefeuille = { ...PORTEFEUILLE_VIDE, ...resultat.portefeuille };
  enregistrer("portefeuille");
  suivreLesReglages(resultat.operation, geste.premier);
  const remarques = [];
  if (especesPerdues) remarques.push("Les espèces notées ne collent plus avec cette opération : elles ne sont plus comptées.");
  if (geste.premier) remarques.push("La date et le montant sont rangés dans « Le plan » : le plafond et les cinq ans sont suivis.");
  if (geste.genre === "versement" && reponse("pea.versements") === null) remarques.push("Pour suivre le plafond, indique le total déjà versé dans « Le plan ».");
  if (geste.genre === "versement" && !reponse("pea.ouverture")) remarques.push("Si c'est ton premier versement, note aussi sa date dans « Le plan » : les cinq ans partent de là.");
  etat.geste = { ...geste, valeurs: { date: jour }, fait: { phrase: resultat.phrase, remarques, avant } };
  dessinerPortefeuille();
  dessinerAvis();
}

// Un versement compte dans le plafond, une division change les prix surveillés.
function suivreLesReglages(operation, premier) {
  const versements = reponse("pea.versements");
  if (premier) changerPlusieurs({ "pea.ouverture": operation.date, "pea.versements": operation.montant });
  else if (operation.genre === "versement" && versements !== null) changer("pea.versements", Math.min(PLAFOND_LE_PLUS_HAUT, arrondi(versements + operation.montant, 2)));
  if (["division", "gratuites"].includes(operation.genre) && operation.facteur !== 1) changer("pea.reperes", ajusterLesReperes(reponse("pea.reperes"), operation, operation.facteur));
}

function annulerLeGeste() {
  const { avant } = etat.geste.fait;
  etat.portefeuille = avant.portefeuille;
  etat.versions = etat.versions.slice(1);
  rangerAPart("portefeuille/versions", { versions: etat.versions });
  enregistrer("portefeuille");
  changerPlusieurs(avant.reglages);
  etat.geste = null;
  dessinerPortefeuille();
  dessinerAvis();
}

function champDuGeste(cle) {
  const { valeurs, genre } = etat.geste;
  const champ = creer("input", {
    type: cle === "date" ? "date" : "text", id: `geste-${cle}`, value: valeurs[cle] ?? "", autocomplete: "off",
    list: cle === "nom" ? "liste-valeurs" : undefined, inputmode: ["nom", "date"].includes(cle) || genre === "vente" ? undefined : "decimal",
    max: cle === "date" ? maintenantAParis().jour : undefined, placeholder: genre === "vente" && cle === "quantite" ? "ou « tout »" : cle === "facteur" ? "2" : undefined,
    oninput: () => { valeurs[cle] = champ.value; },
    onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); faireLeGeste(); } },
  });
  return creer("label", { class: cle === "nom" ? "grand" : undefined }, CHAMPS_DU_GESTE[cle], champ);
}

function dessinerGeste() {
  const { geste } = etat;
  const zone = $("operation");
  zone.hidden = !geste || Boolean(etat.lecture);
  for (const bouton of document.querySelectorAll("[data-geste]")) {
    const autre = bouton.dataset.geste === "dividende" && AUTRES_GESTES.some(([genre]) => genre === geste?.genre);
    bouton.setAttribute("aria-pressed", String(Boolean(geste) && !geste.fait && (autre || bouton.dataset.geste === geste.genre)));
  }
  if (zone.hidden) return;
  if (geste.fait) {
    remplir(zone, creer("p", { role: "status" }, creer("b", {}, "C'est noté : "), `${geste.fait.phrase}.`), ...geste.fait.remarques.map((texte) => creer("p", { class: "aide" }, texte)),
      creer("div", { class: "boutons" }, creer("button", { type: "button", class: "secondaire", onclick: fermerLeGeste }, "D'accord"),
        creer("button", { type: "button", class: "secondaire", onclick: () => ouvrirLeGeste(geste.genre) }, "Une autre"),
        creer("button", { type: "button", class: "lien", onclick: annulerLeGeste }, "Annuler")));
    return;
  }
  const [titre, champs] = GESTES[geste.genre];
  const autres = AUTRES_GESTES.some(([genre]) => genre === geste.genre);
  remplir(zone, creer("h3", {}, titre),
    autres ? creer("div", { class: "segments", role: "radiogroup", "aria-label": titre }, AUTRES_GESTES.map(([genre, texte]) => creer("label", {},
      creer("input", { type: "radio", name: "autre-geste", value: genre, checked: genre === geste.genre, onchange: () => ouvrirLeGeste(genre, geste.valeurs) }), creer("span", {}, texte)))) : null,
    creer("div", { class: "saisie geste" }, champs.map(champDuGeste)),
    geste.genre === "division" ? creer("p", { class: "aide" }, "Un titre devient deux : écris 2. Dix titres regroupés en un seul : écris 0,1.") : null,
    geste.erreur ? creer("p", { class: "erreur", role: "alert" }, geste.erreur) : null,
    geste.doute ? creer("div", { class: "doute", role: "alert" }, creer("p", {}, creer("b", {}, geste.doute)),
      creer("div", { class: "boutons" }, creer("button", { type: "button", class: "secondaire", onclick: () => faireLeGeste(true) }, "C'est juste, enregistrer"),
        creer("button", { type: "button", class: "secondaire", onclick: () => { geste.doute = ""; dessinerGeste(); $("operation").querySelector("input:not([type=radio])").focus(); } }, "Corriger")))
      : creer("div", { class: "boutons" }, creer("button", { type: "button", class: "principal", id: "enregistrer-geste", onclick: () => faireLeGeste() }, "Enregistrer"),
        creer("button", { type: "button", class: "secondaire", onclick: fermerLeGeste }, "Fermer")));
}

// ---- le journal des opérations, la plus récente en haut

function direLOperation(o) {
  const titres = connu(o.quantite) ? ` de ${enTitres(o.quantite)}` : "";
  const prix = connu(o.prix) ? ` à ${ecrirePrix(o.prix)}` : "";
  const textes = {
    achat: `Achat${titres} ${o.nom}${prix}`, vente: `Vente${titres} ${o.nom}${prix}${connu(o.gain) ? `, plus-value ${ecrireEurosSignes(o.gain)}` : ""}`,
    versement: `Versement de ${ecrirePrix(o.montant ?? 0)}`, retrait: `Retrait de ${ecrirePrix(o.montant ?? 0)}`, dividende: `Dividende ${o.nom} de ${ecrirePrix(o.montant ?? 0)}`,
    division: `Division du titre ${o.nom}`, gratuites: `Actions gratuites ${o.nom}`, correction: `Correction : ${o.nom}`,
  };
  return textes[o.genre] ?? o.genre;
}
function dessinerOperations() {
  const { operations } = etat.portefeuille;
  $("operations").hidden = !operations?.length;
  remplir($("liste-operations"), ...(operations ?? []).slice(-12).reverse().map((o) => creer("li", {}, creer("span", {}, direLOperation(o)), creer("time", { class: "aide", datetime: o.date }, dateCourte(o.date)))));
}

// ------------------------------------------------------------- les repères d'une valeur

const cleDeValeur = (valeur) => valeur.code || simplifier(valeur.nom);
const repereDe = (valeur) => reponse("pea.reperes").find((repere) => memeValeur(repere, valeur));

function resumeDuRepere(valeur) {
  const repere = repereDe(valeur);
  if (!repere) return "";
  return [
    repere.pourquoi ? `« ${repere.pourquoi} »` : "", repere.poids_vise ? `poids visé ${ecrireQuantite(repere.poids_vise)}\u00a0%` : "",
    repere.sous ? `prévenir sous ${ecrirePrix(repere.sous)}` : "", repere.au_dessus ? `prévenir au-dessus de ${ecrirePrix(repere.au_dessus)}` : "",
  ].filter(Boolean).join(", ");
}

// Renvoie [le repère propre, le problème]. Un repère vide (null) efface l'ancien.
function lireLeRepere(valeur, saisie) {
  const repere = { nom: valeur.nom, code: valeur.code || "" };
  if (saisie.pourquoi.trim()) repere.pourquoi = saisie.pourquoi.trim();
  for (const [cle, quoi] of [["poids_vise", "Le poids visé"], ["sous", "Le prix bas"], ["au_dessus", "Le prix haut"]]) {
    if (!saisie[cle].trim()) continue;
    const nombre = lireNombre(saisie[cle]);
    if (!(nombre > 0) || (cle === "poids_vise" && nombre > 100)) return [null, `${quoi} : tape un nombre${cle === "poids_vise" ? " entre 1 et 100" : ""}.`];
    repere[cle] = nombre;
  }
  if (repere.sous && repere.au_dessus && repere.sous >= repere.au_dessus) return [null, "Le prix bas doit être plus petit que le prix haut."];
  if ((repere.sous || repere.au_dessus) && !repere.code) return [null, "Il faut son code de cotation pour surveiller un prix."];
  return [Object.keys(repere).length > 2 ? repere : null, ""];
}

function basculerLeRepere(valeur, dansLePea) {
  const cle = cleDeValeur(valeur);
  etat.repere = etat.repere?.cle === cle ? null : { cle, dansLePea, element: formulaireDuRepere(valeur, dansLePea) };
  dessinerPortefeuille();
  etat.repere?.element.querySelector("input")?.focus();
}

function formulaireDuRepere(valeur, dansLePea) {
  const actuel = repereDe(valeur) ?? {};
  const erreur = creer("p", { class: "erreur", role: "alert" });
  const nombre = (cle) => (actuel[cle] ? ecrireQuantite(actuel[cle]) : "");
  const champs = {
    pourquoi: creer("input", { type: "text", maxlength: 160, autocomplete: "off", value: actuel.pourquoi ?? "", placeholder: dansLePea ? "les marques, sur dix ans" : "si elle revient à ce prix" }),
    poids_vise: creer("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: nombre("poids_vise") }),
    sous: creer("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: nombre("sous") }),
    au_dessus: creer("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: nombre("au_dessus") }),
  };
  const enregistrerLe = (repere) => {
    etat.repere = null;
    changer("pea.reperes", [...reponse("pea.reperes").filter((autre) => !memeValeur(autre, valeur)), ...(repere ? [repere] : [])]);
    dessinerPortefeuille();
  };
  const valider = () => {
    const [repere, probleme] = lireLeRepere(valeur, Object.fromEntries(Object.entries(champs).map(([cle, champ]) => [cle, champ.value])));
    erreur.textContent = probleme;
    if (!probleme) enregistrerLe(repere);
  };
  for (const champ of Object.values(champs)) champ.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); valider(); } });
  const releve = dernierCours(valeur.code);
  return creer("div", { class: "repere" },
    creer("p", {}, creer("b", {}, valeur.nom), releve ? `, dernier cours relevé ${ecrirePrix(releve.cours)} le ${dateCourte(releve.jour)}` : ""),
    creer("div", { class: "saisie repere-champs" },
      creer("label", { class: "grand" }, dansLePea ? "Pourquoi l'as-tu ?" : "Pourquoi la surveiller ?", champs.pourquoi),
      dansLePea ? creer("label", {}, "Poids visé (%)", champs.poids_vise) : null,
      creer("label", {}, "Prévenir sous (€)", champs.sous), creer("label", {}, "Prévenir au-dessus de (€)", champs.au_dessus)),
    creer("p", { class: "aide" }, "Tout est facultatif. La newsletter te redit ta raison quand la valeur baisse, et te prévient quand un prix est atteint. Ce ne sont que tes repères, jamais un ordre."),
    erreur,
    creer("div", { class: "boutons" }, creer("button", { type: "button", class: "principal", onclick: valider }, "Enregistrer"),
      creer("button", { type: "button", class: "secondaire", onclick: () => { etat.repere = null; dessinerPortefeuille(); } }, "Fermer"),
      repereDe(valeur) ? creer("button", { type: "button", class: "lien", onclick: () => enregistrerLe(null) }, "Effacer") : null));
}

function repereValable(repere) {
  if (typeof repere?.nom !== "string" || !repere.nom || !/^([A-Z]+:[A-Z0-9.\-]+)?$/.test(repere.code ?? "")) return false;
  const positif = (cle) => repere[cle] === undefined || repere[cle] === null || (typeof repere[cle] === "number" && repere[cle] > 0);
  return ["poids_vise", "sous", "au_dessus"].every(positif) && (repere.pourquoi === undefined || (typeof repere.pourquoi === "string" && repere.pourquoi.length <= 160));
}
