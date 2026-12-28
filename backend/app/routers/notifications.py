"""Notifications dans l'application : le badge s'incrémente à chaque événement non consulté, se décrémente à la lecture, « tout lire » disponible."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import current_user
from ..models import User
from ..models_v3 import Notification
from ..services import notifier, v3

router = APIRouter(prefix="/me/notifications", tags=["notifications"])


def ser(n: Notification) -> dict:
    return {"id": n.id, "type": n.type, "titre": n.titre, "corps": n.corps, "lien": n.lien, "compteur": n.compteur or 1, "lu": n.lu,
            "date": n.date_creation.strftime("%Y-%m-%dT%H:%M:%SZ")}


@router.get("/compteur")
def counter(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not v3.ready():                                   # migration non appliquée : le badge reste simplement à 0
        return {"non_lues": 0, "pret": False}
    return {"non_lues": notifier.unread_count(db, user.id), "pret": True}


@router.get("")
def list_notifications(statut: str = "toutes", limit: int = 30, offset: int = 0, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v3.require_v3()
    q = db.query(Notification).filter(Notification.user_id == user.id)
    if statut == "non_lues":
        q = q.filter(Notification.lu.is_(False))
    total = q.count()
    rows = q.order_by(Notification.date_creation.desc(), Notification.id.desc()).offset(max(0, offset)).limit(max(1, min(limit, 100))).all()
    return {"total": total, "non_lues": notifier.unread_count(db, user.id), "notifications": [ser(n) for n in rows]}


@router.post("/tout-lire")
def read_all(user: User = Depends(current_user), db: Session = Depends(get_db)):
    v3.require_v3()
    n = db.query(Notification).filter(Notification.user_id == user.id, Notification.lu.is_(False)).update({"lu": True, "date_lecture": datetime.utcnow()})
    db.commit()
    return {"marquees": n, "non_lues": 0}


def own(db: Session, nid: int, user: User) -> Notification:
    n = db.get(Notification, nid)
    if not n or n.user_id != user.id:               # on ne révèle même pas l'existence de la notification d'un autre
        raise HTTPException(404, "Notification introuvable")
    return n


@router.post("/{nid}/lire")
def read_one(nid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v3.require_v3()
    n = own(db, nid, user)
    if not n.lu:
        n.lu, n.date_lecture = True, datetime.utcnow()
        db.commit()
    return {"id": n.id, "lu": True, "non_lues": notifier.unread_count(db, user.id)}


@router.post("/{nid}/non-lue")
def unread_one(nid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v3.require_v3()
    n = own(db, nid, user)
    n.lu, n.date_lecture = False, None
    db.commit()
    return {"id": n.id, "lu": False, "non_lues": notifier.unread_count(db, user.id)}


@router.delete("/{nid}")
def delete_one(nid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    v3.require_v3()
    db.delete(own(db, nid, user))
    db.commit()
    return {"non_lues": notifier.unread_count(db, user.id)}
