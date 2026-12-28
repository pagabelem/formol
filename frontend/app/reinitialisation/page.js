"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { api } from "@/lib/api";

export default function Reset() {
  const [token, setToken] = useState(""), [pw, setPw] = useState(""), [pw2, setPw2] = useState("");
  const [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  useEffect(() => { setToken(new URLSearchParams(window.location.search).get("token") || ""); }, []);
  async function submit(e) {
    e.preventDefault(); setError("");
    if (pw !== pw2) return setError("Les deux mots de passe ne correspondent pas.");
    setBusy(true);
    try { setMsg((await api("/auth/mot-de-passe/reinitialiser", { method: "POST", body: { token, password: pw } })).message); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <form className="tag" style={{ maxWidth: 520, margin: "3rem auto" }} onSubmit={submit}>
      <h1 style={{ fontSize: "2rem" }}>Nouveau mot de passe</h1>
      {msg ? <><p className="ok-msg" role="status">{msg}</p><Link className="btn" href="/connexion">Se connecter</Link></> : <>
        <label htmlFor="p1">Nouveau mot de passe (8 caractères minimum)</label><input id="p1" type="password" required minLength={8} value={pw} onChange={(e) => setPw(e.target.value)} autoComplete="new-password" />
        <label htmlFor="p2">Confirmez le mot de passe</label><input id="p2" type="password" required minLength={8} value={pw2} onChange={(e) => setPw2(e.target.value)} autoComplete="new-password" />
        {error && <p className="error" role="alert">{error} <Link href="/mot-de-passe-oublie">Refaire une demande</Link></p>}
        <p style={{ marginTop: "1rem" }}><button className="btn" disabled={busy || !token}>Enregistrer le mot de passe</button></p></>}
    </form>
  );
}
