"""Taxonomie de compétences : normalisation des alias vers un nom canonique."""
import json
import re
from pathlib import Path

from .textutils import norm

_DATA = json.loads((Path(__file__).parent / "data" / "taxonomy.json").read_text(encoding="utf-8"))

SKILLS: dict[str, dict] = {}     # nom canonique -> {categorie, alias}
_ALIAS: dict[str, str] = {}      # alias normalisé -> nom canonique
_PATTERNS: list[tuple[str, re.Pattern]] = []
# Noms trop courants dans la langue : seuls leurs alias sont reconnus dans un texte libre
_BARE_EXCLUDED = {"REST", "Express", "Tableau Software"}

for cat, group in _DATA.items():
    for name, aliases in group.items():
        SKILLS[name] = {"categorie": cat, "alias": aliases}
        terms = {norm(a) for a in aliases}
        if name not in _BARE_EXCLUDED:
            terms.add(norm(name))
        for t in terms | {norm(name)}:
            _ALIAS[t] = name
        pat = "|".join(re.escape(t) for t in sorted(terms, key=len, reverse=True))
        _PATTERNS.append((name, re.compile(rf"(?<![\w+#.])(?:{pat})(?![\w+#])")))


def category_of(name: str) -> str:
    return SKILLS.get(name, {}).get("categorie", "Autre")


def canonical(raw: str) -> str | None:
    """'postgres' -> 'PostgreSQL'. None si la compétence est inconnue de la taxonomie."""
    return _ALIAS.get(norm(raw.strip()))


def find_skills(text: str) -> list[dict]:
    """Détecte toutes les compétences connues dans un texte libre (ordre de la taxonomie)."""
    t = norm(text)
    out = []
    for name, rx in _PATTERNS:
        if rx.search(t):
            out.append({"nom": name, "categorie": category_of(name)})
    return out
