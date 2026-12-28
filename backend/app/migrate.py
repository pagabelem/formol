"""Mini-migration : ajoute les colonnes manquantes aux tables existantes (évite de perdre les données de la v1)."""
from sqlalchemy import inspect, text


def ensure_columns(engine, Base):
    from .models_v3 import V3_TABLES      # les tables v3 relèvent de la migration manuelle (python -m app.migrate_v3)
    insp = inspect(engine)
    added = set()
    with engine.begin() as conn:
        for table in Base.metadata.sorted_tables:
            if table.name in V3_TABLES or not insp.has_table(table.name):
                continue
            existing = {c["name"] for c in insp.get_columns(table.name)}
            for col in table.columns:
                if col.name not in existing:
                    ddl = col.type.compile(dialect=engine.dialect)
                    conn.execute(text(f'ALTER TABLE "{table.name}" ADD COLUMN "{col.name}" {ddl}'))
                    added.add((table.name, col.name))
        if ("users", "email_verifie") in added:       # comptes créés avant l'activation par email : considérés comme vérifiés
            conn.execute(text("UPDATE users SET email_verifie = :v"), {"v": True})
        if ("cvs", "dans_bibliotheque") in added:
            conn.execute(text("UPDATE cvs SET dans_bibliotheque = :v, source = 'upload'"), {"v": False})
