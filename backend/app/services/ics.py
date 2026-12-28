"""Fichier calendrier .ics (RFC 5545) : l'entretien s'ajoute en un clic dans Google Agenda, Outlook, Apple Calendrier."""
from datetime import datetime, timedelta


def _esc(s: str) -> str:
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def _fold(line: str) -> str:
    out, b = [], line.encode("utf-8")
    while len(b) > 74:
        cut = 74
        while cut > 0 and (b[cut] & 0xC0) == 0x80:      # ne coupe pas au milieu d'un caractère UTF-8
            cut -= 1
        out.append(b[:cut].decode("utf-8")); b = b[cut:]
        b = b" " + b
    out.append(b.decode("utf-8"))
    return "\r\n".join(out)


def build_ics(*, uid: str, titre: str, debut_utc: datetime, duree_min: int, url: str, description: str = "", annule: bool = False, stamp: datetime | None = None) -> str:
    f = lambda d: d.strftime("%Y%m%dT%H%M%SZ")
    stamp = stamp or datetime.utcnow()
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//Formol//Entretiens//FR", "CALSCALE:GREGORIAN", f"METHOD:{'CANCEL' if annule else 'REQUEST'}", "BEGIN:VEVENT",
             f"UID:{uid}", f"DTSTAMP:{f(stamp)}", f"DTSTART:{f(debut_utc)}", f"DTEND:{f(debut_utc + timedelta(minutes=duree_min))}", f"SUMMARY:{_esc(titre)}",
             f"DESCRIPTION:{_esc((description + chr(10) if description else '') + 'Rejoindre : ' + url)}", f"URL:{url}", f"LOCATION:{_esc(url)}",
             f"STATUS:{'CANCELLED' if annule else 'CONFIRMED'}", "BEGIN:VALARM", "TRIGGER:-PT15M", "ACTION:DISPLAY", "DESCRIPTION:Entretien dans 15 minutes", "END:VALARM", "END:VEVENT", "END:VCALENDAR"]
    return "\r\n".join(_fold(l) for l in lines) + "\r\n"
