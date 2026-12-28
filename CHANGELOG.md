# Version 2 : ce qui a changé

## Demandes et où les trouver
| Demande | Réalisation | Fichiers principaux |
|---|---|---|
| Admin avec beaucoup plus de configuration | 6 onglets : aperçu, utilisateurs, offres, paramètres, emails, journal. Modifier un compte (nom, email, rôle, titre, ville, vérifié), désactiver/réactiver, supprimer, créer tout type de compte (invitation par email), envoyer un lien de mot de passe, transférer une offre. Paramètres : nom du site, bandeau, inscriptions, activation email, emails par statut, poids du score (recalcul automatique), conservation, taille max des CV | `routers/admin.py`, `services/settings_store.py`, `frontend/app/admin/page.js` |
| Activation de compte par email | À l'inscription le compte est bloqué jusqu'au clic sur le lien (valable 48 h). Renvoi possible. Désactivable dans les paramètres | `routers/auth.py`, `app/activation/page.js` |
| Gmail SMTP + Nodemailer (587, STARTTLS, mot de passe d'application) | Service Node dédié, appelé par le backend | `mailer/server.js`, `docker-compose.yml`, `.env.example` |
| Profil modifiable par tous, photo | Nom, titre, téléphone, ville, bio, notifications, photo (JPG/PNG/WebP, octets magiques vérifiés) | `routers/profile.py`, `app/profil/page.js` |
| Modification du mot de passe par lien email | « Mot de passe oublié » et bouton dans le profil ; lien valable 60 min, usage unique | `routers/auth.py`, `security.py`, `app/reinitialisation/page.js` |
| Emails stylés selon le statut | Un email HTML par statut, message personnalisé optionnel, modale de confirmation côté recruteur, résultat affiché (« email envoyé » ou raison) | `services/email_templates.py`, `components/StatusModal.jsx` |
| Lettre de motivation PDF, message de contact | Champs optionnels à la candidature, lettre téléchargeable par le recruteur | `routers/applications.py`, `app/offres/[id]/page.js` |
| CV enregistré définitivement, pré-rempli, versions, suppression | Bibliothèque « Mes CV » : le plus récent est proposé par défaut, les anciens restent, suppression (un CV déjà envoyé reste attaché à ses candidatures) | `routers/cvs.py`, `app/mes-cv/**` |
| % de réussite avant de postuler | Estimation avec compétences présentes/manquantes et conseil | `GET /offres/{id}/compatibilite` |
| Création de CV en ligne | Éditeur Tiptap (gras, italique, souligné, listes, titres, couleurs, surlignage, alignement, liens), sections libres, 5 modèles, mode « je saisis, Formol met en page » et mode « je personnalise tout » (fonds, bordures, cartes, polices, arrondis), aperçu A4 en direct, export PDF | `components/CvBuilder.jsx`, `RichEditor.jsx`, `CvPreview.jsx`, `services/cvbuilder.py` |
| Design archaïque | Refonte complète : barre latérale, cartes, nouvelle typographie et palette, accueil avec recherche | `app/globals.css`, `components/Shell.jsx`, `app/page.js` |

## Ajout v2.1 : import d'un CV existant dans l'éditeur
Option recommandée parmi les pistes proposées : un candidat qui a déjà un PDF ou un DOCX peut le **convertir en CV en ligne** pour le retoucher, changer de modèle, de couleurs et de sections, sans tout retaper.
- Où : « Mes CV » (bouton « Modifier dans l'éditeur »), fiche d'un CV fichier, et page « Créer mon CV en ligne » (sélecteur « Partir d'un CV que vous avez déjà »).
- Comment : `POST /me/cvs/{id}/vers-editeur` réutilise l'analyse NLP (expériences, formations, compétences par catégorie, langues, coordonnées). Si l'extraction est pauvre, le texte complet est conservé dans une section « Contenu du CV importé » : aucune information n'est perdue.
- Sûr : le brouillon n'est **pas enregistré** tant que le candidat ne clique pas sur « Enregistrer ». Le fichier d'origine reste inchangé, la sauvegarde crée un nouveau CV de la bibliothèque. Le contenu passe par le même assainissement que le reste de l'éditeur.
- Fichiers : `services/cvbuilder.py` (`from_extracted`), `routers/cvs.py`, `app/mes-cv/nouveau/page.js`, tests `test_cvbuilder.py`.

## Sécurité ajoutée
- Jetons d'activation/réinitialisation distincts des jetons de session (un jeton d'activation n'ouvre pas de session).
- Lien de mot de passe à usage unique (empreinte du hash courant).
- Réponses identiques pour « mot de passe oublié » et « renvoyer l'activation » (pas de fuite d'existence des comptes).
- Limiteur de débit sur connexion, inscription, envois d'emails.
- HTML du CV en ligne assaini côté serveur (liste blanche de balises et de styles), thème validé (couleurs hexadécimales, énumérations) : pas de XSS ni de CSS injecté.
- L'admin ne voit ni ne définit jamais un mot de passe ; impossible de se désactiver, se rétrograder ou supprimer soi-même, ni de supprimer le dernier admin.

## Mise à jour depuis la v1
Rien à faire : colonnes et tables ajoutées au démarrage (`app/migrate.py`). Nouveau service `mailer` : `docker compose up --build`.

## Correctifs v2.2
- **Alertes d'offres** : à la publication d'une offre, les candidats dont le CV le plus récent atteint le seuil de compatibilité (réglable, 60 % par défaut) reçoivent un email avec leur score. Désactivable par l'admin (Paramètres) et par chaque candidat (Profil).
- **Email au recruteur** à chaque nouvelle candidature (sans le nom du candidat). Désactivable par l'admin et par le recruteur.
- **Images d'en-tête** sur les cartes d'offres : illustration générée selon le domaine du poste, ou image téléversée par le recruteur.
- **Page d'accueil visiteur** complète (navigation en haut, recherche, étapes, avantages, espace recruteurs, pied de page), sans barre latérale. Les pages publiques n'ont plus de sidebar ; l'espace connecté la conserve.
- **Noms longs** : les titres de CV débordaient de la carte (les `_` des noms de fichier sont maintenant remplacés par des espaces et tout texte long passe à la ligne).
- **Import dans l'éditeur sans perte** : tout le texte du fichier est repris section par section (toutes les pages), CV en deux colonnes et tableaux DOCX lus dans le bon ordre, photo du CV récupérée, listes à puces reconstruites. Les anciennes sections inconnues (projets, certifications, références, activités…) ne sont plus ignorées.

## v3.0 : notifications, newsletter, entretiens vidéo Jitsi, messagerie
Voir `docs/ENTRETIENS_JITSI.md` et `docs/NOTIFICATIONS_NEWSLETTER.md`. **Migration de base manuelle** : `python -m app.migrate_v3` (affiche le SQL, n'écrit rien) puis `--apply` après relecture. Tables nouvelles uniquement.
