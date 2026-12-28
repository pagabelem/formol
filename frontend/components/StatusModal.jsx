"use client";
import { useState } from "react";
import { stageOf } from "@/lib/stages";
import InterviewPlanner from "./InterviewPlanner";

const MAIL = {
  nouveau: "Candidature bien reçue",
  "présélectionné": "Votre profil a retenu notre attention",
  entretien: "Invitation à un entretien",
  "rejeté": "Suite donnée à votre candidature (message bienveillant)",
  "embauché": "Félicitations, bienvenue dans l'équipe",
};

// Confirmation d'un changement de statut : le recruteur peut joindre un message personnalisé à l'email envoyé au candidat.
export default function StatusModal({ pending, canNotify = true, onConfirm, onCancel, onPlanned }) {
  const [message, setMessage] = useState(""), [notify, setNotify] = useState(true), [busy, setBusy] = useState(false), [mode, setMode] = useState("message");
  if (!pending) return null;
  const s = stageOf(pending.statut);
  const interview = pending.statut === "entretien" && canNotify;
  if (interview && mode === "video") {
    return (
      <div className="modal-back" role="dialog" aria-modal="true" aria-labelledby="sm-title" onKeyDown={(e) => e.key === "Escape" && onCancel()}>
        <div className="modal" style={{ width: "min(640px, 100%)" }}>
          <h2 id="sm-title">Programmer un entretien vidéo (spécimen n° {pending.numero})</h2>
          <InterviewPlanner appId={pending.id} offerTitle={pending.offre || ""} onDone={() => { setMode("message"); onPlanned?.(); }} onCancel={() => setMode("message")} />
        </div>
      </div>
    );
  }
  return (
    <div className="modal-back" role="dialog" aria-modal="true" aria-labelledby="sm-title" onKeyDown={(e) => e.key === "Escape" && onCancel()}>
      <form className="modal" onSubmit={async (e) => { e.preventDefault(); setBusy(true); await onConfirm(message, notify && canNotify); setBusy(false); setMessage(""); }}>
        <h2 id="sm-title">Passer le spécimen n° {pending.numero} en « {pending.statut} »</h2>
        <p className="muted">Stade : {s.stade}, {s.note}.</p>
        {interview && (
          <div className="seg" role="group" aria-label="Type d'entretien" style={{ marginBottom: ".8rem" }}>
            <button type="button" aria-pressed={mode === "message"} onClick={() => setMode("message")}>Simple message</button>
            <button type="button" aria-pressed={mode === "video"} onClick={() => setMode("video")}>Programmer un entretien vidéo</button>
          </div>)}
        {canNotify ? (
          <>
            <label className="switch"><span>Prévenir le candidat par email<small>Email stylé : « {MAIL[pending.statut]} »</small></span><input type="checkbox" checked={notify} onChange={(e) => setNotify(e.target.checked)} /></label>
            {notify && <><label htmlFor="sm-msg">Message personnalisé (optionnel)</label>
              <textarea id="sm-msg" maxLength={500} value={message} onChange={(e) => setMessage(e.target.value)} placeholder={pending.statut === "entretien" ? "Ex. : Seriez-vous disponible jeudi à 14h pour un échange en visio ?" : "Ajoutez un mot personnel qui sera cité dans l'email…"} autoFocus /></>}
          </>) : <p className="ok-msg">Ce candidat n'a pas de compte : aucun email ne peut lui être envoyé.</p>}
        <div className="row" style={{ marginTop: "1.2rem", justifyContent: "flex-end" }}>
          <button type="button" className="btn ghost" onClick={onCancel}>Annuler</button>
          <button className="btn" disabled={busy}>{busy ? "Envoi…" : "Confirmer"}</button>
        </div>
      </form>
    </div>
  );
}
