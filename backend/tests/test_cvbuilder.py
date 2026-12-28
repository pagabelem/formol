from app.services import cvbuilder as cb


def test_assainissement_xss():
    dirty = '<p style="color:#f00;position:fixed" onclick="x()">Salut<script>alert(1)</script><a href="javascript:alert(1)">x</a><img src=x onerror=1></p>'
    out = cb.sanitize_html(dirty)
    for bad in ("script", "onclick", "javascript:", "position", "<img", "onerror"):
        assert bad not in out
    assert 'style="color:#f00"' in out and "Salut" in out


def test_liens_http_conserves():
    assert 'href="https://ok.fr"' in cb.sanitize_html('<a href="https://ok.fr">ok</a>')


def test_contenu_valide_et_themes_restreints():
    c = cb.clean_content({"header": {"nom": "Sara Benali", "photo": "http://evil/x.png"}, "theme": {"accent": "red;}body{x", "template": "zzz", "radius": 999},
                          "sections": [{"titre": "Stage", "html": "<p>ok</p>"}]})
    assert c["theme"]["accent"] == "#5B3DF5" and c["theme"]["template"] == "cabinet" and c["theme"]["radius"] == 32
    assert c["header"]["photo"] == ""


def test_texte_pour_le_nlp_utilise_des_titres_standards():
    from app.services import nlp
    c = cb.clean_content({"header": {"nom": "Sara Benali", "titre": "Dev", "email": "sara@mail.com"}, "sections": [
        {"titre": "Mes stages", "html": "<p>Développeuse - OCP</p><p>03/2021 - 03/2023</p><ul><li>APIs avec FastAPI</li></ul>"},
        {"titre": "Compétences techniques", "html": "<ul><li>Python</li><li>Docker</li></ul>"}]})
    r = nlp.extract_rules(cb.to_text(c))
    assert r["nom"] == "Sara Benali" and len(r["experiences"]) == 1
    assert {"Python", "Docker", "FastAPI"} <= {s["nom"] for s in r["competences"]}


def test_import_dun_cv_existant_conserve_le_contenu():
    from app.services import nlp
    texte = """Yassine El Idrissi
Développeur Backend
yassine@mail.com | +212 6 12 34 56 78

COMPÉTENCES
Python, FastAPI, Postgres, Docker

EXPÉRIENCE PROFESSIONNELLE
Développeur Backend - Capgemini
03/2021 - 03/2024
• APIs REST

FORMATION
Master Ingénierie Logicielle - ENSIAS 2020

LANGUES
Français (courant), Anglais B2
"""
    data = nlp.extract_rules(texte)
    brouillon = cb.from_extracted(data, texte, {})
    assert brouillon["header"]["nom"] == "Yassine El Idrissi" and brouillon["header"]["email"] == "yassine@mail.com"
    assert [s["titre"] for s in brouillon["sections"]][:3] == ["Profil", "Expérience professionnelle", "Formation"]
    # aller-retour : le texte regénéré redonne les mêmes compétences et expériences
    apres = nlp.extract_rules(cb.to_text(brouillon))
    assert {s["nom"] for s in apres["competences"]} == {s["nom"] for s in data["competences"]}
    assert len(apres["experiences"]) == len(data["experiences"]) == 1 and apres["experiences"][0]["duree_mois"] == 36
    assert "<script" not in str(brouillon)


def test_import_cv_pauvre_garde_le_texte_brut():
    brouillon = cb.from_extracted({"experiences": [], "formations": [], "competences": []}, "Ligne un\nLigne deux", {})
    assert any("Ligne deux" in s["html"] for s in brouillon["sections"])
