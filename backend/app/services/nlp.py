"""Extraction structurée d'un CV : règles + regex, NER spaCy optionnel, taxonomie de compétences."""
import re
from datetime import date
from functools import lru_cache

from .. import taxonomy
from ..textutils import norm

MONTHS = {
    "janv": 1, "jan": 1, "fevr": 2, "fev": 2, "feb": 2, "mars": 3, "mar": 3, "avr": 4, "apr": 4, "mai": 5, "may": 5,
    "juin": 6, "jun": 6, "juil": 7, "jul": 7, "aout": 8, "aug": 8, "sept": 9, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
}
PRESENT = ("present", "aujourd", "actuel", "ce jour", "now", "en cours", "current")

EMAIL_RX = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
PHONE_RX = re.compile(r"(?<!\d)(?:\+|00)?\d[\d .\-()]{8,16}\d(?!\d)")
LINK_RX = re.compile(r"(?:https?://)?(?:www\.)?(?:linkedin\.com|github\.com|gitlab\.com)/[\w\-./]+", re.I)
DATE_P = r"(?:(?:\d{1,2}\s*[/.\-]\s*|[A-Za-zÀ-ÿ]{3,9}\.?\s+)?(?:19|20)\d{2})"
RANGE_RX = re.compile(
    rf"({DATE_P})\s*(?:-|–|—|→|à|to|au|jusqu['’]à)\s*({DATE_P}|pr[ée]sent|aujourd['’]hui|actuel(?:lement)?|ce jour|now|en cours|current)", re.I)
YEAR_RX = re.compile(r"(?:19|20)\d{2}")

HEADS = {
    "competences": ["competences", "competences techniques", "skills", "technical skills", "technologies", "outils", "competences cles", "stack technique"],
    "experiences": ["stages", "stage", "experience", "experiences", "experiences professionnelles et stages", "stages et projets", "experiences professionnelles", "experience professionnelle", "parcours professionnel", "work experience", "professional experience", "employment history", "stages et experiences"],
    "formations": ["formation", "formations", "education", "etudes", "parcours academique", "diplomes", "formation et diplomes"],
    "langues": ["langues", "languages", "langue"],
    "profil": ["profil", "summary", "a propos", "about", "about me", "objectif", "resume", "profil professionnel"],
    "autres": ["projets", "projects", "projets personnels", "projets academiques", "certifications", "certificats", "centres d'interet", "centres d'interets", "loisirs", "hobbies",
               "interests", "references", "publications", "benevolat", "vie associative", "activites extra professionnelles", "distinctions", "recompenses", "prix", "atouts",
               "qualites", "soft skills", "competences comportementales", "autres", "divers", "informations complementaires", "informations personnelles", "contact", "coordonnees"],
}
HEAD_LOOKUP = {name: key for key, names in HEADS.items() for name in names}

DIPLOMA_RX = re.compile(r"\b(master|licence|bachelor|ing[ée]nieur|doctorat|phd|mba|dut|bts|bac\s*\+\s*\d|cycle|dipl[oô]me|deug|m1|m2|l3|msc|bsc|baccalaur[ée]at)\b", re.I)
LANGS = {"francais": "Français", "french": "Français", "anglais": "Anglais", "english": "Anglais", "arabe": "Arabe", "arabic": "Arabe",
         "espagnol": "Espagnol", "spanish": "Espagnol", "allemand": "Allemand", "german": "Allemand", "italien": "Italien", "italian": "Italien",
         "amazigh": "Amazigh", "portugais": "Portugais", "chinois": "Chinois", "turc": "Turc"}
LEVEL_RX = re.compile(r"\b([abc][12]|natif|native|maternelle|bilingue|courant|fluent|interm[ée]diaire|intermediate|notions|scolaire|professionnel|avanc[ée])\b", re.I)
JOB_WORDS = {"developpeur", "ingenieur", "engineer", "developer", "data", "stagiaire", "consultant", "manager", "analyste", "architecte", "chef", "designer", "full", "stack", "scientist"}


# ---------- dates ----------
def parse_date(tok: str):
    t = norm(tok)
    if any(t.startswith(p) for p in PRESENT):
        today = date.today()
        return today.year, today.month
    ym = YEAR_RX.search(t)
    if not ym:
        return None
    year, month = int(ym.group()), 1
    mnum = re.match(r"\s*(\d{1,2})\s*[/.\-]", t)
    if mnum and 1 <= int(mnum.group(1)) <= 12:
        month = int(mnum.group(1))
    else:
        w = re.match(r"\s*([a-z]{3,9})", t)
        if w:
            word = w.group(1)
            month = MONTHS.get(word) or MONTHS.get(word[:4]) or MONTHS.get(word[:3]) or 1
    return year, month


def months_between(a, b) -> int:
    return max(1, (b[0] * 12 + b[1]) - (a[0] * 12 + a[1]))


def total_years(periods) -> float:
    """Années d'expérience cumulées, chevauchements fusionnés."""
    spans = sorted((s[0] * 12 + s[1], e[0] * 12 + e[1]) for s, e in periods if s and e and e >= s)
    total, cur_s, cur_e = 0, None, None
    for s, e in spans:
        if cur_e is None or s > cur_e:
            if cur_e is not None:
                total += cur_e - cur_s
            cur_s, cur_e = s, e
        else:
            cur_e = max(cur_e, e)
    if cur_e is not None:
        total += cur_e - cur_s
    return round(total / 12, 1)


# ---------- spaCy (optionnel) ----------
@lru_cache(maxsize=1)
def _spacy():
    try:
        import spacy
        return spacy.load("fr_core_news_md")
    except Exception:
        return None


def _entities(text: str, label: str) -> list[str]:
    nlp = _spacy()
    if not nlp:
        return []
    doc = nlp(text[:3000])
    return [e.text for e in doc.ents if e.label_ == label]


# ---------- sections ----------
def split_sections(text: str) -> dict[str, list[str]]:
    sections = {"entete": []}
    cur = "entete"
    for raw in text.splitlines():
        line = raw.strip()
        cleaned = norm(re.sub(r"[^\w\s']", " ", line)).strip()
        cleaned = re.sub(r"\s+", " ", cleaned)
        if cleaned and len(cleaned) <= 38 and cleaned in HEAD_LOOKUP:
            cur = HEAD_LOOKUP[cleaned]
            sections.setdefault(cur, [])
            continue
        sections.setdefault(cur, []).append(line)
    return sections


# ---------- champs simples ----------
def detect_name(head_lines: list[str], full_text: str, limit: int = 6) -> str:
    for line in head_lines[:limit]:
        l = line.strip()
        if not l or re.search(r"[\d@:/,]|http", l) or norm(l) in ("curriculum vitae", "cv", "resume", "profil") or norm(re.sub(r"[^\w\s']", " ", l)).strip() in HEAD_LOOKUP:
            continue
        toks = l.replace(",", " ").split()
        if 2 <= len(toks) <= 4 and all(re.fullmatch(r"[A-Za-zÀ-ÿ'’\-.]+", t) for t in toks) and not any(norm(t) in JOB_WORDS for t in toks):
            return l.title() if l.isupper() else l
    persons = _entities(full_text, "PER")
    return persons[0] if persons else ""


def detect_phone(text: str) -> str:
    for m in PHONE_RX.finditer(text):
        digits = re.sub(r"\D", "", m.group())
        if 9 <= len(digits) <= 14 and not YEAR_RX.fullmatch(digits[:4]) or 9 <= len(digits) <= 14 and " " in m.group():
            return m.group().strip()
    return ""


def split_poste_entreprise(head: str) -> tuple[str, str]:
    head = head.strip(" -–—|,;:()·•*\t")
    parts = re.split(r"\s+(?:chez|at|@)\s+", head, maxsplit=1, flags=re.I)
    if len(parts) == 1:
        parts = re.split(r"\s+[-–—|]\s+|\s*\|\s*", head, maxsplit=1)
    if len(parts) == 1:
        parts = re.split(r",\s+", head, maxsplit=1)
    return parts[0].strip(), (parts[1].strip() if len(parts) > 1 else "")


def parse_experiences(lines: list[str]) -> list[dict]:
    exps, cur, pending = [], None, []
    for line in lines:
        if not line:
            continue
        m = RANGE_RX.search(line)
        if m:
            head = (line[:m.start()] + " " + line[m.end():]).strip(" -–—|,;:()·•*")
            if not head:
                if cur and cur["_desc"]:
                    head = cur["_desc"].pop()
                elif pending:
                    head = pending.pop()
            poste, entreprise = split_poste_entreprise(head)
            start, end = parse_date(m.group(1)), parse_date(m.group(2))
            cur = {"poste": poste, "entreprise": entreprise, "debut": f"{start[0]}-{start[1]:02d}" if start else "",
                   "fin": f"{end[0]}-{end[1]:02d}" if end else "", "en_cours": bool(m.group(2) and norm(m.group(2)).startswith(PRESENT)),
                   "duree_mois": months_between(start, end) if start and end else 0, "_desc": [], "_p": (start, end)}
            exps.append(cur)
        elif cur is not None:
            cur["_desc"].append(line.lstrip("•-–*· "))
        else:
            pending.append(line)
    for e in exps:
        e["description"] = " ".join(e.pop("_desc"))[:1500]
    return exps


def parse_formations(lines: list[str]) -> list[dict]:
    out = []
    for i, line in enumerate(lines):
        if not line or not DIPLOMA_RX.search(line):
            continue
        years = YEAR_RX.findall(line)
        annee = int(re.findall(r"(?:19|20)\d{2}", line)[-1]) if years else None
        clean = RANGE_RX.sub("", line)
        clean = YEAR_RX.sub("", clean).strip(" -–—|,;:()·•*")
        diplome, etab = split_poste_entreprise(clean)
        if not etab and i + 1 < len(lines) and lines[i + 1] and not DIPLOMA_RX.search(lines[i + 1]) and len(lines[i + 1]) < 80:
            etab = YEAR_RX.sub("", lines[i + 1]).strip(" -–—|,;:()·•*")
        out.append({"diplome": diplome, "etablissement": etab, "annee": annee})
    return out


def parse_langues(text: str) -> list[dict]:
    found, t = {}, norm(text)
    for key, label in LANGS.items():
        m = re.search(rf"\b{key}\b([^\n,;|]{{0,28}})", t)
        if m and label not in found:
            lv = LEVEL_RX.search(m.group(1))
            found[label] = lv.group(1).upper() if lv else ""
    return [{"langue": k, "niveau": v} for k, v in found.items()]


# ---------- point d'entrée ----------
def extract_rules(text: str) -> dict:
    sections = split_sections(text)
    exps = parse_experiences(sections.get("experiences", []))
    formations = parse_formations(sections.get("formations", []) or [l for l in text.splitlines() if DIPLOMA_RX.search(l)][:6])
    lang_zone = "\n".join(sections.get("langues", [])) or text
    periods = [e.pop("_p") for e in exps]
    links = [m.group() for m in LINK_RX.finditer(text)]
    emails = EMAIL_RX.findall(text)
    return {
        "nom": detect_name(sections["entete"], text),
        "email": emails[0] if emails else "",
        "telephone": detect_phone("\n".join(sections["entete"]) or text),
        "liens": links[:3],
        "resume": " ".join(sections.get("profil", []))[:1200],
        "competences": taxonomy.find_skills(text),
        "experiences": exps,
        "formations": formations,
        "langues": parse_langues(lang_zone),
        "annees_experience": total_years(periods),
    }
