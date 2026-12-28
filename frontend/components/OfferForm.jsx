"use client";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import OfferCover from "./OfferCover";

export default function OfferForm({ initial, onSave, busy, error }) {
  const [f, setF] = useState(initial || { titre: "", description: "", localisation: "", type_contrat: "CDI", niveau: "confirmé", experience_min_annees: 0, competences: [] });
  const [catalog, setCatalog] = useState([]), [skill, setSkill] = useState(""), [image, setImage] = useState(initial?.image || null), [imgErr, setImgErr] = useState("");
  async function cover(e) {
    const file = e.target.files[0]; if (!file) return; setImgErr("");
    try { const form = new FormData(); form.append("fichier", file); setImage((await api(`/offres/${initial.id}/image`, { method: "POST", form })).image); } catch (err) { setImgErr(err.message); }
    e.target.value = "";
  }
  useEffect(() => { api("/competences").then(setCatalog).catch(() => {}); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const addSkill = () => {
    const nom = skill.trim();
    if (nom && !f.competences.some((c) => c.nom.toLowerCase() === nom.toLowerCase())) setF({ ...f, competences: [...f.competences, { nom, obligatoire: true }] });
    setSkill("");
  };
  const toggle = (nom) => setF({ ...f, competences: f.competences.map((c) => c.nom === nom ? { ...c, obligatoire: !c.obligatoire } : c) });
  const remove = (nom) => setF({ ...f, competences: f.competences.filter((c) => c.nom !== nom) });
  return (
    <form className="tag" onSubmit={(e) => { e.preventDefault(); onSave({ ...f, experience_min_annees: Number(f.experience_min_annees) }); }}>
      {initial?.id && (
        <div style={{ marginBottom: "1rem" }}>
          <label style={{ marginTop: 0 }}>Image d'en-tête de la carte</label>
          <div style={{ borderRadius: 16, overflow: "hidden", maxWidth: 420 }}><OfferCover offre={{ ...f, id: initial.id, image }} height={130} /></div>
          <div className="row" style={{ marginTop: ".6rem" }}>
            <label className="btn ghost small" style={{ margin: 0 }}>{image ? "Changer l'image" : "Ajouter une image"}<input type="file" accept="image/jpeg,image/png,image/webp" className="sr" onChange={cover} /></label>
            {image && <button type="button" className="btn ghost small" onClick={async () => { await api(`/offres/${initial.id}/image`, { method: "DELETE" }); setImage(null); }}>Revenir à l'illustration automatique</button>}
          </div>
          <small>JPG, PNG ou WebP, 3 Mo maximum. Sans image, une illustration adaptée au domaine du poste est générée.</small>
          {imgErr && <p className="error" role="alert">{imgErr}</p>}
        </div>)}
      <label htmlFor="titre">Intitulé du poste</label><input id="titre" required minLength={3} value={f.titre} onChange={set("titre")} />
      <label htmlFor="desc">Description</label><textarea id="desc" value={f.description} onChange={set("description")} />
      <div className="filters">
        <div><label htmlFor="loc">Localisation</label><input id="loc" value={f.localisation} onChange={set("localisation")} /></div>
        <div><label htmlFor="ct">Type de contrat</label><select id="ct" value={f.type_contrat} onChange={set("type_contrat")}>{["CDI", "CDD", "Stage", "Alternance", "Freelance"].map((x) => <option key={x}>{x}</option>)}</select></div>
        <div><label htmlFor="niv">Niveau</label><select id="niv" value={f.niveau} onChange={set("niveau")}>{["junior", "confirmé", "senior"].map((x) => <option key={x}>{x}</option>)}</select></div>
        <div><label htmlFor="exp">Années d'expérience minimum</label><input id="exp" type="number" min="0" max="40" value={f.experience_min_annees} onChange={set("experience_min_annees")} /></div>
      </div>
      <label htmlFor="sk">Compétences requises</label>
      <div className="row">
        <input id="sk" list="catalog" style={{ flex: 1 }} value={skill} placeholder="Python, PostgreSQL, Docker…" onChange={(e) => setSkill(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter") { e.preventDefault(); addSkill(); } }} />
        <datalist id="catalog">{catalog.map((c) => <option key={c.nom} value={c.nom} />)}</datalist>
        <button type="button" className="btn ghost small" onClick={addSkill}>Ajouter</button>
      </div>
      <ul className="chips">
        {f.competences.map((c) => (
          <li key={c.nom} className="chip" style={{ background: c.obligatoire ? "var(--flesh)" : "transparent" }}>
            {c.nom} <button type="button" className="link" onClick={() => toggle(c.nom)} title="Basculer entre obligatoire et optionnelle">{c.obligatoire ? "obligatoire" : "optionnelle"}</button>{" "}
            <button type="button" className="link" onClick={() => remove(c.nom)} aria-label={`Retirer ${c.nom}`}>retirer</button>
          </li>))}
      </ul>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="btn" disabled={busy}>Enregistrer</button>
    </form>
  );
}
