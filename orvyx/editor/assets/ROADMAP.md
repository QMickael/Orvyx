# Feuille de route

Orvyx est en **alpha** : l'éditeur et le moteur sont utilisables, les formats
de fichiers peuvent encore changer.

## Fait

### L'éditeur (sprints 0 à 6)

- Un seul système de thèmes, d'icônes et de polices pour tous les éditeurs ;
  l'éditeur en français et en anglais.
- Lanceur de projets, modèles de projet (vide, plateforme, vue de dessus, RPG),
  sessions rouvertes au démarrage.
- Les éditeurs : **ScenEd** (scènes), **TileMapEd** (cartes, compatibles
  Tiled), **SpritEd** (images et animations), **CodEd** (code), avec une
  palette de commandes commune.
- La documentation (guide, tutoriels, référence de l'API).

### Le moteur (sprints 7 et 8)

- Un moteur en managers sur pyglet 3 et pymunk 7 : rendu, caméra, entrées,
  physique et collisions, animations, sons, particules, dialogues et
  langues, scripts.
- Cartes tournées, objets de carte (murs, zones, portes), réglages gardés
  entre deux lancements, sauvegarde de partie, scripts rechargés à chaud,
  météo, éditeur de langues, lancement du jeu sur une scène.

### Créer sans script (sprint 9)

- Actions et conditions prêtes à l'emploi, particules réglables avec aperçu.
- Dialogues à choix et leur éditeur, comportements et états de l'IA, menus.

### Combat et RPG (sprint 10)

- Vérification du projet, dégâts et attaques, défaite et reprise.
- Inventaire, boutique et monnaie, journal de quêtes, portraits.
- Recherche de chemin, transitions de scène, caméra amortie, sauvegarde
  complète, tutoriels.

### Confort, nœuds et isométrique (sprint 11)

- Éditeur : cases à cocher lisibles, CodEd pour JSON, YAML et Markdown,
  console de débogage, vrai terminal, éditeur d'animations, tuiles
  automatiques (terrains de Tiled), commandes du jeu réglables.
- Fond en parallaxe ; export testé automatiquement.
- Logique en **graphes de nœuds** (LogicEd) pour les entrées, les zones, les
  dialogues et l'IA.
- **Jeux isométriques** : cartes en losanges et cartes décalées, dans le
  moteur, TileMapEd et ScenEd ; modèle de projet isométrique ; tuiles et
  objets solides, décor estompé, objets tuiles triés selon leur emprise,
  déplacement à la souris, terrains de 16 tuiles, estrades et escaliers.

## À venir

### Sprint 12

- Le site internet d'Orvyx.
- Une démo de jeu pour chaque genre : plateforme, combat, vue de dessus,
  isométrique.
- La documentation en ligne sur Read the Docs.

### Plus tard

- Export des jeux pour le navigateur (pyglet 3 et Pyodide).
- Cartes hexagonales de Tiled.
- Terminal de CodEd sous Windows.
