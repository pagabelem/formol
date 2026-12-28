"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { createPortal } from "react-dom";
import { api } from "@/lib/api";
import { ago } from "@/lib/dates";
import { useAuth } from "@/lib/useAuth";
import Icon from "./Icon";

// Cloche de notifications : le badge s'incrémente à chaque événement non consulté, se décrémente à la lecture ; « tout lire » vide le compteur.
export default function NotificationBell({ placement = "side" }) {
  const auth = useAuth(), router = useRouter();
  const [count, setCount] = useState(0), [open, setOpen] = useState(false), [items, setItems] = useState(null);
  const refresh = useCallback(() => api("/me/notifications/compteur").then((r) => setCount(r.non_lues)).catch(() => {}), []);
  useEffect(() => { if (!auth) return; refresh(); const t = setInterval(refresh, 20000); return () => clearInterval(t); }, [auth, refresh]);
  useEffect(() => {
    if (!open) return;
    api("/me/notifications?limit=8").then((r) => { setItems(r.notifications); setCount(r.non_lues); }).catch(() => setItems([]));
    const esc = (e) => e.key === "Escape" && setOpen(false);
    document.addEventListener("keydown", esc);
    return () => document.removeEventListener("keydown", esc);
  }, [open]);
  if (!auth) return null;

  async function go(n) {
    if (!n.lu) { const r = await api(`/me/notifications/${n.id}/lire`, { method: "POST" }).catch(() => null); if (r) setCount(r.non_lues); }
    setOpen(false);
    if (n.lien) router.push(n.lien);
  }
  async function readAll() { await api("/me/notifications/tout-lire", { method: "POST" }); setCount(0); setItems((l) => l?.map((n) => ({ ...n, lu: true }))); }
  return (
    <div className={`bell-wrap in-${placement}`}>
      <button className="bell" onClick={() => setOpen(true)} aria-haspopup="dialog" aria-expanded={open} aria-label={`Notifications, ${count} non lue${count > 1 ? "s" : ""}`}>
        <Icon name="bell" />{count > 0 && <span className="bell-badge" aria-hidden="true">{count > 99 ? "99+" : count}</span>}
      </button>
      {open && createPortal(       // rendue directement dans <body> : aucune carte ni barre ne peut la recouvrir
        <div className="modal-back notif-back" onMouseDown={(e) => e.target === e.currentTarget && setOpen(false)}>
          <div className="modal notif-modal" role="dialog" aria-modal="true" aria-label="Notifications">
            <div className="row between notif-head">
              <h2>Notifications</h2>
              <div className="row">
                <button className="link" onClick={readAll} disabled={count === 0}>Tout marquer comme lu</button>
                <button className="mini" onClick={() => setOpen(false)} aria-label="Fermer" autoFocus>✕</button>
              </div>
            </div>
            <ul className="bell-list">
              {items === null && <li className="muted" style={{ padding: "1rem" }}>Chargement…</li>}
              {items?.length === 0 && <li className="muted" style={{ padding: "1rem" }}>Rien pour l'instant.</li>}
              {items?.map((n) => (
                <li key={n.id}><button className={`bell-item ${n.lu ? "" : "unread"}`} onClick={() => go(n)}>
                  <b>{n.titre}{n.compteur > 1 && <span className="badge" style={{ marginLeft: ".4rem" }}>{n.compteur}</span>}</b>
                  {n.corps && <span>{n.corps}</span>}<small>{ago(n.date)}</small></button></li>))}
            </ul>
            <Link href="/notifications" className="bell-all" onClick={() => setOpen(false)}>Voir toutes les notifications</Link>
          </div>
        </div>, document.body)}
    </div>
  );
}
