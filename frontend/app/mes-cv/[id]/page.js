"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useRef, useState } from "react";
import CvBuilder from "@/components/CvBuilder";
import Guard from "@/components/Guard";
import { api, download } from "@/lib/api";
import { fmtDate } from "@/lib/stages";

function Content() {
  const { id } = useParams(), router = useRouter(), fileRef = useRef(null);
  const [cv, setCv] = useState(null), [profile, setProfile] = useState(null), [error, setError] = useState(""), [msg, setMsg] = useState(""), [titre, setTitre] = useState("");
  useEffect(() => {
    setCv(null);
    Promise.all([api(`/me/cvs/${id}`), api("/me/profil")]).then(([c, p]) => { setCv(c); setProfile(p); setTitre(c.titre); }).catch((e) => setError(e.message));
  }, [id]);
  if (!cv) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;

  if (cv.source === "builder" && cv.builder)
    return <><div className="page-head"><div><h1>Modifier mon CV</h1><p className="muted" style={{ margin: 0 }}><Link href="/mes-cv">Retour à mes CV</Link></p></div></div>
      <CvBuilder key={cv.id} initial={cv.builder} initialTitre={cv.titre} cvId={cv.id} profile={profile} /></>;

  async function newVersion(e) {
    const f = e.target.files[0]; if (!f) return; setError("");
    try { const form = new FormData(); form.append("fichier", f); form.append("titre", titre); const n = await api("/me/cvs", { method: "POST", form }); router.push(`/mes-cv/${n.id}`); }
    catch (err) { setError(err.message); }
  }
  return (
    <>
      <div className="page-head"><div><h1>{cv.titre}</h1><p className="muted" style={{ margin: 0 }}><Link href="/mes-cv">Retour à mes CV</Link>, ajouté le {fmtDate(cv.date)}</p></div></div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section className="tag">
          <h2>Ce CV</h2>
          <label htmlFor="t" style={{ marginTop: 0 }}>Nom du CV</label>
          <div className="row"><input id="t" value={titre} onChange={(e) => setTitre(e.target.value)} style={{ flex: 1 }} />
            <button className="btn ghost small" onClick={() => api(`/me/cvs/${id}`, { method: "PATCH", body: { titre } }).then(() => setMsg("Nom modifié.")).catch((e) => setError(e.message))}>Renommer</button></div>
          <h3 style={{ marginTop: "1.4rem" }}>Mettre à jour ce CV</h3>
          <p>Déposez un nouveau fichier, ou retouchez ce CV directement dans l'éditeur (mise en page, couleurs, sections). Le résultat devient votre CV le plus récent et sera utilisé par défaut. <b>Les anciennes versions restent disponibles.</b></p>
          <input ref={fileRef} type="file" accept=".pdf,.docx" className="sr" onChange={newVersion} aria-label="Nouvelle version du CV" />
          <div className="row"><button className="btn" onClick={() => fileRef.current.click()}>Déposer une nouvelle version</button>
            <button className="btn ghost" onClick={() => router.push(`/mes-cv/nouveau?depuis=${id}`)}>Modifier dans l'éditeur</button>
            {cv.a_fichier && <button className="btn ghost" onClick={() => download(`/me/cvs/${id}/fichier`, cv.fichier)}>Télécharger l'original</button>}</div>
        </section>
        <section className="tag">
          <h2>Ce que Formol a compris</h2>
          {cv.analyse !== "terminee" ? <p className="muted">{cv.analyse === "erreur" ? `Analyse échouée : ${cv.erreur}` : "Analyse en cours, revenez dans quelques secondes."}</p> : <>
            <p>{cv.donnees?.annees_experience ?? 0} an(s) d'expérience cumulée.</p>
            <h3>Compétences reconnues</h3><ul className="chips">{cv.competences.map((c) => <li className="chip" key={c.nom}>{c.nom}</li>)}</ul>
            <p className="muted">Une compétence manque ? Ajoutez-la clairement dans votre CV, par exemple dans une section « Compétences ».</p></>}
        </section>
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat"]}><Content /></Guard>; }
