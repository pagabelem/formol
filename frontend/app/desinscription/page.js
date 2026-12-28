"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function Unsubscribe() {
  const [state, setState] = useState({ s: "idle", m: "" }), [token, setToken] = useState("");
  useEffect(() => { setToken(new URLSearchParams(window.location.search).get("token") || ""); }, []);
  const go = () => api("/public/abonnement/desinscrire", { method: "POST", body: { token } }).then((r) => setState({ s: "ok", m: r.message })).catch((e) => setState({ s: "error", m: e.message }));
  return (
    <div className="tag" style={{ maxWidth: 520, margin: "3rem auto", textAlign: "center" }}>
      <h1 style={{ fontSize: "2rem" }}>Se désabonner</h1>
      {state.s === "idle" ? <><p style={{ margin: "0 auto 1rem" }}>Vous ne recevrez plus nos emails de nouveautés.</p><button className="btn" onClick={go} disabled={!token}>Confirmer la désinscription</button></>
        : <p className={state.s === "error" ? "error" : "ok-msg"} role="status">{state.m}</p>}
      <p style={{ marginTop: "1rem" }}><Link href="/">Retour à l'accueil</Link></p>
    </div>
  );
}
