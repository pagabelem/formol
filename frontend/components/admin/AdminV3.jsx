"use client";
import { useCallback, useEffect, useState } from "react";
import { api, apiRaw } from "@/lib/api";
import { fmtDT } from "@/lib/dates";
import { fmtDate } from "@/lib/stages";
import Link from "next/link";

// ---------- Entretiens : supervision ----------
export function AdminEntretiens() {
  const [rows, setRows] = useState(null), [statut, setStatut] = useState(""), [error, setError] = useState("");
  useEffect(() => { api(`/admin/entretiens${statut ? `?statut=${statut}` : ""}`).then(setRows).catch((e) => setError(e.message)); }, [statut]);
  return (
    <>
      <div className="filters"><div><label htmlFor="es">État</label><select id="es" value={statut} onChange={(e) => setStatut(e.target.value)}><option value="">Tous</option>{["PROPOSE", "CONFIRME", "LIEN_ENVOYE", "EN_COURS", "TERMINE", "DECISION", "ANNULE", "REFUSE", "REPROGRAMMATION", "ABSENCE_CANDIDAT"].map((s) => <option key={s}>{s}</option>)}</select></div></div>
      {error && <p className="error" role="alert">{error}</p>}
      <p className="muted">Supervision : l'administrateur voit les entretiens mais n'entre jamais dans une salle. Les consultations sont journalisées. Pour rouvrir une décision verrouillée, ouvrez l'entretien.</p>
      <div className="tag scroll" style={{ padding: ".5rem 1rem" }}><table>
        <thead><tr><th>Quand</th><th>Entretien</th><th>Recruteur</th><th>État</th><th>Décision</th></tr></thead>
        <tbody>{rows?.map((e) => <tr key={e.id}><td><small>{e.debut_local}</small></td><td><Link href={`/entretiens/${e.id}`}>{e.titre}</Link><br /><small>{e.offre} · n° {e.numero}</small></td><td>{e.recruteur}</td><td><span className="badge">{e.statut_label}</span></td>
          <td>{e.decision ? <span className={`badge ${e.decision === "retenu" ? "green" : "red"}`}>{e.decision}{e.decision_verrouillee && " (verrouillée)"}</span> : "–"}</td></tr>)}</tbody></table>
        {rows?.length === 0 && <p className="muted" style={{ padding: "1rem" }}>Aucun entretien.</p>}</div>
    </>
  );
}

// ---------- Messagerie : modération ----------
export function AdminMessagerie() {
  const [rows, setRows] = useState(null), [only, setOnly] = useState(true), [sel, setSel] = useState(null), [reports, setReports] = useState([]), [error, setError] = useState(""), [full, setFull] = useState(null);
  const load = useCallback(() => api(`/admin/conversations?signales=${only}`).then(setRows).catch((e) => setError(e.message)), [only]);
  useEffect(() => { load(); }, [load]);
  const open = async (c) => { setSel(c); setFull(null); setReports(await api(`/admin/conversations/${c.id}/signalements`)); };
  return (
    <>
      <div className="filters"><label className="switch" style={{ border: 0 }}><span>Seulement les conversations signalées</span><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} /></label></div>
      {error && <p className="error" role="alert">{error}</p>}
      <p className="muted">Toute lecture d'une conversation par un administrateur est inscrite au journal d'audit.</p>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1.3fr" }}>
        <div className="tag" style={{ padding: ".5rem 1rem" }}>
          {rows?.length === 0 && <p className="muted">{only ? "Aucun signalement." : "Aucune conversation."}</p>}
          {rows?.map((c) => <button key={c.id} className={`chat-item ${sel?.id === c.id ? "on" : ""}`} onClick={() => open(c)}><b>{c.offre}</b><small>Dossier n° {c.numero} · {c.statut}{c.signalements > 0 && <> · <span className="badge red">{c.signalements} signalé(s)</span></>}</small></button>)}
        </div>
        <div className="tag">
          {!sel ? <p className="muted">Sélectionnez une conversation.</p> : <>
            <h3>{sel.offre} · n° {sel.numero}</h3>
            {reports.length === 0 && <p className="muted">Aucun message signalé.</p>}
            {reports.map((m) => <div key={m.id} className="bubble" style={{ maxWidth: "100%" }}><p style={{ margin: 0, overflowWrap: "anywhere" }}>{m.contenu}</p><small>{m.role} · motif : {m.motif || "non précisé"} {!m.masque && <button className="link" onClick={async () => { await api(`/admin/messages/${m.id}/masquer`, { method: "POST" }); setReports(await api(`/admin/conversations/${sel.id}/signalements`)); load(); }}>Masquer ce message</button>}{m.masque && " · masqué"}</small></div>)}
            <p><button className="btn ghost small" onClick={async () => setFull((await api(`/conversations/${sel.id}/messages`)).messages)}>Lire toute la conversation (tracé)</button></p>
            {full?.map((m) => <div key={m.id} className="bubble" style={{ maxWidth: "100%" }}><small>{m.role}</small><p style={{ margin: 0, overflowWrap: "anywhere" }}>{m.contenu}</p></div>)}
          </>}
        </div>
      </div>
    </>
  );
}

// ---------- Newsletter ----------
export function AdminNewsletter() {
  const [s, setS] = useState(null), [f, setF] = useState({ sujet: "Les nouveautés du moment", intro: "", jours: 14, inclure_offres: true, inclure_succes: true }), [preview, setPreview] = useState(null);
  const [hist, setHist] = useState([]), [test, setTest] = useState(""), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const load = () => { api("/admin/newsletter/abonnes").then(setS).catch((e) => setError(e.message)); api("/admin/newsletter/envois").then(setHist).catch(() => {}); };
  useEffect(load, []);
  const run = async (path, body, ok) => { setBusy(true); setError(""); setMsg(""); const r = await apiRaw(path, { method: "POST", body }); if (r.ok) { setMsg(ok || r.data.message); return r.data; } setError(r.message); setBusy(false); return null; };
  const doPreview = async () => { const d = await run("/admin/newsletter/apercu", f, "Aperçu mis à jour."); if (d) setPreview(d); setBusy(false); };
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="stats"><div className="stat"><b>{s?.confirmes_actifs ?? "…"}</b>abonnés actifs</div><div className="stat"><b>{s?.total ?? "…"}</b>inscriptions au total</div><div className="stat"><b>{hist.length}</b>envois réalisés</div></div>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section className="tag">
          <h2>Composer l'envoi</h2>
          <label htmlFor="ns" style={{ marginTop: 0 }}>Objet de l'email</label><input id="ns" value={f.sujet} onChange={(e) => setF({ ...f, sujet: e.target.value })} maxLength={200} />
          <label htmlFor="ni">Message d'introduction</label><textarea id="ni" value={f.intro} onChange={(e) => setF({ ...f, intro: e.target.value })} maxLength={3000} placeholder="Quelques mots pour vos abonnés…" />
          <label htmlFor="nj">Période prise en compte : {f.jours} jours</label><input id="nj" type="range" min="1" max="90" value={f.jours} onChange={(e) => setF({ ...f, jours: Number(e.target.value) })} />
          <label className="switch"><span>Inclure les nouvelles offres<small>Offres publiées sur la période</small></span><input type="checkbox" checked={f.inclure_offres} onChange={(e) => setF({ ...f, inclure_offres: e.target.checked })} /></label>
          <label className="switch"><span>Inclure « Ils ont été retenus »<small>Chiffres anonymes ; prénom uniquement pour les personnes qui l'ont accepté</small></span><input type="checkbox" checked={f.inclure_succes} onChange={(e) => setF({ ...f, inclure_succes: e.target.checked })} /></label>
          <div className="row" style={{ marginTop: "1rem" }}>
            <button className="btn ghost" disabled={busy} onClick={doPreview}>Aperçu</button>
            <input type="email" placeholder="adresse de test" aria-label="Adresse de test" value={test} onChange={(e) => setTest(e.target.value)} style={{ maxWidth: 220 }} />
            <button className="btn ghost" disabled={busy || !test} onClick={async () => { await run("/admin/newsletter/envoyer", { ...f, test_to: test }); setBusy(false); }}>Envoyer un test</button>
          </div>
          <p style={{ marginTop: "1rem" }}><button className="btn" disabled={busy || !s?.confirmes_actifs} onClick={async () => { if (confirm(`Envoyer cette newsletter à ${s.confirmes_actifs} abonné(s) ?`)) { await run("/admin/newsletter/envoyer", f); setBusy(false); setTimeout(load, 4000); } }}>Envoyer à tous les abonnés ({s?.confirmes_actifs ?? 0})</button></p>
        </section>
        <section className="tag">
          <h2>Aperçu</h2>
          {!preview ? <p className="muted">Cliquez sur « Aperçu » pour voir l'email tel qu'il sera reçu.</p> : <>
            <p className="muted">{preview.nb_offres} offre(s), {preview.succes.total} recrutement(s), {preview.destinataires} destinataire(s).</p>
            <iframe title="Aperçu de la newsletter" srcDoc={preview.html} sandbox="" style={{ width: "100%", height: 520, border: "1px solid var(--line)", borderRadius: 12 }} /></>}
        </section>
      </div>
      <section className="tag"><h2>Abonnés</h2><div className="scroll"><table><thead><tr><th>Email</th><th>État</th><th>Inscription</th><th></th></tr></thead>
        <tbody>{s?.abonnes.map((a) => <tr key={a.id}><td>{a.email}</td><td><span className={`badge ${a.confirme && a.actif ? "green" : "grey"}`}>{!a.confirme ? "non confirmé" : a.actif ? "actif" : "désabonné"}</span></td><td><small>{fmtDate(a.date)}</small></td>
          <td><button className="link" onClick={async () => { if (confirm("Supprimer cet abonné ?")) { await api(`/admin/newsletter/abonnes/${a.id}`, { method: "DELETE" }); load(); } }}>Supprimer</button></td></tr>)}</tbody></table>
        {s?.abonnes.length === 0 && <p className="muted">Aucun abonné pour l'instant. Le formulaire est en bas de la page d'accueil.</p>}</div></section>
      {hist.length > 0 && <section className="tag"><h2>Historique des envois</h2>{hist.map((h) => <p key={h.id} style={{ margin: ".2rem 0" }}><b>{h.sujet}</b> · {fmtDT(h.date)} · {h.destinataires} envoyé(s){h.echecs > 0 && `, ${h.echecs} échec(s)`}</p>)}</section>}
    </>
  );
}
