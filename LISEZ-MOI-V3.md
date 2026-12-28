# Correctifs v3.0 : notifications, newsletter, entretiens vidéo Jitsi, messagerie

Ce zip contient UNIQUEMENT les fichiers à ajouter (38) ou à remplacer (24), chemins relatifs à la racine du projet. Rien n'est supprimé.

## Ordre d'application
1. Dézippez à la racine du projet (là où se trouve `docker-compose.yml`), en acceptant le remplacement des fichiers listés dans `LISTE-DES-FICHIERS.txt`.
2. **Ne lancez pas encore la migration.** Reconstruisez : `docker compose up --build` (nouvelle dépendance : `tzdata`). L'application démarre et fonctionne comme avant ; les nouveaux écrans répondent « migration non appliquée ».
3. Relisez `backend/migrations/v3_notifications_entretiens.sql` (12 `CREATE TABLE` + index, aucun ALTER/DROP, tables existantes seulement référencées).
4. Sauvegarde puis migration (voir `docs/ENTRETIENS_JITSI.md`, section 0) :
   `docker compose exec backend python -m app.migrate_v3` (affiche l'état et le SQL, n'écrit rien) puis `... --apply` quand vous êtes d'accord.
5. Renseignez `JITSI_*` dans votre `.env` (valeurs de votre instance locale, jamais dans Git), puis `python -m scripts.verifier_jitsi`.

## Aucune ressource existante touchée
Aucune commande Docker destructive, aucune table existante modifiée (`models.py` inchangé), aucun fichier Jitsi modifié. `docker-compose.yml` : seulement des variables d'environnement ajoutées au service `backend`.

## Non vérifié ici (à faire chez vous)
Je n'ai pas pu exécuter FastAPI, PostgreSQL, Docker ni me connecter à votre Jitsi (pas de réseau). Vérifié : 53 tests de logique (disponibilités, heure d'été, états, JWT, ICS, messagerie, import CV), syntaxe de tous les fichiers, SQL rejoué dans SQLite (12 tables, colonnes = modèles, contraintes). Les tests d'API (`tests/test_api_v3.py`) et le **test réel des droits de modération** (deux navigateurs, `docs/ENTRETIENS_JITSI.md` section 4) restent à lancer.
