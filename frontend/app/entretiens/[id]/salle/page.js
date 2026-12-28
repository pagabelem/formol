"use client";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";
import Eye from "@/components/Eye";
import Guard from "@/components/Guard";
import { api, apiRaw } from "@/lib/api";
import { fmtDT, fmtTime } from "@/lib/dates";
import { useConfig } from "@/lib/useConfig";

const CAND_TOOLBAR = ["microphone", "camera", "desktop", "chat", "raisehand", "fullscreen", "hangup"];
const REC_TOOLBAR = [...CAND_TOOLBAR.slice(0, -1), "tileview", "participants-pane", "mute-everyone", "mute-video-everyone", "security", "hangup"];   // options de modération : recruteur seulement

function loadScript(src) {
  return new Promise((ok, ko) => {
    if (window.JitsiMeetExternalAPI) return ok();
    const s = Object.assign(document.createElement("script"), { src, async: true, onload: ok, onerror: () => ko(new Error("script")) });
    document.body.appendChild(s);
  });
}

function Room() {
  const { id } = useParams(), router = useRouter(), cfg = useConfig();
  const holder = useRef(null), apiRef = useRef(null);
  const [state, setState] = useState("loading"), [info, setInfo] = useState(null), [wait, setWait] = useState(null), [error, setError] = useState(""), [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(t); }, []);

  const enter = useCallback(async () => {
    const r = await apiRaw(`/entretiens/${id}/salle`, { method: "POST" });
    if (r.ok) { setInfo(r.data); setState("live"); }
    else if (r.status === 409 && r.data?.ouverture_utc) { setWait(r.data); setState("waiting"); }
    else if (r.status === 410) setState("ended");
    else { setError(r.message); setState("error"); }
  }, [id]);
  useEffect(() => { enter(); }, [enter]);
  useEffect(() => { if (state === "waiting" && wait && now >= new Date(wait.ouverture_utc).getTime()) enter(); }, [now, state, wait, enter]);

  useEffect(() => {
    if (state !== "live" || !info) return;
    let disposed = false;
    loadScript(`https://${info.domaine}/external_api.js`).then(() => {
      if (disposed) return;
      const toolbar = info.moderateur ? REC_TOOLBAR : CAND_TOOLBAR;
      apiRef.current = new window.JitsiMeetExternalAPI(info.domaine, {
        roomName: info.salle, jwt: info.jwt, parentNode: holder.current, width: "100%", height: "100%",
        userInfo: { displayName: info.nom_affiche },
        configOverwrite: { prejoinPageEnabled: false, prejoinConfig: { enabled: false }, startWithAudioMuted: true, disableDeepLinking: true, defaultLanguage: "fr", subject: info.titre,
          disableInviteFunctions: true, toolbarButtons: toolbar, hideConferenceSubject: false, disableThirdPartyRequests: true },
        interfaceConfigOverwrite: { SHOW_JITSI_WATERMARK: false, SHOW_BRAND_WATERMARK: false, SHOW_POWERED_BY: false, SHOW_WATERMARK_FOR_GUESTS: false, MOBILE_APP_PROMO: false,
          TOOLBAR_BUTTONS: toolbar, HIDE_INVITE_MORE_HEADER: true, DEFAULT_REMOTE_DISPLAY_NAME: "Participant" },
      });
      apiRef.current.addEventListener("readyToClose", async () => { await api(`/entretiens/${id}/sortie`, { method: "POST" }).catch(() => {}); setState("left"); });
    }).catch(() => { setError(`Impossible de charger la visioconférence depuis https://${info.domaine}. Vérifiez que le serveur Jitsi est démarré, que son certificat est approuvé par ce navigateur (HTTPS) et que l'adresse est correcte.`); setState("error"); });
    return () => { disposed = true; apiRef.current?.dispose(); apiRef.current = null; };
  }, [state, info, id]);

  const left = (iso) => { const s = Math.max(0, Math.round((new Date(iso).getTime() - now) / 1000)); return `${Math.floor(s / 3600) ? Math.floor(s / 3600) + " h " : ""}${String(Math.floor((s % 3600) / 60)).padStart(2, "0")} min ${String(s % 60).padStart(2, "0")} s`; };
  const bar = (
    <header className="room-bar">
      <div className="row" style={{ flexWrap: "nowrap" }}><Eye size={34} /><b className="brand-sm">{cfg.nom_site}</b></div>
      <div className="room-title"><b>{info?.titre || wait?.titre || "Entretien"}</b>{info && <small>{info.offre} · {fmtTime(info.debut_utc)} à {fmtTime(info.fin_utc)}</small>}</div>
      <div className="row" style={{ flexWrap: "nowrap" }}>
        {info && <span className="badge">{info.moderateur ? "Recruteur (modérateur)" : "Candidat"}</span>}
        {state === "live" && info?.moderateur && <button className="btn small danger" onClick={async () => { if (!confirm("Terminer l'entretien pour tout le monde ?")) return; const r = await apiRaw(`/entretiens/${id}/terminer`, { method: "POST" }); apiRef.current?.executeCommand("endConference"); apiRef.current?.executeCommand("hangup"); if (r.ok) router.push(`/entretiens/${id}`); }}>Terminer l'entretien</button>}
        {state === "live" && <button className="btn small ghost" style={{ color: "#fff", borderColor: "rgba(255,255,255,.4)" }} onClick={() => apiRef.current?.executeCommand("hangup")}>Quitter</button>}
      </div>
    </header>
  );
  return (
    <div className="room">
      {bar}
      <div className="room-body">
        {state === "loading" && <div className="room-msg"><h2>Ouverture de la salle…</h2></div>}
        {state === "waiting" && <div className="room-msg"><h2>La salle ouvre bientôt</h2><p>Ouverture à <b>{fmtTime(wait.ouverture_utc)}</b> (début de l'entretien à {fmtTime(wait.debut_utc)}).</p><p className="num">{left(wait.ouverture_utc)}</p><p className="muted">La page se connectera automatiquement. Vérifiez votre micro et votre caméra.</p><Link className="btn ghost" href={`/entretiens/${id}`} style={{ color: "#fff", borderColor: "rgba(255,255,255,.4)" }}>Retour au détail</Link></div>}
        {state === "ended" && <div className="room-msg"><h2>La salle est fermée</h2><p>Cet entretien est terminé.</p><Link className="btn lime" href={`/entretiens/${id}`}>Voir l'entretien</Link></div>}
        {state === "left" && <div className="room-msg"><h2>Vous avez quitté l'entretien</h2><p>Merci. Vous pouvez revenir tant que la salle est ouverte.</p><div className="row"><button className="btn lime" onClick={() => { setState("loading"); enter(); }}>Revenir dans la salle</button><Link className="btn ghost" href={`/entretiens/${id}`} style={{ color: "#fff", borderColor: "rgba(255,255,255,.4)" }}>Détail de l'entretien</Link></div></div>}
        {state === "error" && <div className="room-msg"><h2>Accès impossible</h2><p>{error}</p><Link className="btn lime" href={`/entretiens/${id}`}>Retour</Link></div>}
        {state === "live" && <div ref={holder} className="room-frame" aria-label="Visioconférence" />}
      </div>
      {state === "live" && info && <footer className="room-foot">Salle fermée automatiquement le {fmtDT(info.ferme_utc)} · Aucun enregistrement n'est réalisé.</footer>}
    </div>
  );
}
export default function Page() { return <Guard roles={["candidat", "recruteur"]}><Room /></Guard>; }
