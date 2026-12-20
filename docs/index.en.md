# Orvyx

**Orvyx** is a 2D game engine written in Python, together with a complete
editor: you create a project, draw its sprites, compose its scenes and tile
maps, set up dialogues, menus and AI, then run the game — without leaving the
editor, and often without writing a single line of code.

!!! warning "Alpha version"
    Orvyx is under development: formats and settings may still change from
    one version to the next.

## The editor {#lediteur}

Seven editors, gathered in a single window:

| Editor | To… |
|---|---|
| **ScenEd** | compose scenes: entities, components (sprite, collider, camera, AI…), hierarchy |
| **TileMapEd** | draw tile maps, orthogonal or isometric (format compatible with [Tiled](https://www.mapeditor.org/)) |
| **SpritEd** | draw pixel art sprites, with layers and animation |
| **CodEd** | write the game's Python code (completion, errors, formatting) |
| **LangEd** | translate the game's texts and dialogues |
| **ScreenEd** | compose the game's menus (title, pause, options…) |
| **LogicEd** | describe the game's logic as node graphs, without code |

They all follow the open project and share the same theme (14 to choose from,
light and dark) and the same language (English, French, German, Spanish or
Italian).

## The engine {#le-moteur}

The engine runs the game: it draws scenes and maps, and handles physics,
collisions, animations, lighting and visual effects, sounds, character AI,
dialogues, menus, saves and gamepads. The same components serve platformers,
top-down action games, shoot'em ups, tower defense, racing and real-time
strategy games; the [examples](exemples.md) show one of each.

## Where to start {#par-ou-commencer}

- [Install Orvyx](installation.md)
- [Create a first project](tutoriels/premier-projet.md)
- [Keyboard shortcuts](guide/raccourcis.md)
- Contributing: [the code architecture](dev/architecture.md)

## Under the hood {#sous-le-capot}

- Editor: [PySide6](https://doc.qt.io/qtforpython-6/) (Qt 6)
- Engine: [pyglet](https://pyglet.org/) (window, rendering) and [pymunk](https://www.pymunk.org/) (physics)
- Code analysis in CodEd: [pyright](https://github.com/microsoft/pyright); formatting: [ruff](https://docs.astral.sh/ruff/)
