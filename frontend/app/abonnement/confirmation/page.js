"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function Confirm() {
  const [state, setState] = useState({ s: "loading", m: "" });
  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) return setState({ s: "error", m: "Lien incomplet." });
    api("/public/abonnement/confirmer", { method: "POST", body: { token } }).then((r) => setState({ s: "ok", m: r.message })).catch((e) => setState({ s: "error", m: e.message }));
  }, []);
  return (
    <div className="tag" style={{ maxWidth: 520, margin: "3rem auto", textAlign: "center" }}>
      <h1 style={{ fontSize: "2rem" }}>{state.s === "ok" ? "Inscription confirmée" : state.s === "error" ? "Confirmation impossible" : "Confirmation en cours…"}</h1>
      {state.m && <p className={state.s === "error" ? "error" : "ok-msg"} role="status" style={{ margin: "1rem auto" }}>{state.m}</p>}
      <Link className="btn" href="/#offres">Voir les offres</Link>
    </div>
  );
}
