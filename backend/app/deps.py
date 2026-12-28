import time
from collections import defaultdict, deque

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from .database import get_db
from .models import AuditLog, User
from .security import decode_token, fingerprint

bearer = HTTPBearer(auto_error=False)


def current_user(creds: HTTPAuthorizationCredentials = Depends(bearer), db: Session = Depends(get_db)) -> User:
    if not creds:
        raise HTTPException(401, "Authentification requise")
    try:
        payload = decode_token(creds.credentials)
    except Exception:
        raise HTTPException(401, "Jeton invalide ou expiré")
    user = db.get(User, int(payload["sub"]))
    if not user or not user.actif:
        raise HTTPException(401, "Compte inconnu ou désactivé")
    if payload.get("ph") != fingerprint(user.mot_de_passe_hash):
        raise HTTPException(401, "Session expirée : reconnectez-vous")
    return user


def require_role(*roles):
    """Contrôle d'accès par rôle sur chaque endpoint (F1)."""
    def dep(user: User = Depends(current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Accès refusé pour votre rôle")
        return user
    return dep


def audit(db: Session, user, action: str, objet: str, objet_id=None, detail: str = ""):
    db.add(AuditLog(user_id=getattr(user, "id", None), action=action, objet=objet, objet_id=objet_id, detail=detail[:255]))
    db.commit()


_hits: dict = defaultdict(deque)


def rate_limit(request: Request, bucket: str, limit: int = 10, window: int = 60):
    """Limiteur en mémoire (par IP et par action) contre le bourrinage de connexion / d'envoi d'emails."""
    key = (bucket, request.client.host if request.client else "?")
    q, t = _hits[key], time.time()
    while q and q[0] < t - window:
        q.popleft()
    if len(q) >= limit:
        raise HTTPException(429, "Trop de tentatives : réessayez dans une minute")
    q.append(t)
