"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { logout } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";
import Eye from "./Eye";

export default function Nav() {
  const auth = useAuth(), router = useRouter();
  const home = auth?.role === "recruteur" ? "/recruteur" : auth?.role === "admin" ? "/admin" : "/";
  return (
    <header className="nav">
      <Link href={home} className="brand" aria-label="Formol, accueil">
        <Eye /> <span>Formol</span>
      </Link>
      <nav aria-label="Navigation principale">
        <Link href="/">Offres ouvertes</Link>
        {auth?.role === "candidat" && <Link href="/mon-espace">Mes candidatures</Link>}
        {auth?.role === "recruteur" && <Link href="/recruteur">Le cabinet</Link>}
        {auth?.role === "admin" && <Link href="/admin">Le registre</Link>}
        {auth
          ? <button className="link" onClick={() => { logout(); router.push("/"); }}>Quitter ({auth.nom || auth.email})</button>
          : <Link href="/connexion" className="btn small">Se connecter</Link>}
      </nav>
    </header>
  );
}
