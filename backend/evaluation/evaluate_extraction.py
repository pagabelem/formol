"""Évaluation de l'extraction de compétences (critère F4 : précision >= 80 % sur 20 CV annotés).

Usage (depuis backend/) :
  python -m evaluation.evaluate_extraction                     # 20 CV synthétiques (borne haute, sert de test de non-régression)
  python -m evaluation.evaluate_extraction --dir evaluation/cvs_reels   # vrais CV : x.txt + annotations.json
Format annotations.json : {"x.txt": ["Python", "Docker", ...], ...}   (noms canoniques de la taxonomie)
"""
import argparse
import json
import random
from pathlib import Path

from app import synthetic
from app.services import nlp


def load(dir_):
    if not dir_:
        rng = random.Random(2026)
        return [(c["name"], c["text"], set(c["skills"])) for c in (synthetic.make_cv(rng) for _ in range(20))]
    ann = json.loads((Path(dir_) / "annotations.json").read_text(encoding="utf-8"))
    return [(f, (Path(dir_) / f).read_text(encoding="utf-8"), set(s)) for f, s in ann.items()]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir")
    corpus = load(ap.parse_args().dir)
    tp = fp = fn = 0
    for name, text, gold in corpus:
        found = {s["nom"] for s in nlp.extract_rules(text)["competences"]}
        tp, fp, fn = tp + len(found & gold), fp + len(found - gold), fn + len(gold - found)
        if found != gold:
            print(f"  écart {name}: faux positifs={sorted(found - gold)} oubliés={sorted(gold - found)}")
    p, r = tp / max(1, tp + fp), tp / max(1, tp + fn)
    f1 = 2 * p * r / max(1e-9, p + r)
    print(f"\n{len(corpus)} CV | précision {p:.1%} | rappel {r:.1%} | F1 {f1:.1%} | critère F4 (>= 80 %) : {'OK' if p >= .8 else 'NON ATTEINT'}")


if __name__ == "__main__":
    main()
