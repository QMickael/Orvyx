# L'éditeur

## La fenêtre

- **Menu Jeu** : projets (lanceur, nouveau, importer, fermer), tout enregistrer,
  lancer, compiler et exporter le jeu, quitter.
- **Menu Paramètres → Préférences** : thème, langue, taille du texte, police
  de CodEd, grille de TileMapEd, dossier des projets…
- **Barre de gauche** : les quatre éditeurs ; dessous, **Tout enregistrer** et
  **Lancer le jeu** / **Arrêter le jeu**.

Chaque éditeur a ses propres menus, sa barre d'outils et sa barre d'état. Ses
**panneaux** (hiérarchie, calques, explorateur…) se déplacent, se détachent en
fenêtres ou se ferment ; le menu **Vue** de l'éditeur les rouvre. La
disposition est retenue d'une session à l'autre, comme les fichiers ouverts,
l'onglet affiché et la taille de la fenêtre.

## ScenEd

Compose les scènes du jeu.

- **Hiérarchie** : l'arbre des entités. Glisser-déposer pour changer le parent
  ou l'ordre ; un clic sur l'œil ou le cadenas masque ou verrouille une entité ;
  double-clic ou ++f2++ pour renommer ; clic droit pour ajouter un enfant,
  dupliquer, supprimer.
- **Vue** : la scène et ses entités (cartes, sprites, colliders, caméras). Outils
  Sélection, Déplacement, Défilement, Zoom ; grille, aimant, affichage des
  colliders et des caméras.
- **Inspecteur** : les composants de l'entité sélectionnée — Transform, Sprite,
  Corps rigide, Collider boîte ou cercle, Caméra, Script, Source audio,
  Rendu de tilemap.
- **Projet** : les fichiers du projet. Double-clic sur une scène pour l'ouvrir ;
  glisser une image dans la vue pour créer une entité Sprite.

Toutes les modifications s'annulent (++ctrl+z++).

## TileMapEd

Dessine des cartes de tuiles au format Tiled (`.tmj`) : panneau **Calques**
(tuiles, objets, images), panneau **Tilesets** (images découpées en tuiles),
outils crayon, gomme, remplissage, sélection, pipette, tampon ; outils
d'objets (murs, portes, zones, points) et panneau **Objet** pour leurs
propriétés. Voir le [tutoriel](../tutoriels/carte-de-tuiles.md).

## SpritEd

Dessine en pixel art : **Calques** (visibilité, opacité, ordre), **Images** de
l'animation (vitesse en images par seconde, pelure d'oignon), **Couleurs
favorites**, symétries, tramage, grille de tuiles pour les planches, aperçu
animé. Importe une planche PNG (découpée en images de l'animation) ;
exporte en GIF ou en planche PNG. Voir le
[tutoriel](../tutoriels/sprite-dans-une-scene.md).

## CodEd

Éditeur de code avec explorateur du projet, structure du fichier, complétion,
erreurs et définitions (pyright), formatage (ruff), recherche et remplacement.
Voir le [tutoriel](../tutoriels/coder-avec-coded.md).

## Thèmes et langue

Quatorze thèmes (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…) : tout
l'éditeur les suit, vues de dessin comprises. L'interface existe en français et
en anglais ; le changement s'applique sans redémarrer.
