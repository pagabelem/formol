"""Logique métier des entretiens (Phase C) : disponibilité, fuseaux, heure d'été, machine à états, JWT Jitsi, .ics, messagerie."""
from datetime import datetime, timedelta

import jwt

from app.services import chat_rules, disponibilite as dv, interview_state as st, jitsi, timefmt
from app.services.ics import build_ics

NOW = datetime(2026, 12, 10, 8, 0)                       # jeudi 10 décembre 2026, 08:00 UTC
SEMAINE = [(j, 9 * 60, 12 * 60) for j in range(5)] + [(j, 14 * 60, 18 * 60) for j in range(5)]   # lun-ven 9h-12h et 14h-18h, heure locale
ctx = lambda **kw: dv.Context(**{"tz": "Europe/Paris", "tz_affichage": "Europe/Paris", "regles": SEMAINE, **kw})
mardi_10h_paris = datetime(2026, 12, 15, 9, 0)           # = 10h00 à Paris (hiver, UTC+1)


# ---------- disponibilité ----------
def test_creneau_disponible():
    r = dv.check_slot(ctx(), mardi_10h_paris, 45, NOW)
    assert r["ok"] and r["code"] == "disponible"


def test_hors_disponibilites_midi():
    r = dv.check_slot(ctx(), datetime(2026, 12, 15, 11, 30), 60, NOW)      # 12h30 à Paris
    assert not r["ok"] and r["code"] == "hors_disponibilites"


def test_week_end_hors_disponibilites():
    assert dv.check_slot(ctx(), datetime(2026, 12, 19, 9, 0), 30, NOW)["code"] == "hors_disponibilites"     # samedi


def test_creneau_passe_et_preavis():
    assert dv.check_slot(ctx(), datetime(2026, 12, 9, 9, 0), 30, NOW)["code"] == "passe"
    r = dv.check_slot(ctx(preavis_heures=2), datetime(2026, 12, 10, 9, 0), 30, NOW)         # dans 1 h
    assert r["code"] == "preavis"


def test_chevauchement_candidat_et_creneaux_contigus():
    autre = dv.Busy(mardi_10h_paris + timedelta(minutes=30), mardi_10h_paris + timedelta(minutes=90), "un autre entretien")
    assert dv.check_slot(ctx(occupe_candidat=[autre]), mardi_10h_paris, 45, NOW)["code"] == "conflit_candidat"
    assert dv.check_slot(ctx(occupe_candidat=[autre]), mardi_10h_paris, 30, NOW)["ok"]       # se termine pile quand l'autre commence : OK


def test_chevauchement_recruteur():
    autre = dv.Busy(mardi_10h_paris - timedelta(minutes=15), mardi_10h_paris + timedelta(minutes=15), "un autre entretien")
    r = dv.check_slot(ctx(occupe_recruteurs=[autre]), mardi_10h_paris, 30, NOW)
    assert r["code"] == "conflit_recruteur" and "recruteur" in r["message"]


def test_indisponibilite_datee():
    exc = [(mardi_10h_paris - timedelta(hours=1), mardi_10h_paris + timedelta(hours=1), "rendez-vous médical")]
    r = dv.check_slot(ctx(exceptions=exc), mardi_10h_paris, 30, NOW)
    assert r["code"] == "indisponible" and "rendez-vous médical" in r["message"]


def test_disponibilites_non_declarees():
    assert dv.check_slot(ctx(regles=[]), mardi_10h_paris, 30, NOW)["code"] == "non_declare"
    assert dv.check_slot(ctx(regles=[], exiger_declaration=False), mardi_10h_paris, 30, NOW)["ok"]


def test_heure_dete_les_disponibilites_suivent_lheure_locale():
    lundi_9_10 = dv.Context(tz="Europe/Paris", regles=[(0, 9 * 60, 10 * 60)], tz_affichage="Europe/Paris")
    avant = datetime(2027, 3, 22, 8, 0)      # lundi 22 mars 2027 : CET (UTC+1), 08:00 UTC = 09:00 local
    apres = datetime(2027, 3, 29, 7, 0)      # lundi 29 mars 2027 : CEST (UTC+2), 07:00 UTC = 09:00 local
    tard = datetime(2027, 3, 29, 8, 0)       # 08:00 UTC = 10:00 local : hors de la plage 9h-10h
    n = datetime(2027, 3, 1)
    assert dv.check_slot(lundi_9_10, avant, 60, n)["ok"] and dv.check_slot(lundi_9_10, apres, 60, n)["ok"]
    assert dv.check_slot(lundi_9_10, tard, 60, n)["code"] == "hors_disponibilites"


def test_creneau_a_cheval_sur_minuit():
    soir = dv.Context(tz="UTC", regles=[(0, 22 * 60, 1440)], tz_affichage="UTC")
    lundi = datetime(2026, 12, 14)
    assert dv.check_slot(soir, lundi.replace(hour=23, minute=0), 60, NOW)["ok"]                   # finit à minuit pile
    assert dv.check_slot(soir, lundi.replace(hour=23, minute=30), 60, NOW)["code"] == "hors_disponibilites"


def test_alternatives_proposees_et_valides():
    autre = dv.Busy(mardi_10h_paris, mardi_10h_paris + timedelta(minutes=60), "un autre entretien")
    c = ctx(occupe_candidat=[autre])
    alts = dv.find_alternatives(c, mardi_10h_paris, 45, NOW)
    assert 3 <= len(alts) <= 6
    for a in alts:
        d = datetime.strptime(a["debut_utc"], "%Y-%m-%dT%H:%M:%SZ")
        assert dv.check_slot(c, d, 45, NOW)["ok"]
    per_day = {}
    for a in alts:
        k = a["debut_utc"][:10]; per_day[k] = per_day.get(k, 0) + 1
    assert max(per_day.values()) <= 2


def test_double_reservation_meme_creneau():
    pris = dv.Busy(mardi_10h_paris, mardi_10h_paris + timedelta(minutes=45), "un autre entretien")
    assert dv.check_slot(ctx(occupe_recruteurs=[pris]), mardi_10h_paris, 45, NOW)["code"] == "conflit_recruteur"


# ---------- fuseaux ----------
def test_parse_et_affichage_des_fuseaux():
    assert timefmt.parse_datetime("2026-12-15T10:00", "Europe/Paris") == datetime(2026, 12, 15, 9, 0)
    assert timefmt.parse_datetime("2026-12-15T10:00", "America/New_York") == datetime(2026, 12, 15, 15, 0)
    assert timefmt.parse_datetime("2026-12-15T10:00+00:00", "Asia/Tokyo") == datetime(2026, 12, 15, 10, 0)
    assert timefmt.fmt_dt(datetime(2026, 12, 15, 9, 0), "Europe/Paris") == "mardi 15 décembre 2026 à 10h00 (Europe/Paris)"
    assert timefmt.fmt_dt(datetime(2026, 12, 15, 9, 0), "Asia/Tokyo") == "mardi 15 décembre 2026 à 18h00 (Asia/Tokyo)"


def test_heure_locale_inexistante_refusee_et_ambigue_acceptee():
    try:
        timefmt.parse_datetime("2027-03-28T02:30", "Europe/Paris")
        assert False, "02:30 n'existe pas le jour du passage à l'heure d'été"
    except ValueError as e:
        assert "n'existe pas" in str(e)
    assert timefmt.parse_datetime("2026-10-25T02:30", "Europe/Paris") == datetime(2026, 10, 25, 0, 30)   # heure répétée : première occurrence


# ---------- machine à états ----------
def test_cycle_nominal():
    chemin = [(st.PROPOSE, st.CONFIRME, "candidat"), (st.CONFIRME, st.LIEN, "recruteur"), (st.LIEN, st.EN_COURS, "candidat"), (st.EN_COURS, st.TERMINE, "recruteur"), (st.TERMINE, st.DECISION, "recruteur")]
    for de, vers, role in chemin:
        st.check(de, vers, role)


def test_transitions_interdites():
    for de, vers, role in [(st.PROPOSE, st.LIEN, "recruteur"),            # lien impossible sans confirmation
                           (st.PROPOSE, st.CONFIRME, "recruteur"),         # le recruteur ne répond pas à la place du candidat
                           (st.CONFIRME, st.LIEN, "candidat"),             # le candidat n'envoie pas le lien
                           (st.TERMINE, st.PROPOSE, "recruteur"), (st.ANNULE, st.PROPOSE, "recruteur"),
                           (st.DECISION, st.TERMINE, "recruteur"),         # décision définitive : seul l'admin rouvre
                           (st.DECISION, st.ANNULE, "admin"), (st.PROPOSE, st.TERMINE, "recruteur")]:
        try:
            st.check(de, vers, role); assert False, f"{de}->{vers} ({role}) devrait être refusé"
        except st.TransitionError:
            pass
    st.check(st.DECISION, st.TERMINE, "admin")


def test_etats_actifs_occupent_le_creneau():
    assert set(st.ACTIFS) == {st.PROPOSE, st.CONFIRME, st.LIEN, st.EN_COURS} and st.ANNULE not in st.ACTIFS and st.REFUSE not in st.ACTIFS


# ---------- JWT Jitsi ----------
KW = dict(app_id="emploi-app", secret="s" * 40, sub="meet.jitsi", aud="emploi-app")


def test_jeton_recruteur_moderateur_et_candidat_participant():
    fin = datetime.utcnow() + timedelta(hours=1)
    rec = jwt.decode(jitsi.build_token(room="emploi-x", user_id=1, name="Nadia", moderator=True, window_end=fin, **KW), KW["secret"], algorithms=["HS256"], audience="emploi-app")
    cand = jwt.decode(jitsi.build_token(room="emploi-x", user_id=2, name="Sara", moderator=False, window_end=fin, **KW), KW["secret"], algorithms=["HS256"], audience="emploi-app")
    assert rec["moderator"] is True and rec["context"]["user"]["moderator"] == "true" and rec["context"]["user"]["affiliation"] == "owner"
    assert cand["moderator"] is False and cand["context"]["user"]["moderator"] == "false" and cand["context"]["user"]["affiliation"] == "member"
    for t in (rec, cand):
        assert t["iss"] == "emploi-app" and t["sub"] == "meet.jitsi" and t["room"] == "emploi-x" and t["exp"] - t["nbf"] <= 900 + 10
    assert "email" not in cand["context"]["user"]                         # données minimales


def test_jeton_expire_rapidement_et_signature_requise():
    import time
    expire = jitsi.build_token(room="r", user_id=1, name="x", moderator=False, now=time.time() - 3600, **KW)
    try:
        jwt.decode(expire, KW["secret"], algorithms=["HS256"], audience="emploi-app"); assert False
    except jwt.ExpiredSignatureError:
        pass
    ok = jitsi.build_token(room="r", user_id=1, name="x", moderator=False, **KW)
    try:
        jwt.decode(ok, "autre-secret-" * 4, algorithms=["HS256"], audience="emploi-app"); assert False
    except jwt.InvalidSignatureError:
        pass


def test_jeton_borne_par_la_fin_de_la_fenetre():
    import time
    fin = datetime.utcfromtimestamp(time.time() + 120)
    t = jwt.decode(jitsi.build_token(room="r", user_id=1, name="x", moderator=False, window_end=fin, **KW), KW["secret"], algorithms=["HS256"], audience="emploi-app")
    assert t["exp"] <= int(time.time()) + 121


def test_nom_de_salle_imprevisible_et_unique():
    salles = {jitsi.new_room() for _ in range(200)}
    assert len(salles) == 200 and all(s.startswith("emploi-") and len(s) == len("emploi-") + 36 for s in salles)


def test_fenetre_dacces():
    debut = datetime(2026, 12, 15, 9, 0)
    o, f = jitsi.access_window(debut, 45, early_min=15, margin_min=30)
    assert o == datetime(2026, 12, 15, 8, 45) and f == datetime(2026, 12, 15, 10, 15)


# ---------- .ics ----------
def test_ics():
    ics = build_ics(uid="entretien-7@formol", titre="Entretien, Dev; Python", debut_utc=datetime(2026, 12, 15, 9, 0), duree_min=45, url="https://app/entretiens/7/salle",
                    description="Bonjour é " * 20, stamp=datetime(2026, 12, 1))
    assert ics.startswith("BEGIN:VCALENDAR\r\n") and "DTSTART:20261215T090000Z" in ics and "DTEND:20261215T094500Z" in ics
    assert "SUMMARY:Entretien\\, Dev\\; Python" in ics and "METHOD:REQUEST" in ics and "UID:entretien-7@formol" in ics
    assert all(len(l.encode()) <= 75 for l in ics.split("\r\n"))
    assert "STATUS:CANCELLED" in build_ics(uid="u", titre="t", debut_utc=datetime(2026, 12, 15, 9), duree_min=30, url="u", annule=True)


# ---------- messagerie ----------
def test_seul_recruteur_ou_admin_ouvre():
    assert chat_rules.can_open("recruteur") and chat_rules.can_open("admin") and not chat_rules.can_open("candidat")


def test_regles_de_reponse_du_candidat():
    ok = dict(conv_statut="ouverte", opened_by_role="recruteur", recruiter_messages=1, candidature_statut="entretien")
    assert chat_rules.candidate_can_reply(**ok)[0]
    for override in ({"conv_statut": "cloturee"}, {"opened_by_role": "candidat"}, {"recruiter_messages": 0}, {"candidature_statut": "rejeté"}):
        allowed, why = chat_rules.candidate_can_reply(**{**ok, **override})
        assert not allowed and why


def test_assainissement_des_messages():
    assert chat_rules.sanitize("Bonjour <script>alert(1)</script> <b>vous</b>\x00") == "Bonjour alert(1) vous"
    for bad in ("", "   ", "<b></b>", "x" * 2001):
        try:
            chat_rules.sanitize(bad); assert False
        except ValueError:
            pass


def test_temporisation_des_emails_15_minutes():
    n = datetime(2026, 12, 10, 12, 0)
    assert chat_rules.email_due(None, n) and not chat_rules.email_due(n - timedelta(minutes=14), n) and chat_rules.email_due(n - timedelta(minutes=15), n)
