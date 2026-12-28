"use client";
import { useEffect, useState } from "react";
import Guard from "@/components/Guard";
import { api } from "@/lib/api";
import { JOURS, browserTz, tzList } from "@/lib/dates";

function Content() {
  const [d, setD] = useState(null), [slots, setSlots] = useState([]), [tz, setTz] = useState("UTC"), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  const [ind, setInd] = useState({ debut: "", fin: "", motif: "" });
  const load = () => api("/me/disponibilites").then((r) => { setD(r); setSlots(r.recurrentes); setTz(r.fuseau); }).catch((e) => setError(e.message));
  useEffect(() => { load(); }, []);
  const setSlot = (i, k, v) => setSlots(slots.map((s, j) => (j === i ? { ...s, [k]: v } : s)));
  const act = async (fn, ok) => { setBusy(true); setError(""); setMsg(""); try { const r = await fn(); if (r) { setD(r); setSlots(r.recurrentes); } setMsg(ok); } catch (e) { setError(e.message); } setBusy(false); };

  if (!d) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  return (
    <>
      <div className="page-head"><div><h1>Mes disponibilités</h1><p className="muted" style={{ margin: 0 }}>Les recruteurs ne peuvent vous proposer un entretien que dans ces plages, et vous confirmez toujours le créneau.</p></div></div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="cols" style={{ gridTemplateColumns: "1.3fr 1fr" }}>
        <section className="tag">
          <h2>Créneaux hebdomadaires</h2>
          <p className="muted">Heures exprimées dans votre fuseau horaire ({tz}).</p>
          {JOURS.map((nom, j) => (
            <div key={j} style={{ borderTop: "1px solid var(--line)", padding: ".6rem 0" }}>
              <div className="row between"><b>{nom}</b><button className="link" onClick={() => setSlots([...slots, { jour: j, debut: "09:00", fin: "12:00" }])}>Ajouter un créneau</button></div>
              {slots.map((s, i) => s.jour === j && (
                <div key={i} className="row" style={{ marginTop: ".4rem" }}>
                  <label className="sr" htmlFor={`d${i}`}>Début {nom}</label><input id={`d${i}`} type="time" value={s.debut} onChange={(e) => setSlot(i, "debut", e.target.value)} style={{ width: 130 }} />
                  <span>à</span>
                  <label className="sr" htmlFor={`f${i}`}>Fin {nom}</label><input id={`f${i}`} type="time" value={s.fin} onChange={(e) => setSlot(i, "fin", e.target.value)} style={{ width: 130 }} />
                  <button className="btn ghost small" onClick={() => setSlots(slots.filter((_, k) => k !== i))} aria-label={`Retirer ce créneau du ${nom}`}>Retirer</button>
                </div>))}
              {!slots.some((s) => s.jour === j) && <small>Indisponible</small>}
            </div>))}
          <div className="row" style={{ marginTop: "1rem" }}>
            <button className="btn" disabled={busy} onClick={() => act(() => api("/me/disponibilites", { method: "PUT", body: { recurrentes: slots } }), "Disponibilités enregistrées.")}>Enregistrer</button>
            <button className="btn ghost" onClick={() => setSlots(Array.from({ length: 5 }, (_, j) => [{ jour: j, debut: "09:00", fin: "12:00" }, { jour: j, debut: "14:00", fin: "17:00" }]).flat())}>Semaine type (lun-ven, 9h-12h et 14h-17h)</button>
          </div>
        </section>
        <div>
          <section className="tag">
            <h2>Fuseau horaire</h2>
            <label htmlFor="tz" style={{ marginTop: 0 }}>Mon fuseau</label>
            <select id="tz" value={tz} onChange={(e) => setTz(e.target.value)}>{[...new Set([tz, ...tzList()])].map((z) => <option key={z}>{z}</option>)}</select>
            <div className="row" style={{ marginTop: ".6rem" }}>
              <button className="btn ghost small" onClick={() => setTz(browserTz())}>Utiliser celui de mon navigateur ({browserTz()})</button>
              <button className="btn small" disabled={busy} onClick={() => act(async () => { await api("/me/preferences", { method: "PUT", body: { fuseau: tz } }); return api("/me/disponibilites"); }, "Fuseau enregistré. Toutes les dates s'affichent désormais dans ce fuseau.")}>Enregistrer le fuseau</button>
            </div>
          </section>
          <section className="tag">
            <h2>Indisponibilités datées</h2>
            <p className="muted">Congés, examens, rendez-vous : ces périodes sont toujours exclues.</p>
            <label htmlFor="i1">Du</label><input id="i1" type="datetime-local" value={ind.debut} onChange={(e) => setInd({ ...ind, debut: e.target.value })} />
            <label htmlFor="i2">Au</label><input id="i2" type="datetime-local" value={ind.fin} onChange={(e) => setInd({ ...ind, fin: e.target.value })} />
            <label htmlFor="i3">Motif (optionnel)</label><input id="i3" value={ind.motif} onChange={(e) => setInd({ ...ind, motif: e.target.value })} maxLength={200} />
            <p><button className="btn ghost small" disabled={!ind.debut || !ind.fin || busy} onClick={() => act(async () => { const r = await api("/me/indisponibilites", { method: "POST", body: ind }); setInd({ debut: "", fin: "", motif: "" }); return r; }, "Indisponibilité ajoutée.")}>Ajouter</button></p>
            {d.indisponibilites.map((i) => (
              <div key={i.id} className="row between" style={{ borderTop: "1px solid var(--line)", padding: ".5rem 0" }}>
                <span><b>{i.debut_local}</b><br /><small>jusqu'au {i.fin_local}{i.motif && ` : ${i.motif}`}</small></span>
                <button className="btn ghost small" onClick={() => act(() => api(`/me/indisponibilites/${i.id}`, { method: "DELETE" }), "Indisponibilité retirée.")}>Retirer</button>
              </div>))}
          </section>
        </div>
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat"]}><Content /></Guard>; }
