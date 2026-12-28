"use client";
import { useRouter } from "next/navigation";
import { useEffect } from "react";
import { useAuth } from "@/lib/useAuth";

export default function Guard({ roles, children }) {
  const auth = useAuth(), router = useRouter();
  useEffect(() => { if (auth === null) router.replace("/connexion"); }, [auth, router]);
  if (!auth) return <p className="muted">Ouverture du bocal…</p>;
  if (!roles.includes(auth.role)) return <div className="tag"><h2>Cette étagère n'est pas pour vous</h2><p>Votre compte ({auth.role}) n'a pas accès à cette page.</p></div>;
  return children;
}
