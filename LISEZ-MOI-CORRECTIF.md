# Correctif v3.0.1 : cloche de notifications qui débordait

3 fichiers à remplacer (chemins relatifs à la racine du projet). Rien à reconstruire côté backend, aucune migration.

## Cause
La classe de placement de la cloche s'appelait `side`, nom déjà utilisé par toute la barre latérale (`.side` : sticky, 100 vh, fond sombre). La cloche devenait une seconde colonne de la hauteur de l'écran qui repoussait le libellé « Notifications » et le bloc utilisateur hors du cadre.

## Corrections
- `frontend/components/NotificationBell.jsx` et `frontend/app/globals.css` : classes renommées `in-side` / `in-top` (plus de collision) ; panneau de notifications placé correctement sur mobile (sous la barre, ou en bas d'écran depuis la barre latérale) ; la barre publique ne déborde plus à 390 px.
- `frontend/app/messages/page.js` + `globals.css` : la classe `me` des bulles de la messagerie entrait en collision avec la classe `.me` du bloc utilisateur de la barre latérale (le texte et l'heure s'affichaient côte à côte) ; renommée `mine`.

## Appliquer
Dézippez à la racine du projet en remplaçant les fichiers, puis `docker compose up --build frontend` (ou relancez `npm run dev`) et rechargez avec Ctrl+F5.
