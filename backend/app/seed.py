"""Jeu de démonstration : 1 admin, 1 recruteur, 1 candidat, 4 offres, ~30 candidatures déjà analysées."""
import random
from datetime import datetime, timedelta

from .config import settings
from .models import CV, Candidat, Candidature, Offre, User
from .routers.offers import SkillIn, ensure_competence, set_skills
from .security import hash_password
from .services import matching, pipeline
from . import synthetic

OFFERS = [
    ("Développeur·se Backend Python", "Rabat", "CDI", "confirmé", 3, "publiée",
     "Vous concevez et maintenez les APIs d'une plateforme RH : modélisation PostgreSQL, services FastAPI, tests automatisés et déploiement conteneurisé.",
     [("Python", 1), ("FastAPI", 1), ("PostgreSQL", 1), ("Docker", 1), ("Git", 1), ("Redis", 0), ("Tests unitaires", 0), ("CI/CD", 0)], "Développeur Backend Python"),
    ("Data Scientist NLP", "Casablanca", "CDI", "confirmé", 2, "publiée",
     "Vous entraînez et évaluez des modèles de traitement du langage naturel pour classer et extraire l'information de documents.",
     [("Python", 1), ("Machine Learning", 1), ("NLP", 1), ("SQL", 1), ("PyTorch", 0), ("Spark", 0)], "Data Scientist"),
    ("Ingénieur·e DevOps", "Télétravail", "CDI", "senior", 4, "publiée",
     "Vous industrialisez le déploiement : pipelines CI/CD, clusters Kubernetes, infrastructure décrite en code, supervision.",
     [("Docker", 1), ("Kubernetes", 1), ("CI/CD", 1), ("Linux", 1), ("AWS", 1), ("Terraform", 0), ("Ansible", 0)], "Ingénieur DevOps"),
    ("Développeur·se Full Stack React", "Rabat", "CDD", "junior", 1, "brouillon",
     "Interfaces React / Next.js et APIs Node pour des outils métiers internes.",
     [("React", 1), ("JavaScript", 1), ("Node.js", 1), ("Git", 1), ("TypeScript", 0)], "Développeur Full Stack"),
]
STATUS_WEIGHTS = (("nouveau", 5), ("présélectionné", 3), ("entretien", 2), ("rejeté", 3), ("embauché", 1))


def run(db):
    if db.query(User).count():
        return
    rng = random.Random(7)
    pw = hash_password(settings.DEMO_PASSWORD)
    admin = User(email="admin@formol.dev", nom="Administrateur", mot_de_passe_hash=pw, role="admin", email_verifie=True)
    rec = User(email="recruteur@formol.dev", nom="Nadia Recruteuse", mot_de_passe_hash=pw, role="recruteur", email_verifie=True)
    cand_user = User(email="candidat@formol.dev", nom="Candidat Démo", mot_de_passe_hash=pw, role="candidat", email_verifie=True)
    db.add_all([admin, rec, cand_user])
    db.flush()
    demo_cand = Candidat(user_id=cand_user.id, nom=cand_user.nom, email=cand_user.email)
    db.add(demo_cand)
    db.flush()
    # Le candidat de démo possède déjà un CV analysé dans sa bibliothèque : l'estimation du % de réussite fonctionne dès la première visite.
    demo_cv = synthetic.make_cv(rng, "Développeur Backend Python", 4)
    demo_cv["text"] = demo_cv["text"].replace(demo_cv["name"], "Candidat Démo", 1)
    cv0 = CV(candidat_id=demo_cand.id, texte_brut=demo_cv["text"], titre="CV Backend Python", source="upload", dans_bibliotheque=True, nom_fichier="cv_demo.pdf")
    db.add(cv0)
    db.flush()
    d0 = pipeline.analyze_text(demo_cv["text"], db)
    cv0.donnees_extraites, cv0.methode, cv0.statut_analyse, cv0.date_analyse = d0, d0["methode"], "terminee", datetime.utcnow()
    offres = []
    for titre, loc, contrat, niveau, years, statut, desc, skills, profile in OFFERS:
        o = Offre(recruteur_id=rec.id, titre=titre, localisation=loc, type_contrat=contrat, niveau=niveau, experience_min_annees=years,
                  statut=statut, description=desc, date_creation=datetime.utcnow() - timedelta(days=rng.randint(5, 20)))
        db.add(o)
        db.flush()
        set_skills(db, o, [SkillIn(nom=n, obligatoire=bool(r)) for n, r in skills])
        offres.append((o, profile))
    db.commit()
    for o, profile in offres[:3]:
        for i in range(rng.randint(9, 12)):
            # 60 % de profils proches de l'offre, 40 % de profils voisins : classement non trivial
            cv = synthetic.make_cv(rng, profile if rng.random() < 0.6 else None)
            cand = Candidat(nom=cv["name"], email="", consentement_at=datetime.utcnow())
            db.add(cand)
            db.flush()
            row = CV(candidat_id=cand.id, nom_fichier=f"cv_{cv['name'].replace(' ', '_')}.pdf", texte_brut=cv["text"], titre="CV", source="upload", dans_bibliotheque=False,
                     date_creation=datetime.utcnow() - timedelta(days=rng.randint(0, 14)))
            db.add(row)
            db.flush()
            status = rng.choices([s for s, _ in STATUS_WEIGHTS], [w for _, w in STATUS_WEIGHTS])[0]
            app = Candidature(offre_id=o.id, cv_id=row.id, statut=status, date_candidature=row.date_creation,
                              historique=[{"statut": "nouveau", "date": row.date_creation.isoformat(), "par": "candidat"}])
            db.add(app)
            db.flush()
            data = pipeline.analyze_text(cv["text"], db)
            row.donnees_extraites, row.methode, row.statut_analyse, row.date_analyse = data, data["methode"], "terminee", datetime.utcnow()
            cand.email = data.get("email", "")
            matching.apply_to_application(app, o, data)
        db.commit()
