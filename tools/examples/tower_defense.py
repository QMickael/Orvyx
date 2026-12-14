"""Écrit la démo tower defense d'Orvyx dans ``orvyx/examples/tower_defense``.

Outil de développement (non livré dans le paquet) : la démo est faite avec
les briques du modèle de projet Tower defense (:mod:`orvyx.core.td_template`),
comme un projet créé depuis le lanceur, puis complétée de deux niveaux, d'un
menu titre, d'un HUD traduit et d'un écran de victoire. Relancer après une
modification du modèle :

.. code-block:: bash

    .venv/bin/python tools/examples/tower_defense.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import td_template as tpl  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "tower_defense"
WIDTH, HEIGHT = 960, 540                 # vue de 320 × 180 (zoom 3)

#: Le gué : une route en S, six emplacements, quatre vagues.
LEVEL_1 = (
    "....................",
    ".T......o.......T...",
    "S.....1...o.........",
    "...o..........o.....",
    "..........4.......5.",
    "....o.........o.....",
    "T.....2...3.....T...",
    "........o...........",
    ".T.............o..6E",
    "..................F.",
    "...T....T...........",
)
WAVES_1 = (
    (1, tpl.GOBLIN, 6, 1.2, 6.0),
    (2, tpl.GOBLIN, 10, 0.8, 8.0),
    (3, tpl.ORC, 3, 2.5, 8.0),
    (3, tpl.GOBLIN, 6, 1.0, 12.0),
    (4, tpl.ORC, 5, 1.8, 8.0),
    (4, tpl.GOBLIN, 12, 0.6, 10.0),
)

#: La passe : une longue route en spirale, huit emplacements, cinq vagues.
LEVEL_2 = (
    "........T......T....",
    "S.................1.",
    "......o.....o.......",
    "....................",
    "..4...........5....T",
    ".........o......o...",
    "o.....E.......6.....",
    "....o.....o.....o...",
    "....................",
    "..3...............2.",
    ".F...T......T.......",
)
WAVES_2 = (
    (1, tpl.GOBLIN, 10, 0.8, 8.0),
    (2, tpl.ORC, 6, 1.5, 8.0),
    (3, tpl.GOBLIN, 20, 0.4, 8.0),
    (3, tpl.ORC, 4, 2.0, 10.0),
    (4, tpl.ORC, 12, 1.0, 8.0),
    (5, tpl.ORC, 18, 0.8, 8.0),
    (5, tpl.GOBLIN, 30, 0.3, 10.0),
)

HUD = {
    "elements": [
        {"type": "text", "text": "hud.status", "anchor": "top_left", "x": 20, "y": 16,
         "size": 18},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.lives", "margin": 30},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.status": "Vies : {vies}    Or : {argent}    Vague {vague}/{vagues}",
        "victory.title": "Les remparts tiennent !",
        "victory.lives": "Vies restantes : {vies}",
        "victory.again": "Rejouer",
    }},
    "en": {"language": "English", "texts": {
        "hud.status": "Lives: {vies}    Gold: {argent}    Wave {vague}/{vagues}",
        "victory.title": "The ramparts hold!",
        "victory.lives": "Lives left: {vies}",
        "victory.again": "Play again",
    }},
}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Tower-defense", title="Les Remparts",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()            # remplacé par les niveaux
    (root / "maps" / "main.tmj").unlink()
    first = tpl.write_level(root, "gue", LEVEL_1, WIDTH, HEIGHT, waves=WAVES_1,
                            victory=[{"action": "wait", "seconds": 2.0},
                                     {"action": "goto", "scene": "scenes/passe.scene"}])
    second = tpl.write_level(root, "passe", LEVEL_2, WIDTH, HEIGHT, waves=WAVES_2,
                             victory=[{"action": "wait", "seconds": 1.5},
                                      {"action": "open_menu", "menu": "victory"}])
    data["scenes"] = [p.relative_to(root).as_posix() for p in (first, second)]
    data["engine"]["title_screen"] = True
    data["version"] = "1.0"
    core_project.write_project(core_project.project_file_path(root, data), data)
    write_json(root / "menus" / "hud.json", HUD)
    write_json(root / "menus" / "victory.json", VICTORY)
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", texts)
    return root


if __name__ == "__main__":
    print(build())
