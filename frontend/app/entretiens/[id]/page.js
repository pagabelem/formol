"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Guard from "@/components/Guard";
import InterviewPlanner from "@/components/InterviewPlanner";
import { api, apiRaw } from "@/lib/api";
import { fmtDT, fmtTime } from "@/lib/dates";
import { useAuth } from "@/lib/useAuth";

function Modal({ title, children, onClose }) {
  return <div className="modal-back" role="dialog" aria-modal="true" aria-label={title} onKeyDown={(e) => e.key === "Escape" && onClose()}><div className="modal"><h2>{title}</h2>{children}</div></div>;
}

function Content() {
  const { id } = useParams(), auth = useAuth();
  const [e, setE] = useState(null), [error, setError] = useState(""), [msg, setMsg] = useState(""), [modal, setModal] = useState(null), [busy, setBusy] = useState(false);
  const [text, setText] = useState(""), [text2, setText2] = useState(""), [slot, setSlot] = useState(""), [dec, setDec] = useState("retenu");
  const load = useCallback(() => api(`/entretiens/${id}`).then(setE).catch((x) => setError(x.message)), [id]);
  useEffect(() => { load(); const t = setInterval(load, 15000); return () => clearInterval(t); }, [load]);

  async function run(path, body, ok) {
    setBusy(true); setError(""); setMsg("");
    const r = await apiRaw(`/entretiens/${id}/${path}`, { method: "POST", body: body || {} });
    if (r.ok) { setE(r.data); setMsg(ok || ""); setModal(null); setText(""); setText2(""); setSlot(""); } else setError(r.message + (r.data?.verification?.alternatives?.length ? " Des créneaux alternatifs sont disponibles : reprogrammez l'entretien." : ""));
    setBusy(false);
  }
  if (!e) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  const a = (k) => e.actions.includes(k), isRec = e.role === "recruteur", isCand = e.role === "candidat";
  return (
    <>
      <p><Link href="/entretiens">Retour aux entretiens</Link></p>
      <div className="page-head"><div><span className="badge">{e.statut_label}</span><h1 style={{ marginTop: ".5rem" }}>{e.titre}</h1><p className="muted" style={{ margin: 0 }}>{e.offre} · dossier n° {e.numero}{!isCand && <> · <span className="blind-name">{e.candidat}</span></>}</p></div>
        {e.peut_rejoindre && <Link className="btn" href={`/entretiens/${e.id}/salle`}>Rejoindre l'entretien</Link>}</div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="cols" style={{ gridTemplateColumns: "1.2fr 1fr" }}>
        <section className="tag">
          <h2>{e.debut_local}</h2>
          <p>{fmtTime(e.debut_utc, e.fuseau_affichage)} à {fmtTime(e.fin_utc, e.fuseau_affichage)} ({e.duree_min} min), fuseau {e.fuseau_affichage}</p>
          <p className="muted">Recruteur : {e.recruteur}{e.second_recruteur && `, avec ${e.second_recruteur}`}</p>
          {e.message && <p className="ok-msg" style={{ whiteSpace: "pre-line" }}>{e.message}</p>}
          {e.reponse_message && <p className="ok-msg"><b>Message du candidat :</b> {e.reponse_message}{e.creneau_propose_local && <><br /><b>Créneau suggéré :</b> {e.creneau_propose_local}</>}</p>}
          {["LIEN_ENVOYE", "EN_COURS"].includes(e.statut) && !e.peut_rejoindre && <p className="muted">La salle ouvre le {fmtDT(e.salle_ouvre_utc, e.fuseau_affichage)} et ferme le {fmtDT(e.salle_ferme_utc, e.fuseau_affichage)}.</p>}
          {!e.jitsi_configure && isRec && <p className="error">La visioconférence n'est pas configurée sur le serveur (variables JITSI_*).</p>}
          {e.statut === "DECISION" && <p className="ok-msg"><b>Décision : {e.decision === "retenu" ? "Retenu(e)" : "Non retenu(e)"}</b>{e.decision_message && <><br />{e.decision_message}</>}{isRec || e.role === "admin" ? <><br /><small>Motif interne : {e.decision_motif}</small></> : null}</p>}

          <div className="row" style={{ marginTop: "1rem" }}>
            {isCand && a("accepter") && <button className="btn" disabled={busy} onClick={() => run("reponse", { action: "accepter" }, "Entretien confirmé. Le recruteur va vous envoyer le lien.")}>Accepter ce créneau</button>}
            {isCand && a("refuser") && <button className="btn ghost" onClick={() => setModal("refuser")}>Refuser</button>}
            {isCand && a("proposer_autre") && <button className="btn ghost" onClick={() => setModal("autre")}>Proposer un autre créneau</button>}
            {isRec && a("envoyer_lien") && <button className="btn" disabled={busy} onClick={() => run("envoyer-lien", null, "Lien envoyé au candidat (email + calendrier).")}>Envoyer le lien de visioconférence</button>}
            {isRec && e.statut === "PROPOSE" && <span className="muted">En attente de la confirmation du candidat avant l'envoi du lien.</span>}
            {isRec && a("reprogrammer") && <button className="btn ghost" onClick={() => setModal("reprog")}>Reprogrammer</button>}
            {isRec && a("terminer") && <button className="btn" disabled={busy} onClick={() => run("terminer", null, "Entretien terminé.")}>Terminer l'entretien</button>}
            {isRec && a("absence") && <button className="btn ghost" onClick={() => { if (confirm("Déclarer l'absence du candidat ?")) run("absence"); }}>Candidat absent</button>}
            {isRec && a("decision") && <button className="btn" onClick={() => setModal("decision")}>Prendre la décision</button>}
            {isRec && a("annuler") && <button className="btn danger" onClick={() => setModal("annuler")}>Annuler l'entretien</button>}
            {e.role === "admin" && a("rouvrir_decision") && <button className="btn danger" onClick={() => setModal("rouvrir")}>Rouvrir la décision (admin)</button>}
          </div>
        </section>
        <section className="tag">
          <h3>Historique</h3>
          <ul className="timeline">{[...e.historique].reverse().map((h, i) => <li key={i}><b>{h.vers_label}</b><br /><small>{fmtDT(h.date, e.fuseau_affichage)}{h.detail ? ` · ${h.detail}` : ""}</small></li>)}</ul>
          {e.presences?.length > 0 && <><h3>Présences</h3>{e.presences.map((p, i) => <p key={i} style={{ margin: 0 }}><small>{p.role} : entrée {fmtTime(p.entree_utc, e.fuseau_affichage)}{p.sortie_utc && `, sortie ${fmtTime(p.sortie_utc, e.fuseau_affichage)}`}</small></p>)}</>}
        </section>
      </div>

      {modal === "refuser" && <Modal title="Refuser ce créneau" onClose={() => setModal(null)}><label htmlFor="m" style={{ marginTop: 0 }}>Message (optionnel)</label><textarea id="m" value={text} onChange={(x) => setText(x.target.value)} maxLength={1000} />
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button className="btn ghost" onClick={() => setModal(null)}>Retour</button><button className="btn danger" disabled={busy} onClick={() => run("reponse", { action: "refuser", message: text }, "Réponse envoyée.")}>Refuser</button></div></Modal>}
      {modal === "autre" && <Modal title="Proposer un autre créneau" onClose={() => setModal(null)}>
        <label htmlFor="s" style={{ marginTop: 0 }}>Créneau suggéré (heure de votre fuseau : {e.fuseau_affichage})</label><input id="s" type="datetime-local" value={slot} onChange={(x) => setSlot(x.target.value)} />
        <label htmlFor="m2">Message</label><textarea id="m2" value={text} onChange={(x) => setText(x.target.value)} maxLength={1000} placeholder="Je ne suis pas disponible à cette heure, serait-il possible de…" />
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button className="btn ghost" onClick={() => setModal(null)}>Retour</button><button className="btn" disabled={busy || (!slot && !text)} onClick={() => run("reponse", { action: "proposer_autre", message: text, creneau: slot || null }, "Demande envoyée au recruteur.")}>Envoyer</button></div></Modal>}
      {modal === "reprog" && <Modal title="Reprogrammer l'entretien" onClose={() => setModal(null)}><InterviewPlanner appId={e.candidature_id} reprogram={e.id} onDone={(d) => { setE(d); setModal(null); setMsg("Nouveau créneau proposé au candidat."); }} onCancel={() => setModal(null)} /></Modal>}
      {modal === "annuler" && <Modal title="Annuler l'entretien" onClose={() => setModal(null)}><label htmlFor="m3" style={{ marginTop: 0 }}>Motif (communiqué au candidat)</label><textarea id="m3" value={text} onChange={(x) => setText(x.target.value)} maxLength={500} />
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button className="btn ghost" onClick={() => setModal(null)}>Retour</button><button className="btn danger" disabled={busy} onClick={() => run("annuler", { motif: text }, "Entretien annulé, le candidat est prévenu.")}>Annuler l'entretien</button></div></Modal>}
      {modal === "decision" && <Modal title="Décision après entretien" onClose={() => setModal(null)}>
        <p className="error" style={{ marginTop: 0 }}>Cette décision est <b>définitive</b> : seul un administrateur pourra la rouvrir (action tracée).</p>
        <div className="seg" role="group" aria-label="Décision"><button type="button" aria-pressed={dec === "retenu"} onClick={() => setDec("retenu")}>Retenu</button><button type="button" aria-pressed={dec === "rejete"} onClick={() => setDec("rejete")}>Rejeté</button></div>
        <label htmlFor="mo">Motif interne (obligatoire, jamais visible du candidat)</label><textarea id="mo" value={text} onChange={(x) => setText(x.target.value)} maxLength={2000} />
        <label htmlFor="me">Message au candidat (optionnel)</label><textarea id="me" value={text2} onChange={(x) => setText2(x.target.value)} maxLength={2000} />
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button className="btn ghost" onClick={() => setModal(null)}>Retour</button>
          <button className="btn" disabled={busy || text.trim().length < 3} onClick={() => run("decision", { decision: dec, motif: text, message: text2 }, "Décision enregistrée et candidat notifié.")}>Confirmer la décision</button></div></Modal>}
      {modal === "rouvrir" && <Modal title="Rouvrir la décision" onClose={() => setModal(null)}><label htmlFor="mr" style={{ marginTop: 0 }}>Motif (obligatoire, tracé dans le journal)</label><textarea id="mr" value={text} onChange={(x) => setText(x.target.value)} maxLength={500} />
        <div className="row" style={{ justifyContent: "flex-end", marginTop: "1rem" }}><button className="btn ghost" onClick={() => setModal(null)}>Retour</button>
          <button className="btn danger" disabled={busy || text.trim().length < 5} onClick={async () => { setBusy(true); const r = await apiRaw(`/admin/entretiens/${id}/rouvrir-decision`, { method: "POST", body: { motif: text } }); if (r.ok) { setE(r.data); setModal(null); setMsg("Décision rouverte et tracée."); } else setError(r.message); setBusy(false); }}>Rouvrir</button></div></Modal>}
    </>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur", "admin"]}><Content /></Guard>; }
