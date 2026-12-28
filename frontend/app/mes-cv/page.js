"use client";
import Link from "next/link";
import { useEffect, useRef, useState } from "react";
import Guard from "@/components/Guard";
import { api, download } from "@/lib/api";
import { fmtDate } from "@/lib/stages";

const STATE = { terminee: ["analysé", "green"], en_cours: ["analyse en cours…", ""], en_attente: ["analyse en cours…", ""], erreur: ["analyse échouée", "red"] };

function Content() {
  const [cvs, setCvs] = useState(null), [error, setError] = useState(""), [msg, setMsg] = useState(""), [busy, setBusy] = useState(false);
  const fileRef = useRef(null);
  const load = () => api("/me/cvs").then(setCvs).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  useEffect(() => { if (cvs?.some((c) => c.analyse === "en_attente" || c.analyse === "en_cours")) { const t = setTimeout(load, 2500); return () => clearTimeout(t); } }, [cvs]);

  async function upload(e) {
    const f = e.target.files[0]; if (!f) return;
    setBusy(true); setError(""); setMsg("");
    try { const form = new FormData(); form.append("fichier", f); await api("/me/cvs", { method: "POST", form }); setMsg("CV ajouté à votre bibliothèque. Il sera proposé automatiquement quand vous postulerez."); await load(); }
    catch (err) { setError(err.message); } finally { setBusy(false); e.target.value = ""; }
  }
  async function remove(c) {
    if (!confirm(`Supprimer « ${c.titre} » de votre bibliothèque ?`)) return;
    try { const r = await api(`/me/cvs/${c.id}`, { method: "DELETE" }); setMsg(r.message); await load(); } catch (err) { setError(err.message); }
  }
  return (
    <>
      <div className="page-head"><div><h1>Mes CV</h1><p className="muted" style={{ margin: 0 }}>Tous vos CV restent ici. Le plus récent est proposé automatiquement quand vous postulez.</p></div>
        <div className="row">
          <input ref={fileRef} type="file" accept=".pdf,.docx" className="sr" onChange={upload} aria-label="Déposer un CV (PDF ou DOCX)" />
          <button className="btn ghost" onClick={() => fileRef.current.click()} disabled={busy}>{busy ? "Envoi…" : "Déposer un fichier"}</button>
          <Link href="/mes-cv/nouveau" className="btn">Créer un CV en ligne</Link></div></div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      {cvs?.length === 0 && <div className="tag"><h2>Aucun CV pour l'instant</h2><p>Déposez un PDF ou un DOCX, ou construisez votre CV directement ici avec des modèles prêts à l'emploi.</p></div>}
      <div className="grid">
        {cvs?.map((c) => { const [label, tone] = STATE[c.analyse] || STATE.en_attente; return (
          <article className="tag" key={c.id}>
            <div className="row between"><span className="badge">{c.source === "builder" ? "CV en ligne" : "Fichier"}</span>{c.par_defaut && <span className="badge green">Utilisé par défaut</span>}</div>
            <h3 style={{ marginTop: ".7rem" }}>{c.titre}</h3>
            <p className="muted" style={{ margin: 0 }}>Ajouté le {fmtDate(c.date)}</p>
            <p style={{ margin: ".5rem 0" }}><span className={`badge ${tone}`}>{label}</span> {c.analyse === "terminee" && <small>{c.nb_competences} compétences, {c.annees ?? 0} an(s) d'expérience</small>}</p>
            {c.nb_candidatures > 0 && <small>Utilisé pour {c.nb_candidatures} candidature(s)</small>}
            <div className="row" style={{ marginTop: ".9rem" }}>
              <Link className="btn small" href={`/mes-cv/${c.id}`}>{c.source === "builder" ? "Modifier" : "Ouvrir"}</Link>
              {c.source !== "builder" && <Link className="btn ghost small" href={`/mes-cv/nouveau?depuis=${c.id}`}>Modifier dans l'éditeur</Link>}
              {c.a_fichier && <button className="btn ghost small" onClick={() => download(`/me/cvs/${c.id}/fichier`, c.fichier).catch((e) => setError(e.message))}>Télécharger</button>}
              <button className="btn ghost small" onClick={() => remove(c)}>Supprimer</button>
            </div>
          </article>); })}
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat"]}><Content /></Guard>; }
