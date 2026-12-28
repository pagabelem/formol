"use client";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import Guard from "@/components/Guard";
import { api } from "@/lib/api";
import { ago } from "@/lib/dates";

function Content() {
  const router = useRouter();
  const [filter, setFilter] = useState("toutes"), [data, setData] = useState(null), [error, setError] = useState("");
  const load = useCallback(() => api(`/me/notifications?statut=${filter}&limit=100`).then(setData).catch((e) => setError(e.message)), [filter]);
  useEffect(() => { load(); const t = setInterval(load, 20000); return () => clearInterval(t); }, [load]);
  async function open(n) { if (!n.lu) await api(`/me/notifications/${n.id}/lire`, { method: "POST" }).catch(() => {}); if (n.lien) router.push(n.lien); else load(); }
  const toggle = async (n) => { await api(`/me/notifications/${n.id}/${n.lu ? "non-lue" : "lire"}`, { method: "POST" }); load(); };
  return (
    <>
      <div className="page-head"><div><h1>Notifications</h1><p className="muted" style={{ margin: 0 }}>{data ? `${data.non_lues} non lue${data.non_lues > 1 ? "s" : ""}` : ""}</p></div>
        <div className="row"><div className="tabs" style={{ margin: 0 }}>{[["toutes", "Toutes"], ["non_lues", "Non lues"]].map(([k, l]) => <button key={k} aria-pressed={filter === k} onClick={() => setFilter(k)}>{l}</button>)}</div>
          <button className="btn ghost" disabled={!data?.non_lues} onClick={async () => { await api("/me/notifications/tout-lire", { method: "POST" }); load(); }}>Tout marquer comme lu</button></div></div>
      {error && <p className="error" role="alert">{error}</p>}
      {data?.notifications.length === 0 && <div className="tag"><p style={{ margin: 0 }}>{filter === "non_lues" ? "Tout est lu. Rien de nouveau !" : "Aucune notification pour l'instant."}</p></div>}
      <div className="tag" style={{ padding: 0 }}>
        {data?.notifications.map((n) => (
          <div key={n.id} className={`notif-row ${n.lu ? "" : "unread"}`}>
            <button className="notif-main" onClick={() => open(n)}><b>{n.titre}{n.compteur > 1 && <span className="badge" style={{ marginLeft: ".5rem" }}>{n.compteur}</span>}</b>{n.corps && <span>{n.corps}</span>}<small>{ago(n.date)}</small></button>
            <button className="link" onClick={() => toggle(n)}>{n.lu ? "Marquer non lue" : "Marquer lue"}</button>
          </div>))}
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur", "admin"]}><Content /></Guard>; }
