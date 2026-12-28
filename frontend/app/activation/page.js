"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { api, setAuth } from "@/lib/api";

export default function Activation() {
  const router = useRouter();
  const [state, setState] = useState("loading"), [error, setError] = useState("");
  useEffect(() => {
    const token = new URLSearchParams(window.location.search).get("token");
    if (!token) { setState("error"); setError("Lien incomplet."); return; }
    api("/auth/activer", { method: "POST", body: { token } })
      .then((res) => { setAuth(res); setState("ok"); setTimeout(() => router.push("/"), 1800); })
      .catch((e) => { setState("error"); setError(e.message); });
  }, [router]);
  return (
    <div className="tag" style={{ maxWidth: 520, margin: "4rem auto", textAlign: "center" }}>
      {state === "loading" && <h1 style={{ fontSize: "2rem" }}>Activation en cours…</h1>}
      {state === "ok" && <><h1 style={{ fontSize: "2rem" }}>Compte activé</h1><p style={{ margin: "0 auto" }}>Bienvenue ! Vous êtes connecté·e, redirection vers les offres…</p></>}
      {state === "error" && <><h1 style={{ fontSize: "2rem" }}>Activation impossible</h1><p className="error" role="alert">{error}</p><Link className="btn" href="/connexion">Retour à la connexion</Link></>}
    </div>
  );
}
