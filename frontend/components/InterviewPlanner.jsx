"use client";
import { useEffect, useMemo, useState } from "react";
import { api, apiRaw } from "@/lib/api";
import { browserTz, fmtDT, toLocalInput, tzList } from "@/lib/dates";

// Planification d'un entretien vidéo : le serveur vérifie la disponibilité (candidat ET recruteurs) avant toute proposition.
// `reprogram` = id d'un entretien existant à reprogrammer.
export default function InterviewPlanner({ appId, offerTitle = "", reprogram = null, onDone, onCancel }) {
  const [f, setF] = useState({ titre: `Entretien : ${offerTitle}`.slice(0, 200), debut: "", duree_min: 45, fuseau: browserTz(), message: "", second: "" });
  const [recs, setRecs] = useState([]), [check, setCheck] = useState(null), [key, setKey] = useState(""), [busy, setBusy] = useState(false), [error, setError] = useState("");
  useEffect(() => {
    api("/interlocuteurs/recruteurs").then(setRecs).catch(() => {});
    api("/me/preferences").then((p) => p.defini && setF((x) => ({ ...x, fuseau: p.fuseau }))).catch(() => {});
  }, []);
  const current = useMemo(() => JSON.stringify([f.debut, f.duree_min, f.fuseau, f.second]), [f.debut, f.duree_min, f.fuseau, f.second]);
  const body = () => ({ debut: f.debut, duree_min: Number(f.duree_min), fuseau: f.fuseau, second_recruteur_id: f.second ? Number(f.second) : null });
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function verify() {
    setBusy(true); setError("");
    const r = await apiRaw(`/candidatures/${appId}/entretiens/verifier`, { method: "POST", body: body() });
    if (r.ok) { setCheck(r.data); setKey(current); } else { setCheck(null); setError(r.message); }
    setBusy(false);
  }
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError("");
    const r = reprogram
      ? await apiRaw(`/entretiens/${reprogram}/reprogrammer`, { method: "POST", body: body() })
      : await apiRaw(`/candidatures/${appId}/entretiens`, { method: "POST", body: { ...body(), titre: f.titre, message: f.message } });
    if (r.ok) onDone?.(r.data);
    else { setError(r.message); if (r.data?.verification) { setCheck(r.data.verification); setKey(current); } }
    setBusy(false);
  }
  const verified = check && key === current;
  return (
    <form onSubmit={submit}>
      {!reprogram && <><label htmlFor="ip-titre">Titre de l'entretien</label><input id="ip-titre" required minLength={3} value={f.titre} onChange={set("titre")} /></>}
      <div className="form-grid">
        <div><label htmlFor="ip-debut">Date et heure</label><input id="ip-debut" type="datetime-local" required value={f.debut} onChange={set("debut")} /></div>
        <div><label htmlFor="ip-duree">Durée</label><select id="ip-duree" value={f.duree_min} onChange={set("duree_min")}>{[20, 30, 45, 60, 90, 120].map((d) => <option key={d} value={d}>{d} minutes</option>)}</select></div>
      </div>
      <label htmlFor="ip-tz">Fuseau horaire de la saisie</label>
      <select id="ip-tz" value={f.fuseau} onChange={set("fuseau")}>{[...new Set([f.fuseau, ...tzList()])].map((z) => <option key={z}>{z}</option>)}</select>
      <small>Stocké en UTC ; chaque personne voit l'heure dans son propre fuseau.</small>
      {recs.length > 0 && <><label htmlFor="ip-second">Second recruteur invité (optionnel)</label>
        <select id="ip-second" value={f.second} onChange={set("second")}><option value="">Aucun</option>{recs.map((r) => <option key={r.id} value={r.id}>{r.nom}</option>)}</select></>}
      {!reprogram && <><label htmlFor="ip-msg">Message au candidat (optionnel)</label><textarea id="ip-msg" maxLength={2000} value={f.message} onChange={set("message")} placeholder="Présentation du déroulé, des personnes présentes…" /></>}

      <div className="row" style={{ margin: "1rem 0 .5rem" }}><button type="button" className="btn ghost" disabled={busy || !f.debut} onClick={verify}>Vérifier la disponibilité</button>
        {verified && check.ok && <span className="badge green">Créneau disponible</span>}</div>
      {verified && !check.ok && (
        <div className="error" role="alert"><b>Créneau refusé</b><ul style={{ margin: ".4rem 0 0", paddingLeft: "1.2rem" }}>{check.problemes.map((p, i) => <li key={i}>{p.message}</li>)}</ul></div>)}
      {verified && !check.ok && check.alternatives?.length > 0 && (
        <div><b>Créneaux alternatifs possibles</b>
          <div className="chips" style={{ marginTop: ".4rem" }}>{check.alternatives.map((a) => (
            <button key={a.debut_utc} type="button" className="chip" style={{ cursor: "pointer", border: 0 }} onClick={() => { setF({ ...f, debut: toLocalInput(a.debut_utc, f.fuseau) }); setCheck(null); }}>{fmtDT(a.debut_utc, f.fuseau)}</button>))}</div></div>)}
      {error && !(verified && !check.ok) && <p className="error" role="alert">{error}</p>}
      <p className="muted" style={{ fontSize: ".9rem" }}>Le candidat devra confirmer ce créneau. Le lien de visioconférence ne s'envoie qu'après sa confirmation.</p>
      <div className="row" style={{ justifyContent: "flex-end" }}>
        {onCancel && <button type="button" className="btn ghost" onClick={onCancel}>Annuler</button>}
        <button className="btn" disabled={busy || !verified || !check.ok} title={verified && check.ok ? "" : "Vérifiez d'abord la disponibilité"}>{reprogram ? "Proposer le nouveau créneau" : "Proposer l'entretien"}</button>
      </div>
    </form>
  );
}
