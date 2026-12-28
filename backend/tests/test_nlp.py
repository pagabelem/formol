import random

from app import synthetic, taxonomy
from app.services import nlp

CV = """Yassine El Idrissi
Développeur Backend Python
yassine@mail.com | +212 6 12 34 56 78

COMPÉTENCES
Python, FastAPI, Postgres, Docker, Git

EXPÉRIENCE PROFESSIONNELLE
Développeur Backend - Capgemini
03/2021 - 03/2024
• APIs REST

Stagiaire Data | OCP Group  juin 2020 - déc. 2020

FORMATION
Master Ingénierie Logicielle - ENSIAS 2020

LANGUES
Français (courant), Anglais B2
"""


def test_champs_simples():
    r = nlp.extract_rules(CV)
    assert r["nom"] == "Yassine El Idrissi"
    assert r["email"] == "yassine@mail.com"
    assert r["telephone"].startswith("+212")


def test_competences_normalisees():
    names = {s["nom"] for s in nlp.extract_rules(CV)["competences"]}
    assert {"Python", "FastAPI", "PostgreSQL", "Docker", "Git"} <= names      # 'Postgres' -> 'PostgreSQL'


def test_mots_courants_ne_sont_pas_des_competences():
    names = {s["nom"] for s in taxonomy.find_skills("the rest of the team will express a tableau de bord")}
    assert not names


def test_experiences_et_duree():
    r = nlp.extract_rules(CV)
    assert len(r["experiences"]) == 2
    assert r["experiences"][0]["poste"] == "Développeur Backend"
    assert r["experiences"][0]["duree_mois"] == 36
    assert r["annees_experience"] == 3.5


def test_chevauchements_fusionnes():
    assert nlp.total_years([((2020, 1), (2022, 1)), ((2021, 1), (2023, 1))]) == 3.0


def test_formations_langues():
    r = nlp.extract_rules(CV)
    assert r["formations"][0]["annee"] == 2020
    assert {"langue": "Anglais", "niveau": "B2"} in r["langues"]


def test_precision_competences_sur_20_cv_annotes():
    """Critère d'acceptation F4 : >= 80 % (jeu synthétique : borne haute ; à confirmer sur de vrais CV annotés)."""
    rng, tp, fp = random.Random(3), 0, 0
    for _ in range(20):
        cv = synthetic.make_cv(rng)
        found = {s["nom"] for s in nlp.extract_rules(cv["text"])["competences"]}
        tp += len(found & set(cv["skills"]))
        fp += len(found - set(cv["skills"]))
    assert tp / (tp + fp) >= 0.8
