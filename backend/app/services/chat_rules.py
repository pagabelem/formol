"""Règles métier de la messagerie (pures, testables). Elles sont appelées par le routeur : la règle n'est JAMAIS seulement dans l'interface."""
import re
from datetime import datetime, timedelta

MAX_LEN = 2000
CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
TAGS = re.compile(r"<[^>]*>")


def can_open(role: str) -> bool:
    """Seuls un recruteur (pour ses candidatures) ou l'administrateur ouvrent une conversation. Un candidat : jamais."""
    return role in ("recruteur", "admin")


def candidate_can_reply(*, conv_statut: str, opened_by_role: str, recruiter_messages: int, candidature_statut: str) -> tuple[bool, str]:
    if opened_by_role not in ("recruteur", "admin"):
        return False, "Cette conversation n'a pas été ouverte par l'entreprise."
    if conv_statut != "ouverte":
        return False, "La conversation est clôturée : vous ne pouvez plus écrire."
    if recruiter_messages < 1:
        return False, "Vous pourrez répondre dès que le recruteur vous aura écrit."
    if candidature_statut == "rejeté":
        return False, "La candidature est clôturée : la conversation est en lecture seule."
    return True, ""


def sanitize(text: str) -> str:
    """Texte brut uniquement : balises HTML et caractères de contrôle retirés (l'interface affiche en plus le texte échappé)."""
    clean = CTRL.sub("", TAGS.sub("", text or "")).strip()
    if not clean:
        raise ValueError("Message vide")
    if len(clean) > MAX_LEN:
        raise ValueError(f"Message trop long ({MAX_LEN} caractères maximum)")
    return clean


def email_due(last_email_at: datetime | None, now: datetime, throttle_min: int = 15) -> bool:
    """Au plus un email toutes les `throttle_min` minutes par conversation et par destinataire (le compteur de l'interface, lui, est immédiat)."""
    return last_email_at is None or now - last_email_at >= timedelta(minutes=throttle_min)
