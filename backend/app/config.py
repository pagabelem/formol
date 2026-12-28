import os


class Settings:
    DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./dev.db")
    SECRET_KEY = os.getenv("SECRET_KEY", "change-me-en-production")
    ACCESS_TOKEN_MINUTES = int(os.getenv("ACCESS_TOKEN_MINUTES", "480"))
    UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
    MAX_UPLOAD_BYTES = 5 * 1024 * 1024
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:3000").split(",")
    # LLM : "anthropic" | "ollama" | "none"  (none = règles + spaCy uniquement)
    LLM_PROVIDER = os.getenv("LLM_PROVIDER", "none")
    ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
    LLM_MODEL = os.getenv("LLM_MODEL", "claude-sonnet-5-5")
    OLLAMA_URL = os.getenv("OLLAMA_URL", "http://ollama:11434")
    OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "mistral")
    # Embeddings : auto | transformers | hash (hash = repli sans modèle, pour tests/offline)
    EMBEDDINGS_BACKEND = os.getenv("EMBEDDINGS_BACKEND", "auto")
    EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "paraphrase-multilingual-MiniLM-L12-v2")
    RETENTION_DAYS = int(os.getenv("RETENTION_DAYS", "365"))
    SEED_DEMO = os.getenv("SEED_DEMO", "1") == "1"
    FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:3000").rstrip("/")
    MAILER_URL = os.getenv("MAILER_URL", "")          # ex. http://mailer:3001 (service Nodemailer). Vide = emails simulés dans les logs
    MAILER_KEY = os.getenv("MAILER_KEY", "dev-mailer-key")
    MAX_PHOTO_BYTES = 2 * 1024 * 1024
    MAX_LETTER_BYTES = 3 * 1024 * 1024
    ACTIVATION_HOURS = 48
    RESET_MINUTES = 60
    # --- entretiens vidéo (Jitsi auto-hébergé, jeton JWT) : aucune valeur secrète par défaut ---
    JITSI_DOMAIN = os.getenv("JITSI_DOMAIN", "")                    # ex. 10.145.254.73:8443 en local, visio.exemple.com en production
    JITSI_APP_ID = os.getenv("JITSI_APP_ID", "")
    JITSI_APP_SECRET = os.getenv("JITSI_APP_SECRET", "")           # jamais dans Git, jamais dans le front
    JITSI_JWT_SUB = os.getenv("JITSI_JWT_SUB", "meet.jitsi")       # = XMPP_DOMAIN de Jitsi (et non le domaine web)
    JITSI_JWT_AUD = os.getenv("JITSI_JWT_AUD", "")                 # vide = JITSI_APP_ID
    JITSI_ROOM_PREFIX = os.getenv("JITSI_ROOM_PREFIX", "emploi")   # évite toute collision avec un autre projet sur la même instance
    JITSI_TOKEN_TTL_SECONDS = int(os.getenv("JITSI_TOKEN_TTL_SECONDS", "900"))
    INTERVIEW_EARLY_JOIN_MIN = int(os.getenv("INTERVIEW_EARLY_JOIN_MIN", "15"))
    INTERVIEW_END_MARGIN_MIN = int(os.getenv("INTERVIEW_END_MARGIN_MIN", "30"))
    INTERVIEW_MIN_NOTICE_HOURS = float(os.getenv("INTERVIEW_MIN_NOTICE_HOURS", "2"))
    INTERVIEW_REQUIRE_AVAILABILITY = os.getenv("INTERVIEW_REQUIRE_AVAILABILITY", "1") == "1"   # 1 = le candidat doit avoir déclaré ses disponibilités
    CHAT_EMAIL_THROTTLE_MIN = int(os.getenv("CHAT_EMAIL_THROTTLE_MIN", "15"))
    DEFAULT_TIMEZONE = os.getenv("DEFAULT_TIMEZONE", "UTC")
    DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "Demo1234!")


settings = Settings()
