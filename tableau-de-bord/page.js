// Le tableau de bord. Trois idées à retenir pour le modifier :
//  1. les questions viennent de questionnaire/questions.json, jamais d'ici ;
//  2. « changer(id, valeur) » est le seul chemin pour modifier un réglage ;
//  3. tout est enregistré dans la base privée de l'artefact, ou dans le navigateur
//     si la page est ouverte hors de Claude.

const D = JSON.parse(document.getElementById("donnees").textContent);
const $ = (id) => document.getElementById(id);
const QUESTIONS = D.questions;
const HEURES_DE_PASSAGE = { 1: [14], 2: [11, 16], 3: [11, 14, 17] };
const PLAFONDS = { classique: 150000, jeune: 20000, avec_pme: 225000 };
const JOURS_PAR_FREQUENCE = { semaine: 7, quinzaine: 14, mois: 30, trimestre: 91 };
const VERSIONS_MAX = 6;
const TAILLE_DES_VERSIONS = 200_000; // la base refuse un document de plus de 256 Kio
const PORTEFEUILLE_VIDE = {
  lignes: [], especes: null, date_maj: "", confirme_le: "", lu_le: "", date: "", origine: "", suivi: "", manque: [], changements: [], operations: [], divisions: [],
};
const MOIS_ABREGES = ["janv.", "févr.", "mars", "avr.", "mai", "juin", "juil.", "août", "sept.", "oct.", "nov.", "déc."];
// SheetJS 0.20.3. Le navigateur refuse le fichier si son contenu ne correspond pas à l'empreinte.
const LECTEUR_EXCEL = "https://cdn.jsdelivr.net/npm/@e965/xlsx@0.20.3/dist/xlsx.full.min.js";
const EMPREINTE_LECTEUR = "sha384-EnyY0/GSHQGSxSgMwaIPzSESbqoOLSexfnSMN2AP+39Ckmn92stwABZynq1JyzdT";
const EXEMPLE = [
  { nom: "Amundi MSCI World Swap", isin: "LU1681043599", code: "EPA:CW8", quantite: 8, pru: 610.2 },
  { nom: "TotalEnergies", isin: "FR0000120271", code: "EPA:TTE", quantite: 40, pru: 55.3 },
  { nom: "Air Liquide", isin: "FR0000120073", code: "EPA:AI", quantite: 15, pru: 170.1 },
];

const etat = {
  reglages: {},
  portefeuille: { ...PORTEFEUILLE_VIDE },
  versions: [], // les portefeuilles précédents, du plus récent au plus ancien
  attente: null, // une lecture de l'IA qui attend des réponses
  lecture: null, // ce qu'on est en train de lire ici (voir lecture.js)
  geste: null, // un achat, une vente ou un versement en cours de saisie (voir gestes.js)
  repere: null, // la valeur dont on note les repères
  avis: null, // un message en haut de la page
  rienAu: "", // la personne vient du bouton « Rien n'a changé » d'un mail
  reglagesDuMail: "", // elle vient de « Modifier mes réglages », sans page chez Claude
  journal: [],
  calendrier: [], // les rendez-vous trouvés par l'IA
  systeme: {},
  nouvelles: [], // les versions plus récentes du programme, rapportées par Claude
  versionVoulue: false, // la personne vient du lien « Voir et installer » d'un mail
  mode: "attente", // attente, base (dans Claude) ou local (navigateur)
  annulations: [],
};
const documents = {
  reglages: { chemin: "reglages/actuels", lu: false, existe: false, sale: false, enCours: false, minuterie: 0 },
  portefeuille: { chemin: "portefeuille/actuel", lu: false, existe: false, sale: false, enCours: false, minuterie: 0 },
};
let base = null;
let changementsAvantLecture = [];

// ------------------------------------------------------------------ petits outils

const colles = (texte) => (typeof texte === "string" ? texte.replaceAll("« ", "«\u00a0").replaceAll(" »", "\u00a0»") : texte); // un guillemet ne reste pas seul en bout de ligne
const presents = (enfants) => enfants.flat().filter((enfant) => enfant !== null && enfant !== undefined && enfant !== "").map(colles);
const remplir = (zone, ...enfants) => zone.replaceChildren(...presents(enfants)); // replaceChildren(null) écrirait « null »
function creer(balise, attributs = {}, ...enfants) {
  const element = document.createElement(balise);
  for (const [nom, valeur] of Object.entries(attributs)) {
    if (valeur === undefined || valeur === null || valeur === false) continue;
    if (nom.startsWith("on")) element.addEventListener(nom.slice(2), valeur);
    else if (nom === "style") element.style.cssText = valeur;
    else element.setAttribute(nom, valeur === true ? "" : valeur);
  }
  element.append(...presents(enfants));
  return element;
}

function dessin(chemin, taille = 20, plein = false) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", taille);
  svg.setAttribute("height", taille);
  const trace = document.createElementNS("http://www.w3.org/2000/svg", "path");
  trace.setAttribute("d", chemin);
  trace.setAttribute("fill", plein ? "currentColor" : "none");
  trace.setAttribute("stroke", "currentColor");
  trace.setAttribute("stroke-width", "1.8");
  trace.setAttribute("stroke-linejoin", "round");
  trace.setAttribute("stroke-linecap", "round");
  svg.append(trace);
  return svg;
}
const ETOILE = "M12 3l2.7 5.9 6.3.7-4.7 4.3 1.3 6.3L12 17l-5.6 3.2 1.3-6.3L3 9.6l6.3-.7z";
const CORBEILLE = "M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v5M14 11v5";
const CROIX = "M6 6l12 12M18 6L6 18";
const REPERE = "M6 3h12v18l-6-4-6 4zM9 8h6M9 12h6"; // un marque-page, avec deux lignes écrites

const echapper = (texte) => String(texte).replace(/[&<>"']/g, (c) => `&#${c.charCodeAt(0)};`);
const nombreFr = (n, decimales = 0) => n.toLocaleString("fr-FR", { minimumFractionDigits: decimales, maximumFractionDigits: decimales });
const euros = (n) => `${nombreFr(Math.round(n))} €`;
const copie = (objet) => JSON.parse(JSON.stringify(objet));

function maintenantAParis() {
  const texte = new Intl.DateTimeFormat("sv-SE", {
    timeZone: "Europe/Paris", year: "numeric", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit",
  }).format(new Date());
  return { jour: texte.slice(0, 10), minutes: enMinutes(texte.slice(11, 16)) };
}
const enMinutes = (heure) => Number(heure.slice(0, 2)) * 60 + Number(heure.slice(3, 5));
const enHeure = (minutes) => `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
const heureLisible = (heure) => `${Number(heure.slice(0, 2))}\u00a0h${heure.slice(3) === "00" ? "" : `\u00a0${heure.slice(3)}`}`; // jamais coupée en bout de ligne
const numeroEnLettres = (jour) => (jour.endsWith("-01") ? "1er" : String(Number(jour.slice(8))));
const dateCourte = (jour) => `${numeroEnLettres(jour)} ${MOIS[Number(jour.slice(5, 7)) - 1]}`;
const dateAbregee = (jour) => `${numeroEnLettres(jour)}\u00a0${MOIS_ABREGES[Number(jour.slice(5, 7)) - 1]}`;
const dateLongue = (jour) => `${nomDuJour(jour)} ${dateCourte(jour)}`;
const majuscule = (texte) => texte.charAt(0).toUpperCase() + texte.slice(1);

// ----------------------------------------------------------------------- réglages

function lire(id, source = etat.reglages) {
  let position = source;
  for (const morceau of id.split(".")) {
    if (position === null || typeof position !== "object" || !(morceau in position)) return undefined;
    position = position[morceau];
  }
  return position;
}

function ecrire(id, valeur) {
  const morceaux = id.split(".");
  const dernier = morceaux.pop();
  let position = etat.reglages;
  for (const morceau of morceaux) position = position[morceau] ??= {};
  position[dernier] = valeur;
}

const question = (id) => QUESTIONS.find((q) => q.id === id);
function reponse(id) {
  const valeur = lire(id);
  return valeur === undefined ? copie(question(id).defaut) : valeur;
}
const aUnPea = () => reponse("pea.a_un_pea") === true;

function concerne(q) {
  if (q.id === "envoi.mode" && etat.mode !== "local") return false; // avec Claude, elle part toujours de Gmail
  if (q.id === "alertes.moteur" && sansIA()) return false; // c'est alors GitHub qui surveille
  if (q.branche === "avec_pea" && !aUnPea()) return false;
  if (q.branche === "sans_pea" && reponse("pea.a_un_pea") !== false) return false;
  if (!q.visible_si) return true;
  const { id, valeur, parmi } = q.visible_si;
  return parmi ? parmi.includes(reponse(id)) : reponse(id) === valeur;
}

const pareil = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const changer = (id, valeur) => changerPlusieurs({ [id]: valeur });
function changerPlusieurs(reponses) {
  const differentes = Object.entries(reponses).filter(([id, valeur]) => !pareil(reponse(id), valeur));
  if (!differentes.length) return;
  etat.annulations.push(JSON.stringify(etat.reglages));
  etat.annulations = etat.annulations.slice(-30);
  for (const [id, valeur] of differentes) {
    ecrire(id, copie(valeur));
    if (base && !documents.reglages.lu) changementsAvantLecture.push([id, valeur]);
  }
  if (differentes.some(([id]) => id.startsWith("envoi."))) choisirEditionDeLApercu();
  rafraichir();
  enregistrer("reglages");
  suivreLHoraire();
}

$("annuler").addEventListener("click", () => {
  if (!etat.annulations.length) return;
  etat.reglages = JSON.parse(etat.annulations.pop());
  rafraichir();
  enregistrer("reglages");
  suivreLHoraire();
});

function titreNewsletter() {
  return reponse("apparence.titre").trim() || (aUnPea() || reponse("pea.a_un_pea") === null ? "Le Quotidien PEA" : "Le Quotidien Éco");
}

// ----------------------------------------------------------------- fabriquer le formulaire

// Où va chaque question. Une question absente d'ici est ajoutée à la partie de son étape.
const PLAN = [
  { zone: "formulaire", etape: "pea", titre: "", ids: ["pea.a_un_pea"] },
  { zone: "formulaire", etape: "profils", titre: "Un point de départ", ids: [] },
  { zone: "formulaire", etape: "apparence", titre: "L'apparence", ids: ["apparence.style", "apparence.couleur", "apparence.couleur_perso", "apparence.fond", "apparence.mise_en_page"] },
  { zone: "formulaire", etape: "lecture", titre: "La lecture", ids: ["lecture.duree", "lecture.niveau", "lecture.tu_ou_vous", "lecture.en_parler", "lecture.ecouter"] },
  { zone: "formulaire", etape: "actualites", titre: "Les sujets suivis", ids: ["actualites.domaines", "actualites.en_plus", "actualites.envies"] },
  { zone: "formulaire", etape: "-", titre: "Ton PEA dans la newsletter", ids: ["rubriques.pea_en_tete", "rubriques.montants", "rubriques.repartition", "rubriques.evolution", "rubriques.plafond", "rubriques.graphique", "pea.comparaison", "rubriques.calendrier", "pea.calendrier_types", "pea.calendrier_avance", "rubriques.point_du_mois"] },
  { zone: "formulaire", etape: "rubriques", titre: "Les autres rubriques", ids: ["rubriques.indices"] },
  { zone: "formulaire", etape: "envoi", titre: "Recevoir les mails", ids: ["envoi.adresse", "envoi.jours", "envoi.jours_choisis", "envoi.heure", "envoi.bilan", "envoi.reprise", "envoi.nouveautes"] },
  { zone: "questions-envoi", etape: "-", titre: "", ids: ["envoi.mode"] },
  { zone: "questions-pea", etape: "-", titre: "", ids: ["pea.frequence_maj"] },
  { zone: "questions-pea", etape: "-", titre: "Le plan", ids: ["pea.ouverture", "pea.versements", "pea.plafond", "pea.horizon"] },
  { zone: "questions-pea", etape: "-", titre: "Tes habitudes", ids: ["pea.achat_regulier", "pea.achat_montant", "pea.achat_quoi", "pea.achat_jour", "pea.conseiller", "pea.conseiller_jour"] },
  { zone: "questions-alertes", etape: "alertes", titre: "", ids: ["alertes.actives", "alertes.sens", "alertes.seuil", "alertes.indices", "alertes.passages", "alertes.moteur"] },
  { zone: "questions-alertes", etape: "-", titre: "Les mauvais jours", ids: ["alertes.baisse_lente", "alertes.ma_regle"] },
];
const GEREES_AILLEURS = ["pea.mode_saisie", "pea.valeurs_suivies", "pea.reperes"];
const controles = new Map(); // id de question -> fonction qui remet le contrôle à jour

// Les couleurs des vignettes suivent la couleur et le fond choisis (voir « peindre »).
const VIGNETTES = {
  lettre: '<rect width="100" height="124" fill="var(--v-fond)"/><rect width="100" height="44" fill="var(--v-teinte)"/><rect x="10" y="10" width="44" height="7" rx="1" fill="var(--v-accent)"/><path d="M10 25h78M10 32h62" stroke="var(--v-gris)" stroke-width="3"/><path d="M10 58h36" stroke="var(--v-accent)" stroke-width="6"/><path d="M10 70h80M10 79h80M10 88h52" stroke="var(--v-pale)" stroke-width="3"/><rect x="10" y="100" width="80" height="16" rx="3" fill="var(--v-teinte)"/>',
  terminal: '<rect width="100" height="124" fill="var(--v-fond)"/><rect width="100" height="15" fill="var(--principale)"/><rect y="15" width="100" height="17" fill="var(--v-bande)"/><path d="M7 21h12M27 21h12M47 21h12M67 21h12M7 27h9M27 27h9M47 27h9M67 27h9" stroke="#fff" stroke-width="2.5"/><path d="M0 40h100" stroke="var(--v-accent)" stroke-width="2"/><rect y="41" width="100" height="8" fill="var(--v-teinte)"/><path d="M7 56h34M60 56h12M80 56h12M7 64h28M60 64h12M80 64h12M7 72h38M60 72h12M80 72h12M7 80h30M60 80h12M80 80h12" stroke="var(--v-gris)" stroke-width="2.5"/><path d="M0 89h100" stroke="var(--v-accent)" stroke-width="2"/><rect y="90" width="100" height="8" fill="var(--v-teinte)"/><path d="M7 105h84M7 111h84M7 117h60" stroke="var(--v-pale)" stroke-width="2.5"/>',
  quotidien: '<rect width="100" height="124" fill="var(--v-fond)"/><path d="M36 9h28" stroke="var(--v-gris)" stroke-width="2"/><path d="M18 20h64" stroke="var(--v-encre)" stroke-width="8"/><path d="M8 32h84" stroke="var(--v-encre)" stroke-width="3"/><path d="M8 35.5h84M8 43h84" stroke="var(--v-encre)"/><path d="M8 54h80M8 62h58" stroke="var(--v-encre)" stroke-width="4"/><path d="M8 74h84" stroke="var(--v-encre)"/><path d="M8 80h20" stroke="var(--v-accent)" stroke-width="3"/><path d="M8 89h66" stroke="var(--v-encre)" stroke-width="4"/><path d="M8 98h84M8 105h84M8 112h50" stroke="var(--v-pale)" stroke-width="2.5"/>',
  epure: '<rect width="100" height="124" fill="var(--v-fond)"/><path d="M20 15h26" stroke="var(--v-accent)" stroke-width="4"/><path d="M20 28h30" stroke="var(--v-encre)" stroke-width="3"/><path d="M20 38h60M20 45h60M20 52h38" stroke="var(--v-pale)" stroke-width="3"/><path d="M20 67h22" stroke="var(--v-accent)" stroke-width="4"/><path d="M20 77h60M20 84h60M20 91h46" stroke="var(--v-pale)" stroke-width="3"/><path d="M20 104h60M20 111h30" stroke="var(--v-pale)" stroke-width="3"/>',
};

function choixEnRadio(q, classe, habiller) {
  const groupe = creer("div", { class: classe, role: "radiogroup", "aria-label": q.question });
  for (const choix of q.choix) {
    const bouton = creer("input", { type: "radio", name: q.id, id: `${q.id}-${choix.valeur}`, onchange: () => changer(q.id, choix.valeur) });
    bouton.valeur = choix.valeur;
    groupe.append(habiller(choix, bouton));
  }
  return [groupe, (valeur) => {
    for (const bouton of groupe.querySelectorAll("input")) bouton.checked = bouton.valeur === valeur;
  }];
}

function fabriquerControle(q) {
  if (q.id === "apparence.style") {
    const [groupe, regler] = choixEnRadio(q, "vignettes", (choix, bouton) => {
      const image = document.createElementNS("http://www.w3.org/2000/svg", "svg");
      image.setAttribute("viewBox", "0 0 100 124");
      image.innerHTML = VIGNETTES[choix.valeur] ?? VIGNETTES.lettre;
      return creer("label", { class: "vignette" }, bouton, image, creer("span", {}, choix.libelle));
    });
    return avecResume(q, groupe, regler);
  }

  if (q.type === "couleur") {
    const nom = creer("p", { id: "nom-couleur" });
    const [groupe, regler] = choixEnRadio(q, "pastels", (choix, bouton) => {
      bouton.setAttribute("aria-label", choix.libelle);
      const pastille = creer("span", { title: choix.libelle, class: choix.couleur ? "" : "arc", style: choix.couleur ? `background:${choix.couleur}` : "" });
      return creer("label", { class: "pastel" }, bouton, pastille);
    });
    return [[groupe, nom], (valeur) => {
      regler(valeur);
      nom.textContent = q.choix.find((choix) => choix.valeur === valeur)?.libelle ?? "";
    }];
  }

  if (q.type === "choix") {
    const detaille = q.choix.some((choix) => choix.pour || (choix.resume ?? "").length > 62);
    if (detaille) {
      return choixEnRadio(q, "options", (choix, bouton) => {
        const corps = creer("span", { class: "corps" });
        if (choix.resume) corps.append(creer("span", { class: "resume" }, choix.resume));
        if (choix.pour) {
          corps.append(creer("span", { class: "pour-contre" },
            creer("p", {}, "Les plus"), creer("ul", {}, choix.pour.map((texte) => creer("li", {}, texte))),
            creer("p", {}, "Les moins"), creer("ul", {}, choix.contre.map((texte) => creer("li", {}, texte)))));
        }
        return creer("label", { class: "option" }, bouton, creer("span", { class: "rond" }), creer("b", {}, choix.libelle), corps);
      });
    }
    const [groupe, regler] = choixEnRadio(q, "segments", (choix, bouton) => creer("label", {}, bouton, creer("span", {}, choix.libelle)));
    return avecResume(q, groupe, regler);
  }

  if (q.type === "oui_non" && q.defaut === null) {
    const ouiNon = { ...q, choix: [{ valeur: true, libelle: "Oui" }, { valeur: false, libelle: "Non" }] };
    return choixEnRadio(ouiNon, "segments", (choix, bouton) => creer("label", {}, bouton, creer("span", {}, choix.libelle)));
  }

  if (q.type === "choix_multiple") {
    const cases = creer("div", { class: "puces" });
    for (const choix of q.choix) {
      const caseACocher = creer("input", { type: "checkbox", id: `${q.id}-${choix.valeur}`, onchange: () => {
        const cochees = q.choix.filter((c) => $(`${q.id}-${c.valeur}`).checked).map((c) => c.valeur);
        if (!cochees.length && !q.vide_permis) { caseACocher.checked = true; return; } // il en faut au moins un
        changer(q.id, cochees);
      } });
      cases.append(creer("label", { class: "puce" }, caseACocher, creer("span", {}, choix.libelle)));
    }
    return [cases, (valeur) => { for (const choix of q.choix) $(`${q.id}-${choix.valeur}`).checked = valeur.includes(choix.valeur); }];
  }

  if (q.type === "nombre") {
    const affichage = creer("output", { class: "valeur-jauge", for: q.id });
    const phrase = creer("p", { class: "resume", id: `${q.id}-phrase` });
    const jauge = creer("input", { type: "range", class: "jauge", id: q.id, min: q.minimum, max: q.maximum, step: q.pas, "aria-label": q.question,
      oninput: () => montrer(Number(jauge.value)), onchange: () => changer(q.id, Number(jauge.value)) });
    const montrer = (valeur) => {
      affichage.textContent = q.unite ? `${nombreFr(valeur, valeur % 1 ? 1 : 0)} ${q.unite}` : `le ${valeur === 1 ? "1er" : valeur}`; // sans unité : un jour du mois
      const verbe = reponse("alertes.sens") === "deux" ? "gagné ou perdu" : "perdu";
      if (q.id === "alertes.seuil") phrase.textContent = `Une ligne de 1 000 € déclenche un mail quand elle a ${verbe} ${euros(valeur * 10)} depuis la veille.`;
    };
    return [[affichage, jauge, phrase], (valeur) => { if (document.activeElement !== jauge) jauge.value = valeur; montrer(valeur); }];
  }

  if (q.type === "code_couleur") {
    const champ = creer("input", { type: "color", id: q.id, "aria-label": q.question, onchange: () => changer(q.id, champ.value.toUpperCase()) });
    return [champ, (valeur) => { champ.value = valeur; }];
  }

  if (q.id === "pea.ouverture") {
    const phrase = creer("p", { class: "resume", role: "status" });
    const champ = creer("input", { type: "date", id: q.id, "aria-label": q.question, max: maintenantAParis().jour, onchange: () => changer(q.id, champ.value) });
    return [[champ, phrase], (valeur) => {
      if (document.activeElement !== champ) champ.value = valeur;
      const cinqAns = valeur ? `${Number(valeur.slice(0, 4)) + 5}${valeur.slice(4)}`.replace("-02-29", "-02-28") : "";
      phrase.textContent = cinqAns ? `Cinq ans ${cinqAns <= maintenantAParis().jour ? "depuis le" : "le"} ${dateCourte(cinqAns)} ${cinqAns.slice(0, 4)}.` : "";
    }];
  }

  if (q.type === "date") {
    const phrase = creer("p", { class: "resume", role: "status" });
    const champ = creer("input", { type: "date", id: q.id, "aria-label": q.question, onchange: () => changer(q.id, champ.value) });
    const reprendre = creer("button", { type: "button", class: "secondaire", onclick: () => { champ.value = ""; changer(q.id, ""); } }, "Reprendre maintenant");
    return [[creer("div", { class: "boutons" }, champ, reprendre), phrase], (valeur) => {
      const { jour } = maintenantAParis();
      const enCours = Boolean(valeur) && valeur > jour;
      champ.min = plusJours(jour, 1);
      if (document.activeElement !== champ) champ.value = enCours ? valeur : ""; // une pause finie ne compte plus
      reprendre.hidden = !enCours;
      phrase.textContent = enCours ? `Aucun mail avant le ${dateLongue(valeur)}.` : "";
    }];
  }

  // Il reste les champs à remplir : texte, adresse, heure, montant.
  const genres = { adresse: "email", heure: "time" };
  const erreur = creer("p", { class: "erreur", role: "alert" });
  const champ = creer(q.lignes ? "textarea" : "input", {
    type: q.lignes ? undefined : genres[q.type] ?? "text", rows: q.lignes, id: q.id, "aria-label": q.question, maxlength: q.longueur_max, autocomplete: q.type === "adresse" ? "email" : "off",
    inputmode: q.type === "montant" ? "decimal" : undefined, placeholder: q.type === "adresse" ? "prenom@example.com" : undefined,
    onchange: () => {
      const [valeur, probleme] = verifierChamp(q, champ.value);
      erreur.textContent = probleme;
      if (!probleme) changer(q.id, valeur);
    },
  });
  if (q.type === "heure") champ.step = 300;
  return [[champ, erreur], (valeur) => {
    if (document.activeElement === champ) return;
    champ.value = valeur === null ? "" : q.type === "montant" ? nombreFr(valeur) : valeur;
    erreur.textContent = "";
  }];
}

function avecResume(q, groupe, regler) {
  const resume = creer("p", { class: "resume" });
  return [[groupe, resume], (valeur) => {
    regler(valeur);
    resume.textContent = q.choix.find((choix) => choix.valeur === valeur)?.resume ?? "";
  }];
}

function verifierChamp(q, texte) {
  texte = texte.trim();
  if (q.type === "adresse") {
    return /^[^@\s,;<>]+@[^@\s,;<>]+\.[^@\s,;<>]+$/.test(texte) ? [texte, ""] : [texte, "Cette adresse ne semble pas complète."];
  }
  if (q.type === "heure") return texte ? [texte.slice(0, 5), ""] : [texte, "Choisis une heure."];
  if (q.type === "montant") {
    if (!texte) return [null, ""];
    const nombre = lireNombre(texte);
    if (nombre === null) return [null, "Tape un nombre, par exemple 12 500."];
    if (nombre < q.minimum || nombre > q.maximum) return [null, `Entre ${euros(q.minimum)} et ${euros(q.maximum)}.`];
    return [nombre, ""];
  }
  return [texte, ""];
}

// Une question du formulaire. Les questions oui/non qui se suivent partagent une même liste.
function ajouterQuestion(zone, q) {
  if (q.type === "oui_non" && q.defaut !== null) {
    const caseACocher = creer("input", { type: "checkbox", id: q.id, role: "switch", onchange: () => changer(q.id, caseACocher.checked) });
    const ligne = creer("label", { class: "bascule", "data-question": q.id }, creer("span", {}, creer("b", {}, q.question), q.aide ? creer("span", { class: "aide" }, q.aide) : null), caseACocher);
    controles.set(q.id, (valeur) => { caseACocher.checked = valeur; });
    let bascules = zone.lastElementChild;
    if (!bascules?.classList.contains("bascules")) { bascules = creer("div", { class: "bascules" }); zone.append(bascules); }
    bascules.append(ligne);
    return;
  }
  const [controle, regler] = fabriquerControle(q);
  controles.set(q.id, regler);
  const dependante = q.visible_si && !q.id.startsWith("alertes.") ? "dependante" : undefined;
  zone.append(creer("fieldset", { "data-question": q.id, class: dependante }, creer("legend", {}, q.question), q.aide ? creer("p", { class: "aide" }, q.aide) : null, controle));
}

function dessinerFormulaire() {
  const placees = new Set([...GEREES_AILLEURS, ...PLAN.flatMap((partie) => partie.ids)]);
  for (const q of QUESTIONS) {
    if (placees.has(q.id)) continue;
    (PLAN.find((partie) => partie.etape === q.etape) ?? PLAN[2]).ids.push(q.id);
  }
  for (const partie of PLAN) {
    const bloc = creer("div", { class: partie.zone === "formulaire" ? "etape" : "sous-partie" }, partie.titre ? creer(partie.zone === "formulaire" ? "h2" : "h3", {}, partie.titre) : null);
    if (partie.etape === "profils") bloc.append(fabriquerProfils());
    const questions = partie.ids.map(question);
    for (const q of questions) if (!q.avance) ajouterQuestion(bloc, q);
    const avancees = questions.filter((q) => q.avance);
    if (avancees.length) {
      const corps = creer("div", { class: "corps-plus" });
      for (const q of avancees) ajouterQuestion(corps, q);
      bloc.append(creer("details", { class: "plus" }, creer("summary", {}, "Plus d'options", creer("span", { class: "compte" })), corps));
    }
    if (partie.etape === "envoi") bloc.append(creer("div", { id: "branchement", hidden: true })); // voir branchements.js
    $(partie.zone).append(bloc);
    if (partie.zone === "formulaire" && partie.titre) {
      $("sommaire").append(creer("button", { type: "button", class: "lien", onclick: () => bloc.scrollIntoView({ behavior: "smooth" }) }, partie.titre));
      partie.renvoi = [bloc, $("sommaire").lastElementChild];
    }
  }
  $("formulaire").querySelector(".etape").append($("sommaire")); // sous la première question
}

// ---- les points de départ : un clic règle plusieurs options, et tout reste modifiable

const reglagesDuProfil = (profil) => Object.fromEntries(Object.entries(profil.reglages).filter(([id]) => aUnPea() || question(id).branche !== "avec_pea"));
function fabriquerProfils() {
  return creer("div", { id: "profils" }, D.profils.map((profil) => creer("button", {
    type: "button", class: "profil", id: `profil-${profil.id}`, onclick: () => changerPlusieurs(reglagesDuProfil(profil)),
  }, creer("b", {}, profil.nom), creer("span", { class: "aide" }, profil.resume))));
}
function dessinerProfils() {
  for (const profil of D.profils) {
    const suivi = Object.entries(reglagesDuProfil(profil)).every(([id, valeur]) => pareil(reponse(id), valeur));
    $(`profil-${profil.id}`).setAttribute("aria-pressed", String(suivi));
  }
}

// « Plus d'options » dit combien de réglages ont été changés dedans.
function compterLesOptionsChangees() {
  for (const pli of document.querySelectorAll(".plus")) {
    const ids = [...pli.querySelectorAll("[data-question]")].filter((element) => !element.hidden).map((element) => element.dataset.question);
    const changees = ids.filter((id) => !pareil(reponse(id), question(id).defaut)).length;
    pli.hidden = !ids.length;
    pli.querySelector(".compte").textContent = changees ? `, ${changees} changée${changees > 1 ? "s" : ""}` : "";
  }
}

// ------------------------------------------------------------------------- couleurs

function couleurChoisie() {
  const choix = question("apparence.couleur").choix.find((c) => c.valeur === reponse("apparence.couleur"));
  return choix?.couleur ?? rendreLisible(reponse("apparence.couleur_perso"));
}
const couleursDuMail = () => creerCouleurs(couleurChoisie(), reponse("apparence.fond"), reponse("apparence.hausse_baisse"), D.couleurs);

function peindre() {
  const principale = couleurChoisie();
  const mail = couleursDuMail();
  const couleurs = {
    "--principale": principale, "--teinte": eclaircir(principale, 0.88), "--vive-jour": principale, "--vive-nuit": eclaircir(principale, 0.6),
    // les vignettes des styles
    "--v-fond": mail.fond, "--v-encre": mail.encre, "--v-accent": mail.accent, "--v-bande": mail.bande,
    "--v-teinte": melanger(mail.fond, mail.accent, 0.14), "--v-gris": melanger(mail.fond, mail.encre, 0.45), "--v-pale": melanger(mail.fond, mail.encre, 0.28),
  };
  for (const [nom, couleur] of Object.entries(couleurs)) document.documentElement.style.setProperty(nom, couleur);
}

// ---------------------------------------------------------------------- aperçu du mail

const papier = $("papier").attachShadow({ mode: "open" });
$("papier").addEventListener("click", (evenement) => evenement.preventDefault());
let editionMontree = "quotidienne"; // ou « bilan »
let jourMontre = "ordinaire"; // ou « charge » : avec les blocs qui n'arrivent que de temps en temps

const reglagesDEnvoi = () => Object.fromEntries(["jours", "jours_choisis", "bilan", "reprise", "heure"].map((nom) => [nom, reponse(`envoi.${nom}`)]));
function prochainEnvoi() {
  const { jour, minutes } = maintenantAParis();
  return { ...(prochaineEdition(reglagesDEnvoi(), jour, minutes) ?? { date: plusJours(jour, 1), edition: "quotidienne" }), aujourdhui: jour };
}

// L'aperçu montre l'édition concernée par le réglage qu'on vient de changer.
function choisirEditionDeLApercu() {
  const quotidienne = reponse("envoi.jours") !== "choisis" || reponse("envoi.jours_choisis").some((jour) => jour !== reponse("envoi.bilan"));
  if (reponse("envoi.bilan") === "non") editionMontree = "quotidienne";
  else if (!quotidienne) editionMontree = "bilan";
}

// Le jour de l'édition montrée dans l'aperçu : la prochaine de ce genre.
function dateDeLApercu() {
  const envoi = reglagesDEnvoi();
  let { date } = prochainEnvoi();
  for (let essai = 0; essai < 8; essai += 1) {
    if (editionPrevue(envoi, date) === editionMontree) return date;
    date = plusJours(date, 1);
  }
  return date;
}

// Une date de l'aperçu est notée par sa distance au jour de l'édition : -1 pour la veille, +12 pour dans douze jours.
function ecrireDate(edition, ecart, forme) {
  let jour = edition;
  if (ecart !== 0) {
    const depart = nomDuJour(edition) === "dimanche" ? plusJours(edition, -1) : edition;
    jour = plusJours(depart, ecart);
    if (!bourseOuverte(jour)) jour = ecart < 0 ? seanceAvant(jour) : plusJours(jour, nomDuJour(jour) === "samedi" ? 2 : 1);
  }
  const formes = {
    longue: () => majuscule(`${dateLongue(jour)} ${jour.slice(0, 4)}`), courte: () => dateCourte(jour), abregee: () => dateAbregee(jour),
    chiffres: () => jour.split("-").reverse().join("/"), semaine: () => `${nomDuJour(jour)} ${Number(jour.slice(8))}`,
    axe: () => `${Number(jour.slice(8))}/${jour.slice(5, 7)}`,
  };
  return formes[forme]();
}

function montrerMorceau(repere) {
  const [genre, detail, jours] = repere.split(".");
  if (genre === "actu") return Number(detail) <= D.actualites[reponse("lecture.duree")][0];
  if (genre === "echeance") {
    const avance = Math.max(reponse("pea.calendrier_avance"), editionMontree === "bilan" ? 9 : 0);
    return reponse("pea.calendrier_types").includes(detail) && Number(jours) <= avance;
  }
  const [id, valeur] = repere.split("=");
  if (id === "jour") return valeur === jourMontre;
  const actuelle = reponse(id);
  if (valeur === "*") return actuelle !== "aucun";
  if (typeof actuelle === "boolean") return valeur === (actuelle ? "oui" : "non");
  return String(actuelle) === valeur;
}

function dessinerApercu() {
  const style = reponse("apparence.style");
  const branche = reponse("pea.a_un_pea") === false ? "sans" : "avec";
  const modele = D.apercus[`${style}_${branche}_${editionMontree}`];
  let page = modele.page.replaceAll("%%PEA%%", () => modele.pea);
  // Aucun rendez-vous assez proche ou du bon genre : le titre du calendrier disparaît aussi.
  const rendezVous = [...page.matchAll(/<!--\[(echeance\.[^>]+?)-->/g)].some((trouve) => montrerMorceau(trouve[1]));
  page = choisirMorceaux(page, (repere) => montrerMorceau(repere) && (rendezVous || repere !== "rubriques.calendrier=oui"));

  const couleurs = couleursDuMail();
  const espaces = D.espaces[style][reponse("apparence.mise_en_page")];
  const comparaison = D.comparaisons[reponse("pea.comparaison")];
  const heure = Number(reponse("envoi.heure").slice(0, 2));
  const valeurs = {
    ...Object.fromEntries(Object.entries(couleurs).map(([nom, couleur]) => [nom.toUpperCase(), couleur])),
    BLOC: espaces.bloc, ACTU: espaces.actu, LIGNE: espaces.ligne,
    TITRE: echapper(titreNewsletter()), DUREE: reponse("lecture.duree"), MOMENT: heure < 11 ? "matin" : heure < 17 ? "midi" : "soir",
    COMPARAISON: comparaison?.nom ?? "", COMPARAISON_NOTE: comparaison?.note ?? "",
    MOIS: majuscule(MOIS[(Number(dateDeLApercu().slice(5, 7)) + 10) % 12]), // le mois qui vient de finir
  };
  const prenom = reponse("lecture.prenom").trim();
  page = page.replace(/Bonjour[\s\u00a0]%%PRENOM%%,/, () => (prenom ? `Bonjour ${echapper(prenom)},` : "Bonjour,"));
  const date = dateDeLApercu();
  page = page.replace(/%%D([+-]\d+):([a-z]+)%%/g, (tout, ecart, forme) => ecrireDate(date, Number(ecart), forme));
  page = page.replace(/%%([A-Z_]+)%%/g, (tout, nom) => valeurs[nom] ?? "");
  page = agrandir(page, D.tailles[reponse("apparence.taille_texte")]);
  papier.innerHTML = `<style>:host{all:initial;display:block}a{cursor:default}</style>${page}`;
  $("feuille").style.background = couleurs.fond;
  $("editions").hidden = reponse("envoi.bilan") === "non";
  for (const bouton of document.querySelectorAll('[name="edition"]')) bouton.checked = bouton.value === editionMontree;
  ajusterApercu();
}
$("editions").addEventListener("change", (e) => { editionMontree = e.target.value; dessinerApercu(); });
$("jours-montres").addEventListener("change", (e) => { jourMontre = e.target.value; dessinerApercu(); });

let ecran = ""; // « telephone » ou « ordinateur » si la personne a choisi, sinon selon la place
function ajusterApercu() {
  const largeur = $("feuille").clientWidth;
  if (!largeur) return;
  const choisi = ecran || (largeur >= 520 ? "ordinateur" : "telephone");
  for (const bouton of document.querySelectorAll('[name="ecran"]')) bouton.checked = bouton.value === choisi;
  const pleine = choisi === "ordinateur" ? 640 : 390;
  const echelle = Math.min(1, largeur / pleine);
  const feuille = $("papier");
  feuille.style.width = `${pleine}px`;
  feuille.style.transform = `translateX(${Math.max(0, (largeur - pleine) / 2)}px) scale(${echelle})`;
  feuille.style.marginBottom = `${-feuille.offsetHeight * (1 - echelle)}px`;
  feuille.style.marginRight = `${-pleine * (1 - echelle)}px`;
}
$("ecrans").addEventListener("change", (e) => { ecran = e.target.value; ajusterApercu(); });
const surveillanceApercu = new ResizeObserver(ajusterApercu);
surveillanceApercu.observe($("feuille"));

$("voir-apercu").addEventListener("click", () => {
  $("plein-ecran").prepend($("apercu"));
  $("plein-ecran").showModal();
});
$("fermer-apercu").addEventListener("click", () => $("plein-ecran").close());
$("plein-ecran").addEventListener("close", () => $("reglages").append($("apercu")));

// ------------------------------------------------------------------ frise de la journée

const DEBUT_FRISE = 300; // 5 h
const FIN_FRISE = 1320; // 22 h
const surLaFrise = (minutes) => {
  const part = (minutes - DEBUT_FRISE) / (FIN_FRISE - DEBUT_FRISE);
  return `calc(${part * 100}% + ${22 - part * 44}px)`;
};

function placerPhase(element, debut, fin) {
  element.style.left = surLaFrise(debut);
  const part = (fin - debut) / (FIN_FRISE - DEBUT_FRISE);
  element.style.width = `calc(${part * 100}% - ${part * 44}px)`;
}

function dessinerFrise(minutes = enMinutes(reponse("envoi.heure"))) {
  placerPhase($("pre"), 435, 540);
  placerPhase($("seance"), 540, 1050);
  const reperes = $("reperes");
  remplir(reperes);
  for (const [heure, texte] of [[360, "6 h"], [540, "9 h"], [720, "12 h"], [900, "15 h"], [1050, "17 h 30"], [1260, "21 h"]]) {
    if (heure === 900 && window.innerWidth < 480) continue; // trop serré sur un téléphone
    reperes.append(creer("span", { class: "heure", style: `left:${surLaFrise(heure)}` }, texte));
  }
  const surveille = aUnPea() && reponse("alertes.actives");
  let legende = "La Bourse de Paris ouvre à 9 h et ferme à 17 h 30.";
  if (surveille) {
    const heures = HEURES_DE_PASSAGE[reponse("alertes.passages")];
    for (const heure of heures) reperes.append(creer("i", { class: "passage", style: `left:${surLaFrise(heure * 60)}` }));
    legende += ` Vérification de tes valeurs vers ${heures.map((heure) => `${heure} h`).join(", ").replace(/, ([^,]*)$/, " et $1")}.`;
  }
  $("legende-frise").textContent = legende;
  $("marqueur").style.left = surLaFrise(minutes);
  $("heure-marqueur").textContent = heureLisible(enHeure(minutes));
  if (document.activeElement !== $("curseur-heure")) $("curseur-heure").value = minutes;
  $("curseur-heure").setAttribute("aria-valuetext", heureLisible(enHeure(minutes)));
}
$("curseur-heure").addEventListener("input", () => dessinerFrise(Number($("curseur-heure").value)));
$("curseur-heure").addEventListener("change", () => changer("envoi.heure", enHeure(Number($("curseur-heure").value))));
window.addEventListener("resize", () => dessinerFrise());

// Combien de newsletters prévues ne sont pas parties depuis la dernière. Une tâche planifiée peut s'arrêter sans rien dire.
function editionsManquees() {
  const derniere = etat.journal.find((page) => page.objet)?.date;
  if (!derniere || !etat.systeme.newsletter_active) return { nombre: 0, derniere: "" };
  const envoi = reglagesDEnvoi();
  const { jour, minutes } = maintenantAParis();
  let nombre = 0;
  for (let date = plusJours(derniere, 1); date <= jour && nombre < 30; date = plusJours(date, 1)) {
    const enRetard = date < jour || minutes > enMinutes(envoi.heure) + 90;
    if (enRetard && !enPause(envoi, date) && editionPrevue(envoi, date)) nombre += 1;
  }
  return { nombre, derniere };
}

function dessinerEntete() {
  $("nom").textContent = titreNewsletter();
  const envoi = reglagesDEnvoi();
  const heure = heureLisible(envoi.heure);
  const { date, edition, aujourdhui } = prochainEnvoi();
  const pause = enPause(envoi, aujourdhui) ? `En pause, reprise le ${dateLongue(envoi.reprise)}. ` : "";
  const quoi = edition === "bilan" ? "Prochain mail, le bilan de la semaine," : "Prochain mail";
  const quand = date === aujourdhui ? "aujourd'hui" : date === plusJours(aujourdhui, 1) ? "demain" : dateLongue(date);
  let texte = `${pause}${quoi} ${quand} à ${heure}.`;
  if (etat.systeme.arretee) texte = "Newsletter arrêtée. Pour la reprendre : « Recevoir les mails », en bas des réglages.";
  else if (pourChanger()) texte = `Avec ces réglages, elle arrive ${joursEnClair(envoi)}, à ${heure}.`;
  else if (!etat.systeme.newsletter_active) texte = `Une fois l'installation finie, elle arrivera ${joursEnClair(envoi)}, à ${heure}.`;
  const manquees = editionsManquees();
  if (manquees.nombre >= 2) texte = `Rien n'est parti depuis le ${dateCourte(manquees.derniere)}. Demande à ton IA : « Pourquoi ma newsletter Mon PEA au quotidien n'arrive plus ? »`;
  $("prochain").textContent = texte;
}

// ----------------------------------------------------------------------- portefeuille

function dessinerCalendrier() {
  const zone = $("calendrier");
  const actif = reponse("rubriques.calendrier");
  zone.hidden = etat.mode === "local" || !etat.portefeuille.lignes.length || etat.portefeuille.origine === "exemple";
  if (zone.hidden) return;
  const { jour } = maintenantAParis();
  const prevus = etat.calendrier.filter((e) => e.date >= jour && reponse("pea.calendrier_types").includes(e.type));
  prevus.sort((a, b) => (a.date < b.date ? -1 : 1));
  let explication = "Ton IA cherche ces dates quand elle écrit la newsletter, quatre valeurs par jour au plus, et les vérifie chaque mois.";
  if (!actif) explication = "Cette rubrique est coupée dans les réglages.";
  remplir(zone, creer("h3", {}, "Le calendrier de tes lignes"),
    prevus.length && actif ? creer("ul", { class: "agenda" }, prevus.slice(0, 20).map((e) => creer("li", {},
      creer("time", { datetime: e.date }, dateCourte(e.date)),
      creer("span", {}, creer("b", {}, e.nom), ` : ${e.quoi}${e.a_confirmer ? ", date à confirmer" : ""} `,
        String(e.source_url).startsWith("https://") ? creer("a", { href: e.source_url, target: "_blank", rel: "noopener" }, "source") : null)))) : null,
    creer("p", { class: "aide" }, prevus.length || !actif ? explication : `Rien de prévu pour l'instant. ${explication}`));
}

function montantInvesti(ligne) {
  if (ligne.pru && ligne.quantite) return ligne.quantite * ligne.pru;
  return ligne.valeur_fichier || 0;
}

const portefeuilleReel = () => etat.portefeuille.lignes.length > 0 && etat.portefeuille.origine !== "exemple";
const verifieLe = () => [etat.portefeuille.date_maj, etat.portefeuille.confirme_le].filter(Boolean).sort().at(-1) ?? "";

function changerPortefeuille(modifier, { dater = true } = {}) {
  const avant = copie(etat.portefeuille);
  modifier(etat.portefeuille);
  if (dater) {
    const { jour } = maintenantAParis();
    if (etat.versions[0]?.archive_le !== jour) garderUneVersion(avant); // une par jour suffit pour des retouches
    const depart = etat.versions[0]?.archive_le === jour ? etat.versions[0].lignes : [];
    Object.assign(etat.portefeuille, { date_maj: jour, changements: depart.length ? differences(depart, etat.portefeuille.lignes) : [] });
  }
  dessinerPortefeuille();
  dessinerAvis();
  enregistrer("portefeuille");
}

function remplacerPortefeuille(nouveau, memeVide = false) {
  garderUneVersion(copie(etat.portefeuille), memeVide);
  const { operations = [], divisions = [] } = etat.portefeuille; // l'historique suit, sauf si le nouveau apporte le sien
  etat.portefeuille = { ...PORTEFEUILLE_VIDE, operations, divisions, ...copie(nouveau) };
  dessinerPortefeuille();
  dessinerAvis();
  enregistrer("portefeuille");
}

function differences(avant, apres) {
  const textes = [];
  for (const ligne of apres) {
    const ancienne = chercherLaMeme(ligne, avant);
    if (!ancienne) textes.push(`Nouvelle ligne : ${nomLisible(ligne)}${ligne.quantite ? `, ${enTitres(ligne.quantite)}` : ""}`);
    else if (ancienne.quantite && ligne.quantite && ancienne.quantite !== ligne.quantite) textes.push(`${nomLisible(ligne)} : ${enTitres(ancienne.quantite)} avant, ${ecrireQuantite(ligne.quantite)} maintenant`);
  }
  return [...textes, ...avant.filter((ligne) => !chercherLaMeme(ligne, apres)).map((ligne) => `${nomLisible(ligne)} n'y est plus`)];
}

// Avant une opération, « memeVide » garde aussi un PEA vide : la dernière opération peut toujours être annulée.
function garderUneVersion(ancien, memeVide = false) {
  const contenu = ancien.lignes.length || ancien.operations?.length || connu(ancien.especes);
  if (!(contenu || memeVide) || ancien.origine === "exemple" || etat.mode === "attente") return;
  etat.versions = [{ ...ancien, archive_le: maintenantAParis().jour }, ...etat.versions].slice(0, VERSIONS_MAX);
  while (etat.versions.length > 1 && new Blob([JSON.stringify(etat.versions)]).size > TAILLE_DES_VERSIONS) etat.versions.pop();
  rangerAPart("portefeuille/versions", { versions: etat.versions });
  dessinerVersions();
}

function revenirALaVersion(numero) {
  const { archive_le: _, ...choisie } = etat.versions[numero];
  const { operations = [], divisions = [] } = choisie;
  const suite = suivreUnRetour(reponse("pea.versements"), reponse("pea.reperes"), etat.portefeuille.operations ?? [], operations);
  etat.versions = etat.versions.filter((version, rang) => rang !== numero);
  remplacerPortefeuille({ ...choisie, operations, divisions, changements: [] }, true);
  changerPlusieurs({ "pea.versements": suite.versements, "pea.reperes": suite.reperes });
  if (!etat.versions.length) rangerAPart("portefeuille/versions", { versions: [] });
  dessinerVersions();
}

const enMinuscule = (texte) => texte.charAt(0).toLowerCase() + texte.slice(1);

function dessinerVersions() {
  $("versions").hidden = !etat.versions.length;
  const direLaVersion = ({ lignes, date_maj: jour, operations }) => {
    const derniere = operations?.at(-1);
    const apres = derniere ? `, dernière opération : ${enMinuscule(direLOperation(derniere))}` : "";
    if (!lignes.length) return `PEA vide${apres}`;
    return `${lignes.length} ligne${lignes.length > 1 ? "s" : ""}, à jour au ${jour ? dateCourte(jour) : "jour inconnu"}${apres}`;
  };
  remplir($("liste-versions"), ...etat.versions.map((version, numero) => creer("li", {},
    creer("span", {}, `${direLaVersion(version)} (version remplacée le ${dateCourte(version.archive_le)})`),
    creer("button", { type: "button", class: "lien", onclick: () => revenirALaVersion(numero) }, "Remettre celle-ci"))));
}

// ---- ce que la newsletter sait de ce PEA, et ce qui lui manque

function dessinerEtatDuSuivi() {
  const zone = $("etat-du-suivi");
  const suivi = niveauDeSuivi(etat.portefeuille);
  zone.hidden = !portefeuilleReel() || suivi === "complet";
  if (zone.hidden) return;
  const manque = ceQuiManque(etat.portefeuille);
  const regler = (texte, modifier) => creer("button", { type: "button", class: "secondaire", onclick: () => changerPortefeuille(modifier, { dater: false }) }, texte);
  const textes = {
    partiel: ["Suivi partiel", "La newsletter suit ce qui est connu, et le rappelle à chaque fois."],
    noms: ["Suivi sans montants", "La newsletter suit le cours et l'actualité de ces valeurs. Tape une quantité pour aller plus loin."],
    aucun: ["PEA mis de côté", "Il n'y a pas assez d'informations : la newsletter fait comme si tu n'avais pas de PEA."],
  }[suivi];
  remplir(zone, creer("b", {}, textes[0]), creer("p", {}, textes[1]),
    manque.length ? creer("p", { class: "aide" }, `Il manque ${enumerer(manque)}.`) : null,
    creer("div", { class: "boutons" },
      suivi !== "aucun" && etat.portefeuille.manque.length ? regler("C'est complet maintenant", (p) => { p.manque = []; }) : null,
      suivi === "aucun" ? regler("Suivre quand même ce qui est connu", (p) => { p.suivi = ""; }) : regler("Faire comme si je n'avais pas de PEA", (p) => { p.suivi = "aucun"; })));
}

// ---- le message en haut de la page : un rappel, une question en attente, ou « c'est noté »

const rappelDu = () => {
  const delai = JOURS_PAR_FREQUENCE[reponse("pea.frequence_maj")];
  return Boolean(delai) && portefeuilleReel() && Boolean(verifieLe()) && plusJours(verifieLe(), delai) <= maintenantAParis().jour;
};
const versLaMiseAJour = () => { etat.avis = null; ouvrir("portefeuille"); dessinerAvis(); $("facons").scrollIntoView({ block: "center" }); };
const confirmerQueRienNeChange = (jour) => changerPortefeuille((p) => { p.confirme_le = jour; }, { dater: false });

function dessinerAvis() {
  const zone = $("avis");
  let avis = etat.avis;
  if (!avis && aUnPea() && etat.mode !== "attente") {
    if (etat.attente && !etat.lecture) {
      const nombre = etat.attente.questions.length;
      avis = { texte: `Ton IA a lu ce que tu as envoyé le ${dateCourte(etat.attente.le)}. Il lui reste ${nombre > 1 ? `${nombre} questions` : "une question"} avant de l'enregistrer.`,
        boutons: [["Y répondre", () => { ouvrir("portefeuille"); ouvrirLaLecture(copie(etat.attente.lecture)); dessinerAvis(); }, true], ["Laisser tomber", () => { etat.attente = null; oublier("portefeuille/en_attente"); dessinerAvis(); }]] };
    } else if (rappelDu()) {
      avis = { texte: `Ton PEA a été vérifié le ${dateCourte(verifieLe())}. As-tu acheté ou vendu depuis ?`,
        boutons: [["Rien n'a changé", () => { confirmerQueRienNeChange(maintenantAParis().jour); }, true], ["Mettre à jour", versLaMiseAJour]] };
    }
  }
  if (!avis && horaireEnRetard() && !branchement.occupe) {
    avis = { texte: `Ton nouvel horaire (${joursEnClair(reglagesDEnvoi())}, vers ${heureLisible(reponse("envoi.heure"))}) n'est pas encore appliqué à la tâche planifiée.`,
      boutons: [["Appliquer cet horaire", appliquerLHoraire, true]] };
  }
  if (!avis && pourChanger() && ongletActif !== "installer") {
    avis = { texte: "Voici les réglages de ta newsletter. Change ce que tu veux : l'aperçu suit, et rien ne part sans toi. Ton adresse, tes montants et tes textes ne sont pas dans ce lien. S'il manque quelque chose ici, laisse vide : ça ne changera pas.", boutons: [] };
  }
  if (!avis && etat.mode === "local" && ongletActif !== "installer") {
    avis = { texte: "Mon PEA au quotidien, une newsletter de Bourse gratuite, écrite à partir de ton PEA. Essaie les réglages : l'aperçu suit. Rien n'est envoyé, tes choix restent dans ce navigateur.",
      boutons: [["L'installer", () => { ouvrir("installer"); window.scrollTo({ top: 0 }); }, true]], lien: { href: D.depot, texte: "Voir le projet" } };
  }
  zone.hidden = !avis;
  if (!avis) return;
  remplir(zone, creer("p", {}, avis.texte), creer("div", { class: "boutons" }, avis.boutons.map(([texte, action, plein]) => creer("button", { type: "button", class: plein ? "principal" : "secondaire", onclick: action }, texte)),
    avis.lien ? creer("a", { class: "lien", href: avis.lien.href, target: "_blank", rel: "noopener" }, avis.lien.texte) : null));
}

// Le bouton « Rien n'a changé » d'un mail ouvre cette page avec #rien-au-2026-12-24. La date vient du mail :
// rouvrir un vieux message ne confirme jamais une date plus récente.
function confirmerDepuisLeMail() {
  if (!etat.rienAu || etat.mode === "attente" || (base && !documents.portefeuille.lu)) return;
  const date = etat.rienAu;
  etat.rienAu = "";
  const fermer = ["D'accord", () => { etat.avis = null; dessinerAvis(); }];
  if (!portefeuilleReel() || date > maintenantAParis().jour) {
    etat.avis = { texte: "Il n'y a pas encore de portefeuille à confirmer ici.", boutons: [["Donner mon PEA", versLaMiseAJour, true], fermer] };
  } else if (verifieLe() >= date) {
    etat.avis = { texte: `C'était déjà noté : ton PEA est à jour au ${dateCourte(verifieLe())}.`, boutons: [fermer] };
  } else {
    const avant = etat.portefeuille.confirme_le;
    confirmerQueRienNeChange(date);
    etat.avis = { texte: `C'est noté : rien n'a changé dans ton PEA au ${dateCourte(date)}.`,
      boutons: [fermer, ["En fait, si", () => { confirmerQueRienNeChange(avant); versLaMiseAJour(); }]] };
  }
  dessinerAvis();
}

function lireLAdresse() {
  const nom = location.hash.slice(1);
  const [, reglagesDuMail] = /^mes-reglages=([\w-]+)$/.exec(nom) ?? [];
  if (reglagesDuMail) etat.reglagesDuMail = reglagesDuMail;
  const [, date] = /^rien-au-(\d{4}-\d{2}-\d{2})$/.exec(nom) ?? [];
  if (date) etat.rienAu = date;
  const [, aEcouter] = /^ecouter-(\d{4}-\d{2}-\d{2})$/.exec(nom) ?? [];
  if (aEcouter) etat.aEcouter = aEcouter;
  if (nom === "achat") etat.achatVoulu = true;
  if (nom === "sans-ia") { depart.voie = "github"; ongletVoulu = "installer"; ouvrir("installer"); }
  if (nom === "nouvelle-version") { etat.versionVoulue = true; ouvrir("reglages"); dessinerLaNouvelleVersion(); }
  if (nom === "horaire") { ouvrir("reglages"); $("branchement").scrollIntoView({ block: "center" }); }
  if (date || aEcouter || ["reglages", "portefeuille", "alertes", "historique", "installer", "achat"].includes(nom)) {
    ongletVoulu = date || nom === "achat" ? "portefeuille" : aEcouter ? "historique" : nom;
    ouvrir(ongletVoulu);
  }
  suivreLeMail();
}

// Ce qu'un bouton de mail a demandé, dès que la page a lu les données.
function suivreLeMail() {
  confirmerDepuisLeMail();
  if (etat.reglagesDuMail && etat.mode === "local") {
    const code = etat.reglagesDuMail;
    etat.reglagesDuMail = "";
    ouvrirLesReglagesDuMail(code);
  }
  if (etat.mode === "attente" || (base && !Object.values(documents).every((fiche) => fiche.lu))) return;
  if (etat.achatVoulu) { etat.achatVoulu = false; if (aUnPea()) { ouvrir("portefeuille"); ouvrirLAchatRegulier(); } }
  if (etat.aEcouter) { preparerLaVoix(etat.aEcouter); etat.aEcouter = ""; }
}

function dessinerPortefeuille() {
  const { lignes, origine } = etat.portefeuille;
  const frequence = reponse("pea.frequence_maj");
  $("gestes").hidden = !portefeuilleReel() || Boolean(etat.lecture);
  $("rien-change").hidden = rappelDu(); // le bandeau du haut pose déjà la question
  $("titre-facons").textContent = portefeuilleReel() ? "Ou redonne-le en entier" : "Comment veux-tu le donner ?";
  if (origine === "exemple") {
    $("fraicheur").textContent = "Ce sont des lignes d'exemple. Remplace-les par les tiennes avec une des façons ci-dessous.";
  } else if (verifieLe()) {
    const rappel = JOURS_PAR_FREQUENCE[frequence] && !rappelDu() ? ` Prochain rappel vers le ${dateCourte(plusJours(verifieLe(), JOURS_PAR_FREQUENCE[frequence]))}.` : "";
    $("fraicheur").textContent = `À jour au ${dateCourte(verifieLe())}.${rappel} Les cours se mettent à jour tout seuls.`;
  } else {
    $("fraicheur").textContent = "Donne-le comme tu peux : captures, fichier, phrase. Tu pourras tout changer ensuite.";
  }
  dessinerEtatDuSuivi();
  dessinerVersions();
  dessinerGeste();
  dessinerOperations();

  const zone = $("lignes");
  remplir(zone);
  if (!lignes.length) {
    const premier = reponse("pea.versements") === null && !reponse("pea.ouverture");
    zone.append(creer("div", { class: "vide" },
      creer("b", {}, "Aucune ligne pour l'instant"),
      creer("p", {}, "En attendant, la newsletter fait comme si tu n'avais pas de PEA. Dès que tu ajoutes une ligne, elle suit son cours et son actualité."),
      creer("p", {}, "Ton PEA est tout neuf ? Commence ici :"),
      creer("div", { class: "boutons" },
        creer("button", { class: "secondaire", type: "button", onclick: () => ouvrirLeGeste("versement", {}, premier) }, premier ? "Noter mon premier versement" : "Noter un versement"),
        creer("button", { class: "secondaire", type: "button", onclick: () => ouvrirLeGeste("achat") }, "Noter mon premier achat")),
      creer("div", { class: "boutons" },
        creer("button", { class: "secondaire", type: "button", onclick: () => changerPortefeuille((p) => { p.lignes = copie(EXEMPLE); p.origine = "exemple"; }) }, "Voir avec un exemple"))));
  } else {
    const suivies = reponse("pea.valeurs_suivies").map((v) => v.code || v.nom);
    const corps = creer("tbody");
    lignes.forEach((ligne, numero) => {
      const champ = (cle, nom, texte, manque) => creer("td", { "data-l": nom, class: manque ? "manque" : "" }, creer("input", {
        type: "text", id: `ligne-${numero}-${cle}`, "aria-label": `${nom} de ${ligne.nom}`, inputmode: cle === "code" ? undefined : "decimal", value: texte,
        placeholder: { code: "EPA:…", pru: "facultatif", quantite: "inconnue" }[cle],
        onchange: (evenement) => corrigerLigne(numero, cle, evenement.target),
      }));
      const suivie = suivies.includes(ligne.code || ligne.nom);
      const resume = resumeDuRepere(ligne);
      const ouvert = etat.repere?.cle === cleDeValeur(ligne);
      corps.append(creer("tr", {},
        creer("td", { "data-l": "Nom" }, creer("span", { class: "nom-ligne" }, ligne.nom), ligne.isin ? creer("div", { class: "aide" }, ligne.isin) : null,
          ligne.estimee || ligne.a_estimer ? creer("div", { class: "aide" }, ligne.estimee ? "Quantité estimée, à confirmer" : "Quantité estimée à la prochaine newsletter") : null,
          resume ? creer("div", { class: "aide" }, resume) : null),
        champ("quantite", "Quantité", ligne.quantite ? nombreSimple(ligne.quantite) : "", !ligne.quantite && !ligne.a_estimer),
        champ("pru", "Prix d'achat (€)", ligne.pru ? prixSimple(ligne.pru) : ""),
        champ("code", "Code", ligne.code || "", !ligne.code && !aUnPrixConnu(ligne)),
        creer("td", { class: "cellule-outils", "data-l": "" }, creer("div", { class: "outils" },
          creer("button", { type: "button", class: "icone", "aria-pressed": String(Boolean(resume)), "aria-expanded": String(ouvert), title: "Mes repères : pourquoi, poids, prix", "aria-label": `Mes repères pour ${ligne.nom}`, onclick: () => basculerLeRepere(ligne, true) }, dessin(REPERE, 21)),
          creer("button", { type: "button", class: "icone", "aria-pressed": String(suivie), title: suivie ? "Ne plus surveiller en priorité" : "Surveiller en priorité", "aria-label": `Surveiller ${ligne.nom} en priorité`, onclick: () => basculerSuivie(ligne) }, dessin(ETOILE, 21, suivie)),
          creer("button", { type: "button", class: "icone", title: "Retirer", "aria-label": `Retirer ${ligne.nom}`, onclick: () => changerPortefeuille((p) => p.lignes.splice(numero, 1)) }, dessin(CORBEILLE))))));
      if (ouvert) corps.append(creer("tr", { class: "rang-repere" }, creer("td", { colspan: 5 }, etat.repere.element)));
    });
    zone.append(creer("table", {}, creer("thead", {}, creer("tr", {}, [...["Ligne", "Quantité", "Prix d'achat (€)", "Code"].map((t) => creer("th", { scope: "col" }, t)), creer("th", { scope: "col" }, creer("span", { class: "lecteur" }, "Repères, surveiller ou retirer"))])), corps));
    const sansCode = lignes.filter((ligne) => !ligne.code);
    const enListe = (choisies) => enumerer(choisies.map((ligne) => ligne.nom));
    const fonds = sansCode.filter(aUnPrixConnu);
    const inconnues = sansCode.filter((ligne) => !aUnPrixConnu(ligne));
    if (fonds.length) zone.append(creer("p", { class: "aide" }, `Pas de code de cotation pour ${enListe(fonds)}. C'est normal pour un fonds de banque : il compte à son dernier prix connu. Pour une action ou un ETF, ton IA cherche le code, ou tape-le ici.`));
    if (inconnues.length) zone.append(creer("p", { class: "aide" }, `Code manquant pour ${enListe(inconnues)}. Ton IA le cherchera à son prochain passage, ou tape-le ici (EPA: puis le code affiché par ton courtier).`));
  }
  dessinerPoids();
  dessinerSuivies();
}

// Une ligne sans code de cotation compte quand même si on connaît un prix : celui du relevé, ou le dernier trouvé.
const aUnPrixConnu = (ligne) => Boolean(ligne.cours_connu || ligne.cours_fichier || (ligne.valeur_fichier && ligne.quantite));

const nombreSimple = (n) => n.toLocaleString("fr-FR", { maximumFractionDigits: 4 });
const prixSimple = (n) => n.toLocaleString("fr-FR", { minimumFractionDigits: 2, maximumFractionDigits: n >= 10 ? 2 : 4 }); // un prix moyen calculé a des décimales sans intérêt

function corrigerLigne(numero, cle, champ) {
  const ligne = etat.portefeuille.lignes[numero];
  if (cle === "code") {
    const code = champ.value.trim().toUpperCase();
    if (code && !/^[A-Z]+:[A-Z0-9.\-]+$/.test(code)) { champ.value = ligne.code || ""; return; }
    changerPortefeuille((p) => { p.lignes[numero].code = code; });
    return;
  }
  const nombre = lireNombre(champ.value);
  if (cle === "quantite" && !(nombre > 0)) { champ.value = ligne.quantite ? nombreSimple(ligne.quantite) : ""; return; }
  changerPortefeuille((p) => {
    p.lignes[numero][cle] = nombre > 0 ? nombre : null;
    if (cle === "quantite") for (const nom of ["estimee", "a_estimer", "cout"]) delete p.lignes[numero][nom];
    if (p.origine === "exemple") p.origine = "main";
  });
}

function dessinerPoids() {
  const zone = $("poids");
  remplir(zone);
  const lignes = etat.portefeuille.lignes.map((ligne) => ({ nom: ligne.nom, montant: montantInvesti(ligne) })).filter((l) => l.montant > 0);
  const total = lignes.reduce((somme, ligne) => somme + ligne.montant, 0);
  if (!total) return;
  lignes.sort((a, b) => b.montant - a.montant);
  const exact = etat.portefeuille.lignes.every((ligne) => ligne.pru && ligne.quantite);
  if (exact) zone.append(creer("h3", {}, "Montant investi"), creer("p", { class: "gros" }, euros(total)));
  else zone.append(creer("h3", {}, "Poids des lignes, environ"), creer("p", { class: "aide" }, "Il manque des quantités ou des prix d'achat pour un calcul exact."));
  for (const ligne of lignes.slice(0, 10)) {
    const part = (ligne.montant / total) * 100;
    zone.append(creer("div", { class: "barre-poids" }, creer("span", {}, ligne.nom), creer("b", {}, `${nombreFr(part)} %`), creer("i", { style: `--part:${part}%` })));
  }
  const verse = reponse("pea.versements");
  if (verse !== null) {
    const plafond = PLAFONDS[reponse("pea.plafond")];
    const reste = plafond - verse;
    zone.append(creer("h3", { style: "margin-top:22px" }, "Plafond de versements"),
      creer("div", { class: "barre-poids" }, creer("span", {}, `${euros(verse)} versés sur ${euros(plafond)}`), creer("b", {}, `${nombreFr(Math.min(100, (verse / plafond) * 100))} %`), creer("i", { style: `--part:${Math.min(100, (verse / plafond) * 100)}%` })),
      creer("p", { class: "aide" }, reste >= 0 ? `Il reste ${euros(reste)} avant le plafond.` : "Tu dépasses ce plafond : vérifie le total ou le type de plafond avec ton conseiller."));
  }
}

// ---- lire un fichier ou un collage

function chargerLecteurExcel() {
  if (globalThis.XLSX) return Promise.resolve(globalThis.XLSX);
  return new Promise((reussi, rate) => {
    const script = creer("script", { src: LECTEUR_EXCEL, integrity: EMPREINTE_LECTEUR, crossorigin: "anonymous" });
    script.onload = () => reussi(globalThis.XLSX);
    script.onerror = () => rate(new Error("Le lecteur Excel n'a pas pu se charger. Enregistre ton fichier en CSV, ou colle ton tableau."));
    document.head.append(script);
  });
}

async function tableauxDuFichier(fichier) {
  if (fichier.size > 5_000_000) throw new Error("Ce fichier dépasse 5 Mo : ce n'est sans doute pas un relevé de portefeuille.");
  const octets = new Uint8Array(await fichier.arrayBuffer());
  const debut = String.fromCharCode(...octets.slice(0, 4));
  if (debut === "%PDF") throw new Error("C'est un PDF. Donne-le à ton IA dans votre conversation, elle sait le lire. Ou fais-en des captures d'écran.");
  if (debut.startsWith("PK") || (octets[0] === 0xd0 && octets[1] === 0xcf)) {
    const XLSX = await chargerLecteurExcel();
    const classeur = XLSX.read(octets, { type: "array", cellDates: true });
    return classeur.SheetNames.map((nom) => XLSX.utils.sheet_to_json(classeur.Sheets[nom], { header: 1, raw: true, defval: null }));
  }
  let texte;
  if ((octets[0] === 0xff && octets[1] === 0xfe) || (octets[0] === 0xfe && octets[1] === 0xff)) {
    texte = new TextDecoder(octets[0] === 0xff ? "utf-16le" : "utf-16be").decode(octets);
  } else {
    try { texte = new TextDecoder("utf-8", { fatal: true }).decode(octets); } catch { texte = new TextDecoder("windows-1252").decode(octets); }
  }
  if (/<table/i.test(texte)) {
    const page = new DOMParser().parseFromString(texte, "text/html");
    return [Array.from(page.querySelectorAll("tr"), (tr) => Array.from(tr.querySelectorAll("td,th"), (td) => td.textContent.trim().replace(/\s+/g, " ")))];
  }
  return [tableauDepuisTexte(texte)];
}

$("fichier").addEventListener("change", async (evenement) => {
  const fichier = evenement.target.files[0];
  evenement.target.value = "";
  if (fichier) await lireFichier(fichier);
});
async function lireFichier(fichier) {
  if (fichier.type.startsWith("image/")) { montrerFacon("captures"); await lireLesCaptures([fichier]); return; }
  try {
    const lu = lirePortefeuille(await tableauxDuFichier(fichier), D.colonnes, D.valeurs);
    ouvrirLaLecture({ ...ficheDepuisUnFichier(lu), remarques: remarquesDuFichier(lu) });
  } catch (erreur) { dessinerEchec(erreur.message); }
}
$("rien-change").addEventListener("click", () => confirmerQueRienNeChange(maintenantAParis().jour));

const FACON_PREFEREE = { captures: "captures", fichier: "fichier", main: "coller", plus_tard: "captures" };
function montrerFacon(facon) {
  for (const nom of ["captures", "fichier", "coller", "main"]) $(`facon-${nom}`).hidden = nom !== facon;
  for (const bouton of document.querySelectorAll('[name="facon"]')) bouton.checked = bouton.value === facon;
}
$("facons").addEventListener("change", (e) => {
  montrerFacon(e.target.value);
  changer("pea.mode_saisie", ["coller", "main"].includes(e.target.value) ? "main" : e.target.value);
});

// ---- ajouter une ligne à la main

function trouverValeur(texte) {
  const isin = chercherIsin(texte);
  const simple = simplifier(texte);
  return D.valeurs.find((v) => (isin ? v.isin === isin : simplifier(v.nom) === simple || v.code.split(":")[1].toLowerCase() === simple));
}

$("ajouter-ligne").addEventListener("click", () => {
  const nom = $("saisie-nom").value.trim();
  const quantite = lireNombre($("saisie-quantite").value);
  const prix = lireNombre($("saisie-prix").value);
  if (!nom) { $("erreur-saisie").textContent = "Il manque le nom."; $("saisie-nom").focus(); return; }
  if (!(quantite > 0)) { $("erreur-saisie").textContent = "Il manque la quantité (un nombre)."; $("saisie-quantite").focus(); return; }
  $("erreur-saisie").textContent = "";
  const connue = trouverValeur(nom);
  const ligne = { nom: connue?.nom ?? nom, isin: connue?.isin ?? chercherIsin(nom), code: connue?.code ?? "", quantite, pru: prix > 0 ? prix : null };
  changerPortefeuille((p) => {
    if (p.origine === "exemple") p.lignes = [];
    const inconnue = p.lignes.find((l) => memeLigne(l, ligne) && !l.quantite);
    if (inconnue) { // on connaissait le nom, pas la quantité
      Object.assign(inconnue, { quantite, pru: ligne.pru ?? inconnue.pru ?? null });
      for (const nom of ["a_estimer", "cout"]) delete inconnue[nom];
    } else p.lignes = fusionner([...p.lignes, ligne], []);
    p.origine = "main";
    p.suivi = ""; // une ligne de plus : on recommence à suivre ce PEA
  });
  for (const id of ["saisie-nom", "saisie-quantite", "saisie-prix"]) $(id).value = "";
  $("saisie-nom").focus();
});
for (const id of ["saisie-nom", "saisie-quantite", "saisie-prix"]) {
  $(id).addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("ajouter-ligne").click(); } });
}

// ---- valeurs surveillées en priorité

const memeValeur = (a, b) => (a.code && b.code ? a.code === b.code : simplifier(a.nom) === simplifier(b.nom));
function basculerSuivie(valeur) {
  const suivies = reponse("pea.valeurs_suivies");
  const sans = suivies.filter((v) => !memeValeur(v, valeur));
  if (sans.length === suivies.length) sans.push({ nom: valeur.nom, code: valeur.code || "" });
  changer("pea.valeurs_suivies", sans);
}
const dansLePea = (valeur) => etat.portefeuille.lignes.some((ligne) => memeValeur(ligne, valeur));
function dessinerSuivies() {
  // Une valeur qui a seulement un prix à surveiller compte aussi : elle a son cours et son actualité.
  const suivies = reponse("pea.valeurs_suivies");
  const autres = reponse("pea.reperes").filter((repere) => !suivies.some((v) => memeValeur(v, repere)) && !dansLePea(repere));
  const resumes = [...suivies, ...autres].map((valeur) => [valeur, resumeDuRepere(valeur)]);
  const ouverte = [...suivies, ...autres].find((valeur) => etat.repere?.cle === cleDeValeur(valeur));
  remplir($("liste-suivies"), ...resumes.map(([valeur, resume]) => creer("li", {},
    creer("button", { type: "button", class: "nom-suivie", "aria-expanded": String(valeur === ouverte), onclick: () => basculerLeRepere(valeur, dansLePea(valeur)) }, valeur.nom, resume ? creer("span", { class: "aide" }, resume) : null),
    creer("button", { type: "button", class: "icone", "aria-label": `Ne plus surveiller ${valeur.nom}`, onclick: () => retirerSuivie(valeur) }, dessin(CROIX, 16)))));
  // Le même formulaire sert dans le tableau du portefeuille : il n'est qu'à un endroit à la fois.
  if (ouverte && ongletActif === "alertes") remplir($("repere-suivie"), etat.repere.element); else remplir($("repere-suivie"));
}
function retirerSuivie(valeur) {
  changerPlusieurs({
    "pea.valeurs_suivies": reponse("pea.valeurs_suivies").filter((v) => !memeValeur(v, valeur)),
    ...(dansLePea(valeur) ? {} : { "pea.reperes": reponse("pea.reperes").filter((v) => !memeValeur(v, valeur)) }),
  });
}
$("ajouter-suivie").addEventListener("click", () => {
  const texte = $("saisie-suivie").value.trim();
  if (!texte) return;
  const connue = trouverValeur(texte);
  const code = connue?.code ?? (/^[A-Za-z]+:[\w.\-]+$/.test(texte) ? texte.toUpperCase() : "");
  const valeur = { nom: connue?.nom ?? texte, code };
  $("erreur-suivie").textContent = code ? "" : "Je ne connais pas son code : ton IA le cherchera à son prochain passage.";
  if (!reponse("pea.valeurs_suivies").some((v) => memeValeur(v, valeur))) basculerSuivie(valeur);
  $("saisie-suivie").value = "";
});
$("saisie-suivie").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); $("ajouter-suivie").click(); } });

// ---------------------------------------------------------------------------- alertes

function dessinerModeEmploiAlertes() {
  const zone = $("mode-emploi-alertes");
  if (!reponse("alertes.actives")) { remplir(zone); return; }
  const moteur = sansIA() ? "github" : reponse("alertes.moteur");
  const boite = creer("div", { class: "mode-emploi" });
  if (moteur === "google") {
    const feuille = lire("liens.feuille_de_cours");
    const ouvrir = feuille?.startsWith("https://docs.google.com/") ? creer("a", { href: feuille, target: "_blank", rel: "noopener" }, "ta feuille de cours") : "ta feuille de cours";
    const bouton = creer("button", { class: "principal", type: "button", onclick: () => copier(D.script_alertes, bouton) }, "Copier le script");
    boite.append(creer("h3", {}, etat.mode === "local" ? "Le script, une fois ta newsletter installée" : "Installer le script (une seule fois)"), creer("ol", {},
      creer("li", {}, "Copie le script avec le bouton."),
      creer("li", {}, "Ouvre ", ouvrir, ", puis Extensions, Apps Script."),
      creer("li", {}, "Remplace le texte affiché par le script et enregistre."),
      creer("li", {}, "Choisis « activer », clique sur Exécuter et autorise. Google prévient que l'application n'est pas validée : c'est ton propre script."),
      creer("li", {}, "Un mail arrive aussitôt : il te dit que la surveillance est en route.")), bouton,
      creer("p", { class: "aide" }, "Les alertes partent de Google, donc de ton Gmail. Ton IA recopie tes réglages d'alerte dans la feuille à chaque newsletter : un changement fait ici est pris en compte à la suivante."));
  } else if (moteur === "github") {
    boite.append(creer("h3", {}, "Avec GitHub"),
      creer("p", {}, "Rien de plus à installer : ta copie privée regarde les cours aux heures choisies et t'écrit si besoin."),
      creer("p", { class: "aide" }, "Un changement fait ici compte une fois tes réglages rangés de nouveau dans ta copie : onglet Installer, « Changer un réglage »."));
  } else {
    const passages = reponse("alertes.passages") * 5;
    boite.append(creer("h3", {}, "Avec ton IA"),
      creer("p", {}, `Rien à installer. Elle regarde les cours ${passages} fois par semaine et s'arrête aussitôt s'il n'y a rien à dire.`),
      creer("p", { class: "aide" }, "Chaque passage utilise quand même une petite part de ton abonnement. Pour ne rien consommer, choisis le script Google."));
  }
  remplir(zone, boite);
}

// ------------------------------------------------------------------------- historique

const editionsLues = new Map(); // jour -> texte, pour celles que la personne a rouvertes
function dessinerHistorique() {
  const zone = $("envois");
  if (!etat.journal.length) {
    remplir(zone, creer("div", { class: "vide" }, creer("b", {}, "Rien pour l'instant"), creer("p", {}, "Chaque newsletter et chaque alerte envoyée apparaîtra ici, avec les liens des articles.")));
    return;
  }
  remplir(zone, ...etat.journal.map((page) => {
    const bloc = creer("article", { class: "envoi" }, creer("time", { datetime: page.date }, majuscule(dateLongue(page.date))));
    if (page.objet) bloc.append(creer("p", {}, creer("b", {}, page.objet)));
    for (const alerte of page.alertes ?? []) {
      const variation = Number(alerte.variation);
      bloc.append(creer("p", { class: variation < 0 ? "baisse" : "hausse" }, `Alerte à ${heureLisible(alerte.heure)} : ${alerte.nom} ${variation > 0 ? "+" : ""}${nombreFr(variation, 1)} %`));
    }
    const articles = (page.actualites ?? []).filter((a) => a.titre);
    if (articles.length) {
      bloc.append(creer("ul", {}, articles.map((a) => creer("li", {}, String(a.url).startsWith("https://")
        ? creer("a", { href: a.url, target: "_blank", rel: "noopener" }, a.titre) : a.titre))));
    }
    if (editionsLues.has(page.date)) {
      bloc.append(creer("div", { class: "relecture-edition", tabindex: 0, role: "region", "aria-label": `Édition du ${dateCourte(page.date)}` }, avecLiens(editionsLues.get(page.date))));
    }
    if (page.objet && base) {
      bloc.append(creer("div", { class: "liens-envoi" },
        editionsLues.has(page.date) ? null : creer("button", { type: "button", class: "lien", onclick: (e) => { e.target.disabled = true; relire(page.date); } }, "Relire cette édition"),
        creer("button", { type: "button", class: "lien", onclick: () => { preparerLaVoix(page.date); $("lecteur-voix").scrollIntoView({ block: "nearest" }); } }, "Écouter")));
    }
    return bloc;
  }));
}

// Le texte complet d'une édition est rangé à part : la page ne le charge que si on le demande.
async function relire(jour) {
  let texte = "Le texte de cette édition n'a pas été gardé.";
  try {
    const instantane = await base.doc(`editions/${jour}`).get();
    if (instantane.exists) texte = String(instantane.data().texte ?? texte);
  } catch {
    texte = "La lecture n'a pas abouti. Recharge la page pour réessayer.";
  }
  editionsLues.set(jour, texte);
  dessinerHistorique();
}
const avecLiens = (texte) => texte.split(/(https:\/\/[^\s)]+)/).map((morceau) => (morceau.startsWith("https://")
  ? creer("a", { href: morceau, target: "_blank", rel: "noopener" }, "lien") : morceau));

async function copier(texte, bouton) {
  const avant = bouton.textContent;
  try {
    await navigator.clipboard.writeText(texte);
    bouton.textContent = "Copié";
  } catch {
    const zone = creer("textarea", { rows: 8, "aria-label": "Texte à copier" });
    zone.value = texte;
    bouton.after(zone);
    zone.select();
    bouton.textContent = "Copie le texte ci-dessous";
  }
  setTimeout(() => { bouton.textContent = avant; }, 2500);
}
$("copier-reglages").addEventListener("click", (e) => copier(JSON.stringify(reglagesComplets(), null, 2), e.target));
$("copier-portefeuille").addEventListener("click", (e) => copier(JSON.stringify(etat.portefeuille, null, 2), e.target));

// Les lignes à coller dans l'onglet « Cours » : nom, code, groupe, séparés par des tabulations.
function lignesPourLaFeuille() {
  const codes = new Set();
  const lignes = [];
  const comparaison = reponse("rubriques.graphique") ? D.comparaisons[reponse("pea.comparaison")] : undefined;
  const suivies = [...reponse("pea.valeurs_suivies"), ...reponse("pea.reperes")];
  // Une valeur cotée en couronnes ou en zlotys a besoin du taux de change.
  const devises = [...etat.portefeuille.lignes, ...suivies].map((valeur) => D.devises[(valeur.code || "").split(":")[0]]).filter(Boolean);
  const taux = devises.map((devise) => ({ nom: `1 ${devise} en euros`, code: `CURRENCY:${devise}EUR` }));
  const groupes = [["portefeuille", etat.portefeuille.lignes], ["suivi", suivies], ["comparaison", comparaison ? [comparaison] : []], ["change", taux]];
  for (const [groupe, valeurs] of groupes) {
    for (const valeur of valeurs) {
      if (!valeur.code || valeur.code.startsWith("INDEX") || codes.has(valeur.code)) continue; // les indices y sont déjà
      codes.add(valeur.code);
      lignes.push([valeur.nom, valeur.code, groupe].join("\t"));
    }
  }
  return lignes.join("\n");
}

function reglagesComplets() {
  const complets = copie(etat.reglages);
  for (const q of QUESTIONS) {
    if (lire(q.id) !== undefined) continue;
    const [groupe, nom] = q.id.split(".");
    (complets[groupe] ??= {})[nom] = q.defaut;
  }
  return complets;
}

// ---- reprendre des réglages copiés depuis un autre navigateur ou un fichier

function reponseValable(q, valeur) {
  const parmi = (v) => q.choix.some((choix) => choix.valeur === v);
  if (q.type === "choix" || q.type === "couleur") return parmi(valeur);
  if (q.type === "choix_multiple") return Array.isArray(valeur) && valeur.every(parmi) && (valeur.length > 0 || Boolean(q.vide_permis));
  if (q.type === "oui_non") return typeof valeur === "boolean";
  if (q.type === "nombre" || q.type === "montant") return (valeur === null && q.defaut === null) || (typeof valeur === "number" && valeur >= q.minimum && valeur <= q.maximum);
  if (q.type === "reperes") return Array.isArray(valeur) && valeur.every(repereValable);
  if (q.type === "valeurs") return Array.isArray(valeur) && valeur.every((v) => typeof v?.nom === "string" && v.nom && /^([A-Z]+:[A-Z0-9.\-]+)?$/.test(v.code ?? ""));
  if (typeof valeur !== "string") return false;
  if (q.type === "heure") return /^([01]\d|2[0-3]):[0-5]\d$/.test(valeur);
  if (q.type === "date") return /^(\d{4}-\d{2}-\d{2})?$/.test(valeur);
  if (q.type === "code_couleur") return /^#[0-9a-fA-F]{6}$/.test(valeur);
  if (q.type === "adresse") return verifierChamp(q, valeur)[1] === "";
  return valeur.length <= q.longueur_max;
}

$("reprendre-reglages").addEventListener("click", () => {
  const retour = $("retour-reprise");
  let lus;
  try { lus = JSON.parse($("reglages-colles").value); } catch { lus = null; }
  if (lus === null || typeof lus !== "object") { retour.textContent = "Je ne reconnais pas ce texte. Colle tout ce que donne le bouton « Copier »."; return; }
  const documentsLus = lus.documents && typeof lus.documents === "object" ? Object.values(lus.documents) : [lus];
  const textes = [];
  for (const document of documentsLus) {
    if (Array.isArray(document?.lignes)) textes.push(reprendreLePortefeuille(document));
    else if (document === lus || document?.envoi || document?.pea) textes.push(reprendreLesReglages(document));
  }
  retour.textContent = textes.join(" ") || "Je ne trouve ni réglages ni portefeuille dans ce texte.";
  $("reglages-colles").value = "";
});

function reprendreLePortefeuille(lus) {
  const lignes = lus.lignes.filter((l) => typeof l?.nom === "string" && (l.quantite > 0 || (l.quantite ?? null) === null)).map((l) => ({
    nom: l.nom, isin: String(l.isin ?? ""), code: String(l.code ?? ""), quantite: l.quantite > 0 ? Number(l.quantite) : null, pru: l.pru > 0 ? Number(l.pru) : null,
    ...(l.cours_connu > 0 ? { cours_connu: Number(l.cours_connu), cours_connu_le: String(l.cours_connu_le ?? ""), cours_source: String(l.cours_source ?? "") } : {}),
  }));
  if (!lignes.length) return "Il n'y a aucune ligne dans ce portefeuille.";
  const jour = (texte) => (/^\d{4}-\d{2}-\d{2}$/.test(texte) ? texte : "");
  remplacerPortefeuille({
    lignes, especes: typeof lus.especes === "number" ? lus.especes : null, date_maj: jour(lus.date_maj) || maintenantAParis().jour, confirme_le: jour(lus.confirme_le),
    origine: "fichier", suivi: lus.suivi === "aucun" ? "aucun" : "", manque: Array.isArray(lus.manque) ? lus.manque.map(String) : [], lu_le: jour(lus.lu_le),
    ...(Array.isArray(lus.operations) ? { operations: lus.operations } : {}), ...(Array.isArray(lus.divisions) ? { divisions: lus.divisions } : {}),
  });
  return `Portefeuille repris : ${lignes.length} ligne${lignes.length > 1 ? "s" : ""}.`;
}

function reprendreLesReglages(lus) {
  const reponses = {};
  const refusees = [];
  for (const q of QUESTIONS) {
    const valeur = lire(q.id, lus);
    if (valeur === undefined || (valeur === null && q.defaut === null) || (q.type === "adresse" && valeur === "")) continue;
    if (q.id === "envoi.mode" && etat.mode === "base") continue;
    if (reponseValable(q, valeur)) reponses[q.id] = valeur; else refusees.push(q.question);
  }
  if (!Object.keys(reponses).length) return "Je ne trouve aucun réglage dans ce texte.";
  changerPlusieurs(reponses);
  return `Réglages repris.${refusees.length ? ` Laissés de côté, car illisibles : ${refusees.join(", ")}` : ""}`;
}

// ---- tout effacer, y compris les anciennes éditions que la page n'a pas chargées

const attendre = (millisecondes) => new Promise((suite) => setTimeout(suite, millisecondes));
async function effacerDocument(chemin, essai = 1) {
  try {
    await base.doc(chemin).delete();
  } catch (erreur) {
    if (essai >= 5 || !["unavailable", "resource_exhausted"].includes(erreur?.code)) throw erreur;
    await attendre(1000 * essai); // trop de demandes d'un coup : on ralentit
    await effacerDocument(chemin, essai + 1);
  }
}
async function viderCollection(nom) {
  for (let tour = 0; tour < 250; tour += 1) {
    const { docs } = await base.collection(nom).limit(100).get();
    if (!docs.length) return;
    for (const page of docs) await effacerDocument(`${nom}/${page.id}`);
  }
}

let confirmation = 0;
$("tout-effacer").addEventListener("click", async (e) => {
  if (Date.now() - confirmation > 6000) {
    confirmation = Date.now();
    e.target.textContent = "Cliquer encore pour confirmer";
    $("retour-donnees").textContent = base ? "Réglages, portefeuille et historique seront supprimés. Les mails s'arrêteront." : "Tout ce que ce navigateur a gardé sera effacé. Une newsletter déjà installée continuera de partir.";
    setTimeout(() => { e.target.textContent = "Tout effacer"; }, 6000);
    return;
  }
  confirmation = 0;
  e.target.textContent = "Tout effacer";
  e.target.disabled = true;
  $("retour-donnees").textContent = "Effacement en cours. Garde cette page ouverte.";
  for (const nom of Object.keys(documents)) { clearTimeout(documents[nom].minuterie); documents[nom].sale = false; }
  try {
    if (base) {
      for (let tour = 0; tour < 50 && Object.values(documents).some((fiche) => fiche.enCours); tour += 1) await attendre(100);
      for (const tache of [etat.systeme.tache, etat.systeme.tache_alertes].filter(Boolean)) {
        try { await changerLaTache({ enabled: false }, tache); } catch { /* sans réglages, elle n'enverra rien de toute façon */ }
      }
      // Les réglages d'abord : sans eux, la tâche planifiée n'envoie plus rien, même si la suite est interrompue.
      for (const chemin of ["reglages/actuels", "portefeuille/actuel", "portefeuille/versions", "portefeuille/en_attente", "echeances/actuelles", "systeme/etat", "systeme/demande", "systeme/code"]) await effacerDocument(chemin);
      for (const nom of ["editions", "journal", "versions", "paquets"]) await viderCollection(nom);
    } else {
      for (const nom of [...Object.keys(documents), "portefeuille/versions", "voie", "copie-github"]) localStorage.removeItem(`mon-pea-${nom}`);
      Object.assign(depart, { voie: "", copie: "", publique: false, illisible: false });
      quitterLesChangements();
      $("copie-github").value = "";
    }
    etat.reglages = {};
    etat.portefeuille = { ...PORTEFEUILLE_VIDE };
    Object.assign(etat, { versions: [], attente: null, lecture: null, avis: null, geste: null, repere: null });
    fermerLaVoix();
    etat.journal = [];
    etat.calendrier = [];
    etat.systeme = {};
    etat.nouvelles = [];
    etat.annulations = [];
    editionsLues.clear();
    rafraichir();
    $("retour-donnees").textContent = base ? "Tout est effacé, et plus aucun mail ne partira. Tu peux aussi supprimer la tâche planifiée dans Claude, et ta feuille de cours dans Google Drive." : "C'est effacé de ce navigateur.";
  } catch {
    $("retour-donnees").textContent = "L'effacement n'est pas terminé. Réessaie dans un instant : il reprendra où il s'est arrêté.";
  }
  e.target.disabled = false;
});

// ----------------------------------------------------------------------------- onglets

let ongletActif = "reglages";
let ongletVoulu = ""; // demandé par l'adresse, à ouvrir dès que les réglages sont lus
function ouvrir(nom) {
  if (["portefeuille", "alertes"].includes(nom) && !aUnPea()) nom = "reglages";
  if (["historique", "installer"].includes(nom)) nom = etat.mode === "local" ? "installer" : "historique"; // l'un remplace l'autre
  ongletActif = nom;
  for (const vue of document.querySelectorAll(".vue")) vue.hidden = vue.id !== nom;
  for (const bouton of $("onglets").children) {
    const actif = bouton.id === `onglet-${nom}`;
    bouton.setAttribute("aria-selected", String(actif));
    bouton.tabIndex = actif ? 0 : -1;
  }
  $("voir-apercu").classList.toggle("visible", nom === "reglages");
  if (nom === "reglages") ajusterApercu();
  if (etat.repere) dessinerPortefeuille(); // le formulaire des repères suit l'onglet ouvert
  if (etat.mode === "local") { dessinerLInstallation(); dessinerAvis(); } // « Installer » suit le portefeuille, et sa présentation s'efface
}
$("onglets").addEventListener("click", (e) => { const bouton = e.target.closest("button"); if (bouton) { ongletVoulu = ""; ouvrir(bouton.id.slice(7)); window.scrollTo({ top: Math.min(window.scrollY, $("entete").offsetHeight) }); } });
$("onglets").addEventListener("keydown", (e) => {
  if (!["ArrowLeft", "ArrowRight"].includes(e.key)) return;
  const visibles = [...$("onglets").children].filter((b) => !b.hidden);
  const suivant = visibles[(visibles.findIndex((b) => b.id === `onglet-${ongletActif}`) + (e.key === "ArrowRight" ? 1 : -1) + visibles.length) % visibles.length];
  suivant.focus();
  ouvrir(suivant.id.slice(7));
});

// ------------------------------------------------------------------- tout redessiner

function rafraichir() {
  for (const q of QUESTIONS) {
    controles.get(q.id)?.(reponse(q.id));
    for (const element of document.querySelectorAll(`[data-question="${q.id}"]`)) element.hidden = !concerne(q);
  }
  for (const bloc of document.querySelectorAll(".etape")) {
    bloc.hidden = !bloc.querySelector("#profils") && ![...bloc.querySelectorAll("[data-question]")].some((element) => !element.hidden);
  }
  for (const { renvoi } of PLAN) if (renvoi) renvoi[1].hidden = renvoi[0].hidden;
  compterLesOptionsChangees();
  dessinerProfils();
  for (const element of document.querySelectorAll("[data-pea]")) element.hidden = !aUnPea();
  if (["portefeuille", "alertes"].includes(ongletActif) && !aUnPea()) ouvrir("reglages");
  $("suivi").hidden = !aUnPea();
  $("annuler").hidden = !etat.annulations.length;
  peindre();
  dessinerFrise();
  dessinerEntete();
  dessinerApercu();
  dessinerPortefeuille();
  dessinerAvis();
  dessinerCalendrier();
  dessinerModeEmploiAlertes();
  dessinerHistorique();
  dessinerLInstallation();
  dessinerLEnvoi();
  dessinerLaNouvelleVersion();
  dessinerLaSurveillance();
  $("ou-sont-mes-donnees").textContent = etat.mode === "local"
    ? "Cette page n'est reliée à rien : ce que tu y mets reste dans ce navigateur."
    : "Elles sont dans cette page, sur ton compte Claude. Toi seul peux les lire, même si tu la partages.";
  dessinerAPropos();
}

// -------------------------------------------------------------------- enregistrement

// La première newsletter qui tiendra compte d'un changement fait maintenant : la tâche lit les réglages en démarrant, avant l'heure choisie.
function direQuandCaCompte() {
  if (!etat.systeme.newsletter_active) return "Enregistré.";
  const { jour, minutes } = maintenantAParis();
  const prochaine = prochaineEdition(reglagesDEnvoi(), jour, partieAujourdhui() ? 1440 : minutes + MINUTES_DE_PREPARATION);
  if (!prochaine) return "Enregistré.";
  return `Enregistré. Pris en compte dans ${prochaine.edition === "bilan" ? "le bilan" : "la newsletter"} ${prochaine.date === jour ? "d'aujourd'hui" : `de ${dateLongue(prochaine.date)}`}.`;
}

function annoncer(texte, probleme = false) {
  $("texte-etat").textContent = texte;
  $("etat").classList.toggle("probleme", probleme);
}

function enregistrer(nom) {
  if (etat.mode === "local") dessinerLInstallation(); // ce que la demande emporte vient de changer
  const fiche = documents[nom];
  fiche.sale = true;
  annoncer(etat.mode === "attente" ? "Connexion…" : "Enregistrement…");
  clearTimeout(fiche.minuterie);
  fiche.minuterie = setTimeout(() => ecrireDocument(nom), 600);
}

async function ecrireDocument(nom, essai = 1) {
  const fiche = documents[nom];
  if (etat.mode === "attente" || !fiche.sale || fiche.enCours) return; // on y reviendra
  if (etat.mode === "local") {
    try {
      localStorage.setItem(`mon-pea-${nom}`, JSON.stringify(etat[nom]));
      annoncer(pourChanger() ? "" : "Gardé dans ce navigateur"); // le bouton « Envoyer 2 changements » dit déjà où on en est
    } catch {
      annoncer("Rien n'est gardé ici : copie tes réglages avant de fermer", true);
    }
    fiche.sale = false;
    return;
  }
  if (!fiche.lu) return; // jamais d'écriture avant d'avoir lu ce qui existe
  fiche.enCours = true;
  fiche.sale = false;
  try {
    await base.doc(fiche.chemin).set({ ...copie(etat[nom]), modifie_le: new Date().toISOString() });
    if (!Object.values(documents).some((f) => f.sale)) annoncer(direQuandCaCompte());
  } catch (erreur) {
    fiche.sale = true;
    if (erreur?.code === "unavailable" && essai < 3) {
      setTimeout(() => ecrireDocument(nom, essai + 1), 1500 * essai);
    } else {
      annoncer("Pas enregistré : la connexion a échoué. Tes choix restent affichés, réessaie dans un instant.", true);
    }
    fiche.enCours = false;
    return;
  }
  fiche.enCours = false;
  if (fiche.sale) ecrireDocument(nom);
}

// Les documents que la page n'édite pas en continu : versions précédentes, lecture en attente.
async function rangerAPart(chemin, contenu) {
  try {
    if (base) await base.doc(chemin).set({ ...copie(contenu), modifie_le: new Date().toISOString() });
    else localStorage.setItem(`mon-pea-${chemin}`, JSON.stringify(contenu));
  } catch { annoncer("La version précédente n'a pas pu être gardée.", true); }
}
async function oublier(chemin) {
  try { if (base) await effacerDocument(chemin); } catch { /* elle réapparaîtra au prochain chargement */ }
}

function recevoir(nom, instantane) {
  const fiche = documents[nom];
  if (instantane.metadata.fromCache && !instantane.exists) return;
  if (instantane.metadata.hasPendingWrites || fiche.enCours) return;
  if (fiche.lu && fiche.sale) return; // un changement local attend son tour : il gagne
  const premiereFois = !fiche.lu;
  fiche.existe = instantane.exists;
  if (instantane.exists) {
    const contenu = copie(instantane.data());
    delete contenu.modifie_le;
    if (nom === "portefeuille" && premiereFois && fiche.sale) {
      // La personne a déjà rempli son portefeuille avant la fin du chargement : on garde sa version.
    } else {
      etat[nom] = nom === "portefeuille" ? { ...PORTEFEUILLE_VIDE, ...contenu } : contenu;
    }
    if (nom === "reglages" && premiereFois) {
      for (const [id, valeur] of changementsAvantLecture) ecrire(id, valeur);
      choisirEditionDeLApercu();
    }
  }
  if (!instantane.metadata.fromCache) fiche.lu = true;
  if (premiereFois && nom === "reglages") {
    changementsAvantLecture = [];
    montrerFacon(FACON_PREFEREE[reponse("pea.mode_saisie")]);
  }
  if (fiche.lu && fiche.sale) ecrireDocument(nom);
  else if (documents.reglages.lu) annoncer(documents.reglages.existe || documents.portefeuille.existe ? "Tout est enregistré" : "Rien n'est encore enregistré");
  rafraichir();
  if (premiereFois && nom === "reglages" && ongletVoulu) ouvrir(ongletVoulu);
  suivreLeMail();
}

function passerEnLocal() {
  etat.mode = "local";
  for (const nom of Object.keys(documents)) {
    if (documents[nom].sale) { ecrireDocument(nom); continue; }
    try {
      const garde = localStorage.getItem(`mon-pea-${nom}`);
      if (garde) etat[nom] = nom === "portefeuille" ? { ...PORTEFEUILLE_VIDE, ...JSON.parse(garde) } : JSON.parse(garde);
    } catch { /* stockage indisponible : on garde les valeurs par défaut */ }
  }
  try { etat.versions = JSON.parse(localStorage.getItem("mon-pea-portefeuille/versions"))?.versions ?? []; } catch { /* idem */ }
  montrerFacon(FACON_PREFEREE[reponse("pea.mode_saisie")]);
  annoncer(pourChanger() ? "" : "Rien n'est envoyé");
  rafraichir();
  if (ongletVoulu) ouvrir(ongletVoulu);
  suivreLeMail();
}

async function relier() {
  if (typeof globalThis.claude?.use !== "function") { passerEnLocal(); return; }
  const lenteur = setTimeout(() => annoncer("La connexion est lente. Tes choix seront enregistrés dès qu'elle revient."), 10000);
  try { base = await globalThis.claude.use("db"); } catch { base = null; }
  if (!base) { clearTimeout(lenteur); passerEnLocal(); return; }
  etat.mode = "base";
  const panne = () => { clearTimeout(lenteur); annoncer("La base de cette page ne répond plus. Recharge la page pour continuer.", true); };
  for (const nom of Object.keys(documents)) {
    base.doc(documents[nom].chemin).onSnapshot((instantane) => { clearTimeout(lenteur); recevoir(nom, instantane); }, panne);
  }
  base.doc("portefeuille/versions").onSnapshot((instantane) => {
    const versions = instantane.exists ? copie(instantane.data()).versions : [];
    etat.versions = Array.isArray(versions) ? versions.filter((version) => Array.isArray(version?.lignes)) : [];
    dessinerVersions();
  }, () => {});
  base.doc("portefeuille/en_attente").onSnapshot((instantane) => {
    const attente = instantane.exists ? copie(instantane.data()) : null;
    etat.attente = Array.isArray(attente?.questions) && attente.questions.length && Array.isArray(attente.lecture?.lignes) ? attente : null;
    dessinerAvis();
  }, () => {});
  base.doc("systeme/etat").onSnapshot((instantane) => {
    etat.systeme = instantane.exists ? copie(instantane.data()) : {};
    dessinerEntete();
    dessinerLesBranchements();
    if (etat.systeme.version) jeterLesPaquetsInstalles();
  }, () => {});
  base.collection("versions").onSnapshot(({ docs }) => {
    etat.nouvelles = docs.map((d) => ({ id: d.id, ...copie(d.data()) })).filter((fiche) => /^v?\d+\.\d+\.\d+$/.test(fiche.version ?? ""));
    dessinerLaNouvelleVersion();
    if (etat.systeme.version) jeterLesPaquetsInstalles();
  }, () => {});
  base.doc("echeances/actuelles").onSnapshot((instantane) => {
    const evenements = instantane.exists ? copie(instantane.data()).evenements : [];
    etat.calendrier = Array.isArray(evenements) ? evenements : [];
    dessinerCalendrier();
  }, () => {});
  base.collection("journal").orderBy("date", "desc").limit(60).onSnapshot((resultat) => {
    etat.journal = resultat.docs.map((d) => copie(d.data())).filter((page) => /^\d{4}-\d{2}-\d{2}$/.test(page.date ?? ""));
    dessinerHistorique();
    dessinerEntete();
    dessinerLesBranchements();
  }, () => {});
}

// ------------------------------------------------------------------------- démarrage

$("liste-valeurs").append(...D.valeurs.map((valeur) => creer("option", { value: valeur.nom }, valeur.isin)));
dessinerFormulaire();
montrerFacon("fichier");
installerLaLecture();
for (const bouton of document.querySelectorAll("[data-geste]")) bouton.addEventListener("click", () => ouvrirLeGeste(bouton.dataset.geste));
addEventListener("pagehide", seTaire);
addEventListener("pagehide", () => { if (etat.mode === "local") for (const nom of Object.keys(documents)) ecrireDocument(nom); }); // sans attendre la minuterie
dessinerFaconCaptures();
preparerLInstallation();
rafraichir();

function demarrer(brouillon) {
  if (brouillon.onglet) ouvrir(brouillon.onglet); else ouvrir("reglages");
  for (const [id, valeur] of Object.entries(brouillon.champs ?? {})) if ($(id)) $(id).value = valeur;
  if (brouillon.lecture) ouvrirLaLecture(brouillon.lecture);
  lireLeDepart();
  lireLAdresse();
  window.addEventListener("hashchange", lireLAdresse);
  relier();
  relierLecteurIA();
  relierLesConnecteurs();
}
const BROUILLONS = ["collage", "saisie-nom", "saisie-quantite", "saisie-prix", "saisie-suivie"];
const rechargement = globalThis.claude?.hot;
rechargement?.snapshot?.(() => ({ onglet: ongletActif, lecture: etat.lecture?.fiche, champs: Object.fromEntries(BROUILLONS.map((id) => [id, $(id).value])) }));
if (rechargement?.ready) rechargement.ready(demarrer); else demarrer(rechargement?.data ?? {});
