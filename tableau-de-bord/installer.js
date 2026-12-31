// L'onglet « Installer ». Il n'existe que hors de Claude : sur la page d'essai du projet, ou quand la page est ouverte
// depuis un fichier. Rien ne part d'ici : un clic ouvre l'IA choisie avec la demande déjà écrite, et la personne l'envoie.
//
// La même page sert ensuite de réglages à ceux qui sont chez ChatGPT : « Modifier mes réglages », en bas de leur mail,
// l'ouvre avec leurs réglages actuels, et l'onglet devient « Appliquer ».

const VOIES = [
  { valeur: "claude", nom: "Claude", guide: "installation/avec-claude.md", acces: "à Gmail, à Google Drive et à Google Sheets",
    resume: "Chaque matin, il cherche l'actualité, l'explique et t'écrit. Il te fabrique aussi une page privée comme celle-ci, reliée à ta newsletter.",
    besoin: "Il te faut un abonnement payant, Gmail et Google Drive." },
  { valeur: "chatgpt", nom: "ChatGPT", guide: "installation/avec-chatgpt.md", acces: "à Gmail et à Google Drive",
    resume: "Le même travail chaque matin. Pour changer un réglage, tu reviens sur cette page et un bouton le lui envoie.",
    besoin: "Il te faut un abonnement Plus ou au-dessus, Gmail et Google Drive. Ce chemin est récent : une première personne l'a suivi le 31 décembre 2026.",
    avant: "Si ChatGPT montre deux onglets, Chat et Work, choisis Work avant d'envoyer." },
];
const NOM_DE_LA_COPIE = "ma-newsletter";
const LIEN_MAX = 8000; // au-delà, un site peut refuser l'adresse : on passe par un collage
const SANS_OBJET = ["envoi.mode", "pea.mode_saisie"]; // les mêmes que dans moteur/adresses.py
const COLLER = "Ctrl V, ou Cmd V sur un Mac";
const depart = {
  voie: "", copie: "", publique: false,
  installes: null, // les réglages au moment où la personne est venue de son mail, pour n'envoyer que ses changements
  avec: "", // l'IA chez qui sa newsletter est installée
  portefeuille: "", // celui d'alors, pour savoir s'il a changé
};

const sansIA = () => etat.mode === "local" && depart.voie === "github";
const pourChanger = () => etat.mode === "local" && depart.installes !== null;

const garderIci = (nom, valeur) => { try { localStorage.setItem(`mon-pea-${nom}`, valeur); } catch { /* rien n'est gardé ici */ } };
const oublierIci = (nom) => { try { localStorage.removeItem(`mon-pea-${nom}`); } catch { /* il n'y avait rien */ } };
function lireLeDepart() {
  try {
    const voie = localStorage.getItem("mon-pea-voie");
    if (voie === "github" || VOIES.some((v) => v.valeur === voie)) depart.voie = voie;
    depart.copie = adresseDeLaCopie(localStorage.getItem("mon-pea-copie-github") ?? "");
    const garde = JSON.parse(localStorage.getItem("mon-pea-installes"));
    if (garde?.installes) Object.assign(depart, { installes: garde.installes, avec: garde.avec ?? "", portefeuille: garde.portefeuille ?? "" });
  } catch { /* rien n'est gardé ici */ }
}

// Une seule fois, au démarrage. Les liens restent les mêmes ensuite : un lien remplacé pendant un clic ne s'ouvre pas.
function preparerLInstallation() {
  $("voies").append(...VOIES.map((voie) => creer("article", { class: "voie", id: `voie-${voie.valeur}` },
    creer("h3", {}, voie.nom), creer("p", {}, voie.resume), creer("p", { class: "aide" }, voie.besoin),
    creer("a", { class: "bouton", id: `installer-${voie.valeur}`, target: "_blank", rel: "noopener", onclick: (e) => ouvrirLIA(e, voie) }, `Installer avec ${voie.nom}`),
    creer("p", { class: "aide", id: `avant-${voie.valeur}` }),
    creer("div", { class: "suite", id: `suite-${voie.valeur}`, role: "status", hidden: true }))),
  creer("article", { class: "voie" },
    creer("h3", {}, "Sans IA, avec GitHub"), creer("p", {}, "Un programme rassemble tes cours, les titres de la presse et une mini-leçon toute prête, sans rien expliquer."),
    creer("p", { class: "aide" }, "C'est gratuit. Il te faut un compte GitHub et dix minutes."),
    creer("button", { type: "button", class: "secondaire", id: "avec-github", "aria-controls": "voie-github", onclick: choisirGithub }, "Voir les étapes")));
  $("envoyer-changements").addEventListener("click", envoyerLesChangements);
  $("copier-changements").addEventListener("click", (e) => copier(demandeDeChangement(), e.target));
  $("changements-notes").addEventListener("click", () => { noterLesInstalles(); $("retour-changements").textContent = ""; rafraichir(); ouvrir("reglages"); });
  $("nouvelle-installation").addEventListener("click", () => { quitterLesChangements(); rafraichir(); ouvrir("installer"); });
  $("a-envoyer").addEventListener("click", () => { ouvrir("installer"); window.scrollTo({ top: 0 }); });

  $("creer-la-copie").href = `https://github.com/new?${new URLSearchParams({ template_owner: D.depot.split("/")[3], template_name: D.depot.split("/")[4], name: NOM_DE_LA_COPIE, visibility: "private" })}`;
  for (const lien of $("voie-github").querySelectorAll("[data-projet]")) lien.href = D.depot + lien.dataset.projet;
  $("copie-github").addEventListener("change", noterLaCopie);
  $("adresse-github").addEventListener("change", noterLAdresse);
  $("voie-github").addEventListener("click", copierPuisOuvrir);
  $("vers-le-portefeuille").addEventListener("click", () => { ouvrir("portefeuille"); window.scrollTo({ top: 0 }); });
  $("copier-lignes-cours").addEventListener("click", (e) => copier(lignesPourLaFeuille(), e.target));
}

function choisirVoie(voie) {
  depart.voie = voie;
  garderIci("voie", voie);
}
function choisirGithub() {
  choisirVoie(depart.voie === "github" ? "" : "github");
  rafraichir();
}

function dessinerLInstallation() {
  const local = etat.mode === "local";
  $("onglet-installer").hidden = !local;
  $("onglet-historique").hidden = local;
  $("a-envoyer").hidden = true;
  if (!local) return;
  $("installer").querySelector(".deux").append($("mes-donnees")); // « Tes données » suit l'onglet qui existe
  $("onglet-installer").textContent = pourChanger() ? "Appliquer" : "Installer";
  $("premiere-installation").hidden = pourChanger();
  $("changements").hidden = !pourChanger();
  if (pourChanger()) { dessinerLesChangements(); return; }
  dessinerCeQuiPart();
  for (const voie of VOIES) dessinerLaVoie(voie);
  $("voie-github").hidden = depart.voie !== "github";
  $("avec-github").textContent = depart.voie === "github" ? "Cacher les étapes" : "Voir les étapes";
  $("avec-github").setAttribute("aria-expanded", String(depart.voie === "github"));
  if (depart.voie === "github") dessinerLaVoieGithub();
}

// ------------------------------------------------------------------ avec Claude ou ChatGPT

const enNombre = (nombre, mot) => `${nombre} ${mot}${nombre > 1 ? "s" : ""}`;
const estChangee = (q) => !SANS_OBJET.includes(q.id) && concerne(q) && !pareil(reponse(q.id), q.defaut);
// Ce qui parle de la personne ne voyage pas dans l'adresse d'une page, qui reste dans l'historique du navigateur : c'est copié.
const aDuPersonnel = () => portefeuilleReel() || QUESTIONS.some((q) => q.prive && estChangee(q));

function reglagesChoisis() {
  const choisis = {};
  for (const q of QUESTIONS) {
    if (!estChangee(q)) continue;
    const [groupe, nom] = q.id.split(".");
    (choisis[groupe] ??= {})[nom] = reponse(q.id);
  }
  return choisis;
}

// Toute la demande, en un seul message. Ce qui manque y est dit : l'IA sait quoi demander, et rien d'autre.
function demandeDInstallation(voie) {
  const documentsAGarder = { reglages: reglagesChoisis() };
  if (portefeuilleReel()) documentsAGarder.portefeuille = etat.portefeuille;
  const phrases = [
    `Installe pour moi la newsletter « Mon PEA au quotidien » : ${D.depot}`,
    `Lis AGENTS.md, puis ${voie.guide}, et suis-les dans l'ordre. Commence par vérifier que tu as accès ${voie.acces}. S'il manque quelque chose, dis-moi comment le relier et attends.`,
    "Mes réglages sont déjà choisis, les voici. Ne me les redemande pas.",
    JSON.stringify({ sauvegarde_du: maintenantAParis().jour, documents: documentsAGarder }),
  ];
  if (reponse("pea.a_un_pea") === null) phrases.push("Je n'ai pas dit si j'ai un PEA : demande-le-moi.");
  else if (aUnPea() && !portefeuilleReel()) phrases.push("J'ai un PEA, mais je ne t'ai pas encore donné mes lignes : demande-les-moi.");
  return phrases.join("\n");
}

// L'adresse à ouvrir, et ce qu'il faut coller une fois là-bas (rien, le plus souvent).
function versLIA(nom, demande, personnel) {
  const adresse = (texte) => D.assistants[nom].adresse + encodeURIComponent(texte);
  if (!personnel && adresse(demande).length <= LIEN_MAX) return { href: adresse(demande), aColler: false };
  return { href: adresse(`Voici ma demande pour « Mon PEA au quotidien », à coller juste en dessous (${COLLER}) :\n`), aColler: true };
}

function dessinerCeQuiPart() {
  const changees = QUESTIONS.filter(estChangee).length;
  const morceaux = [];
  if (changees) morceaux.push(`tes ${changees > 1 ? `${changees} réglages choisis` : "réglages"}`);
  if (portefeuilleReel()) morceaux.push(`ton portefeuille (${enNombre(etat.portefeuille.lignes.length, "ligne")})`);
  remplir($("ce-qui-part"), morceaux.length ? `Ta demande emporte ${morceaux.join(" et ")}. Le reste garde les valeurs proposées.` : "Tu n'as rien changé : ta newsletter prendra les réglages proposés.");
  const aFaire = (texte, bouton, action) => remplir($("ce-qui-manque"), texte, " ", creer("button", { type: "button", class: "lien", onclick: action }, bouton));
  $("ce-qui-manque").hidden = false;
  if (reponse("pea.a_un_pea") === null) aFaire("Tu n'as pas encore dit si tu as un PEA.", "Répondre", () => { ouvrir("reglages"); window.scrollTo({ top: 0 }); });
  else if (aUnPea() && !portefeuilleReel()) aFaire("Ton portefeuille est vide : ton IA te le demandera. Tu peux aussi le remplir avant.", "Le remplir", () => { ouvrir("portefeuille"); window.scrollTo({ top: 0 }); });
  else $("ce-qui-manque").hidden = true;
}

function dessinerLaVoie(voie) {
  const { href, aColler } = versLIA(voie.valeur, demandeDInstallation(voie), aDuPersonnel());
  $(`installer-${voie.valeur}`).href = href;
  $(`avant-${voie.valeur}`).textContent = [
    aColler ? `Le clic copie ta demande entière : colle-la dans ${voie.nom} (${COLLER}), puis envoie.` : `${voie.nom} s'ouvre avec ta demande déjà écrite. Il ne reste qu'à l'envoyer.`,
    voie.avant ?? "",
  ].join(" ").trim();
}

// Le clic ouvre l'onglet, on copie juste avant. Même quand tout est dans le lien : si la zone reste vide, il suffit de coller.
function ouvrirLIA(e, voie) {
  const demande = demandeDInstallation(voie);
  const { href, aColler } = versLIA(voie.valeur, demande, aDuPersonnel());
  const copiee = copierSurLeChamp(demande);
  choisirVoie(voie.valeur);
  setTimeout(rafraichir); // une fois l'onglet ouvert
  const suite = $(`suite-${voie.valeur}`);
  suite.hidden = false;
  if (aColler && !copiee) {
    e.preventDefault();
    donnerLeTexte(suite, demande, href, voie.nom);
    return;
  }
  remplir(suite,
    creer("p", { class: "conclusion" }, aColler ? `C'est copié. Dans ${voie.nom}, colle (${COLLER}) et envoie.` : `Envoie la demande dans ${voie.nom}.${copiee ? " La zone de message est vide ? Colle : elle est aussi copiée." : ""}`),
    creer("p", {}, "Voici ce qui se passe ensuite :"),
    creer("ol", {},
      creer("li", {}, `${voie.nom} vérifie qu'il a accès ${voie.acces}. S'il en manque un, il te dit où cliquer. Prends chaque fois le même compte Google.`),
      creer("li", {}, "Il crée ta feuille de cours dans ton Google Drive, puis t'envoie un mail de test."),
      creer("li", {}, "Le mail te plaît ? Dis oui, et il programme la suite. Rien n'est programmé avant.")),
    voie.valeur === "chatgpt" ? creer("details", {}, creer("summary", {}, "Ça bloque ?"), creer("ul", {},
      creer("li", {}, "« Je ne peux pas lancer de commande » : choisis l'onglet Work. S'il n'y a qu'un onglet, clique sur le nom du modèle et prends « Medium » ou plus. Puis colle de nouveau ta demande."),
      creer("li", {}, "Il ne trouve pas Google Drive : onglet Plugins, Google Drive, le bouton « + ». OneDrive ne le remplace pas."),
      creer("li", {}, "Il n'arrive pas à télécharger le programme : ", lienExterne(`${D.depot}/archive/refs/heads/main.zip`, "télécharge ce fichier"), " et joins-le à la conversation."))) : null);
}

function donnerLeTexte(zone, texte, href, nom) {
  const champ = creer("textarea", { rows: 6, "aria-label": "Texte à copier", spellcheck: "false" });
  champ.value = texte;
  remplir(zone, creer("p", {}, "La copie automatique ne marche pas ici. Copie ce texte, puis ouvre ", lienExterne(href, nom), " et colle-le."), champ);
  champ.select();
}

// ------------------------------------------------- changer les réglages d'une newsletter déjà installée

// « Modifier mes réglages », dans un mail : la fin de l'adresse contient les réglages actuels, sans rien de personnel.
function ouvrirLesReglagesDuMail(code) {
  let lus = null;
  try {
    const octets = Uint8Array.from(atob(code.replaceAll("-", "+").replaceAll("_", "/")), (lettre) => lettre.charCodeAt(0));
    lus = JSON.parse(new TextDecoder().decode(octets));
  } catch { /* un lien coupé ou abîmé */ }
  try { history.replaceState(null, "", location.pathname + location.search); } catch { /* l'adresse garde les réglages, sans gêner */ }
  if (typeof lus?.reglages !== "object" || lus.reglages === null) {
    etat.avis = { texte: "Ce lien est coupé : il ne contient plus tes réglages. Rouvre-le depuis ta dernière newsletter.", boutons: [["D'accord", () => { etat.avis = null; dessinerAvis(); }, true]] };
    dessinerAvis();
    return;
  }
  for (const q of QUESTIONS) {
    if (q.prive) continue; // jamais dans un lien : ni pour l'écrire, ni pour le croire
    const valeur = lus.reglages[q.id];
    ecrire(q.id, valeur !== undefined && reponseValable(q, valeur) ? copie(valeur) : copie(q.defaut));
  }
  etat.annulations = [];
  depart.avec = lus.avec === "chatgpt" ? "chatgpt" : ""; // chez Claude, la personne a sa propre page
  if (depart.voie === "github") choisirVoie("");
  garderIci("reglages", JSON.stringify(etat.reglages)); // tout de suite : la page compare ensuite à ces réglages-là
  noterLesInstalles();
  choisirEditionDeLApercu();
  enregistrer("reglages");
  rafraichir();
  ouvrir("reglages");
}

function noterLesInstalles() {
  depart.installes = copie(reglagesComplets());
  depart.portefeuille = JSON.stringify(etat.portefeuille);
  garderIci("installes", JSON.stringify({ installes: depart.installes, avec: depart.avec, portefeuille: depart.portefeuille }));
}
function quitterLesChangements() {
  Object.assign(depart, { installes: null, avec: "", portefeuille: "" });
  oublierIci("installes");
}

const questionsChangees = () => QUESTIONS.filter((q) => !SANS_OBJET.includes(q.id) && !pareil(reponse(q.id), lire(q.id, depart.installes) ?? q.defaut));
const portefeuilleChange = () => portefeuilleReel() && JSON.stringify(etat.portefeuille) !== depart.portefeuille;

function demandeDeChangement() {
  const changements = Object.fromEntries(questionsChangees().map((q) => [q.id, reponse(q.id)]));
  const guide = depart.avec ? `« Changer quelque chose » de ${D.depot}/blob/main/installation/avec-chatgpt.md` : `« Plus tard » de ${D.depot}/blob/main/AGENTS.md`;
  const phrases = ["Change ma newsletter « Mon PEA au quotidien », déjà installée ici.", `Suis la partie ${guide}, puis dis-moi en deux phrases ce qui a changé.`];
  if (Object.keys(changements).length) phrases.push(JSON.stringify({ changements }));
  if (portefeuilleChange()) phrases.push(JSON.stringify({ sauvegarde_du: maintenantAParis().jour, documents: { portefeuille: etat.portefeuille } }));
  return phrases.join("\n");
}

// Une réponse, telle qu'un humain la lit.
function direLaReponse(q, valeur) {
  const libelle = (v) => q.choix?.find((choix) => choix.valeur === v)?.libelle;
  if (typeof valeur === "boolean") return valeur ? "oui" : "non";
  if (Array.isArray(valeur)) return valeur.map((v) => libelle(v) ?? v?.nom ?? v).join(", ") || "rien";
  if (valeur === null || valeur === "") return "vide";
  if (q.type === "heure") return heureLisible(valeur);
  if (q.type === "date") return dateCourte(valeur);
  return libelle(valeur) ?? (typeof valeur === "number" ? `${nombreFr(valeur, valeur % 1 ? 2 : 0)}${q.unite ? ` ${q.unite}` : ""}` : valeur);
}

function dessinerLesChangements() {
  const changees = questionsChangees();
  const nombre = changees.length + (portefeuilleChange() ? 1 : 0);
  const nom = D.assistants[depart.avec]?.nom ?? "ton IA";
  $("a-envoyer").hidden = !nombre || ongletActif === "installer";
  $("a-envoyer").textContent = `Envoyer ${enNombre(nombre, "changement")}`;
  $("resume-changements").textContent = nombre
    ? `Ta newsletter ne les connaît pas encore. Un clic les envoie à ${nom}, qui les applique au prochain mail.`
    : "Rien n'a changé pour l'instant. Change ce que tu veux dans l'onglet Réglages, puis reviens ici.";
  remplir($("liste-changements"), changees.map((q) => creer("li", {}, creer("span", {}, q.question), creer("b", {}, direLaReponse(q, reponse(q.id))))),
    portefeuilleChange() ? creer("li", {}, creer("span", {}, "Ton portefeuille"), creer("b", {}, enNombre(etat.portefeuille.lignes.length, "ligne"))) : null);
  $("boutons-changements").hidden = !nombre;
  const lien = $("envoyer-changements");
  lien.hidden = !depart.avec;
  $("copier-changements").hidden = Boolean(depart.avec);
  if (!nombre) return;
  if (!depart.avec) { $("avant-changements").textContent = "Colle ensuite le message dans la conversation où ta newsletter a été installée."; return; }
  const { href, aColler } = versLIA(depart.avec, demandeDeChangement(), portefeuilleChange() || changees.some((q) => q.prive));
  lien.href = href;
  lien.textContent = `Envoyer à ${nom}`;
  $("avant-changements").textContent = aColler ? `Le clic copie le message : colle-le dans ${nom} (${COLLER}), puis envoie.` : `${nom} s'ouvre avec le message déjà écrit. Il ne reste qu'à l'envoyer.`;
}

function envoyerLesChangements(e) {
  const demande = demandeDeChangement();
  const { nom } = D.assistants[depart.avec];
  const { href, aColler } = versLIA(depart.avec, demande, portefeuilleChange() || questionsChangees().some((q) => q.prive));
  const copiee = copierSurLeChamp(demande);
  $("changements-notes").hidden = false;
  if (aColler && !copiee) {
    e.preventDefault();
    donnerLeTexte($("retour-changements"), demande, href, nom);
  } else $("retour-changements").textContent = `${aColler ? `C'est copié : colle dans ${nom} et envoie.` : `Envoie le message dans ${nom}. S'il n'y est pas, colle-le : il est aussi copié.`} Quand il te répond que c'est noté, clique ici.`;
}

// ---------------------------------------------------------------------- sans IA, avec GitHub

// « camille », « camille/ma-newsletter » ou une adresse complète : l'adresse de la copie, ou un texte vide.
function adresseDeLaCopie(texte) {
  const propre = texte.trim().replace(/^(https?:\/\/)?(www\.)?github\.com\//i, "").replace(/^@/, "");
  const [, compte, nom] = /^([a-z\d][a-z\d-]{0,38})(?:\/([\w.-]+))?(?:[/?#].*)?$/i.exec(propre) ?? [];
  return compte ? `https://github.com/${compte}/${(nom ?? NOM_DE_LA_COPIE).replace(/\.git$/, "")}` : "";
}

// Une copie publique montrerait le portefeuille à tout le monde. GitHub ne répond « public » que si elle l'est.
async function verifierLaCopie() {
  const { copie: demandee } = depart;
  if (!demandee) return;
  try {
    const reponseDeGithub = await fetch(demandee.replace("https://github.com/", "https://api.github.com/repos/"));
    if (!reponseDeGithub.ok || depart.copie !== demandee) return; // privée, pas encore créée, ou l'adresse a changé entre-temps
    depart.publique = (await reponseDeGithub.json()).private === false;
    dessinerLInstallation();
  } catch { /* GitHub ne répond pas : le programme vérifiera de son côté avant d'envoyer quoi que ce soit */ }
}

function noterLaCopie() {
  const texte = $("copie-github").value;
  depart.copie = adresseDeLaCopie(texte);
  depart.illisible = Boolean(texte.trim()) && !depart.copie;
  depart.publique = false;
  garderIci("copie-github", depart.copie);
  if (depart.copie) $("copie-github").value = depart.copie;
  $("retour-github").textContent = "";
  dessinerLInstallation();
  verifierLaCopie();
}
function noterLAdresse() {
  const [valeur, probleme] = verifierChamp(question("envoi.adresse"), $("adresse-github").value);
  $("erreur-adresse-github").textContent = probleme;
  $("retour-github").textContent = "";
  if (!probleme) changer("envoi.adresse", valeur);
}

// Sans IA, c'est GitHub qui surveille les cours : ni script Google, ni passage d'une IA.
function reglagesPourGithub() {
  const complets = reglagesComplets();
  complets.alertes.moteur = "github";
  return complets;
}

const dansLaCopie = (chemin) => (depart.copie && !depart.publique ? depart.copie + chemin : null);
const lienExterne = (href, texte) => creer("a", { href, target: "_blank", rel: "noopener" }, texte);
const aCopier = (texte) => creer("span", { class: "a-copier" }, creer("code", {}, texte), creer("button", { type: "button", class: "lien", "aria-label": `Copier ${texte}`, onclick: (e) => copier(texte, e.target) }, "Copier"));

function dessinerLaVoieGithub() {
  const { copie, publique, illisible } = depart;
  if (document.activeElement !== $("copie-github") && !illisible) $("copie-github").value = copie;
  if (document.activeElement !== $("adresse-github")) $("adresse-github").value = reponse("envoi.adresse");
  const etatDeLaCopie = $("etat-de-la-copie");
  etatDeLaCopie.classList.toggle("erreur", publique || Boolean(illisible));
  if (publique) {
    remplir(etatDeLaCopie, "Cette copie est publique : tout le monde verrait ton portefeuille. Avant d'aller plus loin, passe-la en privé dans ",
      lienExterne(`${copie}/settings`, "ses réglages"), ", tout en bas, « Change visibility ». Puis redonne son adresse ici.");
  } else if (illisible) remplir(etatDeLaCopie, "Je ne reconnais pas cette adresse. Écris seulement ton nom d'utilisateur GitHub.");
  else remplir(etatDeLaCopie, copie ? "C'est noté : les boutons suivants ouvrent les bons écrans de ta copie." : "Les boutons suivants s'activent dès que c'est rempli.");

  // Chaque lien vers la copie porte la fin de son adresse. Sans copie, ou si elle est publique, il est coupé.
  for (const lien of $("voie-github").querySelectorAll("[data-github]")) {
    const href = dansLaCopie(lien.dataset.github);
    if (href) lien.href = href; else lien.removeAttribute("href");
    lien.setAttribute("aria-disabled", String(!href));
  }
  const rempli = portefeuilleReel();
  $("portefeuille-rempli").hidden = !rempli;
  $("portefeuille-vide").hidden = rempli;
  remplirEnGardantLaPlace($("cle-d-envoi"), cleDEnvoi(reponse("envoi.mode")));
}

// Les étapes pour obtenir de quoi envoyer un mail, selon le moyen choisi.
function cleDEnvoi(mode) {
  const adresse = reponse("envoi.adresse");
  const etape = (...morceaux) => creer("li", {}, ...morceaux);
  const versSecrets = () => { const href = dansLaCopie("/settings/secrets/actions/new"); return href ? lienExterne(href, "ajoute un secret") : "ajoute un secret (Settings, Secrets and variables, Actions, New repository secret)"; };
  const secret = (nom, valeur) => etape("Dans ta copie, ", versSecrets(), ". Dans « Name », mets ", aCopier(nom), `. Dans « Secret », colle ${valeur}.`);
  const guides = {
    mail_perso: [[
      etape("Sur ton ", lienExterne("https://myaccount.google.com/security", "compte Google"), ", active la validation en deux étapes si ce n'est pas déjà fait."),
      etape("Crée un ", lienExterne("https://myaccount.google.com/apppasswords", "mot de passe d'application"), " nommé ", aCopier("Mon PEA au quotidien"), ". Google affiche seize lettres : copie-les."),
      secret("MAIL_MOT_DE_PASSE", "les seize lettres")],
      "Yahoo et iCloud donnent aussi un mot de passe d'application, dans leurs réglages de sécurité. Tu peux le supprimer quand tu veux, sans toucher au tien."],
    resend: [[
      etape("Crée un compte sur ", lienExterne("https://resend.com/signup", "resend.com"), ` avec l'adresse où tu veux lire la newsletter${adresse ? ` (${adresse})` : ""}. Sans nom de domaine, Resend n'écrit qu'à cette adresse.`),
      etape("Dans ", lienExterne("https://resend.com/api-keys", "API Keys"), ", crée une clé avec la permission « Sending access ». Copie-la : elle ne s'affiche qu'une fois."),
      secret("RESEND_CLE", "la clé")],
      "Tu as un nom de domaine vérifié chez Resend ? Ajoute un secret RESEND_EXPEDITEUR avec l'adresse d'expédition, et tu pourras écrire à n'importe laquelle de tes adresses."],
    brevo: [[
      etape("Crée un compte sur ", lienExterne("https://www.brevo.com/fr/", "brevo.com"), "."),
      etape("Valide ton ", lienExterne("https://app.brevo.com/senders/list", "expéditeur"), ", de préférence une adresse à ton nom de domaine."),
      etape("Crée une ", lienExterne("https://app.brevo.com/settings/keys/api", "clé API"), " et copie-la."),
      secret("BREVO_CLE", "la clé"), secret("BREVO_EXPEDITEUR", "l'adresse validée")],
      "Avec une adresse gratuite comme expéditeur (Gmail, Yahoo, Outlook), les mails risquent de finir dans les spams."],
  };
  const [etapes, note] = guides[mode];
  const domaine = adresse.split("@")[1]?.toLowerCase() ?? "";
  let conseil = "";
  if (mode === "mail_perso" && /^(outlook|hotmail|live|msn)\./.test(domaine)) conseil = "Outlook et Hotmail ne donnent plus de mot de passe d'application. Choisis Resend juste au-dessus.";
  else if (mode === "mail_perso" && domaine && !/^(gmail|googlemail|yahoo|icloud|me)\./.test(domaine)) conseil = "Le programme connaît Gmail, Yahoo et iCloud. Pour une autre messagerie, le plus simple est Resend, juste au-dessus.";
  return creer("div", { class: "mode-emploi" }, conseil ? creer("p", { class: "conclusion", role: "status" }, conseil) : null, creer("ol", {}, etapes), creer("p", { class: "aide" }, note),
    creer("p", { class: "aide" }, "Cette clé va dans les secrets de GitHub, jamais ici ni dans une conversation."));
}

// Copier avant que le nouvel onglet ne prenne la main : la copie moderne échoue si la page n'est plus devant.
function copierSurLeChamp(texte) {
  const zone = creer("textarea", { style: "position:fixed;top:0;left:0;opacity:0", "aria-hidden": "true", tabindex: "-1" });
  zone.value = texte;
  document.body.append(zone);
  zone.select();
  let copiee = false;
  try { copiee = document.execCommand("copy"); } catch { /* on proposera le texte à copier à la main */ }
  zone.remove();
  return copiee;
}

const A_RANGER = {
  reglages: { nom: "Tes réglages sont copiés", texte: () => JSON.stringify(reglagesPourGithub(), null, 2) },
  portefeuille: { nom: "Ton portefeuille est copié", texte: () => JSON.stringify(etat.portefeuille, null, 2) },
};
function ceQuiManqueAvantDeRanger() {
  if (reponse("pea.a_un_pea") === null) return "Réponds d'abord à la première question des réglages : as-tu un PEA ?";
  if (!reponse("envoi.adresse")) return "Écris d'abord ton adresse mail, à l'étape 2.";
  return "";
}

// Les boutons « Copier … et ouvrir GitHub » sont de vrais liens : le navigateur ouvre l'onglet, on copie juste avant.
function copierPuisOuvrir(e) {
  const lien = e.target.closest("[data-ranger]");
  if (!lien) return;
  const retour = $("retour-github");
  lien.closest("li").append(retour);
  if (!lien.href) {
    e.preventDefault();
    retour.textContent = depart.publique ? "Passe d'abord ta copie en privé." : "Donne d'abord ton nom d'utilisateur GitHub, à l'étape 1.";
    return;
  }
  const manque = ceQuiManqueAvantDeRanger();
  const { nom, texte } = A_RANGER[lien.dataset.ranger];
  if (manque) {
    e.preventDefault();
    retour.textContent = manque;
  } else if (copierSurLeChamp(texte())) {
    const remplacer = lien.dataset.github.startsWith("/edit/") ? "efface tout ce qui est écrit, puis colle" : "colle dans la grande case";
    retour.textContent = `${nom}. Dans l'onglet qui vient de s'ouvrir, ${remplacer} (Ctrl V, ou Cmd V sur un Mac), puis clique deux fois sur « Commit changes ».`;
  } else {
    e.preventDefault();
    const zone = creer("textarea", { rows: 6, "aria-label": "Texte à copier", spellcheck: "false" });
    zone.value = texte();
    remplir(retour, "La copie automatique ne marche pas ici. Copie ce texte, puis ouvre ", lienExterne(lien.href, "cette page de GitHub"), " et colle-le.", zone);
    zone.select();
  }
}

if (typeof module !== "undefined") {
  module.exports = { adresseDeLaCopie };
}
