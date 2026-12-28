"""Envoi d'emails via le service Nodemailer (Gmail SMTP). Sans MAILER_URL : simulation, le contenu est écrit dans les logs."""
import threading

import httpx

from ..config import settings
from ..database import SessionLocal
from ..models import EmailLog


def _deliver(to: str, subject: str, html: str, text: str, kind: str, attachments: list | None = None):
    db = SessionLocal()
    log = EmailLog(destinataire=to, sujet=subject[:250], type=kind, statut="simulé")
    try:
        if not settings.MAILER_URL:
            print(f"\n[EMAIL simulé] à {to} | {subject}\n{text}\n", flush=True)
        else:
            r = httpx.post(f"{settings.MAILER_URL}/send", headers={"x-mailer-key": settings.MAILER_KEY},
                           json={"to": to, "subject": subject, "html": html, "text": text, **({"attachments": attachments} if attachments else {})}, timeout=30)
            if r.status_code != 200:
                raise RuntimeError(r.text[:300])
            log.statut = "envoyé"
    except Exception as exc:
        log.statut, log.erreur = "échec", str(exc)[:480]
        print(f"[EMAIL échec] {to} : {exc}", flush=True)
    db.add(log)
    db.commit()
    db.close()
    return log.statut


def send_async(to: str, subject: str, html: str, text: str, kind: str, attachments: list | None = None):
    """N'attend pas Gmail : la requête HTTP de l'utilisateur ne dépend jamais de l'envoi."""
    threading.Thread(target=_deliver, args=(to, subject, html, text, kind, attachments), daemon=True).start()


def send_sync(to: str, subject: str, html: str, text: str, kind: str, attachments: list | None = None):
    return _deliver(to, subject, html, text, kind, attachments)
