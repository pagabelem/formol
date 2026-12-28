import { API } from "@/lib/api";

// Image d'en-tête d'une carte d'offre : image téléversée par le recruteur, sinon couverture illustrée générée
// (palette et pictogramme selon le domaine de l'offre, motif propre à chaque offre).
const THEMES = {
  code: { g: ["#4B2EE6", "#8F79FF"], dot: "#CDF542", icon: "M14 20l-8 8 8 8M34 20l8 8-8 8M28 14l-8 28" },
  web: { g: ["#D61A6C", "#FF8AB0"], dot: "#FFE27A", icon: "M8 16h40v28H8zM8 24h40M14 20h2M20 20h2M18 32h20M18 38h12" },
  data: { g: ["#0B6E66", "#2DD4BF"], dot: "#E8F9B8", icon: "M10 44V28M22 44V16M34 44V24M46 44V10M6 46h44" },
  ia: { g: ["#6D28D9", "#C084FC"], dot: "#CDF542", icon: "M12 14a4 4 0 100 .1M44 14a4 4 0 100 .1M28 28a4 4 0 100 .1M12 42a4 4 0 100 .1M44 42a4 4 0 100 .1M15 16l10 9M41 16l-10 9M15 40l10-9M41 40l-10-9" },
  devops: { g: ["#1D4ED8", "#7DB4FF"], dot: "#CDF542", icon: "M16 40a9 9 0 010-18 12 12 0 0123-3 9 9 0 011 18zM24 32l4 4 8-8" },
  gestion: { g: ["#E08A00", "#FFD166"], dot: "#16122B", icon: "M8 12h12v32H8zM24 12h12v20H24zM40 12h12v26H40z" },
};
const CAT_THEME = { "Langages": "code", "Backend": "code", "Frontend": "web", "Données": "data", "IA et data science": "ia", "DevOps et cloud": "devops", "Outils et méthodes": "gestion", "Compétences transverses": "gestion" };

export function themeOf(o) {
  const t = (o.titre || "").toLowerCase();
  if (/data|donn[ée]e|bi\b/.test(t)) return "data";
  if (/devops|cloud|sre|infra/.test(t)) return "devops";
  if (/front|react|vue|angular|web|ux|ui/.test(t)) return "web";
  if (/\bia\b|machine|nlp|ml\b|intelligence/.test(t)) return "ia";
  if (/chef|projet|manager|product|scrum/.test(t)) return "gestion";
  const count = {};
  (o.competences || []).forEach((c) => { const k = CAT_THEME[c.categorie]; if (k) count[k] = (count[k] || 0) + 1; });
  return Object.entries(count).sort((a, b) => b[1] - a[1])[0]?.[0] || "code";
}

const rand = (seed) => { let a = (seed * 2654435761) >>> 0; return () => { a = (a + 0x6d2b79f5) >>> 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t ^= t + Math.imul(t ^ (t >>> 7), 61 | t); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; };

export default function OfferCover({ offre, height = 150, children }) {
  const wrap = { position: "relative", height, overflow: "hidden", background: "#2a1c6e" };
  if (offre.image) {
    return (
      <div className="offer-cover" style={wrap}>
        <img src={`${API}${offre.image}`} alt="" style={{ width: "100%", height: "100%", objectFit: "cover", display: "block" }} />
        <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(22,18,43,0) 45%, rgba(22,18,43,.65))" }} />
        {children}
      </div>
    );
  }
  const key = themeOf(offre), th = THEMES[key], r = rand(Number(offre.id) || offre.titre?.length || 1), gid = `g${offre.id || 0}${key}`;
  const blobs = Array.from({ length: 4 }, () => ({ x: r() * 400, y: r() * 160, s: 40 + r() * 90, o: 0.12 + r() * 0.18 }));
  const dots = Array.from({ length: 14 }, () => ({ x: 10 + r() * 380, y: 10 + r() * 140, s: 2 + r() * 4 }));
  return (
    <div className="offer-cover" style={wrap}>
      <svg viewBox="0 0 400 160" preserveAspectRatio="xMidYMid slice" width="100%" height="100%" aria-hidden="true" style={{ display: "block" }}>
        <defs><linearGradient id={gid} x1="0" y1="0" x2="1" y2="1"><stop offset="0" stopColor={th.g[0]} /><stop offset="1" stopColor={th.g[1]} /></linearGradient></defs>
        <rect width="400" height="160" fill={`url(#${gid})`} />
        {blobs.map((b, i) => <circle key={i} cx={b.x} cy={b.y} r={b.s} fill="#fff" opacity={b.o} />)}
        {dots.map((d, i) => <circle key={"d" + i} cx={d.x} cy={d.y} r={d.s} fill={th.dot} opacity=".85" />)}
        <g transform="translate(262 38) scale(1.7)" fill="none" stroke="#fff" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round" opacity=".92"><path d={th.icon} /></g>
      </svg>
      <div style={{ position: "absolute", inset: 0, background: "linear-gradient(180deg, rgba(22,18,43,0) 55%, rgba(22,18,43,.45))" }} />
      {children}
    </div>
  );
}
