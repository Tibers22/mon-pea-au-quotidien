// Écouter une édition : la voix du navigateur lit le texte de la newsletter.
//
// On prend d'abord une voix installée sur l'appareil. Certaines voix de Chrome ou d'Edge sont des
// services en ligne : avec elles, le texte lu part chez l'éditeur du navigateur (voir CONFIDENTIALITE.md).
//
// Un navigateur ne parle qu'après un geste de la personne : il y a donc toujours un bouton à
// toucher, même quand on arrive depuis le lien « Écouter » d'un mail.
// Ce fichier ne contient que des fonctions : page.js les branche au démarrage.

const VITESSES = [["0.9", "Lent"], ["1", "Normal"], ["1.3", "Rapide"]];
const LIGNES_MUETTES = /^(Modifier mes réglages|Information générale|Une remarque, un réglage|En parler|Rien n'a changé :|Mettre à jour|Noter mon achat|Cours :|Astuce\.)/;
const PHRASE_MAX = 200;
const voix = { jour: "", phrases: [], rang: 0, parle: false, vitesse: "1", phrase: null, arreter: null, attente: false };

// Le texte d'une édition, en phrases faites pour l'oreille : sans adresse, sans signe que la voix lirait de travers.
function texteALire(texte) {
  const phrases = [];
  for (const brute of String(texte).split("\n")) {
    let ligne = brute.trim();
    if (!ligne || LIGNES_MUETTES.test(ligne)) continue;
    ligne = ligne.replace(/\s*\(?https:\/\/[^\s)]+\)?/g, "").replace(/\s*:$/, "").replace(/(\d)[\u00a0\u202f ](?=\d{3})/g, "$1");
    ligne = ligne.replace(/\u2212(?=\d)/g, "moins ").replace(/\+(?=\d)/g, "plus ").replace(/ n\/d/g, " non connu").replace(/^- /, "");
    ligne = ligne.replace(/^(.+?) : [\d,]+ \(((?:moins|plus) [\d,]+\s?%)\)$/, "$1, $2"); // le niveau d'un indice ne se retient pas à l'oreille
    if (/[A-ZÀ-Ý]/.test(ligne) && ligne === ligne.toUpperCase()) ligne = majuscule(ligne.toLowerCase()).replace(/\bpea\b/g, "PEA").replace(/\betf\b/g, "ETF");
    if (!ligne) continue;
    if (!/[.!?…»]$/.test(ligne)) ligne += ".";
    phrases.push(...couperEnPhrases(ligne));
  }
  return phrases;
}

// Certaines voix se taisent au bout de quinze secondes : une phrase à la fois, et pas trop longue.
function couperEnPhrases(ligne) {
  const phrases = [];
  let reste = ligne;
  while (reste) {
    let fin = reste.search(/[.!?…]\s+[A-ZÀ-Ý«\d]/);
    if (fin < 0) fin = reste.length - 1;
    if (fin > PHRASE_MAX) {
      const virgule = Math.max(reste.lastIndexOf(", ", PHRASE_MAX), reste.lastIndexOf(" ; ", PHRASE_MAX));
      if (virgule > 40) fin = virgule;
    }
    phrases.push(reste.slice(0, fin + 1).trim());
    reste = reste.slice(fin + 1).trim();
  }
  return phrases;
}

function preparerLaVoix(jour) {
  seTaire();
  voix.arreter?.();
  Object.assign(voix, { jour, phrases: [], rang: 0, attente: true, arreter: null });
  try { const gardee = localStorage.getItem("mon-pea-vitesse"); if (VITESSES.some(([valeur]) => valeur === gardee)) voix.vitesse = gardee; } catch { /* stockage indisponible : vitesse normale */ }
  dessinerLaVoix();
  if (!base) return;
  // Le texte est rangé juste après l'envoi : s'il n'est pas encore là, il apparaîtra tout seul.
  voix.arreter = base.doc(`editions/${jour}`).onSnapshot((instantane) => {
    if (!instantane.exists || voix.phrases.length) return;
    voix.phrases = texteALire(instantane.data().texte ?? "");
    voix.attente = false;
    dessinerLaVoix();
  }, () => {});
}
function fermerLaVoix() {
  seTaire();
  voix.arreter?.();
  Object.assign(voix, { jour: "", phrases: [], rang: 0, arreter: null });
  dessinerLaVoix();
}

function seTaire() {
  voix.parle = false;
  voix.phrase = null;
  globalThis.speechSynthesis?.cancel();
}
function parler() {
  seTaire();
  if (voix.rang >= voix.phrases.length) voix.rang = 0;
  voix.parle = true;
  direLaPhrase();
  dessinerLaVoix();
}
// Une voix française, installée sur l'appareil si possible.
function choisirLaVoix(disponibles) {
  const francaises = disponibles.filter((une) => une.lang.toLowerCase().startsWith("fr"));
  return francaises.find((une) => une.localService) ?? francaises[0];
}
function direLaPhrase() {
  const phrase = new SpeechSynthesisUtterance(voix.phrases[voix.rang]);
  phrase.lang = "fr-FR";
  phrase.rate = Number(voix.vitesse);
  const francaise = choisirLaVoix(speechSynthesis.getVoices());
  if (francaise) phrase.voice = francaise;
  const suite = () => {
    if (!voix.parle || voix.phrase !== phrase) return;
    voix.rang += 1;
    if (voix.rang < voix.phrases.length) direLaPhrase(); else voix.parle = false;
    suivreLaVoix();
  };
  phrase.onend = suite;
  phrase.onerror = suite;
  voix.phrase = phrase;
  speechSynthesis.speak(phrase);
}

// Surligne la phrase lue, sans redessiner le lecteur.
function suivreLaVoix() {
  const zone = $("lecteur-voix");
  zone.querySelectorAll("[data-rang]").forEach((element) => element.classList.toggle("lue", voix.parle && Number(element.dataset.rang) === voix.rang));
  zone.querySelector(".lue")?.scrollIntoView({ block: "nearest" });
  const bouton = $("parler");
  if (bouton) bouton.textContent = voix.parle ? "Pause" : voix.rang && voix.rang < voix.phrases.length ? "Reprendre" : "Écouter";
}

function dessinerLaVoix() {
  const zone = $("lecteur-voix");
  zone.hidden = !voix.jour;
  if (zone.hidden) return;
  const possible = "speechSynthesis" in globalThis && "SpeechSynthesisUtterance" in globalThis;
  let etatDuTexte = null;
  if (!base) etatDuTexte = "Cette page n'est pas reliée à ton IA : elle n'a pas le texte de tes newsletters.";
  else if (!voix.phrases.length) etatDuTexte = "Le texte de cette édition n'est pas encore là. Il arrive dans les minutes qui suivent l'envoi, garde la page ouverte.";
  else if (!possible) etatDuTexte = "Ce navigateur ne sait pas lire à voix haute. Ouvre cette page dans Chrome, Edge ou Safari, ou lis le texte ci-dessous.";
  remplir(zone, creer("h3", {}, `La newsletter du ${dateCourte(voix.jour)}`),
    etatDuTexte ? creer("p", { class: "aide", role: "status" }, etatDuTexte) : null,
    voix.phrases.length && possible ? creer("div", { class: "boutons" },
      creer("button", { type: "button", class: "principal", id: "parler", onclick: () => { if (voix.parle) { seTaire(); suivreLaVoix(); } else parler(); } }, "Écouter"),
      creer("div", { class: "segments", role: "radiogroup", "aria-label": "Vitesse de lecture" }, VITESSES.map(([valeur, nom]) => creer("label", {},
        creer("input", { type: "radio", name: "vitesse", value: valeur, checked: valeur === voix.vitesse, onchange: () => changerDeVitesse(valeur) }), creer("span", {}, nom))))) : null,
    voix.phrases.length ? creer("div", { class: "relecture-edition paroles", tabindex: 0, role: "region", "aria-label": "Texte lu" }, voix.phrases.map((phrase, rang) => creer("p", { "data-rang": rang }, phrase))) : null,
    creer("button", { type: "button", class: "lien", onclick: fermerLaVoix }, "Fermer"));
  suivreLaVoix();
}
function changerDeVitesse(valeur) {
  voix.vitesse = valeur;
  try { localStorage.setItem("mon-pea-vitesse", valeur); } catch { /* la vitesse ne sera pas gardée */ }
  if (voix.parle) parler();
}
