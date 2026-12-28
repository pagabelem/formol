"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Guard from "@/components/Guard";
import Mercury from "@/components/Mercury";
import Sigil from "@/components/Sigil";
import CvPreview from "@/components/CvPreview";
import InterviewPanel from "@/components/InterviewPanel";
import StatusModal from "@/components/StatusModal";
import { api, download } from "@/lib/api";
import { STAGES, fmtDate, stageOf } from "@/lib/stages";

const PARTS = [["semantique", "Sens du texte", "40 %"], ["competences", "Compétences", "40 %"], ["experience", "Expérience", "20 %"]];

function Content() {
  const { id } = useParams(), router = useRouter();
  const [d, setD] = useState(null), [error, setError] = useState(""), [proof, setProof] = useState(null), [reveal, setReveal] = useState(false), [pending, setPending] = useState(null), [toast, setToast] = useState("");
  const load = () => api(`/candidatures/${id}`).then(setD).catch((e) => setError(e.message));
  useEffect(() => { load(); }, [id]);
  useEffect(() => { if (d && d.analyse !== "terminee" && d.analyse !== "erreur") { const t = setTimeout(load, 2500); return () => clearTimeout(t); } }, [d]);

  const confirmStatus = async (message, notifier) => {
    try { const r = await api(`/candidatures/${id}/statut`, { method: "PATCH", body: { statut: pending.statut, message, notifier } }); setToast(r.email_info); setTimeout(() => setToast(""), 6000); await load(); }
    catch (e) { setError(e.message); }
    setPending(null);
  };
  const erase = async () => {
    if (!confirm("Effacer ce candidat et toutes ses données ? Cette action est définitive.")) return;
    await api(`/candidatures/${id}/candidat`, { method: "DELETE" }); router.push(`/recruteur/offres/${d.offre.id}`);
  };
  if (!d) return error ? <p className="error">{error}</p> : <p className="muted">Ouverture du bocal…</p>;
  const ex = d.explication || {}, data = d.donnees || {}, byCat = {};
  (data.competences || []).forEach((s) => (byCat[s.categorie] ||= []).push(s.nom));
  return (
    <div className={reveal ? "reveal" : ""}>
      <p><Link href={`/recruteur/offres/${d.offre.id}`}>Retour à l'offre : {d.offre.titre}</Link></p>
      {toast && <p className="ok-msg" role="status">{toast}</p>}
      {error && <p className="error" role="alert">{error}</p>}
      <div className="cols">
        <section className="tag">
          <div className="row between">
            <div><h1 style={{ fontSize: "clamp(1.8rem,3.4vw,2.6rem)", marginBottom: ".1em" }}>Spécimen n° {d.numero}</h1>
              <p style={{ margin: 0 }}><span className="blind-name">{d.candidat}</span> <button className="link" onClick={() => setReveal(!reveal)}>{reveal ? "flouter" : "révéler le nom"}</button></p>
              {reveal && <p className="muted">{d.email} {data.telephone}</p>}</div>
            <Sigil skills={data.competences || []} missing={(ex.competences_manquantes || []).length} size={130} seed={d.numero} />
          </div>
          {d.analyse !== "terminee" ? <p className="muted">{d.analyse === "erreur" ? `L'analyse a échoué : ${d.erreur}` : "Analyse en cours…"}</p> : (
            <>
              <div className="sigil-wrap"><Mercury score={d.score} /><div><b className="num" style={{ fontSize: "3.4rem" }}>{d.score?.toFixed(0)}</b> / 100<br /><span className="muted">{ex.resume}</span></div></div>
              <div className="parts">
                {PARTS.map(([k, l, wt]) => <div className="part" key={k}><span>{l} ({wt})</span><div className="meter"><i style={{ width: `${(ex.composantes?.[k] || 0) * 100}%` }} /></div><b>{Math.round((ex.composantes?.[k] || 0) * 100)} %</b></div>)}
              </div>
              <h3>Compétences obligatoires</h3>
              <ul className="chips">{ex.competences_presentes?.map((c) => <li key={c} className="chip ok">{c}</li>)}{ex.competences_manquantes?.map((c) => <li key={c} className="chip ko">{c}</li>)}</ul>
              {(ex.optionnelles_presentes?.length > 0 || ex.optionnelles_manquantes?.length > 0) && <><h3>Optionnelles</h3>
                <ul className="chips">{ex.optionnelles_presentes?.map((c) => <li key={c} className="chip ok">{c}</li>)}{ex.optionnelles_manquantes?.map((c) => <li key={c} className="chip ko">{c}</li>)}</ul></>}
              {ex.points_attention?.length > 0 && <><h3>Points d'attention</h3><ul>{ex.points_attention.map((p) => <li key={p}>{p}</li>)}</ul></>}
              <p className="muted">Extraction : {d.methode === "hybride" ? "règles, NER et LLM" : "règles et NER"}. Embeddings : {ex.moteur_embeddings}.</p>
            </>)}
        </section>

        <aside>
          <section className="tag">
            <h2>Changer le stade</h2>
            <div className="row">{STAGES.map((s) => <button key={s.statut} className={`btn small ${d.statut === s.statut ? "" : "ghost"}`} onClick={() => s.statut !== d.statut && setPending({ id: d.id, numero: d.numero, statut: s.statut })} aria-pressed={d.statut === s.statut} title={s.note}>{s.stade} ({s.statut})</button>)}</div>
            <h3 style={{ marginTop: "1.4rem" }}>Historique</h3>
            <ul className="timeline">{[...d.historique].reverse().map((h, i) => <li key={i}><b className="stage">{stageOf(h.statut).stade}</b> ({h.statut})<br /><span className="muted">{fmtDate(h.date)}, par {h.par}</span></li>)}</ul>
          </section>
          <InterviewPanel appId={d.id} offerTitle={d.offre.titre} hasAccount={d.peut_notifier} />
          {d.message_candidat && <section className="tag"><h3>Message du candidat</h3><p style={{ whiteSpace: "pre-line", margin: 0 }}>{d.message_candidat}</p></section>}
          <section className="tag">
            <h3>Outils</h3>
            <div className="row">
              {d.a_fichier && <button className="btn ghost small" onClick={() => download(`/candidatures/${id}/fichier`, d.fichier).catch((e) => setError(e.message))}>CV original</button>}
              {d.lettre_nom && <button className="btn ghost small" onClick={() => download(`/candidatures/${id}/lettre`, d.lettre_nom).catch((e) => setError(e.message))}>Lettre de motivation</button>}
              <button className="btn ghost small" onClick={() => api(`/candidatures/${id}/reanalyser`, { method: "POST" }).then(() => setTimeout(load, 1200))}>Réanalyser</button>
              <button className="btn ghost small" onClick={() => api(`/candidatures/${id}/equite`).then(setProof)}>Preuve d'équité</button>
              <button className="btn danger small" onClick={erase}>Effacer le candidat</button>
            </div>
            {proof && <p className="ok-msg">Score avec l'identité réelle : {proof.score_original}. Avec une identité remplacée : {proof.score_identite_remplacee}. Écart : {proof.ecart}. Champs exclus du score : {proof.champs_exclus_du_score.join(", ")}.</p>}
          </section>
        </aside>
      </div>

      <section style={{ marginTop: "2rem" }}>
        <h2>Ce que Formol a extrait</h2>
        <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
          <div><h3>Expériences ({data.annees_experience ?? 0} an(s) cumulées)</h3>
            {(data.experiences || []).map((e, i) => <p key={i}><b>{e.poste}</b>{e.entreprise && `, ${e.entreprise}`}<br /><span className="muted">{e.debut} à {e.en_cours ? "aujourd'hui" : e.fin}, {e.duree_mois} mois</span></p>)}
            <h3>Formations</h3>{(data.formations || []).map((f, i) => <p key={i}>{f.diplome}{f.etablissement && `, ${f.etablissement}`}{f.annee && ` (${f.annee})`}</p>)}
            <h3>Langues</h3><ul className="chips">{(data.langues || []).map((l) => <li key={l.langue} className="chip">{l.langue} {l.niveau}</li>)}</ul></div>
          <div><h3>Compétences normalisées</h3>{Object.entries(byCat).map(([c, names]) => <div key={c}><i>{c}</i><ul className="chips">{names.map((n) => <li className="chip" key={n}>{n}</li>)}</ul></div>)}</div>
        </div>
        {d.cv_source === "builder" && d.cv_builder && <details open style={{ margin: "1rem 0" }}><summary>CV mis en page par le candidat</summary><div className="preview-wrap" style={{ marginTop: ".8rem" }}><CvPreview content={{ ...d.cv_builder, header: reveal ? d.cv_builder.header : { ...d.cv_builder.header, nom: "Spécimen n° " + d.numero, email: "", telephone: "", liens: [], photo: "" } }} /></div></details>}
        <details><summary>Texte brut du CV</summary><pre className="raw">{d.texte_brut}</pre></details>
      </section>
      <StatusModal pending={pending && { ...pending, offre: d.offre.titre }} canNotify={d.peut_notifier} onConfirm={confirmStatus} onCancel={() => setPending(null)} onPlanned={() => { setPending(null); setToast("Entretien proposé au candidat : il doit confirmer le créneau."); load(); }} />
    </div>
  );
}
export default function Page() { return <Guard roles={["recruteur", "admin"]}><Content /></Guard>; }
