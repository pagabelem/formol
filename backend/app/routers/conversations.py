"""Messagerie recruteur ↔ candidat. RÈGLE : seul le recruteur (ou l'administrateur, pour modération) peut OUVRIR une conversation ;
le candidat ne peut que répondre dans une conversation ouverte par l'entreprise. Toutes les règles sont appliquées ICI, côté serveur."""
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user, rate_limit
from ..models import User
from ..models import Candidature, Offre
from ..models_v3 import Conversation, ConversationLecture, Message
from ..services import chat_rules, email_templates, emailer, notifier, settings_store, timefmt, v3
from .applications import own_application

router = APIRouter(tags=["messagerie"], dependencies=[Depends(v3.require_v3)])
MASK = "[Message masqué par la modération]"


def cand_uid(c: Candidature) -> int | None:
    return c.cv.candidat.user_id


def role_in(db: Session, conv: Conversation, user: User) -> str | None:
    app = db.get(Candidature, conv.candidature_id)
    if user.id == app.offre.recruteur_id:
        return "recruteur"
    if user.id == cand_uid(app):
        return "candidat"
    return "admin" if user.role == "admin" else None


def access(db: Session, cid: int, user: User) -> tuple[Conversation, str]:
    conv = db.get(Conversation, cid)
    role = role_in(db, conv, user) if conv else None
    if not role:                                       # un tiers ne peut pas deviner l'existence d'une conversation
        audit(db, user, "acces_conversation_refuse", "conversation", cid)
        raise HTTPException(404, "Conversation introuvable")
    return conv, role


def recruiter_msgs(db: Session, conv: Conversation) -> int:
    return db.query(func.count(Message.id)).filter(Message.conversation_id == conv.id, Message.role.in_(("recruteur", "admin"))).scalar()


def can_write(db: Session, conv: Conversation, role: str) -> tuple[bool, str]:
    app = db.get(Candidature, conv.candidature_id)
    if role in ("recruteur", "admin"):
        return (conv.statut == "ouverte", "" if conv.statut == "ouverte" else "Conversation clôturée : rouvrez-la pour écrire.")
    opener = db.get(User, conv.ouverte_par)
    return chat_rules.candidate_can_reply(conv_statut=conv.statut, opened_by_role=opener.role if opener else "", recruiter_messages=recruiter_msgs(db, conv), candidature_statut=app.statut)


def unread(db: Session, conv: Conversation, user: User) -> int:
    lec = db.get(ConversationLecture, (conv.id, user.id))
    return db.query(func.count(Message.id)).filter(Message.conversation_id == conv.id, Message.id > (lec.dernier_lu_id if lec else 0), Message.auteur_id != user.id).scalar()


def ser(db: Session, conv: Conversation, user: User, role: str) -> dict:
    app = db.get(Candidature, conv.candidature_id)
    last = db.query(Message).filter_by(conversation_id=conv.id).order_by(Message.id.desc()).first()
    ok, why = can_write(db, conv, role)
    return {"id": conv.id, "candidature_id": conv.candidature_id, "numero": f"{conv.candidature_id:04d}", "offre": app.offre.titre, "statut": conv.statut, "role": role,
            "interlocuteur": (app.cv.candidat.nom or "Candidat") if role != "candidat" else (app.offre.recruteur.nom or "Le recruteur"),
            "peut_ecrire": ok, "raison": why, "non_lus": unread(db, conv, user), "date_maj": timefmt.iso_z(conv.date_maj),
            "dernier": (MASK if last.masque else last.contenu[:90]) if last else "", "peut_gerer": role in ("recruteur", "admin")}


def ser_msg(m: Message, viewer: User) -> dict:
    return {"id": m.id, "role": m.role, "moi": m.auteur_id == viewer.id, "contenu": MASK if m.masque else m.contenu, "masque": m.masque,
            "date": timefmt.iso_z(m.date), "signale": m.signale if viewer.role in ("recruteur", "admin") else False}


class OpenIn(BaseModel):
    message: str = Field(min_length=1, max_length=2000)


class MsgIn(BaseModel):
    contenu: str = Field(min_length=1, max_length=2200)


@router.post("/candidatures/{app_id}/conversation", status_code=201)
def open_conversation(app_id: int, body: OpenIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not chat_rules.can_open(user.role):             # un candidat ne démarre JAMAIS une conversation : refusé et journalisé
        audit(db, user, "tentative_ouverture_conversation_refusee", "candidature", app_id, f"rôle={user.role}")
        raise HTTPException(403, "Seul le recruteur peut ouvrir une conversation.")
    rate_limit(request, "chat_open", 20)
    app = own_application(db, app_id, user)            # le recruteur ne peut écrire que sur SES offres
    if not cand_uid(app):
        raise HTTPException(409, "Ce candidat n'a pas de compte : aucune messagerie possible.")
    existing = db.query(Conversation).filter_by(candidature_id=app_id).first()
    if existing:
        return JSONResponse(status_code=409, content={"detail": "Une conversation existe déjà pour cette candidature.", "conversation_id": existing.id})
    try:
        text = chat_rules.sanitize(body.message)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    conv = Conversation(candidature_id=app_id, ouverte_par=user.id)
    db.add(conv)
    db.flush()
    db.add(Message(conversation_id=conv.id, auteur_id=user.id, role="admin" if user.role == "admin" else "recruteur", contenu=text))
    db.commit()
    audit(db, user, "conversation_ouverte", "conversation", conv.id)
    _after_post(db, conv, user, "recruteur", app)
    return ser(db, conv, user, "recruteur" if user.role != "admin" else "admin")


@router.get("/conversations")
def my_conversations(user: User = Depends(current_user), db: Session = Depends(get_db)):
    q = db.query(Conversation).join(Candidature, Conversation.candidature_id == Candidature.id)
    if user.role == "recruteur":
        q = q.join(Offre, Candidature.offre_id == Offre.id).filter(Offre.recruteur_id == user.id)
    elif user.role == "candidat":
        from ..models import CV, Candidat
        q = q.join(CV, Candidature.cv_id == CV.id).join(Candidat, CV.candidat_id == Candidat.id).filter(Candidat.user_id == user.id)
    else:
        raise HTTPException(403, "Utilisez la modération (/admin/conversations)")
    return [ser(db, c, user, user.role) for c in q.order_by(Conversation.date_maj.desc()).limit(200).all()]


@router.get("/candidatures/{app_id}/conversation")
def conversation_of_application(app_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    app = db.get(Candidature, app_id)
    conv = db.query(Conversation).filter_by(candidature_id=app_id).first() if app else None
    role = role_in(db, conv, user) if conv else None
    if not conv or not role:
        return {"existe": False}
    return {"existe": True, **ser(db, conv, user, role)}


@router.get("/conversations/{cid}/messages")
def read_messages(cid: int, apres_id: int = 0, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv, role = access(db, cid, user)
    if role == "admin":
        audit(db, user, "admin_lecture_conversation", "conversation", cid)       # la modération est tracée
    rows = db.query(Message).filter(Message.conversation_id == cid, Message.id > apres_id).order_by(Message.id).limit(200).all()
    return {"conversation": ser(db, conv, user, role), "messages": [ser_msg(m, user) for m in rows]}


def _after_post(db: Session, conv: Conversation, author: User, author_role: str, app: Candidature):
    """Notification interne immédiate (compteur) + email regroupé : au plus un toutes les CHAT_EMAIL_THROTTLE_MIN minutes par conversation."""
    now = timefmt.utcnow()
    to_candidate = author_role in ("recruteur", "admin")
    target = db.get(User, cand_uid(app)) if to_candidate else app.offre.recruteur
    if not target:
        return
    notifier.notify(target.id, "message", "Nouveaux messages", f"{app.offre.titre}", f"/messages?c={conv.id}", cle=f"conv:{conv.id}")
    field = "dernier_email_candidat" if to_candidate else "dernier_email_recruteur"
    if target.notif_email is not False and chat_rules.email_due(getattr(conv, field), now, settings.CHAT_EMAIL_THROTTLE_MIN):
        last_lu = db.get(ConversationLecture, (conv.id, target.id))
        n = db.query(func.count(Message.id)).filter(Message.conversation_id == conv.id, Message.id > (last_lu.dernier_lu_id if last_lu else 0), Message.auteur_id != target.id).scalar()
        cfg = settings_store.all_settings(db)
        subject, html, text = email_templates.chat_message(cfg["nom_site"], target.nom, app.offre.titre, max(1, n), f"{settings.FRONTEND_URL}/messages?c={conv.id}", cfg["signature_email"])
        emailer.send_async(target.email, subject, html, text, "message")
        setattr(conv, field, now)
        db.commit()


@router.post("/conversations/{cid}/messages", status_code=201)
def post_message(cid: int, body: MsgIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv, role = access(db, cid, user)
    ok, why = can_write(db, conv, role)
    if not ok:
        audit(db, user, "ecriture_conversation_refusee", "conversation", cid, why[:120])
        raise HTTPException(403, why)
    if db.query(func.count(Message.id)).filter(Message.auteur_id == user.id, Message.date >= timefmt.utcnow() - timedelta(minutes=1)).scalar() >= 10:
        raise HTTPException(429, "Trop de messages en peu de temps : patientez une minute.")
    try:
        text = chat_rules.sanitize(body.contenu)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    m = Message(conversation_id=cid, auteur_id=user.id, role="candidat" if role == "candidat" else ("admin" if user.role == "admin" else "recruteur"), contenu=text)
    db.add(m)
    conv.date_maj = timefmt.utcnow()
    db.commit()
    _after_post(db, conv, user, role, db.get(Candidature, conv.candidature_id))
    return ser_msg(m, user)


@router.post("/conversations/{cid}/lire")
def mark_read(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv, role = access(db, cid, user)
    last = db.query(func.max(Message.id)).filter(Message.conversation_id == cid).scalar() or 0
    lec = db.get(ConversationLecture, (cid, user.id)) or ConversationLecture(conversation_id=cid, user_id=user.id, dernier_lu_id=0)
    lec.dernier_lu_id = max(lec.dernier_lu_id, last)
    db.add(lec)
    db.commit()
    notifier.mark_read_by_key(db, user.id, f"conv:{cid}")      # la notification liée est lue : le badge décrémente
    return {"non_lus": 0}


def manage(db: Session, cid: int, user: User, action: str) -> Conversation:
    conv = db.get(Conversation, cid)
    role = role_in(db, conv, user) if conv else None
    if role == "candidat":                              # le candidat ne clôture ni ne rouvre : refusé et journalisé
        audit(db, user, f"tentative_{action}_conversation_refusee", "conversation", cid)
        raise HTTPException(403, "Seul le recruteur peut gérer la conversation.")
    if role not in ("recruteur", "admin"):
        raise HTTPException(404, "Conversation introuvable")
    return conv


@router.post("/conversations/{cid}/cloturer")
def close(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv = manage(db, cid, user, "cloture")
    conv.statut, conv.date_maj = "cloturee", timefmt.utcnow()
    db.commit()
    audit(db, user, "conversation_cloturee", "conversation", cid)
    return {"statut": conv.statut}


@router.post("/conversations/{cid}/rouvrir")
def reopen(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    conv = manage(db, cid, user, "reouverture")
    conv.statut, conv.date_maj = "ouverte", timefmt.utcnow()
    db.commit()
    audit(db, user, "conversation_rouverte", "conversation", cid)
    return {"statut": conv.statut}


class ReportIn(BaseModel):
    motif: str = Field(default="", max_length=300)


@router.post("/messages/{mid}/signaler")
def report(mid: int, body: ReportIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    m = db.get(Message, mid)
    if not m:
        raise HTTPException(404, "Message introuvable")
    access(db, m.conversation_id, user)
    if m.auteur_id == user.id:
        raise HTTPException(422, "Vous ne pouvez pas signaler votre propre message.")
    m.signale, m.signale_par, m.signale_motif = True, user.id, body.motif.strip()[:300] or None
    db.commit()
    audit(db, user, "message_signale", "message", mid)
    return {"ok": True}


# ---------- administrateur : modération tracée ----------
@router.get("/admin/conversations")
def admin_list(signales: bool = False, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(403, "Réservé à l'administrateur")
    q = db.query(Conversation)
    if signales:
        q = q.filter(Conversation.id.in_(db.query(Message.conversation_id).filter(Message.signale.is_(True), Message.masque.is_(False))))
    out = []
    for c in q.order_by(Conversation.date_maj.desc()).limit(200).all():
        d = ser(db, c, user, "admin")
        d["signalements"] = db.query(func.count(Message.id)).filter(Message.conversation_id == c.id, Message.signale.is_(True), Message.masque.is_(False)).scalar()
        out.append(d)
    return out


@router.get("/admin/conversations/{cid}/signalements")
def admin_reports(cid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(403, "Réservé à l'administrateur")
    audit(db, user, "admin_lecture_signalements", "conversation", cid)
    return [{**ser_msg(m, user), "motif": m.signale_motif} for m in db.query(Message).filter(Message.conversation_id == cid, Message.signale.is_(True)).order_by(Message.id).all()]


@router.post("/admin/messages/{mid}/masquer")
def hide(mid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.role != "admin":
        raise HTTPException(403, "Réservé à l'administrateur")
    m = db.get(Message, mid)
    if not m:
        raise HTTPException(404, "Message introuvable")
    m.masque = True
    db.commit()
    audit(db, user, "message_masque", "message", mid)
    return {"ok": True}
