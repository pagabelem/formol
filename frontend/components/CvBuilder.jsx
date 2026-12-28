"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { api } from "@/lib/api";
import { ACCENTS, FONT_LABELS, PRESETS, SECTION_PRESETS, newId } from "@/lib/cvTemplates";
import CvPreview from "./CvPreview";
import RichEditor from "./RichEditor";

const Seg = ({ value, options, onChange, label }) => (
  <div className="seg" role="group" aria-label={label}>{options.map(([v, l]) => <button key={v} type="button" aria-pressed={value === v} onClick={() => onChange(v)}>{l}</button>)}</div>
);
const Color = ({ id, label, value, onChange, allowEmpty }) => (
  <div><label htmlFor={id}>{label}</label><div className="row"><input id={id} type="color" value={value || "#ffffff"} onChange={(e) => onChange(e.target.value)} />
    {allowEmpty && value && <button type="button" className="link" onClick={() => onChange("")}>automatique</button>}</div></div>
);

export default function CvBuilder({ initial, initialTitre = "Mon CV", cvId, profile }) {
  const router = useRouter();
  const [content, setContent] = useState(initial);
  const [titre, setTitre] = useState(initialTitre);
  const [tab, setTab] = useState("contenu"), [open, setOpen] = useState(initial.sections[0]?.id);
  const [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [preset, setPreset] = useState(SECTION_PRESETS[0]);
  const t = content.theme, designer = content.mode === "designer";
  const setTheme = (k, v) => setContent((c) => ({ ...c, theme: { ...c.theme, [k]: v } }));
  const setHeader = (k, v) => setContent((c) => ({ ...c, header: { ...c.header, [k]: v } }));
  const setSection = (id, patch) => setContent((c) => ({ ...c, sections: c.sections.map((s) => (s.id === id ? { ...s, ...patch } : s)) }));
  const setSectionStyle = (id, k, v) => setContent((c) => ({ ...c, sections: c.sections.map((s) => (s.id === id ? { ...s, style: { ...s.style, [k]: v } } : s)) }));
  const move = (id, d) => setContent((c) => {
    const a = [...c.sections], i = a.findIndex((s) => s.id === id), j = i + d;
    if (j < 0 || j >= a.length) return c;
    [a[i], a[j]] = [a[j], a[i]]; return { ...c, sections: a };
  });
  const remove = (id) => { if (confirm("Supprimer cette section et son contenu ?")) setContent((c) => ({ ...c, sections: c.sections.filter((s) => s.id !== id) })); };
  const add = (titre) => { const s = { id: newId(), titre, html: "", colonne: "main", style: { bg: "", border: "", color: "", card: null } }; setContent((c) => ({ ...c, sections: [...c.sections, s] })); setOpen(s.id); };

  async function uploadPhoto(e) {
    const f = e.target.files[0]; if (!f) return;
    try { const form = new FormData(); form.append("fichier", f); const p = await api("/me/photo", { method: "POST", form }); setHeader("photo", p.photo); }
    catch (err) { setError(err.message); }
  }
  async function save() {
    setBusy(true); setError(""); setMsg("");
    try {
      const body = { titre, contenu: content };
      const r = cvId ? await api(`/me/cvs/${cvId}/builder`, { method: "PUT", body }) : await api("/me/cvs/builder", { method: "POST", body });
      setMsg(r.nouvelle_version ? "Ce CV avait déjà été envoyé : une nouvelle version a été créée, l'ancienne reste intacte." : "CV enregistré. Il sera utilisé automatiquement pour vos prochaines candidatures.");
      if (!cvId || r.nouvelle_version) router.replace(`/mes-cv/${r.id}`);
    } catch (err) { setError(err.message); } finally { setBusy(false); }
  }

  return (
    <div className="builder">
      <div className="builder-panel">
        <div className="tag" style={{ padding: "1rem" }}>
          <label htmlFor="cvtitre" style={{ marginTop: 0 }}>Nom de ce CV</label>
          <input id="cvtitre" value={titre} onChange={(e) => setTitre(e.target.value)} maxLength={150} />
          <p style={{ margin: "1rem 0 .4rem", fontWeight: 600 }}>Comment voulez-vous créer votre CV ?</p>
          <Seg label="Mode" value={content.mode} onChange={(v) => setContent({ ...content, mode: v })} options={[["simple", "Je saisis, Formol met en page"], ["designer", "Je personnalise tout"]]} />
          <p className="muted" style={{ margin: ".5rem 0 0", fontSize: ".9rem" }}>{designer ? "Couleurs, fonds, bordures, cartes : vous contrôlez chaque détail." : "Vous écrivez, la mise en page est faite automatiquement. Vous pouvez changer de modèle à tout moment."}</p>
        </div>

        <div className="tabs" role="tablist"><button role="tab" aria-selected={tab === "contenu"} onClick={() => setTab("contenu")}>Contenu</button><button role="tab" aria-selected={tab === "design"} onClick={() => setTab("design")}>Design</button></div>

        {tab === "contenu" && (
          <>
            <div className="tag" style={{ padding: "1rem" }}>
              <h3>Mes coordonnées</h3>
              <div className="form-grid">
                {[["nom", "Nom complet"], ["titre", "Titre professionnel"], ["email", "Email"], ["telephone", "Téléphone"], ["ville", "Ville"]].map(([k, l]) => <div key={k}><label htmlFor={"h" + k}>{l}</label><input id={"h" + k} value={content.header[k]} onChange={(e) => setHeader(k, e.target.value)} /></div>)}
              </div>
              <label htmlFor="hliens">Liens (séparés par des virgules)</label>
              <input id="hliens" defaultValue={(content.header.liens || []).join(", ")} placeholder="linkedin.com/in/vous, github.com/vous" onBlur={(e) => setHeader("liens", e.target.value.split(",").map((x) => x.trim()).filter(Boolean))} />
              <label>Photo</label>
              <div className="row">
                {profile?.photo && <label className="checkline" style={{ margin: 0 }}><input type="checkbox" checked={!!content.header.photo} onChange={(e) => setHeader("photo", e.target.checked ? profile.photo : "")} />Afficher ma photo de profil</label>}
                <label className="btn ghost small" style={{ margin: 0 }}>{content.header.photo ? "Changer la photo" : "Ajouter une photo"}<input type="file" accept="image/jpeg,image/png,image/webp" onChange={uploadPhoto} className="sr" /></label>
              </div>
              <p className="muted" style={{ fontSize: ".85rem", margin: ".4rem 0 0" }}>La photo n'est jamais utilisée dans le calcul du score.</p>
            </div>

            <h3 style={{ margin: "1.2rem 0 .6rem" }}>Mes sections</h3>
            {content.sections.map((s, i) => (
              <div className="sec-card" key={s.id}>
                <div className="sec-head">
                  <button type="button" className="mini" onClick={() => setOpen(open === s.id ? null : s.id)} aria-expanded={open === s.id} aria-label={`${open === s.id ? "Replier" : "Ouvrir"} ${s.titre}`}>{open === s.id ? "−" : "+"}</button>
                  <input value={s.titre} onChange={(e) => setSection(s.id, { titre: e.target.value })} aria-label="Titre de la section" />
                  <button type="button" className="mini" onClick={() => move(s.id, -1)} disabled={i === 0} aria-label="Monter">↑</button>
                  <button type="button" className="mini" onClick={() => move(s.id, 1)} disabled={i === content.sections.length - 1} aria-label="Descendre">↓</button>
                  <button type="button" className="mini" onClick={() => remove(s.id)} aria-label="Supprimer la section">✕</button>
                </div>
                {open === s.id && (
                  <div className="sec-body">
                    <RichEditor key={s.id} value={s.html} onChange={(html) => setSection(s.id, { html })} placeholder={`Contenu de « ${s.titre} »…`} />
                    {t.template === "moderne" && <div style={{ marginTop: ".6rem" }}><Seg label="Colonne" value={s.colonne} onChange={(v) => setSection(s.id, { colonne: v })} options={[["main", "Colonne principale"], ["side", "Colonne latérale"]]} /></div>}
                    {designer && (
                      <details style={{ marginTop: ".8rem" }}><summary>Style de cette section</summary>
                        <div className="form-grid">
                          <Color id={"sb" + s.id} label="Fond" value={s.style.bg} allowEmpty onChange={(v) => setSectionStyle(s.id, "bg", v)} />
                          <Color id={"sbo" + s.id} label="Bordure" value={s.style.border} allowEmpty onChange={(v) => setSectionStyle(s.id, "border", v)} />
                          <Color id={"sc" + s.id} label="Texte" value={s.style.color} allowEmpty onChange={(v) => setSectionStyle(s.id, "color", v)} />
                        </div>
                        <label htmlFor={"scard" + s.id}>Mettre dans une carte arrondie</label>
                        <select id={"scard" + s.id} value={s.style.card === null ? "auto" : s.style.card ? "oui" : "non"} onChange={(e) => setSectionStyle(s.id, "card", e.target.value === "auto" ? null : e.target.value === "oui")}><option value="auto">Selon le style général</option><option value="oui">Oui</option><option value="non">Non</option></select>
                      </details>)}
                  </div>)}
              </div>))}
            <div className="row" style={{ marginTop: ".6rem" }}>
              <select aria-label="Type de section à ajouter" value={preset} onChange={(e) => setPreset(e.target.value)} style={{ flex: 1 }}>{SECTION_PRESETS.map((p) => <option key={p}>{p}</option>)}</select>
              <button type="button" className="btn ghost small" onClick={() => add(preset)}>Ajouter</button>
              <button type="button" className="btn ghost small" onClick={() => add("Nouvelle section")}>Section libre</button>
            </div>
          </>)}

        {tab === "design" && (
          <div className="tag" style={{ padding: "1rem" }}>
            <h3>Modèle</h3>
            <div className="seg">{Object.entries(PRESETS).map(([k, p]) => <button key={k} type="button" aria-pressed={t.template === k} onClick={() => setContent((c) => ({ ...c, theme: { ...p.theme, density: c.theme.density } }))} title={p.desc}>{p.label}</button>)}</div>
            <label>Couleur principale</label>
            <div className="swatches">{ACCENTS.map((a) => <button key={a} type="button" aria-label={`Couleur ${a}`} aria-pressed={t.accent === a} style={{ background: a }} onClick={() => setTheme("accent", a)} />)}</div>
            <label>Densité</label><Seg label="Densité" value={t.density} onChange={(v) => setTheme("density", v)} options={[["compact", "Compacte"], ["normal", "Normale"], ["airy", "Aérée"]]} />
            {!designer && <p className="muted" style={{ marginTop: "1rem" }}>Envie d'aller plus loin ? Passez en « Je personnalise tout » en haut du panneau.</p>}
            {designer && (
              <>
                <label>Police</label><Seg label="Police" value={t.font} onChange={(v) => setTheme("font", v)} options={Object.entries(FONT_LABELS)} />
                <label>Style des sections</label><Seg label="Style des sections" value={t.sectionStyle} onChange={(v) => setTheme("sectionStyle", v)} options={[["plain", "Simple"], ["card", "Cartes"], ["bordered", "Encadrées"], ["ribbon", "Bandeau"], ["tint", "Fond teinté"]]} />
                <div className="form-grid">
                  <Color id="d1" label="Fond de la page" value={t.pageBg} onChange={(v) => setTheme("pageBg", v)} />
                  <Color id="d2" label="Fond des sections" value={t.sectionBg} allowEmpty onChange={(v) => setTheme("sectionBg", v)} />
                  <Color id="d3" label="Couleur du texte" value={t.textColor} onChange={(v) => setTheme("textColor", v)} />
                  <Color id="d4" label="Couleur des titres" value={t.headingColor} allowEmpty onChange={(v) => setTheme("headingColor", v)} />
                  <Color id="d5" label="Couleur des bordures" value={t.borderColor} onChange={(v) => setTheme("borderColor", v)} />
                </div>
                <label htmlFor="rad">Arrondi des cartes : {t.radius} px</label><input id="rad" type="range" min="0" max="32" value={t.radius} onChange={(e) => setTheme("radius", Number(e.target.value))} />
                <label htmlFor="bw">Épaisseur des bordures : {t.borderWidth} px</label><input id="bw" type="range" min="0" max="6" value={t.borderWidth} onChange={(e) => setTheme("borderWidth", Number(e.target.value))} />
                <label>Forme de la photo</label><Seg label="Forme de la photo" value={t.photoShape} onChange={(v) => setTheme("photoShape", v)} options={[["round", "Ronde"], ["rounded", "Arrondie"], ["square", "Carrée"]]} />
              </>)}
          </div>)}

        {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
        <div className="row" style={{ position: "sticky", bottom: 0, background: "var(--formol)", padding: ".7rem 0" }}>
          <button className="btn" onClick={save} disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer le CV"}</button>
          <button className="btn ghost" type="button" onClick={() => window.print()}>Télécharger en PDF</button>
        </div>
        <p className="muted" style={{ fontSize: ".85rem" }}>Pour le PDF, choisissez « Enregistrer au format PDF » et cochez « Graphiques d'arrière-plan » dans la fenêtre d'impression.</p>
      </div>
      <div className="preview-wrap"><CvPreview content={content} /></div>
    </div>
  );
}
