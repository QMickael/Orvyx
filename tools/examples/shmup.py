"""Écrit la démo shoot'em up d'Orvyx dans ``orvyx/examples/shmup``.

Outil de développement (non livré dans le paquet) : la démo est faite avec
les briques du modèle de projet Shoot'em up (:mod:`orvyx.core.shmup_template`),
comme un projet créé depuis le lanceur, puis complétée de deux niveaux, d'un
menu titre, d'un HUD et d'un écran de victoire. Relancer après une
modification du modèle :

.. code-block:: bash

    .venv/bin/python tools/examples/shmup.py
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
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import shmup_art as art  # noqa: E402
from orvyx.core import shmup_template as tpl  # noqa: E402
from orvyx.core.scene import SceneDocument  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "shmup"
WIDTH, HEIGHT = 960, 540                 # vue de 320 × 180 (zoom 3)
ROWS = 12                                # hauteur des niveaux (cases) : celle de la vue


class Plan:
    """Plan d'un niveau, rempli par coordonnées (colonne, rangée)."""

    def __init__(self, width: int) -> None:
        self.width = width
        self.grid = [[" "] * width for _ in range(ROWS)]

    def put(self, x: int, y: int, ch: str) -> None:
        self.grid[y][x] = ch

    def rock(self, x0: int, x1: int, y0: int, y1: int) -> None:
        """Roche des colonnes ``x0`` à ``x1``, rangées ``y0`` à ``y1``."""
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                self.put(x, y, "#")

    def floor(self, x0: int, x1: int, top: int = ROWS - 1) -> None:
        """Sol de roche de ``top`` jusqu'en bas."""
        self.rock(x0, x1, top, ROWS - 1)

    def ceiling(self, x0: int, x1: int, bottom: int) -> None:
        """Plafond de roche du haut jusqu'à ``bottom``."""
        self.rock(x0, x1, 0, bottom)

    def rows(self) -> list[str]:
        return ["".join(line) for line in self.grid]


def level_1() -> list[str]:
    """La ceinture : drones, chasseurs, tourelles au sol, une amélioration."""
    p = Plan(100)
    p.floor(0, 99)
    p.floor(14, 20, 10)
    p.floor(40, 47, 9)
    p.floor(72, 80, 10)
    p.ceiling(52, 60, 0)
    p.put(3, 5, "P")
    for x, y in ((22, 3), (26, 7), (30, 5), (46, 2), (49, 6), (64, 3), (67, 7), (88, 4)):
        p.put(x, y, "d")
    for x, y in ((36, 2), (58, 4), (84, 2)):
        p.put(x, y, "z")
    for x in (17, 44, 76):
        top = next(r for r in range(ROWS) if p.grid[r][x] == "#")
        p.put(x, top - 1, "t")
    p.put(24, 5, "u")
    p.put(70, 4, "h")
    return p.rows()


def level_2() -> list[str]:
    """La caverne, puis le boss."""
    p = Plan(110)
    p.floor(0, 109)
    p.ceiling(0, 109, 0)
    p.floor(18, 26, 9)
    p.ceiling(30, 38, 2)
    p.floor(50, 56, 9)
    p.ceiling(60, 66, 2)
    p.put(3, 5, "P")
    for x, y in ((20, 4), (24, 6), (34, 5), (44, 3), (47, 7), (70, 5), (74, 3)):
        p.put(x, y, "d")
    for x, y in ((40, 3), (62, 5), (80, 3)):
        p.put(x, y, "z")
    for x in (22, 53, 85):
        top = next(r for r in range(ROWS) if p.grid[r][x] == "#")
        p.put(x, top - 1, "t")
    p.put(12, 5, "u")
    p.put(58, 5, "h")
    p.put(90, 6, "h")
    p.put(104, 3, "B")
    return p.rows()


HUD = {
    "elements": [
        {"type": "text", "text": "hud.score", "anchor": "top_right", "x": -90, "y": 25,
         "size": 18},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.score", "margin": 12},
        {"type": "text", "text": "menu.new_record", "color": "#ffd966", "margin": 18,
         "if": {"check": "new_record"}},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.score": "Score : {score}",
        "victory.title": "Mission accomplie !",
        "victory.score": "Score : {score}",
        "victory.again": "Rejouer",
    }},
    "en": {"language": "English", "texts": {
        "hud.score": "Score: {score}",
        "victory.title": "Mission complete!",
        "victory.score": "Score: {score}",
        "victory.again": "Play again",
    }},
}


#: L'espace : un peu plus sombre que le jour, pour que réacteurs et cœurs brillent.
SPACE = {"ambient": "#a8a6c8", "glow": 0.7, "vignette": 0.4, "saturation": 1.15,
         "contrast": 1.08, "brightness": 1.05, "tint": "#f4f0ff"}
ENGINE_LIGHT = {"color": "#7ae8ff", "radius": 36.0, "intensity": 0.9, "flicker": 0.2,
                "offset_x": -10.0}
CORE_LIGHT = {"color": "#ffa84a", "radius": 60.0, "intensity": 1.0, "flicker": 0.15}


def light_ships(scene_path: Path) -> None:
    """Le réacteur du joueur et le cœur du croiseur éclairent autour d'eux."""
    doc = SceneDocument.load(scene_path)
    for entity in doc.entities:
        sprite = entity.get_component("Sprite")
        asset = sprite.props.get("asset") if sprite else None
        if asset == tpl.SHIP_IMAGE:
            entity.add_component("Light").props.update(ENGINE_LIGHT)
        elif asset == tpl.BOSS_IMAGE:
            entity.add_component("Light").props.update(CORE_LIGHT)
    doc.save(scene_path)


def title_background() -> px.Canvas:
    """Fond du menu titre : l'espace et ses nébuleuses, une planète, l'escadrille
    qui file vers la droite, le croiseur ennemi au loin."""
    w, h = vitrine.TITLE_SIZE
    c = art.far_space(w, h)
    c.paste(art.near_stars(w, h), 0, 0)
    planet = px.ramp("#3a7ac8", 6)
    c.sphere(380, 230, 90, 90, planet, bias=-0.05,
             texture=lambda x, y: (px.fbm(x / 18, y / 10, 3, seed=5) - 0.5) * 2)
    for y in range(h):                                          # liseré d'atmosphère
        for x in range(w):
            d = math.hypot(x - 380, y - 230)
            if 88 <= d < 92 and x + y < 640:
                c.set(x, y, (150, 220, 255, 200))
    boss = art.boss()
    c.paste(boss.image.resize((72, 72), 0), 380, 40)
    ship = art.ship()
    for k, (x, y) in enumerate(((70, 170), (40, 140), (40, 200))):
        big = ship.image.resize((48 if k == 0 else 36, 28 if k == 0 else 21), 0)
        c.paste(big, x, y)
        for t in range(30):                                     # traînée
            c.set(x - t * 2, y + (14 if k == 0 else 10), (120, 230, 255, max(0, 160 - t * 6)))
    laser = art.laser()
    for x in (130, 160, 190):
        c.paste(laser.image.resize((16, 3), 0), x, 183)
    return c


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Shmup", title="Escadrille",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()            # remplacé par les niveaux
    (root / "maps" / "main.tmj").unlink()
    first = tpl.write_level(root, "level1", level_1(), WIDTH, HEIGHT,
                            end_target="scenes/level2.scene")
    second = tpl.write_level(root, "level2", level_2(), WIDTH, HEIGHT,
                             boss_actions=[{"action": "open_menu", "menu": "victory"}])
    for scene in (first, second):
        light_ships(scene)
        vitrine.add_ambience(scene, SPACE)
    vitrine.write_title(root, title_background(),
                        px.logo("ESCADRILLE", "#7ad8ff", scale=5, outline=(10, 14, 40),
                                shadow=3),
                        background="#06061a", color="#eef4ff", selected="#7ae8ff",
                        flow_y="40%")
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
