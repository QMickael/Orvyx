<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**A lightweight 2D Python game engine built on Pyglet & Pymunk**

[![Python](https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![Pyglet](https://img.shields.io/badge/Pyglet-2.x-7B2FBE?style=flat-square)](https://pyglet.org)
[![Pymunk](https://img.shields.io/badge/Pymunk-7.x-E85D04?style=flat-square)](http://www.pymunk.org)
[![PyQt6](https://img.shields.io/badge/Editor-PyQt6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://www.riverbankcomputing.com/software/pyqt/)
[![License](https://img.shields.io/badge/License-MIT-22c55e?style=flat-square)](LICENSE)
[![Version](https://img.shields.io/badge/Version-0.1_alpha-f59e0b?style=flat-square)]()

</div>

---

## What is Orvyx?

Orvyx is a modular 2D game engine written in Python, designed for indie developers who want full control over their game architecture without the overhead of large frameworks.

It combines **Pyglet** for rendering and windowing, **Pymunk** for rigid body physics, and a custom **PyQt6 editor suite** — all structured around a clean manager-based architecture with lifecycle hooks, event-driven input, and a fixed-step physics loop.

The goal is a self-contained Python engine that can eventually be distributed via PyPI — something closer in spirit to RPG Maker or Godot, but entirely in Python and fully hackable.

---

## Architecture overview

```
orvyx/
├── core/
│   ├── screen_manager.py      # Stack-based screen system with lifecycle hooks
│   ├── input_manager.py       # JSON-driven input bindings + subscription pattern
│   ├── physics_manager.py     # Fixed-step Pymunk loop (1/120s accumulator)
│   ├── animation_manager.py   # State-driven frame sequences from subdirectories
│   ├── save_manager.py        # JSON persistence (positions, scores, checkpoints)
│   ├── camera.py              # World-bounded camera with parallax delta driving
│   └── constants.py           # Collision types, filter categories, tile IDs
├── world/
│   ├── tile_map.py            # CSV-based tilemap loader
│   ├── parallax.py            # Multi-layer background driven by camera delta
│   └── world.py               # Scene assembly (tiles, entities, pickups, spawns)
├── entities/
│   ├── player.py              # Player controller (gamepad + keyboard)
│   ├── enemy.py               # Patrol / chase AI with contact damage
│   ├── bullet.py              # BulletManager + ImpactEffect (Pymunk KINEMATIC)
│   ├── grenade.py             # Physics grenade with explosion radius curve
│   └── pickup.py              # Sensor-based collectibles (tile IDs 17–19)
├── systems/
│   ├── hud.py                 # HUD overlay (health, ammo, score)
│   ├── checkpoint.py          # Checkpoint system (tile ID 21, color feedback)
│   └── transitions.py         # Iris wipe (GLSL) + cinematic zoom (ease-out quad)
└── editor/                    # OrvyxEd — see below
```

---

## Core modules

### `ScreenManager`
Stack-based screen system. Each screen exposes four lifecycle hooks:

| Hook | Called when |
|------|-------------|
| `on_enter()` | Screen is pushed onto the stack |
| `on_exit()` | Screen is popped |
| `on_pause()` | A new screen is pushed on top |
| `on_resume()` | The screen on top is popped |

```python
class GameScreen(Screen):
    def on_enter(self):
        self._build_world()

    def on_resume(self):
        pyglet.clock.schedule_interval(self.update, 1/60)
```

---

### `PhysicsManager`
Fixed-step physics accumulator running at **1/120 s** to keep simulation deterministic regardless of frame rate.

```python
# In your update loop:
physics.accumulate(dt)
# Internally runs as many 1/120s steps as needed,
# then interpolates remainder for smooth rendering.
```

Collision types and filter categories are centralized in `constants.py` to avoid magic numbers across the codebase.

---

### `InputManager`
JSON-driven input bindings with a subscription pattern. Works with keyboard and PS4/generic gamepad.

```json
{
  "jump":    ["SPACE", "BUTTON_0"],
  "fire":    ["F",     "BUTTON_5"],
  "left":    ["Q",     "AXIS_LEFT_X_NEG"],
  "right":   ["D",     "AXIS_LEFT_X_POS"]
}
```

```python
input_manager.subscribe("jump", self._on_jump)
input_manager.subscribe("fire", self._on_fire)
```

---

### `AnimationManager`
State-driven animation loader. Frames are organized in subdirectories named after states (`idle/`, `run/`, `jump/`, `death/`). The manager watches for state transitions and switches frame sequences automatically.

```python
anim.set_state("run")   # switches to run/ frame sequence
anim.set_state("death") # plays once, then holds last frame
```

---

### `Camera`
World-bounded camera that drives parallax layers via delta position each frame.

```python
camera.follow(player)
camera.apply()                        # sets OpenGL projection
parallax.update(camera.delta_x)       # layers scroll at different speeds
```

Supports **camera shake** and **cinematic zoom** (ease-out quadratic over ~3s, post-iris wipe transition).

---

### `BulletManager`
Pool-based bullet system using Pymunk `KINEMATIC` bodies. Collision resolution uses `space.add_post_step_callback` for safe body_type changes during the physics step.

```python
bullet_manager.fire(origin=player.pos, direction=player.facing)
# Collision → ImpactEffect spawned, bullet recycled to pool
```

---

### `SaveManager`
JSON persistence layer. Saves and loads:
- Player position
- Active checkpoint (tile ID 21)
- Per-level high scores

```python
save.save({"pos": player.pos, "level": current_level, "score": hud.score})
data = save.load()
```

---

### Tile ID reference

| ID | Entity |
|----|--------|
| 15 | Player spawn |
| 16 | Enemy spawn |
| 17 | Pickup — health |
| 18 | Pickup — ammo |
| 19 | Pickup — special |
| 20 | Level exit |
| 21 | Checkpoint |

---

## OrvyxEd — The editor

OrvyxEd is a **PyQt6-based editor suite** built alongside the engine. The engine preview runs as a subprocess (Pyglet + Pymunk), its window handle is embedded in Qt via `QWindow.fromWinId()`, and editor ↔ engine communication uses sockets or JSON files.

```
editor/
├── main_window.py         # Main window — menu bar, toolbar, splitter layout
├── settings/              # JSON-based settings, theme pipeline, font-size injection
├── i18n/                  # i18n system — t(key), en.json / fr.json
├── theme.py               # Theme tokens — dark / light, editor colors, syntax colors
└── tabs/
    ├── codEd/             # Code editor (see below)
    ├── tileMapEd/         # Tilemap editor (planned)
    └── spritEd/           # Sprite editor (planned)
```

---

### codEd — Code editor

A full-featured code editor tab inside OrvyxEd.

**Editing**
- Multi-tab editing with scrollable tab bar
- Line numbers + active line highlight
- Tab → 4 spaces, Shift+Tab to dedent, block indentation on selection
- `Ctrl+/` to comment / uncomment (respects indentation level)
- Auto-closing pairs — `( ) [ ] { } " ' \`` with smart skip and pair-delete on Backspace
- Surround selection by typing an opening delimiter

**Search**
- `Ctrl+F` — Find / Replace bar with inline highlights
- Next / previous navigation (`Enter` / `Shift+Enter`)
- Case-sensitive and regex modes
- Replace one or all occurrences

**Syntax highlighting**
- Python — keywords, builtins, strings, triple-quotes, comments, decorators, function/class names, numbers
- More languages planned (v0.0.0.2+)

**LSP — Pyright**
- Real-time diagnostics (WaveUnderline, color-coded by severity)
- Hover documentation (QToolTip after 600 ms)
- Auto-completion popup (deduplicated, keyboard-navigable)
- Go to definition (`F12`)
- Request cancellation for stale responses
- LSP status indicator in the status bar

**Project**
- File tree (`QTreeView` + `QFileSystemModel`)
- Open files highlighted in the tree
- Right-click context menu: new file, new folder, rename, delete, copy path
- Session restore — open files, active tab, root folder persisted to `~/.config/orvyx/coded_session.json`

**Code analysis**
- Outline panel — classes, functions, async, constants, decorators
- Click-to-navigate from outline to line
- Animated toggle (`Ctrl+Shift+O`)

**Tooling**
- Ruff formatter (`Ctrl+Shift+F`) with cursor position preservation
- Undo / Redo bound to the active document

---

### Planned sub-editors

| Editor | Purpose |
|--------|---------|
| **TileMapEd** | Visual tilemap editor — place tiles, set IDs, export CSV |
| **SpritEd** | Sprite sheet slicer, frame picker, animation preview |

---

## Roadmap

| Version | Focus |
|---------|-------|
| `v0.1` *(current)* | Core engine + OrvyxEd alpha (codEd) |
| `v0.2` | Terminal intégré, run file (F5), global search, LSP signature help |
| `v0.3` | DAP debugger, Git panel, multi-cursor, split editor, mini-map |
| Long term | PyPI distribution, TileMapEd, SpritEd, plugin API |

---

## Requirements

```
python >= 3.11
pyglet >= 2.0
pymunk >= 7.0
PyQt6
qtawesome
pyright          # LSP server (npm install -g pyright)
ruff             # Formatter (pip install ruff)
```

---

## Getting started

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Run the editor
python main.py

# Run the demo game directly
python game/main.py
```

---

## License

MIT — see [LICENSE](LICENSE)

---

<div align="center">
<sub>Built by <a href="https://github.com/QMickael">QMickael</a> — Python · Pyglet · Pymunk · PyQt6</sub>
</div>