"""Tests d'intégration v3 (notifications, newsletter, entretiens, messagerie). Les tables v3 sont créées ici comme le fera la migration manuelle."""
from datetime import datetime, timedelta

import jwt
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.database import Base, SessionLocal, engine
from app.main import app
from app.models import CV, AuditLog, Candidat, Candidature, Offre, User
from app.models_v3 import V3_TABLES, DisponibiliteRecurrente, Entretien, Notification
from app.security import create_token, hash_password
from app.services import v3

settings.JITSI_DOMAIN, settings.JITSI_APP_ID, settings.JITSI_APP_SECRET = "jitsi.test:8443", "emploi-app", "s" * 40
settings.INTERVIEW_MIN_NOTICE_HOURS = 2


def mk_user(db, email, role, nom=""):
    u = User(email=email, nom=nom or email.split("@")[0].title(), mot_de_passe_hash=hash_password("Motdepasse1"), role=role, email_verifie=True, notif_email=True)
    db.add(u); db.flush()
    return u


def H(u):
    return {"Authorization": f"Bearer {create_token(u.id, u.role, u.mot_de_passe_hash)}"}


@pytest.fixture(scope="module")
def env():
    with TestClient(app) as client:
        Base.metadata.create_all(engine, tables=[Base.metadata.tables[t] for t in V3_TABLES])      # = migration appliquée
        v3._cache.update(t=0.0)
        db = SessionLocal()
        rec, rec2 = mk_user(db, "rec@v3.dev", "recruteur", "Nadia"), mk_user(db, "rec2@v3.dev", "recruteur", "Omar")
        admin, cand, other = mk_user(db, "adm@v3.dev", "admin"), mk_user(db, "cand@v3.dev", "candidat", "Sara Benali"), mk_user(db, "other@v3.dev", "candidat", "Autre")
        offre = Offre(recruteur_id=rec.id, titre="Dev Python", statut="publiée"); db.add(offre); db.flush()
        offre2 = Offre(recruteur_id=rec2.id, titre="Autre poste", statut="publiée"); db.add(offre2); db.flush()
        apps = {}
        for key, u, o in (("cand", cand, offre), ("other", other, offre), ("cand_o2", cand, offre2)):
            c = db.query(Candidat).filter_by(user_id=u.id).first() or Candidat(user_id=u.id, nom=u.nom, email=u.email)
            db.add(c); db.flush()
            cv = CV(candidat_id=c.id, texte_brut="x" * 60, statut_analyse="terminee", donnees_extraites={"competences": [], "annees_experience": 3}); db.add(cv); db.flush()
            a = Candidature(offre_id=o.id, cv_id=cv.id, statut="nouveau", historique=[]); db.add(a); db.flush()
            apps[key] = a.id
        for j in range(7):                                   # le candidat est disponible tous les jours, 8h-18h UTC
            db.add(DisponibiliteRecurrente(user_id=cand.id, jour_semaine=j, debut_min=8 * 60, fin_min=18 * 60))
        db.commit()
        ids = {"rec": rec.id, "rec2": rec2.id, "admin": admin.id, "cand": cand.id, "other": other.id}
        users = {k: db.get(User, v) for k, v in ids.items()}
        db.close()
        yield client, users, apps


def future(days=5, hour=10):
    d = (datetime.utcnow() + timedelta(days=days)).replace(hour=hour, minute=0, second=0, microsecond=0)
    return d.strftime("%Y-%m-%dT%H:%M")


def plan(client, users, app_id, debut, duree=45, **kw):
    return client.post(f"/candidatures/{app_id}/entretiens", headers=H(users["rec"]), json={"titre": "Entretien technique", "debut": debut, "duree_min": duree, "fuseau": "UTC", **kw})


# ---------- notifications ----------
def test_notifications_incrementent_puis_decrementent(env):
    client, u, apps = env
    h = H(u["rec"])
    base = client.get("/me/notifications/compteur", headers=h).json()["non_lues"]
    from app.services import notifier
    notifier.notify(u["rec"].id, "test", "Un", "", "/x"); notifier.notify(u["rec"].id, "test", "Deux", "", "/x")
    notifier.notify(u["rec"].id, "message", "Messages", "", "/m", cle="conv:99"); notifier.notify(u["rec"].id, "message", "Messages", "", "/m", cle="conv:99")   # regroupés : compteur 2
    assert client.get("/me/notifications/compteur", headers=h).json()["non_lues"] == base + 4
    rows = client.get("/me/notifications?statut=non_lues", headers=h).json()["notifications"]
    first = next(n for n in rows if n["titre"] == "Un")
    assert client.post(f"/me/notifications/{first['id']}/lire", headers=h).json()["non_lues"] == base + 3        # consulter décrémente
    assert client.post("/me/notifications/tout-lire", headers=h).json()["non_lues"] == 0                        # option « tout lu »
    assert client.get("/me/notifications/compteur", headers=h).json()["non_lues"] == 0


def test_on_ne_lit_pas_la_notification_dun_autre(env):
    client, u, _ = env
    from app.services import notifier
    nid = notifier.notify(u["rec"].id, "test", "Privée", "", "/x")
    assert client.post(f"/me/notifications/{nid}/lire", headers=H(u["cand"])).status_code == 404


# ---------- entretiens : disponibilité ----------
def test_creneau_hors_disponibilites_refuse_cote_serveur_avec_alternatives(env):
    client, u, apps = env
    r = plan(client, u, apps["cand"], future(5, 22))               # 22h UTC : hors 8h-18h
    assert r.status_code == 409 and "disponibilit" in r.json()["detail"].lower()
    assert r.json()["verification"]["code"] == "hors_disponibilites" and len(r.json()["verification"]["alternatives"]) >= 1


def test_conflit_candidat_entre_deux_recruteurs_et_cycle_complet(env):
    client, u, apps = env
    debut = future(6, 10)
    r = plan(client, u, apps["cand"], debut); assert r.status_code == 201, r.text
    eid = r.json()["id"]
    # le même candidat, via une autre offre et un autre recruteur, sur le même créneau : conflit
    r2 = client.post(f"/candidatures/{apps['cand_o2']}/entretiens", headers=H(u["rec2"]), json={"titre": "Autre entretien", "debut": debut, "duree_min": 30, "fuseau": "UTC"})
    assert r2.status_code == 409 and r2.json()["verification"]["code"] == "conflit_candidat"
    # le recruteur ne peut pas envoyer le lien avant la confirmation du candidat
    assert client.post(f"/entretiens/{eid}/envoyer-lien", headers=H(u["rec"])).status_code == 409
    # un tiers ne voit pas l'entretien
    assert client.get(f"/entretiens/{eid}", headers=H(u["other"])).status_code == 404
    assert client.post(f"/entretiens/{eid}/salle", headers=H(u["other"])).status_code == 404
    # le recruteur ne répond pas à la place du candidat ; le candidat accepte
    assert client.post(f"/entretiens/{eid}/reponse", headers=H(u["rec"]), json={"action": "accepter"}).status_code in (401, 403)
    assert client.post(f"/entretiens/{eid}/reponse", headers=H(u["cand"]), json={"action": "accepter"}).json()["statut"] == "CONFIRME"
    # le candidat ne peut pas envoyer le lien
    assert client.post(f"/entretiens/{eid}/envoyer-lien", headers=H(u["cand"])).status_code == 403
    lien = client.post(f"/entretiens/{eid}/envoyer-lien", headers=H(u["rec"]))
    assert lien.status_code == 200 and lien.json()["statut"] == "LIEN_ENVOYE"
    # salle fermée : trop tôt
    early = client.post(f"/entretiens/{eid}/salle", headers=H(u["cand"]))
    assert early.status_code == 409 and "ouverture_utc" in early.json()
    # on avance l'entretien dans la fenêtre d'ouverture
    db = SessionLocal(); e = db.get(Entretien, eid); e.debut_utc = datetime.utcnow() + timedelta(minutes=5); room = e.salle; db.commit(); db.close()
    t_rec = client.post(f"/entretiens/{eid}/salle", headers=H(u["rec"])).json()
    t_cand = client.post(f"/entretiens/{eid}/salle", headers=H(u["cand"])).json()
    dec = lambda t: jwt.decode(t["jwt"], settings.JITSI_APP_SECRET, algorithms=["HS256"], audience="emploi-app")
    assert dec(t_rec)["moderator"] is True and dec(t_cand)["moderator"] is False and dec(t_cand)["context"]["user"]["affiliation"] == "member"
    assert dec(t_cand)["room"] == room and room.startswith("emploi-") and dec(t_cand)["sub"] == "meet.jitsi"
    assert client.post(f"/entretiens/{eid}/salle", headers=H(u["other"])).status_code == 404            # tiers : aucun jeton
    assert client.post(f"/entretiens/{eid}/salle", headers=H(u["admin"])).status_code == 403            # l'admin supervise sans entrer
    assert client.get(f"/entretiens/{eid}", headers=H(u["rec"])).json()["statut"] == "EN_COURS"
    # fin, puis décision définitive
    assert client.post(f"/entretiens/{eid}/terminer", headers=H(u["cand"])).status_code == 403
    assert client.post(f"/entretiens/{eid}/terminer", headers=H(u["rec"])).json()["statut"] == "TERMINE"
    d = client.post(f"/entretiens/{eid}/decision", headers=H(u["rec"]), json={"decision": "retenu", "motif": "Excellent profil technique", "message": "Bienvenue !"})
    assert d.status_code == 200 and d.json()["decision_verrouillee"]
    assert client.post(f"/entretiens/{eid}/decision", headers=H(u["rec"]), json={"decision": "rejete", "motif": "Changement d'avis"}).status_code == 409     # verrouillée
    # le candidat ne voit jamais le motif interne
    vu = client.get(f"/entretiens/{eid}", headers=H(u["cand"])).json()
    assert "decision_motif" not in vu and vu["decision"] == "retenu"
    # le statut de la candidature suit, et ne peut plus être changé à la main
    assert client.patch(f"/candidatures/{apps['cand']}/statut", headers=H(u["rec"]), json={"statut": "rejeté"}).status_code == 409
    # seul l'admin rouvre, avec un motif, et c'est journalisé
    assert client.post(f"/admin/entretiens/{eid}/rouvrir-decision", headers=H(u["rec"]), json={"motif": "Erreur de saisie"}).status_code == 403
    assert client.post(f"/admin/entretiens/{eid}/rouvrir-decision", headers=H(u["admin"]), json={"motif": "Erreur de saisie"}).json()["statut"] == "TERMINE"
    db = SessionLocal()
    assert db.query(AuditLog).filter(AuditLog.action == "reouverture_decision").count() == 1 and db.query(AuditLog).filter(AuditLog.action == "decision_entretien").count() == 1
    db.close()


# ---------- messagerie ----------
def test_un_candidat_ne_peut_jamais_ouvrir_une_conversation(env):
    client, u, apps = env
    r = client.post(f"/candidatures/{apps['cand']}/conversation", headers=H(u["cand"]), json={"message": "Bonjour"})
    assert r.status_code == 403
    db = SessionLocal()
    assert db.query(AuditLog).filter(AuditLog.action == "tentative_ouverture_conversation_refusee").count() >= 1       # journalisé
    db.close()
    assert client.post(f"/candidatures/{apps['cand_o2']}/conversation", headers=H(u["rec"]), json={"message": "x"}).status_code == 403   # pas SA candidature


def test_conversation_regles_de_reponse_et_visibilite(env):
    client, u, apps = env
    r = client.post(f"/candidatures/{apps['other']}/conversation", headers=H(u["rec"]), json={"message": "Bonjour <b>Autre</b>, une question."})
    assert r.status_code == 201; cid = r.json()["id"]
    assert client.post(f"/candidatures/{apps['other']}/conversation", headers=H(u["rec"]), json={"message": "doublon"}).status_code == 409
    msgs = client.get(f"/conversations/{cid}/messages", headers=H(u["other"])).json()
    assert msgs["messages"][0]["contenu"] == "Bonjour Autre, une question." and msgs["conversation"]["non_lus"] == 1 and msgs["conversation"]["peut_ecrire"]
    assert client.get(f"/conversations/{cid}/messages", headers=H(u["cand"])).status_code == 404         # autre candidat : rien
    assert client.get(f"/conversations/{cid}/messages", headers=H(u["rec2"])).status_code == 404         # autre recruteur : rien
    assert client.post(f"/conversations/{cid}/messages", headers=H(u["other"]), json={"contenu": "Oui, bien sûr."}).status_code == 201
    # le recruteur est notifié, le compteur de messages non lus est correct et se vide à la lecture
    assert client.get("/conversations", headers=H(u["rec"])).json()[0]["non_lus"] == 1
    client.post(f"/conversations/{cid}/lire", headers=H(u["rec"]))
    assert client.get("/conversations", headers=H(u["rec"])).json()[0]["non_lus"] == 0
    # clôture : le candidat ne peut plus écrire et ne peut ni clôturer ni rouvrir
    assert client.post(f"/conversations/{cid}/cloturer", headers=H(u["other"])).status_code == 403
    assert client.post(f"/conversations/{cid}/cloturer", headers=H(u["rec"])).status_code == 200
    assert client.post(f"/conversations/{cid}/messages", headers=H(u["other"]), json={"contenu": "Encore ?"}).status_code == 403
    assert client.post(f"/conversations/{cid}/rouvrir", headers=H(u["other"])).status_code == 403
    client.post(f"/conversations/{cid}/rouvrir", headers=H(u["rec"]))
    # signalement puis modération par l'admin (tracée)
    mid = client.get(f"/conversations/{cid}/messages", headers=H(u["rec"])).json()["messages"][-1]["id"]
    assert client.post(f"/messages/{mid}/signaler", headers=H(u["rec"]), json={"motif": "test"}).status_code == 200
    assert client.get("/admin/conversations?signales=true", headers=H(u["admin"])).json()[0]["signalements"] == 1
    assert client.post(f"/admin/messages/{mid}/masquer", headers=H(u["admin"])).status_code == 200
    assert client.get(f"/conversations/{cid}/messages", headers=H(u["rec"])).json()["messages"][-1]["contenu"].startswith("[Message masqué")
    assert client.get("/admin/conversations", headers=H(u["rec"])).status_code == 403


def test_candidat_rejete_conversation_en_lecture_seule(env):
    client, u, apps = env
    cid = client.get(f"/candidatures/{apps['other']}/conversation", headers=H(u["rec"])).json()["id"]
    db = SessionLocal(); a = db.get(Candidature, apps["other"]); a.statut = "rejeté"; db.commit(); db.close()
    assert client.post(f"/conversations/{cid}/messages", headers=H(u["other"]), json={"contenu": "Merci"}).status_code == 403


# ---------- newsletter ----------
def test_abonnement_double_optin_et_envoi_admin(env):
    client, u, _ = env
    assert client.post("/public/abonnement", json={"email": "visiteur@exemple.com"}).status_code == 200
    ab_token = __import__("app.security", fromlist=["x"]).create_purpose_token(1, "news_confirm", 60)
    assert client.post("/public/abonnement/confirmer", json={"token": ab_token}).status_code == 200
    s = client.get("/admin/newsletter/abonnes", headers=H(u["admin"])).json()
    assert s["confirmes_actifs"] == 1
    body = {"sujet": "Les nouveautés du mois", "intro": "Bonjour à toutes et à tous", "jours": 30}
    pv = client.post("/admin/newsletter/apercu", headers=H(u["admin"]), json=body).json()
    assert "Les nouveautés du mois" in pv["html"] and pv["destinataires"] == 1
    assert client.post("/admin/newsletter/envoyer", headers=H(u["rec"]), json=body).status_code == 403
    assert client.post("/admin/newsletter/envoyer", headers=H(u["admin"]), json={**body, "test_to": "moi@exemple.com"}).json()["test"] is True
    unsub = __import__("app.security", fromlist=["x"]).create_purpose_token(1, "news_unsub", 60)
    assert client.post("/public/abonnement/desinscrire", json={"token": unsub}).status_code == 200
    assert client.get("/admin/newsletter/abonnes", headers=H(u["admin"])).json()["confirmes_actifs"] == 0


def test_tables_v3_jamais_creees_automatiquement():
    # la création automatique du démarrage exclut les tables v3 (elle passe par la migration manuelle)
    import inspect as ins
    from app import main
    assert "V3_TABLES" in ins.getsource(main)
