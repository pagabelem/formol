"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import OfferCover from "@/components/OfferCover";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";
import { fmtDate } from "@/lib/stages";

function Compat({ c }) {
  if (!c) return null;
  if (c.statut_analyse === "aucun_cv") return <p className="muted">Ajoutez un CV pour voir votre pourcentage de réussite estimé.</p>;
  if (c.statut_analyse !== "terminee") return <p className="muted">Analyse de votre CV en cours pour estimer votre compatibilité…</p>;
  const color = c.score >= 70 ? "#00a86b" : c.score >= 40 ? "var(--livid)" : "var(--rot)";
  return (
    <div className="ok-msg" style={{ borderLeftColor: color }}>
      <div className="sigil-wrap">
        <div className="gauge" style={{ "--p": c.score, "--c": color }} role="img" aria-label={`Compatibilité estimée : ${Math.round(c.score)} pour cent`}><span>{Math.round(c.score)}<small>%</small></span></div>
        <div><b>Compatibilité estimée avec cette offre</b>
          <p style={{ margin: ".3rem 0" }}>{c.score >= 70 ? "Votre profil correspond bien." : c.score >= 40 ? "Correspondance partielle : votre candidature a ses chances." : "Correspondance faible : vérifiez que cette offre vous convient."}</p></div>
      </div>
      {c.presentes.length > 0 && <ul className="chips">{c.presentes.map((s) => <li key={s} className="chip ok">{s}</li>)}</ul>}
      {c.manquantes.length > 0 && <ul className="chips">{c.manquantes.map((s) => <li key={s} className="chip ko">{s}</li>)}</ul>}
      <p style={{ margin: ".3rem 0" }}>{c.conseil}</p><small>{c.avertissement}</small>
    </div>
  );
}

export default function OfferPage() {
  const { id } = useParams(), router = useRouter(), auth = useAuth(), fileRef = useRef(null);
  const [o, setO] = useState(null), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [cvs, setCvs] = useState(null), [cvId, setCvId] = useState(null), [compat, setCompat] = useState(null);
  const [lettre, setLettre] = useState(null), [message, setMessage] = useState(""), [consent, setConsent] = useState(false), [upMsg, setUpMsg] = useState("");
  useEffect(() => { api(`/public/offres/${id}`).then(setO).catch((e) => setError(e.message)); }, [id]);
  const loadCvs = useCallback(async (select) => {
    const list = await api("/me/cvs"); setCvs(list); setCvId(select ?? list[0]?.id ?? null);
  }, []);
  useEffect(() => { if (auth?.role === "candidat") loadCvs().catch((e) => setError(e.message)); }, [auth, loadCvs]);
  useEffect(() => {
    if (!cvId || auth?.role !== "candidat") { setCompat(null); return; }
    let stop = false, timer;
    const run = () => api(`/offres/${id}/compatibilite?cv_id=${cvId}`).then((c) => { if (stop) return; setCompat(c); if (c.statut_analyse !== "terminee") timer = setTimeout(run, 2500); }).catch(() => setCompat(null));
    run(); return () => { stop = true; clearTimeout(timer); };
  }, [cvId, id, auth]);

  async function addCv(e) {
    const f = e.target.files[0]; if (!f) return; setError(""); setUpMsg("");
    try { const form = new FormData(); form.append("fichier", f); const n = await api("/me/cvs", { method: "POST", form }); await loadCvs(n.id); setUpMsg("CV ajouté à votre bibliothèque et sélectionné."); }
    catch (err) { setError(err.message); } finally { e.target.value = ""; }
  }
  async function apply(e) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const form = new FormData();
      form.append("offre_id", id); form.append("consentement", consent); form.append("cv_id", cvId); form.append("message", message);
      if (lettre) form.append("lettre", lettre);
      await api("/candidatures", { method: "POST", form });
      router.push("/mon-espace?envoye=1");
    } catch (err) { setError(err.message); setBusy(false); }
  }
  if (!o) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  const closed = o.statut === "clôturée";
  return (
    <div className="cols">
      <article className="tag offer-card">
        <OfferCover offre={o} height={190}><div className="cover-badges"><span>{o.type_contrat}</span>{o.localisation && <span>{o.localisation}</span>}<span>{o.niveau}</span></div></OfferCover>
        <div className="offer-body">
        <h1 style={{ fontSize: "clamp(1.8rem,3.6vw,2.6rem)", marginTop: ".2rem" }}>{o.titre}</h1>
        <p className="muted">{o.localisation || "Lieu à définir"}, niveau {o.niveau}, {o.experience_min_annees > 0 ? `${o.experience_min_annees} ans d'expérience minimum` : "débutants acceptés"}</p>
        <p style={{ whiteSpace: "pre-line" }}>{o.description}</p>
        <h3>Compétences recherchées</h3>
        <ul className="chips">{o.competences.map((c) => <li key={c.nom} className={`chip ${c.obligatoire ? "req" : ""}`}>{c.nom}</li>)}</ul>
        <small>* obligatoire</small>
        </div>
      </article>
      <form className="tag" onSubmit={apply}>
        <h2>Postuler</h2>
        {closed ? <p>Cette offre est clôturée : elle n'accepte plus de candidatures.</p> :
         !auth ? <p><Link href="/connexion" className="btn">Se connecter pour postuler</Link></p> :
         auth.role !== "candidat" ? <p>Seuls les comptes candidats peuvent postuler.</p> : (
          <>
            <label style={{ marginTop: 0 }}>Votre CV</label>
            {cvs?.length === 0 && <p className="muted">Vous n'avez pas encore de CV. Déposez un fichier ou <Link href="/mes-cv/nouveau">créez-le en ligne</Link>.</p>}
            {cvs?.map((c) => (
              <label key={c.id} className="checkline" style={{ margin: ".3rem 0", border: "1.5px solid var(--line)", borderRadius: 12, padding: ".6rem .8rem", alignItems: "center", background: cvId === c.id ? "var(--livid-soft)" : "#fff" }}>
                <input type="radio" name="cv" checked={cvId === c.id} onChange={() => setCvId(c.id)} />
                <span style={{ minWidth: 0, overflowWrap: "anywhere" }}><b>{c.titre}</b>{c.par_defaut && <span className="badge green" style={{ marginLeft: ".5rem" }}>le plus récent</span>}<br /><small>{c.source === "builder" ? "CV en ligne" : "Fichier"}, {fmtDate(c.date)}</small></span>
              </label>))}
            <input ref={fileRef} type="file" accept=".pdf,.docx" className="sr" onChange={addCv} aria-label="Déposer un nouveau CV" />
            <p style={{ margin: ".5rem 0" }}><button type="button" className="btn ghost small" onClick={() => fileRef.current.click()}>Déposer un autre CV</button> <small>Il sera ajouté à votre bibliothèque.</small></p>
            {upMsg && <p className="ok-msg" role="status">{upMsg}</p>}
            <Compat c={compat} />
            <label htmlFor="lettre">Lettre de motivation (PDF, optionnelle)</label>
            <input id="lettre" type="file" accept="application/pdf,.pdf" onChange={(e) => setLettre(e.target.files[0] || null)} />
            <label htmlFor="msg">Message au recruteur (optionnel)</label>
            <textarea id="msg" maxLength={2000} value={message} onChange={(e) => setMessage(e.target.value)} placeholder="Présentez-vous en quelques lignes, précisez votre disponibilité…" />
            <small>{message.length} / 2000</small>
            <label className="checkline"><input type="checkbox" checked={consent} onChange={(e) => setConsent(e.target.checked)} required />
              <span>J'accepte que mon CV soit analysé automatiquement et consulté par le recruteur de cette offre. Je peux exporter ou effacer mes données à tout moment.</span></label>
            <p className="muted" style={{ fontSize: ".88rem" }}>Le score n'utilise ni votre nom, ni votre photo, ni votre âge, ni votre adresse.</p>
            {error && <p className="error" role="alert">{error}</p>}
            <button className="btn" disabled={busy || !cvId || !consent}>{busy ? "Envoi en cours…" : "Envoyer ma candidature"}</button>
          </>)}
      </form>
    </div>
  );
}
