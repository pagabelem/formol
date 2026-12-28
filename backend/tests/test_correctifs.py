"""Non-régression des correctifs. Les clés étrangères sont activées sur SQLite pour se comporter comme PostgreSQL."""
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CV, Candidat, Candidature, Offre, User
from app.models_v3 import V3_TABLES, DisponibiliteRecurrente, Entretien
from app.security import create_purpose_token, fingerprint, hash_password
from app.services import v3
from tests.test_api_v3 import H, future, mk_user   # règle aussi la configuration Jitsi de test


def _fk_on(conn, _record):
    conn.execute("PRAGMA foreign_keys=ON")


@pytest.fixture()
def monde():
    """Base neuve pour chaque test : un recruteur, un second, un admin, un candidat avec CV et candidature."""
    sqlite = engine.url.get_backend_name() == "sqlite"
    if sqlite:
        event.listen(engine, "connect", _fk_on)
        engine.dispose()
    with TestClient(app) as client:
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
        assert set(V3_TABLES) <= set(Base.metadata.tables)
        v3._cache.update(t=0.0)
        db = SessionLocal()
        rec, rec2 = mk_user(db, "rec@c.dev", "recruteur"), mk_user(db, "rec2@c.dev", "recruteur")
        admin, cand = mk_user(db, "adm@c.dev", "admin"), mk_user(db, "cand@c.dev", "candidat", "Sara")
        offre = Offre(recruteur_id=rec.id, titre="Dev", statut="publiée"); db.add(offre); db.flush()
        c = Candidat(user_id=cand.id, nom="Sara", email=cand.email); db.add(c); db.flush()
        cv = CV(candidat_id=c.id, texte_brut="x" * 60, statut_analyse="terminee", donnees_extraites={"competences": []}); db.add(cv); db.flush()
        a = Candidature(offre_id=offre.id, cv_id=cv.id, statut="nouveau", historique=[]); db.add(a); db.flush()
        for j in range(7):
            db.add(DisponibiliteRecurrente(user_id=cand.id, jour_semaine=j, debut_min=8 * 60, fin_min=18 * 60))
        db.commit()
        u = {k: db.get(User, v.id) for k, v in {"rec": rec, "rec2": rec2, "admin": admin, "cand": cand}.items()}
        ids = {"app": a.id, "offre": offre.id}
        db.close()
        yield client, u, ids
        Base.metadata.drop_all(engine)
        Base.metadata.create_all(engine)
    if sqlite:
        event.remove(engine, "connect", _fk_on)
        engine.dispose()


def planifier(client, u, ids):
    r = client.post(f"/candidatures/{ids['app']}/entretiens", headers=H(u["rec"]), json={"titre": "Entretien", "debut": future(), "duree_min": 45, "fuseau": "UTC"})
    assert r.status_code == 201, r.text
    return r.json()["id"]


def discuter(client, u, ids):
    r = client.post(f"/candidatures/{ids['app']}/conversation", headers=H(u["rec"]), json={"message": "Bonjour"})
    assert r.status_code == 201, r.text
    assert client.post(f"/conversations/{r.json()['id']}/messages", headers=H(u["cand"]), json={"contenu": "Merci"}).status_code == 201


def test_le_candidat_peut_proposer_un_autre_creneau(monde):
    client, u, ids = monde
    eid = planifier(client, u, ids)
    r = client.post(f"/entretiens/{eid}/reponse", headers=H(u["cand"]), json={"action": "proposer_autre", "message": "Plutôt vendredi"})
    assert r.status_code == 200, r.text
    assert r.json()["statut"] == "REPROGRAMMATION"


def test_newsletter_apres_une_embauche_decidee_en_entretien(monde):
    client, u, ids = monde
    eid = planifier(client, u, ids)
    db = SessionLocal(); db.get(Entretien, eid).statut = "TERMINE"; db.commit(); db.close()
    assert client.post(f"/entretiens/{eid}/decision", headers=H(u["rec"]), json={"decision": "retenu", "motif": "Très bien"}).status_code == 200
    r = client.post("/admin/newsletter/apercu", headers=H(u["admin"]), json={"sujet": "Nouveautés"})
    assert r.status_code == 200, r.text
    assert r.json()["succes"]["total"] == 1


@pytest.mark.parametrize("avec_messages", [False, True])
def test_admin_supprime_un_candidat(monde, avec_messages):
    client, u, ids = monde
    if avec_messages:
        discuter(client, u, ids)
    r = client.delete(f"/admin/utilisateurs/{u['cand'].id}", headers=H(u["admin"]))
    assert r.status_code == 200, r.text
    db = SessionLocal()
    assert db.get(User, u["cand"].id) is None and db.query(Candidature).count() == 0
    db.close()


def test_recruteur_avec_conversation_refus_explique(monde):
    client, u, ids = monde
    discuter(client, u, ids)
    assert client.post(f"/admin/offres/{ids['offre']}/transferer", headers=H(u["admin"]), json={"recruteur_id": u["rec2"].id}).status_code == 200
    r = client.delete(f"/admin/utilisateurs/{u['rec'].id}", headers=H(u["admin"]))
    assert r.status_code == 409, r.text
    assert "désactivez" in r.json()["detail"]


def test_changer_de_mot_de_passe_ferme_les_sessions(monde):
    client, u, _ = monde
    ancienne = H(u["cand"])
    assert client.get("/auth/me", headers=ancienne).status_code == 200
    jeton = create_purpose_token(u["cand"].id, "reset", 10, {"ph": fingerprint(u["cand"].mot_de_passe_hash)})
    assert client.post("/auth/mot-de-passe/reinitialiser", json={"token": jeton, "password": "NouveauSecret9"}).status_code == 200
    assert client.get("/auth/me", headers=ancienne).status_code == 401
    r = client.post("/auth/login", json={"email": u["cand"].email, "password": "NouveauSecret9"})
    assert client.get("/auth/me", headers={"Authorization": f"Bearer {r.json()['access_token']}"}).status_code == 200


def test_config_publique_signale_la_demo(monde):
    client, _, _ = monde
    assert client.get("/public/config").json()["demo"] is False        # les tests tournent avec SEED_DEMO=0
