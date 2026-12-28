"""Composition de la newsletter : nouvelles offres + « ils ont été retenus » (chiffres anonymes ; prénom seulement avec l'accord de la personne)."""
from datetime import datetime, timedelta

from ..config import settings
from ..models import Candidature, Offre, User
from ..models_v3 import Preference
from . import timefmt


def compose(db, jours: int = 14, offre_ids: list[int] | None = None, inclure_offres: bool = True, inclure_succes: bool = True) -> dict:
    cutoff = datetime.utcnow() - timedelta(days=max(1, min(jours, 365)))
    offres = []
    if inclure_offres:
        q = db.query(Offre).filter(Offre.statut == "publiée")
        q = q.filter(Offre.id.in_(offre_ids)) if offre_ids else q.filter(Offre.date_creation >= cutoff)
        for o in q.order_by(Offre.date_creation.desc()).limit(12).all():
            offres.append({"id": o.id, "titre": o.titre, "type_contrat": o.type_contrat, "localisation": o.localisation,
                           "competences": [oc.competence.nom_normalise for oc in o.competences], "url": f"{settings.FRONTEND_URL}/offres/{o.id}"})
    succes = {"total": 0, "par_offre": [], "temoignages": []}
    if inclure_succes:
        par: dict[str, int] = {}
        for c in db.query(Candidature).filter(Candidature.statut == "embauché").all():
            date = next((timefmt.parse_datetime(h["date"], "UTC") for h in reversed(c.historique or []) if h.get("statut") == "embauché"), c.date_candidature)
            if date < cutoff:
                continue
            succes["total"] += 1
            par[c.offre.titre] = par.get(c.offre.titre, 0) + 1
            owner = db.get(User, c.cv.candidat.user_id) if c.cv.candidat.user_id else None
            pref = db.get(Preference, owner.id) if owner else None
            if owner and pref and pref.temoignage_ok and (owner.nom or "").strip():          # uniquement avec l'accord explicite de la personne
                succes["temoignages"].append({"prenom": owner.nom.split()[0], "offre": c.offre.titre})
        succes["par_offre"] = sorted(par.items(), key=lambda kv: -kv[1])
    return {"offres": offres, "succes": succes}
