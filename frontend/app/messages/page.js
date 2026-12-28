"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import Guard from "@/components/Guard";
import { api, apiRaw } from "@/lib/api";
import { ago, fmtTime } from "@/lib/dates";
import { useAuth } from "@/lib/useAuth";

function Thread({ id, onChange }) {
  const auth = useAuth(), end = useRef(null);
  const [conv, setConv] = useState(null), [msgs, setMsgs] = useState([]), [text, setText] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const last = useRef(0);
  const poll = useCallback(async (reset) => {
    const r = await apiRaw(`/conversations/${id}/messages?apres_id=${reset ? 0 : last.current}`);
    if (!r.ok) { setError(r.message); return; }
    setConv(r.data.conversation);
    if (reset) setMsgs(r.data.messages); else if (r.data.messages.length) setMsgs((m) => [...m, ...r.data.messages.filter((x) => !m.some((y) => y.id === x.id))]);
    const ids = r.data.messages.map((m) => m.id); if (ids.length) last.current = Math.max(last.current, ...ids);
    if (reset || ids.length) { await api(`/conversations/${id}/lire`, { method: "POST" }).catch(() => {}); onChange?.(); }
  }, [id, onChange]);
  useEffect(() => { last.current = 0; setMsgs([]); setError(""); poll(true); const t = setInterval(() => poll(false), 7000); return () => clearInterval(t); }, [id, poll]);   // interrogation périodique (7 s)
  useEffect(() => { end.current?.scrollIntoView({ block: "end" }); }, [msgs.length]);

  async function send(e) {
    e.preventDefault(); if (!text.trim()) return; setBusy(true); setError("");
    const r = await apiRaw(`/conversations/${id}/messages`, { method: "POST", body: { contenu: text } });
    if (r.ok) { setText(""); await poll(false); } else setError(r.message);
    setBusy(false);
  }
  const act = async (path) => { await api(`/conversations/${id}/${path}`, { method: "POST" }); poll(true); onChange?.(); };
  if (!conv) return <p className="muted" style={{ padding: "1rem" }}>{error || "Chargement…"}</p>;
  return (
    <div className="thread">
      <div className="thread-head row between"><div><b>{conv.offre}</b><br /><small>{conv.role === "candidat" ? `Avec ${conv.interlocuteur}` : `Dossier n° ${conv.numero}`} · {conv.statut === "ouverte" ? "ouverte" : "clôturée"}</small></div>
        {conv.peut_gerer && <button className="btn ghost small" onClick={() => act(conv.statut === "ouverte" ? "cloturer" : "rouvrir")}>{conv.statut === "ouverte" ? "Clôturer" : "Rouvrir"}</button>}</div>
      <div className="thread-msgs" aria-live="polite">
        {msgs.map((m) => (
          <div key={m.id} className={`bubble ${m.moi ? "mine" : ""} ${m.masque ? "hidden" : ""}`}>
            <p style={{ margin: 0, whiteSpace: "pre-wrap", overflowWrap: "anywhere" }}>{m.contenu}</p>
            <small>{fmtTime(m.date)} · {ago(m.date)}{!m.moi && !m.masque && <> · <button className="link" onClick={async () => { const motif = prompt("Motif du signalement (optionnel)"); if (motif !== null) { await api(`/messages/${m.id}/signaler`, { method: "POST", body: { motif } }); alert("Message signalé à l'administrateur."); } }}>Signaler</button></>}</small>
          </div>))}
        <div ref={end} />
      </div>
      <form className="thread-form" onSubmit={send}>
        {conv.peut_ecrire ? (<>
          <label htmlFor="msg" className="sr">Votre message</label>
          <textarea id="msg" value={text} maxLength={2000} rows={2} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); send(e); } }} placeholder="Écrivez votre message… (Entrée pour envoyer, Maj+Entrée pour une nouvelle ligne)" />
          <div className="row between"><small>{text.length} / 2000 · texte brut uniquement</small><button className="btn small" disabled={busy || !text.trim()}>Envoyer</button></div>
        </>) : <p className="muted" style={{ margin: 0 }}>{conv.raison || "Vous ne pouvez pas écrire dans cette conversation."}</p>}
        {error && <p className="error" role="alert" style={{ margin: ".5rem 0 0" }}>{error}</p>}
      </form>
    </div>
  );
}

function Content() {
  const auth = useAuth();
  const [list, setList] = useState(null), [sel, setSel] = useState(null), [error, setError] = useState("");
  const load = useCallback(() => api("/conversations").then((l) => { setList(l); return l; }).catch((e) => setError(e.message)), []);
  useEffect(() => { load().then((l) => { const q = Number(new URLSearchParams(window.location.search).get("c")); if (q && l?.some((c) => c.id === q)) setSel(q); else if (l?.length) setSel(l[0].id); }); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);
  return (
    <>
      <div className="page-head"><div><h1>Messages</h1><p className="muted" style={{ margin: 0 }}>{auth?.role === "candidat" ? "Les échanges sont ouverts par les recruteurs : vous pouvez y répondre tant qu'ils restent ouverts." : "Ouvrez une conversation depuis la fiche d'un candidat."}</p></div></div>
      {error && <p className="error" role="alert">{error}</p>}
      {list?.length === 0 && <div className="tag"><p style={{ margin: 0 }}>{auth?.role === "candidat" ? "Aucune conversation pour l'instant. Si un recruteur souhaite vous écrire, vous en serez notifié." : "Aucune conversation. Ouvrez-en une depuis la fiche d'un candidat (bouton « Écrire au candidat »)."}</p></div>}
      {list?.length > 0 && (
        <div className="chat-layout">
          <ul className="chat-list" aria-label="Conversations">
            {list.map((c) => (
              <li key={c.id}><button className={`chat-item ${sel === c.id ? "on" : ""}`} onClick={() => setSel(c.id)}>
                <span className="row between" style={{ flexWrap: "nowrap" }}><b>{c.offre}</b>{c.non_lus > 0 && <span className="badge green" aria-label={`${c.non_lus} non lus`}>{c.non_lus}</span>}</span>
                <small>{c.role === "candidat" ? c.interlocuteur : <>Dossier n° {c.numero} · <span className="blind-name">{c.interlocuteur}</span></>}</small>
                <small style={{ overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.dernier}</small></button></li>))}
          </ul>
          {sel && <Thread id={sel} onChange={load} />}
        </div>)}
    </>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur"]}><Content /></Guard>; }
