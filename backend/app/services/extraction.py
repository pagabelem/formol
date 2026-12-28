"""Extraction de texte (PDF, DOCX), détection de la photo, validation des fichiers déposés."""
import io
from pathlib import Path

MAX_PAGES = 30          # un CV de 3 ou 4 pages est lu en entier


class ExtractionError(Exception):
    pass


def sniff_type(data: bytes) -> str | None:
    """Type réel d'après les octets magiques (et non l'extension ou le Content-Type déclarés)."""
    if data[:5] == b"%PDF-":
        return "pdf"
    if data[:4] == b"PK\x03\x04" and b"word/" in data[:4000] + data[-4000:]:
        return "docx"
    return None


def kind_from_path(path: str) -> str:
    return "pdf" if str(path).lower().endswith(".pdf") else "docx" if str(path).lower().endswith(".docx") else "txt"


# ---------- PDF : CV en deux colonnes ----------
def find_gutter(words: list[dict], width: float) -> float | None:
    """Cherche une gouttière verticale (bande vide) séparant deux colonnes. Sans cela, le texte de deux colonnes est mélangé ligne à ligne."""
    if len(words) < 40:
        return None
    lo, hi = int(width * 0.18), int(width * 0.82)
    crossing = [0] * (hi - lo + 1)
    for w in words:
        for x in range(max(lo, int(w["x0"])), min(hi, int(w["x1"])) + 1):
            crossing[x - lo] += 1
    tolerance = max(1, int(len(words) * 0.004))
    best, start = None, None
    for i, c in enumerate(crossing + [10 ** 9]):
        if c <= tolerance:
            start = i if start is None else start
        elif start is not None:
            if best is None or (i - 1 - start) > (best[1] - best[0]):
                best = (start, i - 1)
            start = None
    if not best or best[1] - best[0] < 10:
        return None
    gx = lo + (best[0] + best[1]) / 2
    left = sum(1 for w in words if w["x1"] <= gx)
    right = sum(1 for w in words if w["x0"] >= gx)
    # une colonne latérale étroite contient peu de mots : seuil bas, mais pas de faux positif sur un texte à une colonne
    return gx if min(left, right) >= max(12, len(words) * 0.06) else None


def _page_text(page) -> str:
    gx = find_gutter(page.extract_words(), float(page.width))
    if gx:   # colonne de gauche entière, puis colonne de droite : l'ordre de lecture est respecté
        return "\n".join((page.crop((a, 0, b, page.height)).extract_text() or "") for a, b in ((0, gx), (gx, page.width)))
    return page.extract_text() or ""


def _docx_lines(path: str) -> list[str]:
    import docx
    from docx.table import Table
    from docx.text.paragraph import Paragraph
    d = docx.Document(path)
    lines = []
    for child in d.element.body.iterchildren():        # ordre réel du document : paragraphes et tableaux entrelacés
        if child.tag.endswith("}p"):
            lines.append(Paragraph(child, d).text)
        elif child.tag.endswith("}tbl"):
            seen = set()
            for row in Table(child, d).rows:
                for cell in row.cells:
                    if id(cell._tc) in seen:            # cellules fusionnées : une seule fois
                        continue
                    seen.add(id(cell._tc))
                    lines += [p.text for p in cell.paragraphs]
                    lines.append("")
    return lines


def extract_text(path: str, kind: str) -> str:
    if kind == "pdf":
        import pdfplumber
        with pdfplumber.open(path) as pdf:
            text = "\n".join(_page_text(p) for p in pdf.pages[:MAX_PAGES])
    elif kind == "docx":
        text = "\n".join(_docx_lines(path))
    else:
        text = Path(path).read_text(encoding="utf-8", errors="ignore")
    text = "\n".join(line.rstrip() for line in text.replace("\x00", "").splitlines())
    if len(text.strip()) < 50:
        raise ExtractionError("Aucun texte exploitable : le fichier est peut-être un scan (OCR hors périmètre).")
    return text


# ---------- photo ----------
def _to_jpeg(img) -> bytes:
    img = img.convert("RGB")
    img.thumbnail((480, 480))
    out = io.BytesIO()
    img.save(out, "JPEG", quality=88)
    return out.getvalue()


def extract_photo(path: str, kind: str) -> bytes | None:
    """Détecte la photo d'identité du CV : image à peu près carrée, de taille raisonnable, dans le haut de la première page."""
    try:
        if kind == "pdf":
            import pdfplumber
            with pdfplumber.open(path) as pdf:
                page = pdf.pages[0]
                W, H = float(page.width), float(page.height)
                best = None
                for im in page.images:
                    w, h = im["x1"] - im["x0"], im["bottom"] - im["top"]
                    if w < 40 or h < 40 or not 0.55 <= w / h <= 1.8 or (w * h) / (W * H) > 0.25 or im["top"] > H * 0.5:
                        continue
                    if best is None or w * h > best[0]:
                        best = (w * h, im)
                if not best:
                    return None
                im = best[1]
                box = (max(0, im["x0"]), max(0, im["top"]), min(W, im["x1"]), min(H, im["bottom"]))
                return _to_jpeg(page.crop(box).to_image(resolution=200).original)
        if kind == "docx":
            import docx
            from PIL import Image
            d = docx.Document(path)
            for rid in d.element.body.xpath(".//a:blip/@r:embed"):      # images dans l'ordre d'apparition
                blob = d.part.related_parts[rid].blob
                img = Image.open(io.BytesIO(blob))
                if min(img.size) >= 80 and 0.55 <= img.size[0] / img.size[1] <= 1.8:
                    return _to_jpeg(img)
    except Exception:
        return None
    return None
