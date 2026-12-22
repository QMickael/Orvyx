<div align="center">

```
 ██████╗ ██████╗ ██╗   ██╗██╗   ██╗██╗  ██╗
██╔═══██╗██╔══██╗██║   ██║╚██╗ ██╔╝╚██╗██╔╝
██║   ██║██████╔╝██║   ██║ ╚████╔╝  ╚███╔╝ 
██║   ██║██╔══██╗╚██╗ ██╔╝ ██╔██╗  ██╔██╗  
╚██████╔╝██║  ██║ ╚████╔╝ ██╔╝ ██╗██╔╝ ██╗
 ╚═════╝ ╚═╝  ╚═╝  ╚═══╝  ╚═╝  ╚═╝╚═╝  ╚═╝
```

**2D game engine and editor in Python**

[Français](https://github.com/QMickael/orvyx/blob/main/README.md) · **English** · [Deutsch](https://github.com/QMickael/orvyx/blob/main/README.de.md) · [Español](https://github.com/QMickael/orvyx/blob/main/README.es.md) · [Italiano](https://github.com/QMickael/orvyx/blob/main/README.it.md)

[![Python](https://img.shields.io/badge/Python-3.10+-3776AB?style=flat-square&logo=python&logoColor=white)](https://python.org)
[![PySide6](https://img.shields.io/badge/Editor-PySide6-41CD52?style=flat-square&logo=qt&logoColor=white)](https://doc.qt.io/qtforpython-6/)
[![pyglet](https://img.shields.io/badge/Engine-pyglet_+_pymunk-7B2FBE?style=flat-square)](https://pyglet.org)
[![Documentation](https://img.shields.io/badge/Docs-readthedocs-8CA1AF?style=flat-square&logo=readthedocs&logoColor=white)](https://my-game-engine-with-python.readthedocs.io/fr/latest/)
[![Licence](https://img.shields.io/badge/License-MIT-22c55e?style=flat-square)](https://github.com/QMickael/orvyx/blob/main/LICENSE.md)
[![PyPI](https://img.shields.io/pypi/v/orvyx?style=flat-square&label=PyPI&color=f59e0b)](https://pypi.org/project/orvyx/)

</div>

---

## What is Orvyx?

A 2D game engine written in Python, with a complete editor: you create a
project, draw your sprites, compose your scenes and tile maps, set up the
dialogues, menus and AI, then run the game — without leaving the editor, and
often without writing a line of code.

![The editor, with the isometric example "Le Village" open in ScenEd](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/editeur.png)

The engine (pyglet and pymunk) handles physics, animations, Tiled maps
(orthogonal, isometric and staggered), collisions, the camera, dialogues with
choices, quests, the inventory, the shop, menus, saving, particles, weather,
pathfinding, state-based AI, gamepads and remappable controls. The game is
built into a standalone executable with `orvyx build`.

> **Alpha version (0.2).** Everything above works and is tested, but the
> formats and the API may still change before 1.0.

## Eight example games

Shipped with the package and made without game scripts: open them from the
editor's launcher (**Examples**) or with `orvyx example`.

| | |
|---|---|
| ![Hop Hop](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/platformer.png) **Hop Hop** — platformer: three levels, moving platforms, spikes, enemies to stomp | ![Baston !](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/brawler.png) **Baston !** — beat'em up: combos, guard, enemy waves, boss |
| ![Le Donjon](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/dungeon.png) **Le Donjon** — top-down: keys, doors, levers, pushable block, boss | ![Le Village](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/village.png) **Le Village** — isometric: quest, hill and stairs, staggered-map interior |
| ![Escadrille](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/shmup.png) **Escadrille** — shoot'em up: auto-scrolling, fan shots, spiral boss | ![Les Remparts](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/tower_defense.png) **Les Remparts** — tower defense: towers to build and upgrade, waves of goblins and orcs |
| ![Grand Prix](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/racing.png) **Grand Prix** — top-down racing: opponents, laps and timers, grass, mud and ice | ![Deux Rives](https://raw.githubusercontent.com/QMickael/orvyx/main/docs/images/readme/strategy.png) **Deux Rives** — real-time strategy: gathering, building, armies against the computer, fog of war |

## The editor

Seven editors in a single window:

| Editor | For… |
|---|---|
| **ScenEd** | composing scenes: entities, components (sprite, physics, camera, dialogue, AI…), hierarchy |
| **TileMapEd** | drawing tile maps (compatible with [Tiled](https://www.mapeditor.org/)), automatic tiles, objects, isometric |
| **SpritEd** | drawing pixel-art sprites, with layers, sheets and animations |
| **CodEd** | writing the game's Python code: autocompletion and errors (pyright), formatting (ruff), terminal |
| **LangEd** | translating the game's texts and writing its dialogues |
| **ScreenEd** | composing the game's menus and interface (title, pause, options, HUD) |
| **LogicEd** | linking inputs, areas, dialogues and AI with node graphs |

The editors follow the open project and share the same theme (14 to choose
from, light and dark) and the same language (French, English, German,
Spanish or Italian, chosen from the system on first launch). A project
launcher shows at startup; the session (project, open files, panel layout)
is restored when reopening.

## Installation

```bash
pip install orvyx
orvyx open          # starts the editor (or: orvyx-editor)
orvyx doctor        # checks the installation
```

Python 3.10 or newer, on Windows, macOS or Linux. pyright ships its own
Node.js: nothing else to install. Options:
`pip install "orvyx[terminal]"` (CodEd's terminal, Linux and macOS),
`pip install "orvyx[build]"` (PyInstaller, for `orvyx build`).

## Command line

| Command | Effect |
|---|---|
| `orvyx open` | starts the editor |
| `orvyx init NAME [--template TEMPLATE]` | creates a project (`empty`, `platformer`, `top-down`, `shmup`, `tower-defense`, `racing`, `strategy`, `rpg`) |
| `orvyx example [NAME [FOLDER]]` | lists the examples, or copies one |
| `orvyx run PROJECT [--scene SCENE]` | runs the game |
| `orvyx check PROJECT` | checks the project's references |
| `orvyx build PROJECT` | builds an executable in `PROJECT/dist/` |
| `orvyx clean PROJECT` | deletes `build/` and `dist/` |
| `orvyx doctor` | checks the installation |
| `orvyx --version` | shows the version |

The command's messages are in French for now.

## Documentation

Everything is on **[my-game-engine-with-python.readthedocs.io](https://my-game-engine-with-python.readthedocs.io/fr/latest/en/)**, in
English, French, German, Spanish and Italian: installation, tutorials (first
project, sprite, tile map, code), editor guide, shortcuts, project format,
developer guide and API reference.

## Code layout

```text
orvyx/
├── core/        shared model, without Qt: project, scene, sprite, map, undo
├── runtime/     game engine (pyglet + pymunk), in managers
├── cli/         the `orvyx` command
├── examples/    the eight example games
└── editor/
    ├── app.py       OrvyxApp: the application and its services
    ├── backend/     settings, session, project, files, running the game
    ├── commands/    commands (save, undo, run the game…)
    ├── i18n/        translations (Qt)
    └── ui/          Design System (common/), window, launcher, dialogs, the 7 editors (tabs/)
```

`core/` does not depend on Qt: the command line, the engine and the editor
read and write the same formats with the same code. Details in [the
architecture](https://my-game-engine-with-python.readthedocs.io/fr/latest/en/dev/architecture/).

## Contributing

```bash
git clone https://github.com/QMickael/orvyx
cd orvyx
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest                    # tests (headless)

pip install -r docs/requirements.txt
mkdocs serve                        # documentation locally
```

The tests also guard the project's rules: no hard-coded color (everything
goes through the theme), translated texts, docstrings (Google style) on every
public element. See [Tests and contributing](https://my-game-engine-with-python.readthedocs.io/fr/latest/en/dev/tests/).
The code, its comments and docstrings are written in French.

## What's new

See the [CHANGELOG](https://github.com/QMickael/orvyx/blob/main/CHANGELOG.md).

## Roadmap

What is done and what is coming: [ROADMAP.md](https://github.com/QMickael/orvyx/blob/main/orvyx/editor/assets/ROADMAP.md)
(also in the editor: Help → About → Roadmap).

## License

MIT — see [LICENSE.md](https://github.com/QMickael/orvyx/blob/main/LICENSE.md).
