"""Paramètres de la plateforme, modifiables par l'administrateur sans redéploiement."""
from ..models import Parametre

STATUTS = ("nouveau", "présélectionné", "entretien", "rejeté", "embauché")
DEFAULTS = {
    "nom_site": "Formol",
    "annonce": "",                              # bandeau affiché à tous les utilisateurs
    "inscription_ouverte": True,
    "activation_email_obligatoire": True,
    "confirmation_candidature": True,           # email « candidature bien reçue »
    "notifications_statut": {s: True for s in STATUTS},
    "alertes_offres_actives": True,             # email aux candidats dont le profil correspond à une nouvelle offre
    "seuil_alerte_offre": 60,                   # compatibilité minimale (en %) pour déclencher l'alerte
    "notif_recruteur_candidature": True,        # email au recruteur à chaque nouvelle candidature
    "afficher_score_candidat": True,            # % de réussite estimé avant de postuler
    "poids": {"semantique": 40, "competences": 40, "experience": 20},
    "retention_jours": 365,
    "taille_max_cv_mo": 5,
    "signature_email": "L'équipe Formol",
    "email_contact": "",
}


def all_settings(db) -> dict:
    stored = {p.cle: p.valeur for p in db.query(Parametre).all()}
    return {k: (stored[k] if k in stored else v) for k, v in DEFAULTS.items()}


def get(db, key):
    return all_settings(db)[key]


def _coerce(key, value):
    default = DEFAULTS[key]
    if isinstance(default, bool):
        return bool(value)
    if isinstance(default, int):
        v = int(value)
        if key == "retention_jours":
            return max(7, min(3650, v))
        if key == "seuil_alerte_offre":
            return max(0, min(100, v))
        return max(1, min(10, v))
    if isinstance(default, str):
        return str(value)[:300]
    if key == "poids":
        w = {k: max(0.0, float(value.get(k, 0))) for k in default}
        if sum(w.values()) <= 0:
            raise ValueError("La somme des poids doit être positive")
        return w
    return {s: bool(value.get(s, True)) for s in STATUTS}


def save(db, data: dict) -> dict:
    for key, value in data.items():
        if key not in DEFAULTS:
            continue
        row = db.get(Parametre, key) or Parametre(cle=key)
        row.valeur = _coerce(key, value)
        db.add(row)
    db.commit()
    return all_settings(db)


def weights(db) -> tuple:
    w = all_settings(db)["poids"]
    total = sum(w.values()) or 1
    return (w["semantique"] / total, w["competences"] / total, w["experience"] / total)
