"""Import d'un CV existant dans l'éditeur : aucune ligne perdue, photo récupérée, colonnes lues dans le bon ordre."""
import io
import re
import tempfile

from app.services import cvbuilder as cb
from app.services import extraction as ex
from app.textutils import norm

SIDE = [("CONTACT", ["yassine@mail.com", "+212 6 12 34 56 78", "Rabat, Maroc"]), ("COMPETENCES", ["Python, FastAPI", "Docker, Git"]), ("LOISIRS", ["Échecs", "Randonnée"])]
EXPS = [("Développeur Backend - Capgemini Rabat   03/2021 - Présent", ["APIs REST avec FastAPI", "Pipelines CI/CD"]), ("Ingénieur Data - OCP   09/2018 - 02/2021", ["ETL avec Airflow", "Tableaux de bord Power BI"])]
CERT = ["AWS Cloud Practitioner (2022)", "Scrum Master PSM I (2021)"]


def _words(s):
    return set(re.findall(r"[a-z0-9+#@.]{3,}", norm(s)))


def _docx_cv():
    import docx
    from docx.shared import Inches
    from PIL import Image
    buf = io.BytesIO()
    Image.new("RGB", (300, 360), (180, 140, 120)).save(buf, "JPEG")
    buf.seek(0)
    d = docx.Document()
    left, right = d.add_table(rows=1, cols=2).rows[0].cells
    left.paragraphs[0].add_run().add_picture(buf, width=Inches(1.3))
    for t, items in SIDE:
        left.add_paragraph(t)
        [left.add_paragraph(i) for i in items]
    right.paragraphs[0].text = "Yassine El Idrissi"
    for line in ("Développeur Backend Python", "PROFIL", "Ingénieur logiciel avec 8 ans d'expérience.", "EXPÉRIENCE PROFESSIONNELLE"):
        right.add_paragraph(line)
    for t, bl in EXPS:
        right.add_paragraph(t)
        [right.add_paragraph("• " + b) for b in bl]
    for line in ("CERTIFICATIONS", *["• " + c for c in CERT], "RÉFÉRENCES", "Disponibles sur demande"):
        right.add_paragraph(line)
    path = tempfile.mktemp(suffix=".docx")
    d.save(path)
    return path


def _imported_text(draft):
    return " ".join([str(v) for v in draft["header"].values()] + [cb.html_to_text(s["html"]) + " " + s["titre"] for s in draft["sections"]])


def test_aucune_ligne_perdue_docx_en_tableau():
    path = _docx_cv()
    text = ex.extract_text(path, "docx")
    draft = cb.import_from_text(text, {}, "")
    imported = _words(_imported_text(draft))
    missing = [l for l in text.splitlines() if l.strip() and not _words(l) <= imported]
    assert missing == []
    assert draft["header"]["nom"] == "Yassine El Idrissi" and draft["header"]["titre"] == "Développeur Backend Python"
    assert {"Expérience professionnelle", "Certifications", "Références"} <= {s["titre"] for s in draft["sections"]}


def test_photo_du_cv_est_recuperee():
    raw = ex.extract_photo(_docx_cv(), "docx")
    assert raw and raw[:3] == b"\xff\xd8\xff"          # JPEG


def test_puces_et_lignes_datees_structurees():
    html = cb.lines_to_html(["Développeur - Capgemini   03/2021 - Présent", "• Conception d'APIs REST performantes pour un client bancaire avec", "FastAPI et PostgreSQL", "• Pipelines CI/CD", "", "Texte libre."])
    assert "<strong>Développeur - Capgemini" in html and html.count("<li>") == 2 and "FastAPI et PostgreSQL</li>" in html      # puce coupée recollée


def test_gouttiere_deux_colonnes_et_pas_de_faux_positif():
    two = [{"x0": 20 + (i % 5) * 18, "x1": 34 + (i % 5) * 18} for i in range(40)] + [{"x0": 300 + (i % 5) * 40, "x1": 330 + (i % 5) * 40} for i in range(40)]
    assert ex.find_gutter(two, 595) is not None
    one = [{"x0": 40 + (i * 37) % 450, "x1": 70 + (i * 37) % 450} for i in range(120)]
    assert ex.find_gutter(one, 595) is None


def test_pdf_deux_colonnes_ordre_de_lecture():
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.pdfgen import canvas
    except ImportError:
        return
    path = tempfile.mktemp(suffix=".pdf")
    c = canvas.Canvas(path, pagesize=A4)
    W, H = A4
    y = H - 60
    for t, items in SIDE * 3:
        c.setFont("Helvetica-Bold", 11); c.drawString(40, y, t); y -= 16
        for i in items:
            c.setFont("Helvetica", 10); c.drawString(40, y, i); y -= 14
    y = H - 60
    for i in range(34):
        c.setFont("Helvetica", 10); c.drawString(220, y, f"Mission numero {i} realisee chez un client important"); y -= 14
    c.save()
    text = ex.extract_text(path, "pdf")
    assert text.index("LOISIRS") < text.index("Mission numero 0")          # colonne de gauche entière avant la colonne de droite
    assert not any(("Python, FastAPI" in l and "Mission" in l) for l in text.splitlines())   # pas de lignes mélangées
