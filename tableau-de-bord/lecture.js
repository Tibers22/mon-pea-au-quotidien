// Recevoir un portefeuille sous n'importe quelle forme : captures d'écran, fichier, texte libre.
//
// Les fichiers sont lus ici, par portefeuille.js. Les images et les phrases sont lues par
// Claude, avec la consigne de redaction/lire-un-portefeuille.md, quand la page y a droit.
// Dans tous les cas, controle.js recoupe les chiffres et pose les questions, et rien n'est
// enregistré tant que la personne n'a pas répondu.
//
// Ce fichier ne contient que des fonctions : page.js les branche au démarrage.

const CAPTURES_MAX = 10;
const COTE_MAX = 1568; // au-delà, Claude réduit l'image
const SURFACE_MAX = 1568 * 28 * 28;
const lecteurIA = { demander: null, imagesMax: 0 }; // rempli par relierLecteurIA si la page a le droit de demander à Claude

async function relierLecteurIA() {
  try {
    const demander = await globalThis.claude?.use?.("sample");
    if (!demander) return;
    const limites = await demander.limits();
    lecteurIA.demander = demander;
    lecteurIA.imagesMax = limites?.images?.maxCount ?? 0;
  } catch { /* pas de lecture par Claude ici : la page le dit et propose les autres façons */ }
  dessinerFaconCaptures();
}

// ------------------------------------------------------------------- les captures

function dessinerFaconCaptures() {
  $("captures-possibles").hidden = !lecteurIA.imagesMax;
  $("captures-impossibles").hidden = Boolean(lecteurIA.imagesMax);
}

// Une capture très haute (une page entière) serait réduite au point d'être illisible : on la coupe en tranches qui se recouvrent.
async function couperEnTranches(fichier) {
  const image = await createImageBitmap(fichier);
  const { width: largeur, height: hauteur } = image;
  if (Math.min(COTE_MAX / Math.max(largeur, hauteur), Math.sqrt(SURFACE_MAX / (largeur * hauteur))) >= 0.6) { image.close(); return [fichier]; }
  const tranche = Math.max(400, Math.floor(Math.min(COTE_MAX / 0.8, SURFACE_MAX / 0.64 / largeur)));
  const tranches = [];
  for (let haut = 0; haut < hauteur; haut += Math.round(tranche * 0.85)) {
    const reste = Math.min(tranche, hauteur - haut);
    const toile = document.createElement("canvas");
    toile.width = largeur;
    toile.height = reste;
    toile.getContext("2d").drawImage(image, 0, haut, largeur, reste, 0, 0, largeur, reste);
    tranches.push(await new Promise((suite) => { toile.toBlob(suite, "image/png"); }));
    if (haut + reste >= hauteur) break;
  }
  image.close();
  return tranches;
}

const MESSAGES_DE_CLAUDE = {
  not_granted: "Claude n'a pas eu ton accord pour lire ces images. Recommence et accepte, ou choisis une autre façon.",
  rate_limited: "Claude a trop de demandes pour l'instant, ou ton quota est atteint. Réessaie dans un moment.",
  image_rejected: "Une de ces images n'a pas pu être ouverte. Enregistre-la en JPEG ou en PNG, puis réessaie.",
};
const direLErreur = (erreur) => MESSAGES_DE_CLAUDE[erreur?.code] ?? "Claude n'a pas réussi à lire. Réessaie, ou choisis une autre façon.";

async function demanderUneFiche(consigne, images) {
  const options = { modelTier: "default", cache: false };
  if (images.length) options.images = images;
  const reponse = await lecteurIA.demander.json(consigne, options);
  if (!reponse || !Array.isArray(reponse.lignes)) throw new Error("réponse sans lignes");
  return reponse;
}

function reunirLesFiches(fiches) {
  const ensemble = { origine: "captures", date: "", affiche: {}, lignes: [], illisible: [], reponses: {} };
  for (const fiche of fiches) {
    ensemble.lignes.push(...fiche.lignes.filter((ligne) => ligne && typeof ligne === "object"));
    if (Array.isArray(fiche.illisible)) ensemble.illisible.push(...fiche.illisible.map(String));
    ensemble.date ||= String(fiche.date ?? "");
    for (const champ of ["lignes", "titres", "especes", "total"]) {
      if (lireNombre(ensemble.affiche[champ]) === null && lireNombre(fiche.affiche?.[champ]) !== null) ensemble.affiche[champ] = fiche.affiche[champ];
    }
  }
  return ensemble;
}

const consigneDesImages = (nombre) => `Voici ${nombre > 1 ? `${nombre} images` : "une image"} du portefeuille d'actions (PEA) d'une personne.\n\n${D.consigne_lecture}`;

async function lireLesCaptures(fichiers) {
  const images = [...fichiers].filter((fichier) => fichier.type.startsWith("image/"));
  if (!images.length) { dessinerEchec("Ce ne sont pas des images. Pour un fichier Excel ou CSV, choisis « Un fichier ». Pour un PDF, donne-le à ton IA dans votre conversation."); return; }
  if (images.length > CAPTURES_MAX) { dessinerEchec(`${CAPTURES_MAX} captures au plus à la fois. Tu pourras en ajouter ensuite.`); return; }
  if (!lecteurIA.imagesMax) { dessinerEchec("Cette page ne peut pas lire les images ici. Donne-les à ton IA dans votre conversation, elle range le résultat ici."); return; }
  const precedente = etat.lecture?.fiche;
  dessinerAttente(images.length > 1 ? `Claude lit tes ${images.length} captures…` : "Claude lit ta capture…");
  try {
    const tranches = [];
    for (const image of images) tranches.push(...await couperEnTranches(image));
    const fiches = [];
    for (let debut = 0; debut < tranches.length; debut += lecteurIA.imagesMax) {
      const lot = tranches.slice(debut, debut + lecteurIA.imagesMax);
      fiches.push(await demanderUneFiche(consigneDesImages(lot.length), lot));
    }
    let fiche = reunirLesFiches(fiches);
    if (tranches.length <= lecteurIA.imagesMax) fiche = await relireCeQuiNeCollePas(fiche, tranches);
    if (precedente) fiche = ajouterALaFiche(precedente, fiche);
    ouvrirLaLecture(fiche);
  } catch (erreur) {
    if (precedente) ouvrirLaLecture(precedente); // les lignes déjà lues ne sont pas perdues
    dessinerEchec(direLErreur(erreur), Boolean(precedente));
  }
}

// Un chiffre ne colle pas ? Claude regarde une deuxième fois, à l'endroit signalé, avant qu'on dérange la personne.
async function relireCeQuiNeCollePas(fiche, images) {
  const suspects = controlerLaFiche(fiche).questions.filter((q) => /^(valeur|quantite|double|prix|nom):|^complet$|^illisible$/.test(q.id));
  if (!suspects.some((q) => q.id !== "complet" || !q.constat.startsWith("Je lis"))) return fiche;
  dessinerAttente("Quelque chose ne colle pas. Claude relit…");
  try {
    const consigne = `${consigneDesImages(images.length)}\n\nTu as déjà lu ces images et rendu cette fiche :\n${JSON.stringify(fiche)}\n\nLe contrôle signale :\n${
      suspects.map((q) => `- ${q.constat}`).join("\n")}\n\nRegarde à nouveau ces endroits précis. Corrige la fiche si tu avais mal lu, sinon garde-la telle quelle : ne change jamais un chiffre seulement pour que le compte tombe juste. Rends la fiche complète.`;
    const relue = reunirLesFiches([await demanderUneFiche(consigne, images)]);
    return controlerLaFiche(relue).questions.length <= controlerLaFiche(fiche).questions.length ? relue : fiche;
  } catch { return fiche; }
}

// D'autres captures arrivent : elles complètent la lecture en cours, et les questions générales se reposent.
function ajouterALaFiche(ancienne, nouvelle) {
  const ensemble = reunirLesFiches([ancienne, nouvelle]);
  ensemble.reponses = Object.fromEntries(Object.entries(ancienne.reponses ?? {}).filter(([id]) => !["complet", "illisible", "disparues", "quantites"].includes(id)));
  ensemble.illisible = nouvelle.illisible;
  return ensemble;
}

// ------------------------------------------------------------------- le texte libre

async function lireLeTexte(texte) {
  if (!texte.trim()) { dessinerEchec("Écris ou colle d'abord quelque chose."); return; }
  try {
    const lu = lirePortefeuille([tableauDepuisTexte(texte)], D.colonnes, D.valeurs);
    ouvrirLaLecture({ ...ficheDepuisUnFichier(lu, "texte"), remarques: remarquesDuFichier(lu) });
    return;
  } catch { /* ce n'est pas un tableau : une phrase, sans doute */ }
  if (!lecteurIA.demander) {
    dessinerEchec("Je ne reconnais pas de tableau ici. Mets une valeur par ligne, par exemple : Air Liquide ; 15 ; 170,10. Une phrase libre, elle, se dit à ton IA dans votre conversation.");
    return;
  }
  dessinerAttente("Claude lit ton texte…");
  try {
    const actuel = lignesActuelles().map(({ nom, isin, quantite, pru }) => ({ nom, isin, quantite, pru }));
    const consigne = `Une personne décrit son portefeuille d'actions (PEA), ou ce qui a changé dedans.\n\n${D.consigne_lecture}\n\nPortefeuille actuel :\n${
      JSON.stringify(actuel)}\n\nSon texte :\n${texte}`;
    ouvrirLaLecture({ ...reunirLesFiches([await demanderUneFiche(consigne, [])]), origine: "texte" });
  } catch (erreur) { dessinerEchec(direLErreur(erreur)); }
}

function remarquesDuFichier(lu) {
  const colonnes = Object.entries(lu.colonnes).filter(([champ]) => ["nom", "isin", "quantite", "pru"].includes(champ)).map(([, titre]) => `« ${titre} »`);
  return [
    ...(colonnes.length ? [`Colonnes utilisées : ${colonnes.join(", ")}.`] : []),
    ...lu.avertissements, ...lu.ignorees.map((i) => `Non lue : ${i.ligne} (${i.raison}).`),
  ];
}

// --------------------------------------------------------- la lecture en cours et ses questions

const lignesActuelles = () => (etat.portefeuille.origine === "exemple" ? [] : etat.portefeuille.lignes);
const controlerLaFiche = (fiche) => controler(fiche, etat.portefeuille, maintenantAParis().jour, D.colonnes, D.valeurs);

function ouvrirLaLecture(fiche) {
  etat.lecture = { fiche: { reponses: {}, ...fiche }, ouvertes: new Set(), ajout: false };
  etat.geste = null; // la lecture remplace tout le portefeuille : on n'y ajoute rien en même temps
  dessinerPortefeuille();
  dessinerLecture(true);
}
function fermerLaLecture() {
  etat.lecture = null;
  $("relecture").hidden = true;
  remplir($("relecture"));
  dessinerPortefeuille();
}

function dessinerAttente(texte) {
  $("relecture").hidden = false;
  remplir($("relecture"), creer("p", { class: "attente", role: "status" }, texte));
  $("relecture").scrollIntoView({ block: "nearest" });
}
function dessinerEchec(message, garder = false) {
  const zone = $("relecture");
  const avis = creer("div", { class: "echec", role: "alert" }, creer("b", {}, "Je n'ai pas réussi à lire"), creer("p", {}, message));
  zone.hidden = false;
  if (garder) { zone.prepend(avis); return; }
  etat.lecture = null;
  remplir(zone, avis, creer("button", { class: "secondaire", type: "button", onclick: fermerLaLecture }, "Fermer"));
}

function repondre(id, valeur) {
  const { lecture } = etat;
  if (valeur === "envoyer") {
    if (id === "illisible") lecture.fiche.illisible = [];
    montrerFacon(lecteurIA.imagesMax ? "captures" : "fichier");
    $(lecteurIA.imagesMax ? "captures" : "fichier").click();
    return;
  }
  if (valeur === "corriger") {
    const { cles, lignes } = controlerLaFiche(lecture.fiche);
    const cle = id.includes(":") ? id.slice(id.indexOf(":") + 1) : "";
    if (cle) lecture.ouvertes.add(cle);
    else if (id === "quantites") lignes.forEach((ligne, numero) => { if (ligne.quantite === null) lecture.ouvertes.add(cles[numero]); });
    else lecture.ajout = true;
    dessinerLecture();
    $("relecture").querySelector(".correction input")?.focus();
    return;
  }
  lecture.fiche.reponses[id] = valeur;
  dessinerLecture();
}

// Une correction à la main vaut réponse : on ne redemande pas ce que la personne vient de taper.
function corrigerLaLecture(cle, rangs, saisie) {
  const { lecture } = etat;
  const ancienne = rangs.length ? lecture.fiche.lignes[rangs[0]] : {};
  const connue = trouverValeur(saisie.nom);
  const memeNom = rangs.length && simplifier(saisie.nom) === simplifier(ancienne.nom);
  const cours = lireNombre(ancienne.cours);
  const valeur = lireNombre(ancienne.valeur);
  const coherente = cours !== null && valeur !== null && Math.abs(saisie.quantite * cours - valeur) <= Math.max(1, valeur * 0.003);
  const corrigee = {
    nom: connue?.nom ?? saisie.nom, isin: connue?.isin ?? (memeNom ? ancienne.isin : chercherIsin(saisie.nom)), quantite: saisie.quantite, pru: saisie.pru ?? "",
    cours: ancienne.cours ?? "", valeur: coherente || cours === null ? ancienne.valeur ?? "" : "", doutes: {},
  };
  if (cours === null && valeur !== null) corrigee.valeur = ancienne.valeur;
  if (rangs.length) {
    lecture.fiche.lignes[rangs[0]] = corrigee;
    for (const rang of rangs.slice(1)) lecture.fiche.lignes[rang] = null;
  } else lecture.fiche.lignes.push(corrigee);
  const nouvelleCle = simplifier(corrigee.nom).replaceAll(" ", "-");
  for (const genre of ["valeur", "quantite", "prix", "saut", "nom"]) lecture.fiche.reponses[`${genre}:${nouvelleCle}`] = "oui";
  lecture.ouvertes.delete(cle);
  lecture.ajout = false;
  dessinerLecture();
}
function retirerDeLaLecture(cle, rangs) {
  for (const rang of rangs) etat.lecture.fiche.lignes[rang] = null;
  etat.lecture.ouvertes.delete(cle);
  dessinerLecture();
}

function formulaireDeCorrection(cle, rangs, depart) {
  const erreur = creer("p", { class: "erreur", role: "alert" });
  const nom = creer("input", { type: "text", list: "liste-valeurs", autocomplete: "off", value: depart.nom });
  const quantite = creer("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: depart.quantite });
  const pru = creer("input", { type: "text", inputmode: "decimal", autocomplete: "off", value: depart.pru, placeholder: "facultatif" });
  const valider = () => {
    const nombre = lireNombre(quantite.value);
    if (!nom.value.trim()) { erreur.textContent = "Il manque le nom."; nom.focus(); return; }
    if (!(nombre > 0)) { erreur.textContent = "Il manque la quantité (un nombre)."; quantite.focus(); return; }
    const prix = lireNombre(pru.value);
    corrigerLaLecture(cle, rangs, { nom: nom.value.trim(), quantite: nombre, pru: prix > 0 ? prix : null });
  };
  for (const champ of [nom, quantite, pru]) champ.addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); valider(); } });
  return creer("div", { class: "correction" }, creer("div", { class: "saisie" },
    creer("label", { class: "grand" }, "Nom ou code ISIN", nom), creer("label", {}, "Quantité", quantite), creer("label", {}, "Prix d'achat (€)", pru),
    creer("button", { type: "button", class: "principal", onclick: valider }, "Valider")), erreur,
  rangs.length ? creer("button", { type: "button", class: "lien", onclick: () => retirerDeLaLecture(cle, rangs) }, "Retirer cette ligne") : null);
}

function dessinerLecture(defiler = false) {
  const { lecture } = etat;
  const bilan = controlerLaFiche(lecture.fiche);
  const { questions } = bilan;
  const brut = (rangs, champ) => { const n = lireNombre(lecture.fiche.lignes[rangs[0]]?.[champ]); return n > 0 ? nombreSimple(n) : ""; };
  const lignes = bilan.lues.map((texte, numero) => {
    const cle = bilan.cles[numero];
    const rangs = bilan.rangs[numero];
    if (lecture.ouvertes.has(cle)) {
      const nom = String(lecture.fiche.lignes[rangs[0]]?.nom || lecture.fiche.lignes[rangs[0]]?.isin || "");
      return creer("li", {}, formulaireDeCorrection(cle, rangs, { nom, quantite: brut(rangs, "quantite"), pru: brut(rangs, "pru") }));
    }
    return creer("li", {}, creer("span", {}, texte), rangs.length
      ? creer("button", { type: "button", class: "lien", "aria-label": `Corriger ${texte}`, onclick: () => { lecture.ouvertes.add(cle); dessinerLecture(); } }, "Corriger") : null);
  });
  if (lecture.ajout) lignes.push(creer("li", {}, formulaireDeCorrection("", [], { nom: "", quantite: "", pru: "" })));

  const details = [...bilan.changements.map((texte) => `${texte}.`), ...bilan.notes, ...(lecture.fiche.remarques ?? [])];
  if (bilan.especes !== null) details.push(`Espèces : ${ecrireEuros(bilan.especes, 2)}.`);
  if (bilan.a_completer.length) details.push(`Code de cotation à trouver pour ${enumerer(bilan.a_completer)}. Ton IA s'en occupe à son prochain passage. Un fonds de banque n'en a pas : il compte à son dernier prix connu.`);

  const nombre = lignes.length;
  const reponses = Object.keys(lecture.fiche.reponses).length;
  $("relecture").hidden = false;
  remplir($("relecture"), 
    creer("h3", {}, nombre ? `${nombre} ligne${nombre > 1 ? "s" : ""} lue${nombre > 1 ? "s" : ""}. C'est bien ça ?` : bilan.vide ? "Aucune ligne pour l'instant" : "Aucune ligne lisible"),
    creer("ul", { class: "lues" }, lignes),
    lecture.ajout ? null : creer("button", { type: "button", class: "lien", onclick: () => { lecture.ajout = true; dessinerLecture(); $("relecture").querySelector(".correction input")?.focus(); } }, "Ajouter une ligne"),
    ...questions.map((q) => creer("div", { class: "doute", "data-doute": q.id }, creer("p", {}, creer("b", {}, q.constat), " ", q.demande),
      creer("div", { class: "boutons" }, q.choix.map((choix) => creer("button", { type: "button", class: "secondaire", onclick: () => repondre(q.id, choix.valeur) }, choix.libelle))))),
    details.length ? creer("div", { class: "aide remarques" }, details.map((texte) => creer("p", {}, texte))) : null,
    creer("p", { class: "conclusion" }, questions.length ? `Il reste ${questions.length > 1 ? `${questions.length} questions` : "une question"}. Si tu ne peux pas y répondre, ce n'est pas grave.` : bilan.conclusion),
    !questions.length && bilan.manque_en_clair.length && bilan.suivi !== "aucun" ? creer("p", { class: "aide" }, `Il manque ${enumerer(bilan.manque_en_clair)}.`) : null,
    creer("div", { class: "boutons" }, boutonsDeFin(bilan)),
    reponses ? creer("button", { type: "button", class: "lien", onclick: () => { lecture.fiche.reponses = {}; delete lecture.fiche.suivi; dessinerLecture(); } }, "Revoir mes réponses") : null);
  if (defiler) $("relecture").scrollIntoView({ block: "nearest" });
}

const LIBELLES_D_ENREGISTREMENT = {
  complet: "Enregistrer", partiel: "Enregistrer, en suivi partiel", noms: "Enregistrer, sans montants", aucun: "Faire comme si je n'avais pas de PEA",
};
function boutonsDeFin(bilan) {
  const { lecture } = etat;
  const annuler = creer("button", { class: "secondaire", type: "button", onclick: fermerLaLecture }, "Annuler");
  const autres = lecteurIA.imagesMax && lecture.fiche.origine === "captures"
    ? creer("button", { class: "secondaire", type: "button", onclick: () => repondre("", "envoyer") }, "Ajouter des captures") : null;
  if (bilan.questions.length) {
    return [creer("button", { class: "secondaire", type: "button", id: "rien-de-plus", onclick: () => {
      for (const q of bilan.questions) lecture.fiche.reponses[q.id] = "impossible";
      dessinerLecture();
    } }, "Je ne peux pas en dire plus"), autres, annuler];
  }
  const choisir = (suivi, texte) => creer("button", { class: "secondaire", type: "button", onclick: () => { lecture.fiche.suivi = suivi; dessinerLecture(); } }, texte);
  let autrement = null;
  if (["partiel", "noms"].includes(bilan.suivi)) autrement = choisir("aucun", "Plutôt faire comme si je n'avais pas de PEA");
  if (bilan.suivi === "aucun" && bilan.lignes.length) autrement = choisir("partiel", "Suivre quand même ce qui est connu");
  return [creer("button", { class: "principal", type: "button", id: "accepter", onclick: () => enregistrerLaLecture(bilan) }, bilan.vide ? "Enregistrer" : LIBELLES_D_ENREGISTREMENT[bilan.suivi]), autrement, autres, annuler];
}

function enregistrerLaLecture(bilan) {
  remplacerPortefeuille({
    lignes: bilan.lignes, especes: bilan.especes, date: bilan.date, origine: bilan.origine, suivi: bilan.suivi === "aucun" && !bilan.vide ? "aucun" : "", manque: bilan.manque,
    changements: bilan.changements, date_maj: maintenantAParis().jour, lu_le: maintenantAParis().jour, confirme_le: "",
  });
  fermerLaLecture();
  $("collage").value = "";
  if (etat.attente) { etat.attente = null; oublier("portefeuille/en_attente"); }
}

// ------------------------------------------------------------------- brancher les boutons

function installerLaLecture() {
  $("captures").addEventListener("change", (evenement) => {
    const fichiers = [...evenement.target.files];
    evenement.target.value = "";
    if (fichiers.length) lireLesCaptures(fichiers);
  });
  for (const [nom, lire] of [["zone", (fichiers) => lireFichier(fichiers[0])], ["zone-captures", (fichiers) => lireLesCaptures(fichiers)]]) {
    for (const genre of ["dragenter", "dragover"]) $(nom).addEventListener(genre, (e) => { e.preventDefault(); $(nom).classList.add("survol"); });
    for (const genre of ["dragleave", "drop"]) $(nom).addEventListener(genre, () => $(nom).classList.remove("survol"));
    $(nom).addEventListener("drop", (e) => { e.preventDefault(); if (e.dataTransfer.files.length) lire([...e.dataTransfer.files]); });
  }
  $("lire-collage").addEventListener("click", () => lireLeTexte($("collage").value));
  document.addEventListener("paste", (e) => { // une capture collée depuis le presse-papiers
    const images = [...(e.clipboardData?.files ?? [])].filter((fichier) => fichier.type.startsWith("image/"));
    if (images.length && ongletActif === "portefeuille") { e.preventDefault(); montrerFacon("captures"); lireLesCaptures(images); }
  });
}
