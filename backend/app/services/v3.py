"""Les tables v3 sont créées par migration manuelle (python -m app.migrate_v3 --apply). Tant qu'elles n'existent pas, les fonctions v3 se mettent en veille
au lieu de casser l'application existante."""
import time

from fastapi import HTTPException
from sqlalchemy import inspect

from ..database import engine
from ..models_v3 import V3_TABLES

_cache = {"t": 0.0, "ok": False}


def ready() -> bool:
    if time.time() - _cache["t"] > 15:
        try:
            insp = inspect(engine)
            _cache.update(t=time.time(), ok=all(insp.has_table(t) for t in V3_TABLES))
        except Exception:
            _cache.update(t=time.time(), ok=False)
    return _cache["ok"]


def require_v3():
    if not ready():
        raise HTTPException(503, "Fonctionnalité indisponible : la migration v3 de la base n'a pas été appliquée (python -m app.migrate_v3).")
