# Update

## Version interne : v1a.1a.1a.1a (Austerlitz)

1a. = Version de l'éditeur Orvyx
1a. = Version de TileMapEd 
1a. = Version de SpritEd
1a = Version de CodEd

## Orvyx: -- Roadmap

### v0.0.0.1a — État actuel (alpha)

#### CLI
- Commandes : `init`, `run`, `build`, `export`, `open`, `doctor`, `version`, `clean`
- `doctor` : versions par dépendance, check Python/Qt/OpenGL
- Packaging PyPI fonctionnel (`pyproject.toml`, build dynamique depuis `__init__.py`)

#### Architecture éditeur
- 3 sub-éditeurs intégrés : CodEd, SpritEd, TileMapEd
- Système de thèmes réactif (`OrvyxApp` + `_AppSignals` : `theme_changed`, `language_changed`)
- i18n JSON complet (en/fr) via `t(key)`
- Gestion de projet (`ProjectManager`) : création, ouverture, sauvegarde `.orvyx`,
  templates de scène (Empty, Platformer, Top-down, RPG)

#### Modèles partagés (`orvyx/core/`)
- `tilemap.py` : `TilemapDocument` partagé editor/engine, formats Tiled (`.tmj`) et Orvyx (`.omap`)
- `sprite.py` : `SpriteDocument` en PIL pur, format natif `.osprite`

---

### v0.0.0.2 — Engine runtime

- `orvyx/engine/orvyx_engine.py` : boucle Pyglet/Pymunk consommant `orvyx/core/`
- `orvyx/core/project.py` : lecture du manifest `.orvyx` côté engine (résolution,
  fps, scène d'entrée, assets)
- Preview embarquée dans l'éditeur (subprocess + `QWindow.fromWinId()` + IPC socket/JSON)
- Chargement des scènes templates (Platformer / Top-down / RPG) par l'engine

---

### v0.0.0.3 — Build & export

- `build_cmd` : packaging exécutable (PyInstaller ou équivalent)
- `export_cmd` : export multi-plateforme (Linux / Windows / Web ?)
- Gestion des assets dans le build final (sprites, tilemaps, sounds)

## TileMapEd: -- Roadmap

### v0.0.0.1a — État actuel (alpha)

#### Modèle de données — ✅ fait
- `orvyx/core/tilemap.py` : `TilemapDocument`, `TileLayer`, `ObjectLayer`,
  `ImageLayer`, `TilesetRef`, `TilemapObject`
- Undo/redo (`UndoStack`)
- Sérialisation Tiled JSON (`.tmj`) et format natif Orvyx (`.omap`)
- Opérations de peinture : `paint_tile`, `paint_rect`, `paint_stamp`,
  `erase_tile`, `erase_rect`, `flood_fill`

#### Canvas — ✅ fait
- `tilemap_canvas.py` (661 lignes) : rendu multi-layers, zoom, grille,
  hover/paint/pick de tuiles, sélection de stamp

#### Tileset panel — ✅ fait
- `tileset_panel.py` (435 lignes) : sélection de tuiles et stamps depuis le tileset

#### Layers panel — ✅ fait
- `layers_panel.py` (446 lignes) : `LayerItem` + `LayersPanel`
  - visibilité, lock, opacité par layer
  - renommage, duplication, suppression, réordonnancement (move up/down)
  - menu d'ajout (tile / object / image layer)
  - thème réactif

#### Tab container — ✅ fait
- `tilemap_editor_tab.py` (824 lignes) :
  - `NewMapDialog`, `ResizeMapDialog`, `TilemapStatusBar`
  - Menu, toolbar intégrée (`_build_toolbar`), shortcuts
  - Sélection d'outils (`_select_tool`)
  - Fichier : nouveau, ouvrir, sauvegarder, sauvegarder sous
  - Resize de carte avec dialog
  - Dialog "Propriétés de la carte"
  - Export JSON (Tiled) et export PNG aplati
  - Toggle grille, gestion undo/redo, thème réactif
  - Statusbar : coordonnées, GID, zoom, outil actif, layer actif, taille carte

---

### v0.0.0.2 — Édition avancée

- `tilemap_toolbar.py` — extraction de la toolbar dans un widget dédié
  (actuellement intégrée dans `tilemap_editor_tab.py`)
- Outils objets : placement/édition de `TilemapObject` (rect, point, polygone, ellipse)
  dans l'`ObjectLayer`
- Sélection / copier-coller de zones de tuiles (au-delà du stamp tileset)
- Redimensionnement de carte avec ancrage (actuellement resize simple top-left)
- Export PNG par layer (au lieu d'un seul aplati)
- Tilesets externes (chargement depuis fichier `.tsx`/`.json` séparé)
- Sauvegarde/chargement format natif `.omap` depuis l'UI (actuellement Tiled
  `.tmj` uniquement dans `_on_save`/`_on_open`)

---

### v0.0.0.3 — Interop & engine

- Lecture `.omap` par l'engine pour le rendu runtime
- Animations de tuiles (Tiled `tileanimation`)
- Calques de collision dédiés (lien avec Pymunk)

### v0.0.0.1a — En cours (alpha)

#### Modèle de données — ✅ fait
- `tilemap_document.py` (→ `orvyx/core/tilemap.py`) :
  `TilemapDocument`, `TileLayer`, `ObjectLayer`, `ImageLayer`, `TilesetRef`
- Undo/redo (`UndoStack`)
- Sérialisation Tiled JSON (`.tmj`) et format natif Orvyx (`.omap`)
- Opérations de peinture : `paint_tile`, `paint_rect`, `paint_stamp`,
  `erase_tile`, `erase_rect`, `flood_fill`

#### Canvas — ✅ fait
- `tilemap_canvas.py` : rendu multi-layers, zoom, grille

#### Tileset panel — ✅ fait
- `tileset_panel.py` : sélection de tuiles depuis le tileset

#### Export — partiel (présent dans le tab actuel)
- Export JSON/Tiled (`to_tiled_dict`)
- Export PNG aplati (rendu canvas → QPixmap)
- Dialog "Propriétés de la carte" (dimensions, tilesets, layers, orientation)

#### Restant à faire pour v0.0.0.1a
- `tilemap_toolbar.py` — barre d'outils (6 outils définis : à lister/implémenter
  dans le widget)
- `tilemap_editor_tab.py` — tab container intégrant canvas + tileset panel + toolbar
  + layers panel + statusbar
- `layers_panel.py` — panneau de gestion des couches (visibilité, ordre, renommage)

---

### v0.0.0.2 — Édition avancée

- Outils objets : placement/édition de `TilemapObject` (rect, point, polygone, ellipse)
- Sélection / copier-coller de zones de tuiles
- Redimensionnement de carte avec ancrage (actuellement resize simple)
- Export PNG par layer (au lieu d'un seul aplati)
- Tilesets externes (chargement depuis fichier `.tsx`/`.json` séparé)

---

### v0.0.0.3 — Interop & engine

- Lecture `.omap` par l'engine pour le rendu runtime
- Animations de tuiles (Tiled `tileanimation`)
- Calques de collision dédiés (lien avec Pymunk)

## SpritEd: -- Roadmap

### v0.0.0.1a — État actuel (alpha)

#### Modèle de données — ✅ fait
- `orvyx/core/sprite.py` : `SpriteDocument`, `LayerData` en PIL pur (zéro Qt)
- Undo/redo (snapshot-based, 64 niveaux max)
- Sérialisation format natif Orvyx (`.osprite`, JSON + PNG base64)
- Wrapper Qt (`sprite_data.py`) : `pil_to_qimage`, `qimage_to_pil`, `composite_qimage`

#### Outils de dessin — ✅ fait
- Pencil, Eraser, Fill (flood fill), Eyedropper, Line, Rect, Circle (Bresenham), Select
- Sélection rectangulaire avec marching-ants, copier/couper/coller/supprimer
- Symétrie horizontale/verticale, dithering, brush size configurable

#### Canvas — ✅ fait
- Zoom, grille de pixels, damier transparence, grille tileset overlay
- Onion skinning (frame précédente en surimpression)

#### Layers — ✅ fait
- Panel avec visibilité, opacité, renommage, duplication, réordonnancement
- Thumbnails (conversion PIL → QImage)

#### Timeline / animation — ✅ fait
- Frame timeline avec drag-and-drop, thumbnails, lecture en boucle
- FPS configurable
- Fenêtre de preview flottante

#### Export — ✅ fait
- Export GIF animé (Pillow + pygifsicle)
- Export spritesheet PNG (horizontal/grid, colonnes configurables)
- Favoris de couleurs avec persistance JSON

#### Fichiers / I/O — ✅ fait
- Nouveau / Ouvrir (PNG) / Sauvegarder (PNG composite)
- Sauvegarde/chargement format natif `.osprite`

---

### v0.0.0.2 — Édition avancée

- Sauvegarde/ouverture `.osprite` depuis l'UI (actuellement seul `_open_sprite`/
  `_save_sprite` gèrent le PNG)
- Outils supplémentaires : courbe de Bézier, dégradé, sélection par couleur (magic wand)
- Palette de couleurs indexée (mode pixel-art strict)
- Import de spritesheet existant → split en frames

---

### v0.0.0.3 — Interop & engine

- Lecture `.osprite` par l'engine pour l'AnimationManager
- Tags d'animation nommés (idle, walk, attack…) sur des plages de frames
- Export direct vers `assets/sprites/` du projet ouvert (`ProjectManager`)

## CodEd — Roadmap

### v0.0.0.1a — État actuel (alpha)

#### Éditeur de base
- Ouverture multi-onglets avec TabBar scrollable
- Fermeture intelligente des onglets (dialog save / discard / cancel)
- Numéros de lignes (gutter)
- Mise en évidence de la ligne active
- Indentation Tab → 4 espaces, Shift+Tab pour désindenter
- Indentation de blocs multi-lignes (sélection + Tab)
- Commentaire / décommentaire rapide (Ctrl+/)
- Auto-closing des paires `( ) [ ] { } " ' \``
- Sélection entourée par une paire (sélection + frappe d'un ouvrant)
- Suppression intelligente des paires (Backspace entre deux délimiteurs)
- Encodage UTF-8 / Latin-1 avec détection automatique

#### Coloration syntaxique
- Python natif (keywords, builtins, strings, triple-quotes, commentaires,
  décorateurs, noms de fonctions/classes, méthodes, self/cls, nombres)

#### LSP — Pyright
- Démarrage / arrêt propre du serveur (subprocess stdio JSON-RPC)
- Handshake initialize / initialized
- Synchronisation temps réel (didOpen, didChange avec debounce 300 ms, didClose)
- Diagnostics en temps réel (soulignage WaveUnderline rouge/jaune/bleu par sévérité)
- Hover documentation (QToolTip après 600 ms)
- Auto-complétion (QCompleter popup, dédupliquée)
- Go to definition (F12, navigation + centerCursor)
- Annulation des requêtes obsolètes (cancelRequest)
- Indicateur d'état LSP dans la barre de statut

#### Recherche
- Find/Replace intégré (Ctrl+F)
- Navigation suivant / précédent (Entrée / Shift+Entrée / ▲▼)
- Sensibilité à la casse (toggle Aa)
- Mode regex (toggle .*)
- Remplacer une occurrence / toutes les occurrences
- Highlights inline (vert pour toutes, orange pour l'occurrence courante)
- Pré-remplissage avec la sélection courante

#### Gestion de projet
- Explorateur de fichiers (QTreeView + QFileSystemModel)
- Ouverture de dossier (Ctrl+Shift+O)
- Menu contextuel arborescence :
  - Nouveau fichier (crée + ouvre l'onglet)
  - Nouveau dossier
  - Renommer (ferme l'onglet si ouvert)
  - Supprimer (fichier ou dossier récursif, avec confirmation)
  - Copier le chemin absolu
- Fichiers ouverts mis en évidence dans l'arbre (OpenFilesDelegate)

#### Interface
- Interface PyQt6 complète avec thèmes clair/sombre
- Icônes QtAwesome (undo, redo, outline, format)
- Barre de statut : position curseur, langage, encodage, nb onglets, état LSP
- Panneau outline (classes, fonctions, méthodes, async, constantes, décorateurs)
  avec navigation par clic
- Toggle outline animé (QVariantAnimation, Ctrl+Shift+O)
- Barre de menu : Fichier (Nouveau, Ouvrir dossier, Sauvegarder, Fermer onglet),
  Édition (Rechercher, Formater)
- Boutons Undo / Redo liés au document actif

#### Outils
- Formatage via Ruff (Ctrl+Shift+F, rechargement sans perte de position curseur)

#### Session
- Sauvegarde et restauration de session (fichiers ouverts, dossier racine,
  onglet actif) dans `~/.config/orvyx/coded_session.json`

---

### v0.0.0.2 — Productivité développeur

Objectif : rendre l'éditeur autonome pour une session de travail complète
sans quitter CodEd.

#### Terminal intégré
- Panel terminal dock en bas (QProcess + QPlainTextEdit en mode terminal)
- Exécution du fichier Python courant (F5)
- Toggle show/hide (Ctrl+`)
- Working directory = racine du projet

#### Exécution Python
- Run file (F5) avec sortie dans le terminal intégré
- Sélection de l'interpréteur Python (chemin `.venv` détecté automatiquement)
- Indicateur d'interpréteur actif dans la barre de statut

#### Recherche globale projet
- Recherche texte dans tous les fichiers du projet (Ctrl+Shift+F remplace le
  raccourci format, format déplacé en Ctrl+Alt+F)
- Panel de résultats avec nom de fichier, numéro de ligne, extrait
- Clic sur un résultat → ouvrir le fichier à la bonne ligne
- Filtres : extensions, sensibilité à la casse, regex

#### Coloration syntaxique étendue
- JSON
- YAML / TOML
- Markdown (titres, bold, italic, code inline, blocs)
- Shell / Bash

### LSP — compléments
- Signature help (`textDocument/signatureHelp`) affiché sous le curseur
- Go to references (`textDocument/references`) dans un panel dédié
- Breadcrumbs de navigation (chemin classe > méthode dans la barre de statut)

#### Éditeur — compléments
- Pliage de blocs (folding) sur les classes et fonctions Python
- Ouverture rapide fichier (Ctrl+P) avec fuzzy search dans le projet
- Historique de navigation back/forward (Alt+← / Alt+→)
- Détection des modifications externes (QFileSystemWatcher)

#### UX
- Palette de commandes (Ctrl+Shift+P) avec les actions principales
- Autosave sur timer configurable (toutes les X secondes)
- Drag & drop de fichiers depuis l'arborescence vers la zone d'onglets

---

### v0.0.0.3 — Qualité & Outillage avancé

Objectif : niveau outillage comparable à un éditeur pro léger.

#### Débogueur intégré (DAP)
- Client Debug Adapter Protocol (debugpy)
- Breakpoints visuels dans le gutter (clic gauche)
- Run in debug mode (F9)
- Panel Variables / Call Stack / Watch
- Step over / into / out (F10 / F11 / Shift+F11)
- Console de debug interactive

#### Git intégré
- Indicateurs de modifications dans le gutter (lignes ajoutées / modifiées /
  supprimées, comme VS Code)
- Statut du dépôt dans la barre de statut (branche courante, nb de modifs)
- Panel Git : staged, unstaged, untracked
- Actions : stage, unstage, commit, diff inline
- Diff viewer (split view ancien / nouveau)

#### Coloration syntaxique étendue
- C / C++
- JavaScript / TypeScript
- HTML / CSS
- Lua
- Rust

#### LSP — compléments
- Rename symbol (`textDocument/rename`)
- Code actions / quick fixes (`textDocument/codeAction`)
- Peek definition (aperçu inline sans changer d'onglet)
- Support multi-serveurs (un LSP par langage actif)

#### Éditeur — compléments
- Multi-curseur (Alt+clic, Ctrl+D pour sélectionner occurrence suivante)
- Mini-map de code (aperçu scrollable sur le côté droit)
- Split editor (vue côte à côte de deux fichiers)
- Snippets configurables (JSON)
- Support `.editorconfig`

#### Gestion de projet avancée
- Support `.gitignore` dans l'arborescence (fichiers ignorés grisés ou cachés)
- Workspace multi-projets (plusieurs dossiers racines ouverts simultanément)
- Filtres d'affichage dans l'arbre (extensions, patterns)

#### UX / Performance
- Chargement lazy des gros fichiers (> 1 Mo) sans bloquer l'UI
- Raccourcis clavier personnalisables (JSON)
- Thèmes personnalisables (JSON, couleurs par token de syntaxe)
- Console de logs développeur (messages LSP, erreurs internes)
