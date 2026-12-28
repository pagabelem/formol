"""Vérification de disponibilité d'un créneau d'entretien : fonction PURE (aucun accès base), donc testable cas par cas.

Règles : créneau dans le futur avec préavis minimum ; dans les disponibilités déclarées du candidat (créneaux hebdomadaires récurrents,
en heure locale du candidat) ; hors indisponibilités datées ; sans chevauchement avec un autre entretien actif du candidat NI du/des recruteur(s).
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from . import timefmt


@dataclass
class Busy:
    debut: datetime            # UTC naïf
    fin: datetime
    label: str = "un autre entretien"


@dataclass
class Context:
    tz: str = "UTC"                                                       # fuseau du CANDIDAT (ses disponibilités sont en heure locale)
    regles: list = field(default_factory=list)                            # [(jour_semaine 0=lundi, debut_min, fin_min)]
    exceptions: list = field(default_factory=list)                        # [(debut_utc, fin_utc, motif)]
    occupe_candidat: list = field(default_factory=list)                   # [Busy]
    occupe_recruteurs: list = field(default_factory=list)                 # [Busy]
    exiger_declaration: bool = True
    preavis_heures: float = 2.0
    tz_affichage: str = "UTC"                                             # fuseau du recruteur pour les messages


def overlap(a0, a1, b0, b1) -> bool:
    return a0 < b1 and b0 < a1                                            # des créneaux qui se touchent (fin = début) ne se chevauchent pas


def check_slot(ctx: Context, debut: datetime, duree_min: int, now: datetime | None = None) -> dict:
    now = now or timefmt.utcnow()
    fin = debut + timedelta(minutes=duree_min)
    problemes: list[dict] = []
    add = lambda code, msg, **kw: problemes.append({"code": code, "message": msg, **kw})

    if debut <= now:
        add("passe", "Ce créneau est dans le passé.")
    elif debut < now + timedelta(hours=ctx.preavis_heures):
        add("preavis", f"Le préavis minimum de {ctx.preavis_heures:g} h n'est pas respecté.")

    if not ctx.regles:
        if ctx.exiger_declaration:
            add("non_declare", "Le candidat n'a pas encore renseigné ses disponibilités : impossible de vérifier ce créneau.")
    else:
        l0, l1 = timefmt.to_local(debut, ctx.tz), timefmt.to_local(fin, ctx.tz)
        m0 = l0.hour * 60 + l0.minute
        same_day = l0.date() == l1.date() or (l1.hour == 0 and l1.minute == 0 and (l1.date() - l0.date()).days == 1)
        m1 = 1440 if l1.date() != l0.date() else l1.hour * 60 + l1.minute
        inside = same_day and any(j == l0.weekday() and d <= m0 and m1 <= f for j, d, f in ctx.regles)
        if not inside:
            add("hors_disponibilites", f"Hors des disponibilités déclarées du candidat ({timefmt.JOURS[l0.weekday()]} {l0.hour}h{l0.minute:02d}-{l1.hour}h{l1.minute:02d}, heure du candidat).")

    for d, f, motif in ctx.exceptions:
        if overlap(debut, fin, d, f):
            add("indisponible", "Le candidat a déclaré une indisponibilité sur ce créneau" + (f" ({motif})." if motif else "."), conflit={"debut": timefmt.iso_z(d), "fin": timefmt.iso_z(f)})
    for b in ctx.occupe_candidat:
        if overlap(debut, fin, b.debut, b.fin):
            add("conflit_candidat", f"Conflit : le candidat a déjà {b.label} ({timefmt.fmt_dt(b.debut, ctx.tz_affichage)}).", conflit={"debut": timefmt.iso_z(b.debut), "fin": timefmt.iso_z(b.fin)})
    for b in ctx.occupe_recruteurs:
        if overlap(debut, fin, b.debut, b.fin):
            add("conflit_recruteur", f"Conflit : un recruteur a déjà {b.label} ({timefmt.fmt_dt(b.debut, ctx.tz_affichage)}).", conflit={"debut": timefmt.iso_z(b.debut), "fin": timefmt.iso_z(b.fin)})

    ok = not problemes
    return {"ok": ok, "code": "disponible" if ok else problemes[0]["code"], "message": "Créneau disponible." if ok else problemes[0]["message"],
            "problemes": problemes, "debut_utc": timefmt.iso_z(debut), "fin_utc": timefmt.iso_z(fin)}


def find_alternatives(ctx: Context, debut: datetime, duree_min: int, now: datetime | None = None, n: int = 6, horizon_days: int = 14, pas_min: int = 30) -> list[dict]:
    """Prochains créneaux valides à partir de la demande : au plus 2 par jour et espacés d'au moins une durée, pour offrir un vrai choix."""
    now = now or timefmt.utcnow()
    start = max(debut, now)
    start = start.replace(second=0, microsecond=0)
    start += timedelta(minutes=(-(start.hour * 60 + start.minute)) % pas_min)           # aligne sur :00 / :30
    out, per_day, last_end = [], {}, None
    t, limit = start, start + timedelta(days=horizon_days)
    while t < limit and len(out) < n:
        if last_end is None or t >= last_end + timedelta(minutes=pas_min):
            if check_slot(ctx, t, duree_min, now)["ok"]:
                day = timefmt.to_local(t, ctx.tz).date()
                if per_day.get(day, 0) < 2:
                    per_day[day] = per_day.get(day, 0) + 1
                    out.append({"debut_utc": timefmt.iso_z(t), "fin_utc": timefmt.iso_z(t + timedelta(minutes=duree_min)), "libelle": timefmt.fmt_dt(t, ctx.tz_affichage)})
                    last_end = t + timedelta(minutes=duree_min)
        t += timedelta(minutes=pas_min)
    return out
