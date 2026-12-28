"use client";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import { api, apiRaw } from "@/lib/api";
import InterviewPlanner from "./InterviewPlanner";

// Carte « Entretiens et messages » de la fiche candidat (recruteur). Tolère une base sans migration v3 (message explicatif).
export default function InterviewPanel({ appId, offerTitle, hasAccount }) {
  const [rows, setRows] = useState(null), [conv, setConv] = useState(null), [off, setOff] = useState(""), [plan, setPlan] = useState(false), [open, setOpen] = useState(false), [text, setText] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const load = useCallback(async () => {
    const r = await apiRaw(`/candidatures/${appId}/entretiens`);
    if (r.status === 503) { setOff(r.message); return; }
    if (r.ok) setRows(r.data);
    const c = await apiRaw(`/candidatures/${appId}/conversation`);
    if (c.ok) setConv(c.data);
  }, [appId]);
  useEffect(() => { load(); }, [load]);
  if (off) return <section className="tag"><h3>Entretiens et messages</h3><p className="muted" style={{ margin: 0 }}>{off}</p></section>;
  const active = rows?.some((e) => ["PROPOSE", "CONFIRME", "LIEN_ENVOYE", "EN_COURS"].includes(e.statut));
  async function openConv(e) {
    e.preventDefault(); setBusy(true); setError("");
    const r = await apiRaw(`/candidatures/${appId}/conversation`, { method: "POST", body: { message: text } });
    if (r.ok) { setOpen(false); setText(""); load(); } else setError(r.message);
    setBusy(false);
  }
  return (
    <section className="tag">
      <h3>Entretiens et messages</h3>
      {!hasAccount && <p className="muted">Ce candidat n'a pas de compte : ni entretien intégré ni messagerie.</p>}
      {rows?.map((e) => (
        <p key={e.id} style={{ margin: ".3rem 0" }}><span className="badge">{e.statut_label}</span> <Link href={`/entretiens/${e.id}`}>{e.debut_local}</Link></p>))}
      <div className="row" style={{ marginTop: ".6rem" }}>
        {hasAccount && !active && !rows?.some((e) => e.decision_verrouillee) && <button className="btn small" onClick={() => setPlan(true)}>Programmer un entretien vidéo</button>}
        {hasAccount && !conv?.existe && <button className="btn ghost small" onClick={() => setOpen(true)}>Écrire au candidat</button>}
        {conv?.existe && <Link className="btn ghost small" href={`/messages?c=${conv.id}`}>Conversation{conv.non_lus > 0 && ` (${conv.non_lus} non lus)`}</Link>}
      </div>
      {plan && <div className="modal-back" role="dialog" aria-modal="true" aria-label="Programmer un entretien"><div className="modal" style={{ width: "min(640px,100%)" }}><h2>Programmer un entretien vidéo</h2>
        <InterviewPlanner appId={appId} offerTitle={offerTitle} onDone={() => { setPlan(false); load(); }} onCancel={() => setPlan(false)} /></div></div>}
      {open && <div className="modal-back" role="dialog" aria-modal="true" aria-label="Ouvrir une conversation"><form className="modal" onSubmit={openConv}><h2>Écrire au candidat</h2>
        <p className="muted">Vous ouvrez la conversation : le candidat pourra y répondre, mais ne peut pas en démarrer une lui-même. Texte brut, 2000 caractères maximum.</p>
        <label htmlFor="oc" className="sr">Premier message</label><textarea id="oc" value={text} onChange={(e) => setText(e.target.value)} maxLength={2000} required autoFocus />
        {error && <p className="error" role="alert">{error}</p>}
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button type="button" className="btn ghost" onClick={() => setOpen(false)}>Annuler</button><button className="btn" disabled={busy || !text.trim()}>Envoyer</button></div></form></div>}
    </section>
  );
}
