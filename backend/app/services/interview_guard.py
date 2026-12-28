from ..models_v3 import Entretien
from . import v3


def decision_locked(db, candidature_id: int) -> bool:
    """Vrai si une décision définitive (verrouillée) existe pour cette candidature : le statut ne peut plus être modifié à la main."""
    if not v3.ready():
        return False
    return db.query(Entretien.id).filter(Entretien.candidature_id == candidature_id, Entretien.decision_verrouillee.is_(True)).first() is not None
