"""Abonnement des visiteurs (double opt-in, désinscription en un clic) et envoi d'une newsletter déclenché par l'administrateur."""
import threading
from datetime import datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import SessionLocal, get_db
from ..deps import audit, rate_limit, require_role
from ..models import User
from ..models_v3 import Abonne, NewsletterEnvoi
from ..security import create_purpose_token, decode_purpose
from ..services import email_templates, emailer, settings_store, v3
from ..services import newsletter as compose_service

router = APIRouter(tags=["newsletter"], dependencies=[Depends(v3.require_v3)])
admin_only = require_role("admin")


class EmailIn(BaseModel):
    email: EmailStr


class TokenIn(BaseModel):
    token: str


def _unsub_url(ab: Abonne) -> str:
    return f"{settings.FRONTEND_URL}/desinscription?token={create_purpose_token(ab.id, 'news_unsub', 60 * 24 * 365 * 3)}"


# ---------- public ----------
@router.post("/public/abonnement")
def subscribe(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "subscribe", 5)
    email = body.email.lower()
    ab = db.query(Abonne).filter(Abonne.email == email).first()
    if not ab:
        ab = Abonne(email=email)
        db.add(ab)
        db.commit()
    if not (ab.confirme and ab.actif):                   # déjà abonné : même réponse, aucun email (pas de fuite sur l'existence de l'abonné)
        ab.actif = True
        db.commit()
        token = create_purpose_token(ab.id, "news_confirm", 60 * 72)
        subject, html, text = email_templates.newsletter_confirm(settings_store.get(db, "nom_site"), f"{settings.FRONTEND_URL}/abonnement/confirmation?token={token}")
        emailer.send_async(email, subject, html, text, "newsletter_confirmation")
    return {"message": "Merci ! Un email de confirmation vient de vous être envoyé : cliquez sur le lien pour finaliser votre inscription."}


@router.post("/public/abonnement/confirmer")
def confirm(body: TokenIn, db: Session = Depends(get_db)):
    try:
        ab = db.get(Abonne, int(decode_purpose(body.token, "news_confirm")["sub"]))
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(400, "Lien invalide ou expiré. Refaites votre inscription depuis la page d'accueil.")
    if not ab:
        raise HTTPException(400, "Inscription introuvable")
    ab.confirme, ab.actif, ab.date_confirmation, ab.date_desinscription = True, True, datetime.utcnow(), None
    db.commit()
    return {"message": "Inscription confirmée. Vous recevrez nos prochaines nouveautés."}


@router.post("/public/abonnement/desinscrire")
def unsubscribe(body: TokenIn, db: Session = Depends(get_db)):
    try:
        ab = db.get(Abonne, int(decode_purpose(body.token, "news_unsub")["sub"]))
    except (jwt.PyJWTError, ValueError):
        raise HTTPException(400, "Lien de désinscription invalide")
    if ab:
        ab.actif, ab.date_desinscription = False, datetime.utcnow()
        db.commit()
    return {"message": "Vous êtes désabonné. Vous ne recevrez plus nos emails."}


# ---------- administration ----------
@router.get("/admin/newsletter/abonnes")
def list_subscribers(q: str | None = None, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    query = db.query(Abonne)
    if q:
        query = query.filter(Abonne.email.like(f"%{q.lower()}%"))
    rows = query.order_by(Abonne.id.desc()).limit(500).all()
    return {"total": db.query(Abonne).count(), "confirmes_actifs": db.query(Abonne).filter(Abonne.confirme.is_(True), Abonne.actif.is_(True)).count(),
            "abonnes": [{"id": a.id, "email": a.email, "confirme": a.confirme, "actif": a.actif, "date": a.date_creation.isoformat()} for a in rows]}


@router.delete("/admin/newsletter/abonnes/{aid}")
def delete_subscriber(aid: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    ab = db.get(Abonne, aid)
    if not ab:
        raise HTTPException(404, "Abonné introuvable")
    db.delete(ab)
    db.commit()
    audit(db, admin, "suppression_abonne", "abonne", aid)
    return {"ok": True}


class ComposeIn(BaseModel):
    sujet: str = Field(min_length=3, max_length=200)
    intro: str = Field(default="", max_length=3000)
    jours: int = Field(default=14, ge=1, le=365)
    offre_ids: list[int] | None = None
    inclure_offres: bool = True
    inclure_succes: bool = True
    test_to: EmailStr | None = None                    # envoi de test à une seule adresse (n'écrit rien dans l'historique)


def _render(db: Session, body: ComposeIn, unsub: str | None):
    data = compose_service.compose(db, body.jours, body.offre_ids, body.inclure_offres, body.inclure_succes)
    cfg = settings_store.all_settings(db)
    return data, email_templates.newsletter(cfg["nom_site"], body.sujet, body.intro, data["offres"], data["succes"], f"{settings.FRONTEND_URL}/#offres", unsub, cfg["signature_email"])


@router.post("/admin/newsletter/apercu")
def preview(body: ComposeIn, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    data, (subject, html, _text) = _render(db, body, None)
    return {"sujet": subject, "html": html, "nb_offres": len(data["offres"]), "succes": data["succes"],
            "destinataires": db.query(Abonne).filter(Abonne.confirme.is_(True), Abonne.actif.is_(True)).count()}


def _send_all(sujet_body: dict, admin_id: int):
    db = SessionLocal()
    sent = failed = 0
    try:
        body = ComposeIn(**sujet_body)
        data = compose_service.compose(db, body.jours, body.offre_ids, body.inclure_offres, body.inclure_succes)
        cfg = settings_store.all_settings(db)
        for ab in db.query(Abonne).filter(Abonne.confirme.is_(True), Abonne.actif.is_(True)).all():
            subject, html, text = email_templates.newsletter(cfg["nom_site"], body.sujet, body.intro, data["offres"], data["succes"], f"{settings.FRONTEND_URL}/#offres", _unsub_url(ab), cfg["signature_email"])
            if emailer.send_sync(ab.email, subject, html, text, "newsletter") == "échec":
                failed += 1
            else:
                sent += 1
        db.add(NewsletterEnvoi(admin_id=admin_id, sujet=body.sujet[:200], nb_destinataires=sent, nb_echecs=failed))
        db.commit()
    finally:
        db.close()


@router.post("/admin/newsletter/envoyer")
def send(body: ComposeIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Déclenche l'envoi. Avec `test_to` : un seul email de test. Sinon : tous les abonnés confirmés et actifs, en tâche de fond."""
    data, (subject, html, text) = _render(db, body, None)
    if not data["offres"] and not (data["succes"]["total"] or data["succes"]["temoignages"]) and not body.intro.strip():
        raise HTTPException(422, "La newsletter est vide : ajoutez un message, des offres ou des succès.")
    if body.test_to:
        emailer.send_sync(body.test_to, "[Test] " + subject, html, text, "newsletter_test")
        return {"test": True, "message": f"Email de test envoyé à {body.test_to}."}
    n = db.query(Abonne).filter(Abonne.confirme.is_(True), Abonne.actif.is_(True)).count()
    if n == 0:
        raise HTTPException(409, "Aucun abonné confirmé pour le moment.")
    threading.Thread(target=_send_all, args=(body.model_dump(mode="json"), admin.id), daemon=True).start()
    audit(db, admin, "envoi_newsletter", "newsletter", None, f"{n} destinataire(s) : {body.sujet[:100]}")
    return {"test": False, "destinataires": n, "message": f"Envoi lancé vers {n} abonné(s). Le suivi est dans l'onglet Emails."}


@router.get("/admin/newsletter/envois")
def history(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [{"id": e.id, "sujet": e.sujet, "destinataires": e.nb_destinataires, "echecs": e.nb_echecs, "date": e.date.isoformat()}
            for e in db.query(NewsletterEnvoi).order_by(NewsletterEnvoi.id.desc()).limit(30).all()]
