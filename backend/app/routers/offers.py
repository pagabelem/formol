import threading

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import taxonomy
from ..database import get_db
from ..deps import audit, current_user, require_role
from ..config import settings
from ..models import Candidature, Competence, Offre, OffreCompetence, User
from ..services import alerts, files

router = APIRouter(tags=["offres"])
STATUTS_OFFRE = ("brouillon", "publiée", "clôturée")


class SkillIn(BaseModel):
    nom: str = Field(min_length=1, max_length=120)
    obligatoire: bool = True


class OffreIn(BaseModel):
    titre: str = Field(min_length=3, max_length=200)
    description: str = ""
    localisation: str = ""
    type_contrat: str = "CDI"
    niveau: str = "confirmé"
    experience_min_annees: int = Field(default=0, ge=0, le=40)
    competences: list[SkillIn] = []


def ensure_competence(db: Session, raw: str) -> Competence:
    name = taxonomy.canonical(raw) or raw.strip()
    comp = db.query(Competence).filter(Competence.nom_normalise == name).first()
    if not comp:
        comp = Competence(nom_normalise=name, categorie=taxonomy.category_of(name), alias=taxonomy.SKILLS.get(name, {}).get("alias", []))
        db.add(comp)
        db.flush()
    return comp


def set_skills(db: Session, offre: Offre, skills: list[SkillIn]):
    offre.competences.clear()
    db.flush()
    seen = set()
    for s in skills:
        comp = ensure_competence(db, s.nom)
        if comp.id not in seen:
            seen.add(comp.id)
            offre.competences.append(OffreCompetence(competence_id=comp.id, obligatoire=s.obligatoire))


def ser(o: Offre, counts: dict | None = None) -> dict:
    d = {"id": o.id, "titre": o.titre, "description": o.description, "localisation": o.localisation, "type_contrat": o.type_contrat,
         "niveau": o.niveau, "image": o.image, "experience_min_annees": o.experience_min_annees, "statut": o.statut, "date_creation": o.date_creation.isoformat(),
         "competences": [{"nom": oc.competence.nom_normalise, "categorie": oc.competence.categorie, "obligatoire": oc.obligatoire} for oc in o.competences]}
    if counts is not None:
        d["nb_candidatures"] = counts.get(o.id, 0)
    return d


def own_offer(db: Session, offre_id: int, user: User) -> Offre:
    o = db.get(Offre, offre_id)
    if not o:
        raise HTTPException(404, "Offre introuvable")
    if user.role != "admin" and o.recruteur_id != user.id:
        raise HTTPException(403, "Cette offre appartient à un autre recruteur")
    return o


# ---- espace candidat (public) ----
@router.get("/public/offres")
def public_offers(db: Session = Depends(get_db)):
    rows = db.query(Offre).filter(Offre.statut == "publiée").order_by(Offre.date_creation.desc()).all()
    return [ser(o) for o in rows]


@router.get("/public/offres/{offre_id}")
def public_offer(offre_id: int, db: Session = Depends(get_db)):
    o = db.get(Offre, offre_id)
    if not o or o.statut == "brouillon":
        raise HTTPException(404, "Offre introuvable")
    return ser(o)


@router.get("/competences")
def list_competences():
    return [{"nom": n, "categorie": v["categorie"]} for n, v in taxonomy.SKILLS.items()]


# ---- espace recruteur ----
@router.get("/offres")
def my_offers(user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    q = db.query(Offre)
    if user.role == "recruteur":
        q = q.filter(Offre.recruteur_id == user.id)
    offres = q.order_by(Offre.date_creation.desc()).all()
    counts = dict(db.query(Candidature.offre_id, func.count(Candidature.id)).group_by(Candidature.offre_id).all())
    return [ser(o, counts) for o in offres]


@router.post("/offres", status_code=201)
def create_offer(body: OffreIn, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = Offre(recruteur_id=user.id, **body.model_dump(exclude={"competences"}))
    db.add(o)
    db.flush()
    set_skills(db, o, body.competences)
    db.commit()
    return ser(o)


@router.get("/offres/{offre_id}")
def get_offer(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    return ser(own_offer(db, offre_id, user))


@router.put("/offres/{offre_id}")
def update_offer(offre_id: int, body: OffreIn, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = own_offer(db, offre_id, user)
    for k, v in body.model_dump(exclude={"competences"}).items():
        setattr(o, k, v)
    set_skills(db, o, body.competences)
    db.commit()
    # Les scores dépendent de l'offre : on les recalcule (voir applications.recompute)
    from .applications import recompute_offer
    recompute_offer(db, o)
    return ser(o)


@router.post("/offres/{offre_id}/publier")
def publish(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = own_offer(db, offre_id, user)
    if not o.competences:
        raise HTTPException(422, "Ajoutez au moins une compétence avant de publier")
    first_publication = o.statut != "publiée"
    o.statut = "publiée"
    db.commit()
    if first_publication:       # alertes aux candidats concernés, sans bloquer la réponse
        threading.Thread(target=alerts.notify_offer_published, args=(o.id,), daemon=True).start()
    return ser(o)


@router.post("/offres/{offre_id}/cloturer")
def close(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = own_offer(db, offre_id, user)
    o.statut = "clôturée"
    db.commit()
    return ser(o)


@router.delete("/offres/{offre_id}", status_code=204)
def delete_offer(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = own_offer(db, offre_id, user)
    db.delete(o)
    db.commit()
    audit(db, user, "suppression_offre", "offre", offre_id)


@router.post("/offres/{offre_id}/image")
def upload_cover(offre_id: int, fichier: UploadFile = File(...), user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    """Image d'en-tête de la carte d'offre (JPG, PNG ou WebP, 3 Mo). Sans image, une couverture illustrée est générée automatiquement."""
    o = own_offer(db, offre_id, user)
    data = files.read_limited(fichier, 3 * 1024 * 1024)
    ext = files.sniff_image(data)
    if not ext:
        raise HTTPException(415, "Image JPG, PNG ou WebP uniquement (3 Mo maximum)")
    old = o.image
    o.image = "/media/covers/" + files.save_bytes(data, ext, "covers").rsplit("/", 1)[-1]
    db.commit()
    if old:
        files.remove(f"{settings.UPLOAD_DIR}/covers/{old.rsplit('/', 1)[-1]}")
    return ser(o)


@router.delete("/offres/{offre_id}/image")
def delete_cover(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    o = own_offer(db, offre_id, user)
    if o.image:
        files.remove(f"{settings.UPLOAD_DIR}/covers/{o.image.rsplit('/', 1)[-1]}")
        o.image = None
        db.commit()
    return ser(o)
