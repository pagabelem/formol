"""Migration v3 : état des lieux (lecture seule) puis application EXPLICITE après relecture du SQL.

  python -m app.migrate_v3            -> affiche le SQL et l'état réel de la base (n'écrit RIEN)
  python -m app.migrate_v3 --apply    -> applique migrations/v3_notifications_entretiens.sql (PostgreSQL), en une transaction
Pour SQLite (développement local uniquement) --apply crée les tables à partir des modèles.
"""
import sys
from pathlib import Path

from sqlalchemy import inspect

from .database import Base, engine
from . import models, models_v3  # noqa: F401  (enregistre les tables)

SQL_FILE = Path(__file__).resolve().parent.parent / "migrations" / "v3_notifications_entretiens.sql"


def state() -> dict:
    insp = inspect(engine)
    return {t: insp.has_table(t) for t in sorted(models_v3.V3_TABLES)}


def tables_ready() -> bool:
    return all(state().values())


def main(argv: list[str]) -> int:
    st = state()
    print(f"Base : {engine.dialect.name} ({engine.url.render_as_string(hide_password=True)})")
    for t, ok in st.items():
        print(f"  {'existe  ' if ok else 'MANQUANTE'}  {t}")
    if "--apply" not in argv:
        print("\n--- SQL qui serait appliqué (rien n'est écrit) ---\n")
        print(SQL_FILE.read_text(encoding="utf-8"))
        print("Relisez-le, faites une sauvegarde, puis : python -m app.migrate_v3 --apply")
        return 0
    if all(st.values()):
        print("Rien à faire : toutes les tables v3 existent déjà.")
        return 0
    if engine.dialect.name == "postgresql":
        with engine.begin() as conn:                       # une transaction : tout ou rien
            conn.exec_driver_sql(SQL_FILE.read_text(encoding="utf-8").replace("BEGIN;", "").replace("COMMIT;", ""))
    else:
        Base.metadata.create_all(engine, tables=[Base.metadata.tables[t] for t in models_v3.V3_TABLES])
    print("Migration v3 appliquée.", state())
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
