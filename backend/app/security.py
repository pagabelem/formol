from datetime import datetime, timedelta

import hashlib

import bcrypt
import jwt

from .config import settings


def hash_password(pw: str) -> str:
    return bcrypt.hashpw(pw.encode()[:72], bcrypt.gensalt()).decode()


def verify_password(pw: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(pw.encode()[:72], hashed.encode())
    except ValueError:
        return False


def create_token(user_id: int, role: str, password_hash: str) -> str:
    """Le jeton porte l'empreinte du mot de passe : changer de mot de passe ferme les sessions ouvertes."""
    exp = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_MINUTES)
    return jwt.encode({"sub": str(user_id), "role": role, "ph": fingerprint(password_hash), "exp": exp}, settings.SECRET_KEY, algorithm="HS256")


def decode_token(token: str) -> dict:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    if "purpose" in payload:     # un jeton d'activation ou de réinitialisation n'ouvre pas de session
        raise jwt.InvalidTokenError("jeton à usage spécifique")
    return payload


def fingerprint(password_hash: str) -> str:
    return hashlib.sha256(password_hash.encode()).hexdigest()[:16]


def create_purpose_token(user_id: int, purpose: str, minutes: int, extra: dict | None = None) -> str:
    exp = datetime.utcnow() + timedelta(minutes=minutes)
    return jwt.encode({"sub": str(user_id), "purpose": purpose, "exp": exp, **(extra or {})}, settings.SECRET_KEY, algorithm="HS256")


def decode_purpose(token: str, purpose: str) -> dict:
    payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
    if payload.get("purpose") != purpose:
        raise jwt.InvalidTokenError("mauvais usage du jeton")
    return payload
