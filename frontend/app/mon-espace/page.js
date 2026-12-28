"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Guard from "@/components/Guard";
import { api, logout } from "@/lib/api";
import { fmtDate, stageOf } from "@/lib/stages";

function Content() {
  const router = useRouter();
  const [rows, setRows] = useState(null), [error, setError] = useState(""), [sent, setSent] = useState(false);
  const load = () => api("/me/candidatures").then(setRows).catch((e) => setError(e.message));
  useEffect(() => { setSent(new URLSearchParams(window.location.search).get("envoye") === "1"); load(); const t = setInterval(load, 8000); return () => clearInterval(t); }, []);

  async function exportData() {
    const data = await api("/me/export");
    const url = URL.createObjectURL(new Blob([JSON.stringify(data, null, 2)], { type: "application/json" }));
    Object.assign(document.createElement("a"), { href: url, download: "mes-donnees-formol.json" }).click();
  }
  async function erase() {
    if (!confirm("Effacer définitivement vos CV, lettres, analyses et candidatures, et supprimer votre compte ?")) return;
    await api("/me/donnees?supprimer_compte=true", { method: "DELETE" });
    logout(); router.push("/");
  }
  return (
    <>
      <div className="page-head"><h1>Mes candidatures</h1><Link className="btn" href="/">Voir les offres</Link></div>
      {sent && <p className="ok-msg" role="status">Candidature envoyée ! Un email de confirmation vous a été adressé. Vous serez prévenu·e à chaque changement de statut.</p>}
      {error && <p className="error">{error}</p>}
      {rows?.length === 0 && <div className="tag"><h2>Pas encore de candidature</h2><p>Parcourez les offres : vous verrez votre pourcentage de réussite estimé avant de postuler.</p></div>}
      <div className="grid">
        {rows?.map((c) => { const s = stageOf(c.statut); return (
          <article key={c.id} className="tag">
            <span className="badge">{c.statut}</span> <small>{s.stade}</small>
            <h3 style={{ marginTop: ".6rem" }}><Link href={`/offres/${c.offre_id}`} style={{ color: "inherit" }}>{c.offre}</Link></h3>
            <p className="muted" style={{ margin: 0 }}>Envoyée le {fmtDate(c.date)}, CV : {c.cv}{c.lettre && ", lettre jointe"}</p>
            <p className="muted" style={{ fontSize: ".9rem", margin: ".4rem 0 0" }}>{c.analyse === "terminee" ? "CV analysé." : c.analyse === "erreur" ? "L'analyse a échoué : le recruteur lira votre CV directement." : "Analyse du CV en cours…"}</p>
          </article>); })}
      </div>
      <section className="tag" style={{ marginTop: "1rem" }}>
        <h2>Mes données</h2>
        <p>Récupérez tout ce que Formol conserve sur vous, ou tout effacer.</p>
        <div className="row"><button className="btn ghost" onClick={exportData}>Exporter mes données</button><button className="btn danger" onClick={erase}>Effacer mes données et mon compte</button></div>
      </section>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat"]}><Content /></Guard>; }
