"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import Guard from "@/components/Guard";
import OfferForm from "@/components/OfferForm";
import { api } from "@/lib/api";

function Content() {
  const router = useRouter(), [busy, setBusy] = useState(false), [error, setError] = useState("");
  async function save(body) {
    setBusy(true); setError("");
    try { const o = await api("/offres", { method: "POST", body }); router.push(`/recruteur/offres/${o.id}`); }
    catch (e) { setError(e.message); setBusy(false); }
  }
  return <><h1 style={{ fontSize: "clamp(2.2rem,5vw,4rem)" }}>Nouvelle offre</h1><OfferForm onSave={save} busy={busy} error={error} /></>;
}
export default function Page() { return <Guard roles={["recruteur", "admin"]}><Content /></Guard>; }
