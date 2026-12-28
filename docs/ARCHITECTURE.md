# Architecture

```mermaid
flowchart LR
  UI[Next.js] -- REST/JSON + JWT --> API[FastAPI]
  API --> DB[(PostgreSQL)]
  API --> FS[(Fichiers CV)]
  subgraph Analyse en tâche de fond
    EX[extraction : pdfplumber, python-docx] --> NLP[nlp : règles, regex, spaCy, taxonomie]
    NLP --> LLM[llm : API ou Ollama, JSON contraint, cache]
    LLM --> MRG[fusion + alertes]
    MRG --> MAT[matching : embeddings + compétences + expérience]
  end
  API --> EX
  MAT --> DB
```

## Flux d'une candidature
1. `POST /candidatures` : vérifie offre publiée, consentement, taille, type réel (octets magiques), extrait le texte, enregistre, répond tout de suite.
2. `BackgroundTasks` lance `pipeline.analyze_cv` : règles + NER, puis LLM si activé (repli silencieux), fusion, détection d'injection, score de chaque candidature liée au CV.
3. Le front interroge régulièrement jusqu'à `analyse = terminee`.

## Formule du score
`score = 100 × (0,4 × sémantique + 0,4 × compétences + 0,2 × expérience)`
- **Sémantique** : cosinus entre embeddings du CV (sans identité) et de l'offre, recalibré sur [0,1] (le cosinus brut de MiniLM dépasse rarement 0,65).
- **Compétences** : (obligatoires présentes + 0,5 × optionnelles présentes) / (obligatoires + 0,5 × optionnelles). Les noms passent par la taxonomie : « postgres » = « PostgreSQL ».
- **Expérience** : min(1, années du CV / années requises). Les années sont calculées en code, chevauchements fusionnés, jamais par le LLM.
- Les trois composantes sont stockées : la simulation de poids ne recalcule rien.

## Choix à justifier dans le rapport
| Choix | Retenu | Pourquoi | Alternative |
|---|---|---|---|
| LLM | API pour la démo, repli règles | précision, sorties JSON fiables | Ollama : confidentialité, coût nul, qualité moindre |
| Embeddings | `paraphrase-multilingual-MiniLM-L12-v2` | le français est pris en compte | `all-MiniLM-L6-v2` (anglais) |
| Traitement asynchrone | `BackgroundTasks` | suffisant pour 2 étudiants, zéro infra | Celery/RQ + Redis si le volume monte |
| Schéma | SQLAlchemy `create_all` | simplicité | Alembic en production |
| Repli embeddings | hachage de n-grammes | tests et démo hors ligne déterministes | fail-fast |
| Durées | calculées en code | un LLM calcule mal les dates | |
