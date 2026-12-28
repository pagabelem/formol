# Plan du rapport technique (et où trouver la matière)

1. **Contexte et objectifs** : reprendre §1 du cahier des charges, ajouter la promesse « score explicable ».
2. **Architecture** : `docs/ARCHITECTURE.md` (schéma, flux, tableau de choix).
3. **Extraction et NLP** : stratégie hybride, taxonomie (`app/data/taxonomy.json`), cas limites rencontrés (mots courants comme « rest », « express » exclus des noms nus, durées avec chevauchement).
4. **Matching** : formule, calibration du cosinus, explication, simulation de poids.
5. **Évaluation** (obligatoire) :
   - *Extraction* : annoter 20 vrais CV (avec accord, ou CV publics), un `.txt` + `annotations.json` dans `backend/evaluation/cvs_reels/`, lancer `python -m evaluation.evaluate_extraction --dir evaluation/cvs_reels`. Rapporter précision, rappel, F1, et 3 erreurs analysées.
   - *Cohérence du classement* : 3 offres, un recruteur volontaire classe 10 CV à l'aveugle, comparer à Formol (corrélation de rang ou top-3 commun). Critère du cahier des charges : au moins 2 cas sur 3 jugés cohérents.
   - *Performance* : mesurer le temps d'analyse (cible < 15 s) et la latence API (cible < 500 ms hors analyse) ; consigner les chiffres.
6. **Sécurité** : bcrypt, octets magiques, rôles, journal.
7. **RGPD** : `docs/RGPD.md` + base légale, registre, AIPD simplifiée.
8. **Biais et limites** : `docs/EQUITE_ET_LIMITES.md`.
9. **Gestion de projet** : planning réel vs prévu, répartition A/B, difficultés.
10. **Perspectives** : OCR, pgvector, Alembic, audit de biais sur corpus réel, retour recruteur pour affiner les poids.

## Conseils pour la compétition
- Mesurez avec de vrais CV : c'est ce qui distingue un projet sérieux d'une démo.
- Montrez un échec et sa correction (une extraction ratée, le repli qui sauve).
- Répétez la démo chronométrée ; gardez une vidéo de secours de 2 minutes.
