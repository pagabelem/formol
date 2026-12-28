"use client";
import Link from "next/link";
import { useEffect, useMemo, useState } from "react";
import OfferCover from "@/components/OfferCover";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/useAuth";
import { useConfig } from "@/lib/useConfig";

const DEMO = [
  { id: 3, titre: "Développeur Backend Python", competences: [{ categorie: "Backend" }] },
  { id: 8, titre: "Data Scientist NLP", competences: [{ categorie: "Données" }] },
];

function OfferCard({ o }) {
  return (
    <article className="tag offer-card">
      <OfferCover offre={o}><div className="cover-badges"><span>{o.type_contrat}</span>{o.localisation && <span>{o.localisation}</span>}</div></OfferCover>
      <div className="offer-body">
        <h3 className="clamp-2">{o.titre}</h3>
        <p className="muted" style={{ margin: ".2rem 0 .4rem" }}>{o.experience_min_annees > 0 ? `${o.experience_min_annees} ans d'expérience` : "Débutants acceptés"}</p>
        <ul className="chips">{o.competences.slice(0, 5).map((c) => <li key={c.nom} className={`chip ${c.obligatoire ? "req" : ""}`}>{c.nom}</li>)}</ul>
        <Link href={`/offres/${o.id}`} className="cover" aria-label={`Voir l'offre ${o.titre}`} />
      </div>
    </article>
  );
}

function Subscribe() {
  const [email, setEmail] = useState(""), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  async function go(e) {
    e.preventDefault(); setBusy(true); setError(""); setMsg("");
    try { setMsg((await api("/public/abonnement", { method: "POST", body: { email } })).message); setEmail(""); } catch (err) { setError(err.message); }
    setBusy(false);
  }
  return (
    <form onSubmit={go}>
      <label htmlFor="nl-email" style={{ marginTop: 0 }}>Votre adresse email</label>
      <div className="row" style={{ flexWrap: "nowrap" }}><input id="nl-email" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="vous@exemple.com" autoComplete="email" /><button className="btn" disabled={busy}>S'abonner</button></div>
      {msg && <p className="ok-msg" role="status">{msg}</p>}{error && <p className="error" role="alert">{error}</p>}
      <small>En vous abonnant, vous acceptez de recevoir nos emails ; vous confirmez votre inscription par un lien reçu par email.</small>
    </form>
  );
}

export default function Home() {
  const auth = useAuth(), cfg = useConfig();
  const [offers, setOffers] = useState(null), [error, setError] = useState(""), [q, setQ] = useState(""), [contrat, setContrat] = useState("");
  useEffect(() => { api("/public/offres").then(setOffers).catch((e) => setError(e.message)); }, []);
  const shown = useMemo(() => (offers || []).filter((o) => (!contrat || o.type_contrat === contrat) && `${o.titre} ${o.localisation} ${o.competences.map((c) => c.nom).join(" ")}`.toLowerCase().includes(q.toLowerCase())), [offers, q, contrat]);
  const search = (e) => { e.preventDefault(); document.getElementById("offres")?.scrollIntoView({ behavior: "smooth" }); };

  return (
    <>
      <section className="hero2">
        <div className="wrap">
          <div>
            <p className="eyebrow" style={{ color: "var(--lime)" }}>Recrutement intelligent et équitable</p>
            <h1>Trouvez le poste qui vous ressemble.</h1>
            <p className="lead">Postulez avec un CV déjà enregistré, voyez votre pourcentage de réussite avant d'envoyer, et suivez chaque étape par email. Les offres qui vous correspondent viennent à vous.</p>
            <form className="searchbar" onSubmit={search} role="search">
              <input aria-label="Rechercher une offre" placeholder="Poste, ville, compétence…" value={q} onChange={(e) => setQ(e.target.value)} />
              <select aria-label="Type de contrat" value={contrat} onChange={(e) => setContrat(e.target.value)} style={{ maxWidth: 160 }}><option value="">Tous contrats</option>{["CDI", "CDD", "Stage", "Alternance", "Freelance"].map((c) => <option key={c}>{c}</option>)}</select>
              <button className="btn">Rechercher</button>
            </form>
            {!auth && cfg.inscription_ouverte && <p style={{ color: "#e6e0ff" }}>Pas encore de compte ? <Link href="/connexion?mode=register" style={{ color: "var(--lime)", fontWeight: 700 }}>Créez le vôtre en une minute</Link></p>}
          </div>
          <div className="stack" aria-hidden="true">
            {DEMO.map((o, i) => (
              <div key={o.id} className={`mini-card c${i + 1}`}><OfferCover offre={o} height={110} /><div className="body"><h3>{o.titre}</h3><small>CDI · Rabat</small></div></div>))}
            <div className="pill">Compatibilité 92 %</div>
          </div>
        </div>
      </section>

      <div className="wrap">
        <div className="figures">
          <div><b>{offers ? offers.length : "…"}</b>offres ouvertes</div>
          <div><b>100 %</b>des scores expliqués</div>
          <div><b>0</b>nom ou photo dans le score</div>
          <div><b>1 clic</b>pour postuler avec votre CV</div>
        </div>

        <section className="section" id="offres">
          <div className="page-head"><div><p className="eyebrow">Offres ouvertes</p><h2 style={{ margin: 0 }}>Des postes qui recrutent maintenant</h2></div></div>
          {error && <p className="error">{error}</p>}
          {offers === null && !error && <p className="muted">Chargement des offres…</p>}
          {offers && shown.length === 0 && <p>Aucune offre ne correspond pour l'instant.</p>}
          <div className="grid">{shown.map((o) => <OfferCard key={o.id} o={o} />)}</div>
        </section>

        <section className="section" id="fonctionnement" style={{ paddingTop: 0 }}>
          <p className="eyebrow">Comment ça marche</p><h2>De votre CV à l'entretien, sans perdre de temps</h2>
          <div className="steps">
            <div className="step"><h3>Préparez votre CV</h3><p>Déposez votre PDF ou construisez-le en ligne avec des modèles soignés. Il est enregistré : le plus récent se pré-remplit à chaque candidature.</p></div>
            <div className="step"><h3>Voyez vos chances</h3><p>Avant d'envoyer, un pourcentage de compatibilité vous montre les compétences qui correspondent et celles qui manquent.</p></div>
            <div className="step"><h3>Postulez et suivez</h3><p>Ajoutez une lettre et un message si vous le souhaitez. Chaque changement de statut vous arrive par email.</p></div>
          </div>
        </section>

        <section className="section" style={{ paddingTop: 0 }}>
          <p className="eyebrow">Pourquoi Formol</p><h2>Pensé pour les candidats comme pour les recruteurs</h2>
          <div className="features">
            <div className="feature"><h3>Alertes sur mesure</h3><p style={{ margin: 0 }}>Une offre correspond à votre profil ? Vous recevez un email avec votre compatibilité, avant les autres.</p></div>
            <div className="feature"><h3>Un score qui s'explique</h3><p style={{ margin: 0 }}>Compétences présentes, compétences manquantes, points d'attention : rien n'est une boîte noire.</p></div>
            <div className="feature"><h3>Jugé sur le fond</h3><p style={{ margin: 0 }}>Le nom, la photo, l'âge et l'adresse n'entrent jamais dans le calcul du score.</p></div>
            <div className="feature"><h3>CV en ligne soigné</h3><p style={{ margin: 0 }}>Un éditeur riche, des modèles prêts à l'emploi, ou un import de votre CV existant sans rien perdre.</p></div>
            <div className="feature"><h3>Vos données vous appartiennent</h3><p style={{ margin: 0 }}>Exportez-les ou effacez-les à tout moment, en un clic.</p></div>
            <div className="feature"><h3>Suivi transparent</h3><p style={{ margin: 0 }}>Présélection, entretien, décision : vous êtes prévenu à chaque étape, avec un message du recruteur.</p></div>
          </div>
        </section>

        <section className="section" id="newsletter" style={{ paddingTop: 0 }}>
          <div className="tag" style={{ margin: 0, background: "var(--livid-soft)" }}>
            <div className="cols" style={{ gridTemplateColumns: "1fr 1fr", alignItems: "center" }}>
              <div><p className="eyebrow">Restez informé</p><h2 style={{ marginBottom: ".3rem" }}>Les nouvelles offres, directement dans votre boîte mail</h2><p style={{ margin: 0 }}>Offres fraîchement publiées et histoires de recrutements réussis. Sans compte, désabonnement en un clic.</p></div>
              <Subscribe />
            </div>
          </div>
        </section>

        <section className="section" id="recruteurs" style={{ paddingTop: 0 }}>
          <div className="recruit">
            <div><p className="eyebrow" style={{ color: "var(--lime)" }}>Recruteurs</p><h2>Triez des centaines de CV en quelques minutes</h2>
              <ul><li>Classement automatique avec explication de chaque score</li><li>Noms floutés par défaut, jugement sur pièces</li><li>Email instantané à chaque nouvelle candidature</li><li>Pipeline en cinq stades, glisser-déposer, emails stylés aux candidats</li></ul></div>
            <div><p style={{ color: "#cfc9ee" }}>Les comptes recruteurs sont créés par un administrateur.</p>
              {auth?.role === "recruteur" || auth?.role === "admin" ? <Link href="/recruteur" className="btn lime">Ouvrir le cabinet</Link>
                : cfg.email_contact ? <a href={`mailto:${cfg.email_contact}`} className="btn lime">Demander un accès recruteur</a> : <Link href="/connexion" className="btn lime">Espace recruteur</Link>}</div>
          </div>
        </section>
      </div>
    </>
  );
}
