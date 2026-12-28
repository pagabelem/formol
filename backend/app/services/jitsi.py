"""Jetons JWT pour Jitsi Meet auto-hébergé (HS256). Le secret ne quitte jamais le serveur."""
import time
import uuid
from datetime import datetime, timedelta, timezone

import jwt

from ..config import settings


def configured() -> bool:
    return bool(settings.JITSI_DOMAIN and settings.JITSI_APP_ID and settings.JITSI_APP_SECRET)


def new_room() -> str:
    """Nom de salle imprévisible (uuid4), avec préfixe propre à cette application."""
    return f"{settings.JITSI_ROOM_PREFIX}-{uuid.uuid4()}"


def access_window(debut: datetime, duree_min: int, early_min: int | None = None, margin_min: int | None = None) -> tuple[datetime, datetime]:
    early = settings.INTERVIEW_EARLY_JOIN_MIN if early_min is None else early_min
    margin = settings.INTERVIEW_END_MARGIN_MIN if margin_min is None else margin_min
    return debut - timedelta(minutes=early), debut + timedelta(minutes=duree_min + margin)


def build_token(*, room: str, user_id: int, name: str, moderator: bool, window_end: datetime | None = None, now: float | None = None,
                app_id: str | None = None, secret: str | None = None, sub: str | None = None, aud: str | None = None, ttl: int | None = None) -> str:
    """Claims validés avec Jitsi : iss/aud = app id, sub = XMPP_DOMAIN, room = salle unique, nbf/exp courts, rôle modérateur seulement pour le recruteur."""
    now = now if now is not None else time.time()
    app_id = app_id or settings.JITSI_APP_ID
    exp = now + (ttl or settings.JITSI_TOKEN_TTL_SECONDS)
    if window_end is not None:
        end = window_end if window_end.tzinfo else window_end.replace(tzinfo=timezone.utc)      # les dates de la base sont en UTC naïf
        exp = min(exp, end.timestamp())
    payload = {
        "iss": app_id, "aud": aud or settings.JITSI_JWT_AUD or app_id, "sub": sub or settings.JITSI_JWT_SUB,
        "room": room, "nbf": int(now) - 10, "exp": int(exp), "moderator": bool(moderator),
        "context": {"user": {"id": str(user_id), "name": name[:80], "moderator": "true" if moderator else "false", "affiliation": "owner" if moderator else "member"}},
    }
    return jwt.encode(payload, secret or settings.JITSI_APP_SECRET, algorithm="HS256")
