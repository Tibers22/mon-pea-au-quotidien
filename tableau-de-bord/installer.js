// L'onglet « Installer ». Il n'existe que hors de Claude : sur la page d'essai du projet, ou quand la page est ouverte
// depuis un fichier. Rien ne part d'ici : la personne choisit qui écrira sa newsletter, et la page prépare la suite.

const VOIES = [
  { valeur: "claude", libelle: "Claude", resume: "Chaque matin, il cherche l'actualité, l'explique et t'écrit. Il te faut un abonnement payant et une adresse Gmail." },
  { valeur: "chatgpt", libelle: "ChatGPT", resume: "Le même travail, avec un abonnement Plus ou au-dessus et une adresse Gmail. Personne ne l'a encore essayé de bout en bout." },
  { valeur: "github", libelle: "Personne : sans IA, avec GitHub", resume: "Un programme rassemble tes cours, les titres de la presse et une mini-leçon toute prête, sans rien expliquer. C'est gratuit." },
];
const NOM_DE_LA_COPIE = "ma-newsletter";
const depart = { voie: "", copie: "", publique: false };

const sansIA = () => etat.mode === "local" && depart.voie === "github";

const garderIci = (nom, valeur) => { try { localStorage.setItem(`mon-pea-${nom}`, valeur); } catch { /* rien n'est gardé ici */ } };
function lireLeDepart() {
  try {
    const voie = localStorage.getItem("mon-pea-voie");
    if (VOIES.some((v) => v.valeur === voie)) depart.voie = voie;
    depart.copie = adresseDeLaCopie(localStorage.getItem("mon-pea-copie-github") ?? "");
  } catch { /* rien n'est gardé ici */ }
}

// Une seule fois, au démarrage.
function preparerLInstallation() {
  $("voies").append(creer("div", { class: "options", role: "radiogroup", "aria-label": "Qui écrit ta newsletter ?" }, VOIES.map((voie) => creer("label", { class: "option" },
    creer("input", { type: "radio", name: "voie", id: `avec-${voie.valeur}`, onchange: () => { depart.voie = voie.valeur; garderIci("voie", voie.valeur); rafraichir(); } }),
    creer("span", { class: "rond" }), creer("b", {}, voie.libelle), creer("span", { class: "corps" }, creer("span", { class: "resume" }, voie.resume))))));
  $("creer-la-copie").href = `https://github.com/new?${new URLSearchParams({ template_owner: D.depot.split("/")[3], template_name: D.depot.split("/")[4], name: NOM_DE_LA_COPIE, visibility: "private" })}`;
  for (const lien of $("voie-github").querySelectorAll("[data-projet]")) lien.href = D.depot + lien.dataset.projet;
  $("copie-github").addEventListener("change", noterLaCopie);
  $("adresse-github").addEventListener("change", noterLAdresse);
  $("voie-github").addEventListener("click", copierPuisOuvrir);
  $("vers-le-portefeuille").addEventListener("click", () => { ouvrir("portefeuille"); window.scrollTo({ top: 0 }); });
  $("copier-lignes-cours").addEventListener("click", (e) => copier(lignesPourLaFeuille(), e.target));
}

function dessinerLInstallation() {
  const local = etat.mode === "local";
  $("onglet-installer").hidden = !local;
  $("onglet-historique").hidden = local;
  if (!local) return;
  $("installer").querySelector(".deux").append($("mes-donnees")); // « Tes données » suit l'onglet qui existe
  for (const { valeur } of VOIES) $(`avec-${valeur}`).checked = depart.voie === valeur;
  $("voie-ia").hidden = !["claude", "chatgpt"].includes(depart.voie);
  $("voie-github").hidden = depart.voie !== "github";
  if (!$("voie-ia").hidden) dessinerLaVoieIA();
  if (!$("voie-github").hidden) dessinerLaVoieGithub();
}

// ------------------------------------------------------------------ avec Claude ou ChatGPT

// Les réglages choisis, sans rien qui parle de la personne : ils voyagent dans l'adresse d'une page.
function reglagesAPartager() {
  const partages = {};
  for (const q of QUESTIONS) {
    if (q.prive || q.id === "envoi.mode" || q.id === "pea.mode_saisie" || !concerne(q) || pareil(reponse(q.id), q.defaut)) continue;
    const [groupe, nom] = q.id.split(".");
    (partages[groupe] ??= {})[nom] = reponse(q.id);
  }
  return partages;
}
function demandeDInstallation() {
  const phrase = `Installe ce projet pour moi : ${D.depot}. Suis le fichier AGENTS.md du dépôt.`;
  const choisis = reglagesAPartager();
  return Object.keys(choisis).length ? `${phrase} J'ai déjà choisi ces réglages sur la page d'essai, garde-les : ${JSON.stringify(choisis)}` : phrase;
}

// Ce qui n'est pas dans le lien : la personne le colle elle-même dans la conversation, si elle veut.
const aDesReponsesPrivees = () => QUESTIONS.some((q) => q.prive && concerne(q) && !pareil(reponse(q.id), q.defaut));
function resteADonner() {
  const documentsAGarder = { reglages: reglagesComplets() };
  if (portefeuilleReel()) documentsAGarder.portefeuille = etat.portefeuille;
  const sauvegarde = { version: D.version, sauvegarde_du: maintenantAParis().jour, documents: documentsAGarder };
  return `Voici tous mes réglages${portefeuilleReel() ? " et mon portefeuille" : ""}, copiés depuis la page d'essai de Mon PEA au quotidien :\n${JSON.stringify(sauvegarde)}`;
}

function dessinerLaVoieIA() {
  const claude = depart.voie === "claude";
  const nom = claude ? "Claude" : "ChatGPT";
  const demande = demandeDInstallation();
  const adresse = `${claude ? "https://claude.ai/new" : "https://chatgpt.com/"}?q=${encodeURIComponent(demande)}`;
  const quoi = [portefeuilleReel() ? "ton portefeuille" : "", aDesReponsesPrivees() ? "tes réponses personnelles" : ""].filter(Boolean).join(" et ");
  remplirEnGardantLaPlace($("voie-ia"),
    creer("ol", { class: "etapes" },
      creer("li", {}, creer("h3", {}, `Ouvre ${nom}`),
        creer("p", {}, "La demande est déjà écrite, avec les réglages que tu viens de choisir."),
        claude ? null : creer("p", {}, "Si tu vois deux onglets, Chat et Work, prends Work et colles-y la demande. Sinon, clique sur le nom du modèle et choisis « Medium » ou plus. Sans ça, ChatGPT ne peut pas installer de programme."),
        creer("div", { class: "boutons" }, creer("a", { class: "bouton", id: "ouvrir-l-ia", href: adresse, target: "_blank", rel: "noopener" }, `Ouvrir ${nom}`),
          creer("button", { type: "button", class: "secondaire", onclick: (e) => copier(demande, e.target) }, "Copier la demande"))),
      creer("li", {}, creer("h3", {}, "Envoie-la et réponds"),
        creer("p", {}, `${nom} te demande ce qui manque : ton adresse, ton PEA si tu en as un, et l'accès à Gmail.`),
        quoi ? creer("p", { class: "aide" }, `Par prudence, ${quoi} ne ${quoi.includes(" et ") || quoi.startsWith("tes") ? "sont" : "est"} pas dans le lien. Tu peux copier le tout ici et le coller dans la conversation.`) : null,
        quoi ? creer("div", { class: "boutons" }, creer("button", { type: "button", id: "copier-le-reste", class: "secondaire", onclick: (e) => copier(resteADonner(), e.target) }, "Copier le reste")) : null),
      creer("li", {}, creer("h3", {}, "Regarde le mail de test"),
        creer("p", {}, `S'il te convient, dis oui : ${nom} programme la suite. Rien n'est programmé avant ton accord.`))),
    creer("p", { class: "aide" }, claude
      ? "Claude te fabrique aussi une page comme celle-ci, reliée à ta newsletter : tu y changeras tes réglages d'un clic."
      : "Pour changer un réglage plus tard, demande-le dans la conversation, ou reviens ici et copie la demande."));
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
