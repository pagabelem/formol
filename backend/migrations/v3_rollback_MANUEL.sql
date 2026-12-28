-- ATTENTION : retour arrière MANUEL, à n'exécuter que si vous voulez retirer la v3. Il SUPPRIME les 12 tables v3 et leurs données
-- (notifications, entretiens, messages...). Il ne touche à aucune table existante. Jamais exécuté automatiquement par l'application.
-- Faites une sauvegarde avant.
BEGIN;
DROP TABLE IF EXISTS conversation_lectures, messages, conversations, entretien_presences, entretien_historique, entretiens,
    indisponibilites, disponibilites_recurrentes, preferences_utilisateur, newsletter_envois, abonnes_newsletter, notifications;
COMMIT;
