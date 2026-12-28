import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from . import taxonomy
from .config import settings
from .database import Base, SessionLocal, engine
from .migrate import ensure_columns
from .models import Competence
from . import models_v3
from .models_v3 import V3_TABLES
from .routers import admin, applications, auth, availability, conversations, cvs, interviews, newsletter, notifications, offers, profile

for _d in ("avatars", "covers"):
    os.makedirs(os.path.join(settings.UPLOAD_DIR, _d), exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Les tables v3 (notifications, entretiens, messagerie...) ne sont JAMAIS créées ici : migration manuelle après relecture du SQL.
    Base.metadata.create_all(engine, tables=[t for t in Base.metadata.sorted_tables if t.name not in V3_TABLES])
    ensure_columns(engine, Base)          # met à niveau une base créée par la v1 sans perdre de données
    db = SessionLocal()
    try:
        for name, v in taxonomy.SKILLS.items():
            if not db.query(Competence).filter(Competence.nom_normalise == name).first():
                db.add(Competence(nom_normalise=name, categorie=v["categorie"], alias=v["alias"]))
        db.commit()
        if settings.SEED_DEMO:
            from . import seed
            seed.run(db)
    finally:
        db.close()
    yield


app = FastAPI(title="Formol : plateforme de recrutement intelligente", version="3.0.0", lifespan=lifespan,
              description="Analyse de CV par NLP, matching CV/offre explicable, CV en ligne, emails, tableau de bord recruteur et administration.")
app.add_middleware(CORSMiddleware, allow_origins=settings.CORS_ORIGINS, allow_methods=["*"], allow_headers=["*"])
# Photos de profil : noms de fichiers aléatoires non devinables (uuid4). Les CV et lettres, eux, ne sont jamais servis statiquement.
app.mount("/media/covers", StaticFiles(directory=os.path.join(settings.UPLOAD_DIR, "covers")), name="covers")
app.mount("/media/avatars", StaticFiles(directory=os.path.join(settings.UPLOAD_DIR, "avatars")), name="avatars")


@app.middleware("http")
async def security_headers(request: Request, call_next):
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    return resp


for r in (auth.router, profile.router, offers.router, cvs.router, applications.router, admin.router,
          notifications.router, availability.router, newsletter.router, interviews.router, conversations.router):
    app.include_router(r)


@app.get("/sante", tags=["système"])
def health():
    return {"ok": True}
