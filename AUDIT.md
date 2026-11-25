# Audit Orvyx — avant refactorisation

> Ticket 0.1 de la roadmap (`prompt.txt`). Aucun fichier de code modifié.
> Date : 2026-11-25 — base : commit `5fdd735` + modifications non commitées.

## 1. Vue d'ensemble

| Zone | Lignes | État |
|---|---|---|
| `orvyx/editor/ui` (4 éditeurs + dialogues + thème) | ~15 000 | Fonctionnel, mais monolithique, couleurs en dur |
| `orvyx/core` | ~1 200 | `tilemap.py` et `sprite.py` sont solides, 5 fichiers **vides** |
| `orvyx/runtime` | ~200 | Minimal : fenêtre pyglet + espace pymunk, ne dessine rien |
| `orvyx/engine` | 13 | Démo pyglet qui ouvre une fenêtre **dès l'import**, 3 fichiers vides |
| `orvyx/cli` | ~400 | `init` et `export` cassés ou factices (voir §2) |
| Tests | 0 | Aucun test |

Graphe de dépendances : `cli → editor / runtime`, `editor → core`, `runtime → (rien de core)`.
**Aucune dépendance circulaire.** Aucun import croisé entre les 4 sous-éditeurs. C'est une bonne base.

Fichiers de plus de 500 lignes (classes) :

| Classe | Fichier | Lignes |
|---|---|---|
| `CodeEditorTab` | `editor/ui/tabs/codEd/code_editor_tab.py` | 1129 |
| `SceneCanvasWidget` | `editor/ui/tabs/scenEd/scene_canvas.py` | 948 |
| `SpriteEditorTab` | `editor/ui/tabs/spritEd/sprite_editor_tab.py` | 813 |
| `SceneEditorTab` | `editor/ui/tabs/scenEd/scene_editor_tab.py` | 736 |
| `TilemapCanvas` | `editor/ui/tabs/tileMapEd/tilemap_canvas.py` | 618 |
| `CodeEditor` | `editor/ui/tabs/codEd/code_editor_tab.py` | 614 |
| `TilemapEditorTab` | `editor/ui/tabs/tileMapEd/tilemap_editor_tab.py` | 593 |

`code_editor_tab.py` fait 2706 lignes et contient 3 grosses classes (`CodeEditor`, `FindReplaceBar`, `CodeEditorTab`) plus des helpers.

---

## 2. Bugs bloquants (à corriger AVANT toute refacto)

| # | Problème | Où | Conséquence |
|---|---|---|---|
| B1 | **PySide6 absent de `pyproject.toml`**, qui déclare encore `PyQt6` + `QtPy`, alors que le code n'importe que PySide6 (93 imports) | `pyproject.toml` | `pip install orvyx` → l'éditeur ne démarre pas |
| B2 | **`package-data` faux** : `assets/**/*` et `editor/resources/**/*` ne correspondent à rien. Le wheel 0.1.7 ne contient que `en.json`/`fr.json` | `pyproject.toml` | En install pip : pas d'icônes, **pas de `main.py.tpl`** → la création de projet plante (`project_manager.py:183`) |
| B3 | `pyright-langserver` et `ruff` lancés par nom via le `PATH` | `lsp_client.py:59`, `code_editor_tab.py:1558` | Autocomplétion/format cassés si le venv/pipx n'est pas dans le `PATH` (c'est très probablement le « bug pip » du ticket 3.4) |
| B4 | `NameError` : `LayerItem(idx, layer, …)` avec `idx`/`layer` non définis | `tileMapEd/layers_panel.py:345` | Plante à chaque `set_document()` / `_rebuild()` |
| B5 | `orvyx init` écrit un `project.orvyx` en pseudo-TOML et pas de `main.py`, alors que l'éditeur, `run` et `build` attendent du JSON + `main.py` | `cli/commands/init.py` | `orvyx init x && orvyx run x` plante |
| B6 | `orvyx export` écrit un faux zip contenant `"fake_export_package"` | `cli/commands/export.py` | Trompeur pour l'utilisateur |
| B7 | `doctor` vérifie PyQt6/QtPy au lieu de PySide6, et contient du code mort après `return` qui appelle `warn` (non définie) | `cli/commands/doctor.py:78-84` | Faux diagnostic |
| B8 | Couleurs favorites sauvegardées dans `~/editor/ui/tabs/spritEd/user_colors.json` | `spritEd/favorite_colors.py:4` | Crée un dossier parasite dans le home |
| B9 | `@dataclass` utilisé sans import | `editor/backend/project.py` | Plante à l'import (fichier inutilisé pour l'instant) |
| B10 | Thème `"auto"` → `dracula` (sombre), mais les canvas testent `theme == "dark"` | `scene_canvas.py:202`, `tilemap_canvas.py:232`, `hierarchy_panel.py:324,334,449` | En mode auto, couleurs claires sur un thème sombre |

Ruff signale aussi 106 imports inutilisés (corrigeables automatiquement avec `ruff check --fix`).

---

## 3. Hygiène du dépôt

- **Pas de `.gitignore`** : 123 fichiers `.pyc` sont suivis par git, ainsi que `dist/`, `orvyx.egg-info/` et `.ruff_cache/`. `.venv/` n'est pas ignoré.
- `requirements.txt` est un `pip freeze` qui mélange runtime, build (`twine`, `build`) et **PySide6 + pyqtdarktheme**, absents de `pyproject.toml`.
- Dépendances déclarées mais jamais importées : `PyQt6`, `QtPy`, `click` (le CLI utilise `argparse`), `jedi`, `asarPy`, `python-xlib`, `six`, `mypy_extensions`, `pytokens`, `parso`, `nodeenv`, `packaging`, `pathspec`, `platformdirs`, `typing_extensions`. La plupart sont des dépendances transitives de pyright/ruff ou du freeze.
- `pyinstaller` (~lourd) est une dépendance runtime alors qu'il ne sert qu'à `orvyx build`.
- **5 numéros de version différents** : `__init__.py` = `0.1.7`, `constants.py` = `Dev 1.1.1.1a`, CHANGELOG = `v1a.1a.1a.1a`, badge README = `0.1 alpha`, commits = `V.0.1.1.1`.
- Le README décrit une architecture qui n'existe pas (`screen_manager.py`, `world/`, `entities/`…), affiche un badge PyQt6 et annonce Python 3.11+ alors que `pyproject` dit 3.10.
- `.readthedocs.yaml` pointe vers `mkdocs.yml` et `docs/requirements.txt`, qui n'existent pas → le build ReadTheDocs échoue.
- `migrate.py` (migration PyQt6 → PySide6) est terminé : il peut partir.
- Les suppressions de `architecture.txt` et `stats.py` ne sont pas commitées.

---

## 4. Problèmes d'architecture

### A1. Le modèle de scène est au mauvais endroit, et il y a 3 formats
- `SceneDocument` (le vrai modèle, avec entités et composants) vit dans `editor/ui/tabs/scenEd/scene_document.py`, donc côté UI.
- `runtime/scene.py` lit un **autre** format (`layers` + `entities` à plat).
- `ProjectManager._make_scene()` génère un 3ᵉ format (entités avec `type`, `x`, `y`), qui fait doublon avec `SceneDocument.from_template()`.
- `core/scene.py`, `node.py`, `component.py`, `transform.py`, `resource.py` sont **vides**.

→ La scène créée avec un nouveau projet n'est pas au format de SceneEd, et le runtime ne comprend ni l'un ni l'autre.

### A2. `engine/` et `runtime/` font doublon
`engine/` ne contient qu'une démo et des fichiers vides. Le seul code qui tourne est dans `runtime/`.

### A3. `ProjectManager` est couplé à Qt
C'est un `QObject` dans `editor/backend`, donc le CLI ne peut pas s'en servir (d'où B5). Le code « trouver le `.orvyx` dans un dossier » est copié 3 fois (`ProjectManager.open`, `runtime/project.py`, `launcher.py`). `orvyx_file` est déduit du champ `name`, donc renommer le projet fait écrire un **nouveau** fichier.

### A4. Trois systèmes d'undo différents
`core/tilemap.py` utilise des commandes (`UndoStack`/`UndoCommand`), `core/sprite.py` et `SceneDocument` font des snapshots, avec des piles maison. Le `CommandManager` du ticket 4.1 ne pourra pas s'appuyer dessus tant qu'ils ne sont pas unifiés.

### A5. Configuration éparpillée
`~/.config/orvyx/settings.json` (`backend/config.py`), `~/.config/orvyx/coded_session.json` (`code_editor_tab.py:1163`), les favoris (B8), plus deux `settings.json` modèles (`assets/config/` et `editor/assets/config/`) qu'aucun code ne lit. Les chemins sont codés en dur alors que `platformdirs` est déjà une dépendance.

### A6. Pas d'interface commune pour les onglets
`MainWindow` appelle `save_session()`, `shutdown()`, `cleanup()`, `refresh_i18n()`, `outline.retranslate()` au cas par cas, avec des `hasattr`. Chaque onglet s'abonne lui-même à `theme_changed` et `language_changed`, avec des noms différents (`apply_theme`, `_on_theme_changed`, `_rebuild_menu`).

### A7. Thème
- `theme.py` (600 lignes) : `apply_dark_theme`/`apply_light_theme` (~300 lignes) sont du **code mort** depuis le passage à `qt_themes`.
- ~260 couleurs en dur (`QColor(...)`, `#rrggbb`, `rgba`), dont `scene_canvas.py` (43), `code_editor_tab.py` (31), `tilemap_canvas.py` (26), `layers_panel.py` (20).
- ~150 appels à `setStyleSheet`, en tête `code_editor_tab.py` (20), `inspector_panel.py` (18), `sprite_editor_tab.py` (16).
- Aucun `QToolBar` ni `QDockWidget` : toutes les barres d'outils sont des `QHBoxLayout` reconstruits à la main dans chaque éditeur (`_build_toolbar` fait 169 lignes dans SpritEd et 124 dans SceneEd).

### A8. i18n
- `fr.json` contient `settings_dialog.tab.main` et `en.json` contient `settings_dialog.tab.scenEd` : la clé est désynchronisée.
- 4 clés utilisées n'existent dans aucun JSON (`settings_dialog.main.*`). `t()` renvoie la clé en silence, donc personne ne le voit.
- ~46 chaînes en dur dans l'UI (`QLabel("…")`, `setToolTip("…")`…) et des `print()` en guise de retour utilisateur (`main_window.py:210,213,229`).
- Les actions de menu `compile`, `game.settings`, `help.doc` et `help.tuto` n'ont pas de handler.

### A9. Nommage
Les dossiers `codEd/`, `scenEd/`, `spritEd/`, `tileMapEd/` et le fichier `newGame_dialog.py` ne suivent pas PEP 8. Le stub `tileMapEd/tilemap_document.py` ne fait que réexporter `core.tilemap`.

---

## 5. Recommandations priorisées

Impact : ★★★ élevé · Effort : S < 1 h, M ≈ 1 session, L > 1 session

### Priorité 0 — Stabilisation (nouveau Sprint 0.5, avant le Sprint 1)

| # | Action | Impact | Effort |
|---|---|---|---|
| R1 | Ajouter un `.gitignore`, faire `git rm --cached` sur `__pycache__`, `dist/`, `*.egg-info`, `.ruff_cache`, et commiter un état propre | ★★★ | S |
| R2 | Corriger `pyproject.toml` : `PySide6` à la place de `PyQt6`/`QtPy`, supprimer les dépendances non importées, déplacer `pyinstaller` dans un extra `[build]`, régénérer `requirements.txt` | ★★★ | S |
| R3 | Corriger `package-data` (`editor/assets/**/*`, `editor/i18n/*.json`, `cli/templates/*`), puis vérifier en installant le wheel dans un venv vierge | ★★★ | S |
| R4 | Lancer pyright/ruff via `Path(sys.executable).parent / "pyright-langserver"` (avec repli sur `shutil.which`) et `sys.executable -m ruff` | ★★★ | S |
| R5 | Corriger B4, B7, B8, B9, B10 et appliquer `ruff check --fix` sur les imports inutilisés | ★★★ | S |
| R6 | Mettre en place `pytest` avec un premier filet de tests : aller-retour `TilemapDocument` (.tmj/.omap), aller-retour `SpriteDocument` (.osprite), aller-retour `SceneDocument`, création de projet, `orvyx init` → `Project.load` | ★★★ | M |
| R7 | Une seule source de version (`orvyx.__version__`, lue ailleurs par `importlib.metadata`), et supprimer `APP_VERSION` | ★★ | S |
| R8 | Supprimer les fichiers vides et morts : `core/{node,component,scene,transform,resource}.py`, `engine/` (ou `runtime/`, à trancher), `backend/serializers/`, `backend/project.py`, `migrate.py`, et `apply_dark/light_theme` dans `theme.py` | ★★ | S |
| R9 | Renommer les dossiers en snake_case (`code_editor/`, `scene_editor/`, `sprite_editor/`, `tilemap_editor/`, `new_game_dialog.py`) **maintenant**, en un seul commit, avant que les sprints suivants ne déplacent du code | ★★ | S |

### Priorité 1 — Modèle et services (à faire avant de migrer l'UI)

| # | Action | Impact | Effort |
|---|---|---|---|
| R10 | Déplacer `SceneDocument` dans `orvyx/core/scene.py`, en faire **le** format unique, supprimer `_make_scene()` et faire lire ce format par le runtime | ★★★ | M |
| R11 | Extraire un `ProjectService` en pur Python dans `core/` (créer, ouvrir, sauvegarder, trouver le `.orvyx`), utilisé par le CLI, le runtime et un `ProjectManager` Qt réduit à un adaptateur de signaux. `orvyx init` réutilise `create()` (corrige B5) | ★★★ | M |
| R12 | Unifier l'undo dans `core/undo.py` (commandes, avec un snapshot comme cas particulier) : c'est le prérequis du ticket 4.1 | ★★ | M |
| R13 | Définir une interface `EditorTab` (`apply_theme`, `retranslate`, `save`, `is_dirty`, `save_session`, `shutdown`) que `MainWindow` appelle sans `hasattr` | ★★ | S-M |
| R14 | Centraliser les chemins utilisateur avec `platformdirs` (settings, session codEd, favoris) : c'est la base du ticket 2.1 | ★★ | S |

### Priorité 2 — Ajustements de la roadmap (`prompt.txt`)

1. **Insérer un Sprint 0.5 « Stabilisation »** (R1-R9) : environ 2 sessions.
2. **Déplacer R10-R12 avant le Sprint 3.** Migrer l'UI des éditeurs alors que le modèle de scène et l'undo vont changer obligerait à retoucher les mêmes fichiers deux fois.
3. **Retirer du ticket 3.4 la partie « bug pip »** : c'est un problème de packaging et de `PATH` (R3 + R4), à corriger dès le Sprint 0.5.
4. **Le `ThemeManager` (1.2) doit exposer des rôles** (`canvas.bg`, `grid`, `selection`…) calculés à partir de la palette `qt_themes`, et ne jamais comparer le nom du thème à `"dark"` (corrige B10 durablement). La moitié du travail existe déjà dans `_build_editor_theme` et `_build_chrome_colors`.
5. **`OrvyxToolBar` (1.1)** : partir de `QToolBar` + `QAction`, ce qui prépare directement le `CommandManager` (4.1).
6. **Ticket 4.2 (découpage de codEd)** : le premier pas, mécanique et sans risque, consiste à sortir `CodeEditor` et `FindReplaceBar` dans leurs propres fichiers. On peut le faire tôt.
7. **Pilote du Sprint 3** : TileMapEd n'est pas le plus petit éditeur (~2 500 lignes, contre ~2 100 pour SceneEd), mais il reste un bon pilote parce que son modèle est déjà dans `core/` et que son undo par commandes est le plus propre.
8. **Ajouter des tests à chaque ticket** : aucun ticket actuel n'en prévoit. Au minimum, un test de non-régression par manager extrait.
9. **Docstrings (5.1)** : choisir le style Google, déjà proche de ce qui existe dans `core/`.
10. **Mettre à jour le README** en même temps que la doc (5.2), puisque l'architecture actuelle ne correspond plus à ce qu'il décrit.

---

## 6. Ce qui est bien et à préserver

- `core/tilemap.py` et `core/sprite.py` : modèles purs, sans dépendance Qt, sérialisables, documentés. C'est le bon modèle à suivre pour la scène.
- Aucun couplage entre les 4 sous-éditeurs, aucune dépendance circulaire.
- Le mécanisme de signaux `theme_changed` / `language_changed` est réactif et déjà utilisé partout. Il suffit de le canaliser.
- Le client LSP (`lsp_client.py`) est isolé et propre ; seul le lancement du processus est à revoir.
- `build` (PyInstaller + `.desktop`) fonctionne et gère le mode frozen via `runtime/paths.py`.
