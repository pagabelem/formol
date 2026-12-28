"""Dates : stockage en UTC (naïf), affichage et saisie dans le fuseau de chaque utilisateur (zoneinfo, heure d'été gérée)."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août", "septembre", "octobre", "novembre", "décembre"]
UTC = timezone.utc


def valid_tz(name: str) -> bool:
    try:
        ZoneInfo(name)
        return True
    except (ZoneInfoNotFoundError, ValueError, KeyError, OSError):
        return False


def get_tz(name: str | None) -> ZoneInfo:
    return ZoneInfo(name) if name and valid_tz(name) else ZoneInfo("UTC")


def utcnow() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def to_local(naive_utc: datetime, tz_name: str) -> datetime:
    return naive_utc.replace(tzinfo=UTC).astimezone(get_tz(tz_name))


def to_utc(aware: datetime) -> datetime:
    return aware.astimezone(UTC).replace(tzinfo=None)


def parse_datetime(value: str, tz_name: str) -> datetime:
    """'2026-12-14T14:30' (heure locale du fuseau donné) ou '...Z' / '...+01:00' -> UTC naïf.
    Refuse une heure locale inexistante (saut de l'heure d'été) au lieu de la décaler silencieusement."""
    try:
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except (ValueError, AttributeError):
        raise ValueError("Date invalide (format attendu : AAAA-MM-JJTHH:MM)")
    if dt.tzinfo is not None:
        return to_utc(dt)
    tz = get_tz(tz_name)
    local = dt.replace(tzinfo=tz)
    if local.astimezone(UTC).astimezone(tz).replace(tzinfo=None) != dt:
        raise ValueError("Cette heure n'existe pas dans ce fuseau (changement d'heure) : choisissez une autre heure")
    return to_utc(local)


def iso_z(naive_utc: datetime | None) -> str | None:
    return naive_utc.strftime("%Y-%m-%dT%H:%M:%SZ") if naive_utc else None


def fmt_dt(naive_utc: datetime, tz_name: str) -> str:
    l = to_local(naive_utc, tz_name)
    return f"{JOURS[l.weekday()]} {l.day} {MOIS[l.month - 1]} {l.year} à {l.hour}h{l.minute:02d} ({tz_name})"


def fmt_range(naive_utc: datetime, duree_min: int, tz_name: str) -> str:
    end = to_local(naive_utc + timedelta(minutes=duree_min), tz_name)
    return f"{fmt_dt(naive_utc, tz_name)}, jusqu'à {end.hour}h{end.minute:02d}"
