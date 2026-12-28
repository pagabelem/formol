"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import Guard from "@/components/Guard";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";

const TONE = { PROPOSE: "", CONFIRME: "green", LIEN_ENVOYE: "green", EN_COURS: "green", TERMINE: "grey", DECISION: "grey", ANNULE: "red", REFUSE: "red", REPROGRAMMATION: "", ABSENCE_CANDIDAT: "red" };

function Content() {
  const auth = useAuth();
  const [rows, setRows] = useState(null), [error, setError] = useState(""), [tab, setTab] = useState("venir");
  useEffect(() => { api(`/entretiens${tab === "venir" ? "?a_venir=true" : ""}`).then(setRows).catch((e) => setError(e.message)); }, [tab]);
  const candidate = auth?.role === "candidat";
  const toAnswer = rows?.filter((e) => e.actions.includes("accepter")) || [];
  return (
    <>
      <div className="page-head"><div><h1>Entretiens</h1><p className="muted" style={{ margin: 0 }}>Visioconférence intégrée à la plateforme. Heures affichées dans votre fuseau.</p></div>
        <div className="tabs" style={{ margin: 0 }}>{[["venir", "À venir"], ["tous", "Historique"]].map(([k, l]) => <button key={k} aria-pressed={tab === k} onClick={() => { setRows(null); setTab(k); }}>{l}</button>)}</div></div>
      {error && <p className="error" role="alert">{error}</p>}
      {candidate && toAnswer.length > 0 && <p className="ok-msg" role="status"><b>{toAnswer.length} proposition{toAnswer.length > 1 ? "s" : ""} d'entretien en attente de votre réponse.</b> {" "}
        <Link href="/disponibilites">Mettre à jour mes disponibilités</Link></p>}
      {rows?.length === 0 && <div className="tag"><p style={{ margin: 0 }}>{tab === "venir" ? "Aucun entretien à venir." : "Aucun entretien pour l'instant."}{candidate && <> Renseignez vos <Link href="/disponibilites">disponibilités</Link> pour faciliter la planification.</>}</p></div>}
      <div className="grid">
        {rows?.map((e) => (
          <article key={e.id} className="tag">
            <div className="row between"><span className={`badge ${TONE[e.statut]}`}>{e.statut_label}</span><small>{e.duree_min} min</small></div>
            <h3 style={{ marginTop: ".6rem" }}>{e.titre}</h3>
            <p style={{ margin: 0 }}><b>{e.debut_local}</b></p>
            <p className="muted" style={{ margin: ".2rem 0 0" }}>{e.offre}{!candidate && <> · dossier n° {e.numero} · <span className="blind-name">{e.candidat}</span></>}</p>
            {e.actions.includes("accepter") && <p className="badge" style={{ marginTop: ".6rem" }}>Votre réponse est attendue</p>}
            {e.peut_rejoindre && <p><span className="badge green">Salle ouverte</span></p>}
            <Link href={`/entretiens/${e.id}`} className="cover" aria-label={`Ouvrir l'entretien ${e.titre}`} />
          </article>))}
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur"]}><Content /></Guard>; }
