"""Bibliothèque de CV du candidat (fichiers et CV en ligne), versions, suppression, estimation du % de réussite."""
import os
import re

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..database import get_db
from ..deps import audit, require_role
from ..models import CV, Candidat, Offre, User
from ..services import cvbuilder, extraction, files, matching, nlp, pipeline, settings_store

router = APIRouter(tags=["cv"])
candidate_only = require_role("candidat")


def candidat_for(db: Session, user: User) -> Candidat:
    cand = db.query(Candidat).filter(Candidat.user_id == user.id).first()
    if not cand:
        cand = Candidat(user_id=user.id, nom=user.nom, email=user.email, consentement_at=None)
        db.add(cand)
        db.flush()
    return cand


def ser_cv(cv: CV, detail: bool = False) -> dict:
    data = cv.donnees_extraites or {}
    d = {"id": cv.id, "titre": cv.titre or cv.nom_fichier or f"CV {cv.id}", "source": cv.source or "upload", "fichier": cv.nom_fichier,
         "a_fichier": bool(cv.chemin_fichier), "date": cv.date_creation.isoformat(), "analyse": cv.statut_analyse, "erreur": cv.erreur,
         "nb_candidatures": len(cv.candidatures), "nb_competences": len(data.get("competences", [])), "annees": data.get("annees_experience")}
    if detail:
        d.update({"builder": cv.builder, "competences": data.get("competences", []), "donnees": data})
    return d


def library(db: Session, cand: Candidat) -> list[CV]:
    return db.query(CV).filter(CV.candidat_id == cand.id, CV.dans_bibliotheque.is_(True)).order_by(CV.date_creation.desc(), CV.id.desc()).all()


def own_cv(db: Session, cv_id: int, user: User) -> CV:
    cv = db.get(CV, cv_id)
    if not cv or cv.candidat.user_id != user.id:
        raise HTTPException(404, "CV introuvable")
    return cv


def create_cv_from_upload(db: Session, cand: Candidat, upload: UploadFile, titre: str = "", in_library: bool = True) -> CV:
    max_bytes = settings_store.get(db, "taille_max_cv_mo") * 1024 * 1024
    data = files.read_limited(upload, max_bytes)
    kind = extraction.sniff_type(data)
    if not kind:
        raise HTTPException(415, "Format non pris en charge : PDF ou DOCX uniquement")
    path = files.save_bytes(data, kind)
    try:
        text = extraction.extract_text(path, kind)
    except Exception as exc:
        files.remove(path)
        raise HTTPException(422, str(exc) if isinstance(exc, extraction.ExtractionError) else "Fichier illisible ou corrompu")
    name = os.path.basename(upload.filename or "cv")[:200]
    cv = CV(candidat_id=cand.id, chemin_fichier=path, nom_fichier=name, texte_brut=text, source="upload", dans_bibliotheque=in_library,
            titre=(titre or re.sub(r"\s+", " ", os.path.splitext(name)[0].replace("_", " ")).strip())[:150])
    db.add(cv)
    db.flush()
    return cv


@router.get("/me/cvs")
def my_cvs(user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    rows = [ser_cv(c) for c in library(db, candidat_for(db, user))]
    for i, r in enumerate(rows):
        r["par_defaut"] = i == 0           # le CV le plus récent est celui qui pré-remplit chaque candidature
    return rows


@router.post("/me/cvs", status_code=201)
def upload_cv(background: BackgroundTasks, fichier: UploadFile = File(...), titre: str = Form(""), user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    cv = create_cv_from_upload(db, candidat_for(db, user), fichier, titre)
    db.commit()
    background.add_task(pipeline.analyze_cv, cv.id)
    return ser_cv(cv)


@router.get("/me/cvs/{cv_id}")
def get_cv(cv_id: int, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    return ser_cv(own_cv(db, cv_id, user), detail=True)


class TitreIn(BaseModel):
    titre: str


@router.patch("/me/cvs/{cv_id}")
def rename_cv(cv_id: int, body: TitreIn, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    cv = own_cv(db, cv_id, user)
    cv.titre = body.titre.strip()[:150] or cv.titre
    db.commit()
    return ser_cv(cv)


@router.delete("/me/cvs/{cv_id}")
def delete_cv(cv_id: int, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    """Retire un CV de la bibliothèque. Si des candidatures l'utilisent, il reste attaché à celles-ci (le recruteur doit pouvoir le lire)."""
    cv = own_cv(db, cv_id, user)
    if cv.candidatures:
        cv.dans_bibliotheque = False
        db.commit()
        return {"supprime": False, "message": "CV retiré de votre bibliothèque. Il reste attaché aux candidatures déjà envoyées ; « Effacer mes données » le supprime définitivement."}
    files.remove(cv.chemin_fichier)
    db.delete(cv)
    db.commit()
    audit(db, user, "suppression_cv", "cv", cv_id)
    return {"supprime": True, "message": "CV supprimé définitivement."}


@router.get("/me/cvs/{cv_id}/fichier")
def my_cv_file(cv_id: int, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    cv = own_cv(db, cv_id, user)
    if not cv.chemin_fichier or not os.path.exists(cv.chemin_fichier):
        raise HTTPException(404, "Pas de fichier pour ce CV (CV créé en ligne : utilisez « Télécharger en PDF » dans l'éditeur)")
    return FileResponse(cv.chemin_fichier, filename=cv.nom_fichier)


# ---------- CV en ligne ----------
class BuilderIn(BaseModel):
    titre: str = "Mon CV"
    contenu: dict


def _fill(cv: CV, titre: str, contenu: dict):
    clean = cvbuilder.clean_content(contenu)
    cv.builder, cv.texte_brut = clean, cvbuilder.to_text(clean)
    cv.titre, cv.nom_fichier = titre.strip()[:150] or "Mon CV", ""
    cv.statut_analyse, cv.donnees_extraites, cv.erreur = "en_attente", {}, ""
    if len(cv.texte_brut) < 30:
        raise HTTPException(422, "Le CV est presque vide : remplissez au moins votre nom et une section.")


@router.post("/me/cvs/builder", status_code=201)
def create_builder_cv(body: BuilderIn, background: BackgroundTasks, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    cv = CV(candidat_id=candidat_for(db, user).id, source="builder", dans_bibliotheque=True)
    _fill(cv, body.titre, body.contenu)
    db.add(cv)
    db.commit()
    background.add_task(pipeline.analyze_cv, cv.id)
    return ser_cv(cv, detail=True)


@router.put("/me/cvs/{cv_id}/builder")
def update_builder_cv(cv_id: int, body: BuilderIn, background: BackgroundTasks, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    """Modifie le CV en place. S'il a déjà été envoyé à un recruteur, une NOUVELLE VERSION est créée : l'ancienne reste telle qu'envoyée."""
    cv = own_cv(db, cv_id, user)
    if cv.source != "builder":
        raise HTTPException(400, "Seuls les CV créés en ligne sont modifiables ici. Pour un fichier, déposez une nouvelle version.")
    new_version = bool(cv.candidatures)
    if new_version:
        cv = CV(candidat_id=cv.candidat_id, source="builder", dans_bibliotheque=True)
        db.add(cv)
    _fill(cv, body.titre, body.contenu)
    db.commit()
    background.add_task(pipeline.analyze_cv, cv.id)
    return {**ser_cv(cv, detail=True), "nouvelle_version": new_version}


@router.post("/me/cvs/{cv_id}/vers-editeur")
def import_into_editor(cv_id: int, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    """Prépare un brouillon de CV en ligne à partir d'un CV déposé (PDF/DOCX), SANS PERTE : tout le texte du fichier est repris, section par section,
    et la photo du CV est récupérée. Rien n'est enregistré ici, l'original reste intact."""
    cv = own_cv(db, cv_id, user)
    if cv.source == "builder":
        raise HTTPException(400, "Ce CV est déjà modifiable dans l'éditeur")
    text, has_file = cv.texte_brut or "", bool(cv.chemin_fichier and os.path.exists(cv.chemin_fichier))
    if has_file:    # on relit le fichier avec l'extracteur actuel (colonnes, tableaux, toutes les pages) : les anciens CV en profitent aussi
        kind = extraction.kind_from_path(cv.chemin_fichier)
        try:
            text = extraction.extract_text(cv.chemin_fichier, kind)
        except Exception:
            pass
        if not cv.photo_extraite:
            raw = extraction.extract_photo(cv.chemin_fichier, kind)
            if raw:
                cv.photo_extraite = "/media/avatars/" + files.save_bytes(raw, "jpg", "avatars").rsplit("/", 1)[-1]
                db.commit()
    profile = {"nom": user.nom, "titre": user.titre or "", "email": user.email, "telephone": user.telephone or "", "ville": user.ville or ""}
    photo = cv.photo_extraite or user.photo or ""
    draft = cvbuilder.import_from_text(text, profile, photo)
    n_lines = sum(1 for l in text.splitlines() if l.strip())
    notes = [f"{len(draft['sections'])} sections importées, {n_lines} lignes lues dans le fichier."]
    notes.append("Votre photo a été récupérée." if cv.photo_extraite else ("Aucune photo détectée dans le fichier : votre photo de profil est utilisée." if user.photo else "Aucune photo détectée : ajoutez-en une dans l'onglet Contenu."))
    return {"contenu": draft, "titre": f"{cv.titre or 'Mon CV'} (éditeur)",
            "avertissement": " ".join(notes) + " Relisez chaque section : la mise en page d'origine n'est pas reproduite, c'est le modèle choisi qui s'applique."}


# ---------- estimation avant de postuler ----------
@router.get("/offres/{offre_id}/compatibilite")
def compatibility(offre_id: int, cv_id: int | None = None, user: User = Depends(candidate_only), db: Session = Depends(get_db)):
    cfg = settings_store.all_settings(db)
    if not cfg["afficher_score_candidat"]:
        raise HTTPException(403, "L'estimation de compatibilité est désactivée sur cette plateforme")
    offre = db.get(Offre, offre_id)
    if not offre or offre.statut != "publiée":
        raise HTTPException(404, "Offre introuvable")
    cand = candidat_for(db, user)
    cv = own_cv(db, cv_id, user) if cv_id else next(iter(library(db, cand)), None)
    if not cv:
        return {"cv": None, "statut_analyse": "aucun_cv", "score": None}
    if cv.statut_analyse != "terminee":
        return {"cv": ser_cv(cv), "statut_analyse": cv.statut_analyse, "score": None}
    r = matching.compute(cv.donnees_extraites, offre, settings_store.weights(db))
    miss = r["competences_manquantes"]
    advice = (f"Si vous maîtrisez {', '.join(miss[:4])}, ajoutez-les à votre CV : elles sont demandées pour ce poste." if miss
              else "Votre CV couvre toutes les compétences obligatoires de cette offre.")
    return {"cv": ser_cv(cv), "statut_analyse": "terminee", "score": r["score"], "composantes": r["composantes"], "presentes": r["competences_presentes"],
            "manquantes": miss, "optionnelles_manquantes": r["optionnelles_manquantes"], "conseil": advice,
            "avertissement": "Estimation automatique : elle aide à choisir, elle ne décide pas de l'issue de votre candidature."}
