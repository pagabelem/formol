"""Préférences (fuseau horaire, témoignage) et disponibilités du candidat : créneaux hebdomadaires récurrents + indisponibilités datées."""
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import current_user, require_role
from ..models import User
from ..models_v3 import DisponibiliteRecurrente, Indisponibilite, Preference
from ..services import timefmt, v3

router = APIRouter(prefix="/me", tags=["disponibilites"], dependencies=[Depends(v3.require_v3)])


def get_pref(db: Session, user_id: int) -> Preference:
    return db.get(Preference, user_id) or Preference(user_id=user_id, fuseau=settings.DEFAULT_TIMEZONE if timefmt.valid_tz(settings.DEFAULT_TIMEZONE) else "UTC", temoignage_ok=False)


class PrefIn(BaseModel):
    fuseau: str | None = None
    temoignage_ok: bool | None = None


@router.get("/preferences")
def read_prefs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = get_pref(db, user.id)
    return {"fuseau": p.fuseau, "temoignage_ok": bool(p.temoignage_ok), "defini": db.get(Preference, user.id) is not None}


@router.put("/preferences")
def write_prefs(body: PrefIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = db.get(Preference, user.id) or Preference(user_id=user.id, fuseau=get_pref(db, user.id).fuseau, temoignage_ok=False)
    if body.fuseau is not None:
        if not timefmt.valid_tz(body.fuseau):
            raise HTTPException(422, "Fuseau horaire inconnu (exemple : Europe/Paris, Africa/Casablanca)")
        p.fuseau = body.fuseau
    if body.temoignage_ok is not None:
        p.temoignage_ok = body.temoignage_ok
    db.add(p)
    db.commit()
    return {"fuseau": p.fuseau, "temoignage_ok": bool(p.temoignage_ok), "defini": True}


# ---------- disponibilités (candidat) ----------
class SlotIn(BaseModel):
    jour: int = Field(ge=0, le=6)                    # 0 = lundi
    debut: str                                       # "09:00" (heure locale du candidat)
    fin: str


class RecurIn(BaseModel):
    recurrentes: list[SlotIn] = Field(max_length=40)


class IndispoIn(BaseModel):
    debut: str
    fin: str
    motif: str = Field(default="", max_length=200)


def hm(v: str) -> int:
    try:
        h, m = v.split(":")
        h, m = int(h), int(m)
    except ValueError:
        raise HTTPException(422, f"Heure invalide : « {v} » (format HH:MM)")
    if not (0 <= h <= 24 and 0 <= m < 60) or (h == 24 and m):
        raise HTTPException(422, f"Heure invalide : « {v} »")
    return h * 60 + m


def fmt_min(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def ser_dispos(db: Session, user: User) -> dict:
    tz = get_pref(db, user.id).fuseau
    rec = db.query(DisponibiliteRecurrente).filter_by(user_id=user.id).order_by(DisponibiliteRecurrente.jour_semaine, DisponibiliteRecurrente.debut_min).all()
    ind = db.query(Indisponibilite).filter_by(user_id=user.id).order_by(Indisponibilite.debut_utc).all()
    return {"fuseau": tz, "recurrentes": [{"jour": r.jour_semaine, "debut": fmt_min(r.debut_min), "fin": fmt_min(r.fin_min)} for r in rec],
            "indisponibilites": [{"id": i.id, "debut_utc": timefmt.iso_z(i.debut_utc), "fin_utc": timefmt.iso_z(i.fin_utc), "debut_local": timefmt.fmt_dt(i.debut_utc, tz),
                                  "fin_local": timefmt.fmt_dt(i.fin_utc, tz), "motif": i.motif} for i in ind]}


@router.get("/disponibilites")
def read_dispos(user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    return ser_dispos(db, user)


@router.put("/disponibilites")
def write_dispos(body: RecurIn, user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    """Remplace tous les créneaux récurrents. Les créneaux qui se chevauchent le même jour sont fusionnés."""
    by_day: dict[int, list] = {}
    for s in body.recurrentes:
        a, b = hm(s.debut), hm(s.fin)
        if b <= a:
            raise HTTPException(422, f"Le créneau {s.debut}-{s.fin} se termine avant son début")
        by_day.setdefault(s.jour, []).append([a, b])
    db.query(DisponibiliteRecurrente).filter_by(user_id=user.id).delete()
    for jour, spans in by_day.items():
        spans.sort()
        merged = [spans[0]]
        for a, b in spans[1:]:
            if a <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], b)
            else:
                merged.append([a, b])
        for a, b in merged:
            db.add(DisponibiliteRecurrente(user_id=user.id, jour_semaine=jour, debut_min=a, fin_min=b))
    db.commit()
    return ser_dispos(db, user)


@router.post("/indisponibilites", status_code=201)
def add_unavailability(body: IndispoIn, user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    tz = get_pref(db, user.id).fuseau
    try:
        d, f = timefmt.parse_datetime(body.debut, tz), timefmt.parse_datetime(body.fin, tz)
    except ValueError as exc:
        raise HTTPException(422, str(exc))
    if f <= d:
        raise HTTPException(422, "La fin doit être après le début")
    db.add(Indisponibilite(user_id=user.id, debut_utc=d, fin_utc=f, motif=body.motif.strip()))
    db.commit()
    return ser_dispos(db, user)


@router.delete("/indisponibilites/{iid}")
def remove_unavailability(iid: int, user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    row = db.get(Indisponibilite, iid)
    if not row or row.user_id != user.id:
        raise HTTPException(404, "Indisponibilité introuvable")
    db.delete(row)
    db.commit()
    return ser_dispos(db, user)
