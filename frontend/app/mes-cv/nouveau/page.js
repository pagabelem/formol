"use client";
import { useEffect, useState } from "react";
import CvBuilder from "@/components/CvBuilder";
import Guard from "@/components/Guard";
import { api } from "@/lib/api";
import { defaultContent } from "@/lib/cvTemplates";
import { fmtDate } from "@/lib/stages";

function Content() {
  const [profile, setProfile] = useState(null), [files, setFiles] = useState([]), [draft, setDraft] = useState(null);
  const [pick, setPick] = useState(""), [error, setError] = useState(""), [loading, setLoading] = useState(true), [busy, setBusy] = useState(false);

  async function importFrom(id) {
    setBusy(true); setError("");
    try {
      const r = await api(`/me/cvs/${id}/vers-editeur`, { method: "POST" });
      setDraft({ content: r.contenu, titre: r.titre, note: r.avertissement });
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  useEffect(() => {
    const depuis = new URLSearchParams(window.location.search).get("depuis");
    Promise.all([api("/me/profil"), api("/me/cvs")]).then(async ([p, list]) => {
      setProfile(p);
      const uploaded = list.filter((c) => c.source !== "builder");
      setFiles(uploaded); setPick(String(uploaded[0]?.id || ""));
      if (depuis) await importFrom(depuis);
    }).catch((e) => setError(e.message)).finally(() => setLoading(false));
  }, []);

  if (loading) return <p className="muted">Préparation de l'éditeur…</p>;
  if (!profile) return <p className="error">{error}</p>;
  const startImport = () => { if (!draft || confirm("Remplacer le contenu actuel de l'éditeur par ce CV importé ?")) importFrom(pick); };
  return (
    <>
      <div className="page-head"><h1>{draft ? "Modifier mon CV dans l'éditeur" : "Créer mon CV en ligne"}</h1></div>
      {error && <p className="error" role="alert">{error}</p>}
      {draft?.note && <p className="ok-msg" role="status">{draft.note}</p>}
      {files.length > 0 && (
        <section className="tag" style={{ padding: "1rem 1.2rem" }}>
          <div className="row between">
            <div><b>Partir d'un CV que vous avez déjà ?</b><br /><small>Formol en reprend les expériences, formations, compétences et langues pour que vous les retouchiez ici. Le fichier d'origine reste inchangé.</small></div>
            <div className="row">
              <select aria-label="CV à importer" value={pick} onChange={(e) => setPick(e.target.value)} style={{ width: 260 }}>{files.map((c) => <option key={c.id} value={c.id}>{c.titre} ({fmtDate(c.date)})</option>)}</select>
              <button className="btn ghost" onClick={startImport} disabled={busy || !pick}>{busy ? "Conversion…" : "Importer dans l'éditeur"}</button>
            </div>
          </div>
        </section>)}
      <CvBuilder key={draft ? "importe-" + draft.titre : "vide"} initial={draft?.content || defaultContent(profile)} initialTitre={draft?.titre || "Mon CV"} profile={profile} />
    </>
  );
}
export default function Page() { return <Guard roles={["candidat"]}><Content /></Guard>; }
