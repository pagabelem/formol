from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, current_user, rate_limit
from ..models import Candidat, User
from ..services import files
from .auth import send_reset

router = APIRouter(prefix="/me", tags=["profil"])


class ProfilIn(BaseModel):
    nom: str = Field(default="", max_length=120)
    telephone: str = Field(default="", max_length=40)
    titre: str = Field(default="", max_length=120)
    ville: str = Field(default="", max_length=120)
    bio: str = Field(default="", max_length=1200)
    notif_email: bool = True
    alertes_offres: bool = True


def ser(u: User) -> dict:
    return {"id": u.id, "email": u.email, "role": u.role, "nom": u.nom or "", "telephone": u.telephone or "", "titre": u.titre or "", "ville": u.ville or "",
            "bio": u.bio or "", "photo": u.photo, "notif_email": u.notif_email is not False, "alertes_offres": u.alertes_offres is not False, "email_verifie": u.email_verifie is not False,
            "date_creation": u.date_creation.isoformat(), "derniere_connexion": u.derniere_connexion.isoformat() if u.derniere_connexion else None}


@router.get("/profil")
def get_profile(user: User = Depends(current_user)):
    return ser(user)


@router.put("/profil")
def update_profile(body: ProfilIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    for k, v in body.model_dump().items():
        setattr(user, k, v.strip() if isinstance(v, str) else v)
    cand = db.query(Candidat).filter(Candidat.user_id == user.id).first()
    if cand:
        cand.nom = user.nom
    db.commit()
    return ser(user)


@router.post("/photo")
def upload_photo(fichier: UploadFile = File(...), user: User = Depends(current_user), db: Session = Depends(get_db)):
    data = files.read_limited(fichier, settings.MAX_PHOTO_BYTES)
    ext = files.sniff_image(data)
    if not ext:
        raise HTTPException(415, "Image JPG, PNG ou WebP uniquement (2 Mo maximum)")
    old = user.photo
    path = files.save_bytes(data, ext, "avatars")
    user.photo = "/media/avatars/" + path.rsplit("/", 1)[-1]
    db.commit()
    if old:
        files.remove(f"{settings.UPLOAD_DIR}/avatars/{old.rsplit('/', 1)[-1]}")
    return ser(user)


@router.delete("/photo")
def delete_photo(user: User = Depends(current_user), db: Session = Depends(get_db)):
    if user.photo:
        files.remove(f"{settings.UPLOAD_DIR}/avatars/{user.photo.rsplit('/', 1)[-1]}")
        user.photo = None
        db.commit()
    return ser(user)


@router.post("/mot-de-passe/lien")
def password_link(request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    """Envoie à l'adresse du compte un lien de modification du mot de passe (aucun mot de passe n'est saisi ici)."""
    rate_limit(request, "pwlink", 4)
    send_reset(db, user)
    audit(db, user, "demande_changement_mot_de_passe", "user", user.id)
    return {"message": f"Un lien de modification vient d'être envoyé à {user.email}."}
