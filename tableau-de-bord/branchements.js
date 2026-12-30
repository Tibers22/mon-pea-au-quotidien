// Ce que la page fait avec les connecteurs de Claude : la tâche planifiée, un mail de test, une nouvelle version.
// Chaque appel suit un clic, ou un réglage que la personne vient de changer. Rien ne se passe tout seul.
// Sans Claude (mode GitHub), la page n'est reliée à rien : elle guide pas à pas, voir « guideDEnvoi ».

const TACHES = "Claude Code Remote"; // le connecteur des tâches planifiées de Claude
const CONNECTEURS_DE_CLAUDE = "https://claude.ai/customize/connectors";
const REPORT_EN_JOURS = 7; // « Plus tard » : la proposition revient au bout d'une semaine

// mcp et artefact : les droits accordés à la page, ou null. Le reste : le dernier message affiché à chaque endroit.
const branchement = { mcp: null, artefact: null, vu: false, horaire: null, tache: null, test: null, installation: null, occupe: "" };

async function relierLesConnecteurs() {
  if (typeof globalThis.claude?.use !== "function") return;
  const demander = async (nom) => { try { return await globalThis.claude.use(nom); } catch { return null; } };
  [branchement.mcp, branchement.artefact] = await Promise.all([demander("mcp"), demander("artifact")]);
  branchement.vu = true;
  dessinerLesBranchements();
}

// ---- les erreurs, en français, avec ce qu'il faut faire

const EXPLICATIONS = {
  server_not_connected: (nom) => `${nom} n'est pas relié à Claude. Relie-le dans les réglages de Claude, puis réessaie.`,
  server_not_found: (nom) => `${nom} n'est plus relié à Claude. Relie-le dans les réglages de Claude, puis réessaie.`,
  needs_reauth: (nom) => `${nom} demande de te reconnecter. Fais-le dans les réglages de Claude, puis réessaie.`,
  selection_required: (nom) => `Tu as relié ${nom} plusieurs fois. Clique de nouveau et choisis le compte à utiliser.`,
  not_in_manifest: (nom) => `Cette page n'a pas ton accord pour utiliser ${nom}. Clique de nouveau et accepte.`,
  approval_required: (nom) => `Cette page n'a pas ton accord pour utiliser ${nom}. Clique de nouveau et accepte.`,
  consent_required: (nom) => `Cette page n'a pas ton accord pour utiliser ${nom}. Clique de nouveau et accepte.`,
  blocked_by_policy: (nom) => `${nom} refuse ce geste. Regarde ses autorisations dans les réglages de Claude.`,
  rate_limited: () => "Trop de demandes d'un coup. Attends une minute, puis réessaie.",
};
const A_RELIER = ["server_not_connected", "server_not_found", "needs_reauth", "blocked_by_policy"];

// « incertain » : ce qu'il faut vérifier avant de recommencer, quand on ne sait pas si l'action a eu lieu.
function expliquer(service, erreur, incertain) {
  const nom = service === TACHES ? "L'accès aux tâches planifiées" : service;
  const code = erreur?.code ?? "";
  if (code === "absent") return { probleme: true, texte: "Cette page ne peut pas le faire ici. Ouvre-la dans Claude, sur ton compte." };
  if (EXPLICATIONS[code]) {
    return { probleme: true, texte: EXPLICATIONS[code](nom), lien: A_RELIER.includes(code) ? { href: CONNECTEURS_DE_CLAUDE, texte: "Ouvrir les réglages de Claude" } : null };
  }
  if (code === "tool_error" && service === TACHES && /not.?found|no such/i.test(erreur.message ?? "")) {
    return { probleme: true, texte: "Je ne trouve plus la tâche planifiée. Demande à Claude de la recréer.", lien: demanderAClaude("Recrée la tâche planifiée de ma newsletter Mon PEA au quotidien.") };
  }
  if (code === "tool_error") return { probleme: true, texte: `${nom} a répondu par une erreur : ${String(erreur.message ?? "sans explication").slice(0, 200)}` };
  return { probleme: true, texte: `Pas de réponse. ${incertain}` };
}

const demanderAClaude = (phrase) => ({ href: `https://claude.ai/new?q=${encodeURIComponent(phrase)}`, texte: "Le demander à Claude", phrase });

async function appelerLeConnecteur(service, outil, entree) {
  if (!branchement.mcp) throw { code: "absent" };
  const { payload } = await branchement.mcp.callTool(service, outil, entree);
  if (payload?.status === "needs_device_approval") throw { code: "approval_required" };
  return payload;
}
// Claude peut demander une confirmation de plus : il le dit dans son refus, et la même demande repart avec « ask_owner ».
async function changerLaTache(champs, tache = etat.systeme.tache) {
  const demande = { trigger_id: tache, ...champs };
  try {
    return await appelerLeConnecteur(TACHES, "update_trigger", demande);
  } catch (erreur) {
    if (!/ask_owner/.test(erreur?.message ?? "")) throw erreur;
    return appelerLeConnecteur(TACHES, "update_trigger", { ...demande, ask_owner: true });
  }
}

// « systeme/etat » est aussi écrit par Claude : on ne change que les champs voulus.
async function noterDansLEtat(champs) {
  Object.assign(etat.systeme, champs);
  await base.doc("systeme/etat").update(champs);
}

// ------------------------------------------------------- l'horaire de la tâche planifiée

const aUneTache = () => etat.mode === "base" && Boolean(etat.systeme.tache);
const horaireEnRetard = () => aUneTache() && Boolean(etat.systeme.cron) && etat.systeme.cron !== cronPrevu(reglagesDEnvoi());

let minuterieHoraire = 0;
function suivreLHoraire() { // après chaque changement d'heure ou de jours, le temps que la personne finisse de choisir
  clearTimeout(minuterieHoraire);
  if (horaireEnRetard() && branchement.mcp) minuterieHoraire = setTimeout(appliquerLHoraire, 1200);
}

async function appliquerLHoraire() {
  if (branchement.occupe) { minuterieHoraire = setTimeout(appliquerLHoraire, 800); return; }
  const cron = cronPrevu(reglagesDEnvoi());
  branchement.occupe = "horaire";
  branchement.horaire = { texte: "Je préviens la tâche planifiée…", attente: true };
  dessinerLesBranchements();
  try {
    await changerLaTache({ cron_expression: `CRON_TZ=Europe/Paris ${cron}` });
    await noterDansLEtat({ cron });
    branchement.horaire = { texte: `C'est fait : la newsletter arrive ${joursEnClair(reglagesDEnvoi())}, vers ${heureLisible(reponse("envoi.heure"))}.` };
  } catch (erreur) {
    branchement.horaire = expliquer(TACHES, erreur, "Réessaie dans une minute.");
  }
  branchement.occupe = "";
  dessinerLesBranchements();
  suivreLHoraire(); // un autre choix a pu être fait entre-temps
}

// ------------------------------------------------------- arrêter, reprendre, recevoir tout de suite

async function arreterOuReprendre(active) {
  branchement.occupe = "tache";
  branchement.tache = { texte: active ? "Je relance la tâche planifiée…" : "J'arrête la tâche planifiée…", attente: true };
  dessinerLesBranchements();
  try {
    await changerLaTache({ enabled: active });
    if (etat.systeme.tache_alertes) await changerLaTache({ enabled: active }, etat.systeme.tache_alertes);
    await noterDansLEtat({ newsletter_active: active, arretee: !active });
    branchement.tache = { texte: active ? "C'est reparti." : "Plus aucun mail ne partira. Tes réglages et ton portefeuille sont gardés." };
  } catch (erreur) {
    branchement.tache = expliquer(TACHES, erreur, "Regarde dans les tâches planifiées de Claude, puis réessaie.");
  }
  branchement.occupe = "";
  dessinerLesBranchements();
  dessinerEntete();
}

const partieAujourdhui = () => etat.journal.some((page) => page.objet && page.date === maintenantAParis().jour);

async function recevoirMaintenant() {
  branchement.occupe = "tache";
  branchement.tache = { texte: "Je réveille Claude…", attente: true };
  dessinerLesBranchements();
  try {
    if (!branchement.mcp) throw { code: "absent" };
    for (let essai = 0; essai < 50 && documents.reglages.sale; essai += 1) await attendre(100); // le dernier réglage d'abord
    await base.doc("systeme/demande").set({ quoi: "maintenant", le: new Date().toISOString() });
    await appelerLeConnecteur(TACHES, "fire_trigger", { trigger_id: etat.systeme.tache });
    branchement.tache = { texte: "C'est parti. Claude cherche et écrit : ta newsletter arrive dans dix à vingt minutes. Tu peux fermer cette page." };
  } catch (erreur) {
    branchement.tache = expliquer(TACHES, erreur, "Elle est peut-être partie quand même : attends dix minutes avant de réessayer.");
  }
  branchement.occupe = "";
  dessinerLesBranchements();
}

// ------------------------------------------------------------------------ le mail de test

async function envoyerUnTest() {
  const adresse = reponse("envoi.adresse");
  if (!adresse) {
    branchement.test = { probleme: true, texte: "Écris d'abord ton adresse, au début de cette partie." };
    dessinerLesBranchements();
    return;
  }
  branchement.occupe = "test";
  branchement.test = { texte: "Envoi…", attente: true };
  dessinerLesBranchements();
  const page = `<div style="font-family:Helvetica,Arial,sans-serif;font-size:16px;line-height:1.5;"><p style="margin:0;font-size:24px;font-weight:bold;color:${couleurChoisie()};">Test</p><p style="margin:10px 0 0;">Si tu lis ce mail, l'envoi fonctionne.</p></div>`;
  try {
    await appelerLeConnecteur("Gmail", "send_message", { to: [adresse], subject: `${titreNewsletter()} : mail de test`, htmlBody: page });
    branchement.test = { texte: `Envoyé à ${adresse}. Il arrive en moins d'une minute. Rien ? Regarde dans les spams.` };
  } catch (erreur) {
    branchement.test = expliquer("Gmail", erreur, "Le mail est peut-être parti quand même : regarde ta boîte avant de réessayer.");
  }
  branchement.occupe = "";
  dessinerLesBranchements();
}

// ------------------------------------------------------------------------- l'affichage

function direLeMessage(message) {
  if (!message) return null;
  const { lien } = message;
  const copie = lien?.phrase ? creer("button", { type: "button", class: "lien", onclick: (e) => copier(lien.phrase, e.target) }, "Copier la phrase") : null;
  return creer("div", { class: message.probleme ? "message echec" : "message", role: "status" },
    creer("p", { class: message.attente ? "attente" : "" }, message.texte),
    lien ? creer("p", { class: "liens-envoi" }, creer("a", { href: lien.href, target: "_blank", rel: "noopener" }, lien.texte), copie) : null);
}

// Redessiner ne doit pas faire perdre sa place à quelqu'un qui navigue au clavier.
function remplirEnGardantLaPlace(zone, ...enfants) {
  const { id } = document.activeElement ?? {};
  remplir(zone, ...enfants);
  if (id && zone.contains($(id))) $(id).focus();
}

function dessinerLesBranchements() {
  dessinerLEnvoi();
  dessinerLaNouvelleVersion();
  dessinerLaSurveillance();
  dessinerAPropos();
  dessinerAvis();
}

function dessinerAPropos() {
  const lien = (chemin, texte) => creer("a", { href: `${D.depot}${chemin}`, target: "_blank", rel: "noopener" }, texte);
  const depuis = etat.systeme.mis_a_jour_le || etat.systeme.installe_le || "";
  const quand = /^\d{4}-\d{2}-\d{2}$/.test(depuis) ? `, installée le ${dateCourte(depuis)} ${depuis.slice(0, 4)}` : "";
  remplir($("a-propos"), `Mon PEA au quotidien, version ${D.version.replace("v", "")}${quand}. `,
    lien("/blob/main/NOUVEAUTES.md", "Ce que chaque version change"), ". ", lien("/issues/new/choose", "Signaler un problème"), ".");
}

function dessinerLEnvoi() {
  const zone = $("branchement");
  zone.hidden = etat.mode === "attente";
  if (zone.hidden) return;
  if (etat.mode === "local") { remplirEnGardantLaPlace(zone, guideDEnvoi(reponse("envoi.mode"))); return; }
  const occupe = Boolean(branchement.occupe);
  const adresse = reponse("envoi.adresse");
  const bouton = (id, texte, action, classe = "secondaire", coupe = false) => creer("button", { type: "button", id, class: classe, disabled: occupe || coupe, onclick: action }, texte);
  remplirEnGardantLaPlace(zone,
    creer("div", { class: "mode-emploi" },
      creer("h3", {}, "L'envoi"),
      creer("p", {}, `Elle part de ton Gmail${adresse ? ` et arrive à ${adresse}` : ""}.`),
      creer("div", { class: "boutons" }, bouton("envoyer-test", "Envoyer un mail de test", envoyerUnTest)),
      direLeMessage(branchement.test)),
    aUneTache() ? blocDeLaTache(bouton) : null);
}

function blocDeLaTache(bouton) {
  const active = etat.systeme.newsletter_active;
  const { date, aujourdhui } = prochainEnvoi();
  const partie = partieAujourdhui();
  let texte = "Arrêtée. Aucun mail ne part tant que tu ne la reprends pas.";
  if (active) texte = `Prochaine newsletter ${dansCombien(date, aujourdhui)}, vers ${heureLisible(reponse("envoi.heure"))}. Claude commence ${MINUTES_DE_PREPARATION} minutes plus tôt.`;
  return creer("div", { class: "mode-emploi", id: "tache" },
    creer("h3", {}, "La tâche planifiée"),
    creer("p", {}, texte),
    creer("div", { class: "boutons" },
      active && horaireEnRetard() ? bouton("appliquer-horaire", "Appliquer cet horaire", appliquerLHoraire, "principal") : null,
      active ? bouton("recevoir-maintenant", "Recevoir une newsletter maintenant", recevoirMaintenant, "secondaire", partie) : null,
      active ? bouton("arreter", "Arrêter", () => arreterOuReprendre(false)) : bouton("reprendre", "Reprendre", () => arreterOuReprendre(true), "principal")),
    active && partie ? creer("p", { class: "aide" }, "Celle d'aujourd'hui est déjà partie.") : null,
    direLeMessage(branchement.horaire), direLeMessage(branchement.tache));
}

const dansCombien = (date, aujourdhui) => (date === aujourdhui ? "aujourd'hui" : date === plusJours(aujourdhui, 1) ? `demain, ${dateLongue(date)}` : dateLongue(date));

// ---------------------------------------------- le guide d'envoi du mode GitHub, étape par étape

let copieGithub = ""; // l'adresse de la copie privée, pour ouvrir les bons écrans du premier coup
function lireLaCopieGithub() {
  try { copieGithub = localStorage.getItem("mon-pea-copie-github") ?? ""; } catch { /* rien n'est gardé ici */ }
}
function garderLaCopieGithub(texte) {
  copieGithub = /^https:\/\/github\.com\/[\w.-]+\/[\w.-]+/.exec(texte.trim())?.[0] ?? "";
  try { localStorage.setItem("mon-pea-copie-github", copieGithub); } catch { /* rien n'est gardé ici */ }
  dessinerLEnvoi();
}

function guideDEnvoi(mode) {
  const lien = (href, texte) => creer("a", { href, target: "_blank", rel: "noopener" }, texte);
  const aCopier = (texte) => creer("span", { class: "a-copier" }, creer("code", {}, texte), creer("button", { type: "button", class: "lien", "aria-label": `Copier ${texte}`, onclick: (e) => copier(texte, e.target) }, "Copier"));
  const etape = (...morceaux) => creer("li", {}, ...morceaux);
  const versSecrets = () => (copieGithub ? lien(`${copieGithub}/settings/secrets/actions/new`, "ajoute un secret") : "ajoute un secret (Settings, Secrets and variables, Actions, New repository secret)");
  const secret = (nom, valeur) => etape("Dans ta copie sur GitHub, ", versSecrets(), ". Nom : ", aCopier(nom), `. Valeur : ${valeur}.`);
  const essai = etape("Envoie un mail de test : ", copieGithub ? lien(`${copieGithub}/actions/workflows/newsletter.yml`, "ouvre « Newsletter »") : "onglet Actions, « Newsletter »", ", « Run workflow », choisis « test » et valide. Il arrive en deux minutes environ. Si l'étape passe au rouge, ouvre-la : l'erreur est écrite en français.");
  const guides = {
    mail_perso: ["Avec ta messagerie", [
      etape("Sur ton ", lien("https://myaccount.google.com/security", "compte Google"), ", active la validation en deux étapes."),
      etape("Crée un ", lien("https://myaccount.google.com/apppasswords", "mot de passe d'application"), " nommé ", aCopier("Mon PEA au quotidien"), ". Google affiche seize lettres : copie-les."),
      secret("MAIL_MOT_DE_PASSE", "les seize lettres"), essai],
      "Yahoo et iCloud donnent aussi un mot de passe d'application, dans leurs réglages de sécurité. Outlook et Hotmail n'en donnent plus : choisis Resend."],
    resend: ["Avec Resend", [
      etape("Crée un compte sur ", lien("https://resend.com/signup", "resend.com"), ` avec l'adresse où tu veux lire la newsletter${reponse("envoi.adresse") ? ` (${reponse("envoi.adresse")})` : ""}. Sans nom de domaine, Resend n'écrit qu'à cette adresse.`),
      etape("Dans ", lien("https://resend.com/api-keys", "API Keys"), ", crée une clé avec la permission « Sending access ». Copie-la : elle ne s'affiche qu'une fois."),
      secret("RESEND_CLE", "la clé"), essai],
      "Tu as un nom de domaine vérifié chez Resend ? Ajoute un secret RESEND_EXPEDITEUR avec l'adresse d'expédition, et tu pourras écrire à n'importe laquelle de tes adresses."],
    brevo: ["Avec Brevo", [
      etape("Crée un compte sur ", lien("https://www.brevo.com/fr/", "brevo.com"), "."),
      etape("Valide ton ", lien("https://app.brevo.com/senders/list", "expéditeur"), ", de préférence une adresse à ton nom de domaine."),
      etape("Crée une ", lien("https://app.brevo.com/settings/keys/api", "clé API"), " et copie-la."),
      secret("BREVO_CLE", "la clé"), secret("BREVO_EXPEDITEUR", "l'adresse validée"), essai],
      "Avec une adresse gratuite comme expéditeur (Gmail, Yahoo, Outlook), les mails risquent de finir dans les spams."],
  };
  const [titre, etapes, note] = guides[mode];
  const champ = creer("input", { type: "text", id: "copie-github", inputmode: "url", autocomplete: "off", spellcheck: "false", placeholder: "https://github.com/ton-nom/ta-copie", value: copieGithub, onchange: () => garderLaCopieGithub(champ.value) });
  return creer("div", { class: "mode-emploi" }, creer("h3", {}, titre),
    creer("label", { for: "copie-github" }, "L'adresse de ta copie sur GitHub, pour que les liens ouvrent le bon écran"), champ,
    creer("ol", {}, etapes), creer("p", { class: "aide" }, note),
    creer("p", { class: "aide" }, "Une clé se colle dans les secrets de GitHub, jamais ici ni dans une conversation."));
}

// ------------------------------------------------------------------------ une nouvelle version

const enNumeros = (version) => String(version ?? "").replace(/^v/, "").split(".").map((n) => Number(n) || 0);
function plusRecente(a, b) {
  const [x, y] = [enNumeros(a), enNumeros(b)];
  const rang = [0, 1, 2].find((n) => (x[n] ?? 0) !== (y[n] ?? 0));
  return rang !== undefined && (x[rang] ?? 0) > (y[rang] ?? 0);
}

// La plus récente des versions que Claude a rapportées, si elle dépasse celle qui est installée.
function versionAProposer() {
  const installee = etat.systeme.version;
  if (etat.mode !== "base" || !installee) return null;
  let choisie = null;
  for (const fiche of etat.nouvelles) if (plusRecente(fiche.version, choisie?.version ?? installee)) choisie = fiche;
  return choisie;
}
// La tâche a la nouvelle version, mais la page n'a pas pu se remplacer : on peut réessayer.
const pageEnRetard = () => (plusRecente(etat.systeme.version, D.version) ? etat.nouvelles.find((fiche) => fiche.version === etat.systeme.version) : null);

function reporter(version) {
  try { localStorage.setItem("mon-pea-report", JSON.stringify({ version, jusqu_au: plusJours(maintenantAParis().jour, REPORT_EN_JOURS) })); } catch { /* elle reviendra au prochain chargement */ }
  branchement.reportee = version;
  dessinerLaNouvelleVersion();
}
function reportee(version) {
  if (branchement.reportee === version) return true;
  try {
    const garde = JSON.parse(localStorage.getItem("mon-pea-report"));
    return garde?.version === version && maintenantAParis().jour < garde.jusqu_au;
  } catch { return false; }
}

function dessinerLaNouvelleVersion() {
  const zone = $("nouvelle-version");
  const { a_dire: aDire } = etat.systeme;
  const retard = pageEnRetard();
  const fiche = retard ?? versionAProposer();
  const message = direLeMessage(branchement.installation);
  zone.hidden = true;
  if (aDire?.version && !retard) {
    const gestes = Array.isArray(aDire.a_refaire) ? aDire.a_refaire : [];
    zone.hidden = false;
    remplirEnGardantLaPlace(zone, creer("h2", {}, `La version ${String(aDire.version).replace(/^v/, "")} est installée`),
      creer("p", {}, "Tes réglages, ton portefeuille et ton historique n'ont pas bougé."),
      gestes.length ? creer("p", {}, creer("b", {}, "Il te reste à faire : "), gestes.join(" ")) : null,
      creer("div", { class: "boutons" }, creer("button", { type: "button", id: "version-lue", class: "principal", onclick: () => { noterDansLEtat({ a_dire: null }).catch(() => {}); dessinerLaNouvelleVersion(); } }, "D'accord")));
    return;
  }
  if (!fiche || (!retard && !etat.versionVoulue && reportee(fiche.version))) return;
  zone.hidden = false;
  const numero = String(fiche.version).replace(/^v/, "");
  const parClaude = fiche.avec_l_ia || !fiche.morceaux || (branchement.vu && !(branchement.mcp && branchement.artefact)) || !etat.systeme.tache;
  const demande = demanderAClaude("Installe la nouvelle version de ma newsletter Mon PEA au quotidien.");
  const changements = Array.isArray(fiche.changements) ? fiche.changements : [];
  const occupe = Boolean(branchement.occupe);
  remplirEnGardantLaPlace(zone,
    creer("h2", {}, retard ? "Cette page est restée à l'ancienne version" : `Une nouvelle version est prête, la ${numero}`),
    retard ? creer("p", {}, "La newsletter est à jour, il ne manque que la page.") : creer("p", {}, `Sortie ${fiche.date}. Ce qui change :`),
    retard ? null : creer("ul", {}, changements.map((texte) => creer("li", {}, texte))),
    retard ? null : creer("p", { class: "aide" }, "Elle remplace l'ancienne. Tes réglages, ton portefeuille et ton historique restent comme ils sont."),
    creer("div", { class: "boutons" },
      parClaude ? creer("a", { class: "bouton principal", href: demande.href, target: "_blank", rel: "noopener" }, "Demander à Claude de l'installer")
        : creer("button", { type: "button", id: "installer-version", class: "principal", disabled: occupe, onclick: () => installerLaVersion(fiche, Boolean(retard)) }, retard ? "Réessayer" : "Installer"),
      parClaude ? creer("button", { type: "button", class: "secondaire", onclick: (e) => copier(demande.phrase, e.target) }, "Copier la phrase") : null,
      retard ? null : creer("button", { type: "button", id: "version-plus-tard", class: "secondaire", disabled: occupe, onclick: () => reporter(fiche.version) }, "Plus tard")),
    message);
}

// Le jumeau de « remplir_la_consigne », dans moteur/paquet.py.
function remplirLaConsigne(modele, valeurs) {
  let texte = modele;
  for (const [nom, valeur] of Object.entries(valeurs)) texte = texte.replaceAll(`{{${nom}}}`, () => valeur);
  if (!modele || /\{\{\w+\}\}/.test(texte)) throw new Error("la consigne est incomplète");
  return texte;
}

const enOctets = (base64) => Uint8Array.from(atob(base64), (lettre) => lettre.charCodeAt(0));
async function empreinteDe(octets) {
  const resume = await crypto.subtle.digest("SHA-256", octets);
  return [...new Uint8Array(resume)].map((n) => n.toString(16).padStart(2, "0")).join("");
}
async function lirePaquet(nom) {
  const instantane = await base.doc(`paquets/${nom}`).get();
  if (!instantane.exists) throw new Error(`il manque ${nom}`);
  return copie(instantane.data());
}

// Tout est lu et vérifié avant de toucher à quoi que ce soit. La page se remplace en dernier : elle se recharge aussitôt.
async function installerLaVersion(fiche, pageSeulement) {
  const nom = String(fiche.version).replace(/^v/, "").replaceAll(".", "-");
  const avancer = (texte) => { branchement.installation = { texte, attente: true }; dessinerLaNouvelleVersion(); };
  branchement.occupe = "installation";
  let etapeFinie = pageSeulement;
  try {
    if (!branchement.mcp || !branchement.artefact) throw { code: "absent" };
    avancer("Vérification de la nouvelle version…");
    const code = await lirePaquet(`${nom}-code`);
    let texte = "";
    for (let numero = 1; numero <= fiche.morceaux; numero += 1) texte += (await lirePaquet(`${nom}-page-${numero}`)).texte;
    const flux = new Blob([enOctets(texte)]).stream().pipeThrough(new DecompressionStream("gzip"));
    const page = new Uint8Array(await new Response(flux).arrayBuffer());
    if (await empreinteDe(enOctets(code.archive)) !== fiche.empreinte || await empreinteDe(page) !== fiche.empreinte_page) throw new Error("un fichier est abîmé");
    if (!pageSeulement) {
      const valeurs = {
        ADRESSE: reponse("envoi.adresse"), PAGE: lire("liens.tableau_de_bord") ?? "", SLUG: etat.systeme.slug ?? "",
        FEUILLE: /\/d\/([\w-]+)/.exec(lire("liens.feuille_de_cours") ?? "")?.[1] ?? "",
        VERSION: fiche.version, COMMIT: fiche.commit, EMPREINTE: fiche.empreinte, DEPOT: D.depot,
      };
      if (Object.values(valeurs).some((valeur) => !valeur)) throw new Error("il manque une adresse dans tes réglages");
      const consigne = remplirLaConsigne(fiche.consigne, valeurs);
      const consigneDesAlertes = etat.systeme.tache_alertes ? remplirLaConsigne(fiche.consigne_alertes, valeurs) : "";
      avancer("Installation dans la tâche planifiée…");
      await changerLaTache({ prompt: consigne });
      if (consigneDesAlertes) await changerLaTache({ prompt: consigneDesAlertes }, etat.systeme.tache_alertes);
      await base.doc("systeme/code").set(code);
      await noterDansLEtat({
        version: fiche.version, commit: fiche.commit, empreinte: fiche.empreinte, mis_a_jour_le: maintenantAParis().jour,
        a_dire: { version: fiche.version, a_refaire: fiche.a_refaire ?? [] },
      });
    }
    etapeFinie = true;
    avancer("Dernière étape : cette page se remplace, puis se recharge.");
    await branchement.artefact.publish(new TextDecoder().decode(page));
  } catch (erreur) {
    const details = erreur?.code ? expliquer(TACHES, erreur, "") : null;
    branchement.installation = {
      probleme: true, lien: details?.lien,
      texte: etapeFinie ? "La newsletter est à jour, mais la page n'a pas pu se remplacer. Réessaie dans une minute."
        : `Rien n'a changé, l'ancienne version reste en place. ${details?.texte ?? `Raison : ${erreur?.message ?? "inconnue"}.`}`,
    };
  }
  branchement.occupe = "";
  dessinerLesBranchements();
}

// Une fois la nouvelle page en place, ses fichiers de transport ne servent plus.
let menageEnCours = false;
async function jeterLesPaquetsInstalles() {
  if (menageEnCours) return;
  menageEnCours = true;
  for (const fiche of [...etat.nouvelles]) {
    if (plusRecente(fiche.version, D.version) || plusRecente(fiche.version, etat.systeme.version)) continue;
    const nom = String(fiche.version).replace(/^v/, "").replaceAll(".", "-");
    const chemins = [`paquets/${nom}-code`];
    for (let numero = 1; numero <= (fiche.morceaux ?? 0); numero += 1) chemins.push(`paquets/${nom}-page-${numero}`);
    try { for (const chemin of [...chemins, `versions/${fiche.id}`]) await effacerDocument(chemin); } catch { break; } // au prochain chargement
  }
  menageEnCours = false;
}

// ----------------------------------------------------------- les alertes tournent-elles vraiment ?

function dessinerLaSurveillance() {
  const zone = $("surveillance");
  zone.hidden = !aUnPea() || !reponse("alertes.actives");
  if (zone.hidden) return;
  const cotees = [...(portefeuilleReel() ? etat.portefeuille.lignes : []), ...reponse("pea.valeurs_suivies"), ...reponse("pea.reperes")].filter((valeur) => valeur.code);
  if (!cotees.length) {
    remplirEnGardantLaPlace(zone, creer("b", {}, reponse("alertes.indices") ? "Seuls les grands indices sont surveillés" : "Rien à surveiller pour l'instant"),
      creer("p", {}, "Ajoute ton PEA, ou une valeur à suivre : la surveillance commencera à la newsletter suivante."),
      creer("div", { class: "boutons" }, creer("button", { type: "button", id: "surveillance-pea", class: "secondaire", onclick: versLaMiseAJour }, "Ajouter mon PEA")));
    return;
  }
  const nombre = new Set(cotees.map((valeur) => valeur.code)).size;
  const titre = creer("b", {}, `${nombre} valeur${nombre > 1 ? "s" : ""} sous surveillance`);
  if (etat.mode !== "base" || reponse("alertes.moteur") !== "google") { remplirEnGardantLaPlace(zone, titre); return; }
  const page = etat.journal.find((jour) => jour.script_alertes);
  const passage = page?.script_alertes?.dernier_passage ?? "";
  let texte = "Pas encore de nouvelles du script Google. S'il n'est pas installé, suis les étapes : c'est à faire une seule fois.";
  if (page && !passage) texte = `Le ${dateCourte(page.date)}, le script Google n'était pas encore en route. Suis les étapes : c'est à faire une seule fois.`;
  if (/^\d{4}-\d{2}-\d{2} \d{2}:\d{2}$/.test(passage)) {
    const jour = passage.slice(0, 10);
    texte = `Le script Google tourne : dernier passage vu le ${dateCourte(jour)} à ${heureLisible(passage.slice(11))}.`;
    if (jour < plusJours(page.date, -1)) texte = `Le script Google ne passe plus depuis le ${dateCourte(jour)}. Ouvre ta feuille de cours, Extensions, Apps Script, choisis « activer », puis Exécuter.`;
  }
  remplirEnGardantLaPlace(zone, titre, creer("p", {}, texte));
}

if (typeof module !== "undefined") {
  module.exports = { remplirLaConsigne, plusRecente };
}
