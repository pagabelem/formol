"""Générateur de CV synthétiques annotés : jeu de démo, jeu d'évaluation (annotations connues) et tests d'équité."""
import random

from . import taxonomy

PROFILES = {
    "Développeur Backend Python": ["Python", "FastAPI", "Django", "PostgreSQL", "Docker", "Git", "REST", "SQL", "Redis", "Tests unitaires"],
    "Développeur Full Stack": ["JavaScript", "TypeScript", "React", "Next.js", "Node.js", "PostgreSQL", "Docker", "Git", "CSS", "HTML"],
    "Data Scientist": ["Python", "Machine Learning", "Pandas", "scikit-learn", "SQL", "PyTorch", "NLP", "Deep Learning", "Spark", "Git"],
    "Ingénieur DevOps": ["Docker", "Kubernetes", "AWS", "Terraform", "CI/CD", "Linux", "Ansible", "Bash", "Git", "Prometheus"],
    "Développeur Java": ["Java", "Spring Boot", "SQL", "Oracle", "Microservices", "Kafka", "Git", "Agile", "Jira", "Docker"],
    "Chef de projet digital": ["Gestion de projet", "Agile", "Jira", "Communication", "Leadership", "Excel", "Figma", "UML"],
}
FIRST = ["Yassine", "Salma", "Karim", "Imane", "Omar", "Nadia", "Mehdi", "Sara", "Adam", "Lina", "Hugo", "Camille", "Rachid", "Fatima", "Léa", "Anas", "Meryem", "Thomas"]
LAST = ["El Idrissi", "Benali", "Martin", "Alaoui", "Dupont", "Berrada", "Lefèvre", "Chraibi", "Moreau", "Tazi", "Bernard", "Fassi", "Garcia", "Amrani", "Roux"]
COMPANIES = ["Capgemini", "OCP Group", "Orange", "Inwi", "CGI", "Atos", "Société Générale", "Attijariwafa", "Sopra Steria", "Devoteam", "Alten"]
SCHOOLS = ["ENSIAS", "INPT", "Université Mohammed V", "EMSI", "UM6P", "INSA Lyon", "Université Paris-Saclay"]
CITIES = ["Rabat", "Casablanca", "Lyon", "Paris", "Tanger"]


def _alias(rng, name: str) -> str:
    """Écrit parfois une compétence sous un alias (ex. 'postgres'), pour tester la normalisation."""
    aliases = [a for a in taxonomy.SKILLS[name]["alias"] if len(a) > 3 and " " not in a]
    return rng.choice(aliases).capitalize() if aliases and rng.random() < 0.3 else name


def make_cv(rng: random.Random, profile: str | None = None, years: int | None = None) -> dict:
    profile = profile or rng.choice(list(PROFILES))
    pool = PROFILES[profile]
    skills = rng.sample(pool, k=rng.randint(max(3, len(pool) - 5), len(pool) - 1))
    years = years if years is not None else rng.randint(0, 9)
    name = f"{rng.choice(FIRST)} {rng.choice(LAST)}"
    slug = name.lower().replace(" ", ".").replace("é", "e").replace("è", "e")
    upper = rng.random() < 0.5
    h = (lambda s: s.upper()) if upper else (lambda s: s.capitalize())
    end_year, exps = 2026, []
    cursor = end_year - years
    n_jobs = 1 if years < 3 else rng.randint(2, 3)
    chunk = max(1, years // n_jobs) if years else 1
    for i in range(n_jobs if years else 1):
        s, e = cursor, min(cursor + chunk, end_year)
        cursor = e
        title = profile if i else f"{rng.choice(['Stagiaire', 'Junior', 'Ingénieur'])} {profile.split(' ', 1)[-1]}"
        last = "Présent" if i == (n_jobs - 1) and years else f"{e}"
        exps.append(f"{title} - {rng.choice(COMPANIES)}\n{rng.choice(['01', '03', '09'])}/{s} - {last if last == 'Présent' else '12/' + last}\n"
                    f"• Mise en œuvre de {', '.join(_alias(rng, x) for x in rng.sample(skills, k=min(3, len(skills))))}\n")
    lines = [name, profile, f"{slug}@mail.com | +212 6 {rng.randint(10,99)} {rng.randint(10,99)} {rng.randint(10,99)} {rng.randint(10,99)} | {rng.choice(CITIES)}", "",
             h("profil"), f"{profile} avec {years} an(s) d'expérience, à l'aise en équipe.", "",
             h("compétences"), ", ".join(_alias(rng, s) for s in skills), "",
             h("expérience professionnelle"), *exps,
             h("formation"), f"Master Informatique - {rng.choice(SCHOOLS)} {end_year - years - 1}", "",
             h("langues"), "Français (courant), Anglais B2, Arabe (natif)"]
    return {"text": "\n".join(lines), "skills": sorted(skills), "profile": profile, "years": years, "name": name}
