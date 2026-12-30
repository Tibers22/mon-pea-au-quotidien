// Les jours d'envoi : le jumeau de moteur/calendrier.py et de moteur/rythme.py.
// Un jour s'écrit « AAAA-MM-JJ ». Le test tests/test_jumeaux.py compare les deux.

const JOURS = ["dimanche", "lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi"];
const MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"];
const MINUTES_DE_PREPARATION = 18; // le temps, pour l'IA, de démarrer, de chercher et d'écrire

const midi = (jour) => new Date(`${jour}T12:00:00Z`);
const numeroDuJour = (jour) => midi(jour).getUTCDay(); // 0 pour dimanche
const nomDuJour = (jour) => JOURS[numeroDuJour(jour)];
const estSemaine = (jour) => numeroDuJour(jour) % 6 !== 0;
function plusJours(jour, nombre) {
  const date = midi(jour);
  date.setUTCDate(date.getUTCDate() + nombre);
  return date.toISOString().slice(0, 10);
}

// Le dimanche de Pâques (algorithme de Butcher).
function paques(annee) {
  const a = annee % 19;
  const b = Math.floor(annee / 100);
  const c = annee % 100;
  const g = Math.floor((b - Math.floor((b + 8) / 25) + 1) / 3);
  const h = (19 * a + b - Math.floor(b / 4) - g + 15) % 30;
  const m = (32 + 2 * (b % 4) + 2 * Math.floor(c / 4) - h - (c % 4)) % 7;
  const n = Math.floor((a + 11 * h + 22 * m) / 451);
  const mois = Math.floor((h + m - 7 * n + 114) / 31);
  const jour = ((h + m - 7 * n + 114) % 31) + 1;
  return `${annee}-${String(mois).padStart(2, "0")}-${String(jour).padStart(2, "0")}`;
}

function bourseOuverte(jour) {
  if (!estSemaine(jour)) return false;
  if (["01-01", "05-01", "12-25", "12-26"].includes(jour.slice(5))) return false;
  const dimanche = paques(Number(jour.slice(0, 4)));
  return jour !== plusJours(dimanche, -2) && jour !== plusJours(dimanche, 1);
}

function seanceAvant(jour) {
  let precedent = plusJours(jour, -1);
  while (!bourseOuverte(precedent)) precedent = plusJours(precedent, -1);
  return precedent;
}

// « envoi » contient jours, jours_choisis, bilan, reprise et heure, comme dans les réglages.
const enPause = (envoi, jour) => Boolean(envoi.reprise) && jour < envoi.reprise;

function editionPrevue(envoi, jour) {
  const nom = nomDuJour(jour);
  if (envoi.bilan === nom) return "bilan";
  if (envoi.jours === "tous") return "quotidienne";
  if (envoi.jours === "choisis") return envoi.jours_choisis.includes(nom) ? "quotidienne" : null;
  if (!estSemaine(jour) || (envoi.jours === "bourse" && !bourseOuverte(jour))) return null;
  return "quotidienne";
}

// La prochaine newsletter à partir de ce jour et de cette heure (en minutes) : { date, edition }, ou null.
function prochaineEdition(envoi, jour, minutes) {
  const [heure, minute] = envoi.heure.split(":").map(Number);
  let date = minutes < heure * 60 + minute ? jour : plusJours(jour, 1);
  if (enPause(envoi, date)) date = envoi.reprise;
  for (let essai = 0; essai < 14; essai += 1) {
    const edition = editionPrevue(envoi, date);
    if (edition) return { date, edition };
    date = plusJours(date, 1);
  }
  return null;
}

// L'horaire de la tâche planifiée, à l'heure de Paris.
function cronPrevu(envoi) {
  const [heure, minute] = envoi.heure.split(":").map(Number);
  const depart = Math.max(0, heure * 60 + minute - MINUTES_DE_PREPARATION);
  const numeros = [1, 2, 3, 4, 5, 6, 0].filter((numero) => {
    const nom = JOURS[numero];
    if (envoi.jours === "tous" || envoi.bilan === nom) return true;
    if (envoi.jours === "choisis") return envoi.jours_choisis.includes(nom);
    return numero >= 1 && numero <= 5;
  });
  const colonne = numeros.length === 7 ? "*" : numeros.join() === "1,2,3,4,5" ? "1-5" : numeros.join();
  return `${depart % 60} ${Math.floor(depart / 60)} * * ${colonne}`;
}

// « du lundi au vendredi et le dimanche »
function joursEnClair(envoi) {
  const colonne = cronPrevu(envoi).split(" ")[4];
  if (colonne === "*") return "tous les jours";
  const numeros = colonne === "1-5" ? [1, 2, 3, 4, 5] : colonne.split(",").map((n) => Number(n) || 7);
  const suites = [];
  for (const numero of numeros) {
    if (suites.length && suites.at(-1).at(-1) === numero - 1) suites.at(-1).push(numero);
    else suites.push([numero]);
  }
  const nom = (numero) => JOURS[numero % 7];
  const morceaux = suites.flatMap((suite) => (suite.length >= 3 ? [`du ${nom(suite[0])} au ${nom(suite.at(-1))}`] : suite.map((n) => `le ${nom(n)}`)));
  return morceaux.length === 1 ? morceaux[0] : `${morceaux.slice(0, -1).join(", ")} et ${morceaux.at(-1)}`;
}

if (typeof module !== "undefined") {
  module.exports = { paques, bourseOuverte, editionPrevue, prochaineEdition, cronPrevu, joursEnClair, plusJours };
}
