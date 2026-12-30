// L'aperçu du mail : ses couleurs, la taille du texte et les morceaux à montrer.
// C'est le jumeau de moteur/styles.py et de moteur/briques.py. Le test
// tests/test_jumeaux.py vérifie qu'ils donnent exactement le même résultat.

const composantes = (couleur) => [1, 3, 5].map((i) => parseInt(couleur.slice(i, i + 2), 16));
const versCode = (valeurs) => `#${valeurs.map((v) => v.toString(16).padStart(2, "0")).join("").toUpperCase()}`;

function melanger(couleur, autre, part) {
  const visees = composantes(autre);
  return versCode(composantes(couleur).map((valeur, i) => Math.floor(valeur + (visees[i] - valeur) * part + 0.5)));
}
const eclaircir = (couleur, partDeBlanc) => melanger(couleur, "#FFFFFF", partDeBlanc);

function contrasteAvecBlanc(couleur) {
  const [rouge, vert, bleu] = composantes(couleur).map((valeur) => {
    const part = valeur / 255;
    return part <= 0.03928 ? part / 12.92 : ((part + 0.055) / 1.055) ** 2.4;
  });
  return 1.05 / (0.2126 * rouge + 0.7152 * vert + 0.0722 * bleu + 0.05);
}

// Fonce une couleur trop claire jusqu'à ce que du texte blanc y soit lisible.
function rendreLisible(couleur) {
  let actuelle = couleur;
  while (contrasteAvecBlanc(actuelle) < 5.5) actuelle = versCode(composantes(actuelle).map((v) => Math.floor(v * 0.93)));
  return actuelle;
}

// Teinte, luminosité, saturation : les formules du module « colorsys » de Python.
function versTeinte(rouge, vert, bleu) {
  const haut = Math.max(rouge, vert, bleu);
  const bas = Math.min(rouge, vert, bleu);
  if (haut === bas) return [0, 0];
  const ecart = haut - bas;
  const saturation = (haut + bas) / 2 <= 0.5 ? ecart / (haut + bas) : ecart / (2 - haut - bas);
  const [r, v, b] = [rouge, vert, bleu].map((c) => (haut - c) / ecart);
  let teinte = 4 + v - r;
  if (rouge === haut) teinte = b - v;
  else if (vert === haut) teinte = 2 + r - b;
  return [modulo(teinte / 6), saturation];
}
const modulo = (x) => ((x % 1) + 1) % 1;
function composante(bas, haut, teinte) {
  const t = modulo(teinte);
  if (t < 1 / 6) return bas + (haut - bas) * t * 6;
  if (t < 0.5) return haut;
  if (t < 2 / 3) return bas + (haut - bas) * (2 / 3 - t) * 6;
  return bas;
}

// La même teinte, assez claire pour servir de texte sur un fond sombre.
function accentSurFondSombre(couleur) {
  const clarte = 0.76;
  let [teinte, saturation] = versTeinte(...composantes(couleur).map((v) => v / 255));
  if (saturation > 0.02) saturation = Math.min(0.75, Math.max(0.45, saturation)); // un gris reste gris
  const haut = clarte + saturation - clarte * saturation;
  const bas = 2 * clarte - haut;
  return versCode([teinte + 1 / 3, teinte, teinte - 1 / 3].map((t) => Math.floor(composante(bas, haut, t) * 255 + 0.5)));
}

// Toutes les couleurs d'un mail. « reference » vient de moteur/styles.py.
function creerCouleurs(principale, fond, mouvements, reference) {
  const surface = reference.fonds[fond];
  const sombre = fond === "sombre";
  const accent = sombre ? accentSurFondSombre(principale) : principale;
  const [hausse, baisse, barreHausse, barreBaisse] = reference.mouvements[`${mouvements}_${fond}`];
  const [bandeHausse, bandeBaisse] = reference.mouvements[`${mouvements}_sombre`];
  return {
    principale, accent, ...surface,
    claire: sombre ? melanger(surface.fond, accent, 0.11) : eclaircir(principale, 0.93),
    filet: sombre ? melanger(surface.fond, accent, 0.27) : eclaircir(principale, 0.78),
    hausse, baisse, barre_hausse: barreHausse, barre_baisse: barreBaisse, bande_hausse: bandeHausse, bande_baisse: bandeBaisse,
  };
}

// Grossit tous les textes d'un mail. Les très grands titres grossissent deux fois moins.
function agrandir(page, facteur) {
  if (facteur === 1) return page;
  return page.replace(/font-size:(\d+)px/g, (tout, texte) => {
    const taille = Number(texte);
    const applique = taille >= 26 ? 1 + (facteur - 1) / 2 : facteur;
    return `font-size:${Math.floor(taille * applique + 0.5)}px`;
  });
}

// Garde les morceaux à montrer. Un morceau est entouré de <!--[nom--> et <!--nom]-->, et peut en contenir d'autres.
function choisirMorceaux(page, montrer) {
  let resultat = "";
  let position = 0;
  let caches = 0;
  const pile = [];
  for (const repere of page.matchAll(/<!--\[([^>]+?)-->|<!--([^>]+?)\]-->/g)) {
    if (!caches) resultat += page.slice(position, repere.index);
    position = repere.index + repere[0].length;
    if (repere[1] !== undefined) {
      const cache = !montrer(repere[1]);
      pile.push(cache);
      caches += cache ? 1 : 0;
    } else {
      caches -= pile.pop() ? 1 : 0;
    }
  }
  return resultat + (caches ? "" : page.slice(position));
}

if (typeof module !== "undefined") {
  module.exports = { melanger, eclaircir, rendreLisible, accentSurFondSombre, creerCouleurs, agrandir, choisirMorceaux };
}
