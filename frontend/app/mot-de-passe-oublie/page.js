"use client";
import Link from "next/link";
import { useState } from "react";
import { api } from "@/lib/api";

export default function Forgot() {
  const [email, setEmail] = useState(""), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError("");
    try { setMsg((await api("/auth/mot-de-passe/oublie", { method: "POST", body: { email } })).message); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <form className="tag" style={{ maxWidth: 520, margin: "3rem auto" }} onSubmit={submit}>
      <h1 style={{ fontSize: "2rem" }}>Mot de passe oublié</h1>
      <p>Entrez l'email de votre compte : nous vous envoyons un lien pour choisir un nouveau mot de passe.</p>
      <label htmlFor="e">Email</label><input id="e" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="row" style={{ marginTop: "1rem" }}><button className="btn" disabled={busy}>Envoyer le lien</button><Link href="/connexion">Retour</Link></div>
    </form>
  );
}
