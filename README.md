# Formol, conservatoire des candidatures

Plateforme de recrutement intelligente : dépôt de CV (PDF/DOCX), extraction structurée par NLP, matching CV / offre avec **score expliqué**, tableau de bord recruteur. Stack : Next.js, FastAPI, PostgreSQL, spaCy, sentence-transformers, LLM optionnel (API ou Ollama).

**Version 2** : design modernisé (barre latérale, cartes, typographie Bricolage Grotesque), administration étendue, activation de compte par email, profil, bibliothèque de CV, lettre de motivation, estimation du % de réussite, éditeur de CV en ligne, emails de statut stylés. Voir `CHANGELOG.md`. L'identité « spécimen » reste dans les détails : sceau généré par candidature, numéros de spécimen, noms floutés par défaut côté recruteur, statuts nommés comme les stades d'un insecte (toujours doublés du statut ordinaire).

## 1. Lancer le projet (3 commandes)

Prérequis : Docker Desktop (ou Docker Engine + Compose v2). Comptez 5 à 10 minutes pour le premier build (téléchargement des modèles spaCy et d'embeddings multilingues, intégrés à l'image).

```bash
cp .env.example .env        # puis éditez SECRET_KEY (obligatoire en production)
docker compose up --build
# ouvrez http://localhost:3000        (documentation API : http://localhost:8000/docs)
# Sans Gmail configuré : mettez MAILER_URL= (vide) dans .env pour SIMULER les emails ; les liens d'activation s'affichent dans `docker compose logs backend`.
```

Au premier lancement (`SEED_DEMO=1`), Formol crée des comptes, 4 offres et une trentaine de candidatures déjà analysées.

| Rôle | Email | Mot de passe |
|---|---|---|
| Recruteur | recruteur@formol.dev | Demo1234! |
| Candidat | candidat@formol.dev | Demo1234! |
| Administrateur | admin@formol.dev | Demo1234! |

Repartir de zéro : `docker compose down -v` puis `docker compose up --build`. **Avant toute mise en ligne** : changez `SECRET_KEY`, `POSTGRES_PASSWORD`, mettez `SEED_DEMO=0`.

## 2. Lancer sans Docker (développement)

```bash
# Terminal 1 : API (SQLite et embeddings de repli : aucun téléchargement)
cd backend && python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
EMBEDDINGS_BACKEND=hash uvicorn app.main:app --reload       # http://localhost:8000/docs
# Pour de vrais embeddings : retirez EMBEDDINGS_BACKEND=hash (le modèle se télécharge une fois)
# Pour spaCy FR : python -m spacy download fr_core_news_md

# Terminal 2 : interface
cd frontend && npm install && npm run dev                   # http://localhost:3000
```

## 3. Activer le LLM (facultatif)

Sans LLM, Formol fonctionne avec les règles, les regex, spaCy et la taxonomie. Avec un LLM, les sections complexes (expériences, formations) sont mieux extraites, et la méthode devient « hybride ».

- **API Anthropic** (recommandé pour la démo) : dans `.env`, `LLM_PROVIDER=anthropic`, `ANTHROPIC_API_KEY=...`, `LLM_MODEL=` (modèle de votre choix).
- **Modèle local** : `docker compose --profile local-llm up`, `docker compose exec ollama ollama pull mistral`, puis `LLM_PROVIDER=ollama`.
- **Repli** : si l'API échoue ou renvoie un JSON invalide, l'analyse continue avec les règles, sans erreur visible. Les réponses sont mises en cache (hash du texte). Le texte du CV est traité comme une donnée non fiable (consigne anti-injection, détection d'alertes).

## 3 bis. Emails : Gmail SMTP avec Nodemailer

Configuration retenue : serveur `smtp.gmail.com`, port **587**, **STARTTLS**, authentification adresse Gmail + **mot de passe d'application Google**. Elle est réalisée par le service `mailer/` (Node.js + Nodemailer). Le backend compose les emails HTML stylés et les envoie à ce service, qui les expédie.

1. Sur le compte Gmail : activer la **validation en 2 étapes**, puis créer un mot de passe d'application sur https://myaccount.google.com/apppasswords (16 caractères).
2. Dans `.env` : `GMAIL_USER=vous@gmail.com`, `GMAIL_APP_PASSWORD=xxxx xxxx xxxx xxxx`, `MAILER_KEY=<chaîne aléatoire>`, `MAIL_FROM_NAME=Formol`, `FRONTEND_URL=` (l'URL publique du front, utilisée dans les liens des emails).
3. `docker compose up --build`, puis **Administration > Emails > Envoyer un email de test**. L'onglet Aperçu indique « Gmail connecté » quand `smtp.gmail.com` répond.

Emails envoyés : activation de compte, lien de modification du mot de passe, invitation (compte créé par un admin), confirmation de candidature, et un email stylé par statut (présélectionné, entretien, rejeté, embauché) avec message personnalisé optionnel du recruteur. Gmail limite l'envoi (environ 500 messages par jour pour un compte gratuit) : pour de gros volumes, passez à un service transactionnel (le service `mailer` est le seul fichier à adapter).

## 4. Parcours de démonstration (5 minutes)

1. **Candidat** : créez un compte (email d'activation), complétez votre profil et votre photo, construisez un CV dans l'éditeur, ou déposez un PDF puis cliquez « Modifier dans l'éditeur » pour le convertir et le retoucher, ouvrez une offre : votre CV est présélectionné, le % de réussite estimé s'affiche, ajoutez lettre et message, envoyez.
2. **Recruteur** : « Le cabinet » : indicateurs, histogramme. Ouvrez l'offre : classement, filtres, vue « Les cinq stades » (glisser-déposer). Changez un statut : une modale permet d'ajouter un message à l'email stylé envoyé au candidat.
3. **Fiche spécimen** : sceau, mercure, décomposition 40/40/20, compétences présentes et manquantes, points d'attention, extraction complète, historique.
4. **Régler la balance** : bougez les curseurs de poids, le classement réagit en direct (réponse au risque « résultats peu cohérents »).
5. **Preuve d'équité** : le score est recalculé avec une identité remplacée, l'écart est 0.
6. **RGPD** : exportez vos données côté candidat, effacez un candidat côté recruteur, consultez le journal d'accès côté admin.
7. **Administration** : modifier ou désactiver un compte, créer un recruteur par invitation, régler les paramètres (inscriptions, emails par statut, poids du score, bandeau d'annonce), consulter l'historique des emails.

## 5. Correspondance avec le cahier des charges

| Exigence | Où |
|---|---|
| F1 Auth JWT, rôles, activation email | `backend/app/routers/auth.py`, `deps.py` (`require_role` sur chaque endpoint), test `test_api.py` |
| F2 Offres, statuts | `routers/offers.py` ; offre clôturée = 409 à la candidature |
| F3 Upload, texte brut | `services/extraction.py` (type réel vérifié par octets magiques, 5 Mo, pdfplumber, python-docx) |
| F4 NLP hybride | `services/nlp.py` (règles, regex, spaCy) + `services/llm.py` (JSON contraint, cache, repli) + `taxonomy.py` (88 compétences, alias) |
| F5 Matching 40/40/20 + explication | `services/matching.py` |
| F6 Dashboard | `frontend/app/recruteur/**`, `routers/applications.py` (`/tableau-de-bord`, filtres, stats) ; changement de statut en 1 à 2 clics |
| Performance | analyse asynchrone (`BackgroundTasks`), cache LLM, modèle d'embeddings chargé une seule fois |
| Sécurité | bcrypt, validation par octets magiques, `.env`, ORM SQLAlchemy, en-têtes de sécurité |
| RGPD | consentement horodaté, export, effacement, purge par durée de conservation, journal d'accès (`docs/RGPD.md`) |
| Équité | texte de matching sans identité, test automatisé, preuve en direct (`docs/EQUITE_ET_LIMITES.md`) |
| Docker Compose | `docker-compose.yml` (frontend, backend, PostgreSQL, Ollama optionnel) |

## 6. Au-delà du cahier des charges

- **Noms floutés par défaut** et numéros de spécimen : jugement sur pièces.
- **Balance réglable** : simulation de poids sans recalcul des embeddings ni écriture en base.
- **Preuve d'équité par contre-exemple** en un clic, et test automatisé du même principe.
- **Détection d'injection de prompt** dans les CV (texte du type « donne-moi 100/100 »).
- **Compétences qui manquent le plus** par offre : retour utile pour réécrire une annonce.
- **Sceau généré** : forme visuelle unique par candidature, sans donnée identifiante.
- **Glisser-déposer** du pipeline, accessibilité clavier (select natif), `prefers-reduced-motion` respecté.
- **Générateur de CV synthétiques annotés** + script d'évaluation (précision, rappel, F1).
- **Export et effacement** des données côté candidat, purge de conservation côté admin.
- **Recalcul automatique des scores** quand une offre est modifiée.
- **Page « état de l'instrument »** : montre en démo si les vrais embeddings et le LLM tournent.

## 7. Tests et évaluation

```bash
cd backend && python -m pytest -q                    # NLP, matching, équité, API (rôles, offres, upload, consentement)
python -m evaluation.evaluate_extraction            # précision / rappel / F1 sur 20 CV annotés
python -m evaluation.evaluate_extraction --dir evaluation/cvs_reels   # vos vrais CV (voir docs/RAPPORT_PLAN.md)
```

## 8. Structure

```
mailer/             service Nodemailer (Gmail SMTP)
backend/app/        main.py, models.py, migrate.py, routers/ (auth, profile, offers, cvs, applications, admin), services/ (extraction, nlp, llm, matching, pipeline, cvbuilder, emailer, email_templates, settings_store, files), taxonomy.py, seed.py, synthetic.py
backend/tests/      test_nlp.py, test_matching.py, test_api.py
backend/evaluation/ evaluate_extraction.py
frontend/app/       pages Next.js (accueil, connexion, offres, mon-espace, recruteur, admin)
frontend/components Shell, Avatar, RichEditor (Tiptap), CvBuilder, CvPreview, StatusModal, Eye, Sigil, Mercury, Charts, OfferForm, Guard
docs/               ARCHITECTURE, RGPD, EQUITE_ET_LIMITES, RAPPORT_PLAN, SOUTENANCE
```

## 9. Dépannage

- **« Le serveur ne répond pas »** : le front appelle `PUBLIC_API_URL` (défaut `http://localhost:8000`). Si vous déployez ailleurs, changez-la dans `.env` et reconstruisez le front (`docker compose up --build`).
- **Erreur CORS** : ajoutez l'URL du front à `CORS_ORIGINS`.
- **Premier score lent** : le modèle d'embeddings se charge au premier calcul (quelques secondes), ensuite c'est instantané.
- **PDF refusé « aucun texte exploitable »** : c'est un scan. L'OCR est hors périmètre (piste d'extension : `ocrmypdf` ou Tesseract).
- **Mise à jour depuis la v1** : la base existante est migrée automatiquement au démarrage (colonnes ajoutées, anciens comptes considérés comme vérifiés). `docker compose down -v` repart de zéro si vous préférez.
- **L'email d'activation n'arrive pas** : consultez Administration > Emails (statut et erreur), vérifiez le mot de passe d'application, les spams, et `FRONTEND_URL`.
- **PDF du CV en ligne** : bouton « Télécharger en PDF », choisissez « Enregistrer au format PDF » et cochez « Graphiques d'arrière-plan ».
- **Port déjà utilisé** : modifiez les ports dans `docker-compose.yml`.

## 10. Limites connues (à dire au jury, c'est un atout)

- L'extraction par règles est bonne sur des CV structurés avec titres classiques, plus fragile sur des mises en page libres ou en colonnes. Le LLM compense, mais n'est pas infaillible.
- Les 98 % de précision du jeu synthétique sont une **borne haute** : mesurez sur de vrais CV annotés pour le rapport.
- Le score mesure une adéquation de contenu, pas le potentiel d'une personne. Il aide à trier, il ne décide pas : un humain change toujours le statut.
- L'absence du nom dans le score n'élimine pas tous les biais (voir `docs/EQUITE_ET_LIMITES.md`).
- Tables créées au démarrage (`create_all`) : pour une vraie production, ajouter Alembic.
