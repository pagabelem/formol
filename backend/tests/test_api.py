"""Tests d'intégration de l'API (SQLite en mémoire). Critères d'acceptation F1, F2, RGPD."""
import pytest
from fastapi.testclient import TestClient

from app.database import SessionLocal
from app.main import app
from app.models import User
from app.security import create_purpose_token, fingerprint, hash_password


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        db = SessionLocal()
        db.add(User(email="rec@test.dev", nom="Rec", mot_de_passe_hash=hash_password("Motdepasse1"), role="recruteur", email_verifie=True))
        db.commit()
        db.close()
        yield c


def login(client, email, pw="Motdepasse1"):
    r = client.post("/auth/login", json={"email": email, "password": pw})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def activate(client, email):
    db = SessionLocal()
    uid = db.query(User).filter(User.email == email).first().id
    db.close()
    return client.post("/auth/activer", json={"token": create_purpose_token(uid, "activation", 60)})


def test_activation_email_obligatoire(client):
    r = client.post("/auth/register", json={"email": "c@test.dev", "password": "Motdepasse1", "nom": "C"})
    assert r.status_code == 201 and r.json()["activation_requise"] and "access_token" not in r.json()
    assert client.post("/auth/login", json={"email": "c@test.dev", "password": "Motdepasse1"}).status_code == 403   # pas connecté avant activation
    assert activate(client, "c@test.dev").status_code == 200
    assert client.post("/auth/login", json={"email": "c@test.dev", "password": "Motdepasse1"}).status_code == 200


def test_jeton_dactivation_nouvre_pas_de_session(client):
    db = SessionLocal(); uid = db.query(User).filter(User.email == "c@test.dev").first().id; db.close()
    tok = create_purpose_token(uid, "activation", 60)
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {tok}"}).status_code == 401


def test_lien_de_mot_de_passe_usage_unique(client):
    db = SessionLocal(); u = db.query(User).filter(User.email == "c@test.dev").first()
    tok = create_purpose_token(u.id, "reset", 60, {"ph": fingerprint(u.mot_de_passe_hash)}); db.close()
    assert client.post("/auth/mot-de-passe/reinitialiser", json={"token": tok, "password": "NouveauMdp12"}).status_code == 200
    assert client.post("/auth/mot-de-passe/reinitialiser", json={"token": tok, "password": "EncoreUnAutre1"}).status_code == 400   # déjà utilisé
    assert client.post("/auth/login", json={"email": "c@test.dev", "password": "NouveauMdp12"}).status_code == 200
    db = SessionLocal(); u = db.query(User).filter(User.email == "c@test.dev").first(); from app.security import hash_password as hp; u.mot_de_passe_hash = hp("Motdepasse1"); db.commit(); db.close()


def test_admin_desactive_un_compte(client):
    db = SessionLocal(); db.add(User(email="adm@test.dev", nom="A", mot_de_passe_hash=hash_password("Motdepasse1"), role="admin", email_verifie=True)); db.commit(); db.close()
    ha = login(client, "adm@test.dev")
    uid = next(u["id"] for u in client.get("/admin/utilisateurs", headers=ha).json() if u["email"] == "c@test.dev")
    assert client.patch(f"/admin/utilisateurs/{uid}/actif", json={"actif": False}, headers=ha).status_code == 200
    assert client.post("/auth/login", json={"email": "c@test.dev", "password": "Motdepasse1"}).status_code == 403
    client.patch(f"/admin/utilisateurs/{uid}/actif", json={"actif": True}, headers=ha)
    me = client.get("/admin/utilisateurs", headers=ha).json()
    aid = next(u["id"] for u in me if u["email"] == "adm@test.dev")
    assert client.patch(f"/admin/utilisateurs/{aid}/actif", json={"actif": False}, headers=ha).status_code == 409    # pas d'auto-désactivation


def test_candidat_ne_peut_pas_acceder_au_dashboard_recruteur(client):          # critère F1
    h = login(client, "c@test.dev")
    assert client.get("/tableau-de-bord", headers=h).status_code == 403
    assert client.get("/offres", headers=h).status_code == 403
    assert client.get("/tableau-de-bord").status_code == 401


def test_mot_de_passe_court_refuse(client):
    assert client.post("/auth/register", json={"email": "d@test.dev", "password": "court"}).status_code == 422


def test_cycle_de_vie_offre(client):                                              # critère F2
    h = login(client, "rec@test.dev")
    body = {"titre": "Dev Python", "description": "x", "experience_min_annees": 2, "competences": [{"nom": "postgres", "obligatoire": True}]}
    oid = client.post("/offres", json=body, headers=h).json()["id"]
    assert client.get(f"/public/offres/{oid}").status_code == 404                  # brouillon invisible
    assert client.post(f"/offres/{oid}/publier", headers=h).status_code == 200
    assert any(o["id"] == oid for o in client.get("/public/offres").json())
    assert client.get(f"/public/offres/{oid}").json()["competences"][0]["nom"] == "PostgreSQL"   # normalisation
    client.post(f"/offres/{oid}/cloturer", headers=h)
    hc = login(client, "c@test.dev")
    r = client.post("/candidatures", headers=hc, data={"offre_id": oid, "consentement": "true"}, files={"fichier": ("cv.pdf", b"%PDF-1.4 x")})
    assert r.status_code == 409                                                    # offre clôturée


def test_upload_rejette_faux_pdf(client):
    h = login(client, "rec@test.dev")
    oid = client.post("/offres", json={"titre": "Autre offre", "competences": [{"nom": "Python"}]}, headers=h).json()["id"]
    client.post(f"/offres/{oid}/publier", headers=h)
    hc = login(client, "c@test.dev")
    r = client.post("/candidatures", headers=hc, data={"offre_id": oid, "consentement": "true"}, files={"fichier": ("cv.pdf", b"MZ\x90 executable")})
    assert r.status_code == 415
    r = client.post("/candidatures", headers=hc, data={"offre_id": oid, "consentement": "false"}, files={"fichier": ("cv.pdf", b"%PDF-1.4")})
    assert r.status_code == 422                                                    # consentement obligatoire
