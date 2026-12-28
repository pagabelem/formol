import os
import tempfile

# Environnement de test : base SQLite jetable, embeddings de repli (pas de téléchargement de modèle), pas de LLM.
_tmp = tempfile.mkdtemp()
os.environ.update({"DATABASE_URL": f"sqlite:///{_tmp}/test.db", "EMBEDDINGS_BACKEND": "hash", "LLM_PROVIDER": "none",
                   "SEED_DEMO": "0", "UPLOAD_DIR": f"{_tmp}/uploads", "SECRET_KEY": "test"})
