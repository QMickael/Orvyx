"""Écrit la démo plateforme d'Orvyx dans ``orvyx/examples/platformer``.

Outil de développement (non livré dans le paquet) : la démo est faite avec
les briques du modèle de projet Platformer (:mod:`orvyx.core.platformer_template`),
comme un projet créé depuis le lanceur, puis complétée de trois niveaux, d'un
menu titre, d'un HUD et d'un écran de victoire. Relancer après une
modification du modèle :

.. code-block:: bash

    .venv/bin/python tools/examples/platformer.py
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import platformer_art as art  # noqa: E402
from orvyx.core import platformer_template as tpl  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "platformer"
WIDTH, HEIGHT = 960, 540
ROWS = 17                    # hauteur des niveaux (cases) : celle de la vue
GROUND = 14                  # première rangée du sol
FLOOR = GROUND - 1           # rangée des entités posées sur le sol
# Le héros saute à 56 px : 3 cases (48 px) au-dessus de ses pieds au plus.


class Plan:
    """Plan d'un niveau, rempli par coordonnées (colonne, rangée)."""

    def __init__(self, width: int) -> None:
        self.grid = [[" "] * width for _ in range(ROWS)]

    def put(self, x: int, y: int, ch: str) -> None:
        self.grid[y][x] = ch

    def row(self, x0: int, x1: int, y: int, ch: str) -> None:
        for x in range(x0, x1 + 1):
            self.put(x, y, ch)

    def ground(self, x0: int, x1: int, top: int = GROUND) -> None:
        """Sol plein de ``top`` jusqu'en bas, colonnes ``x0`` à ``x1``."""
        for y in range(top, ROWS):
            self.row(x0, x1, y, "#")

    def coins(self, x0: int, x1: int, y: int, step: int = 2) -> None:
        for x in range(x0, x1 + 1, step):
            self.put(x, y, "o")

    def rows(self) -> list[str]:
        return ["".join(line) for line in self.grid]


def level_1() -> list[str]:
    """Courir, sauter, ramasser, écraser une limace, une planche, un drapeau."""
    p = Plan(110)
    p.ground(0, 17)
    p.ground(21, 45)
    p.ground(50, 109)
    p.put(3, FLOOR, "P")
    p.coins(7, 11, 11)
    p.row(14, 16, 11, "B")
    p.put(15, 10, "o")
    p.coins(18, 20, 10, 1)                       # au-dessus du premier trou
    p.put(30, FLOOR, "E")
    p.ground(34, 37, GROUND - 2)                 # une marche de deux cases
    p.row(40, 44, 10, "=")
    p.coins(41, 43, 9)
    p.coins(47, 48, 11, 1)
    p.put(53, FLOOR, "C")
    p.row(60, 61, FLOOR, "^")
    p.put(68, FLOOR, "E")
    p.put(80, FLOOR, "E")
    p.ground(88, 89, GROUND - 1)                 # un escalier
    p.ground(90, 91, GROUND - 2)
    p.ground(92, 93, GROUND - 3)
    p.coins(88, 93, GROUND - 5, 1)
    p.put(104, FLOOR, "D")
    return p.rows()


def level_2() -> list[str]:
    """Plateformes mobiles au-dessus du vide, pics, planches en escalier."""
    p = Plan(120)
    p.ground(0, 20)
    p.put(3, FLOOR, "P")
    p.coins(6, 12, 11)
    p.put(23, 11, "M")                           # traverse le grand trou
    p.coins(25, 31, 8, 3)
    p.ground(35, 60)
    p.put(38, FLOOR, "C")
    p.row(41, 43, FLOOR, "^")
    p.row(45, 49, 11, "=")                      # 48 px : à portée de saut
    p.row(52, 56, 8, "=")
    p.coins(52, 56, 7)
    p.put(50, FLOOR, "E")
    p.put(57, FLOOR, "E")
    p.put(63, 12, "M")
    p.ground(71, 119)
    p.ground(80, 81, GROUND - 2)
    p.put(85, FLOOR, "E")
    p.put(90, 10, "h")
    p.put(95, FLOOR, "E")
    p.row(100, 101, FLOOR, "^")
    p.coins(99, 102, 10, 1)
    p.put(115, FLOOR, "D")
    return p.rows()


def level_3() -> list[str]:
    """Piliers au-dessus du vide, un ascenseur, une corniche, la sortie."""
    p = Plan(130)
    p.ground(0, 12)
    p.put(3, FLOOR, "P")
    for x, top in ((16, 12), (21, 11), (26, 10), (31, 12)):   # piliers
        p.ground(x, x + 1, top)
        p.put(x, top - 2, "o")
    p.ground(36, 60)
    p.put(39, FLOOR, "C")
    p.put(46, FLOOR, "E")
    p.row(50, 51, FLOOR, "^")
    p.put(54, FLOOR, "E")
    p.put(63, 12, "M")                           # ascenseur vers la corniche
    p.ground(67, 90, 9)
    p.put(70, 8, "C")
    p.coins(73, 79, 6)
    p.put(76, 8, "E")
    p.put(84, 8, "E")
    p.ground(91, 129)
    p.row(95, 96, FLOOR, "^")
    p.row(94, 98, 11, "=")
    p.coins(94, 98, 10)
    p.put(105, FLOOR, "E")
    p.put(110, 10, "h")
    p.put(114, FLOOR, "E")
    p.put(124, FLOOR, "D")
    return p.rows()


HUD = {
    "elements": [
        {"type": "image", "image": tpl.COIN_IMAGE, "anchor": "top_right", "x": -92, "y": 25,
         "width": 18, "height": 18},
        {"type": "text", "text": "× {pieces}", "anchor": "top_right", "x": -48, "y": 25,
         "size": 18},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.coins", "margin": 30},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "victory.title": "Bravo !",
        "victory.coins": "Pièces ramassées : {pieces}",
        "victory.again": "Rejouer",
    }},
    "en": {"language": "English", "texts": {
        "victory.title": "Well done!",
        "victory.coins": "Coins collected: {pieces}",
        "victory.again": "Play again",
    }},
}


#: Plein jour : couleurs franches, léger vignettage.
DAYLIGHT = {"saturation": 1.12, "contrast": 1.06, "brightness": 1.02, "vignette": 0.3,
            "tint": "#fff8ec"}


def title_background() -> px.Canvas:
    """Fond du menu titre : ciel, collines, une prairie en tuiles ; à gauche le
    héros en plein saut et un arc de pièces, à droite une limace et le drapeau
    (le milieu reste dégagé pour les boutons)."""
    w, h = vitrine.TITLE_SIZE
    c = art.sky(w, h)
    c.paste(art.hills(w, 180), 0, h - 200)
    tiles = art.tileset()

    def tile(index: int, x: int, y: int) -> None:
        part = px.Canvas(16, 16)
        part.image.paste(tiles.image.crop((index * 16, 0, index * 16 + 16, 16)))
        c.paste(part, x, y)

    ground = h - 40
    for x in range(0, w, 16):
        if 96 <= x < 128:                                   # un trou à sauter
            continue
        tile(tpl.GRASS, x, ground)
        for y in range(ground + 16, h, 16):
            tile(tpl.DIRT, x, y)
    for x in range(384, 432, 16):
        tile(tpl.BRICK, x, ground - 64)
    tile(tpl.FLAG, 446, ground - 16)
    hero = art.hero_frame(3)
    c.paste(hero.image.resize((hero.w * 2, hero.h * 2), 0), 88, ground - 100)
    slime = art.slime_frame(1).mirrored()
    c.paste(slime.image.resize((32, 24), 0), 360, ground - 24)
    coin = art.coin()
    for k in range(4):
        c.paste(coin, 40 + k * 22, ground - 64 - round(26 * math.sin((k + 0.5) / 4 * math.pi)))
    for k in range(3):
        c.paste(coin, 392 + k * 16, ground - 82)
    return c


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Platformer", title="Hop Hop",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()            # remplacé par les niveaux
    (root / "maps" / "main.tmj").unlink()
    levels = (level_1(), level_2(), level_3())
    movers = (None, [{"distance_x": 128.0, "speed": 45.0},
                     {"distance_x": 96.0, "speed": 40.0}],
              [{"distance_x": 0.0, "distance_y": -72.0, "speed": 30.0, "pause": 1.0}])
    scenes = []
    for i, rows in enumerate(levels, 1):
        last = i == len(levels)
        options = {"exit_actions": [{"action": "open_menu", "menu": "victory"}]} if last \
            else {"exit_target": f"scenes/level{i + 1}.scene"}
        path = tpl.write_level(root, f"level{i}", rows, WIDTH, HEIGHT,
                               movers=movers[i - 1], **options)
        scenes.append(path.relative_to(root).as_posix())
    data["scenes"] = scenes
    data["engine"]["title_screen"] = True
    data["version"] = "1.0"
    core_project.write_project(core_project.project_file_path(root, data), data)
    for scene in scenes:
        vitrine.add_ambience(root / scene, DAYLIGHT)
    vitrine.write_title(root, title_background(), px.logo("HOP HOP", "#ffcf3a", scale=6,
                                                           outline=(40, 30, 70), shadow=3),
                        background="#3a78d8", color="#ffffff", selected="#ffe066",
                        flow_y="40%")
    write_json(root / "menus" / "hud.json", HUD)
    write_json(root / "menus" / "victory.json", VICTORY)
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", texts)
    return root


if __name__ == "__main__":
    print(build())
