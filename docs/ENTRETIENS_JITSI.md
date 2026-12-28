# Entretiens vidéo (Jitsi), messagerie, notifications : guide

## 0. Avant tout : la migration de base (rien n'est appliqué automatiquement)
La v3 ajoute **12 tables** (aucun ALTER, aucun DROP sur l'existant). L'application ne les crée **jamais** toute seule : tant que vous n'avez pas appliqué la migration, le site fonctionne comme avant, le badge de notifications reste à 0 et les écrans entretiens/messagerie répondent « migration non appliquée ».

```bash
docker compose exec -T db pg_dump -U formol formol > sauvegarde_avant_v3.sql       # 1. sauvegarde (recommandée)
docker compose exec backend python -m app.migrate_v3                               # 2. état des lieux + SQL affiché, RIEN n'est écrit
#    relisez backend/migrations/v3_notifications_entretiens.sql
docker compose exec backend python -m app.migrate_v3 --apply                       # 3. application, en une seule transaction (tout ou rien)
```
Retour arrière **manuel** (supprime les tables v3 et leurs données, jamais exécuté automatiquement) : `backend/migrations/v3_rollback_MANUEL.sql`.

## 1. Choix fonctionnels documentés
**Envoi du lien : vérification automatique + confirmation du candidat.**
1. Le recruteur choisit le statut « Entretien » : message simple (comportement existant) **ou** entretien vidéo.
2. Le serveur vérifie le créneau (futur + préavis, disponibilités du candidat, indisponibilités, chevauchement avec les autres entretiens du candidat **et** des recruteurs). Refus avec explication et créneaux alternatifs.
3. Le candidat reçoit la proposition (email + notification) et **accepte, refuse ou propose un autre créneau**.
4. « Envoyer le lien » n'est possible qu'à l'état CONFIRMÉ, et la disponibilité est **re-vérifiée à cet instant**.
Pourquoi : un créneau libre dans un agenda n'est pas un accord. La confirmation évite les absences et protège le candidat.

**Cycle de vie** : `PROPOSÉ → CONFIRMÉ | REFUSÉ | REPROGRAMMATION → LIEN_ENVOYÉ → EN_COURS → TERMINÉ → DÉCISION`, plus `ANNULÉ` et `ABSENCE_CANDIDAT`. Chaque transition est validée côté serveur (état **et** rôle) et historisée (qui, quand).
**Décision** : « Retenu » met la candidature au statut existant « embauché », « Rejeté » à « rejeté ». Motif interne obligatoire (jamais visible du candidat), message optionnel au candidat, **verrouillée** : le statut ne peut plus être changé à la main, seul un administrateur la rouvre (motif obligatoire, historique + journal d'audit).
**Dates** : stockées en UTC, saisies et affichées dans le fuseau de chaque utilisateur (Profil > Fuseau horaire). Une heure locale inexistante (saut d'heure d'été) est refusée au lieu d'être décalée.
**Emails d'entretien** (proposition, lien, annulation, réponse du candidat) sont opérationnels : ils partent même si l'utilisateur a coupé les notifications. Les emails de messagerie, d'alerte d'offre et de statut respectent ses préférences.

## 2. Configuration Jitsi (instance existante, non modifiée)
Variables du backend (voir `.env.example`, **aucune valeur secrète dans Git**) :
`JITSI_DOMAIN` (avec le port si besoin), `JITSI_APP_ID`, `JITSI_APP_SECRET`, `JITSI_JWT_SUB` (= `XMPP_DOMAIN`, `meet.jitsi` par défaut), `JITSI_JWT_AUD`, `JITSI_ROOM_PREFIX=emploi`, `INTERVIEW_EARLY_JOIN_MIN=15`, `INTERVIEW_MIN_NOTICE_HOURS=2`.
Côté Jitsi (déjà en place chez vous) : `ENABLE_AUTH=1`, `AUTH_TYPE=jwt`, `ENABLE_GUESTS=0`, `JWT_APP_ID` / `JWT_APP_SECRET`, `JWT_ACCEPTED_ISSUERS` et `JWT_ACCEPTED_AUDIENCES` alignés avec `JITSI_APP_ID`. **Ne modifiez pas** la configuration d'un projet existant sans sauvegarde ; ce projet n'a besoin d'aucun changement du dépôt `basilodev-jitsi` s'il accepte déjà ces valeurs.

Jeton émis (HS256, PyJWT) : `iss` = `aud` = app id, `sub` = XMPP_DOMAIN, `room` = salle de l'entretien, `nbf`/`exp` (15 minutes, jamais au-delà de la fermeture de la salle), `moderator` + `context.user.moderator` + `affiliation` = `owner` (recruteur) ou `member` (candidat). Pas d'email dans le jeton.
Salle : `emploi-<uuid4>`, unique par entretien. Ouverture 15 min avant, fermeture fin prévue + 30 min. Chaque affichage de salle et chaque jeton re-vérifient côté serveur : participant de **cet** entretien, état LIEN_ENVOYÉ/EN_COURS, fenêtre horaire. Un tiers reçoit 404, l'administrateur 403 (il supervise sans entrer).
Aucun enregistrement. Présence minimale (entrée/sortie) conservée.

## 3. HTTPS en local (obligatoire des deux côtés)
Une caméra ou un micro dans une iframe exige que la page **parente** soit aussi en HTTPS.
```bash
mkcert -install && mkcert -cert-file frontend/certs/localhost.pem -key-file frontend/certs/localhost-key.pem localhost 127.0.0.1 <IP_LAN>
cd frontend && NEXT_PUBLIC_API_URL=https://<IP_LAN>:8000 npm run dev:https      # https://localhost:3000
cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 --ssl-keyfile ../frontend/certs/localhost-key.pem --ssl-certfile ../frontend/certs/localhost.pem
```
Installez la racine mkcert (`mkcert -CAROOT`) sur **chaque appareil de test**. Ajoutez l'origine du front à `CORS_ORIGINS`. Réseau local : `JVB_ADVERTISE_IPS` = IP LAN, pare-feu Windows **sans le désactiver** : TCP du port web Jitsi, TCP du port de l'application, UDP 10000, restreints au sous-réseau (`-RemoteAddress LocalSubnet`). Si l'IP change : `PUBLIC_URL`, `JVB_ADVERTISE_IPS`, nouveau certificat mkcert, puis `docker compose up -d --force-recreate` **dans le dossier de Jitsi**.

## 4. Vérifier (à faire dans l'ordre)
1. `cd backend && python -m scripts.verifier_jitsi` : contrôle les claims des deux jetons et l'accès HTTPS à `external_api.js`.
2. Tests automatisés : `python -m pytest -q` (logique, états, JWT, messagerie, API).
3. **Test réel des droits (à faire vous-même, je n'ai pas pu me connecter à votre Jitsi)** : planifiez un entretien, ouvrez la salle en recruteur (navigateur A) et en candidat (navigateur B, fenêtre privée). Le recruteur voit « Couper le micro de tous », « Sécurité », « Participants » ; le candidat n'a que micro, caméra, partage, chat, main levée, plein écran, quitter. Le candidat ne peut pas expulser ni couper les autres.
4. Ouvrez l'URL `/entretiens/<id>/salle` avec un autre compte candidat : 404, aucun jeton. Copiez le nom de salle dans un navigateur sans jeton : refusé par Jitsi (invités désactivés).

## 5. Dépannage
- **« Impossible de charger la visioconférence »** : certificat Jitsi non approuvé sur cet appareil, mauvaise IP/port, Jitsi arrêté.
- **Caméra bloquée** : la page de l'application n'est pas en HTTPS.
- **Jitsi demande un mot de passe / refuse** : `sub` ≠ `XMPP_DOMAIN`, `iss`/`aud` ≠ `JWT_ACCEPTED_*`, secret différent, ou horloge du serveur décalée (jeton `nbf`/`exp`).
- **Le recruteur n'est pas modérateur** : vérifiez `moderator`, `context.user.moderator` et `affiliation`.
- **« Aucune disponibilité déclarée »** : le candidat doit remplir Disponibilités (ou mettre `INTERVIEW_REQUIRE_AVAILABILITY=0`, déconseillé).

## 6. Production
VPS Linux dédié (ou sous-domaine) **séparé** de vos autres projets, domaine + Let's Encrypt, UDP 10000 ouvert, secrets **différents** de ceux de test, `SECRET_KEY` et `JITSI_APP_SECRET` longs et aléatoires, sauvegardes, `SEED_DEMO=0`. Aucun enregistrement : si vous en voulez un plus tard, il faudra le consentement explicite des deux parties (non implémenté volontairement).

## 7. Messagerie : règles (toutes côté serveur)
Seuls le recruteur (sur **ses** offres) et l'administrateur (modération) **ouvrent** une conversation ; un candidat qui tente l'appel direct reçoit **403** et l'essai est journalisé. Le candidat répond uniquement si la conversation est ouverte, ouverte par l'entreprise, avec au moins un message du recruteur, et si sa candidature n'est pas rejetée (sinon lecture seule). Le recruteur clôture/rouvre. Texte brut (balises retirées), 2000 caractères, 10 messages/minute, pas de pièces jointes, signalement vers l'administrateur, masquage par la modération, lecture admin tracée. Emails regroupés : 1 toutes les 15 minutes par conversation et destinataire ; le compteur de l'interface est immédiat (interrogation toutes les 7 s).
