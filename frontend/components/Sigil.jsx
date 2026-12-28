// Sceau unique par candidature, dessiné à partir de ses compétences (déterministe, aucune donnée identifiante).
// Pointes = compétences reconnues. Anneau extérieur ouvert = compétences obligatoires manquantes.
const CATS = ["Langages", "Backend", "Frontend", "Données", "IA et data science", "DevOps et cloud", "Outils et méthodes", "Compétences transverses"];
const hash = (s) => { let h = 2166136261; for (const c of s) h = Math.imul(h ^ c.charCodeAt(0), 16777619); return (h >>> 0) / 4294967295; };

export default function Sigil({ skills = [], missing = 0, size = 120, seed = "" }) {
  const pts = skills.slice(0, 18).map((sk) => {
    const s = sk.nom ?? String(sk);
    const a = hash(s + "a") * Math.PI * 2, cat = Math.max(0, CATS.indexOf(sk.categorie));
    const r = 22 + (cat / 8) * 20 + hash(s) * 10;
    return [60 + Math.cos(a) * r, 60 + Math.sin(a) * r, a];
  }).sort((p, q) => p[2] - q[2]);
  const poly = pts.map((p) => p.slice(0, 2).join(",")).join(" ");
  const ring = 2 * Math.PI * 54, gaps = Math.min(missing, 8);
  const dash = gaps ? `${ring / (gaps * 2) - 5} 10` : "none";
  return (
    <svg width={size} height={size} viewBox="0 0 120 120" role="img" aria-label={`Sceau : ${skills.length} compétences, ${missing} manquantes`}>
      <circle cx="60" cy="60" r="54" fill="none" stroke="var(--ink)" strokeWidth="2.5" strokeDasharray={dash} transform={`rotate(${hash(seed) * 360} 60 60)`} />
      <circle cx="60" cy="60" r="47" fill="none" stroke="var(--ink)" strokeWidth="0.8" />
      {pts.length > 2 && <polygon points={poly} fill="var(--flesh)" fillOpacity=".55" stroke="var(--ink)" strokeWidth="1.6" strokeLinejoin="round" />}
      {pts.map((p, i) => <line key={i} x1="60" y1="60" x2={p[0]} y2={p[1]} stroke="var(--ink)" strokeWidth=".7" />)}
      {pts.map((p, i) => <circle key={"c" + i} cx={p[0]} cy={p[1]} r="2.6" fill="var(--ink)" />)}
      <circle cx="60" cy="60" r="4.5" fill="var(--paper)" stroke="var(--ink)" strokeWidth="1.6" />
    </svg>
  );
}
