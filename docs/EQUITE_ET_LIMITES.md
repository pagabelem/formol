# Équité et limites du système

## Ce qui est fait
- Le texte utilisé pour le score (`matching.cv_text_for_matching`) ne contient ni nom, ni contact, ni liens, ni établissements, ni adresse. Il n'y a pas de photo dans le modèle de données.
- Test automatisé (`test_equite_identite_sans_effet_sur_le_score`) : changer nom, email, téléphone ne change pas le score d'un point.
- Preuve en direct : bouton « Preuve d'équité » sur la fiche.
- Interface : noms floutés par défaut, numéros de spécimen.
- Le score n'est jamais présenté au candidat comme une note de valeur, et ne déclenche aucune décision.

## Limites à documenter (rapport et soutenance)
1. **Biais indirects** : retirer le nom ne retire pas les variables corrélées (certains intitulés, lacunes de carrière, formulations). Un modèle d'embeddings reflète les biais de son corpus d'entraînement.
2. **Langue** : un CV rédigé dans une langue minoritaire ou avec une mise en page atypique sera moins bien extrait, donc moins bien classé.
3. **Années d'expérience** : privilégier les années cumulées défavorise les parcours non linéaires.
4. **Taxonomie** : 88 compétences couvrent surtout le numérique ; un autre métier demande une autre taxonomie.
5. **Évaluation** : le jeu synthétique ne mesure pas la diversité réelle des CV. Annoter de vrais CV (avec accord) est indispensable.
6. **Pas d'audit statistique** de disparité entre groupes (impossible sans données démographiques, et leur collecte pose un autre problème RGPD).

## Pistes
Test de sensibilité par perturbation de noms sur un corpus réel ; anonymisation du texte libre par NER avant embedding ; revue humaine obligatoire des rejets ; affichage systématique de l'explication.
