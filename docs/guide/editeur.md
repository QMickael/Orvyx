# L'éditeur

## La fenêtre

- **Menu Jeu** : projets (lanceur, nouveau, importer, fermer), tout enregistrer,
  lancer, compiler et exporter le jeu, quitter.
- **Menu Paramètres → Préférences** : thème, langue, taille du texte, police
  de CodEd, grille de TileMapEd, dossier des projets…
- **Barre de gauche** : les cinq éditeurs ; dessous, **Tout enregistrer** et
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
  Rendu de tilemap, Particules (bouton **Aperçu…** : l'effet animé, réglé
  avec des curseurs, voir [Particules](moteur.md#apercu)).
- **Projet** : les fichiers du projet. Double-clic sur une scène pour l'ouvrir ;
  glisser une image dans la vue pour créer une entité Sprite.

Toutes les modifications s'annulent (++ctrl+z++).

**Scène → Lancer depuis cette scène** (++shift+f5++) lance le jeu directement
dans la scène affichée, sans menu titre : pratique pour essayer une pièce sans
traverser tout le jeu. La scène est d'abord enregistrée si elle a été
modifiée. ++f5++ lance toujours le jeu depuis son début.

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

## LangEd

Les textes et les dialogues du jeu (`lang/*.json`), toutes les langues côte à
côte. Une colonne par langue ; la langue par défaut vient en premier.

- **Textes** : une ligne par clé (nom d'un personnage, texte d'un script).
  Double-cliquer sur une case pour la remplir, sur la clé pour la renommer.
- **Dialogues** : à gauche les dialogues (`garde`, `ancien`…), à droite leurs
  répliques, une ligne par réplique. **Ajouter une réplique** (++ctrl+enter++)
  l'insère après la ligne choisie, dans toutes les langues. Un dialogue à
  choix ([format](moteur.md#choix-conditions-et-actions)) montre ses textes
  (répliques et choix) dans l'ordre du fichier, à traduire ; ses choix,
  conditions et actions sont gardés tels quels.
- **Traductions manquantes** : une case vide alors qu'une autre langue a le
  texte est surlignée ; un dialogue incomplet a une icône d'alerte. La barre
  d'état les compte, et le bouton d'alerte n'affiche qu'elles. Dans la
  langue par défaut, une case vide n'est pas un manque : le jeu affiche la
  clé (« Ancien »).
- **Ajouter une langue** (++ctrl+n++) : son code (`es`, `pt-BR`…). Le fichier
  `lang/<code>.json` est créé et le manifeste mis à jour à l'enregistrement.

Chaque modification s'annule (++ctrl+z++). **Enregistrer** écrit tous les
fichiers ; **Relire les fichiers** reprend ceux du disque (modifiés à la main
ou par un autre outil). Le jeu lancé les relit seul (voir le
[moteur](moteur.md)).

## Thèmes et langue

Quatorze thèmes (Dracula, Nord, Monokai, One Dark, GitHub, Catppuccin…) : tout
l'éditeur les suit, vues de dessin comprises. L'interface existe en français et
en anglais ; le changement s'applique sans redémarrer.
