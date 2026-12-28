"use client";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Charts from "@/components/Charts";
import Guard from "@/components/Guard";
import StatusModal from "@/components/StatusModal";
import { api } from "@/lib/api";
import { STAGES, stageOf } from "@/lib/stages";

const W0 = { sem: 40, sk: 40, exp: 20 };

function Content() {
  const { id } = useParams();
  const [offer, setOffer] = useState(null), [rows, setRows] = useState(null), [stats, setStats] = useState(null);
  const [view, setView] = useState("classement"), [error, setError] = useState(""), [reveal, setReveal] = useState(false);
  const [flt, setFlt] = useState({ statut: "", min_score: "", competence: "", tri: "score" });
  const [w, setW] = useState(W0), [over, setOver] = useState(""), [pending, setPending] = useState(null), [toast, setToast] = useState("");

  const load = useCallback(async () => {
    const p = new URLSearchParams();
    Object.entries(flt).forEach(([k, v]) => v !== "" && p.set(k, v));
    if (JSON.stringify(w) !== JSON.stringify(W0)) { p.set("w_sem", w.sem / 100); p.set("w_sk", w.sk / 100); p.set("w_exp", w.exp / 100); }
    try {
      const [r, s] = await Promise.all([api(`/offres/${id}/candidatures?${p}`), api(`/offres/${id}/stats`)]);
      setRows(r); setStats(s);
    } catch (e) { setError(e.message); }
  }, [id, flt, w]);

  useEffect(() => { api(`/offres/${id}`).then(setOffer).catch((e) => setError(e.message)); }, [id]);
  useEffect(() => { const t = setTimeout(load, 180); return () => clearTimeout(t); }, [load]);
  useEffect(() => { if (!stats?.en_analyse) return; const t = setInterval(load, 3000); return () => clearInterval(t); }, [stats?.en_analyse, load]);

  const ask = (r, statut) => { if (statut !== r.statut) setPending({ id: r.id, numero: r.numero, statut }); };
  async function confirmStatus(message, notifier) {
    try {
      const res = await api(`/candidatures/${pending.id}/statut`, { method: "PATCH", body: { statut: pending.statut, message, notifier } });
      setToast(res.email_info); setTimeout(() => setToast(""), 6000);
    } catch (e) { setError(e.message); }
    setPending(null); load();
  }
  async function offerAction(action) {
    try { setOffer(await api(`/offres/${id}/${action}`, { method: "POST" })); } catch (e) { setError(e.message); }
  }
  const name = (r) => <span className="blind-name">{r.candidat}</span>;
  const f = (k) => (e) => setFlt({ ...flt, [k]: e.target.value });

  return (
    <div className={reveal ? "reveal" : ""}>
      <div className="row between">
        <h1 style={{ marginBottom: 0 }}>{offer?.titre || "…"}</h1>
        <div className="row">
          <Link className="btn ghost small" href={`/recruteur/offres/${id}/modifier`}>Modifier</Link>
          {offer?.statut !== "publiée" && <button className="btn small" onClick={() => offerAction("publier")}>Publier</button>}
          {offer?.statut === "publiée" && <button className="btn danger small" onClick={() => offerAction("cloturer")}>Clôturer</button>}
        </div>
      </div>
      <p className="muted">Offre {offer?.statut}. Les noms sont floutés par défaut pour juger sur pièces.</p>
      {error && <p className="error" role="alert">{error}</p>}
      {toast && <p className="ok-msg" role="status">{toast}</p>}
      <Charts stats={stats} />

      <div className="tabs" role="group" aria-label="Affichage">
        <button aria-pressed={view === "classement"} onClick={() => setView("classement")}>Classement</button>
        <button aria-pressed={view === "pipeline"} onClick={() => setView("pipeline")}>Les cinq stades</button>
        <button aria-pressed={reveal} onClick={() => setReveal(!reveal)}>{reveal ? "Flouter les noms" : "Révéler les noms"}</button>
      </div>

      <details className="tag" style={{ paddingTop: "1.8rem" }}>
        <summary>Régler la balance du score (simulation)</summary>
        <p>Le score officiel vaut 40 % sens du texte, 40 % compétences, 20 % expérience. Déplacez les curseurs pour voir comment le classement réagit, sans rien modifier en base.</p>
        {[["sem", "Sens du texte"], ["sk", "Compétences"], ["exp", "Expérience"]].map(([k, l]) => (
          <div className="part" key={k}><label htmlFor={"w" + k} style={{ margin: 0 }}>{l}</label>
            <input id={"w" + k} type="range" min="0" max="100" value={w[k]} onChange={(e) => setW({ ...w, [k]: Number(e.target.value) })} /><b>{w[k]} %</b></div>))}
        <button className="btn ghost small" onClick={() => setW(W0)}>Revenir à 40 / 40 / 20</button>
      </details>

      <div className="filters">
        <div><label htmlFor="fs">Stade</label><select id="fs" value={flt.statut} onChange={f("statut")}><option value="">Tous</option>{STAGES.map((s) => <option key={s.statut} value={s.statut}>{s.stade} ({s.statut})</option>)}</select></div>
        <div><label htmlFor="fm">Score minimum</label><input id="fm" type="number" min="0" max="100" value={flt.min_score} onChange={f("min_score")} /></div>
        <div><label htmlFor="fc">Compétences (séparées par des virgules)</label><input id="fc" placeholder="Python, Docker" value={flt.competence} onChange={f("competence")} /></div>
        <div><label htmlFor="ft">Trier par</label><select id="ft" value={flt.tri} onChange={f("tri")}><option value="score">Score</option><option value="date">Date de dépôt</option><option value="annees">Expérience</option></select></div>
      </div>

      {rows === null ? <p className="muted">Les spécimens arrivent…</p> : rows.length === 0 ? <p>Aucune candidature ne correspond à ces filtres.</p> :
      view === "classement" ? (
        <div className="scroll"><table>
          <thead><tr><th>Spécimen</th><th>Score</th><th>Expérience</th><th>Compétences obligatoires manquantes</th><th>Stade</th></tr></thead>
          <tbody>{rows.map((r) => (
            <tr key={r.id}>
              <td><Link href={`/recruteur/candidatures/${r.id}`}><span className="num">n° {r.numero}</span></Link><br />{name(r)}{r.alertes && <span className="chip" title="Texte suspect dans le CV">à vérifier</span>}</td>
              <td>{r.analyse === "terminee" ? <><b className="num">{r.score?.toFixed(0)}</b><div className="meter" style={{ width: 90 }}><i style={{ width: `${r.score}%`, background: "var(--rot)" }} /></div></> : <span className="muted">{r.analyse === "erreur" ? "échec d'analyse" : "analyse…"}</span>}</td>
              <td>{r.annees != null ? `${r.annees} an(s)` : "–"}</td>
              <td>{r.manquantes.length ? r.manquantes.join(", ") : <span className="muted">aucune</span>}</td>
              <td><label className="sr" htmlFor={"s" + r.id}>Stade du spécimen {r.numero}</label>
                <select id={"s" + r.id} value={r.statut} onChange={(e) => ask(r, e.target.value)}>{STAGES.map((s) => <option key={s.statut} value={s.statut}>{s.stade} ({s.statut})</option>)}</select></td>
            </tr>))}</tbody></table></div>
      ) : (
        <div className="kanban">
          {STAGES.map((s) => (
            <section key={s.statut} className={`lane ${over === s.statut ? "over" : ""}`} onDragOver={(e) => { e.preventDefault(); setOver(s.statut); }} onDragLeave={() => setOver("")}
              onDrop={(e) => { e.preventDefault(); setOver(""); const aid = Number(e.dataTransfer.getData("text")); const rr = rows.find((x) => x.id === aid); if (rr) ask(rr, s.statut); }}>
              <h3>{s.stade}</h3><small>{s.statut}</small>
              {rows.filter((r) => r.statut === s.statut).map((r) => (
                <div key={r.id} className="specimen" draggable onDragStart={(e) => e.dataTransfer.setData("text", String(r.id))}>
                  <Link href={`/recruteur/candidatures/${r.id}`}>n° {r.numero}</Link> <b>{r.score?.toFixed(0) ?? "…"}</b><br />{name(r)}
                </div>))}
            </section>))}
        </div>)}
      {view === "pipeline" && <p className="muted">Glissez un spécimen d'une colonne à l'autre pour changer son stade.</p>}
      <StatusModal pending={pending && { ...pending, offre: offer?.titre }} onConfirm={confirmStatus} onCancel={() => setPending(null)} onPlanned={() => { setPending(null); setToast("Entretien proposé au candidat : il doit confirmer le créneau."); load(); }} />
    </div>
  );
}
export default function Page() { return <Guard roles={["recruteur", "admin"]}><Content /></Guard>; }
