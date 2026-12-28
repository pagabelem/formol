import secrets
from datetime import datetime, timedelta

import httpx
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, require_role
from ..models import CV, AuditLog, Candidat, Candidature, EmailLog, Offre, User
from ..security import hash_password
from ..services import email_templates, emailer, llm, matching, settings_store
from .applications import erase_candidate, recompute_offer
from .auth import send_activation, send_reset

router = APIRouter(prefix="/admin", tags=["admin"])
admin_only = require_role("admin")
ROLES = ("candidat", "recruteur", "admin")


def ser(u: User, db: Session | None = None) -> dict:
    d = {"id": u.id, "email": u.email, "nom": u.nom, "role": u.role, "actif": u.actif, "email_verifie": u.email_verifie is not False,
         "telephone": u.telephone or "", "titre": u.titre or "", "ville": u.ville or "", "photo": u.photo,
         "date_creation": u.date_creation.isoformat(), "derniere_connexion": u.derniere_connexion.isoformat() if u.derniere_connexion else None}
    if db is not None:
        d["nb_offres"] = db.query(func.count(Offre.id)).filter(Offre.recruteur_id == u.id).scalar() if u.role != "candidat" else 0
    return d


def get_user(db: Session, user_id: int) -> User:
    u = db.get(User, user_id)
    if not u:
        raise HTTPException(404, "Utilisateur introuvable")
    return u


def other_admins(db: Session, user: User) -> int:
    return db.query(func.count(User.id)).filter(User.role == "admin", User.actif.is_(True), User.id != user.id).scalar()


# ---------- utilisateurs ----------
@router.get("/utilisateurs")
def users(q: str | None = None, role: str | None = None, statut: str | None = None, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    query = db.query(User)
    if role:
        query = query.filter(User.role == role)
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(func.lower(User.email).like(like) | func.lower(User.nom).like(like))
    rows = query.order_by(User.id).all()
    if statut == "inactifs":
        rows = [u for u in rows if not u.actif]
    elif statut == "non_verifies":
        rows = [u for u in rows if u.email_verifie is False]
    return [ser(u, db) for u in rows]


class CreateUserIn(BaseModel):
    email: EmailStr
    nom: str = ""
    role: str = "recruteur"
    password: str | None = Field(default=None, min_length=8, max_length=72)


@router.post("/utilisateurs", status_code=201)
def create_user(body: CreateUserIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Crée un compte (tout rôle). Sans mot de passe : une invitation par email permet à la personne de le choisir."""
    if body.role not in ROLES:
        raise HTTPException(422, "Rôle invalide")
    if db.query(User).filter(User.email == body.email.lower()).first():
        raise HTTPException(409, "Email déjà utilisé")
    u = User(email=body.email.lower(), nom=body.nom, role=body.role, email_verifie=True, notif_email=True,
             mot_de_passe_hash=hash_password(body.password or secrets.token_urlsafe(24)))
    db.add(u)
    db.flush()
    if body.role == "candidat":
        db.add(Candidat(user_id=u.id, nom=u.nom, email=u.email, consentement_at=None))
    db.commit()
    if not body.password:
        send_reset(db, u, invitation=True)
    audit(db, admin, "creation_compte", "user", u.id, body.role)
    return ser(u, db)


class UpdateUserIn(BaseModel):
    nom: str | None = None
    email: EmailStr | None = None
    role: str | None = None
    telephone: str | None = None
    titre: str | None = None
    ville: str | None = None
    actif: bool | None = None
    email_verifie: bool | None = None


@router.put("/utilisateurs/{user_id}")
def update_user(user_id: int, body: UpdateUserIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = get_user(db, user_id)
    data = body.model_dump(exclude_none=True)
    if u.id == admin.id and (data.get("role", u.role) != "admin" or data.get("actif") is False):
        raise HTTPException(409, "Vous ne pouvez pas retirer vos propres droits ni désactiver votre propre compte")
    if u.role == "admin" and (data.get("role", "admin") != "admin" or data.get("actif") is False) and other_admins(db, u) == 0:
        raise HTTPException(409, "Il doit toujours rester au moins un administrateur actif")
    if "role" in data and data["role"] not in ROLES:
        raise HTTPException(422, "Rôle invalide")
    if "email" in data:
        data["email"] = data["email"].lower()
        if data["email"] != u.email and db.query(User).filter(User.email == data["email"]).first():
            raise HTTPException(409, "Email déjà utilisé")
    for k, v in data.items():
        setattr(u, k, v)
    cand = db.query(Candidat).filter(Candidat.user_id == u.id).first()
    if cand:
        cand.nom, cand.email = u.nom, u.email
    db.commit()
    audit(db, admin, "modification_compte", "user", u.id, ",".join(sorted(data)))
    return ser(u, db)


class ActifIn(BaseModel):
    actif: bool


@router.patch("/utilisateurs/{user_id}/actif")
def toggle(user_id: int, body: ActifIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = get_user(db, user_id)
    if u.id == admin.id:
        raise HTTPException(409, "Vous ne pouvez pas désactiver votre propre compte")
    if u.role == "admin" and not body.actif and other_admins(db, u) == 0:
        raise HTTPException(409, "Il doit toujours rester au moins un administrateur actif")
    u.actif = body.actif
    db.commit()
    audit(db, admin, "activation_compte" if body.actif else "desactivation_compte", "user", u.id)
    return ser(u, db)


@router.post("/utilisateurs/{user_id}/verifier-email")
def force_verify(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = get_user(db, user_id)
    u.email_verifie = True
    db.commit()
    audit(db, admin, "verification_email_forcee", "user", u.id)
    return ser(u, db)


@router.post("/utilisateurs/{user_id}/renvoyer-activation")
def resend(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    send_activation(db, get_user(db, user_id))
    return {"message": "Email d'activation renvoyé."}


@router.post("/utilisateurs/{user_id}/lien-mot-de-passe")
def password_link(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """L'administrateur ne voit ni ne définit jamais le mot de passe : il envoie un lien à l'utilisateur."""
    u = get_user(db, user_id)
    send_reset(db, u)
    audit(db, admin, "envoi_lien_mot_de_passe", "user", u.id)
    return {"message": f"Lien envoyé à {u.email}."}


@router.delete("/utilisateurs/{user_id}")
def delete_user(user_id: int, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    u = get_user(db, user_id)
    if u.id == admin.id:
        raise HTTPException(409, "Vous ne pouvez pas supprimer votre propre compte")
    if u.role == "admin" and other_admins(db, u) == 0:
        raise HTTPException(409, "Il doit toujours rester au moins un administrateur actif")
    if u.role != "candidat" and db.query(func.count(Offre.id)).filter(Offre.recruteur_id == u.id).scalar():
        raise HTTPException(409, "Ce compte possède des offres : transférez-les à un autre recruteur (onglet Offres) ou désactivez le compte.")
    if u.role != "candidat":
        from ..models_v3 import Entretien
        from ..services import v3
        if v3.ready() and db.query(Entretien.id).filter((Entretien.recruteur_id == u.id) | (Entretien.second_recruteur_id == u.id)).first():
            raise HTTPException(409, "Ce compte est lié à des entretiens (historique conservé) : désactivez-le plutôt que de le supprimer.")
        from ..models_v3 import Conversation, Message
        if v3.ready() and (db.query(Conversation.id).filter(Conversation.ouverte_par == u.id).first()
                           or db.query(Message.id).filter(Message.auteur_id == u.id).first()):
            raise HTTPException(409, "Ce compte a des conversations (historique conservé) : désactivez-le plutôt que de le supprimer.")
    for cand in db.query(Candidat).filter(Candidat.user_id == u.id).all():
        erase_candidate(db, cand)
    db.flush()                      # les fiches candidat doivent être supprimées AVANT le compte (clé étrangère)
    db.delete(u)
    db.commit()
    audit(db, admin, "suppression_compte", "user", user_id)
    return {"ok": True}


# ---------- offres ----------
@router.get("/offres")
def all_offers(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    counts = dict(db.query(Candidature.offre_id, func.count(Candidature.id)).group_by(Candidature.offre_id).all())
    return [{"id": o.id, "titre": o.titre, "statut": o.statut, "recruteur_id": o.recruteur_id, "recruteur": o.recruteur.email if o.recruteur else "",
             "nb_candidatures": counts.get(o.id, 0), "date_creation": o.date_creation.isoformat()} for o in db.query(Offre).order_by(Offre.id.desc()).all()]


class TransferIn(BaseModel):
    recruteur_id: int


@router.post("/offres/{offre_id}/transferer")
def transfer(offre_id: int, body: TransferIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    o, target = db.get(Offre, offre_id), db.get(User, body.recruteur_id)
    if not o or not target or target.role not in ("recruteur", "admin") or not target.actif:
        raise HTTPException(404, "Offre ou recruteur introuvable (ou compte inactif)")
    o.recruteur_id = target.id
    db.commit()
    audit(db, admin, "transfert_offre", "offre", o.id, target.email)
    return {"ok": True}


# ---------- paramètres ----------
@router.get("/parametres")
def get_settings(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    return settings_store.all_settings(db)


@router.put("/parametres")
def put_settings(body: dict, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    before = settings_store.weights(db)
    try:
        result = settings_store.save(db, body)
    except (ValueError, TypeError, AttributeError) as exc:
        raise HTTPException(422, f"Valeur invalide : {exc}")
    audit(db, admin, "modification_parametres", "parametres", None, ",".join(sorted(body))[:200])
    if settings_store.weights(db) != before:       # nouveaux poids : tous les scores sont recalculés (rapide, embeddings déjà calculés non nécessaires)
        for o in db.query(Offre).all():
            recompute_offer(db, o)
    return result


# ---------- emails ----------
@router.get("/emails")
def emails(limit: int = 60, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    return [{"id": e.id, "destinataire": e.destinataire, "sujet": e.sujet, "type": e.type, "statut": e.statut, "erreur": e.erreur, "date": e.date.isoformat()}
            for e in db.query(EmailLog).order_by(EmailLog.id.desc()).limit(min(limit, 300)).all()]


class TestMailIn(BaseModel):
    to: EmailStr


@router.post("/emails/test")
def test_email(body: TestMailIn, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    brand = settings_store.get(db, "nom_site")
    subject, html, text = email_templates.status_mail("entretien", "Camille Test", "Poste de démonstration", brand, "Ceci est un email de test envoyé depuis l'administration.", settings_store.get(db, "signature_email"))
    emailer.send_sync(body.to, "[Test] " + subject, html, text, "test")
    last = db.query(EmailLog).filter(EmailLog.destinataire == body.to).order_by(EmailLog.id.desc()).first()
    return {"statut": last.statut if last else "inconnu", "erreur": last.erreur if last else ""}


@router.get("/mailer")
def mailer_status(_: User = Depends(admin_only)):
    if not settings.MAILER_URL:
        return {"configure": False, "message": "MAILER_URL vide : les emails sont simulés (visibles dans les logs du backend)."}
    try:
        r = httpx.get(f"{settings.MAILER_URL}/verify", timeout=15)
        return {"configure": True, "ok": r.status_code == 200, "message": "Connexion Gmail SMTP vérifiée." if r.status_code == 200 else r.json().get("error", "échec")}
    except Exception as exc:
        return {"configure": True, "ok": False, "message": f"Service mailer injoignable : {exc}"}


# ---------- journal, conformité, aperçu ----------
@router.get("/journal")
def journal(limit: int = 100, action: str | None = None, _: User = Depends(admin_only), db: Session = Depends(get_db)):
    q = db.query(AuditLog)
    if action:
        q = q.filter(AuditLog.action == action)
    return [{"id": l.id, "user_id": l.user_id, "action": l.action, "objet": l.objet, "objet_id": l.objet_id, "detail": l.detail, "date": l.date.isoformat()}
            for l in q.order_by(AuditLog.id.desc()).limit(min(limit, 500)).all()]


@router.post("/purge")
def purge(jours: int | None = None, admin: User = Depends(admin_only), db: Session = Depends(get_db)):
    """Supprime les candidats (sans compte actif) dont tous les CV dépassent la durée de conservation."""
    cutoff = datetime.utcnow() - timedelta(days=jours if jours is not None else settings_store.get(db, "retention_jours"))
    n = 0
    for cand in db.query(Candidat).all():
        if cand.cvs and all(cv.date_creation < cutoff for cv in cand.cvs):
            erase_candidate(db, cand)
            n += 1
    db.commit()
    orphans = _purge_orphan_images(db)
    audit(db, admin, "purge_retention", "candidat", None, f"{n} candidat(s) supprimé(s), {orphans} image(s) orpheline(s)")
    return {"supprimes": n, "images_orphelines": orphans}


def _purge_orphan_images(db: Session) -> int:
    """Supprime les photos et couvertures que plus rien ne référence (brouillons d'import non enregistrés, anciennes versions)."""
    import os
    import time
    used_avatars, used_covers = set(), set()
    base = lambda p: p.rsplit("/", 1)[-1]
    for (p,) in db.query(User.photo).filter(User.photo.isnot(None)):
        used_avatars.add(base(p))
    for cv in db.query(CV).all():
        for p in (cv.photo_extraite, (cv.builder or {}).get("header", {}).get("photo")):
            if p:
                used_avatars.add(base(p))
    for (p,) in db.query(Offre.image).filter(Offre.image.isnot(None)):
        used_covers.add(base(p))
    removed = 0
    for folder, used in (("avatars", used_avatars), ("covers", used_covers)):
        root = os.path.join(settings.UPLOAD_DIR, folder)
        for name in os.listdir(root) if os.path.isdir(root) else []:
            path = os.path.join(root, name)
            if name not in used and time.time() - os.path.getmtime(path) > 86400:     # délai d'un jour : ne touche pas aux imports en cours
                os.remove(path)
                removed += 1
    return removed


@router.get("/apercu")
def overview(_: User = Depends(admin_only), db: Session = Depends(get_db)):
    by_role = dict(db.query(User.role, func.count(User.id)).group_by(User.role).all())
    by_offer = dict(db.query(Offre.statut, func.count(Offre.id)).group_by(Offre.statut).all())
    since = datetime.utcnow() - timedelta(days=7)
    mails = dict(db.query(EmailLog.statut, func.count(EmailLog.id)).filter(EmailLog.date > since).group_by(EmailLog.statut).all())
    return {"utilisateurs": by_role, "inactifs": db.query(func.count(User.id)).filter(User.actif.is_(False)).scalar(),
            "non_verifies": db.query(func.count(User.id)).filter(User.email_verifie.is_(False)).scalar(), "offres": by_offer,
            "candidatures": db.query(func.count(Candidature.id)).scalar(), "cvs": db.query(func.count(CV.id)).scalar(), "emails_7j": mails,
            "embeddings": matching.backend(), "llm": settings.LLM_PROVIDER if llm.enabled() else "désactivé (règles + NER)"}
