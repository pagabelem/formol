"use client";
import { useCallback, useEffect, useState } from "react";
import Avatar from "@/components/Avatar";
import Guard from "@/components/Guard";
import { api } from "@/lib/api";
import { AdminEntretiens, AdminMessagerie, AdminNewsletter } from "@/components/admin/AdminV3";
import { resetConfigCache } from "@/lib/useConfig";
import { STAGES, fmtDate } from "@/lib/stages";

const TABS = [["apercu", "Aperçu"], ["utilisateurs", "Utilisateurs"], ["offres", "Offres"], ["parametres", "Paramètres"], ["emails", "Emails"], ["newsletter", "Newsletter"], ["entretiens", "Entretiens"], ["messagerie", "Messagerie"], ["journal", "Journal"]];
const ROLES = [["candidat", "Candidat"], ["recruteur", "Recruteur"], ["admin", "Administrateur"]];
const roleLabel = (r) => ROLES.find(([v]) => v === r)?.[1] || r;

function Modal({ title, children, onClose }) {
  return <div className="modal-back" role="dialog" aria-modal="true" aria-label={title} onKeyDown={(e) => e.key === "Escape" && onClose()}><div className="modal"><h2>{title}</h2>{children}</div></div>;
}

// ---------- Aperçu ----------
function Overview({ setTab }) {
  const [o, setO] = useState(null), [m, setM] = useState(null);
  useEffect(() => { api("/admin/apercu").then(setO); api("/admin/mailer").then(setM); }, []);
  if (!o) return <p className="muted">Chargement…</p>;
  const u = o.utilisateurs;
  return (
    <>
      <div className="stats">
        <div className="stat"><b>{(u.candidat || 0) + (u.recruteur || 0) + (u.admin || 0)}</b>comptes</div>
        <div className="stat"><b>{u.recruteur || 0}</b>recruteurs</div>
        <div className="stat"><b>{o.candidatures}</b>candidatures</div>
        <div className="stat"><b>{o.cvs}</b>CV stockés</div>
        <div className="stat"><b>{o.inactifs}</b>comptes désactivés</div>
        <div className="stat"><b>{o.non_verifies}</b>emails non vérifiés</div>
      </div>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section className="tag"><h2>Moteur d'analyse</h2><p>Embeddings : <b>{o.embeddings}</b><br />LLM : <b>{o.llm}</b></p>
          <h3>Offres</h3><ul className="chips">{Object.entries(o.offres).map(([k, v]) => <li className="chip" key={k}>{k} {v}</li>)}</ul></section>
        <section className="tag"><h2>Envoi d'emails</h2>
          {m && <p><span className={`badge ${m.ok ? "green" : m.configure ? "red" : "grey"}`}>{m.ok ? "Gmail connecté" : m.configure ? "Problème" : "Mode simulation"}</span> {m.message}</p>}
          <p>7 derniers jours : {Object.keys(o.emails_7j).length ? Object.entries(o.emails_7j).map(([k, v]) => `${v} ${k}`).join(", ") : "aucun email"}.</p>
          <button className="btn ghost small" onClick={() => setTab("emails")}>Ouvrir l'onglet Emails</button></section>
      </div>
    </>
  );
}

// ---------- Utilisateurs ----------
function Users() {
  const [rows, setRows] = useState([]), [q, setQ] = useState(""), [role, setRole] = useState(""), [statut, setStatut] = useState("");
  const [edit, setEdit] = useState(null), [create, setCreate] = useState(null), [msg, setMsg] = useState(""), [error, setError] = useState("");
  const load = useCallback(() => {
    const p = new URLSearchParams(); if (q) p.set("q", q); if (role) p.set("role", role); if (statut) p.set("statut", statut);
    api(`/admin/utilisateurs?${p}`).then(setRows).catch((e) => setError(e.message));
  }, [q, role, statut]);
  useEffect(() => { const t = setTimeout(load, 200); return () => clearTimeout(t); }, [load]);
  const act = async (fn, ok) => { setError(""); setMsg(""); try { const r = await fn(); setMsg(r?.message || ok || "Fait."); load(); } catch (e) { setError(e.message); } };

  return (
    <>
      <div className="filters">
        <div><label htmlFor="uq">Rechercher</label><input id="uq" placeholder="Nom ou email" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div><label htmlFor="ur">Rôle</label><select id="ur" value={role} onChange={(e) => setRole(e.target.value)}><option value="">Tous</option>{ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
        <div><label htmlFor="us">État</label><select id="us" value={statut} onChange={(e) => setStatut(e.target.value)}><option value="">Tous</option><option value="inactifs">Désactivés</option><option value="non_verifies">Email non vérifié</option></select></div>
        <div><button className="btn" onClick={() => setCreate({ email: "", nom: "", role: "recruteur", password: "" })}>Créer un compte</button></div>
      </div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="tag scroll" style={{ padding: ".5rem 1rem" }}><table>
        <thead><tr><th>Utilisateur</th><th>Rôle</th><th>État</th><th>Dernière connexion</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((u) => (
          <tr key={u.id}>
            <td><div className="row" style={{ flexWrap: "nowrap" }}><Avatar photo={u.photo} nom={u.nom || u.email} size={36} /><span><b>{u.nom || "Sans nom"}</b><br /><small>{u.email}</small></span></div></td>
            <td>{roleLabel(u.role)}{u.nb_offres > 0 && <small> ({u.nb_offres} offre(s))</small>}</td>
            <td>{u.actif ? <span className="badge green">actif</span> : <span className="badge red">désactivé</span>} {!u.email_verifie && <span className="badge grey">email non vérifié</span>}</td>
            <td><small>{u.derniere_connexion ? fmtDate(u.derniere_connexion) : "jamais"}</small></td>
            <td><div className="row">
              <button className="btn ghost small" onClick={() => setEdit({ ...u })}>Modifier</button>
              <button className="btn ghost small" onClick={() => act(() => api(`/admin/utilisateurs/${u.id}/actif`, { method: "PATCH", body: { actif: !u.actif } }), u.actif ? "Compte désactivé." : "Compte réactivé.")}>{u.actif ? "Désactiver" : "Réactiver"}</button>
            </div></td>
          </tr>))}</tbody></table>{rows.length === 0 && <p className="muted" style={{ padding: "1rem" }}>Aucun utilisateur ne correspond.</p>}</div>

      {edit && <Modal title={`Modifier ${edit.email}`} onClose={() => setEdit(null)}>
        <form onSubmit={(e) => { e.preventDefault(); const { nom, email, role, telephone, titre, ville, actif, email_verifie } = edit; act(async () => { await api(`/admin/utilisateurs/${edit.id}`, { method: "PUT", body: { nom, email, role, telephone, titre, ville, actif, email_verifie } }); setEdit(null); }, "Compte modifié."); }}>
          <div className="form-grid">
            <div><label htmlFor="en">Nom</label><input id="en" value={edit.nom || ""} onChange={(e) => setEdit({ ...edit, nom: e.target.value })} /></div>
            <div><label htmlFor="ee">Email</label><input id="ee" type="email" required value={edit.email} onChange={(e) => setEdit({ ...edit, email: e.target.value })} /></div>
            <div><label htmlFor="er">Rôle</label><select id="er" value={edit.role} onChange={(e) => setEdit({ ...edit, role: e.target.value })}>{ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select></div>
            <div><label htmlFor="et">Titre</label><input id="et" value={edit.titre || ""} onChange={(e) => setEdit({ ...edit, titre: e.target.value })} /></div>
            <div><label htmlFor="ep">Téléphone</label><input id="ep" value={edit.telephone || ""} onChange={(e) => setEdit({ ...edit, telephone: e.target.value })} /></div>
            <div><label htmlFor="ev">Ville</label><input id="ev" value={edit.ville || ""} onChange={(e) => setEdit({ ...edit, ville: e.target.value })} /></div>
          </div>
          <label className="switch"><span>Compte actif<small>Un compte désactivé ne peut plus se connecter</small></span><input type="checkbox" checked={edit.actif} onChange={(e) => setEdit({ ...edit, actif: e.target.checked })} /></label>
          <label className="switch"><span>Email vérifié<small>Dispense la personne de cliquer sur le lien d'activation</small></span><input type="checkbox" checked={edit.email_verifie} onChange={(e) => setEdit({ ...edit, email_verifie: e.target.checked })} /></label>
          <h3 style={{ marginTop: "1.2rem" }}>Actions rapides</h3>
          <div className="row">
            <button type="button" className="btn ghost small" onClick={() => act(() => api(`/admin/utilisateurs/${edit.id}/lien-mot-de-passe`, { method: "POST" }))}>Envoyer un lien de mot de passe</button>
            {!edit.email_verifie && <button type="button" className="btn ghost small" onClick={() => act(() => api(`/admin/utilisateurs/${edit.id}/renvoyer-activation`, { method: "POST" }))}>Renvoyer l'activation</button>}
            <button type="button" className="btn danger small" onClick={() => { if (confirm(`Supprimer définitivement ${edit.email} ?`)) act(async () => { await api(`/admin/utilisateurs/${edit.id}`, { method: "DELETE" }); setEdit(null); }, "Compte supprimé."); }}>Supprimer le compte</button>
          </div>
          <div className="row" style={{ marginTop: "1.2rem", justifyContent: "flex-end" }}><button type="button" className="btn ghost" onClick={() => setEdit(null)}>Fermer</button><button className="btn">Enregistrer</button></div>
        </form></Modal>}

      {create && <Modal title="Créer un compte" onClose={() => setCreate(null)}>
        <form onSubmit={(e) => { e.preventDefault(); act(async () => { const body = { ...create }; if (!body.password) delete body.password; await api("/admin/utilisateurs", { method: "POST", body }); setCreate(null); }, create.password ? "Compte créé." : "Compte créé : un email d'invitation a été envoyé."); }}>
          <label htmlFor="cn">Nom</label><input id="cn" value={create.nom} onChange={(e) => setCreate({ ...create, nom: e.target.value })} />
          <label htmlFor="ce">Email</label><input id="ce" type="email" required value={create.email} onChange={(e) => setCreate({ ...create, email: e.target.value })} />
          <label htmlFor="cr">Rôle</label><select id="cr" value={create.role} onChange={(e) => setCreate({ ...create, role: e.target.value })}>{ROLES.map(([v, l]) => <option key={v} value={v}>{l}</option>)}</select>
          <label htmlFor="cp">Mot de passe (optionnel)</label><input id="cp" type="password" minLength={8} value={create.password} onChange={(e) => setCreate({ ...create, password: e.target.value })} placeholder="Laissez vide pour envoyer une invitation" autoComplete="new-password" />
          <p className="muted" style={{ fontSize: ".9rem" }}>Sans mot de passe, la personne reçoit un email pour choisir le sien : vous ne manipulez jamais son mot de passe.</p>
          <div className="row" style={{ justifyContent: "flex-end" }}><button type="button" className="btn ghost" onClick={() => setCreate(null)}>Annuler</button><button className="btn">Créer</button></div>
        </form></Modal>}
    </>
  );
}

// ---------- Offres ----------
function Offers() {
  const [rows, setRows] = useState([]), [recs, setRecs] = useState([]), [error, setError] = useState(""), [msg, setMsg] = useState("");
  const load = () => { api("/admin/offres").then(setRows).catch((e) => setError(e.message)); api("/admin/utilisateurs?role=recruteur").then(setRecs); };
  useEffect(load, []);
  const act = async (fn, ok) => { setError(""); try { await fn(); setMsg(ok); load(); } catch (e) { setError(e.message); } };
  return (
    <>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <div className="tag scroll" style={{ padding: ".5rem 1rem" }}><table>
        <thead><tr><th>Offre</th><th>Statut</th><th>Candidatures</th><th>Responsable</th><th>Actions</th></tr></thead>
        <tbody>{rows.map((o) => (
          <tr key={o.id}><td><b>{o.titre}</b><br /><small>{fmtDate(o.date_creation)}</small></td><td><span className="badge">{o.statut}</span></td><td>{o.nb_candidatures}</td>
            <td><label className="sr" htmlFor={"tr" + o.id}>Transférer l'offre {o.titre}</label>
              <select id={"tr" + o.id} value={o.recruteur_id} onChange={(e) => act(() => api(`/admin/offres/${o.id}/transferer`, { method: "POST", body: { recruteur_id: Number(e.target.value) } }), "Offre transférée.")}>
                {recs.map((r) => <option key={r.id} value={r.id}>{r.nom || r.email}</option>)}{!recs.some((r) => r.id === o.recruteur_id) && <option value={o.recruteur_id}>{o.recruteur}</option>}</select></td>
            <td><div className="row">
              {o.statut === "publiée" && <button className="btn ghost small" onClick={() => act(() => api(`/offres/${o.id}/cloturer`, { method: "POST" }), "Offre clôturée.")}>Clôturer</button>}
              <button className="btn danger small" onClick={() => { if (confirm(`Supprimer « ${o.titre} » et ses ${o.nb_candidatures} candidature(s) ?`)) act(() => api(`/offres/${o.id}`, { method: "DELETE" }), "Offre supprimée."); }}>Supprimer</button></div></td></tr>))}</tbody></table></div>
    </>
  );
}

// ---------- Paramètres ----------
function Settings() {
  const [s, setS] = useState(null), [msg, setMsg] = useState(""), [error, setError] = useState(""), [busy, setBusy] = useState(false);
  useEffect(() => { api("/admin/parametres").then(setS).catch((e) => setError(e.message)); }, []);
  if (!s) return error ? <p className="error">{error}</p> : <p className="muted">Chargement…</p>;
  const set = (k, v) => setS({ ...s, [k]: v });
  const sw = (k, label, hint) => <label className="switch"><span>{label}{hint && <small>{hint}</small>}</span><input type="checkbox" checked={!!s[k]} onChange={(e) => set(k, e.target.checked)} /></label>;
  const total = Object.values(s.poids).reduce((a, b) => a + Number(b || 0), 0);
  async function save(e) {
    e.preventDefault(); setBusy(true); setError(""); setMsg("");
    try { setS(await api("/admin/parametres", { method: "PUT", body: s })); resetConfigCache(); setMsg("Paramètres enregistrés. Si les poids ont changé, tous les scores ont été recalculés."); } catch (err) { setError(err.message); } finally { setBusy(false); }
  }
  return (
    <form onSubmit={save}>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section className="tag"><h2>Plateforme</h2>
          <label htmlFor="ns" style={{ marginTop: 0 }}>Nom de la plateforme</label><input id="ns" value={s.nom_site} onChange={(e) => set("nom_site", e.target.value)} />
          <label htmlFor="an">Bandeau d'annonce (affiché à tous)</label><input id="an" value={s.annonce} onChange={(e) => set("annonce", e.target.value)} placeholder="Ex. : Maintenance dimanche de 2h à 4h" />
          <label htmlFor="ec">Email de contact</label><input id="ec" type="email" value={s.email_contact} onChange={(e) => set("email_contact", e.target.value)} />
          <label htmlFor="si">Signature des emails</label><input id="si" value={s.signature_email} onChange={(e) => set("signature_email", e.target.value)} />
          {sw("inscription_ouverte", "Inscriptions ouvertes", "Désactivez pour fermer la création de comptes candidats")}
          {sw("activation_email_obligatoire", "Activation par email obligatoire", "Le compte reste bloqué tant que le lien n'a pas été cliqué")}
          {sw("afficher_score_candidat", "Afficher le % de réussite aux candidats", "Estimation affichée avant de postuler")}
          {sw("notif_recruteur_candidature", "Email au recruteur à chaque candidature", "Prévient le responsable de l'offre dès qu'un candidat postule")}</section>
        <section className="tag"><h2>Emails envoyés aux candidats</h2>
          {sw("confirmation_candidature", "Confirmation de candidature", "Email « candidature bien reçue »")}
          {sw("alertes_offres_actives", "Alertes d'offres aux candidats", "À la publication d'une offre, prévient les candidats dont le CV correspond")}
          <label htmlFor="sa">Seuil de compatibilité pour l'alerte : {s.seuil_alerte_offre} %</label>
          <input id="sa" type="range" min="0" max="100" step="5" value={s.seuil_alerte_offre} onChange={(e) => set("seuil_alerte_offre", Number(e.target.value))} disabled={!s.alertes_offres_actives} />
          {STAGES.filter((x) => x.statut !== "nouveau").map((x) => (
            <label className="switch" key={x.statut}><span>Statut « {x.statut} »<small>{x.note}</small></span>
              <input type="checkbox" checked={s.notifications_statut[x.statut] !== false} onChange={(e) => set("notifications_statut", { ...s.notifications_statut, [x.statut]: e.target.checked })} /></label>))}
        </section>
      </div>
      <div className="cols" style={{ gridTemplateColumns: "1fr 1fr" }}>
        <section className="tag"><h2>Calcul du score</h2><p className="muted">Pondération globale appliquée à toutes les offres (le total n'a pas besoin de faire 100, il est normalisé).</p>
          {[["semantique", "Sens du texte (embeddings)"], ["competences", "Compétences"], ["experience", "Expérience"]].map(([k, l]) => (
            <div className="part" key={k}><label htmlFor={"w" + k} style={{ margin: 0 }}>{l}</label><input id={"w" + k} type="range" min="0" max="100" value={s.poids[k]} onChange={(e) => set("poids", { ...s.poids, [k]: Number(e.target.value) })} /><b>{total ? Math.round((s.poids[k] / total) * 100) : 0} %</b></div>))}
          <button type="button" className="btn ghost small" onClick={() => set("poids", { semantique: 40, competences: 40, experience: 20 })}>Revenir à 40 / 40 / 20</button></section>
        <section className="tag"><h2>Données et fichiers</h2>
          <label htmlFor="rj" style={{ marginTop: 0 }}>Durée de conservation des CV (jours)</label><input id="rj" type="number" min="7" max="3650" value={s.retention_jours} onChange={(e) => set("retention_jours", Number(e.target.value))} />
          <label htmlFor="tm">Taille maximale d'un CV (Mo)</label><input id="tm" type="number" min="1" max="10" value={s.taille_max_cv_mo} onChange={(e) => set("taille_max_cv_mo", Number(e.target.value))} />
          <PurgeButton /></section>
      </div>
      {error && <p className="error" role="alert">{error}</p>}{msg && <p className="ok-msg" role="status">{msg}</p>}
      <button className="btn" disabled={busy}>{busy ? "Enregistrement…" : "Enregistrer les paramètres"}</button>
    </form>
  );
}
function PurgeButton() {
  const [m, setM] = useState("");
  return <><p style={{ marginTop: "1rem" }}><button type="button" className="btn ghost small" onClick={async () => { if (confirm("Supprimer les candidats dont tous les CV dépassent la durée de conservation ?")) { const r = await api("/admin/purge", { method: "POST" }); setM(`${r.supprimes} candidat(s) effacé(s).`); } }}>Purger les CV expirés</button></p>{m && <p className="ok-msg" role="status">{m}</p>}</>;
}

// ---------- Emails ----------
function Emails() {
  const [rows, setRows] = useState([]), [to, setTo] = useState(""), [res, setRes] = useState(null), [busy, setBusy] = useState(false);
  const load = () => api("/admin/emails").then(setRows);
  useEffect(() => { load(); }, []);
  return (
    <>
      <form className="tag" onSubmit={async (e) => { e.preventDefault(); setBusy(true); setRes(null); try { setRes(await api("/admin/emails/test", { method: "POST", body: { to } })); } catch (err) { setRes({ statut: "échec", erreur: err.message }); } setBusy(false); load(); }}>
        <h2>Envoyer un email de test</h2>
        <p className="muted">Vérifie la configuration Gmail SMTP en envoyant un exemple du style « entretien » à l'adresse de votre choix.</p>
        <div className="row"><input type="email" required placeholder="vous@exemple.com" value={to} onChange={(e) => setTo(e.target.value)} style={{ maxWidth: 320 }} aria-label="Adresse de test" /><button className="btn" disabled={busy}>{busy ? "Envoi…" : "Envoyer le test"}</button></div>
        {res && <p className={res.statut === "échec" ? "error" : "ok-msg"} role="status">Résultat : {res.statut}{res.erreur && ` (${res.erreur})`}{res.statut === "simulé" && " : MAILER_URL est vide, l'email est affiché dans les logs du backend."}</p>}
      </form>
      <div className="tag scroll" style={{ padding: ".5rem 1rem" }}><table>
        <thead><tr><th>Date</th><th>Destinataire</th><th>Sujet</th><th>Type</th><th>État</th></tr></thead>
        <tbody>{rows.map((e) => <tr key={e.id}><td><small>{new Date(e.date).toLocaleString("fr-FR")}</small></td><td>{e.destinataire}</td><td>{e.sujet}</td><td><small>{e.type}</small></td>
          <td><span className={`badge ${e.statut === "envoyé" ? "green" : e.statut === "échec" ? "red" : "grey"}`} title={e.erreur}>{e.statut}</span></td></tr>)}</tbody></table>
        {rows.length === 0 && <p className="muted" style={{ padding: "1rem" }}>Aucun email pour l'instant.</p>}</div>
    </>
  );
}

// ---------- Journal ----------
function Journal() {
  const [log, setLog] = useState([]), [action, setAction] = useState("");
  useEffect(() => { api(`/admin/journal?limit=150${action ? `&action=${encodeURIComponent(action)}` : ""}`).then(setLog); }, [action]);
  return (
    <>
      <div className="filters"><div><label htmlFor="ja">Filtrer par action</label><input id="ja" placeholder="ex. consultation_candidat" value={action} onChange={(e) => setAction(e.target.value)} /></div></div>
      <div className="tag scroll" style={{ padding: ".5rem 1rem" }}><table>
        <thead><tr><th>Date</th><th>Utilisateur</th><th>Action</th><th>Objet</th></tr></thead>
        <tbody>{log.map((l) => <tr key={l.id}><td><small>{new Date(l.date).toLocaleString("fr-FR")}</small></td><td>{l.user_id ?? "système"}</td><td>{l.action}</td><td>{l.objet} {l.objet_id} <small>{l.detail}</small></td></tr>)}</tbody></table></div>
    </>
  );
}

function Content() {
  const [tab, setTab] = useState("apercu");
  return (
    <>
      <div className="page-head"><h1>Administration</h1></div>
      <div className="tabs" role="tablist" aria-label="Sections de l'administration">{TABS.map(([k, l]) => <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}>{l}</button>)}</div>
      {tab === "apercu" && <Overview setTab={setTab} />}{tab === "utilisateurs" && <Users />}{tab === "offres" && <Offers />}
      {tab === "parametres" && <Settings />}{tab === "emails" && <Emails />}{tab === "newsletter" && <AdminNewsletter />}{tab === "entretiens" && <AdminEntretiens />}{tab === "messagerie" && <AdminMessagerie />}{tab === "journal" && <Journal />}
    </>
  );
}
export default function Page() { return <Guard roles={["admin"]}><Content /></Guard>; }
