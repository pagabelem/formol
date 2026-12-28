"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, setAuth } from "@/lib/api";
import { useConfig } from "@/lib/useConfig";

const DEMO = [["Recruteur", "recruteur@formol.dev"], ["Candidat", "candidat@formol.dev"], ["Administrateur", "admin@formol.dev"]];

export default function Login() {
  const router = useRouter(), cfg = useConfig();
  const [mode, setMode] = useState("login");
  const [f, setF] = useState({ email: "", password: "", nom: "" });
  const [error, setError] = useState(""), [info, setInfo] = useState(""), [busy, setBusy] = useState(false), [needsActivation, setNeedsActivation] = useState(false);
  useEffect(() => { if (new URLSearchParams(window.location.search).get("mode") === "register") setMode("register"); }, []);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  async function submit(e) {
    e.preventDefault(); setBusy(true); setError(""); setInfo(""); setNeedsActivation(false);
    try {
      const res = await api(mode === "login" ? "/auth/login" : "/auth/register", { method: "POST", body: mode === "login" ? { email: f.email, password: f.password } : f });
      if (res.activation_requise) { setInfo(res.message); setMode("login"); return; }
      setAuth(res);
      router.push(res.role === "recruteur" ? "/recruteur" : res.role === "admin" ? "/admin" : "/");
    } catch (err) { setError(err.message); setNeedsActivation(err.message.startsWith("Compte non activé")); } finally { setBusy(false); }
  }
  async function resend() {
    const r = await api("/auth/activation/renvoyer", { method: "POST", body: { email: f.email } }).catch((e) => ({ message: e.message }));
    setInfo(r.message); setError(""); setNeedsActivation(false);
  }
  return (
    <div className="cols" style={{ maxWidth: cfg.demo ? 980 : 560, margin: "2rem auto 0", ...(!cfg.demo && { gridTemplateColumns: "1fr" }) }}>
      <form className="tag" onSubmit={submit}>
        <h1 style={{ fontSize: "2rem" }}>{mode === "login" ? "Content de vous revoir" : "Créer un compte candidat"}</h1>
        {mode === "register" && <><label htmlFor="nom">Nom complet</label><input id="nom" value={f.nom} onChange={set("nom")} autoComplete="name" /></>}
        <label htmlFor="email">Email</label><input id="email" type="email" required value={f.email} onChange={set("email")} autoComplete="email" />
        <label htmlFor="pw">Mot de passe {mode === "register" && "(8 caractères minimum)"}</label>
        <input id="pw" type="password" required minLength={mode === "register" ? 8 : 1} value={f.password} onChange={set("password")} autoComplete={mode === "login" ? "current-password" : "new-password"} />
        {error && <p className="error" role="alert">{error} {needsActivation && <button type="button" className="link" onClick={resend}>Renvoyer l'email d'activation</button>}</p>}
        {info && <p className="ok-msg" role="status">{info}</p>}
        <div className="row" style={{ marginTop: "1.2rem" }}>
          <button className="btn" disabled={busy}>{mode === "login" ? "Se connecter" : "Créer mon compte"}</button>
          {mode === "login" && <Link href="/mot-de-passe-oublie">Mot de passe oublié ?</Link>}
        </div>
        {(mode === "login" ? cfg.inscription_ouverte : true) && (
          <p style={{ marginTop: "1.2rem" }}><button type="button" className="link" onClick={() => { setMode(mode === "login" ? "register" : "login"); setError(""); setInfo(""); }}>
            {mode === "login" ? "Pas encore de compte ? Créer un compte candidat" : "J'ai déjà un compte"}</button></p>)}
        {mode === "register" && <p className="muted">Un email d'activation vous sera envoyé : cliquez sur le lien pour activer votre compte.</p>}
      </form>
      {cfg.demo && <aside className="tag">
        <h3>Comptes de démonstration</h3>
        <p>Mot de passe commun : <b>Demo1234!</b></p>
        {DEMO.map(([r, m]) => <p key={m} style={{ margin: ".3rem 0" }}><button className="link" onClick={() => { setMode("login"); setF({ ...f, email: m, password: "Demo1234!" }); }}>{r} : {m}</button></p>)}
        <p className="muted" style={{ marginTop: "1rem" }}>Les comptes recruteurs et administrateurs sont créés par un administrateur.</p>
      </aside>}
    </div>
  );
}
