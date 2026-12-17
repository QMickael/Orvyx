"""Écrit la démo de stratégie d'Orvyx dans ``orvyx/examples/strategy``.

Outil de développement (non livré dans le paquet) : la démo est faite avec
les briques du modèle de projet Stratégie (:mod:`orvyx.core.rts_template`),
comme un projet créé depuis le lanceur, puis complétée de deux cartes, d'un
menu titre, d'un HUD traduit et d'un écran de victoire. Les cartes sont
tracées ici (:func:`carte`) : un graine fixe, toujours la même carte.
Relancer après une modification du modèle :

.. code-block:: bash

    .venv/bin/python tools/examples/strategy.py
"""

from __future__ import annotations

import json
import math
import random
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import rts_art as art  # noqa: E402
from orvyx.core import rts_template as tpl  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "strategy"
WIDTH, HEIGHT = 960, 540                 # vue de 480 × 270 (zoom 2)


def carte(width: int, height: int, starts: dict[int, tuple[int, int]], *, seed: int,
          river: bool = False, fords: tuple[int, ...] = ()) -> list[str]:
    """Une carte de ``width`` × ``height`` cases : chaque camp ``starts`` (case
    de son forum) a autour de lui bois, baies, or et pierre ; des bosquets et
    des mines au milieu ; une rivière verticale (``river``) que l'on passe aux
    lignes ``fords``."""
    rng = random.Random(seed)
    grid = [["." for _ in range(width)] for _ in range(height)]

    def put(c: int, r: int, ch: str) -> None:
        if 0 < c < width - 1 and 0 < r < height - 1 and grid[r][c] == ".":
            grid[r][c] = ch

    if river:
        c = width // 2
        for r in range(height):
            c = max(width // 2 - 3, min(width // 2 + 3, c + rng.choice((-1, 0, 0, 1))))
            if r not in fords and r - 1 not in fords and r + 1 not in fords:
                for dc in (0, 1):
                    grid[r][c + dc] = "~"
    free = {(c, r) for sc, sr in starts.values()
            for c in range(sc - 4, sc + 6) for r in range(sr - 4, sr + 6)}

    def clump(cx: int, cy: int, ch: str, count: int, spread: int) -> None:
        for _ in range(count):
            c, r = cx + rng.randint(-spread, spread), cy + rng.randint(-spread, spread)
            if (c, r) not in free:
                put(c, r, ch)

    for sc, sr in starts.values():                        # de quoi démarrer, vers le centre
        sx = 1 if sc < width // 2 else -1
        sy = 1 if sr <= height // 2 else -1
        clump(sc + 9 * sx, sr + sy, "T", 18, 2)
        clump(sc + 2 * sx, sr + 6 * sy, "B", 4, 1)
        clump(sc + 7 * sx, sr + 8 * sy, "G", 3, 1)
        clump(sc - 2 * sx, sr + 9 * sy, "P", 3, 1)
    for _ in range(9):                                    # bosquets et mines au milieu
        clump(rng.randint(6, width - 7), rng.randint(4, height - 5), "T", 10, 2)
    for ch in "GGPP":
        clump(rng.randint(width // 3, 2 * width // 3), rng.randint(4, height - 5), ch, 3, 1)
    for camp, (sc, sr) in starts.items():
        grid[sr][sc] = str(camp)
    for c in range(width):                                # bordure d'arbres
        for r in (0, height - 1):
            grid[r][c] = "T" if rng.random() < 0.6 else "."
    return ["".join(row) for row in grid]


PLAINE = carte(56, 36, {1: (8, 8), 2: (46, 26)}, seed=7)
RIVES = carte(64, 40, {1: (8, 20), 2: (54, 8), 3: (54, 31)}, seed=12, river=True,
              fords=(9, 20, 31))

HUD = {"elements": [
    {"type": "text", "text": "hud.stocks", "anchor": "top_left", "x": 16, "y": 12, "size": 16},
]}

VICTORY = {
    "opaque": False, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "button", "text": "victory.next", "action": [
            {"action": "close_menu"}, {"action": "goto", "scene": "scenes/rives.scene"}],
         "if": {"check": "scene", "scene": "scenes/plaine.scene"}},
        {"type": "button", "text": "menu.restart", "action": {"action": "restart"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.stocks": "Nourriture {nourriture}   Bois {bois}   Or {or}   Pierre {pierre}"
                      "   Population {population}/{population_max}",
        "victory.title": "Victoire !",
        "victory.next": "Carte suivante",
    }},
    "en": {"language": "English", "texts": {
        "hud.stocks": "Food {nourriture}   Wood {bois}   Gold {or}   Stone {pierre}"
                      "   Population {population}/{population_max}",
        "victory.title": "Victory!",
        "victory.next": "Next map",
    }},
}


#: Un bel après-midi : couleurs chaudes, léger vignettage.
AFTERNOON = {"saturation": 1.1, "contrast": 1.05, "brightness": 1.02, "vignette": 0.3,
             "tint": "#fff4e4"}


def title_background() -> px.Canvas:
    """Fond du menu titre : la rivière qui sépare les deux camps, leurs
    bâtiments et leurs soldats de part et d'autre, la forêt."""
    w, h = vitrine.TITLE_SIZE
    c = px.Canvas(w, h)
    tiles = art.tileset(tpl.TILESET_COLUMNS)
    cols = tpl.TILESET_COLUMNS
    river = {r: 14 + round(2 * math.sin(r / 3)) for r in range(h // 16 + 1)}

    def tile(i: int, x: int, y: int) -> None:
        part = px.Canvas(16, 16)
        part.image.paste(tiles.image.crop((i % cols * 16, i // cols * 16, i % cols * 16 + 16,
                                           i // cols * 16 + 16)))
        c.paste(part, x, y)

    def water(col: int, r: int) -> bool:
        return r in river and river[r] <= col <= river[r] + 1 and r not in (7, 8)

    for r in range(h // 16 + 1):
        for col in range(w // 16 + 1):
            if water(col, r):
                tile(tpl.WATER, col * 16, r * 16)
                continue
            mask = 0
            for bit, (dc, dr) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))):
                if water(col + dc, r + dr):
                    mask |= bit
            base = tpl.GRASS2 if px.hash01(col, r, 4) < 0.15 else tpl.GRASS
            tile(tpl.SHORES + mask if mask else base, col * 16, r * 16)
    pine = art.tree()
    for k in range(60):
        x, y = int(px.hash01(k, 1, 9) * w), int(px.hash01(k, 2, 9) * 60) + (0 if k % 2 else 200)
        if abs(x - 240) > 50:
            c.paste(pine, x, y)
    blue, red = tpl.CAMP_COLORS[0], tpl.CAMP_COLORS[1]
    for (name, size), (x, y) in zip((("forum", 48), ("maison", 32), ("caserne", 40),
                                     ("tour", 24)), ((40, 100), (110, 80), (20, 170), (150, 180))):
        c.paste(art.building(blue, name, size), x, y)
    for (name, size), (x, y) in zip((("forum", 48), ("ferme", 32), ("camp_de_tir", 40),
                                     ("tour", 24)), ((390, 110), (330, 80), (400, 180), (306, 180))):
        c.paste(art.building(red, name, size), x, y)
    for k, (kind, x, y) in enumerate((("milicien", 200, 196), ("milicien", 190, 214),
                                      ("archer", 176, 204), ("villageois", 90, 150))):
        c.paste(art.unit(blue, kind), x, y)
    for k, (kind, x, y) in enumerate((("milicien", 268, 198), ("archer", 286, 210),
                                      ("milicien", 276, 220), ("villageois", 360, 160))):
        c.paste(art.unit(red, kind), x, y)
    return c


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Strategy", title="Deux Rives",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()            # remplacée par les deux cartes
    (root / "maps" / "main.tmj").unlink()
    tpl.write_common(root, camp_count=3)                  # un troisième camp sur les rives
    first = tpl.write_level(root, "plaine", PLAINE, WIDTH, HEIGHT, ais={2: "easy"})
    second = tpl.write_level(root, "rives", RIVES, WIDTH, HEIGHT, ais={2: "normal", 3: "hard"})
    for scene in (first, second):
        vitrine.add_ambience(scene, AFTERNOON)
    vitrine.write_title(root, title_background(),
                        px.logo("DEUX RIVES", "#f2c44a", scale=6, outline=(34, 24, 20), shadow=3),
                        background="#3c6a35", color="#ffffff", selected="#ffd84a",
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
    if "--plans" in sys.argv:
        for rows in (PLAINE, RIVES):
            print("\n".join(rows), end="\n\n")
    else:
        print(build())
