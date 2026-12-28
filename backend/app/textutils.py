import unicodedata


def strip_accents(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s) if unicodedata.category(c) != "Mn")


def norm(s: str) -> str:
    """Minuscules sans accents : base de toutes les comparaisons de texte."""
    return strip_accents(s).lower().replace("’", "'")
