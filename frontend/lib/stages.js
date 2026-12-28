// Les cinq états d'une candidature, nommés comme les stades d'un insecte en cours de transformation.
export const STAGES = [
  { statut: "nouveau", stade: "Larve", note: "vient d'arriver" },
  { statut: "présélectionné", stade: "Chrysalide", note: "retenu pour la suite" },
  { statut: "entretien", stade: "Imago", note: "en entretien" },
  { statut: "rejeté", stade: "Fossile", note: "dossier clos" },
  { statut: "embauché", stade: "Envol", note: "recruté" },
];
export const stageOf = (s) => STAGES.find((x) => x.statut === s) || STAGES[0];
export const fmtDate = (iso) => new Date(iso).toLocaleDateString("fr-FR", { day: "numeric", month: "short", year: "numeric" });
