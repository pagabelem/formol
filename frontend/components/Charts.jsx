import { STAGES } from "@/lib/stages";

export default function Charts({ stats }) {
  if (!stats) return null;
  const max = Math.max(1, ...stats.histogramme), total = Math.max(1, stats.total);
  return (
    <>
      <div className="stats">
        <div className="stat"><b>{stats.total}</b>candidatures</div>
        <div className="stat"><b>{stats.score_moyen ?? "–"}</b>score moyen</div>
        <div className="stat"><b>{stats.par_statut.entretien + stats.par_statut["présélectionné"]}</b>en lice</div>
        <div className="stat"><b>{stats.en_analyse}</b>en cours d'analyse</div>
      </div>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section>
          <h3>Répartition des scores</h3>
          <div className="columns" role="img" aria-label="Histogramme des scores par tranche de 10">
            {stats.histogramme.map((n, i) => <div key={i} title={`${i * 10} à ${i * 10 + 10} : ${n}`} style={{ height: `${(n / max) * 100}%` }} />)}
          </div>
          <div className="axis"><span>0</span><span>50</span><span>100</span></div>
        </section>
        <section>
          <h3>Stades des candidatures</h3>
          <div className="bar" role="img" aria-label="Répartition par statut">
            {STAGES.map((s) => <span key={s.statut} style={{ width: `${(stats.par_statut[s.statut] / total) * 100}%` }} title={`${s.stade} : ${stats.par_statut[s.statut]}`} />)}
          </div>
          <ul className="chips" style={{ marginTop: ".8rem" }}>{STAGES.map((s) => <li className="chip" key={s.statut}>{s.stade} {stats.par_statut[s.statut]}</li>)}</ul>
          {stats.competences_rares.length > 0 && <>
            <h3 style={{ marginTop: "1rem" }}>Compétences qui manquent le plus</h3>
            <ul className="chips">{stats.competences_rares.map(([n, k]) => <li key={n} className="chip ko">{n} ({k})</li>)}</ul></>}
        </section>
      </div>
    </>
  );
}
