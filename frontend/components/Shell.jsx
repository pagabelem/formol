"use client";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { logout } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";
import { useConfig } from "@/lib/useConfig";
import Avatar from "./Avatar";
import Eye from "./Eye";
import Icon from "./Icon";
import NotificationBell from "./NotificationBell";

const MENUS = {
  candidat: [["/mon-espace", "Mes candidatures", "file"], ["/mes-cv", "Mes CV", "cv"], ["/entretiens", "Entretiens", "video"], ["/messages", "Messages", "chat"], ["/notifications", "Notifications", "bell"], ["/disponibilites", "Disponibilités", "calendar"], ["/profil", "Mon profil", "user"]],
  recruteur: [["/recruteur", "Le cabinet", "chart"], ["/recruteur/offres/nouvelle", "Créer une offre", "plus"], ["/entretiens", "Entretiens", "video"], ["/messages", "Messages", "chat"], ["/notifications", "Notifications", "bell"], ["/profil", "Mon profil", "user"]],
  admin: [["/admin", "Administration", "shield"], ["/recruteur", "Le cabinet", "chart"], ["/notifications", "Notifications", "bell"], ["/profil", "Mon profil", "user"]],
};
const HOME = { candidat: "/mon-espace", recruteur: "/recruteur", admin: "/admin" };
// Pages « visiteur » : barre de navigation en haut et pied de page, pas de barre latérale.
const PUBLIC = (p) => p === "/" || p === "/connexion" || p === "/activation" || p === "/mot-de-passe-oublie" || p === "/reinitialisation" || p.startsWith("/offres");

function PublicLayout({ children, auth, cfg, path }) {
  const router = useRouter();
  return (
    <div className="pub">
      {cfg.annonce && <div className="banner" role="status">{cfg.annonce}</div>}
      <header className="pub-nav">
        <div className="in">
          <Link href="/" className="brand" aria-label={`${cfg.nom_site}, accueil`}><Eye size={44} /><span>{cfg.nom_site}</span></Link>
          <nav aria-label="Navigation principale">
            <Link href="/#offres">Offres</Link><Link href="/#fonctionnement">Comment ça marche</Link><Link href="/#recruteurs">Recruteurs</Link>
          </nav>
          <div className="right">
            {auth ? (
              <>
                <Link href={HOME[auth.role] || "/"} className="btn small">Mon espace</Link>
                <NotificationBell placement="top" />
                <Link href="/profil" aria-label="Mon profil"><Avatar photo={auth.photo} nom={auth.nom || auth.email} size={38} /></Link>
                <button className="link" onClick={() => { logout(); router.push("/"); }}>Déconnexion</button>
              </>
            ) : (
              <>
                <Link href="/connexion" className="btn ghost small">Se connecter</Link>
                {cfg.inscription_ouverte && <Link href="/connexion?mode=register" className="btn small">Créer un compte</Link>}
              </>)}
          </div>
        </div>
      </header>
      <main className={path === "/" ? "pub-main" : "pub-main page-narrow"}>{children}</main>
      <footer className="pub-footer">
        <div className="wrap">
          <div><div className="brand" style={{ color: "#fff", marginBottom: ".8rem" }}><Eye size={40} /><span>{cfg.nom_site}</span></div>
            <p style={{ maxWidth: "34ch" }}>Un recrutement plus juste : des scores qui s'expliquent, des noms qui se cachent, des données qui s'effacent.</p></div>
          <div><h4>Candidats</h4><Link href="/#offres">Offres ouvertes</Link><Link href="/connexion?mode=register">Créer un compte</Link><Link href="/connexion">Se connecter</Link></div>
          <div><h4>Recruteurs</h4><Link href="/#recruteurs">Pourquoi Formol</Link>{cfg.email_contact && <a href={`mailto:${cfg.email_contact}`}>Demander un accès</a>}</div>
          <div><h4>Confiance</h4><span style={{ display: "block", marginBottom: ".4rem" }}>Score sans nom ni photo</span><span style={{ display: "block", marginBottom: ".4rem" }}>Export et effacement des données</span><span style={{ display: "block" }}>Aucune décision automatique</span></div>
          <div className="legal">© {new Date().getFullYear()} {cfg.nom_site}. {cfg.email_contact && <>Contact : <a href={`mailto:${cfg.email_contact}`} style={{ display: "inline" }}>{cfg.email_contact}</a></>}</div>
        </div>
      </footer>
    </div>
  );
}

export default function Shell({ children }) {
  const auth = useAuth(), cfg = useConfig(), path = usePathname(), router = useRouter();
  if (/^\/entretiens\/\d+\/salle/.test(path)) return <>{children}</>;      // salle de visioconférence : plein écran, sans barre latérale
  if (PUBLIC(path)) return <PublicLayout auth={auth} cfg={cfg} path={path}>{children}</PublicLayout>;

  const items = MENUS[auth?.role] || [];
  const active = (href) => path === href || (path.startsWith(href + "/") && !items.some(([h]) => h !== href && h.startsWith(href + "/") && path.startsWith(h)));
  return (
    <div className="app">
      <aside className="side">
        <Link href="/" className="brand" aria-label={`${cfg.nom_site}, site public`}><Eye size={46} /><span>{cfg.nom_site}</span></Link>
        <nav aria-label="Navigation principale">
          {items.map(([href, label, icon]) => <Link key={href} href={href} className={active(href) ? "on" : ""}><Icon name={icon} />{label}</Link>)}
          <Link href="/"><Icon name="home" />Site public</Link>
        </nav>
        <div className="side-foot">
          {auth ? (
            <>
              <div className="row between" style={{ padding: "0 .3rem" }}><small style={{ color: "#a79fd6" }}>Notifications</small><NotificationBell placement="side" /></div>
              <Link href="/profil" className="me"><Avatar photo={auth.photo} nom={auth.nom || auth.email} size={38} /><span><b>{auth.nom || auth.email}</b><small>{auth.role}</small></span></Link>
              <button className="side-out" onClick={() => { logout(); router.push("/"); }}><Icon name="logout" />Se déconnecter</button>
            </>
          ) : <Link href="/connexion" className="btn lime">Se connecter</Link>}
        </div>
      </aside>
      <div className="content-wrap">
        {cfg.annonce && <div className="banner" role="status">{cfg.annonce}</div>}
        <main className="content">{children}</main>
        <footer>Les scores s'expliquent, les noms se cachent, les données s'effacent.</footer>
      </div>
    </div>
  );
}
