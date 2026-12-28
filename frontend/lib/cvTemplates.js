export const FONTS = {
  sans: "'Hanken Grotesk', system-ui, sans-serif",
  serif: "Georgia, 'Times New Roman', serif",
  mono: "ui-monospace, 'SF Mono', Menlo, monospace",
  display: "'Bricolage Grotesque', 'Hanken Grotesk', sans-serif",
};
export const FONT_LABELS = { sans: "Moderne", serif: "Classique", mono: "Technique", display: "Expressif" };

const base = { textColor: "#16122B", headingColor: "", pageBg: "#FFFFFF", sectionBg: "", font: "sans", sectionStyle: "plain", radius: 14, borderColor: "#E3DFF2", borderWidth: 1, density: "normal", photoShape: "round" };
export const PRESETS = {
  cabinet: { label: "Cabinet", desc: "Net et chaleureux", theme: { ...base, template: "cabinet", accent: "#5B3DF5" } },
  sobre: { label: "Sobre", desc: "Classique, centré", theme: { ...base, template: "sobre", accent: "#1F2937", font: "serif", radius: 0, photoShape: "square" } },
  moderne: { label: "Moderne", desc: "Colonne latérale", theme: { ...base, template: "moderne", accent: "#0F766E" } },
  carte: { label: "Cartes", desc: "Sections en cartes", theme: { ...base, template: "carte", accent: "#E11D74", sectionStyle: "card", sectionBg: "#FFF5F9", borderColor: "#F9C6DA", radius: 18 } },
  encre: { label: "Encre", desc: "Contrasté, éditorial", theme: { ...base, template: "encre", accent: "#F59E0B", font: "display", sectionStyle: "ribbon", radius: 8, photoShape: "rounded" } },
};
export const ACCENTS = ["#5B3DF5", "#0F766E", "#E11D74", "#F59E0B", "#1D4ED8", "#111827", "#DC2626", "#059669"];
export const SECTION_PRESETS = ["Profil", "Expérience professionnelle", "Stage", "Formation", "Compétences techniques", "Compétences comportementales", "Langues", "Certifications", "Projets", "Centres d'intérêt", "Hobbies"];

export const newId = () => Math.random().toString(36).slice(2, 10);
export const stripHtml = (h) => (h || "").replace(/<[^>]*>/g, " ").replace(/&nbsp;/g, " ").trim();

export function defaultContent(profile = {}) {
  const sec = (titre, colonne = "main") => ({ id: newId(), titre, html: "", colonne, style: { bg: "", border: "", color: "", card: null } });
  return {
    version: 1, mode: "simple", theme: { ...PRESETS.cabinet.theme },
    header: { nom: profile.nom || "", titre: profile.titre || "", email: profile.email || "", telephone: profile.telephone || "", ville: profile.ville || "", liens: [], photo: "" },
    sections: [sec("Profil"), sec("Expérience professionnelle"), sec("Formation"), sec("Compétences techniques", "side"), sec("Langues", "side"), sec("Hobbies", "side")],
  };
}
