// Une fausse base d'artefact, pour tester le tableau de bord hors de Claude.
// Elle imite claude.use("db") : doc().get/set/delete/onSnapshot et collection().orderBy().limit().get/onSnapshot.
// Et claude.use("sample"), si REPONSES_DE_CLAUDE est défini : chaque demande reçoit la réponse suivante de la liste.
// Et claude.use("mcp") et claude.use("artifact"), si CONNECTEURS est vrai : les appels sont notés dans APPELS, la page
// publiée dans PAGE_PUBLIEE. REFUS = { update_trigger: { code, message } } fait échouer un outil.
{
  const contenu = new Map(Object.entries(globalThis.CONTENU_INITIAL ?? {}));
  const ecoutes = [];
  const figer = (objet) => (objet === undefined ? undefined : Object.freeze(JSON.parse(JSON.stringify(objet))));
  const instantane = (chemin) => ({
    id: chemin.split("/").pop(), exists: contenu.has(chemin), data: () => figer(contenu.get(chemin)),
    metadata: { fromCache: false, hasPendingWrites: false },
  });
  const prevenir = () => { for (const ecoute of ecoutes) ecoute(); };
  const requete = (nom, champ, sens, nombre) => ({
    orderBy: (c, s = "asc") => requete(nom, c, s, nombre),
    limit: (n) => requete(nom, champ, sens, n),
    async get() {
      await new Promise((r) => setTimeout(r, 5));
      const docs = [...contenu.keys()].filter((c) => c.startsWith(`${nom}/`)).sort().slice(0, nombre).map(instantane);
      return { docs, size: docs.length, empty: !docs.length, metadata: { fromCache: false, hasPendingWrites: false } };
    },
    onSnapshot(suivant) {
      const emettre = () => {
        const chemins = [...contenu.keys()].filter((c) => c.startsWith(`${nom}/`));
        if (champ) chemins.sort((a, b) => (contenu.get(a)[champ] < contenu.get(b)[champ] ? -1 : 1) * (sens === "desc" ? -1 : 1));
        suivant({ docs: chemins.slice(0, nombre).map(instantane), metadata: { fromCache: false, hasPendingWrites: false } });
      };
      ecoutes.push(emettre);
      setTimeout(emettre, 30);
      return () => {};
    },
  });
  const base = {
    doc: (chemin) => ({
      async get() { await new Promise((r) => setTimeout(r, 20)); return instantane(chemin); },
      async set(objet) {
        await new Promise((r) => setTimeout(r, 40));
        if (globalThis.PANNE) throw { code: "unavailable", message: "panne simulée" };
        contenu.set(chemin, JSON.parse(JSON.stringify(objet)));
        prevenir();
      },
      async update(champs) {
        await new Promise((r) => setTimeout(r, 20));
        if (!contenu.has(chemin)) throw { code: "not_found", message: "document absent" };
        contenu.set(chemin, { ...contenu.get(chemin), ...JSON.parse(JSON.stringify(champs)) });
        prevenir();
      },
      async delete() {
        if (globalThis.TROP_DE_DEMANDES > 0) { globalThis.TROP_DE_DEMANDES -= 1; throw { code: "resource_exhausted", message: "trop vite" }; }
        contenu.delete(chemin);
        prevenir();
      },
      onSnapshot(suivant) {
        let dernier;
        const emettre = () => {
          const actuel = JSON.stringify(contenu.get(chemin) ?? null);
          if (actuel === dernier) return;
          dernier = actuel;
          suivant(instantane(chemin));
        };
        ecoutes.push(emettre);
        setTimeout(emettre, globalThis.LENTEUR ?? 30);
        return () => {};
      },
    }),
    collection: (nom) => requete(nom),
  };
  globalThis.BASE = contenu;
  globalThis.ECRIRE_DEPUIS_L_IA = (chemin, objet) => { contenu.set(chemin, objet); prevenir(); };
  globalThis.DEMANDES = [];
  const lecteur = async () => { throw new Error("la page doit demander du JSON"); };
  lecteur.limits = async () => ({ maxPromptBytes: 262144, images: { maxCount: 4, maxInputBytes: 2e7, mediaTypes: ["image/png"] } });
  lecteur.json = async (consigne, options = {}) => {
    globalThis.DEMANDES.push({ consigne, images: options.images?.length ?? 0 });
    await new Promise((r) => setTimeout(r, 30));
    const reponse = globalThis.REPONSES_DE_CLAUDE.shift();
    if (!reponse || reponse.code) throw reponse ?? new Error("plus de réponse prévue");
    return JSON.parse(JSON.stringify(reponse));
  };
  globalThis.APPELS = [];
  const outils = {
    async callTool(server, tool, input) {
      globalThis.APPELS.push(JSON.parse(JSON.stringify({ server, tool, input })));
      await new Promise((r) => setTimeout(r, 40));
      const refus = globalThis.REFUS?.[tool];
      if (refus && !input.ask_owner) throw refus;
      return { payload: { trigger: { id: input.trigger_id } } };
    },
  };
  const artefact = {
    async publish(html) {
      await new Promise((r) => setTimeout(r, 40));
      if (globalThis.REFUS?.publish) throw globalThis.REFUS.publish;
      globalThis.PAGE_PUBLIEE = html;
      return { version: "nouvelle" };
    },
  };
  globalThis.claude = { use: async (nom) => ({
    db: base, sample: globalThis.REPONSES_DE_CLAUDE ? lecteur : null,
    mcp: globalThis.CONNECTEURS ? outils : null, artifact: globalThis.CONNECTEURS ? artefact : null,
  })[nom] ?? null };
}
