"""Écrit la démo isométrique d'Orvyx dans ``orvyx/examples/village``.

Outil de développement (non livré dans le paquet) : un petit jeu en vue
isométrique, construit avec le modèle « Isométrique » (:mod:`orvyx.core.iso_template`).

- **Le village** (carte isométrique) : chemins et mare en tuiles
  automatiques, arbres triés et estompés, maisons et puits en objets tuiles
  (triés par leur emprise au sol), une colline (estrade de niveau 1) et son
  escalier ;
- **la maison** de l'Ancienne (carte isométrique **décalée**) : murs,
  meubles, un coffre.

La quête « Le médaillon », sans script : l'Ancienne (Dialogue) demande son
médaillon ; la clé de sa maison est dans un coffre sur la colline, où rôde un
loup (Cerveau qui poursuit) ; la porte verrouillée (Lock) s'ouvre avec la
clé ; le médaillon est dans un coffre de la maison ; le rapporter finit la
partie. Le héros va au clavier, ou à la souris (clic pour aller).

Relancer après une modification :

.. code-block:: bash

    .venv/bin/python tools/examples/village.py
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import iso_template as iso  # noqa: E402
from orvyx.core import pixel_people as people  # noqa: E402
from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import topdown_template as td  # noqa: E402
from orvyx.core.isometric import IsoProjection  # noqa: E402
from orvyx.core.levels import LEVEL_KEYS  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402
from orvyx.core.solid_tiles import set_solidity  # noqa: E402
from orvyx.core.staggered import StaggerGrid  # noqa: E402
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "village"
WIDTH, HEIGHT = 960, 540
TW, TH = iso.TILE_W, iso.TILE_H
SIZE = 22                                        # le village : 22 × 22 cases
#: Lisière de forêt autour du village (cases), hors du terrain de jeu.
MARGIN = 4
FULL = SIZE + 2 * MARGIN

HOUSES_IMAGE = "assets/tilemaps/maisons.png"
WELL_IMAGE = "assets/tilemaps/puits.png"
INSIDE_IMAGE = "assets/tilemaps/interieur.png"
FURNITURE_IMAGE = "assets/tilemaps/meubles.png"
HERO = "assets/sprites/heros.png"
ELDER = "assets/sprites/ancienne.png"
WOLF = "assets/sprites/loup.png"
DOOR = "assets/sprites/porte_maison.png"
HOUSE_KEY_ICON = "assets/items/cle_maison.png"
LOCKET_ICON = "assets/items/medaillon.png"
HOUSE_KEY, LOCKET = "cle_maison", "medaillon"

#: Le village : la colline (estrade 5 × 5) et son escalier, à l'est d'elle.
HILL = tuple((i, j) for j in range(2, 7) for i in range(2, 7))
HILL_STAIRS = (7, 4)
#: Maisons (case du coin arrière de l'emprise 2 × 2, couleur du toit) ; la
#: première est celle de l'Ancienne, sa porte s'ouvre sur la case à l'est.
HOUSES = (((12, 4), 0), ((16, 11), 1), ((4, 15), 1))
ELDER_DOOR = (14, 5)
WELL = (11, 10)
TREES = ((1, 9), (2, 11), (9, 2), (10, 16), (13, 15), (18, 3), (19, 7), (8, 19), (15, 19),
         (20, 14), (6, 12), (17, 17))
POND = ((17, 7), (18, 7), (17, 8), (18, 8), (16, 8))

#: Gid des jeux de tuiles du village (après ceux du modèle).
HOUSES_GID = iso.STAIRS + 1                       # deux maisons de 128 × 160
WELL_GID = HOUSES_GID + 2
#: Arbres de la forêt : grand chêne, petit chêne, sapin, buisson (64 × 112).
FOREST_GID = WELL_GID + 1
FOREST_IMAGE = "assets/tilemaps/foret.png"
FOREST_H = 112
#: Variantes du sol (herbe, puis chemin) : la répétition des tuiles ne se voit plus.
VARIANTS_GID = FOREST_GID + 4
VARIANTS_IMAGE = "assets/tilemaps/sol_variantes.png"
#: Haut des cheminées, au-dessus du sol (pixels de l'image d'une maison).
CHIMNEY_TOP = 106
#: Couleurs des lumières et ambiance du soir (voir le composant Ambiance).
WINDOW_LIGHT, LANTERN_LIGHT = "#ffb24a", "#ffc870"
EVENING = {"ambient": "#b9a6b4", "glow": 0.45, "vignette": 0.5, "saturation": 1.12,
           "contrast": 1.06, "brightness": 1.04, "tint": "#fff2e2"}
INDOORS = {"ambient": "#8c7a74", "glow": 0.35, "vignette": 0.6, "saturation": 1.08,
           "contrast": 1.05, "brightness": 1.0, "tint": "#fff0e0"}
#: La maison : 9 × 14 cases décalées ; sol, mur ; meubles.
INSIDE_COLS, INSIDE_ROWS = 9, 14
FLOOR_GID, WALL_GID = 1, 2
FURNITURE_GID = 3                                 # table, tonneau, armoire (64 × 80)
FURNITURE_H = 80

Color = tuple[int, int, int, int]
CLEAR: Color = (0, 0, 0, 0)


# ── Images ───────────────────────────────────────────────────────────────────

PLASTER = px.ramp("#e6d3ac", 6)
TIMBER = px.ramp("#6e4526", 5)
FOUNDATION = px.ramp("#8c8790", 5)
GLASS = px.ramp("#f4c46a", 4)
WOOD = px.ramp("#9a6436", 6)
ROOFS = (px.ramp("#3f63a8", 6), px.ramp("#b0483a", 6))


def _flat(colors, level):
    return lambda x, y: colors[px.dither(level, x, y, len(colors), band=0)]


def _wall(colors, level, ox, oy, axis, beams, seed=0):
    """Peinture d'un mur à colombages : enduit un peu sali, poutres sombres.
    ``beams(a, z)`` dit si le point ``(a, z)`` du mur (a le long de la face,
    z la hauteur) est une poutre ; ``axis`` : la face suit u (``"u"``) ou v."""
    def paint(x, y):
        # retrouve (a, z) : en isométrique, une face suit une direction (±2, 1)
        dx = x + 0.5 - ox
        a = dx / (TW / 2) if axis == "u" else -dx / (TW / 2)
        z = (oy - (y + 0.5)) + (dx / 2 if axis == "u" else -dx / 2)
        if beams(a, z):
            lv = level - 0.05 + (0.15 if (round(z) % 9 == 0) else 0)
            return TIMBER[px.dither(lv, x, y, len(TIMBER))]
        lv = level + (px.fbm(x / 5, y / 4, 2, seed=seed) - 0.5) * 0.25
        if z < 12:
            lv -= (12 - z) * 0.02                           # salissure au pied du mur
        return colors[px.dither(lv, x, y, len(colors))]
    return paint


def _roof_tiles(colors, level, ox, oy, slope_dir):
    """Tuiles d'un pan de toit : rangées parallèles à l'égout (direction
    ``(2, slope_dir)`` à l'écran), tuiles décalées d'une rangée à l'autre."""
    def paint(x, y):
        d = (y + 0.5) - (oy + (x + 0.5 - ox) * slope_dir / 2)  # distance verticale à l'égout
        row = math.floor(-d / 5)
        within = -d / 5 - row
        col = math.floor((x + (row % 2) * 3) / 6)
        lv = level + (0.18 if within > 0.7 else 0) - (0.3 if within < 0.18 else 0)
        lv += (px.hash01(col, row, 3) - 0.5) * 0.18
        if (x + (row % 2) * 3) % 6 == 0 and within > 0.18:
            lv -= 0.2
        return colors[px.dither(lv, x, y, len(colors))]
    return paint


def _house(canvas: px.Canvas, offset: int, roof) -> None:
    """Une maison d'emprise 2 × 2 à colombages, porte sur la face de droite,
    fenêtres éclairées, toit de tuiles et cheminée."""
    layer = px.Canvas(canvas.w, canvas.h)
    ox, oy = offset + 64, 160
    p = px.iso_point(ox, oy, 2, TW, TH)
    h, ridge = 56, 42
    # soubassement de pierre
    layer.iso_box(p, 0, 2, 0, 2, 0, 8, FOUNDATION, levels=(0.8, 0.6, 0.4))

    def beams_left(a, z):        # face avant gauche (le long de u), a de 0 à 2
        return (z < 10 or z > h - 3 or abs(z - 32) < 1.5 or min(abs(a - k) for k in (0.05, 1.0, 1.95)) < 0.06
                or (abs((a % 1.0) - (z - 10) / 44) < 0.05 and z < 32))

    def beams_right(a, z):
        return (z < 10 or z > h - 3 or abs(z - 32) < 1.5 or min(abs(a - k) for k in (0.05, 1.95)) < 0.06)

    lx0, ly0 = p(0, 2, 0)
    layer.poly([p(0, 2, 8), p(2, 2, 8), p(2, 2, h), p(0, 2, h)],
               _wall(PLASTER, 0.75, lx0, ly0, "u", beams_left, seed=offset))
    rx0, ry0 = p(2, 2, 0)
    layer.poly([p(2, 0, 8), p(2, 2, 8), p(2, 2, h), p(2, 0, h)],
               lambda x, y: _wall(PLASTER, 0.45, rx0, ry0, "v",
                                  lambda a, z: beams_right(2 - a, z), seed=offset + 1)(x, y))
    # fenêtres de la face gauche (éclairées de l'intérieur), avec appui et volets
    for u0 in (0.35, 1.25):
        u1 = u0 + 0.42
        layer.poly([p(u0 - 0.12, 2, 15), p(u0, 2, 15), p(u0, 2, 29), p(u0 - 0.12, 2, 29)], _flat(WOOD, 0.35))
        layer.poly([p(u1, 2, 15), p(u1 + 0.12, 2, 15), p(u1 + 0.12, 2, 29), p(u1, 2, 29)], _flat(WOOD, 0.35))
        layer.poly([p(u0, 2, 15), p(u1, 2, 15), p(u1, 2, 29), p(u0, 2, 29)], _flat(TIMBER, 0.2))
        layer.poly([p(u0 + 0.04, 2, 16), p(u1 - 0.04, 2, 16), p(u1 - 0.04, 2, 28), p(u0 + 0.04, 2, 28)],
                   lambda x, y: GLASS[3 if (x + y) % 9 == 0 else 2 if y % 2 else 1])
        mid = (u0 + u1) / 2
        layer.poly([p(mid - 0.02, 2, 16), p(mid + 0.02, 2, 16), p(mid + 0.02, 2, 28), p(mid - 0.02, 2, 28)],
                   _flat(TIMBER, 0.2))
        layer.poly([p(u0, 2, 21.5), p(u1, 2, 21.5), p(u1, 2, 22.5), p(u0, 2, 22.5)], _flat(TIMBER, 0.2))
        layer.poly([p(u0 - 0.06, 2, 13), p(u1 + 0.06, 2, 13), p(u1 + 0.06, 2, 15), p(u0 - 0.06, 2, 15)],
                   _flat(WOOD, 0.7))
    # porte (face de droite, v de 1,15 à 1,85), encadrement, planches, poignée
    layer.poly([p(2, 1.08, 8), p(2, 1.92, 8), p(2, 1.92, 40), p(2, 1.08, 40)], _flat(TIMBER, 0.15))
    layer.poly([p(2, 1.15, 8), p(2, 1.85, 8), p(2, 1.85, 37), p(2, 1.15, 37)],
               lambda x, y: WOOD[1 if x % 4 == 0 else 2 + (px.hash01(x, y // 3, 5) > 0.8)])
    hx, hy = p(2, 1.3, 20)
    layer.set(round(hx), round(hy), (236, 200, 90))
    e0, e1 = -0.18, 2.18
    bx, by = p(e0, e0, h)
    layer.poly([p(e0, e0, h), p(e1, e0, h), p(e1, 1, h + ridge), p(e0, 1, h + ridge)],
               _roof_tiles(roof, 0.55, bx, by, -1))
    # cheminée de pierre sur le pan arrière
    cp = px.iso_point(*p(1.45, 0.45, 0), 0.0, TW, TH)
    layer.iso_box(cp, -0.16, 0.16, -0.16, 0.16, h + 10, h + ridge + 6, FOUNDATION,
                  levels=(0.85, 0.6, 0.35))
    layer.iso_box(cp, -0.2, 0.2, -0.2, 0.2, h + ridge + 4, h + ridge + 8, FOUNDATION,
                  levels=(0.95, 0.7, 0.45))
    # toit à deux pans, faîte le long de u, débord tout autour
    e0, e1 = -0.18, 2.18
    fx, fy = p(e0, e1, h)
    layer.poly([p(e0, e1, h), p(e1, e1, h), p(e1, 1, h + ridge), p(e0, 1, h + ridge)],
               _roof_tiles(roof, 0.72, fx, fy, 1))
    # pignon (face de droite) : enduit et poutres, sous le toit
    gx, gy = p(2, 2, 0)
    layer.poly([p(2, 0, h), p(2, 2, h), p(2, 1, h + ridge - 4)],
               lambda x, y: _wall(PLASTER, 0.4, gx, gy, "v",
                                  lambda a, z: abs(a - 1) < 0.05 or z < h + 2, seed=offset + 2)(x, y))
    # bord du toit côté pignon (planche de rive)
    layer.poly([p(e1, e1, h), p(e1, 1, h + ridge), p(e1, 1, h + ridge + 3), p(e1, e1, h + 3)],
               _flat(roof, 0.25))
    layer.poly([p(e1, e0, h), p(e1, 1, h + ridge), p(e1, 1, h + ridge + 3), p(e1, e0, h + 3)],
               _flat(roof, 0.2))
    # faîtage
    layer.poly([p(e0, 0.97, h + ridge), p(e1, 0.97, h + ridge), p(e1, 1.03, h + ridge + 3),
                p(e0, 1.03, h + ridge + 3)], _flat(roof, 0.35))
    layer.outline(0.75)
    canvas.paste(layer, 0, 0)


def _well(canvas: px.Canvas) -> None:
    layer = px.Canvas(canvas.w, canvas.h)
    p = px.iso_point(32, 64, 1, TW, TH)
    iso.ground_shadow(layer, 34, 56, 24, 9, 0.25)

    def stones(level):
        def paint(x, y):
            joint = (y % 5 == 0) or ((x + (y // 5) * 4) % 8 == 0)
            lv = level - (0.25 if joint else 0) + (px.hash01(x // 4, y // 5, 2) - 0.5) * 0.2
            return iso.STONE_RAMP[px.dither(lv, x, y, len(iso.STONE_RAMP))]
        return paint
    layer.iso_box(p, 0.1, 0.9, 0.1, 0.9, 0, 15, iso.STONE_RAMP, top=_flat(iso.STONE_RAMP, 0.9),
                  left=stones(0.62), right=stones(0.4))
    water = px.ramp("#2f5f9a", 4)
    layer.poly([p(0.22, 0.22, 15), p(0.78, 0.22, 15), p(0.78, 0.78, 15), p(0.22, 0.78, 15)],
               lambda x, y: water[2 if (x + 2 * y) % 11 == 0 else 0])
    for u in (0.13, 0.87):                                 # deux poteaux, de part et d'autre
        layer.iso_box(p, u - .05, u + .05, 0.45, 0.55, 15, 40, WOOD, levels=(0.8, 0.6, 0.4))
    layer.iso_box(p, 0.08, 0.92, 0.47, 0.53, 37, 39, WOOD, levels=(0.8, 0.6, 0.4))   # treuil
    # corde et seau
    bx, by = p(0.5, 0.5, 24)
    layer.line(bx, p(0.5, 0.5, 37)[1], bx, by - 3, (110, 86, 60))
    layer.rect(bx - 2, by - 3, bx + 3, by + 1, _flat(WOOD, 0.4))
    layer.rect(bx - 2, by - 3, bx + 3, by - 2, iso.STONE_RAMP[2])
    # petit toit à deux pans
    layer.poly([p(0.02, 0.8, 38), p(0.98, 0.8, 38), p(0.98, 0.5, 47), p(0.02, 0.5, 47)],
               _roof_tiles(ROOFS[1], 0.7, *p(0.02, 0.8, 38), 1))
    layer.poly([p(0.02, 0.2, 38), p(0.98, 0.2, 38), p(0.98, 0.5, 47), p(0.02, 0.5, 47)],
               _roof_tiles(ROOFS[1], 0.5, *p(0.02, 0.2, 38), -1))
    layer.outline(0.75)
    canvas.paste(layer, 0, 0)


def _inside_tiles(canvas: px.Canvas) -> None:
    """Deux tuiles de 64 × 96 : le plancher (en bas), un pan de mur."""
    planks = px.ramp("#a8723e", 6)
    floor = px.iso_point(32, 96, 1, TW, TH)

    def wood(x, y):
        u, v = px.iso_uv(x, y - 64, TW, TH)
        board = math.floor(v * 6)
        seam = (v * 6 - board) < 0.12
        lv = 0.6 + (px.hash01(board, 0, 4) - 0.5) * 0.3 - (0.35 if seam else 0)
        if (u * 3 + px.hash01(board, 1, 4) * 3) % 3 < 0.05:
            lv -= 0.3                                         # bout de planche
        lv += (px.fbm(u * 2, v * 12, 2, seed=board) - 0.5) * 0.2
        return planks[px.dither(lv, x, y, len(planks))]
    canvas.poly([floor(0, 0), floor(1, 0), floor(1, 1), floor(0, 1)], wood)
    wall = px.iso_point(96, 96, 1, TW, TH)
    h = 64
    layer = px.Canvas(canvas.w, canvas.h)

    def plaster(level, ox, oy, axis):
        def paint(x, y):
            dx = x + 0.5 - ox
            z = (oy - (y + 0.5)) + (dx / 2 if axis == "u" else -dx / 2)
            if z < 16:                                        # lambris
                lv = level - 0.1 - (0.3 if round(dx) % 8 == 0 else 0) - (0.3 if z > 14.5 else 0)
                return WOOD[px.dither(lv, x, y, len(WOOD))]
            lv = level + (px.fbm(x / 6, y / 5, 2, seed=3) - 0.5) * 0.15
            return PLASTER[px.dither(lv, x, y, len(PLASTER))]
        return paint
    layer.poly([wall(0, 1), wall(1, 1), wall(1, 1, h), wall(0, 1, h)], plaster(0.7, *wall(0, 1), "u"))
    layer.poly([wall(1, 0), wall(1, 1), wall(1, 1, h), wall(1, 0, h)], plaster(0.45, *wall(1, 1), "v"))
    layer.poly([wall(0, 0, h), wall(1, 0, h), wall(1, 1, h), wall(0, 1, h)], _flat(TIMBER, 0.45))
    canvas.paste(layer, 0, 0)


def _furniture(canvas: px.Canvas) -> None:
    """Table, tonneau, armoire (64 × 80 chacun)."""
    layer = px.Canvas(canvas.w, canvas.h)

    def box(k, u0, u1, v0, v1, z0, z1, colors, levels=(0.85, 0.6, 0.38)):
        p = px.iso_point(k * 64 + 32, FURNITURE_H, 1, TW, TH)
        layer.iso_box(p, u0, u1, v0, v1, z0, z1, colors, levels=levels)
        return p
    for k in range(3):
        iso.ground_shadow(layer, k * 64 + 32, FURNITURE_H - 16, 22, 9, 0.28)
    for u, v in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.8), (0.8, 0.8)):
        box(0, u - .05, u + .05, v - .05, v + .05, 0, 18, WOOD, (0.6, 0.4, 0.25))
    p = box(0, 0.08, 0.92, 0.08, 0.92, 18, 22, WOOD, (0.9, 0.55, 0.35))
    # sur la table : une chandelle et une miche
    cx, cy = p(0.35, 0.5, 22)
    layer.rect(cx - 1, cy - 7, cx + 1, cy, (236, 228, 210))
    layer.set(round(cx - 0.5), round(cy - 8), (255, 210, 90))
    layer.set(round(cx - 0.5), round(cy - 9), (255, 240, 170))
    bx, by = p(0.65, 0.55, 22)
    layer.ellipse(bx, by - 2, 5, 3, (196, 140, 76))
    layer.set(round(bx - 2), round(by - 4), (230, 186, 120))
    # tonneau : douelles et cerclages
    barrel = px.ramp("#8a5a32", 6)
    p = px.iso_point(64 + 32, FURNITURE_H, 1, TW, TH)
    x0, y0 = p(0.5, 0.5, 0)
    for y in range(round(y0 - 34), round(y0)):
        z = y0 - y
        w = 13 + 2.5 * math.sin(math.pi * z / 34)
        for x in range(round(x0 - w), round(x0 + w)):
            n = (x + 0.5 - x0) / w
            lv = px.lit(n, 0, math.sqrt(max(0.0, 1 - n * n)), 0.2)
            hoop = abs(z - 8) < 1.5 or abs(z - 26) < 1.5
            if hoop:
                layer.ramp_pixel(x, y, iso.STONE_RAMP, lv * 0.7)
            else:
                layer.ramp_pixel(x, y, barrel, lv - (0.2 if round(x - x0) % 5 == 0 else 0))
    layer.ellipse(x0, y0 - 34, 13, 5, lambda x, y: barrel[3 if (x + y) % 5 else 2])
    # armoire : portes, poignées, corniche
    p = box(2, 0.3, 0.8, 0.1, 0.9, 0, 52, WOOD, (0.8, 0.55, 0.3))
    box(2, 0.28, 0.82, 0.08, 0.92, 50, 54, WOOD, (0.9, 0.6, 0.35))
    for v in (0.5,):
        a, b = p(0.8, v, 4), p(0.8, v, 48)
        layer.line(a[0], a[1], b[0], b[1], WOOD[0])
    for v in (0.42, 0.58):
        hx, hy = p(0.8, v, 28)
        layer.set(round(hx), round(hy), (220, 190, 90))
    layer.outline(0.75)
    canvas.paste(layer, 0, 0)


def _door(canvas: px.Canvas) -> None:
    """La porte fermée de l'Ancienne, sur la face de droite de sa maison : son
    pied est à 16 pixels à gauche et 8 au-dessus du bas de l'image (le bord
    de la case devant la porte)."""
    def point(v: float, z: float) -> tuple[float, float]:
        return 16 - v, 56 + v / 2 - z
    canvas.poly([point(-12, 0), point(12, 0), point(12, 36), point(-12, 36)], _flat(TIMBER, 0.15))
    canvas.poly([point(-10, 0), point(10, 0), point(10, 33), point(-10, 33)],
                lambda x, y: WOOD[1 if x % 4 == 0 else 2 + (px.hash01(x, y // 3, 5) > 0.8)])
    for z in (8, 25):                                        # pentures
        canvas.poly([point(-10, z), point(6, z), point(6, z + 2), point(-10, z + 2)],
                    _flat(iso.STONE_RAMP, 0.3))
    canvas.poly([point(5, 14), point(8, 14), point(8, 19), point(5, 19)], (230, 196, 70))
    canvas.set(*[round(v) for v in point(6.5, 16)], (120, 90, 30))


def _chest_image(opened: bool) -> px.Canvas:
    """Un coffre de 16 × 16 vu de trois quarts : bois cerclé de fer, serrure dorée."""
    c = px.Canvas(16, 16)
    wood, iron = px.ramp("#9a5c2e", 5), px.ramp("#7a7a88", 4)
    c.rect(1, 7, 15, 15, lambda x, y: wood[1 if x in (5, 10) else 2])
    c.rect(1, 7, 15, 8, wood[3])
    for x in (2, 13):
        c.rect(x, 7, x + 1, 15, iron[1])
    if opened:
        c.rect(2, 8, 14, 10, (40, 24, 18))
        c.rect(4, 8, 12, 9, (250, 210, 90))                  # un reflet d'or
        c.rect(1, 1, 15, 6, lambda x, y: wood[1 if y == 5 else 2])
        c.rect(1, 1, 15, 2, wood[0])
    else:
        c.rect(1, 3, 15, 8, lambda x, y: wood[4 if y == 3 else 3 if y < 6 else 2])
        c.rect(1, 7, 15, 8, iron[2])
        for x in (2, 13):
            c.rect(x, 3, x + 1, 8, iron[2])
        c.rect(7, 7, 9, 10, (240, 200, 70))
        c.set(8, 9, (90, 60, 20))
    c.outline(0.8)
    return c


def _key_icon() -> px.Canvas:
    c = px.Canvas(12, 12)
    gold = px.ramp("#d8a640", 5)
    c.ellipse(4, 4, 3.4, 3.4, lambda x, y: gold[3 if x + y < 7 else 2])
    c.ellipse(4, 4, 1.3, 1.3, (0, 0, 0, 0))
    c.image.putpixel((3, 3), (0, 0, 0, 0))
    c.image.putpixel((4, 4), (0, 0, 0, 0))
    for k in range(6):
        c.set(5 + k, 5 + k, gold[3])
        c.set(6 + k, 5 + k, gold[1])
    c.set(9, 10, gold[2]); c.set(10, 8, gold[2])               # noqa: E702
    c.outline(0.8)
    return c


def _locket_icon() -> px.Canvas:
    c = px.Canvas(12, 12)
    gold, gem = px.ramp("#e2b048", 5), px.ramp("#c0365a", 5)
    c.line(6, 0, 6, 3, gold[2])
    c.sphere(6, 7, 4.6, 4.6, gold)
    c.sphere(6, 7, 2.4, 2.4, gem, bias=0.1)
    c.outline(0.8)
    return c


def _pine(canvas: px.Canvas, cx: float, base: float, size: float = 1.0) -> None:
    """Un sapin : tronc court, étages de branches en triangles, éclairés à gauche."""
    needles = px.ramp("#2f6a4a", 6)
    layer = px.Canvas(canvas.w, canvas.h)
    iso.ground_shadow(canvas, cx + 3, base - 1, 15 * size, 6 * size)
    layer.rect(cx - 2, base - 12 * size, cx + 2, base, lambda x, y: iso.BARK_RAMP[2 if x < cx else 1])
    tiers = 4
    for k in range(tiers):
        bottom = base - 8 * size - k * 17 * size
        width = (23 - k * 4) * size
        height = 24 * size
        for y in range(math.floor(bottom - height), math.ceil(bottom)):
            t = (bottom - y) / height                       # 0 en bas, 1 en haut
            half = width * (1 - t)
            droop = 2 * math.sin((y + k) * 1.3) * (1 - t)
            for x in range(math.floor(cx - half - droop), math.ceil(cx + half + droop)):
                n = (x + 0.5 - cx) / max(1.0, half)
                level = 0.62 - n * 0.32 + t * 0.15 - (0.25 if (bottom - y) < 2 else 0)
                if px.hash01(x, y, k) > 0.88:
                    level -= 0.2
                layer.ramp_pixel(x, y, needles, level)
    layer.outline(0.7)
    canvas.paste(layer, 0, 0)


def _bush(canvas: px.Canvas, cx: float, base: float) -> None:
    leaves = px.ramp("#4c8f3a", 6)
    layer = px.Canvas(canvas.w, canvas.h)
    iso.ground_shadow(canvas, cx + 2, base - 1, 16, 6)
    for dx, dy, r in ((-7, -6, 8), (7, -6, 8), (0, -10, 9), (-2, -4, 8), (4, -3, 7)):
        layer.sphere(cx + dx, base + dy, r, r * 0.85, leaves,
                     texture=lambda x, y: px.fbm(x / 2, y / 2, 2, seed=5) * 2 - 1)
    for k in range(5):                                       # baies
        x = round(cx + (px.hash01(k, 3, 2) - 0.5) * 20)
        y = round(base - 6 - px.hash01(k, 4, 2) * 10)
        if layer.opaque(x, y):
            layer.set(x, y, (200, 50, 60))
    layer.outline(0.72)
    canvas.paste(layer, 0, 0)


def _forest_images() -> px.Canvas:
    """Quatre arbres de 64 × 112 : grand chêne, petit chêne, sapin, buisson."""
    canvas = px.Canvas(256, FOREST_H)
    base = FOREST_H - TH / 2 + 2
    big, small = px.Canvas(64, FOREST_H), px.Canvas(64, FOREST_H)
    iso.tree(big, 32, base, 1.1, leaves=px.ramp("#367a3c", 6), seed=9)
    iso.tree(small, 32, base, 0.9, leaves=px.ramp("#5c9a3a", 6), seed=13)
    canvas.paste(big, 0, 0)
    canvas.paste(small, 64, 0)
    pine, bush = px.Canvas(64, FOREST_H), px.Canvas(64, FOREST_H)
    _pine(pine, 32, base)
    _bush(bush, 32, base)
    canvas.paste(pine, 128, 0)
    canvas.paste(bush, 192, 0)
    return canvas


TITLE_BACKGROUND = "assets/ui/fond_titre.png"
TITLE_LOGO = "assets/ui/logo.png"
#: Ciel du crépuscule, du zénith à l'horizon.
DUSK = [px.hex_rgb(c) for c in ("#151838", "#26285a", "#4a3a78", "#7a4a86", "#c0587a",
                                 "#ec8466", "#f8b874")]


def _title_background() -> px.Canvas:
    """Fond du menu titre (480 × 270, affiché deux fois plus grand) : le
    village au crépuscule, ses fenêtres allumées, la forêt et les collines."""
    w, h = 480, 270
    c = px.Canvas(w, h)
    horizon = 190
    for y in range(h):
        for x in range(w):
            t = min(1.0, y / horizon)
            c.set(x, y, DUSK[px.dither(t ** 1.3, x, y, len(DUSK), band=0.3)])
    for k in range(140):                                     # étoiles, plus rares vers l'horizon
        x, y = int(px.hash01(k, 1, 7) * w), int(px.hash01(k, 2, 7) ** 1.8 * 140)
        bright = px.hash01(k, 3, 7)
        c.set(x, y, (255, 250, 230) if bright > 0.85 else (190, 190, 230))
        if bright > 0.96:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c.set(x + dx, y + dy, (170, 170, 220))
    # soleil couchant, avec ses halos
    sx, sy = 330, 176
    for r, col in ((46, (246, 160, 110, 70)), (34, (250, 190, 120, 90)), (22, (255, 222, 150, 255))):
        c.ellipse(sx, sy, r, r, col)

    def ridge(base, amp, freq, seed, colors, haze_level):
        for x in range(w):
            top = base - amp * px.fbm(x * freq, 0.5, 3, seed=seed)
            for y in range(max(0, int(top)), h):
                lv = haze_level - (y - top) / 160
                c.set(x, y, colors[px.dither(lv, x, y, len(colors), band=0.2)])
    ridge(186, 60, 0.012, 3, px.ramp("#6a4a86", 5), 0.75)      # collines lointaines
    ridge(206, 44, 0.02, 5, px.ramp("#3e3266", 5), 0.6)
    # forêt de sapins en silhouette
    pine = px.ramp("#1f2244", 4)
    for k in range(70):
        x = int(px.hash01(k, 5, 2) * (w + 20)) - 10
        size = 18 + px.hash01(k, 6, 2) * 26
        base = 226 + px.hash01(k, 7, 2) * 14
        for y in range(int(base - size), int(base)):
            half = (y - (base - size)) / size * size * 0.32
            for xx in range(int(x - half), int(x + half) + 1):
                c.set(xx, y, pine[2 if xx < x else 1])
    c.rect(0, 232, w, h, pine[0])
    # le village sur sa butte : maisons, toits, fenêtres allumées, fumées
    house_dark, roof_dark = px.ramp("#1a1830", 4), px.ramp("#2a1c34", 4)
    for hx, hw, hh, rh in ((70, 44, 26, 22), (122, 36, 22, 18), (170, 52, 30, 26),
                           (238, 40, 24, 20), (392, 46, 28, 24)):
        base = 244
        c.rect(hx, base - hh, hx + hw, base, house_dark[1])
        c.poly([(hx - 5, base - hh), (hx + hw + 5, base - hh), (hx + hw / 2, base - hh - rh)],
               roof_dark[2])
        c.rect(hx + hw * 0.7, base - hh - rh * 0.9, hx + hw * 0.7 + 5, base - hh - rh * 0.3,
               house_dark[0])
        for wx in (hx + 7, hx + hw - 14):
            c.rect(wx, base - hh + 8, wx + 7, base - hh + 16, (255, 196, 96))
            c.rect(wx + 3, base - hh + 8, wx + 4, base - hh + 16, (190, 120, 60))
            for gy in range(base - hh + 4, base - hh + 21):          # lueur autour
                for gx in range(wx - 4, wx + 12):
                    if not (wx <= gx < wx + 7 and base - hh + 8 <= gy < base - hh + 16):
                        d = math.hypot(gx - wx - 3.5, gy - base + hh - 12) / 9
                        if d < 1:
                            c.set(gx, gy, (255, 170, 80, round(60 * (1 - d))))
        smoke_x, smoke_y = hx + hw * 0.7 + 2.5, base - hh - rh * 0.9
        for k in range(14):                                   # fumée qui s'étire
            c.ellipse(smoke_x + k * 1.6 + math.sin(k * 0.8) * 2, smoke_y - 3 - k * 3, 2 + k * 0.25,
                      1.6 + k * 0.15, (200, 180, 200, max(0, 120 - k * 8)))
    c.rect(0, 244, w, h, (14, 13, 26))
    # le chemin qui monte au village, éclairé par le couchant
    c.poly([(200, h), (300, h), (262, 244), (246, 244)], (60, 44, 60))
    return c


def _title_logo() -> px.Canvas:
    """Logo « LE VILLAGE » (affiché deux fois plus grand) : lettres dorées, contour, ombre."""
    scale = 4
    text = "LE VILLAGE"
    c = px.Canvas(px.text_width(text, scale) + 6, 7 * scale + 6)
    px.draw_text(c, text, 2, 2, px.ramp("#e8b04a", 6), scale=scale, outline=(42, 22, 34),
                 shadow=2)
    return c


def write_images(root: Path) -> None:
    """Images du village (en plus de celles du modèle isométrique)."""
    houses = px.Canvas(256, 160)
    _house(houses, 0, ROOFS[0])
    _house(houses, 128, ROOFS[1])
    houses.save(root / HOUSES_IMAGE)
    _title_background().save(root / TITLE_BACKGROUND)
    _title_logo().save(root / TITLE_LOGO)
    _forest_images().save(root / FOREST_IMAGE)
    iso.variants_canvas().save(root / VARIANTS_IMAGE)
    well = px.Canvas(64, 64)
    _well(well)
    well.save(root / WELL_IMAGE)
    inside = px.Canvas(128, 96)
    _inside_tiles(inside)
    inside.save(root / INSIDE_IMAGE)
    furniture = px.Canvas(192, FURNITURE_H)
    _furniture(furniture)
    furniture.save(root / FURNITURE_IMAGE)
    door = px.Canvas(64, 64)
    _door(door)
    door.save(root / DOOR)
    people.person_sheet(people.HERO).save(root / HERO)
    people.person_sheet(people.ELDER).save(root / ELDER)
    people.wolf_sheet().save(root / WOLF)
    _chest_image(False).save(root / td.CHEST_IMAGE)
    _chest_image(True).save(root / td.CHEST_OPEN_IMAGE)
    _key_icon().save(root / HOUSE_KEY_ICON)
    _locket_icon().save(root / LOCKET_ICON)


# ── Le village ───────────────────────────────────────────────────────────────

def _ground() -> dict[tuple[int, int], int]:
    """Gid du sol : le chemin (de la porte du sud-est au puits, puis aux
    maisons et à la colline) et la mare, peints aux sommets comme les terrains."""
    path = [(i, 18) for i in range(8, SIZE + MARGIN)] + [(11, j) for j in range(6, 19)] \
        + [(i, 6) for i in range(8, 15)] + [(8, j) for j in range(4, 7)] \
        + [(i, 12) for i in range(11, 17)] + [(i, 15) for i in range(6, 12)]
    vertex: dict[tuple[int, int], int] = {}
    for cells, terrain in ((path, iso.PATH), (POND, iso.WATER)):
        for i, j in cells:
            for di, dj in iso.CORNER_BITS:
                vertex[(i + di, j + dj)] = terrain
    cells = {}
    for j in range(-MARGIN, SIZE + MARGIN):
        for i in range(-MARGIN, SIZE + MARGIN):
            corners = {vertex.get((i + di, j + dj), iso.GRASS) for di, dj in iso.CORNER_BITS}
            other = corners - {iso.GRASS}
            if not other:
                cells[(i, j)] = iso.GRASS
                continue
            terrain = iso.WATER if iso.WATER in other else other.pop()
            mask = sum(bit for (di, dj), bit in iso.CORNER_BITS.items()
                       if vertex.get((i + di, j + dj)) == terrain)
            block = iso.PATH_BLOCK if terrain == iso.PATH else iso.WATER_BLOCK
            cells[(i, j)] = terrain if mask == 15 else 1 + block + mask
    return cells


def _center(i: float, j: float) -> tuple[float, float]:
    """Centre de la case ``(i, j)`` du village (lisière comprise : décalée de :data:`MARGIN`)."""
    return (i + MARGIN + 0.5) * TH, (j + MARGIN + 0.5) * TH


def _forest() -> dict[tuple[int, int], int]:
    """Arbres de la lisière (cases de la carte entière) : serrés, variés, sauf
    sur la route qui part vers l'est."""
    road = 18 + MARGIN
    trees = {}
    for j in range(FULL):
        for i in range(FULL):
            inside = MARGIN <= i < MARGIN + SIZE and MARGIN <= j < MARGIN + SIZE
            if inside or abs(j - road) <= 1 and i >= MARGIN + SIZE:
                continue
            roll = px.hash01(i, j, 77)
            if roll < 0.12:
                continue                                      # une clairière
            depth = min(i, j, FULL - 1 - i, FULL - 1 - j)
            kind = 2 if roll > 0.62 else 0 if roll > 0.3 else 1
            if depth == MARGIN - 1 and roll < 0.3:
                kind = 3                                      # buissons à l'orée
            trees[(i, j)] = kind
    return trees


def build_village() -> TilemapDocument:
    doc = iso.build_map()
    doc.width = doc.height = FULL
    doc.layers = []
    ground = doc.add_tile_layer("Sol")
    for (i, j), gid in _ground().items():
        roll = px.hash01(i, j, 31)
        if gid in (iso.GRASS, iso.PATH) and roll < 0.7:
            row = 0 if gid == iso.GRASS else iso.VARIANTS
            gid = VARIANTS_GID + row + int(roll / 0.7 * iso.VARIANTS) % iso.VARIANTS
        ground.set(i + MARGIN, j + MARGIN, gid)
    hill = doc.add_tile_layer("Colline")
    hill.properties = [{"name": LEVEL_KEYS[0], "type": "int", "value": 1}]
    for i, j in HILL:
        hill.set(i + MARGIN, j + MARGIN, iso.BLOCK)
    decor = doc.add_tile_layer("Décor")
    decor.set(HILL_STAIRS[0] + MARGIN, HILL_STAIRS[1] + MARGIN, iso.STAIRS)
    for k, (i, j) in enumerate(TREES):
        decor.set(i + MARGIN, j + MARGIN, FOREST_GID + (0, 1, 3)[k % 3])
    for (i, j), kind in _forest().items():
        decor.set(i, j, FOREST_GID + kind)
    doc.add_tileset(TilesetRef(first_gid=HOUSES_GID, name="maisons", image="../" + HOUSES_IMAGE,
                               tile_width=128, tile_height=160, image_width=256,
                               image_height=160))
    doc.add_tileset(TilesetRef(first_gid=WELL_GID, name="puits", image="../" + WELL_IMAGE,
                               tile_width=64, tile_height=64, image_width=64, image_height=64))
    for local in (0, 1):
        set_solidity(doc.tilesets[-2], local, 1.0)
    set_solidity(doc.tilesets[-1], 0, 0.8)
    doc.add_tileset(TilesetRef(first_gid=FOREST_GID, name="foret", image="../" + FOREST_IMAGE,
                               tile_width=64, tile_height=FOREST_H, image_width=256,
                               image_height=FOREST_H))
    for local in (0, 1, 2):
        set_solidity(doc.tilesets[-1], local, iso.TRUNK)
    doc.add_tileset(TilesetRef(first_gid=VARIANTS_GID, name="sol_variantes",
                               image="../" + VARIANTS_IMAGE, tile_width=TW, tile_height=TH,
                               image_width=TW * iso.VARIANTS, image_height=TH * 2))
    buildings = doc.add_object_layer("Bâtiments")
    for (i, j), kind in HOUSES:
        # Objet tuile : (x, y) est le coin avant de l'emprise (2 × 2 cases).
        buildings.add_object(TilemapObject(0, "Maison", "", (i + 2 + MARGIN) * TH,
                                           (j + 2 + MARGIN) * TH, 128, 160,
                                           gid=HOUSES_GID + kind))
    buildings.add_object(TilemapObject(0, "Puits", "", (WELL[0] + 1 + MARGIN) * TH,
                                       (WELL[1] + 1 + MARGIN) * TH,
                                       64, 64, gid=WELL_GID))
    walls = doc.add_object_layer("Collisions")
    side, o = SIZE * TH, MARGIN * TH
    for x, y, w, h in ((-8, -8, side + 16, 8), (-8, side, side + 16, 8),
                       (-8, 0, 8, side), (side, 0, 8, side)):
        walls.add_object(TilemapObject(0, "Bord", "rect", x + o, y + o, w, h))
    events = doc.add_object_layer("Événements")
    di, dj = ELDER_DOOR
    events.add_object(TilemapObject(0, "Porte de l'Ancienne", "rect", (di + MARGIN) * TH + 6,
                                    (dj + MARGIN) * TH + 6,
                                    TH - 12, TH - 12, properties={
                                        "cible": "scenes/maison.scene", "arrivee": "Entrée"}))
    x, y = _center(di + 1.2, dj)
    events.add_object(TilemapObject(0, "Devant la maison", "point", x, y, 0, 0))
    # Lumières : les fenêtres éclairées, la lanterne de chaque porte, celle du puits.
    for (i, j), _ in HOUSES:
        for u in (0.56, 1.46):
            events.add_object(TilemapObject(0, "Fenêtre", "point", (i + MARGIN + u) * TH,
                                            (j + MARGIN + 2) * TH + 5, 0, 0, properties={
                                                "lumiere": WINDOW_LIGHT, "rayon": 30,
                                                "intensite": 0.9, "scintillement": 0.15}))
        events.add_object(TilemapObject(0, "Lanterne", "point", (i + MARGIN + 2) * TH + 6,
                                        (j + MARGIN + 1.5) * TH, 0, 0, properties={
                                            "lumiere": LANTERN_LIGHT, "rayon": 44,
                                            "scintillement": 0.35}))
    for (i, j), _ in HOUSES:                                  # fumée des cheminées
        events.add_object(TilemapObject(0, "Cheminée", "point", (i + MARGIN + 1.45) * TH,
                                        (j + MARGIN + 0.45) * TH, 0, 0, properties={
                                            "particules": "fumée", "hauteur": CHIMNEY_TOP,
                                            "debit": 4}))
    events.add_object(TilemapObject(0, "Lanterne du puits", "point", *_center(WELL[0] + 0.5, WELL[1] + 0.5),
                                    0, 0, properties={"lumiere": LANTERN_LIGHT, "rayon": 52,
                                                      "intensite": 0.8, "scintillement": 0.3}))
    return doc


def _player(x: float, y: float) -> EntityData:
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    player.add_component("Sprite").props["asset"] = HERO
    player.get_component("Transform").props.update(scale_x=1.0, scale_y=1.0)
    player.add_component("Animation").props.update(columns=4, rows=4,
                                                   directions="down,left,right,up", fps=8.0,
                                                   **td.PERSON_CLIPS)
    player.add_component("RigidBody").props.update(gravity_scale=0.0, friction=0.0)
    player.add_component("BoxCollider").props.update(width=10.0, height=10.0)
    player.add_component("PlayerController").props.update(speed=90.0, click_to_move=True)
    player.add_component("Health").props.update(maximum=6, current=6, invulnerable=1.0)
    player.add_component("Attack").props.update(amount=1, target="enemies", range=16.0,
                                                width=18.0, cooldown=0.3, knockback=160.0,
                                                effect="sparkles", stun=0.3)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=2.0, smoothing=0.12,
                                                bg_color="#1c2a22")
    player.children.append(camera)
    return player


def _chest(name: str, x: float, y: float, item: str, step: int) -> EntityData:
    chest = td.make_chest(x, y, item, name,
                          actions=[{"action": "quest_step", "quest": "medaillon", "step": step}])
    chest.get_component("Transform").props.update(scale_x=1.5, scale_y=1.5)
    chest.get_component("BoxCollider").props.update(width=14.0, height=14.0, offset_y=0.0)
    return chest


def village_entities() -> list[EntityData]:
    elder = EntityData.create("Ancienne", *_center(10, 8))
    elder.add_component("Sprite").props["asset"] = ELDER
    elder.get_component("Transform").props.update(scale_x=1.0, scale_y=1.0)
    elder.add_component("Animation").props.update(columns=4, rows=4,
                                                  directions="down,left,right,up", idle="0",
                                                  walk="1,0,2,0", fps=6.0)
    elder.add_component("BoxCollider").props.update(width=10.0, height=10.0)
    elder.add_component("Dialogue").props.update(key="ancienne", speaker="npc.ancienne")
    wolf = EntityData.create("Loup", *_center(6, 8))
    wolf.tags = ["enemy"]
    wolf.add_component("Sprite").props["asset"] = WOLF
    wolf.get_component("Transform").props.update(scale_x=1.0, scale_y=1.0)
    wolf.add_component("Animation").props.update(columns=2, rows=1, directions="down",
                                                 idle="0", walk="0,1", fps=6.0)
    wolf.add_component("RigidBody").props.update(gravity_scale=0.0, friction=0.0)
    wolf.add_component("BoxCollider").props.update(width=12.0, height=12.0)
    wolf.add_component("Brain").props.update(behaviour="chase", speed=30.0, run_speed=62.0,
                                             sight=130.0)
    wolf.add_component("Health").props.update(maximum=3, current=3, invulnerable=0.0,
                                              death_effect="dust")
    wolf.add_component("Damage").props.update(amount=1, knockback=170.0, reach=8.0)
    door = EntityData.create("Porte", *_center(*ELDER_DOOR))
    door.add_component("Sprite").props["asset"] = DOOR
    door.add_component("BoxCollider").props.update(width=float(TH), height=float(TH))
    door.add_component("Lock").props.update(key=HOUSE_KEY)
    chest = _chest("Coffre de la colline", *_center(3, 3), HOUSE_KEY, 1)
    return [door, chest, elder, wolf, _player(*_center(19, 18))]


def build_scene(name: str, map_file: str, entities: list[EntityData],
                ambience: dict | None = None) -> SceneDocument:
    doc = SceneDocument.blank(name=name, width=WIDTH, height=HEIGHT)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
    if ambience:
        mood = EntityData.create("Ambiance", 0, 0)
        mood.add_component("Ambience").props.update(ambience)
        doc.entities.append(mood)
    doc.entities.extend(entities)
    doc.mark_saved()
    return doc


# ── La maison (carte décalée) ────────────────────────────────────────────────

def build_house() -> TilemapDocument:
    doc = TilemapDocument(INSIDE_COLS, INSIDE_ROWS, TW, TH)
    doc.orientation = "staggered"
    doc.stagger_axis, doc.stagger_index = "y", "odd"
    doc.add_tileset(TilesetRef(first_gid=FLOOR_GID, name="interieur", image="../" + INSIDE_IMAGE,
                               tile_width=64, tile_height=96, image_width=128, image_height=96))
    doc.add_tileset(TilesetRef(first_gid=FURNITURE_GID, name="meubles",
                               image="../" + FURNITURE_IMAGE, tile_width=64,
                               tile_height=FURNITURE_H, image_width=192,
                               image_height=FURNITURE_H))
    set_solidity(doc.tilesets[0], WALL_GID - 1, 1.0)
    for local in range(3):
        set_solidity(doc.tilesets[1], local, 0.8)
    floor = doc.layers[0]
    floor.name = "Plancher"
    walls = doc.add_tile_layer("Murs")
    for r in range(INSIDE_ROWS):
        for c in range(INSIDE_COLS):
            floor.set(c, r, FLOOR_GID)
            if r < 2:                                         # le fond de la pièce
                walls.set(c, r, WALL_GID)
    furniture = doc.add_object_layer("Meubles")
    grid = StaggerGrid.of(doc)
    for (c, r), kind in (((2, 5), 0), ((6, 4), 2), ((1, 9), 1), ((7, 10), 1)):
        x, y = grid.center(c, r)
        # en décalé, un objet tuile est en pixels de l'écran : le bas de son image
        furniture.add_object(TilemapObject(0, "Meuble", "", x - TW / 2, y + TH / 2, 64,
                                           FURNITURE_H, gid=FURNITURE_GID + kind))
    events = doc.add_object_layer("Événements")
    x, y = grid.center(4, INSIDE_ROWS - 1)
    events.add_object(TilemapObject(0, "Sortie", "rect", x - 24, y - 6, 48, 10, properties={
        "cible": "scenes/village.scene", "arrivee": "Devant la maison"}))
    x, y = grid.center(4, INSIDE_ROWS - 4)
    events.add_object(TilemapObject(0, "Entrée", "point", x, y, 0, 0))
    # Lumières : la chandelle de la table, la lueur du soir par la fenêtre du fond.
    for name, (c, r), props in (
            ("Chandelle", (2, 5), {"lumiere": "#ffa850", "rayon": 64, "intensite": 0.75,
                                    "scintillement": 0.5}),
            ("Fenêtre", (4, 2), {"lumiere": "#9fb4ff", "rayon": 90, "intensite": 0.55}),
            ("Fenêtre", (7, 2), {"lumiere": "#9fb4ff", "rayon": 70, "intensite": 0.45})):
        x, y = grid.center(c, r)
        events.add_object(TilemapObject(0, name, "point", x, y, 0, 0, properties=props))
    return doc


def _house_point(doc: TilemapDocument, c: int, r: int) -> tuple[float, float]:
    """Point du monde (la carte isométrique qui joue la carte décalée) au
    centre de la case décalée ``(c, r)``."""
    grid = StaggerGrid.of(doc)
    _, _, (dx, dy) = grid.iso_layout()
    x, y = grid.center(c, r)
    return IsoProjection(TW, TH).to_map(x - dx, y - dy)


def house_entities(doc: TilemapDocument) -> list[EntityData]:
    chest = _chest("Coffre de l'Ancienne", *_house_point(doc, 4, 6), LOCKET, 2)
    return [chest, _player(*_house_point(doc, 4, INSIDE_ROWS - 4))]


# ── Quête, dialogues, menus, textes ──────────────────────────────────────────

QUEST = {"title": "quest.medaillon", "description": "quest.medaillon.desc",
         "steps": ["quest.medaillon.1", "quest.medaillon.2", "quest.medaillon.3"]}


def dialogues(lang: str) -> dict:
    def t(fr: str, en: str) -> str:
        return fr if lang == "fr" else en

    return {"ancienne": [
        {"if": {"check": "has_item", "item": LOCKET}, "then": [
            t("Mon médaillon ! Tu l'as retrouvé !", "My locket! You found it!"),
            {"text": t("Merci, voyageur. Le village te doit beaucoup.",
                       "Thank you, traveller. The village owes you a lot."),
             "actions": [{"action": "take", "item": LOCKET},
                         {"action": "quest_done", "quest": "medaillon"}]},
            # sans réplique : faite quand on a fermé la dernière
            {"actions": [{"action": "open_menu", "menu": "victory"}], "end": True}]},
        {"if": {"check": "quest_active", "quest": "medaillon"}, "then": [
            {"text": t("La clé est restée sur la colline, à l'ouest. Gare au loup !",
                       "The key is up on the hill, to the west. Beware of the wolf!"),
             "end": True}]},
        t("Bonjour, voyageur.", "Hello, traveller."),
        t("J'ai laissé mon médaillon dans ma maison, et j'ai perdu la clé sur la colline.",
          "I left my locket in my house, and I lost the key up on the hill."),
        {"text": t("Un loup rôde par là-bas… Tu veux bien m'aider ?",
                   "A wolf prowls up there… Will you help me?"),
         "actions": [{"action": "quest_start", "quest": "medaillon"}]},
    ]}


TITLE = {
    "opaque": True, "back": False,
    "background": {"color": "#151838", "image": TITLE_BACKGROUND},
    "size": 24, "color": "#f6ecff", "selected_color": "#ffd27a",
    "flow": {"anchor": "top", "y": "30%", "spacing": 40},
    "elements": [
        {"type": "image", "image": TITLE_LOGO, "anchor": "top", "y": "9%", "width": 488},
        {"type": "button", "id": "continue", "text": "menu.continue",
         "action": {"action": "continue"}, "if": {"check": "saved"}, "hide_if_failed": True},
        {"type": "button", "id": "new_game", "text": "menu.new_game",
         "action": {"action": "new_game"}},
        {"type": "button", "id": "options", "text": "menu.options",
         "action": {"action": "open_menu", "menu": "options"}},
        {"type": "button", "id": "quit", "text": "menu.quit", "action": {"action": "quit"}},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.text", "margin": 30},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"npc.ancienne": "L'Ancienne",
           "item.cle_maison": "Clé de la maison", "item.medaillon": "Médaillon",
           "quest.medaillon": "Le médaillon",
           "quest.medaillon.desc": "L'Ancienne a perdu son médaillon.",
           "quest.medaillon.1": "Trouver la clé sur la colline",
           "quest.medaillon.2": "Prendre le médaillon dans la maison",
           "quest.medaillon.3": "Rapporter le médaillon à l'Ancienne",
           "victory.title": "Merci, voyageur !",
           "victory.text": "L'Ancienne a retrouvé son médaillon.",
           "victory.again": "Rejouer"},
    "en": {"npc.ancienne": "The Elder",
           "item.cle_maison": "House key", "item.medaillon": "Locket",
           "quest.medaillon": "The locket",
           "quest.medaillon.desc": "The Elder has lost her locket.",
           "quest.medaillon.1": "Find the key on the hill",
           "quest.medaillon.2": "Take the locket in the house",
           "quest.medaillon.3": "Bring the locket back to the Elder",
           "victory.title": "Thank you, traveller!",
           "victory.text": "The Elder has her locket back.",
           "victory.again": "Play again"},
}
LANGUAGES = {"fr": "Français", "en": "English"}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="RPG", view="isometric", title="Le Village",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()
    (root / iso.MAP_FILE).unlink()
    for image in (iso.PLAYER_IMAGE, iso.NPC_IMAGE):
        (root / image).unlink()
    write_images(root)
    build_village().save(root / "maps" / "village.tmj")
    build_scene("village", "maps/village.tmj", village_entities(), EVENING) \
        .save(root / "scenes" / "village.scene")
    house = build_house()
    house.save(root / "maps" / "maison.tmj")
    build_scene("maison", "maps/maison.tmj", house_entities(house), INDOORS) \
        .save(root / "scenes" / "maison.scene")
    data["scenes"] = ["scenes/village.scene", "scenes/maison.scene"]
    data["engine"]["title_screen"] = True
    data["engine"]["gravity"] = False
    data["version"] = "1.0"
    core_project.write_project(core_project.project_file_path(root, data), data)
    for item, icon, name in ((HOUSE_KEY, HOUSE_KEY_ICON, "item.cle_maison"),
                             (LOCKET, LOCKET_ICON, "item.medaillon")):
        write_json(root / "items" / f"{item}.json", {"name": name, "icon": icon, "stack": False})
    write_json(root / "quests" / "medaillon.json", QUEST)
    write_json(root / "menus" / "victory.json", VICTORY)
    write_json(root / "menus" / "title.json", TITLE)
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", {"language": LANGUAGES[code], "texts": texts,
                                                    "dialogues": dialogues(code)})
    return root


if __name__ == "__main__":
    print(build())
