"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Charts from "@/components/Charts";
import Guard from "@/components/Guard";
import OfferCover from "@/components/OfferCover";
import { api } from "@/lib/api";

function Content() {
  const [d, setD] = useState(null), [error, setError] = useState("");
  useEffect(() => { api("/tableau-de-bord").then(setD).catch((e) => setError(e.message)); }, []);
  return (
    <>
      <div className="row between"><h1 style={{ fontSize: "clamp(2.2rem,5vw,4rem)" }}>Le cabinet</h1><Link href="/recruteur/offres/nouvelle" className="btn">Créer une offre</Link></div>
      {error && <p className="error">{error}</p>}
      {d && <Charts stats={d.global} />}
      <h2 style={{ marginTop: "2.5rem" }}>Mes offres</h2>
      {d?.offres.length === 0 && <p>Aucune offre pour l'instant. Créez la première.</p>}
      <div className="grid">
        {d?.offres.map((o, i) => (
          <article key={o.id} className="tag offer-card">
            <OfferCover offre={o} height={110}><div className="cover-badges"><span>{o.statut}</span><span>{o.total} candidature(s)</span></div></OfferCover>
            <div className="offer-body"><h3 className="clamp-2">{o.titre}</h3>
              <p className="muted" style={{ margin: 0 }}>{o.score_moyen != null ? `Score moyen ${o.score_moyen}` : "Pas encore de score"}</p></div>
            <Link href={`/recruteur/offres/${o.id}`} className="cover" aria-label={`Ouvrir ${o.titre}`} />
          </article>))}
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["recruteur", "admin"]}><Content /></Guard>; }
