"use client";
import { useEffect, useRef, useState } from "react";
import { API } from "@/lib/api";
import { FONTS, stripHtml } from "@/lib/cvTemplates";

const alpha = (hex, a = "14") => (/^#[0-9a-fA-F]{6}$/.test(hex) ? hex + a : "#f4f2fb");

function Section({ s, t, dark = false }) {
  const o = s.style || {};
  const dens = { compact: 0.7, normal: 1, airy: 1.35 }[t.density] || 1;
  const head = dark ? "#ffffff" : t.headingColor || t.accent;
  const isCard = o.card ?? (t.sectionStyle === "card" || t.sectionStyle === "bordered");
  const tinted = t.sectionStyle === "tint" || t.sectionStyle === "card";
  const bg = o.bg || (!dark && tinted ? t.sectionBg || alpha(t.accent) : "");
  const bordered = !dark && (o.border || t.sectionStyle === "bordered" || t.sectionStyle === "card");
  const box = {
    background: bg || undefined, borderRadius: isCard || bg ? t.radius : 0, padding: isCard || bg || bordered ? `${13 * dens}px ${17 * dens}px` : 0,
    border: bordered ? `${t.borderWidth || 1}px solid ${o.border || t.borderColor}` : undefined, marginBottom: 15 * dens, color: o.color || undefined,
  };
  const ribbon = t.sectionStyle === "ribbon" && !dark;
  const title = ribbon
    ? { display: "inline-block", background: t.accent, color: "#fff", padding: "3px 13px", borderRadius: t.radius, fontSize: 13, fontWeight: 700, margin: "0 0 8px" }
    : { color: head, fontSize: 15, fontWeight: 700, margin: "0 0 6px", paddingLeft: 9, borderLeft: `4px solid ${dark ? "rgba(255,255,255,.6)" : t.accent}` };
  return (
    <section style={box}>
      <h3 style={title}>{s.titre}</h3>
      <div style={{ fontSize: 13.2, lineHeight: 1.55 }} dangerouslySetInnerHTML={{ __html: s.html }} />
    </section>
  );
}

function Photo({ src, t, size }) {
  if (!src) return null;
  const radius = t.photoShape === "round" ? "50%" : t.photoShape === "rounded" ? 18 : 0;
  return <img src={`${API}${src}`} alt="" style={{ width: size, height: size, objectFit: "cover", borderRadius: radius, flex: "none" }} />;
}

export function CvDocument({ content }) {
  const { theme: t, header: h } = content;
  const sections = content.sections.filter((s) => stripHtml(s.html));
  const contacts = [h.email, h.telephone, h.ville, ...(h.liens || [])].filter(Boolean);
  const dens = { compact: 0.7, normal: 1, airy: 1.35 }[t.density] || 1;
  const page = { fontFamily: FONTS[t.font] || FONTS.sans, color: t.textColor, background: t.pageBg };
  const name = (color) => <div style={{ fontSize: 33, fontWeight: 800, lineHeight: 1.1, color }}>{h.nom || "Votre nom"}</div>;

  if (t.template === "moderne") {
    const side = sections.filter((s) => s.colonne === "side"), main = sections.filter((s) => s.colonne !== "side");
    return (
      <div className="cv-page" style={{ ...page, display: "grid", gridTemplateColumns: "250px 1fr" }}>
        <aside style={{ background: t.accent, color: "#fff", padding: `${30 * dens}px 22px`, fontSize: 12.5 }}>
          <Photo src={h.photo} t={t} size={120} />
          <div style={{ fontSize: 24, fontWeight: 800, lineHeight: 1.1, margin: "16px 0 4px" }}>{h.nom || "Votre nom"}</div>
          <div style={{ opacity: .9, marginBottom: 14 }}>{h.titre}</div>
          {contacts.map((c) => <div key={c} style={{ marginBottom: 4, overflowWrap: "anywhere" }}>{c}</div>)}
          <div style={{ marginTop: 20 }}>{side.map((s) => <Section key={s.id} s={s} t={t} dark />)}</div>
        </aside>
        <div style={{ padding: `${32 * dens}px 30px` }}>{main.map((s) => <Section key={s.id} s={s} t={t} />)}{main.length === 0 && <p style={{ opacity: .5 }}>Remplissez vos sections : elles apparaîtront ici.</p>}</div>
      </div>
    );
  }
  const body = <div style={{ padding: `${24 * dens}px 38px ${36 * dens}px` }}>{sections.map((s) => <Section key={s.id} s={s} t={t} />)}{sections.length === 0 && <p style={{ opacity: .5 }}>Remplissez vos sections : elles apparaîtront ici.</p>}</div>;
  const contactLine = <div style={{ fontSize: 12.5, marginTop: 8, display: "flex", flexWrap: "wrap", gap: "2px 16px" }}>{contacts.map((c) => <span key={c}>{c}</span>)}</div>;

  if (t.template === "sobre") return (
    <div className="cv-page" style={page}>
      <header style={{ textAlign: "center", padding: `${30 * dens}px 38px 14px`, borderBottom: `2px solid ${t.accent}`, margin: "0 38px" }}>
        {h.photo && <div style={{ display: "flex", justifyContent: "center", marginBottom: 10 }}><Photo src={h.photo} t={t} size={92} /></div>}
        {name(t.headingColor || t.accent)}<div style={{ fontSize: 15, marginTop: 4 }}>{h.titre}</div>
        <div style={{ fontSize: 12.5, marginTop: 8 }}>{contacts.join("  |  ")}</div>
      </header>{body}
    </div>);
  if (t.template === "carte") return (
    <div className="cv-page" style={page}>
      <header style={{ background: t.accent, color: "#fff", padding: `${30 * dens}px 38px`, display: "flex", alignItems: "center", gap: 22, justifyContent: "space-between" }}>
        <div>{name("#fff")}<div style={{ fontSize: 15, opacity: .92, marginTop: 4 }}>{h.titre}</div>{contactLine}</div><Photo src={h.photo} t={t} size={104} />
      </header>{body}
    </div>);
  if (t.template === "encre") return (
    <div className="cv-page" style={page}>
      <header style={{ background: "#16122B", color: "#fff", padding: `${30 * dens}px 38px 22px`, borderBottom: `6px solid ${t.accent}`, display: "flex", gap: 22, alignItems: "center" }}>
        <Photo src={h.photo} t={t} size={100} /><div>{name("#fff")}<div style={{ fontSize: 16, color: t.accent, fontWeight: 700, marginTop: 4 }}>{h.titre}</div>{contactLine}</div>
      </header>{body}
    </div>);
  return (   // cabinet
    <div className="cv-page" style={page}>
      <header style={{ display: "flex", alignItems: "center", gap: 22, padding: `${30 * dens}px 38px 18px`, margin: "0 0 4px", borderBottom: `4px solid ${t.accent}` }}>
        <Photo src={h.photo} t={t} size={98} /><div>{name(t.headingColor || t.textColor)}<div style={{ fontSize: 16, color: t.accent, fontWeight: 700, marginTop: 3 }}>{h.titre}</div>{contactLine}</div>
      </header>{body}
    </div>);
}

// Adapte la feuille A4 (794 px) à la largeur disponible, sans déformer la mise en page.
export default function CvPreview({ content }) {
  const wrap = useRef(null), inner = useRef(null);
  const [scale, setScale] = useState(1), [h, setH] = useState(1123);
  useEffect(() => {
    const ro = new ResizeObserver(() => { if (wrap.current) setScale(Math.min(1, wrap.current.clientWidth / 794)); if (inner.current) setH(inner.current.offsetHeight); });
    ro.observe(wrap.current); ro.observe(inner.current);
    return () => ro.disconnect();
  }, []);
  return (
    <div ref={wrap} style={{ width: "100%" }}>
      <div style={{ height: h * scale }}>
        <div ref={inner} className="fit" style={{ transform: `scale(${scale})`, width: 794 }}><CvDocument content={content} /></div>
      </div>
    </div>
  );
}
