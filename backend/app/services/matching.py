"""Matching CV / offre : score 0-100 = 40 % sémantique + 40 % compétences + 20 % expérience, avec explication."""
import re
import zlib

import numpy as np

from ..config import settings
from ..textutils import norm

W_SEM, W_SK, W_EXP = 0.4, 0.4, 0.2
_model = None
_backend = None


def _load():
    global _model, _backend
    if _backend:
        return
    if settings.EMBEDDINGS_BACKEND in ("auto", "transformers"):
        try:
            from sentence_transformers import SentenceTransformer
            _model = SentenceTransformer(settings.EMBEDDING_MODEL)
            _backend = "transformers"
            return
        except Exception:
            if settings.EMBEDDINGS_BACKEND == "transformers":
                raise
    _backend = "hash"


def backend() -> str:
    _load()
    return _backend


def _hash_embed(text: str, dim: int = 1024) -> np.ndarray:
    """Repli sans modèle : sac de mots + bigrammes hachés (déterministe, utile hors-ligne et en test)."""
    toks = re.findall(r"[a-z0-9+#.]{2,}", norm(text))
    v = np.zeros(dim)
    for i, t in enumerate(toks):
        v[zlib.crc32(t.encode()) % dim] += 1.0
        if i:
            v[zlib.crc32((toks[i - 1] + " " + t).encode()) % dim] += 0.5
    v = np.log1p(v)
    n = np.linalg.norm(v)
    return v / n if n else v


def embed(texts: list[str]) -> np.ndarray:
    _load()
    if _backend == "transformers":
        return np.asarray(_model.encode(texts, normalize_embeddings=True))
    return np.vstack([_hash_embed(t) for t in texts])


def semantic_score(cv_text: str, offer_text: str) -> tuple[float, float]:
    a, b = embed([cv_text, offer_text])
    cos = float(np.dot(a, b))
    lo, hi = (0.15, 0.65) if _backend == "transformers" else (0.02, 0.40)   # calibration par backend
    return max(0.0, min(1.0, (cos - lo) / (hi - lo))), cos


def cv_text_for_matching(data: dict) -> str:
    """Texte du CV pour le score : AUCUN champ identifiant (nom, contact, adresse, photo, âge) — exigence d'équité."""
    parts = [data.get("resume", "")]
    parts += [s["nom"] for s in data.get("competences", [])]
    parts += [f"{e.get('poste', '')} {e.get('description', '')}" for e in data.get("experiences", [])]
    parts += [f.get("diplome", "") for f in data.get("formations", [])]
    return ". ".join(p for p in parts if p)


def offer_text(offre) -> str:
    skills = ", ".join(oc.competence.nom_normalise for oc in offre.competences)
    return f"{offre.titre}. {offre.description}. {skills}"


def compute(data: dict, offre, weights=(W_SEM, W_SK, W_EXP)) -> dict:
    sem, cos = semantic_score(cv_text_for_matching(data), offer_text(offre))

    cv_skills = {s["nom"] for s in data.get("competences", [])}
    req = [oc.competence.nom_normalise for oc in offre.competences if oc.obligatoire]
    opt = [oc.competence.nom_normalise for oc in offre.competences if not oc.obligatoire]
    present = [s for s in req if s in cv_skills]
    missing = [s for s in req if s not in cv_skills]
    opt_present = [s for s in opt if s in cv_skills]
    opt_missing = [s for s in opt if s not in cv_skills]
    total_w = len(req) + 0.5 * len(opt)
    sk = (len(present) + 0.5 * len(opt_present)) / total_w if total_w else 0.5

    years = data.get("annees_experience") or 0
    need = offre.experience_min_annees or 0
    exp = 1.0 if need == 0 else min(1.0, years / need)

    flags = []
    if missing:
        flags.append(f"{len(missing)} compétence(s) obligatoire(s) absente(s) : {', '.join(missing)}")
    if need and years < need:
        flags.append(f"Expérience cumulée de {years} an(s) pour {need} attendu(s)")
    if need and years > need * 3 and need >= 1:
        flags.append("Profil possiblement surqualifié pour le poste")
    if sem < 0.25:
        flags.append("Faible proximité sémantique entre le CV et l'intitulé / la description de l'offre")
    if not cv_skills:
        flags.append("Aucune compétence reconnue : vérifier la qualité de l'extraction")
    flags += data.get("alertes", [])

    comp = {"semantique": round(sem, 3), "competences": round(sk, 3), "experience": round(exp, 3)}
    return {
        "score": score_from(comp, weights),
        "composantes": comp,
        "poids": {"semantique": weights[0], "competences": weights[1], "experience": weights[2]},
        "competences_presentes": present, "competences_manquantes": missing,
        "optionnelles_presentes": opt_present, "optionnelles_manquantes": opt_missing,
        "points_attention": flags, "cosinus_brut": round(cos, 3), "moteur_embeddings": _backend,
        "resume": summary(present, missing, years, need),
    }


def score_from(comp: dict, w=(W_SEM, W_SK, W_EXP)) -> float:
    s = w[0] * comp["semantique"] + w[1] * comp["competences"] + w[2] * comp["experience"]
    return round(100 * s / (sum(w) or 1), 1)


def summary(present, missing, years, need) -> str:
    base = f"{len(present)} compétence(s) obligatoire(s) sur {len(present) + len(missing)} couverte(s)"
    exp = f", {years} an(s) d'expérience" + (f" pour {need} requis" if need else "")
    return base + exp + "."


def apply_to_application(cand, offre, data: dict, weights=None):
    res = compute(data, offre, weights or (W_SEM, W_SK, W_EXP))
    cand.score = res["score"]
    cand.explication = res
