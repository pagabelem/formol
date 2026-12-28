"""CV en ligne : validation stricte du contenu, assainissement du HTML (anti-XSS) et conversion en texte pour l'analyse NLP."""
import re
import uuid
from html import escape
from html.parser import HTMLParser

from ..textutils import norm

ALLOWED = {"p", "br", "strong", "b", "em", "i", "u", "s", "ul", "ol", "li", "h1", "h2", "h3", "h4", "blockquote", "a", "span", "mark", "hr", "code", "pre"}
VOID = {"br", "hr"}
SKIP = {"script", "style", "iframe", "object", "embed", "svg", "math"}
COLOR_RX = re.compile(r"^(#[0-9a-fA-F]{3,8}|rgba?\([\d\s.,%]+\)|[a-zA-Z]{3,20})$")
HEX_RX = re.compile(r"^#[0-9a-fA-F]{6}$")
AVATAR_RX = re.compile(r"^/media/avatars/[a-f0-9]{32}\.(jpg|png|webp)$")

TEMPLATES = ("cabinet", "sobre", "moderne", "carte", "encre")
FONTS = ("sans", "serif", "mono", "display")
STYLES = ("plain", "card", "bordered", "ribbon", "tint")


def _style(value: str) -> str:
    out = []
    for decl in value.split(";"):
        k, _, v = decl.partition(":")
        k, v = k.strip().lower(), v.strip()
        if k in ("color", "background-color") and COLOR_RX.match(v):
            out.append(f"{k}:{v}")
        elif k == "text-align" and v in ("left", "center", "right", "justify"):
            out.append(f"{k}:{v}")
    return ";".join(out)


class _Sanitizer(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.stack, self.skip = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in SKIP:
            self.skip += 1
            return
        if tag not in ALLOWED or self.skip:
            return
        keep = []
        for k, v in attrs:
            v = v or ""
            if k == "href" and tag == "a" and re.match(r"^(https?://|mailto:)", v.strip(), re.I):
                keep.append(f'href="{escape(v.strip(), quote=True)}" rel="noopener noreferrer" target="_blank"')
            elif k == "style" and (st := _style(v)):
                keep.append(f'style="{escape(st, quote=True)}"')
        self.out.append(f"<{tag}{' ' + ' '.join(keep) if keep else ''}>")
        if tag not in VOID:
            self.stack.append(tag)

    def handle_endtag(self, tag):
        if tag in SKIP:
            self.skip = max(0, self.skip - 1)
            return
        if tag in self.stack and not self.skip:
            while self.stack:
                t = self.stack.pop()
                self.out.append(f"</{t}>")
                if t == tag:
                    break

    def handle_data(self, data):
        if not self.skip:
            self.out.append(escape(data))

    def result(self):
        while self.stack:
            self.out.append(f"</{self.stack.pop()}>")
        return "".join(self.out)


def sanitize_html(html: str) -> str:
    s = _Sanitizer()
    s.feed(html[:20000])
    s.close()
    return s.result()


class _Text(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []

    def handle_starttag(self, tag, attrs):
        if tag == "li":
            self.parts.append("\n• ")
        elif tag in ("p", "div", "br", "h1", "h2", "h3", "h4", "blockquote", "ul", "ol", "hr"):
            self.parts.append("\n")

    def handle_data(self, data):
        self.parts.append(data)


def html_to_text(html: str) -> str:
    t = _Text()
    t.feed(html)
    return re.sub(r"\n{3,}", "\n\n", "".join(t.parts)).strip()


def _hex(v, default=""):
    return v if isinstance(v, str) and HEX_RX.match(v) else default


def _int(v, lo, hi, default):
    try:
        return max(lo, min(hi, int(v)))
    except (TypeError, ValueError):
        return default


def _str(v, n):
    return str(v or "")[:n].strip()


def clean_content(raw: dict) -> dict:
    """Ne garde que des valeurs connues et sûres : le client ne peut injecter ni HTML, ni CSS, ni URL arbitraires."""
    t, h = raw.get("theme") or {}, raw.get("header") or {}
    theme = {
        "template": t.get("template") if t.get("template") in TEMPLATES else "cabinet",
        "accent": _hex(t.get("accent"), "#5B3DF5"), "textColor": _hex(t.get("textColor"), "#16122B"), "headingColor": _hex(t.get("headingColor"), ""),
        "pageBg": _hex(t.get("pageBg"), "#FFFFFF"), "sectionBg": _hex(t.get("sectionBg"), ""),
        "font": t.get("font") if t.get("font") in FONTS else "sans",
        "sectionStyle": t.get("sectionStyle") if t.get("sectionStyle") in STYLES else "plain",
        "radius": _int(t.get("radius"), 0, 32, 14), "borderColor": _hex(t.get("borderColor"), "#E3DFF2"), "borderWidth": _int(t.get("borderWidth"), 0, 6, 1),
        "density": t.get("density") if t.get("density") in ("compact", "normal", "airy") else "normal",
        "photoShape": t.get("photoShape") if t.get("photoShape") in ("round", "square", "rounded") else "round",
    }
    photo = h.get("photo") if isinstance(h.get("photo"), str) and AVATAR_RX.match(h.get("photo")) else ""
    header = {k: _str(h.get(k), 160) for k in ("nom", "titre", "email", "telephone", "ville")}
    header["liens"] = [_str(x, 200) for x in (h.get("liens") or [])[:5] if isinstance(x, str) and x.strip()]
    header["photo"] = photo
    sections = []
    for s in (raw.get("sections") or [])[:20]:
        if not isinstance(s, dict):
            continue
        st = s.get("style") or {}
        sections.append({
            "id": re.sub(r"[^a-zA-Z0-9_-]", "", str(s.get("id") or uuid.uuid4().hex[:8]))[:24],
            "titre": _str(s.get("titre"), 80) or "Section",
            "html": sanitize_html(str(s.get("html") or "")),
            "colonne": "side" if s.get("colonne") == "side" else "main",
            "style": {"bg": _hex(st.get("bg")), "border": _hex(st.get("border")), "color": _hex(st.get("color")),
                      "card": st.get("card") if isinstance(st.get("card"), bool) else None},
        })
    return {"version": 1, "mode": "designer" if raw.get("mode") == "designer" else "simple", "theme": theme, "header": header, "sections": sections}


def heading_for(title: str) -> str:
    """Titre libre choisi par le candidat -> titre standard reconnu par l'analyseur NLP (le visuel garde le titre libre)."""
    n = norm(title)
    if any(k in n for k in ("experience", "stage", "parcours pro", "emploi")):
        return "Expérience professionnelle"
    if any(k in n for k in ("formation", "etude", "diplome", "education", "cursus")):
        return "Formation"
    if "langue" in n:
        return "Langues"
    if any(k in n for k in ("competence", "skills", "outils", "technologies")):
        return "Compétences"
    if any(k in n for k in ("profil", "resume", "objectif", "a propos")):
        return "Profil"
    return "Autres"


def to_text(content: dict) -> str:
    h = content["header"]
    lines = [h["nom"], h["titre"], " | ".join(x for x in (h["email"], h["telephone"], h["ville"], *h["liens"]) if x), ""]
    for s in content["sections"]:
        lines += [heading_for(s["titre"]), html_to_text(s["html"]), ""]
    return "\n".join(lines).strip()


# ---------- import d'un CV existant dans l'éditeur ----------
def _my(iso: str) -> str:
    """'2021-03' -> '03/2021'."""
    m = re.match(r"^(\d{4})-(\d{2})$", iso or "")
    return f"{m.group(2)}/{m.group(1)}" if m else (iso or "")


def _sec(titre: str, html: str, colonne: str = "main") -> dict:
    return {"id": uuid.uuid4().hex[:8], "titre": titre, "html": html, "colonne": colonne, "style": {}}


def from_extracted(data: dict, raw_text: str, profile: dict | None = None) -> dict:
    """Transforme l'analyse d'un CV (règles, NER, LLM) en brouillon de CV en ligne. Rien n'est enregistré :
    le candidat relit, corrige et choisit un modèle avant de sauvegarder (le fichier d'origine n'est jamais modifié)."""
    profile = profile or {}
    exps = data.get("experiences") or []
    e = lambda x: escape(str(x or ""))
    header = {"nom": data.get("nom") or profile.get("nom", ""), "titre": profile.get("titre") or (exps[0]["poste"] if exps else ""),
              "email": data.get("email") or profile.get("email", ""), "telephone": data.get("telephone") or profile.get("telephone", ""),
              "ville": profile.get("ville", ""), "liens": data.get("liens") or [], "photo": ""}

    jobs = []
    for x in exps:
        end = "Aujourd'hui" if x.get("en_cours") else _my(x.get("fin"))
        dates = f"{_my(x.get('debut'))} – {end}" if x.get("debut") else ""
        jobs.append(f"<p><strong>{e(x.get('poste'))}</strong>{', ' + e(x.get('entreprise')) if x.get('entreprise') else ''}"
                    f"{'<br><em>' + e(dates) + '</em>' if dates else ''}</p>" + (f"<p>{e(x.get('description'))}</p>" if x.get("description") else ""))
    formations = "".join(f"<li><strong>{e(f.get('diplome'))}</strong>{', ' + e(f.get('etablissement')) if f.get('etablissement') else ''}"
                         f"{' (' + str(f['annee']) + ')' if f.get('annee') else ''}</li>" for f in data.get("formations") or [])
    by_cat: dict = {}
    for s in data.get("competences") or []:
        by_cat.setdefault(s.get("categorie") or "Autres", []).append(s["nom"])
    skills = "".join(f"<p><strong>{e(c)}</strong> : {e(', '.join(names))}</p>" for c, names in by_cat.items())
    langs = "".join(f"<li>{e(l.get('langue'))}{' (' + e(l['niveau']) + ')' if l.get('niveau') else ''}</li>" for l in data.get("langues") or [])

    sections = [_sec("Profil", f"<p>{e(data.get('resume'))}</p>" if data.get("resume") else ""),
                _sec("Expérience professionnelle", "".join(jobs)),
                _sec("Formation", f"<ul>{formations}</ul>" if formations else ""),
                _sec("Compétences", skills, "side"),
                _sec("Langues", f"<ul>{langs}</ul>" if langs else "", "side")]
    if not exps and not formations:     # extraction pauvre : on garde tout le texte plutôt que de perdre l'information
        body = "".join(f"<p>{e(line)}</p>" for line in raw_text.splitlines() if line.strip())
        sections.append(_sec("Contenu du CV importé", body))
    return clean_content({"mode": "simple", "header": header, "sections": sections})


# ---------- import SANS PERTE : on reprend le texte complet, section par section ----------
from . import nlp  # noqa: E402  (import tardif : nlp n'a pas besoin de ce module)

BULLET_RX = re.compile(r"^\s*(?:[•●▪◦·∙‣⁃■□✓✔►▶→*]|[-–—](?=\s)|\d{1,2}[.)](?=\s))\s*")
PAGE_NO_RX = re.compile(r"^(page\s*)?\d{1,2}\s*(/|sur|of)\s*\d{1,2}$|^page\s*\d{1,2}$", re.I)
SIDE_WORDS = ("competence", "langue", "interet", "loisir", "hobbies", "soft", "qualite", "comportement", "atout", "outil", "certif")
EXTRA_HEADS = {"profil professionnel", "presentation", "resume professionnel", "formation academique", "parcours", "experience", "stages professionnels",
               "competences techniques", "competences informatiques", "competences cles", "langues parlees", "centres d'interet", "vie associative et benevolat"}


def _heading(line: str, idx: int) -> str | None:
    """Reconnaît un titre de section : liste connue, sinon ligne courte toute en majuscules (jamais dans les 4 premières lignes : c'est le nom)."""
    t = line.strip()
    cleaned = re.sub(r"\s+", " ", norm(re.sub(r"[^\w\s']", " ", t))).strip()
    if not cleaned or len(cleaned) > 45:
        return None
    if cleaned in nlp.HEAD_LOOKUP or cleaned in EXTRA_HEADS:
        return t.strip(" :-–—•*#_").capitalize() if t.isupper() else t.strip(" :-–—•*#_")
    letters = re.sub(r"[^A-Za-zÀ-ÿ]", "", t)
    if (idx >= 4 and t.isupper() and len(letters) >= 4 and len(t.split()) <= 5 and not re.search(r"[\d|@]| [-–] |[.,;]$", t)):
        return t.strip(" :-–—•*#_").capitalize()
    return None


def lines_to_html(lines: list[str]) -> str:
    """Texte brut -> HTML propre : listes à puces reconstruites, lignes coupées par la mise en page recollées, lignes datées mises en gras."""
    out, ul, para = [], [], []
    last_len = 0         # longueur de la dernière ligne physique : une ligne « pleine » est probablement coupée par la mise en page
    esc = lambda x: escape(x)

    def flush():
        if ul:
            out.append("<ul>" + "".join(f"<li>{esc(i)}</li>" for i in ul) + "</ul>")
            ul.clear()
        if para:
            out.append("<p>" + esc(" ".join(para)) + "</p>")
            para.clear()

    for raw in lines:
        line = raw.strip()
        if not line:
            flush()
            continue
        m = BULLET_RX.match(line)
        if m and line[m.end():].strip():
            if para:
                flush()
            ul.append(line[m.end():].strip())
            last_len = len(line)
            continue
        elif ul and not nlp.RANGE_RX.search(line) and (line[0].islower() or (last_len >= 55 and ul[-1][-1:] not in ".;:!?")):   # suite d'une puce coupée par la mise en page
            ul[-1] += " " + line
            last_len = len(line)
            continue
        elif nlp.RANGE_RX.search(line) and len(line) <= 120:   # ligne d'intitulé daté : poste, entreprise, période
            flush()
            out.append(f"<p><strong>{esc(line)}</strong></p>")
            last_len = 0
            continue
        elif para and (line[0].islower() or (para[-1][-1:] not in ".:;!?)" and last_len >= 55)):
            para.append(line)
        else:
            flush()
            para.append(line)
        last_len = len(line)
    flush()
    return "".join(out)


def import_from_text(text: str, profile: dict | None = None, photo: str = "") -> dict:
    """Convertit le texte COMPLET d'un CV (3 ou 4 pages comprises) en brouillon d'éditeur : chaque ligne du CV se retrouve dans une section.
    Seuls sont retirés : numéros de page et répétitions des lignes d'en-tête sur chaque page."""
    profile = profile or {}
    all_lines = [l.rstrip() for l in text.splitlines()]
    first = [l for l in all_lines if l.strip()][:20]
    name = nlp.detect_name(first, text, limit=20)
    emails, phones, links = nlp.EMAIL_RX.findall(text), nlp.detect_phone("\n".join(first)), [m.group() for m in nlp.LINK_RX.finditer(text)]

    # 1) découpage en sections, lignes conservées telles quelles
    sections: list[list] = [["", []]]
    idx = 0
    for line in all_lines:
        if not line.strip():
            sections[-1][1].append("")
            continue
        if PAGE_NO_RX.match(line.strip()):
            idx += 1
            continue
        h = _heading(line, idx)
        idx += 1
        if h:
            sections.append([h, []])
        else:
            sections[-1][1].append(line)
    intro = sections.pop(0)[1]

    # 2) en-tête : nom, titre, contacts ; le reste de l'introduction devient la section Profil
    # le titre professionnel est la ligne qui suit le nom, où qu'il se trouve (un CV en colonnes place souvent le nom APRÈS la colonne latérale)
    title = ""
    non_empty = [l.strip() for l in all_lines if l.strip()]
    for i, l in enumerate(non_empty[:-1]):
        if name and norm(l) == norm(name):
            c = non_empty[i + 1]
            if (len(c) <= 90 and not nlp.RANGE_RX.search(c) and not c.endswith(".") and not _heading(c, 99)
                    and not (nlp.EMAIL_RX.search(c) or nlp.LINK_RX.search(c) or nlp.PHONE_RX.search(c))):
                title = c
            break
    seen = ({norm(name)} if name else set()) | ({norm(title)} if title else set())
    rest, city = [], ""
    for line in intro:
        t = line.strip()
        if not t:
            rest.append("")
            continue
        n = norm(t)
        is_contact = bool(nlp.EMAIL_RX.search(t) or nlp.LINK_RX.search(t) or (nlp.PHONE_RX.search(t) and len(t) < 90))
        if n in seen:
            continue
        if name and n == norm(name):
            continue
        if not title and not is_contact and len(t) <= 90 and not nlp.RANGE_RX.search(t) and not t.endswith("."):
            title = t
            seen.add(n)
            continue
        if is_contact:
            seen.add(n)
            for piece in re.split(r"\s*[|•·—]\s*", nlp.LINK_RX.sub("", nlp.EMAIL_RX.sub("", t))):      # ce qui reste d'une ligne de contact (ville, adresse) n'est pas perdu
                piece = piece.strip(" ,;:")
                if piece and not nlp.PHONE_RX.search(piece) and len(piece) <= 60 and not city:
                    city = piece
            continue
        rest.append(t)

    # 3) sections finales (titres identiques fusionnés : un titre répété à chaque page ne crée pas de doublon)
    merged: dict[str, dict] = {}
    if any(l.strip() for l in rest):
        merged["profil"] = {"titre": "Profil", "lines": rest}
    for titre, lines in sections:
        key = norm(re.sub(r"[^\w\s']", " ", titre)).strip()
        key = "profil" if key in ("profil professionnel", "presentation", "resume professionnel", "a propos", "about me") else key
        body = [l for l in lines if norm(l.strip()) not in seen or not l.strip()]
        if key in merged:
            merged[key]["lines"] += [""] + body
        else:
            merged[key] = {"titre": titre, "lines": body}
    built = []
    for key, sec in merged.items():
        html = lines_to_html(sec["lines"])
        if html:
            built.append(_sec(sec["titre"], html, "side" if any(w in key for w in SIDE_WORDS) else "main"))
    if not built:      # aucun titre trouvé : tout le texte est conservé
        built = [_sec("Contenu du CV", lines_to_html(all_lines))]
    if len(built) > 18:    # garde-fou : les sections excédentaires sont regroupées, rien n'est supprimé
        extra = built[17:]
        built = built[:17] + [_sec("Autres informations", "".join(f"<h3>{escape(s['titre'])}</h3>{s['html']}" for s in extra))]

    header = {"nom": name or profile.get("nom", ""), "titre": title or profile.get("titre", ""), "email": emails[0] if emails else profile.get("email", ""),
              "telephone": phones or profile.get("telephone", ""), "ville": profile.get("ville", "") or city, "liens": links[:3], "photo": photo}
    return clean_content({"mode": "simple", "header": header, "sections": built})
