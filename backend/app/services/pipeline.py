"""Pipeline d'analyse : texte -> règles/NER -> LLM (optionnel) -> fusion -> score de chaque candidature."""
import re
from datetime import datetime

from ..database import SessionLocal
from ..models import CV
from . import llm, matching, nlp, settings_store

INJECTION_RX = re.compile(r"(ignore (all|previous|les)|ignore tes instructions|system prompt|oublie (toutes )?les instructions|tu dois (donner|attribuer)|score de 100|note maximale)", re.I)


def merge(rules: dict, enriched: dict | None) -> dict:
    data = dict(rules)
    data["methode"] = "regles"
    if enriched:
        data["methode"] = "hybride"
        for key in ("experiences", "formations", "langues"):
            if enriched.get(key):
                data[key] = enriched[key]
        names = {s["nom"] for s in data["competences"]}
        data["competences"] += [s for s in enriched["competences"] if s["nom"] not in names]
        data["resume"] = enriched.get("resume") or data["resume"]
        data["nom"] = data["nom"] or enriched.get("nom", "")
        if enriched.get("annees_experience") is not None:
            data["annees_experience"] = enriched["annees_experience"]
    return data


def analyze_text(text: str, db) -> dict:
    data = merge(nlp.extract_rules(text), llm.enrich(text, db))
    alerts = []
    if INJECTION_RX.search(text):
        alerts.append("Le CV contient du texte ressemblant à une consigne adressée à une IA : ignoré, à vérifier par un humain")
    data["alertes"] = alerts
    return data


def analyze_cv(cv_id: int):
    """Exécuté en tâche de fond (BackgroundTasks) : ne bloque jamais la réponse HTTP de l'upload."""
    db = SessionLocal()
    try:
        cv = db.get(CV, cv_id)
        if not cv:
            return
        cv.statut_analyse = "en_cours"
        db.commit()
        data = analyze_text(cv.texte_brut, db)
        cv.donnees_extraites, cv.methode = data, data["methode"]
        cv.statut_analyse, cv.erreur, cv.date_analyse = "terminee", "", datetime.utcnow()
        if not cv.candidat.nom and data.get("nom"):
            cv.candidat.nom = data["nom"]
        if not cv.candidat.email and data.get("email"):
            cv.candidat.email = data["email"]
        weights = settings_store.weights(db)
        for cand in cv.candidatures:
            matching.apply_to_application(cand, cand.offre, data, weights)
        db.commit()
    except Exception as exc:
        db.rollback()
        cv = db.get(CV, cv_id)
        if cv:
            cv.statut_analyse, cv.erreur = "erreur", str(exc)[:500]
            db.commit()
    finally:
        db.close()
