import random
from types import SimpleNamespace as NS

import pytest

from app import synthetic
from app.services import matching, nlp


def offre(req, opt=(), years=3, titre="Développeur Backend Python", desc="APIs et bases de données"):
    comps = [NS(competence=NS(nom_normalise=n), obligatoire=True) for n in req] + [NS(competence=NS(nom_normalise=n), obligatoire=False) for n in opt]
    return NS(titre=titre, description=desc, competences=comps, experience_min_annees=years)


OFFRE = offre(["Python", "FastAPI", "PostgreSQL", "Docker"], ["Redis"])


def data_for(profile, years):
    cv = synthetic.make_cv(random.Random(11), profile, years)
    return nlp.extract_rules(cv["text"]), cv


def test_poids_somment_a_100():
    assert matching.W_SEM + matching.W_SK + matching.W_EXP == pytest.approx(1.0)
    parfait = matching.score_from({"semantique": 1, "competences": 1, "experience": 1})
    assert parfait == 100.0


def test_classement_coherent():
    bon, _ = data_for("Développeur Backend Python", 5)
    hors_sujet, _ = data_for("Chef de projet digital", 5)
    assert matching.compute(bon, OFFRE)["score"] > matching.compute(hors_sujet, OFFRE)["score"]


def test_explication_competences():
    d = {"competences": [{"nom": "Python"}, {"nom": "Docker"}], "annees_experience": 1, "experiences": [], "formations": [], "resume": ""}
    r = matching.compute(d, OFFRE)
    assert r["competences_presentes"] == ["Python", "Docker"]
    assert r["competences_manquantes"] == ["FastAPI", "PostgreSQL"]
    assert any("Expérience" in f for f in r["points_attention"])


def test_equite_identite_sans_effet_sur_le_score():
    """Le nom, l'email, le téléphone ne doivent jamais influencer le score."""
    d, _ = data_for("Développeur Backend Python", 4)
    a = matching.compute(d, OFFRE)["score"]
    for nom in ("Mohamed Alaoui", "Jessica Martin", "Zhang Wei"):
        d2 = {**d, "nom": nom, "email": "autre@x.fr", "telephone": "0600000000", "liens": []}
        assert matching.compute(d2, OFFRE)["score"] == a


def test_reponderation_sans_recalcul_des_embeddings():
    d, _ = data_for("Développeur Backend Python", 4)
    comp = matching.compute(d, OFFRE)["composantes"]
    assert matching.score_from(comp, (0, 1, 0)) == pytest.approx(100 * comp["competences"], abs=0.1)
