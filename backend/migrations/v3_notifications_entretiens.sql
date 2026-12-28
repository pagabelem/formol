-- =====================================================================================
-- Migration v3 (PostgreSQL) : notifications, newsletter, entretiens vidéo, messagerie.
--
-- IMPACT : 12 nouvelles tables + index. AUCUN ALTER, AUCUN DROP, AUCUNE écriture sur les tables
-- existantes. Les tables existantes ne sont que RÉFÉRENCÉES (clés étrangères vers users et candidatures).
-- Idempotent (IF NOT EXISTS) et transactionnel : tout est créé, ou rien.
-- Application : python -m app.migrate_v3            (affiche l'état, n'écrit rien)
--               python -m app.migrate_v3 --apply    (applique CE fichier, après votre accord)
-- Sauvegarde recommandée avant : pg_dump -U formol formol > sauvegarde_avant_v3.sql
-- Dates : TIMESTAMP en UTC (même convention que le reste de la base).
-- =====================================================================================
BEGIN;

CREATE TABLE IF NOT EXISTS notifications (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    type VARCHAR(40) NOT NULL,
    titre VARCHAR(200) NOT NULL,
    corps TEXT NOT NULL DEFAULT '',
    lien VARCHAR(300) NOT NULL DEFAULT '',
    cle VARCHAR(80),
    compteur INTEGER NOT NULL DEFAULT 1,
    lu BOOLEAN NOT NULL DEFAULT FALSE,
    date_creation TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    date_lecture TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_notifications_user_lu ON notifications (user_id, lu, date_creation DESC);

CREATE TABLE IF NOT EXISTS abonnes_newsletter (
    id SERIAL PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    confirme BOOLEAN NOT NULL DEFAULT FALSE,
    actif BOOLEAN NOT NULL DEFAULT TRUE,
    date_creation TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    date_confirmation TIMESTAMP,
    date_desinscription TIMESTAMP
);

CREATE TABLE IF NOT EXISTS newsletter_envois (
    id SERIAL PRIMARY KEY,
    admin_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    sujet VARCHAR(200) NOT NULL,
    nb_destinataires INTEGER NOT NULL DEFAULT 0,
    nb_echecs INTEGER NOT NULL DEFAULT 0,
    date TIMESTAMP NOT NULL DEFAULT (timezone('utc', now()))
);

CREATE TABLE IF NOT EXISTS preferences_utilisateur (
    user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
    fuseau VARCHAR(64) NOT NULL DEFAULT 'UTC',
    temoignage_ok BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE TABLE IF NOT EXISTS disponibilites_recurrentes (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    jour_semaine SMALLINT NOT NULL CHECK (jour_semaine BETWEEN 0 AND 6),
    debut_min SMALLINT NOT NULL CHECK (debut_min BETWEEN 0 AND 1439),
    fin_min SMALLINT NOT NULL CHECK (fin_min BETWEEN 1 AND 1440),
    CHECK (fin_min > debut_min)
);
CREATE INDEX IF NOT EXISTS ix_dispo_user ON disponibilites_recurrentes (user_id);

CREATE TABLE IF NOT EXISTS indisponibilites (
    id SERIAL PRIMARY KEY,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    debut_utc TIMESTAMP NOT NULL,
    fin_utc TIMESTAMP NOT NULL,
    motif VARCHAR(200) NOT NULL DEFAULT '',
    CHECK (fin_utc > debut_utc)
);
CREATE INDEX IF NOT EXISTS ix_indispo_user ON indisponibilites (user_id, debut_utc);

CREATE TABLE IF NOT EXISTS entretiens (
    id SERIAL PRIMARY KEY,
    candidature_id INTEGER NOT NULL REFERENCES candidatures(id) ON DELETE CASCADE,
    recruteur_id INTEGER NOT NULL REFERENCES users(id),
    second_recruteur_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    titre VARCHAR(200) NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    debut_utc TIMESTAMP NOT NULL,
    duree_min INTEGER NOT NULL CHECK (duree_min BETWEEN 10 AND 240),
    fuseau_organisateur VARCHAR(64) NOT NULL DEFAULT 'UTC',
    statut VARCHAR(30) NOT NULL DEFAULT 'PROPOSE'
        CHECK (statut IN ('PROPOSE','CONFIRME','REFUSE','REPROGRAMMATION','LIEN_ENVOYE','EN_COURS','TERMINE','DECISION','ANNULE','ABSENCE_CANDIDAT')),
    salle VARCHAR(80) NOT NULL UNIQUE,
    reponse_message TEXT,
    creneau_propose_utc TIMESTAMP,
    lien_envoye_at TIMESTAMP,
    confirme_at TIMESTAMP,
    termine_at TIMESTAMP,
    decision VARCHAR(10) CHECK (decision IN ('retenu','rejete')),
    decision_motif TEXT,
    decision_message TEXT,
    decision_at TIMESTAMP,
    decision_par INTEGER REFERENCES users(id) ON DELETE SET NULL,
    decision_verrouillee BOOLEAN NOT NULL DEFAULT FALSE,
    date_creation TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    date_maj TIMESTAMP NOT NULL DEFAULT (timezone('utc', now()))
);
CREATE INDEX IF NOT EXISTS ix_entretiens_candidature ON entretiens (candidature_id);
CREATE INDEX IF NOT EXISTS ix_entretiens_recruteur ON entretiens (recruteur_id, debut_utc);
CREATE INDEX IF NOT EXISTS ix_entretiens_debut ON entretiens (debut_utc);

CREATE TABLE IF NOT EXISTS entretien_historique (
    id SERIAL PRIMARY KEY,
    entretien_id INTEGER NOT NULL REFERENCES entretiens(id) ON DELETE CASCADE,
    de_statut VARCHAR(30),
    vers_statut VARCHAR(30) NOT NULL,
    par_user_id INTEGER REFERENCES users(id) ON DELETE SET NULL,
    detail VARCHAR(300) NOT NULL DEFAULT '',
    date TIMESTAMP NOT NULL DEFAULT (timezone('utc', now()))
);
CREATE INDEX IF NOT EXISTS ix_hist_entretien ON entretien_historique (entretien_id, date);

CREATE TABLE IF NOT EXISTS entretien_presences (
    id SERIAL PRIMARY KEY,
    entretien_id INTEGER NOT NULL REFERENCES entretiens(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role VARCHAR(20) NOT NULL,
    entree_at TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    sortie_at TIMESTAMP
);
CREATE INDEX IF NOT EXISTS ix_presences_entretien ON entretien_presences (entretien_id);

CREATE TABLE IF NOT EXISTS conversations (
    id SERIAL PRIMARY KEY,
    candidature_id INTEGER NOT NULL UNIQUE REFERENCES candidatures(id) ON DELETE CASCADE,
    ouverte_par INTEGER NOT NULL REFERENCES users(id),
    statut VARCHAR(12) NOT NULL DEFAULT 'ouverte' CHECK (statut IN ('ouverte','cloturee')),
    date_creation TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    date_maj TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    dernier_email_candidat TIMESTAMP,
    dernier_email_recruteur TIMESTAMP
);

CREATE TABLE IF NOT EXISTS messages (
    id SERIAL PRIMARY KEY,
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    auteur_id INTEGER NOT NULL REFERENCES users(id),
    role VARCHAR(12) NOT NULL CHECK (role IN ('recruteur','candidat','admin')),
    contenu TEXT NOT NULL,
    date TIMESTAMP NOT NULL DEFAULT (timezone('utc', now())),
    signale BOOLEAN NOT NULL DEFAULT FALSE,
    signale_par INTEGER REFERENCES users(id) ON DELETE SET NULL,
    signale_motif VARCHAR(300),
    masque BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX IF NOT EXISTS ix_messages_conversation ON messages (conversation_id, id);

CREATE TABLE IF NOT EXISTS conversation_lectures (
    conversation_id INTEGER NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    dernier_lu_id INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (conversation_id, user_id)
);

COMMIT;
