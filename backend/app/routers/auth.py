from datetime import datetime

import jwt
from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, rate_limit
from ..models import Candidat, User
from ..security import create_purpose_token, create_token, decode_purpose, fingerprint, hash_password, verify_password
from ..services import email_templates, emailer, settings_store

router = APIRouter(tags=["auth"])


class RegisterIn(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=72)
    nom: str = Field(default="", max_length=120)


class LoginIn(BaseModel):
    email: EmailStr
    password: str


class EmailIn(BaseModel):
    email: EmailStr


class ResetIn(BaseModel):
    token: str
    password: str = Field(min_length=8, max_length=72)


class TokenIn(BaseModel):
    token: str


def token_out(user: User) -> dict:
    return {"access_token": create_token(user.id, user.role, user.mot_de_passe_hash), "role": user.role, "email": user.email, "nom": user.nom, "photo": user.photo}


def send_activation(db: Session, user: User):
    cfg = settings_store.all_settings(db)
    token = create_purpose_token(user.id, "activation", settings.ACTIVATION_HOURS * 60)
    subject, html, text = email_templates.activation(cfg["nom_site"], user.nom, f"{settings.FRONTEND_URL}/activation?token={token}", settings.ACTIVATION_HOURS)
    emailer.send_async(user.email, subject, html, text, "activation")


def send_reset(db: Session, user: User, invitation: bool = False):
    cfg = settings_store.all_settings(db)
    token = create_purpose_token(user.id, "reset", settings.RESET_MINUTES, {"ph": fingerprint(user.mot_de_passe_hash)})
    subject, html, text = email_templates.reset(cfg["nom_site"], user.nom, f"{settings.FRONTEND_URL}/reinitialisation?token={token}", settings.RESET_MINUTES, invitation)
    emailer.send_async(user.email, subject, html, text, "invitation" if invitation else "mot_de_passe")


@router.get("/public/config")
def public_config(db: Session = Depends(get_db)):
    c = settings_store.all_settings(db)
    return {k: c[k] for k in ("nom_site", "annonce", "inscription_ouverte", "afficher_score_candidat", "poids", "email_contact")} | {"demo": settings.SEED_DEMO}


@router.post("/auth/register", status_code=201)
def register(body: RegisterIn, request: Request, db: Session = Depends(get_db)):
    """Inscription publique : candidats uniquement. Un email d'activation est envoyé (désactivable par l'administrateur)."""
    rate_limit(request, "register", 8)
    cfg = settings_store.all_settings(db)
    if not cfg["inscription_ouverte"]:
        raise HTTPException(403, "Les inscriptions sont fermées pour le moment")
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(409, "Un compte existe déjà avec cet email")
    need = cfg["activation_email_obligatoire"]
    user = User(email=body.email.lower(), nom=body.nom, mot_de_passe_hash=hash_password(body.password), role="candidat", email_verifie=not need, notif_email=True)
    db.add(user)
    db.flush()
    db.add(Candidat(user_id=user.id, nom=body.nom, email=user.email, consentement_at=None))
    db.commit()
    if need:
        send_activation(db, user)
        return {"activation_requise": True, "message": "Compte créé. Un email d'activation vient de vous être envoyé : cliquez sur le lien pour activer votre compte."}
    return {"activation_requise": False, **token_out(user)}


@router.post("/auth/activer")
def activate(body: TokenIn, db: Session = Depends(get_db)):
    try:
        payload = decode_purpose(body.token, "activation")
    except jwt.PyJWTError:
        raise HTTPException(400, "Lien d'activation invalide ou expiré. Demandez un nouvel email d'activation.")
    user = db.get(User, int(payload["sub"]))
    if not user:
        raise HTTPException(400, "Compte introuvable")
    user.email_verifie = True
    db.commit()
    return token_out(user)


@router.post("/auth/activation/renvoyer")
def resend_activation(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "resend", 5)
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if user and user.actif and not user.email_verifie:
        send_activation(db, user)
    return {"message": "Si un compte non activé existe pour cette adresse, un nouvel email vient d'être envoyé."}   # réponse identique : pas de fuite d'existence des comptes


@router.post("/auth/login")
def login(body: LoginIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "login", 12)
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if not user or not verify_password(body.password, user.mot_de_passe_hash):
        raise HTTPException(401, "Email ou mot de passe incorrect")
    if not user.actif:
        raise HTTPException(403, "Ce compte a été désactivé par un administrateur")
    if settings_store.get(db, "activation_email_obligatoire") and user.email_verifie is False:
        raise HTTPException(403, "Compte non activé : cliquez sur le lien reçu par email.")
    user.derniere_connexion = datetime.utcnow()
    db.commit()
    return token_out(user)


@router.post("/auth/mot-de-passe/oublie")
def forgot(body: EmailIn, request: Request, db: Session = Depends(get_db)):
    rate_limit(request, "forgot", 5)
    user = db.query(User).filter(User.email == body.email.lower()).first()
    if user and user.actif:
        send_reset(db, user)
    return {"message": "Si un compte existe pour cette adresse, un lien de modification vient d'être envoyé."}


@router.post("/auth/mot-de-passe/reinitialiser")
def reset_password(body: ResetIn, db: Session = Depends(get_db)):
    try:
        payload = decode_purpose(body.token, "reset")
    except jwt.PyJWTError:
        raise HTTPException(400, "Lien invalide ou expiré. Refaites une demande.")
    user = db.get(User, int(payload["sub"]))
    if not user or payload.get("ph") != fingerprint(user.mot_de_passe_hash):      # usage unique : le lien meurt dès que le mot de passe change
        raise HTTPException(400, "Ce lien a déjà été utilisé ou n'est plus valable.")
    user.mot_de_passe_hash = hash_password(body.password)
    user.email_verifie = True                                                     # le lien reçu par email prouve la possession de la boîte
    db.commit()
    return {"message": "Mot de passe modifié. Vous pouvez vous connecter."}


@router.get("/auth/me")
def me(user: User = Depends(current_user)):
    return {"id": user.id, "email": user.email, "nom": user.nom, "role": user.role, "photo": user.photo}
