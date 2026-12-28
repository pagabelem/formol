# Correctifs v2.2 : fichiers à ajouter ou remplacer

Ce zip ne contient QUE les fichiers modifiés ou nouveaux. Les chemins sont relatifs à la racine du projet Formol.

## Appliquer
1. Dézippez ce fichier **à la racine du projet** (le dossier qui contient `docker-compose.yml`) en acceptant de remplacer les fichiers existants.
2. Reconstruisez : `docker compose up --build` (une dépendance, Pillow, est ajoutée au backend).
3. Rien d'autre : les nouvelles colonnes de la base sont ajoutées automatiquement au démarrage, aucune nouvelle variable d'environnement.

## Fichiers nouveaux
- `backend/app/services/alerts.py` : alertes email « une offre correspond à votre profil »
- `frontend/components/OfferCover.jsx` : image d'en-tête des cartes d'offres
- `backend/tests/test_import_cv.py`, `backend/tests/test_email_alerts.py` : tests

## Ce qui change pour vous
| Demande | Où |
|---|---|
| Email au candidat quand une offre correspond à son profil | `services/alerts.py`, `routers/offers.py` (déclenché à la publication), `services/email_templates.py` ; réglages : Admin > Paramètres (activer, seuil) et Profil (par candidat) |
| Email au recruteur à chaque candidature | `routers/applications.py`, `services/email_templates.py` ; réglage Admin > Paramètres et Profil du recruteur |
| Image dans l'en-tête de chaque card d'offre | `components/OfferCover.jsx` (illustration générée selon le domaine, ou image téléversée dans « Modifier l'offre ») ; `routers/offers.py` (`/offres/{id}/image`) |
| Page d'accueil visiteur, sans sidebar | `components/Shell.jsx` (les pages publiques ont un menu en haut et un pied de page), `app/page.js`, `app/globals.css` |
| Nom de CV long qui déborde | `app/globals.css` (retour à la ligne), `routers/cvs.py` (les `_` du nom de fichier deviennent des espaces) |
| Import dans l'éditeur : tout récupérer, photo comprise | `services/extraction.py`, `services/cvbuilder.py`, `routers/cvs.py`, `services/nlp.py` |

## À savoir
- **Import** : tout le texte du fichier (toutes les pages, jusqu'à 30) est repris, section par section, y compris projets, certifications, références, activités. Les CV en deux colonnes et les tableaux DOCX sont lus dans le bon ordre. La photo est détectée dans le fichier (sinon votre photo de profil est utilisée). La mise en page d'origine n'est **pas** reproduite : le modèle choisi dans l'éditeur s'applique. Un CV importé avant ce correctif profite aussi de la nouvelle extraction (le fichier est relu).
- **CV scanné** (image sans texte) : non lisible, l'OCR reste hors périmètre.
- Les alertes d'offres utilisent le CV **le plus récent et déjà analysé** de chaque candidat ; un candidat sans CV n'en reçoit pas.
- La purge admin supprime aussi les images orphelines (brouillons d'import non enregistrés).
