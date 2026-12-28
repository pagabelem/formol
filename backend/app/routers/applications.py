import os
from collections import Counter
from datetime import datetime, timedelta

from fastapi import APIRouter, BackgroundTasks, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..config import settings
from ..database import get_db
from ..deps import audit, require_role
from ..models import CV, Candidat, Candidature, Offre, User
from ..services import email_templates, emailer, files, interview_guard, matching, notifier, pipeline, settings_store
from .cvs import candidat_for, create_cv_from_upload, library, own_cv
from .offers import own_offer, ser as ser_offre

router = APIRouter(tags=["candidatures"])
STATUTS = settings_store.STATUTS


def blind_data(data: dict) -> dict:
    d = dict(data or {})
    d.update({"nom": "Jean Dupont", "email": "x@y.z", "telephone": "", "liens": []})
    return d


def row(c: Candidature, w=None) -> dict:
    cv, ex = c.cv, c.explication or {}
    score = c.score
    if w and ex.get("composantes"):
        score = matching.score_from(ex["composantes"], w)
    data = cv.donnees_extraites or {}
    return {"id": c.id, "numero": f"{c.id:04d}", "candidat": cv.candidat.nom or "Sans nom", "score": score, "statut": c.statut,
            "competences": [s["nom"] for s in data.get("competences", [])], "annees": data.get("annees_experience"),
            "analyse": cv.statut_analyse, "date": c.date_candidature.isoformat(), "manquantes": ex.get("competences_manquantes", []),
            "composantes": ex.get("composantes"), "alertes": bool(data.get("alertes")), "lettre": bool(c.lettre_chemin), "message": bool(c.message)}


def recompute_offer(db: Session, offre: Offre):
    w = settings_store.weights(db)
    for c in offre.candidatures:
        if c.cv.donnees_extraites:
            matching.apply_to_application(c, offre, c.cv.donnees_extraites, w)
    db.commit()


def own_application(db: Session, app_id: int, user: User) -> Candidature:
    c = db.get(Candidature, app_id)
    if not c:
        raise HTTPException(404, "Candidature introuvable")
    own_offer(db, c.offre_id, user)
    return c


# ================= espace candidat =================
@router.post("/candidatures", status_code=201)
def apply(background: BackgroundTasks, offre_id: int = Form(...), consentement: bool = Form(...), cv_id: int | None = Form(None),
          enregistrer_cv: bool = Form(True), message: str = Form(""), fichier: UploadFile | None = File(None), lettre: UploadFile | None = File(None),
          user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    offre = db.get(Offre, offre_id)
    if not offre or offre.statut != "publiée":
        raise HTTPException(409, "Cette offre n'accepte plus de candidatures")
    if not consentement:
        raise HTTPException(422, "Le consentement au traitement du CV est obligatoire")
    cand = candidat_for(db, user)
    if fichier is not None and fichier.filename:                    # nouveau CV déposé à l'instant (enregistré dans la bibliothèque par défaut)
        cv = create_cv_from_upload(db, cand, fichier, in_library=enregistrer_cv)
    elif cv_id:
        cv = own_cv(db, cv_id, user)
    else:                                                           # par défaut : le CV le plus récent de la bibliothèque
        cv = next(iter(library(db, cand)), None)
        if not cv:
            raise HTTPException(422, "Ajoutez un CV (fichier PDF/DOCX ou CV créé en ligne) pour postuler")
    if db.query(Candidature).join(CV).filter(CV.candidat_id == cand.id, Candidature.offre_id == offre_id).first():
        raise HTTPException(409, "Vous avez déjà postulé à cette offre")
    c = Candidature(offre_id=offre_id, cv_id=cv.id, message=message.strip()[:2000] or None,
                    historique=[{"statut": "nouveau", "date": datetime.utcnow().isoformat(), "par": "candidat"}])
    if lettre is not None and lettre.filename:
        data = files.read_limited(lettre, 3 * 1024 * 1024)
        if data[:5] != b"%PDF-":
            raise HTTPException(415, "La lettre de motivation doit être un PDF")
        c.lettre_chemin, c.lettre_nom = files.save_bytes(data, "pdf", "lettres"), os.path.basename(lettre.filename)[:200]
    cand.consentement_at = datetime.utcnow()
    db.add(c)
    db.flush()
    if cv.statut_analyse == "terminee" and cv.donnees_extraites:   # CV déjà analysé : score immédiat
        matching.apply_to_application(c, offre, cv.donnees_extraites, settings_store.weights(db))
    else:
        background.add_task(pipeline.analyze_cv, cv.id)
    db.commit()
    cfg = settings_store.all_settings(db)
    rec = offre.recruteur
    if cfg["notif_recruteur_candidature"] and rec and rec.actif and rec.notif_email is not False:
        subject, html, text = email_templates.new_application(cfg["nom_site"], rec.nom, offre.titre, f"{c.id:04d}", c.score, bool(c.lettre_chemin), bool(c.message),
                                                              f"{settings.FRONTEND_URL}/recruteur/candidatures/{c.id}", cfg["signature_email"])
        emailer.send_async(rec.email, subject, html, text, "nouvelle_candidature")
    if rec:       # notification interne : le compteur s'incrémente tant que le recruteur n'a pas consulté
        notifier.notify(rec.id, "nouvelle_candidature", "Nouvelle(s) candidature(s)", offre.titre, f"/recruteur/offres/{offre.id}", cle=f"offre:{offre.id}:candidatures")
    if cfg["confirmation_candidature"] and user.notif_email is not False:
        subject, html, text = email_templates.status_mail("nouveau", user.nom, offre.titre, cfg["nom_site"], signature=cfg["signature_email"])
        emailer.send_async(user.email, subject, html, text, "candidature_recue")
    return {"id": c.id, "message": "Candidature envoyée"}


@router.get("/me/candidatures")
def my_applications(user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    rows = db.query(Candidature).join(CV).join(Candidat).filter(Candidat.user_id == user.id).order_by(Candidature.date_candidature.desc()).all()
    return [{"id": c.id, "offre": c.offre.titre, "offre_id": c.offre_id, "statut": c.statut, "analyse": c.cv.statut_analyse,
             "date": c.date_candidature.isoformat(), "cv": c.cv.titre or c.cv.nom_fichier, "lettre": c.lettre_nom,
             "historique": [{"statut": h["statut"], "date": h["date"]} for h in (c.historique or [])]} for c in rows]


@router.get("/me/export")
def export_my_data(user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    """RGPD art. 15/20 : export de toutes les données détenues sur le candidat."""
    cand = db.query(Candidat).filter(Candidat.user_id == user.id).first()
    audit(db, user, "export_donnees", "candidat", cand.id if cand else None)
    return {"compte": {"email": user.email, "nom": user.nom, "telephone": user.telephone, "titre": user.titre, "ville": user.ville, "bio": user.bio},
            "consentement": cand.consentement_at.isoformat() if cand and cand.consentement_at else None,
            "cvs": [{"titre": cv.titre, "source": cv.source, "fichier": cv.nom_fichier, "texte": cv.texte_brut, "contenu_en_ligne": cv.builder, "donnees_extraites": cv.donnees_extraites,
                     "candidatures": [{"offre": c.offre.titre, "statut": c.statut, "message": c.message, "date": c.date_candidature.isoformat()} for c in cv.candidatures]}
                    for cv in (cand.cvs if cand else [])]}


def erase_candidate(db: Session, cand: Candidat):
    owner = db.get(User, cand.user_id) if cand.user_id else None
    for cv in cand.cvs:
        files.remove(cv.chemin_fichier)
        for photo in {cv.photo_extraite, (cv.builder or {}).get("header", {}).get("photo")} - {None, "", owner.photo if owner else None}:
            files.remove(f"{settings.UPLOAD_DIR}/avatars/{photo.rsplit('/', 1)[-1]}")
        for c in cv.candidatures:
            files.remove(c.lettre_chemin)
    db.delete(cand)


@router.delete("/me/donnees")
def erase_my_data(supprimer_compte: bool = False, user: User = Depends(require_role("candidat")), db: Session = Depends(get_db)):
    """RGPD art. 17 : effacement des CV, lettres, analyses et candidatures (et du compte si demandé)."""
    cand = db.query(Candidat).filter(Candidat.user_id == user.id).first()
    if cand:
        erase_candidate(db, cand)
    audit(db, user, "effacement_donnees", "candidat", cand.id if cand else None, "par le candidat")
    if supprimer_compte:
        if user.photo:
            files.remove(f"{os.getenv('UPLOAD_DIR', './uploads')}/avatars/{user.photo.rsplit('/', 1)[-1]}")
        db.delete(user)
    db.commit()
    return {"ok": True}


# ================= espace recruteur =================
@router.get("/offres/{offre_id}/candidatures")
def list_applications(offre_id: int, statut: str | None = None, min_score: float | None = None, competence: str | None = None,
                      q: str | None = None, tri: str = "score", ordre: str = "desc",
                      w_sem: float | None = None, w_sk: float | None = None, w_exp: float | None = None,
                      user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    own_offer(db, offre_id, user)
    w = (w_sem, w_sk, w_exp) if None not in (w_sem, w_sk, w_exp) else None
    rows = [row(c, w) for c in db.query(Candidature).filter(Candidature.offre_id == offre_id).all()]
    if statut:
        rows = [r for r in rows if r["statut"] == statut]
    if min_score is not None:
        rows = [r for r in rows if r["score"] is not None and r["score"] >= min_score]
    for sk in [s.strip() for s in (competence or "").split(",") if s.strip()]:
        rows = [r for r in rows if sk in r["competences"]]
    if q:
        rows = [r for r in rows if q.lower() in r["candidat"].lower()]
    key = {"score": lambda r: r["score"] if r["score"] is not None else -1, "date": lambda r: r["date"], "annees": lambda r: r["annees"] or 0}.get(tri, lambda r: r["date"])
    rows.sort(key=key, reverse=(ordre != "asc"))
    return rows


@router.get("/candidatures/{app_id}")
def application_detail(app_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    c = own_application(db, app_id, user)
    audit(db, user, "consultation_candidat", "candidature", c.id)      # journal d'accès aux données personnelles
    cv = c.cv
    return {**row(c), "email": cv.candidat.email, "donnees": cv.donnees_extraites, "explication": c.explication, "historique": c.historique,
            "texte_brut": cv.texte_brut, "methode": cv.methode, "erreur": cv.erreur, "fichier": cv.nom_fichier, "a_fichier": bool(cv.chemin_fichier),
            "cv_source": cv.source or "upload", "cv_builder": cv.builder, "message_candidat": c.message, "lettre_nom": c.lettre_nom,
            "peut_notifier": bool(cv.candidat.user_id), "offre": ser_offre(c.offre)}


@router.get("/candidatures/{app_id}/fichier")
def download_cv(app_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    c = own_application(db, app_id, user)
    if not c.cv.chemin_fichier or not os.path.exists(c.cv.chemin_fichier):
        raise HTTPException(404, "Pas de fichier : ce CV a été créé en ligne (voir la mise en page sur la fiche)")
    audit(db, user, "telechargement_cv", "candidature", c.id)
    return FileResponse(c.cv.chemin_fichier, filename=c.cv.nom_fichier)


@router.get("/candidatures/{app_id}/lettre")
def download_letter(app_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    c = own_application(db, app_id, user)
    if not c.lettre_chemin or not os.path.exists(c.lettre_chemin):
        raise HTTPException(404, "Aucune lettre de motivation jointe")
    audit(db, user, "telechargement_lettre", "candidature", c.id)
    return FileResponse(c.lettre_chemin, filename=c.lettre_nom or "lettre.pdf", media_type="application/pdf")


class StatutIn(BaseModel):
    statut: str
    message: str = ""          # message personnalisé ajouté à l'email envoyé au candidat
    notifier: bool = True


@router.patch("/candidatures/{app_id}/statut")
def change_status(app_id: int, body: StatutIn, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    if body.statut not in STATUTS:
        raise HTTPException(422, f"Statut invalide ({', '.join(STATUTS)})")
    c = own_application(db, app_id, user)
    if interview_guard.decision_locked(db, c.id):
        raise HTTPException(409, "La décision prise après l'entretien est définitive : seul un administrateur peut la rouvrir.")
    cand = c.cv.candidat
    cfg = settings_store.all_settings(db)
    owner = db.get(User, cand.user_id) if cand.user_id else None
    sent, why = False, ""
    if body.statut == c.statut:
        why = "Le statut n'a pas changé : aucun email envoyé."
    elif not body.notifier:
        why = "Email non envoyé (désactivé pour ce changement)."
    elif not owner:
        why = "Ce candidat n'a pas de compte : pas d'email."
    elif owner.notif_email is False:
        why = "Le candidat a désactivé les notifications par email."
    elif not cfg["notifications_statut"].get(body.statut, True):
        why = "Les emails pour ce statut sont désactivés par l'administrateur."
    else:
        subject, html, text = email_templates.status_mail(body.statut, owner.nom, c.offre.titre, cfg["nom_site"], body.message, cfg["signature_email"])
        emailer.send_async(owner.email, subject, html, text, f"statut_{body.statut}")
        sent = True
    c.statut = body.statut
    c.historique = [*(c.historique or []), {"statut": body.statut, "date": datetime.utcnow().isoformat(), "par": user.email, "mail": sent, "message": body.message.strip()[:500]}]
    db.commit()
    if owner and body.statut != "nouveau":
        notifier.notify(owner.id, "statut", f"Votre candidature : {body.statut}", c.offre.titre, "/mon-espace")
    return {"id": c.id, "statut": c.statut, "historique": c.historique, "email_envoye": sent, "email_info": why or "Email envoyé au candidat."}


@router.post("/candidatures/{app_id}/reanalyser")
def reanalyze(app_id: int, background: BackgroundTasks, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    c = own_application(db, app_id, user)
    background.add_task(pipeline.analyze_cv, c.cv_id)
    return {"ok": True}


@router.get("/candidatures/{app_id}/equite")
def fairness_check(app_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    """Preuve par contre-exemple : on remplace identité et contact, le score ne doit pas bouger."""
    c = own_application(db, app_id, user)
    data = c.cv.donnees_extraites or {}
    a = matching.compute(data, c.offre)["score"]
    b = matching.compute(blind_data(data), c.offre)["score"]
    return {"score_original": a, "score_identite_remplacee": b, "ecart": round(abs(a - b), 6),
            "champs_exclus_du_score": ["nom", "email", "telephone", "liens", "adresse", "photo", "âge", "établissements"]}


@router.delete("/candidatures/{app_id}/candidat", status_code=204)
def erase_applicant(app_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    c = own_application(db, app_id, user)
    cand = c.cv.candidat
    erase_candidate(db, cand)
    db.commit()
    audit(db, user, "effacement_donnees", "candidat", cand.id, "par un recruteur")


# ================= indicateurs =================
def compute_stats(cands: list[Candidature]) -> dict:
    scores = [c.score for c in cands if c.score is not None]
    hist = [0] * 10
    for s in scores:
        hist[min(9, int(s // 10))] += 1
    missing = Counter(m for c in cands for m in (c.explication or {}).get("competences_manquantes", []))
    per_day = Counter(c.date_candidature.date().isoformat() for c in cands if c.date_candidature > datetime.utcnow() - timedelta(days=14))
    return {"total": len(cands), "score_moyen": round(sum(scores) / len(scores), 1) if scores else None,
            "par_statut": {s: sum(1 for c in cands if c.statut == s) for s in STATUTS}, "histogramme": hist,
            "competences_rares": missing.most_common(6), "par_jour": sorted(per_day.items()),
            "en_analyse": sum(1 for c in cands if c.cv.statut_analyse in ("en_attente", "en_cours"))}


@router.get("/offres/{offre_id}/stats")
def offer_stats(offre_id: int, user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    return compute_stats(own_offer(db, offre_id, user).candidatures)


@router.get("/tableau-de-bord")
def dashboard(user: User = Depends(require_role("recruteur", "admin")), db: Session = Depends(get_db)):
    q = db.query(Offre)
    if user.role == "recruteur":
        q = q.filter(Offre.recruteur_id == user.id)
    offres = q.all()
    cands = [c for o in offres for c in o.candidatures]
    return {"global": compute_stats(cands),
            "offres": [{"id": o.id, "titre": o.titre, "statut": o.statut, "image": o.image, "competences": [{"categorie": oc.competence.categorie} for oc in o.competences], **{k: v for k, v in compute_stats(o.candidatures).items() if k in ("total", "score_moyen")}} for o in offres]}
