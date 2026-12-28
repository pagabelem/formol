"""Entretiens vidéo : planification avec vérification de disponibilité CÔTÉ SERVEUR, confirmation du candidat, lien envoyé seulement après
confirmation, salle Jitsi intégrée (JWT), fin d'entretien, décision définitive et verrouillée.

CHOIX DOCUMENTÉ (envoi du lien) : vérification automatique + confirmation du candidat. Le recruteur propose un créneau que le serveur a vérifié (PROPOSE) ;
le candidat accepte, refuse ou propose un autre créneau ; le bouton « Envoyer le lien » n'est possible qu'à l'état CONFIRME, et la disponibilité est
re-vérifiée à cet instant (un conflit apparu entre-temps bloque l'envoi). Pourquoi : un créneau « libre » dans l'agenda n'est pas un accord du candidat.
"""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import or_
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user, require_role
from ..models import CV, Candidat, Candidature, User
from ..models_v3 import DisponibiliteRecurrente, Entretien, EntretienHistorique, EntretienPresence, Indisponibilite, Preference
from ..services import disponibilite as dv
from ..services import email_templates, emailer, jitsi, notifier, settings_store, timefmt, v3
from ..services import interview_state as st
from ..services.ics import build_ics
from .applications import own_application

router = APIRouter(tags=["entretiens"], dependencies=[Depends(v3.require_v3)])
rec_or_admin = require_role("recruteur", "admin")


# ---------- helpers ----------
def tz_of(db: Session, user_id: int | None) -> str:
    pref = db.get(Preference, user_id) if user_id else None
    return pref.fuseau if pref else (settings.DEFAULT_TIMEZONE if timefmt.valid_tz(settings.DEFAULT_TIMEZONE) else "UTC")


def cand_user_id(app: Candidature) -> int | None:
    return app.cv.candidat.user_id


def role_of(user: User, e: Entretien, db: Session) -> str | None:
    if user.id in (e.recruteur_id, e.second_recruteur_id):
        return "recruteur"
    if user.id == cand_user_id(e_app(db, e)):
        return "candidat"
    return "admin" if user.role == "admin" else None


def e_app(db: Session, e: Entretien) -> Candidature:
    return db.get(Candidature, e.candidature_id)


def load(db: Session, eid: int) -> Entretien:
    e = db.get(Entretien, eid)
    if not e:
        raise HTTPException(404, "Entretien introuvable")
    return e


def access(db: Session, eid: int, user: User) -> tuple[Entretien, str]:
    e = load(db, eid)
    role = role_of(user, e, db)
    if not role:                                    # un tiers ne sait même pas que l'entretien existe
        audit(db, user, "acces_entretien_refuse", "entretien", eid)
        raise HTTPException(404, "Entretien introuvable")
    return e, role


def conflict(message: str, verification: dict | None = None, status: int = 409):
    return JSONResponse(status_code=status, content={"detail": message, **({"verification": verification} if verification else {})})


def move(db: Session, e: Entretien, vers: str, user: User, role: str, detail: str = ""):
    """Seul point de passage pour changer l'état : validation (état + rôle) puis historique horodaté."""
    try:
        st.check(e.statut, vers, role)
    except st.TransitionError as exc:
        raise HTTPException(409, str(exc))
    db.add(EntretienHistorique(entretien_id=e.id, de_statut=e.statut, vers_statut=vers, par_user_id=user.id if user else None, detail=detail[:300]))
    e.statut, e.date_maj = vers, timefmt.utcnow()


def build_ctx(db: Session, app: Candidature, rec_ids: set[int], tz_display: str, exclude_id: int | None = None, preavis: float | None = None) -> dv.Context:
    uid, now = cand_user_id(app), timefmt.utcnow()
    horizon = now - timedelta(days=1)
    busy = lambda rows, label: [dv.Busy(r.debut_utc, r.debut_utc + timedelta(minutes=r.duree_min), label) for r in rows]
    cq = (db.query(Entretien).join(Candidature, Entretien.candidature_id == Candidature.id).join(CV, Candidature.cv_id == CV.id).join(Candidat, CV.candidat_id == Candidat.id)
          .filter(Candidat.user_id == uid, Entretien.statut.in_(st.ACTIFS), Entretien.debut_utc >= horizon))
    rq = db.query(Entretien).filter(or_(Entretien.recruteur_id.in_(rec_ids), Entretien.second_recruteur_id.in_(rec_ids)), Entretien.statut.in_(st.ACTIFS), Entretien.debut_utc >= horizon)
    if exclude_id:
        cq, rq = cq.filter(Entretien.id != exclude_id), rq.filter(Entretien.id != exclude_id)
    return dv.Context(
        tz=tz_of(db, uid), tz_affichage=tz_display, exiger_declaration=settings.INTERVIEW_REQUIRE_AVAILABILITY,
        preavis_heures=settings.INTERVIEW_MIN_NOTICE_HOURS if preavis is None else preavis,
        regles=[(r.jour_semaine, r.debut_min, r.fin_min) for r in db.query(DisponibiliteRecurrente).filter_by(user_id=uid)],
        exceptions=[(i.debut_utc, i.fin_utc, i.motif) for i in db.query(Indisponibilite).filter(Indisponibilite.user_id == uid, Indisponibilite.fin_utc > now)],
        occupe_candidat=busy(cq.all(), "un autre entretien"), occupe_recruteurs=busy(rq.all(), "un autre entretien"))


def rec_ids_of(e_or_organizer: int, second: int | None) -> set[int]:
    return {e_or_organizer} | ({second} if second else set())


def check_second(db: Session, second_id: int | None, organizer_id: int) -> int | None:
    if not second_id or second_id == organizer_id:
        return None
    u = db.get(User, second_id)
    if not u or not u.actif or u.role not in ("recruteur", "admin"):
        raise HTTPException(422, "Second recruteur invalide")
    return u.id


def window(e: Entretien):
    return jitsi.access_window(e.debut_utc, e.duree_min)


def url_room(e: Entretien) -> str:
    return f"{settings.FRONTEND_URL}/entretiens/{e.id}/salle"          # page de la plateforme : jamais un lien Jitsi brut


def ser(db: Session, e: Entretien, role: str, user: User) -> dict:
    app = e_app(db, e)
    tz = tz_of(db, user.id)
    ouv, ferm = window(e)
    now = timefmt.utcnow()
    internal = role in ("recruteur", "admin")
    org, second = db.get(User, e.recruteur_id), db.get(User, e.second_recruteur_id) if e.second_recruteur_id else None
    can_join = role in ("recruteur", "candidat") and e.statut in (st.LIEN, st.EN_COURS) and ouv <= now <= ferm
    d = {"id": e.id, "candidature_id": e.candidature_id, "numero": f"{e.candidature_id:04d}", "offre": app.offre.titre, "titre": e.titre, "message": e.message,
         "debut_utc": timefmt.iso_z(e.debut_utc), "fin_utc": timefmt.iso_z(e.debut_utc + timedelta(minutes=e.duree_min)), "duree_min": e.duree_min,
         "debut_local": timefmt.fmt_dt(e.debut_utc, tz), "fuseau_affichage": tz, "statut": e.statut, "statut_label": st.LABELS[e.statut], "role": role,
         "salle_ouvre_utc": timefmt.iso_z(ouv), "salle_ferme_utc": timefmt.iso_z(ferm), "peut_rejoindre": can_join, "lien_envoye": bool(e.lien_envoye_at),
         "reponse_message": e.reponse_message, "creneau_propose_utc": timefmt.iso_z(e.creneau_propose_utc),
         "creneau_propose_local": timefmt.fmt_dt(e.creneau_propose_utc, tz) if e.creneau_propose_utc else None,
         "recruteur": org.nom or org.email if org else "", "second_recruteur": (second.nom or second.email) if second else None, "second_recruteur_id": e.second_recruteur_id,
         "decision": e.decision if e.statut == st.DECISION or internal else None, "decision_message": e.decision_message if e.statut == st.DECISION else None,
         "decision_verrouillee": e.decision_verrouillee, "jitsi_configure": jitsi.configured()}
    hist = db.query(EntretienHistorique).filter_by(entretien_id=e.id).order_by(EntretienHistorique.id).all()
    d["historique"] = [{"de": h.de_statut, "vers": h.vers_statut, "vers_label": st.LABELS.get(h.vers_statut, h.vers_statut), "date": timefmt.iso_z(h.date),
                        **({"detail": h.detail, "par": h.par_user_id} if internal else {})} for h in hist]
    if internal:
        d.update({"decision_motif": e.decision_motif, "candidat": app.cv.candidat.nom or "Sans nom", "recruteur_id": e.recruteur_id})
        pres = db.query(EntretienPresence).filter_by(entretien_id=e.id).all()
        d["presences"] = [{"role": p.role, "entree_utc": timefmt.iso_z(p.entree_at), "sortie_utc": timefmt.iso_z(p.sortie_at)} for p in pres]
    # actions possibles (l'interface s'en sert pour activer les boutons ; le serveur re-valide chaque action)
    acts = []
    if role == "recruteur":
        if e.statut == st.CONFIRME: acts.append("envoyer_lien")
        if e.statut in (st.PROPOSE, st.CONFIRME, st.REFUSE, st.REPROG, st.LIEN, st.ABSENCE): acts.append("reprogrammer")
        if e.statut in (st.PROPOSE, st.CONFIRME, st.REFUSE, st.REPROG, st.LIEN): acts.append("annuler")
        if e.statut == st.EN_COURS: acts.append("terminer")
        if e.statut in (st.LIEN, st.EN_COURS) and now >= e.debut_utc: acts.append("absence")
        if e.statut in (st.TERMINE, st.ABSENCE) and not e.decision_verrouillee: acts.append("decision")
    if role == "candidat" and e.statut == st.PROPOSE: acts += ["accepter", "refuser", "proposer_autre"]
    if role == "admin" and e.statut == st.DECISION and e.decision_verrouillee: acts.append("rouvrir_decision")
    d["actions"] = acts
    return d


def mail_candidate(db: Session, e: Entretien, builder, kind: str, attachments=None):
    """Emails opérationnels d'entretien : envoyés même si l'utilisateur a coupé les notifications (il doit pouvoir répondre / se connecter)."""
    app = e_app(db, e)
    u = db.get(User, cand_user_id(app))
    if not u:
        return
    cfg = settings_store.all_settings(db)
    subject, html, text = builder(cfg["nom_site"], u.nom, tz_of(db, u.id), cfg["signature_email"])
    emailer.send_async(u.email, subject, html, text, kind, attachments)


def mail_recruiters(db: Session, e: Entretien, builder, kind: str, exclude: int | None = None):
    cfg = settings_store.all_settings(db)
    for uid in rec_ids_of(e.recruteur_id, e.second_recruteur_id):
        u = db.get(User, uid)
        if u and u.id != exclude and u.actif:
            subject, html, text = builder(cfg["nom_site"], u.nom, tz_of(db, u.id), cfg["signature_email"])
            emailer.send_async(u.email, subject, html, text, kind)


def notify_rec(db: Session, e: Entretien, titre: str, corps: str, exclude: int | None = None):
    for uid in rec_ids_of(e.recruteur_id, e.second_recruteur_id):
        if uid != exclude:
            notifier.notify(uid, "entretien", titre, corps, f"/entretiens/{e.id}")


# ---------- schémas ----------
class SlotIn(BaseModel):
    debut: str
    duree_min: int = Field(ge=10, le=240)
    fuseau: str | None = None
    second_recruteur_id: int | None = None


class PlanIn(SlotIn):
    titre: str = Field(min_length=3, max_length=200)
    message: str = Field(default="", max_length=2000)


def parse_slot(db: Session, user: User, body: SlotIn):
    tz = body.fuseau or tz_of(db, user.id)
    if not timefmt.valid_tz(tz):
        raise HTTPException(422, "Fuseau horaire inconnu")
    try:
        return timefmt.parse_datetime(body.debut, tz), tz
    except ValueError as exc:
        raise HTTPException(422, str(exc))


def verify(db: Session, app: Candidature, user: User, debut, duree, tz, second_id, exclude_id=None, with_alternatives=True, preavis=None) -> dict:
    if not cand_user_id(app):
        raise HTTPException(409, "Ce candidat n'a pas de compte : impossible de planifier un entretien intégré (utilisez un message simple).")
    ctx = build_ctx(db, app, rec_ids_of(user.id, second_id), tz, exclude_id, preavis)
    res = dv.check_slot(ctx, debut, duree)
    if not res["ok"] and with_alternatives:
        res["alternatives"] = dv.find_alternatives(ctx, debut, duree)
    return res


# ---------- recruteur : vérifier / proposer ----------
@router.get("/interlocuteurs/recruteurs")
def recruiters_list(user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    return [{"id": u.id, "nom": u.nom or u.email} for u in db.query(User).filter(User.role.in_(("recruteur", "admin")), User.actif.is_(True), User.id != user.id).order_by(User.nom).all()]


@router.post("/candidatures/{app_id}/entretiens/verifier")
def verify_slot(app_id: int, body: SlotIn, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    app = own_application(db, app_id, user)
    debut, tz = parse_slot(db, user, body)
    return verify(db, app, user, debut, body.duree_min, tz, check_second(db, body.second_recruteur_id, user.id))


@router.get("/candidatures/{app_id}/entretiens")
def application_interviews(app_id: int, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    own_application(db, app_id, user)
    rows = db.query(Entretien).filter_by(candidature_id=app_id).order_by(Entretien.debut_utc.desc()).all()
    return [ser(db, e, "recruteur" if user.id in (e.recruteur_id, e.second_recruteur_id) else "admin", user) for e in rows]


@router.post("/candidatures/{app_id}/entretiens", status_code=201)
def plan(app_id: int, body: PlanIn, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    app = own_application(db, app_id, user)
    if db.query(Entretien).filter(Entretien.candidature_id == app_id, Entretien.decision_verrouillee.is_(True)).first():
        return conflict("Une décision définitive a déjà été prise pour cette candidature.")
    if db.query(Entretien).filter(Entretien.candidature_id == app_id, Entretien.statut.in_(st.ACTIFS)).first():
        return conflict("Un entretien est déjà en cours de planification pour cette candidature : reprogrammez-le ou annulez-le.")
    debut, tz = parse_slot(db, user, body)
    second = check_second(db, body.second_recruteur_id, user.id)
    res = verify(db, app, user, debut, body.duree_min, tz, second, with_alternatives=True)
    if not res["ok"]:
        return conflict(res["message"], res)                 # refusé côté serveur, avec explication et alternatives
    e = Entretien(candidature_id=app_id, recruteur_id=user.id, second_recruteur_id=second, titre=body.titre.strip(), message=body.message.strip(), debut_utc=debut,
                  duree_min=body.duree_min, fuseau_organisateur=tz, statut=st.PROPOSE, salle=jitsi.new_room())
    db.add(e)
    db.flush()
    db.add(EntretienHistorique(entretien_id=e.id, de_statut=None, vers_statut=st.PROPOSE, par_user_id=user.id, detail="Entretien proposé"))
    if app.statut != "entretien":                           # la candidature passe au statut existant « entretien » (comportement conservé)
        app.statut = "entretien"
        app.historique = [*(app.historique or []), {"statut": "entretien", "date": timefmt.iso_z(timefmt.utcnow()), "par": user.email, "mail": True, "message": "Entretien vidéo proposé"}]
    db.commit()
    org_name = user.nom or user.email
    mail_candidate(db, e, lambda brand, nom, ctz, sig: email_templates.interview_proposal(brand, nom, app.offre.titre, e.titre, timefmt.fmt_dt(e.debut_utc, ctz), e.duree_min, e.message, org_name,
                                                                                         f"{settings.FRONTEND_URL}/entretiens/{e.id}", sig), "entretien_propose")
    notifier.notify(cand_user_id(app), "entretien", "Entretien proposé", f"{app.offre.titre} : répondez à la proposition", f"/entretiens/{e.id}")
    if second:
        notifier.notify(second, "entretien", "Vous êtes invité à un entretien", f"{app.offre.titre}, dossier n° {app.id:04d}", f"/entretiens/{e.id}")
    audit(db, user, "entretien_propose", "entretien", e.id)
    return ser(db, e, "recruteur", user)


@router.post("/entretiens/{eid}/reprogrammer")
def reschedule(eid: int, body: SlotIn, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    app = e_app(db, e)
    debut, tz = parse_slot(db, user, body)
    second = check_second(db, body.second_recruteur_id, e.recruteur_id) if body.second_recruteur_id is not None else e.second_recruteur_id
    res = verify(db, app, user, debut, body.duree_min, tz, second, exclude_id=e.id)
    if not res["ok"]:
        return conflict(res["message"], res)
    was_sent = bool(e.lien_envoye_at)
    move(db, e, st.PROPOSE, user, "recruteur", "Reprogrammé : " + timefmt.fmt_dt(debut, tz))
    e.debut_utc, e.duree_min, e.fuseau_organisateur, e.second_recruteur_id = debut, body.duree_min, tz, second
    e.confirme_at = e.lien_envoye_at = e.creneau_propose_utc = None
    e.reponse_message = None
    db.commit()
    org_name = user.nom or user.email
    mail_candidate(db, e, lambda brand, nom, ctz, sig: email_templates.interview_proposal(brand, nom, app.offre.titre, e.titre, timefmt.fmt_dt(e.debut_utc, ctz), e.duree_min,
                   ("Ce nouveau créneau remplace le précédent. " if was_sent else "") + e.message, org_name, f"{settings.FRONTEND_URL}/entretiens/{e.id}", sig), "entretien_reprogramme")
    notifier.notify(cand_user_id(app), "entretien", "Nouveau créneau proposé", app.offre.titre, f"/entretiens/{e.id}")
    audit(db, user, "entretien_reprogramme", "entretien", e.id)
    return ser(db, e, role, user)


# ---------- candidat : répondre ----------
class ReponseIn(BaseModel):
    action: str = Field(pattern="^(accepter|refuser|proposer_autre)$")
    message: str = Field(default="", max_length=1000)
    creneau: str | None = None


@router.post("/entretiens/{eid}/reponse")
def answer(eid: int, body: ReponseIn, user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "candidat":
        raise HTTPException(403, "Seul le candidat concerné peut répondre")
    app = e_app(db, e)
    msg = body.message.strip()
    if body.action == "accepter":
        res = verify(db, app, db.get(User, e.recruteur_id), e.debut_utc, e.duree_min, tz_of(db, user.id), e.second_recruteur_id, exclude_id=e.id, with_alternatives=False, preavis=0)
        # au moment d'accepter, seuls les conflits réels comptent (le préavis a déjà été validé par le recruteur)
        if not res["ok"] and any(p["code"] in ("passe", "conflit_candidat", "conflit_recruteur", "indisponible") for p in res["problemes"]):
            return conflict("Ce créneau n'est plus disponible : " + res["message"], res)
        move(db, e, st.CONFIRME, user, "candidat", "Le candidat a accepté")
        e.confirme_at = timefmt.utcnow()
        titre, corps, badge, color, rows = "Entretien confirmé", "Le candidat a accepté le créneau. Vous pouvez envoyer le lien de visioconférence.", "Entretien confirmé", "#059669", None
    elif body.action == "refuser":
        move(db, e, st.REFUSE, user, "candidat", "Le candidat a refusé" + (f" : {msg[:150]}" if msg else ""))
        e.reponse_message = msg or None
        titre, corps, badge, color = "Entretien refusé", "Le candidat a refusé ce créneau. Vous pouvez en proposer un autre.", "Créneau refusé", "#64748B"
    else:
        proposed = None
        if body.creneau:
            try:
                proposed = timefmt.parse_datetime(body.creneau, tz_of(db, user.id))
            except ValueError as exc:
                raise HTTPException(422, str(exc))
            if proposed <= timefmt.utcnow():
                raise HTTPException(422, "Le créneau proposé est dans le passé")
        if not proposed and not msg:
            raise HTTPException(422, "Indiquez un créneau ou un message pour expliquer votre demande")
        move(db, e, st.REPROG, user, "candidat", "Le candidat propose un autre créneau")
        e.reponse_message, e.creneau_propose_utc = msg or None, proposed
        titre, corps, badge, color = "Reprogrammation demandée", "Le candidat demande un autre créneau.", "Reprogrammation demandée", "#F59E0B"
    db.commit()
    notify_rec(db, e, titre, f"{app.offre.titre}, dossier n° {app.id:04d}")
    mail_recruiters(db, e, lambda brand, nom, ctz, sig: email_templates.interview_notice(
        brand, nom, badge, color, titre, f"{corps} (offre {app.offre.titre}, dossier n° {app.id:04d}, créneau {timefmt.fmt_dt(e.debut_utc, ctz)})",
        [("Créneau proposé", timefmt.fmt_dt(e.creneau_propose_utc, ctz))] if e.creneau_propose_utc else None, msg, "Ouvrir l'entretien", f"{settings.FRONTEND_URL}/entretiens/{e.id}", sig), "entretien_reponse")
    audit(db, user, "entretien_reponse_" + body.action, "entretien", e.id)
    return ser(db, e, role, user)


# ---------- recruteur : lien, annulation, fin, absence, décision ----------
@router.post("/entretiens/{eid}/envoyer-lien")
def send_link(eid: int, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    if e.statut != st.CONFIRME:
        return conflict("Le lien ne peut être envoyé qu'après la confirmation du candidat (état actuel : " + st.LABELS[e.statut] + ").")
    if not jitsi.configured():
        raise HTTPException(503, "La visioconférence n'est pas configurée (variables JITSI_* du serveur).")
    app = e_app(db, e)
    res = verify(db, app, user, e.debut_utc, e.duree_min, tz_of(db, user.id), e.second_recruteur_id, exclude_id=e.id, with_alternatives=True, preavis=0)
    if not res["ok"]:
        return conflict("Disponibilité à nouveau vérifiée : " + res["message"], res)
    move(db, e, st.LIEN, user, "recruteur", "Lien de visioconférence envoyé")
    e.lien_envoye_at = timefmt.utcnow()
    db.commit()
    url = url_room(e)
    ics = [{"filename": "entretien.ics", "content": build_ics(uid=f"entretien-{e.id}@formol", titre=f"{e.titre} ({app.offre.titre})", debut_utc=e.debut_utc, duree_min=e.duree_min, url=url), "contentType": "text/calendar; method=REQUEST"}]
    mail_candidate(db, e, lambda brand, nom, ctz, sig: email_templates.interview_link(brand, nom, app.offre.titre, e.titre, timefmt.fmt_range(e.debut_utc, e.duree_min, ctz), e.duree_min, e.message, url, sig), "entretien_lien", ics)
    notifier.notify(cand_user_id(app), "entretien", "Votre lien d'entretien est prêt", f"{app.offre.titre} : {timefmt.fmt_dt(e.debut_utc, tz_of(db, cand_user_id(app)))}", f"/entretiens/{e.id}")
    audit(db, user, "entretien_lien_envoye", "entretien", e.id)
    return ser(db, e, role, user)


class MotifIn(BaseModel):
    motif: str = Field(default="", max_length=500)


@router.post("/entretiens/{eid}/annuler")
def cancel(eid: int, body: MotifIn, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    app, had_link = e_app(db, e), bool(e.lien_envoye_at)
    move(db, e, st.ANNULE, user, "recruteur", "Annulé" + (f" : {body.motif[:200]}" if body.motif else ""))
    db.commit()
    ics = [{"filename": "annulation.ics", "content": build_ics(uid=f"entretien-{e.id}@formol", titre=e.titre, debut_utc=e.debut_utc, duree_min=e.duree_min, url=url_room(e), annule=True), "contentType": "text/calendar; method=CANCEL"}] if had_link else None
    mail_candidate(db, e, lambda brand, nom, ctz, sig: email_templates.interview_notice(brand, nom, "Entretien annulé", "#64748B", "Votre entretien est annulé", f"L'entretien prévu pour {app.offre.titre} ({timefmt.fmt_dt(e.debut_utc, ctz)}) est annulé.",
                   None, body.motif, "Voir mes candidatures", f"{settings.FRONTEND_URL}/mon-espace", sig), "entretien_annule", ics)
    notifier.notify(cand_user_id(app), "entretien", "Entretien annulé", app.offre.titre, "/mon-espace")
    notify_rec(db, e, "Entretien annulé", app.offre.titre, exclude=user.id)
    audit(db, user, "entretien_annule", "entretien", e.id)
    return ser(db, e, role, user)


@router.post("/entretiens/{eid}/terminer")
def finish(eid: int, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    move(db, e, st.TERMINE, user, "recruteur", "Entretien terminé")
    e.termine_at = timefmt.utcnow()
    for p in db.query(EntretienPresence).filter(EntretienPresence.entretien_id == e.id, EntretienPresence.sortie_at.is_(None)).all():
        p.sortie_at = e.termine_at
    db.commit()
    audit(db, user, "entretien_termine", "entretien", e.id)
    return ser(db, e, role, user)


@router.post("/entretiens/{eid}/absence")
def no_show(eid: int, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    if timefmt.utcnow() < e.debut_utc:
        return conflict("L'heure de l'entretien n'est pas encore passée.")
    if db.query(EntretienPresence).filter_by(entretien_id=e.id, role="candidat").first():
        return conflict("Le candidat s'est connecté à la salle : l'absence ne peut pas être déclarée.")
    move(db, e, st.ABSENCE, user, "recruteur", "Absence du candidat")
    db.commit()
    audit(db, user, "entretien_absence", "entretien", e.id)
    return ser(db, e, role, user)


class DecisionIn(BaseModel):
    decision: str = Field(pattern="^(retenu|rejete)$")
    motif: str = Field(min_length=3, max_length=2000)            # commentaire INTERNE obligatoire
    message: str = Field(default="", max_length=2000)            # message optionnel visible du candidat


@router.post("/entretiens/{eid}/decision")
def decide(eid: int, body: DecisionIn, user: User = Depends(rec_or_admin), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role != "recruteur":
        raise HTTPException(403, "Réservé aux recruteurs de cet entretien")
    if e.decision_verrouillee:
        return conflict("La décision est définitive : seul un administrateur peut la rouvrir (action tracée).")
    app = e_app(db, e)
    move(db, e, st.DECISION, user, "recruteur", "Décision : " + body.decision)
    statut_candidature = "embauché" if body.decision == "retenu" else "rejeté"          # « Retenu » = statut existant « embauché »
    e.decision, e.decision_motif, e.decision_message = body.decision, body.motif.strip(), body.message.strip() or None
    e.decision_at, e.decision_par, e.decision_verrouillee = timefmt.utcnow(), user.id, True
    app.statut = statut_candidature
    owner = db.get(User, cand_user_id(app)) if cand_user_id(app) else None
    cfg = settings_store.all_settings(db)
    sent = False
    if owner and owner.notif_email is not False and cfg["notifications_statut"].get(statut_candidature, True):
        subject, html, text = email_templates.status_mail(statut_candidature, owner.nom, app.offre.titre, cfg["nom_site"], e.decision_message or "", cfg["signature_email"])
        emailer.send_async(owner.email, subject, html, text, f"statut_{statut_candidature}")
        sent = True
    app.historique = [*(app.historique or []), {"statut": statut_candidature, "date": timefmt.iso_z(timefmt.utcnow()), "par": user.email, "mail": sent, "message": "Décision après entretien"}]
    db.commit()
    if owner:
        notifier.notify(owner.id, "decision", "Décision sur votre candidature", f"{app.offre.titre} : {'retenu(e)' if body.decision == 'retenu' else 'non retenu(e)'}", "/mon-espace")
    audit(db, user, "decision_entretien", "entretien", e.id, f"{body.decision} (verrouillée)")
    return ser(db, e, role, user)


# ---------- candidat / recruteur : consultation ----------
@router.get("/entretiens")
def my_interviews(a_venir: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Entretien)
    if user.role == "candidat":
        q = (q.join(Candidature, Entretien.candidature_id == Candidature.id).join(CV, Candidature.cv_id == CV.id).join(Candidat, CV.candidat_id == Candidat.id).filter(Candidat.user_id == user.id))
    elif user.role == "recruteur":
        q = q.filter(or_(Entretien.recruteur_id == user.id, Entretien.second_recruteur_id == user.id))
    else:
        raise HTTPException(403, "Utilisez la supervision administrateur (/admin/entretiens)")
    if a_venir:
        q = q.filter(Entretien.statut.in_(st.ACTIFS), Entretien.debut_utc >= timefmt.utcnow() - timedelta(hours=3))
    rows = q.order_by(Entretien.debut_utc.desc() if not a_venir else Entretien.debut_utc.asc()).limit(200).all()
    return [ser(db, e, role_of(user, e, db) or "candidat", user) for e in rows]


@router.get("/entretiens/{eid}")
def get_interview(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    if role == "admin":
        audit(db, user, "admin_consultation_entretien", "entretien", e.id)
    return ser(db, e, role, user)


# ---------- salle Jitsi ----------
@router.post("/entretiens/{eid}/salle")
def enter_room(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Contrôle d'accès à CHAQUE affichage de la salle et à CHAQUE émission de jeton : participant de cet entretien, bon état, bonne fenêtre horaire."""
    e, role = access(db, eid, user)
    if role == "admin":
        audit(db, user, "acces_salle_refuse_admin", "entretien", eid)
        raise HTTPException(403, "L'administrateur supervise sans entrer dans la salle : seules les personnes concernées reçoivent un jeton.")
    if not jitsi.configured():
        raise HTTPException(503, "La visioconférence n'est pas configurée sur ce serveur.")
    if e.statut not in (st.LIEN, st.EN_COURS):
        msg = ("Le lien n'a pas encore été envoyé : l'entretien doit d'abord être confirmé." if e.statut in (st.PROPOSE, st.CONFIRME, st.REPROG, st.REFUSE)
               else "Cet entretien n'est plus ouvert (" + st.LABELS[e.statut].lower() + ").")
        return conflict(msg)
    ouv, ferm = window(e)
    now = timefmt.utcnow()
    if now < ouv:
        return JSONResponse(status_code=409, content={"detail": "La salle n'est pas encore ouverte.", "ouverture_utc": timefmt.iso_z(ouv), "debut_utc": timefmt.iso_z(e.debut_utc), "titre": e.titre})
    if now > ferm:
        return JSONResponse(status_code=410, content={"detail": "La salle est fermée."})
    if e.statut == st.LIEN:
        move(db, e, st.EN_COURS, user, role, "Premier participant en salle")
    if not db.query(EntretienPresence).filter(EntretienPresence.entretien_id == e.id, EntretienPresence.user_id == user.id, EntretienPresence.sortie_at.is_(None)).first():
        db.add(EntretienPresence(entretien_id=e.id, user_id=user.id, role=role))
    db.commit()
    moderator = role == "recruteur"
    name = (user.nom or "Participant").strip()
    token = jitsi.build_token(room=e.salle, user_id=user.id, name=name, moderator=moderator, window_end=ferm)
    audit(db, user, "jeton_jitsi", "entretien", e.id, role)
    return {"domaine": settings.JITSI_DOMAIN, "salle": e.salle, "jwt": token, "role": role, "moderateur": moderator, "nom_affiche": name, "titre": e.titre,
            "debut_utc": timefmt.iso_z(e.debut_utc), "fin_utc": timefmt.iso_z(e.debut_utc + timedelta(minutes=e.duree_min)), "ferme_utc": timefmt.iso_z(ferm),
            "offre": e_app(db, e).offre.titre, "peut_terminer": moderator}


@router.post("/entretiens/{eid}/sortie")
def leave_room(eid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    e, role = access(db, eid, user)
    for p in db.query(EntretienPresence).filter(EntretienPresence.entretien_id == e.id, EntretienPresence.user_id == user.id, EntretienPresence.sortie_at.is_(None)).all():
        p.sortie_at = timefmt.utcnow()
    db.commit()
    return {"ok": True}


# ---------- administrateur : supervision et réouverture tracée ----------
@router.get("/admin/entretiens")
def admin_list(statut: str | None = None, admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    q = db.query(Entretien)
    if statut:
        q = q.filter(Entretien.statut == statut)
    return [ser(db, e, "admin", admin) for e in q.order_by(Entretien.debut_utc.desc()).limit(300).all()]


class ReopenIn(BaseModel):
    motif: str = Field(min_length=5, max_length=500)


@router.post("/admin/entretiens/{eid}/rouvrir-decision")
def reopen(eid: int, body: ReopenIn, admin: User = Depends(require_role("admin")), db: Session = Depends(get_db)):
    """Seule façon de lever le verrou d'une décision : action explicite de l'administrateur, motif obligatoire, historisée et journalisée."""
    e = load(db, eid)
    if not e.decision_verrouillee or e.statut != st.DECISION:
        return conflict("Aucune décision verrouillée sur cet entretien.")
    previous = f"{e.decision} (motif interne conservé dans le journal)"
    move(db, e, st.TERMINE, admin, "admin", f"Décision rouverte par l'administrateur : {body.motif[:200]} ; décision précédente : {previous}")
    e.decision = e.decision_motif = e.decision_message = e.decision_at = e.decision_par = None
    e.decision_verrouillee = False
    app = e_app(db, e)
    app.statut = "entretien"
    app.historique = [*(app.historique or []), {"statut": "entretien", "date": timefmt.iso_z(timefmt.utcnow()), "par": admin.email, "mail": False, "message": "Décision rouverte par l'administrateur"}]
    db.commit()
    notify_rec(db, e, "Décision rouverte", f"{app.offre.titre} : un administrateur a rouvert la décision", )
    audit(db, admin, "reouverture_decision", "entretien", e.id, f"{body.motif[:150]} | précédente : {previous}")
    return ser(db, e, "admin", admin)
