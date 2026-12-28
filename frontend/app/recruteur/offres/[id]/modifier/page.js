"use client";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import Guard from "@/components/Guard";
import OfferForm from "@/components/OfferForm";
import { api } from "@/lib/api";

function Content() {
  const { id } = useParams(), router = useRouter();
  const [o, setO] = useState(null), [busy, setBusy] = useState(false), [error, setError] = useState("");
  useEffect(() => { api(`/offres/${id}`).then(setO).catch((e) => setError(e.message)); }, [id]);
  async function save(body) {
    setBusy(true); setError("");
    try { await api(`/offres/${id}`, { method: "PUT", body }); router.push(`/recruteur/offres/${id}`); }
    catch (e) { setError(e.message); setBusy(false); }
  }
  if (!o) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  return <><h1 style={{ fontSize: "clamp(2.2rem,5vw,4rem)" }}>Modifier l'offre</h1>
    <p className="muted">Les scores des candidatures existantes seront recalculés à l'enregistrement.</p>
    <OfferForm initial={o} onSave={save} busy={busy} error={error} /></>;
}
export default function Page() { return <Guard roles={["recruteur", "admin"]}><Content /></Guard>; }
