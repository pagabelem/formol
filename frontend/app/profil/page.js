"use client";
import { useEffect, useRef, useState } from "react";
import Avatar from "@/components/Avatar";
import Guard from "@/components/Guard";
import { api, getAuth, setAuth } from "@/lib/api";
import { browserTz, tzList } from "@/lib/dates";
import { fmtDate } from "@/lib/stages";

const ROLE = { candidat: "Candidat", recruteur: "Recruteur", admin: "Administrateur" };

function Content() {
  const [p, setP] = useState(null), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false), [pw, setPw] = useState("");
  const fileRef = useRef(null);
  const [pref, setPref] = useState(null), [prefMsg, setPrefMsg] = useState("");
  useEffect(() => { api("/me/preferences").then(setPref).catch(() => setPref(null)); }, []);
  useEffect(() => { api("/me/profil").then(setP).catch((e) => setError(e.message)); }, []);
  const set = (k) => (e) => setP({ ...p, [k]: e.target.type === "checkbox" ? e.target.checked : e.target.value });
  const sync = (np) => { setP(np); const a = getAuth(); if (a) setAuth({ ...a, nom: np.nom, photo: np.photo }); };

  async function save(e) {
    e.preventDefault(); setBusy(true); setError(""); setMsg("");
    try { sync(await api("/me/profil", { method: "PUT", body: { nom: p.nom, telephone: p.telephone, titre: p.titre, ville: p.ville, bio: p.bio, notif_email: p.notif_email, alertes_offres: p.alertes_offres } })); setMsg("Profil enregistré."); }
    catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  async function photo(e) {
    const f = e.target.files[0]; if (!f) return; setError("");
    try { const form = new FormData(); form.append("fichier", f); sync(await api("/me/photo", { method: "POST", form })); } catch (err) { setError(err.message); }
  }
  if (!p) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  return (
    <>
      <div className="page-head"><h1>Mon profil</h1></div>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1.4fr" }}>
        <section className="tag">
          <div className="profile-head"><Avatar photo={p.photo} nom={p.nom || p.email} size={96} />
            <div><h2 style={{ marginBottom: 0 }}>{p.nom || "Sans nom"}</h2><p className="muted" style={{ margin: 0 }}>{p.email}</p><span className="badge">{ROLE[p.role]}</span></div></div>
          <div className="row" style={{ marginTop: "1.2rem" }}>
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" className="sr" onChange={photo} aria-label="Choisir une photo de profil" />
            <button className="btn ghost small" onClick={() => fileRef.current.click()}>{p.photo ? "Changer la photo" : "Ajouter une photo"}</button>
            {p.photo && <button className="btn ghost small" onClick={async () => sync(await api("/me/photo", { method: "DELETE" }))}>Retirer</button>}
          </div>
          <p className="muted" style={{ fontSize: ".88rem", marginTop: ".8rem" }}>JPG, PNG ou WebP, 2 Mo maximum.{p.role === "candidat" && " La photo n'est jamais utilisée dans le calcul du score."}</p>
          <hr style={{ border: 0, borderTop: "1px solid var(--line)", margin: "1.2rem 0" }} />
          <h3>Sécurité</h3>
          <p>Email : {p.email} {p.email_verifie ? <span className="badge green">vérifié</span> : <span className="badge red">non vérifié</span>}</p>
          <button className="btn ghost small" onClick={async () => { try { setPw((await api("/me/mot-de-passe/lien", { method: "POST" })).message); } catch (e) { setError(e.message); } }}>Modifier mon mot de passe</button>
          {pw && <p className="ok-msg" role="status">{pw}</p>}
          <p className="muted" style={{ fontSize: ".88rem", marginTop: ".8rem" }}>Pour votre sécurité, le changement se fait via un lien envoyé à votre adresse email.</p>
          <p className="muted" style={{ fontSize: ".88rem" }}>Compte créé le {fmtDate(p.date_creation)}{p.derniere_connexion && `, dernière connexion le ${fmtDate(p.derniere_connexion)}`}.</p>
        </section>
        <div>
        <form className="tag" onSubmit={save}>
          <h2>Mes informations</h2>
          <div className="form-grid">
            <div><label htmlFor="nom">Nom complet</label><input id="nom" value={p.nom} onChange={set("nom")} autoComplete="name" /></div>
            <div><label htmlFor="titre">Titre professionnel</label><input id="titre" value={p.titre} onChange={set("titre")} /></div>
            <div><label htmlFor="tel">Téléphone</label><input id="tel" value={p.telephone} onChange={set("telephone")} autoComplete="tel" /></div>
            <div><label htmlFor="ville">Ville</label><input id="ville" value={p.ville} onChange={set("ville")} /></div>
          </div>
          <label htmlFor="bio">À propos de moi</label><textarea id="bio" maxLength={1200} value={p.bio} onChange={set("bio")} />
          <label className="switch"><span>Notifications par email<small>{p.role === "recruteur" ? "Un email à chaque nouvelle candidature sur vos offres" : "Réponses aux candidatures, activité de votre compte"}</small></span><input type="checkbox" checked={p.notif_email} onChange={set("notif_email")} /></label>
          {p.role === "candidat" && <label className="switch"><span>Alertes d'offres qui me correspondent<small>Un email quand une nouvelle offre est compatible avec votre CV le plus récent</small></span><input type="checkbox" checked={p.alertes_offres} onChange={set("alertes_offres")} disabled={!p.notif_email} /></label>}
          {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
          <p style={{ marginTop: "1rem" }}><button className="btn" disabled={busy}>Enregistrer</button></p>
        </form>
        {pref && (
          <section className="tag">
            <h2>Fuseau horaire et visibilité</h2>
            <label htmlFor="tz" style={{ marginTop: 0 }}>Mon fuseau horaire</label>
            <select id="tz" value={pref.fuseau} onChange={(e) => setPref({ ...pref, fuseau: e.target.value })}>{[...new Set([pref.fuseau, ...tzList()])].map((z) => <option key={z}>{z}</option>)}</select>
            <p style={{ margin: ".4rem 0" }}><button type="button" className="link" onClick={() => setPref({ ...pref, fuseau: browserTz() })}>Utiliser celui de mon navigateur ({browserTz()})</button></p>
            {!pref.defini && <p className="muted" style={{ fontSize: ".9rem" }}>Fuseau non défini : par défaut {pref.fuseau}. Réglez-le pour voir les entretiens à la bonne heure.</p>}
            {p.role === "candidat" && <label className="switch"><span>Apparaître dans les emails « ils ont été retenus »<small>Votre prénom et le poste, uniquement si vous êtes retenu(e). Désactivé par défaut.</small></span><input type="checkbox" checked={pref.temoignage_ok} onChange={(e) => setPref({ ...pref, temoignage_ok: e.target.checked })} /></label>}
            {prefMsg && <p className="ok-msg" role="status">{prefMsg}</p>}
            <p><button type="button" className="btn ghost" onClick={async () => { setPref(await api("/me/preferences", { method: "PUT", body: { fuseau: pref.fuseau, temoignage_ok: pref.temoignage_ok } })); setPrefMsg("Préférences enregistrées."); }}>Enregistrer ces préférences</button></p>
          </section>)}
        </div>
      </div>
    </>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur", "admin"]}><Content /></Guard>; }
