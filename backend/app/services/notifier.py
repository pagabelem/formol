"""Notifications dans l'application. Chaque notification s'ouvre dans SA PROPRE session : un échec ici ne peut jamais casser l'action principale."""
import logging
from datetime import datetime

from sqlalchemy import func

from ..database import SessionLocal
from ..models import now
from ..models_v3 import Notification
from . import v3

log = logging.getLogger("formol.notifier")


def notify(user_id: int | None, type: str, titre: str, corps: str = "", lien: str = "", cle: str | None = None) -> int | None:
    """Crée une notification. Avec `cle` : si une notification NON LUE de même clé existe, son compteur est incrémenté (ex. « 3 nouveaux messages »)."""
    if not user_id or not v3.ready():
        return None
    db = SessionLocal()
    try:
        if cle:
            existing = db.query(Notification).filter(Notification.user_id == user_id, Notification.cle == cle, Notification.lu.is_(False)).first()
            if existing:
                existing.compteur = (existing.compteur or 1) + 1
                existing.titre, existing.corps, existing.date_creation = titre[:200], corps[:600], now()
                db.commit()
                return existing.id
        n = Notification(user_id=user_id, type=type[:40], titre=titre[:200], corps=corps[:600], lien=lien[:300], cle=cle)
        db.add(n)
        db.commit()
        return n.id
    except Exception as exc:
        db.rollback()
        log.warning("notification ignorée : %s", exc)
        return None
    finally:
        db.close()


def unread_count(db, user_id: int) -> int:
    """Le badge compte les événements, pas les lignes : 3 messages regroupés dans une notification valent 3."""
    return int(db.query(func.coalesce(func.sum(Notification.compteur), 0)).filter(Notification.user_id == user_id, Notification.lu.is_(False)).scalar() or 0)


def mark_read_by_key(db, user_id: int, cle: str) -> None:
    for n in db.query(Notification).filter(Notification.user_id == user_id, Notification.cle == cle, Notification.lu.is_(False)).all():
        n.lu, n.date_lecture = True, datetime.utcnow()
    db.commit()
