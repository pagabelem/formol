# RGPD : mesures implémentées

| Obligation | Mise en œuvre |
|---|---|
| Consentement | case obligatoire au dépôt (refus 422 côté API), horodaté dans `candidats.consentement_at` |
| Information | texte de consentement sous le formulaire, mention de l'absence de nom/âge/adresse dans le score |
| Droit d'accès et portabilité (art. 15, 20) | `GET /me/export` : JSON complet, bouton « Exporter mes données » |
| Droit à l'effacement (art. 17) | `DELETE /me/donnees` (candidat, avec suppression du compte), `DELETE /candidatures/{id}/candidat` (recruteur) : supprime base **et fichier** |
| Durée de conservation | `RETENTION_DAYS` (365 par défaut), `POST /admin/purge` supprime les candidats dont tous les CV sont expirés. À brancher sur un cron en production |
| Journal d'accès | table `journal` : consultation d'une fiche, téléchargement d'un CV, export, effacement, purge. Aucune donnée personnelle en clair |
| Minimisation | le candidat ne voit qu'une **estimation** de compatibilité avant de postuler (désactivable par l'administrateur), jamais le score interne ni le classement ; les noms sont floutés par défaut côté recruteur |
| Emails | liens d'activation et de mot de passe à durée limitée (48 h / 60 min), mot de passe : lien à usage unique ; historique des envois visible de l'admin ; notifications désactivables par le candidat |
| Sécurité | bcrypt, JWT à durée limitée, contrôle de rôle sur chaque endpoint, un recruteur n'accède qu'à ses offres |
| Décision automatisée (art. 22) | aucune décision automatique : le score trie, un humain change le statut |
| Sous-traitant LLM | si `LLM_PROVIDER=anthropic`, le texte du CV est envoyé à un tiers : à mentionner dans l'information et le registre ; `ollama` garde tout en local |

À compléter dans le rapport : base légale retenue, registre des traitements, durée de conservation justifiée, analyse d'impact (AIPD) simplifiée, procédure en cas de violation de données.
