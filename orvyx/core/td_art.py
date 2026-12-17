"""Images du modèle Tower defense, en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : prairie, chemin de
terre aux bords herbus (16 masques : bits 1 haut, 2 droite, 4 bas, 8 gauche,
du côté où commence l'herbe), arbres ronds ; tours de pierre vues de trois
quarts, toit ou cristal à leur couleur ; gobelins et orcs ombrés.
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

TILE = 16

GRASS = px.ramp("#64aa42", 6)
DIRT = px.ramp("#c8a06a", 6)
LEAF = px.ramp("#3e8e3e", 6)
BARK = px.ramp("#6a4430", 4)
STONE = px.ramp("#aaa6a0", 6)
WOOD = px.ramp("#8a5a34", 5)
STEEL = px.ramp("#7a7e8e", 5)
ICE = px.ramp("#8ad8f8", 6)
SHADOW = (20, 40, 20, 90)

#: Première tuile de bord du chemin (après herbe, herbe fleurie, chemin).
ROAD_EDGES = 3


# ── Terrain ──────────────────────────────────────────────────────────────────

def _grass(c: px.Canvas, ox: int, oy: int, flowers: bool = False) -> None:
    for y in range(TILE):
        for x in range(TILE):
            level = 0.5 + (px.fbm(x / 4, y / 4, 2, seed=16, period=4) - 0.5) * 0.4
            if px.hash01(x, y, 16) > 0.9:
                level += 0.25
            c.ramp_pixel(ox + x, oy + y, GRASS, level)
    if flowers:
        for x, y, col in ((4, 4, (255, 240, 120)), (11, 11, (255, 255, 255)),
                          (12, 3, (240, 120, 160))):
            c.set(ox + x, oy + y, col)


def _dirt_level(x: int, y: int) -> float:
    level = 0.55 + (px.fbm(x / 4, y / 4, 2, seed=28, period=4) - 0.5) * 0.3
    if px.hash01(x, y, 28) > 0.93:
        level -= 0.3                                           # cailloux, ornières
    elif px.hash01(x, y, 29) > 0.95:
        level += 0.25
    return level


def _road(c: px.Canvas, ox: int, oy: int, mask: int = 0) -> None:
    """Chemin de terre ; ``mask`` : l'herbe déborde de ces côtés, une ombre en dessous."""
    for y in range(TILE):
        for x in range(TILE):
            d = 99.0
            for bit, dist in ((1, y), (2, 15 - x), (4, 15 - y), (8, x)):
                if mask & bit:
                    d = min(d, dist)
            d += (px.noise((x + y) / 4, 0.5, 31, period=8) - 0.5) * 1.6
            if d < 1.5:
                level = 0.5 + (px.fbm(x / 4, y / 4, 2, seed=16, period=4) - 0.5) * 0.4
                c.ramp_pixel(ox + x, oy + y, GRASS, level + 0.1)
            elif d < 2.5:
                c.ramp_pixel(ox + x, oy + y, GRASS, 0.2)         # bord de l'herbe, à l'ombre
            else:
                c.ramp_pixel(ox + x, oy + y, DIRT, _dirt_level(x, y) - (0.12 if d < 4 else 0))


def tileset(columns: int = 3) -> px.Canvas:
    """Tuiles : herbe, herbe fleurie, chemin, puis les 16 bords du chemin."""
    rows = math.ceil((ROAD_EDGES + 16) / columns)
    c = px.Canvas(TILE * columns, TILE * rows)

    def at(i: int) -> tuple[int, int]:
        return i % columns * TILE, i // columns * TILE

    _grass(c, *at(0))
    _grass(c, *at(1), flowers=True)
    _road(c, *at(2))
    for mask in range(16):
        _road(c, *at(ROAD_EDGES + mask), mask)
    return c


# ── Décor ────────────────────────────────────────────────────────────────────

def tree() -> px.Canvas:
    """Chêne rond : ombre portée, tronc, houppier en boules."""
    c = px.Canvas(16, 16)
    c.ellipse(9, 14.5, 6, 1.6, SHADOW)
    c.rect(7, 10, 9, 15, BARK[1])
    c.set(7, 10, BARK[2])
    leaves = lambda x, y: (px.noise(x / 2, y / 2, 8) - 0.5) * 2   # noqa: E731
    c.sphere(5, 7.5, 4, 3.8, LEAF, texture=leaves)
    c.sphere(10.5, 7.5, 4.2, 4, LEAF, texture=leaves)
    c.sphere(8, 5, 5, 4.6, LEAF, bias=0.08, texture=leaves)
    c.outline(0.72)
    return c


def spot() -> px.Canvas:
    """Socle où bâtir une tour : dalle octogonale biseautée."""
    c = px.Canvas(16, 16)
    for y in range(1, 15):
        for x in range(1, 15):
            if abs(x + 0.5 - 8) + abs(y + 0.5 - 8) > 10:
                continue
            level = 0.55
            if x + y < 12:
                level = 0.85 if abs(x + 0.5 - 8) + abs(y + 0.5 - 8) > 8.4 else 0.6
            elif abs(x + 0.5 - 8) + abs(y + 0.5 - 8) > 8.4:
                level = 0.2
            if (x, y) in ((6, 6), (7, 9), (10, 7)):
                level -= 0.2
            c.ramp_pixel(x, y, STONE, level)
    c.outline(0.6)
    return c


def base() -> px.Canvas:
    """Le château à défendre : donjon crénelé, porte, bannière."""
    c = px.Canvas(16, 16)
    for y in range(5, 16):
        for x in range(2, 14):
            level = 0.65 - (x - 2) * 0.03
            if y % 3 == 2 or (x + (1 if y // 3 % 2 else 0)) % 4 == 0:
                level -= 0.2
            c.ramp_pixel(x, y, STONE, level)
    for x in range(1, 15):
        for y in range(2, 5):
            if y == 4 or x % 3 != 0:
                c.ramp_pixel(x, y, STONE, 0.9 - (y - 2) * 0.15)
    for y in range(10, 16):
        for x in range(6, 10):
            c.ramp_pixel(x, y, WOOD, 0.35)
    c.set(7, 9, WOOD[1])
    c.set(8, 9, WOOD[1])
    c.rect(4, 7, 5, 9, (40, 40, 60))
    c.rect(11, 7, 12, 9, (40, 40, 60))
    c.outline(0.7)
    return c


def flag() -> px.Canvas:
    """Bannière rouge sur son mât (l'entrée des ennemis)."""
    c = px.Canvas(16, 16)
    for y in range(1, 16):
        c.ramp_pixel(4, y, WOOD, 0.7)
    red = px.ramp("#d83a3a", 5)
    for x in range(5, 14):
        wave = math.sin((x - 5) / 8 * math.pi * 1.5)
        for y in range(round(2 + wave), round(8 + wave - (x - 5) * 0.2)):
            c.ramp_pixel(x, y, red, 0.75 - (y - 2) * 0.06 + math.cos(x / 1.5) * 0.12)
    c.set(4, 0, (240, 200, 70))
    c.outline(0.7)
    return c


# ── Ennemis ──────────────────────────────────────────────────────────────────

def creature(body: str, size: int, *, tusks: bool = False, helmet: bool = False) -> px.Canvas:
    """Gobelin (petit) ou orc (``tusks``, ``helmet``) vu de face, ``size`` pixels."""
    colors = px.ramp(body, 6)
    c = px.Canvas(size, size)
    k = size / 10
    c.ellipse(size / 2, size - 1, size * 0.35, k * 0.8, SHADOW)
    for x in (round(size / 2 - 2 * k), round(size / 2 + 1 * k)):      # jambes
        for y in range(round(size - 3 * k), size - 1):
            c.ramp_pixel(x, y, px.ramp("#5a4030", 4), 0.4)
    c.sphere(size / 2, size * 0.62, size * 0.3, size * 0.24, px.ramp("#7a5a3a", 5))   # haillons
    c.sphere(size / 2, size * 0.38, size * 0.33, size * 0.3, colors, bias=0.05)        # tête
    for side in (-1, 1):                                                # oreilles pointues
        ex = size / 2 + side * size * 0.38
        c.line(ex, size * 0.36, ex + side * k * 1.6, size * 0.2, colors[3])
    eye_y = round(size * 0.38)
    for side in (-1, 1):
        c.set(round(size / 2 + side * k * 1.2 - (1 if side < 0 else 0)), eye_y, (255, 230, 90))
    if tusks:
        for side in (-1, 1):
            c.set(round(size / 2 + side * k - (1 if side < 0 else 0)), round(size * 0.52),
                  (250, 246, 230))
    if helmet:
        for x in range(round(size * 0.2), round(size * 0.8)):
            for y in range(round(size * 0.08), round(size * 0.24)):
                c.ramp_pixel(x, y, STEEL, 0.85 - (y - size * 0.08) * 0.1)
        c.set(round(size / 2), round(size * 0.04), STEEL[3])
    c.outline(0.72)
    return c


# ── Tours ────────────────────────────────────────────────────────────────────

def tower(kind: str, color: str, level: int = 1) -> px.Canvas:
    """Tour de 16 × 16 : ``archer`` (toit pointu), ``cannon`` (trapue, un canon),
    ``frost`` (un cristal) ; ``level`` 2 : une bannière dorée en plus."""
    roof = px.ramp(color, 6)
    c = px.Canvas(16, 16)
    c.ellipse(8.5, 15, 6.5, 1.4, SHADOW)
    wide = kind == "cannon"
    x0, x1 = (2, 14) if wide else (4, 12)
    top = 8 if wide else 6
    for y in range(top, 16):                                     # le fût de pierre
        for x in range(x0, x1):
            n = (x + 0.5 - (x0 + x1) / 2) / ((x1 - x0) / 2)
            lvl = px.lit(n, 0.1, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            if y % 3 == 0 or (x + (2 if y // 3 % 2 else 0)) % 4 == 0:
                lvl -= 0.18
            c.ramp_pixel(x, y, STONE, lvl)
    if kind == "archer":
        c.rect(7, top + 3, 9, top + 6, (30, 26, 34))            # meurtrière
        for y in range(0, top + 1):                              # toit pointu
            half = (y + 1) / (top + 1) * ((x1 - x0) / 2 + 1)
            for x in range(math.floor(8 - half), math.ceil(8 + half)):
                n = (x + 0.5 - 8) / max(half, 1)
                c.ramp_pixel(x, y, roof, 0.8 - n * 0.35 - (0.15 if y % 2 else 0))
    elif kind == "cannon":
        for x in range(x0 - 1, x1 + 1):                          # créneaux
            for y in range(top - 3, top):
                if y == top - 1 or (x - x0) % 3 != 2:
                    c.ramp_pixel(x, y, roof, 0.75 - (y - top + 3) * 0.15)
        for x in range(9, 15):                                   # le canon
            c.ramp_pixel(x, top - 5, STEEL, 0.8)
            c.ramp_pixel(x, top - 4, STEEL, 0.4)
        c.sphere(9, top - 4, 2.2, 2, STEEL)
    else:                                                        # givre : un cristal
        for y in range(0, top + 2):
            half = 3.2 * (1 - abs(y - (top + 2) * 0.55) / ((top + 2) * 0.6))
            for x in range(math.floor(8 - half), math.ceil(8 + half)):
                n = (x + 0.5 - 8) / max(half, 1)
                c.ramp_pixel(x, y, roof, 0.95 - n * 0.4 + (0.1 if x == 7 else 0))
        c.set(7, 2, (255, 255, 255))
    if level >= 2:
        gold = px.ramp("#f2c43a", 5)
        for y in range(top + 2, top + 6):                        # bannière dorée
            for x in range(x0 + 1, x0 + 4):
                c.ramp_pixel(x, y, gold, 0.8 - (y - top - 2) * 0.12)
        c.set(x0 + 2, top + 6, gold[1])
    c.outline(0.72)
    return c


def arrow() -> px.Canvas:
    """Flèche des tours d'archer (8 × 3)."""
    c = px.Canvas(8, 3)
    for x in range(1, 6):
        c.set(x, 1, (150, 110, 60))
    c.set(6, 1, (220, 224, 232))
    c.set(7, 1, (250, 250, 255))
    c.set(0, 0, (240, 240, 230))
    c.set(0, 2, (240, 240, 230))
    return c


def ball() -> px.Canvas:
    """Boulet de canon (6 × 6)."""
    c = px.Canvas(6, 6)
    c.sphere(3, 3, 2.8, 2.8, px.ramp("#4a4a56", 5), bias=0.1)
    return c


def snowflake() -> px.Canvas:
    """Flocon des tours de givre (5 × 5)."""
    c = px.Canvas(5, 5)
    for x, y in ((2, 0), (2, 1), (2, 3), (2, 4), (0, 2), (1, 2), (3, 2), (4, 2),
                 (1, 1), (3, 3), (1, 3), (3, 1)):
        c.set(x, y, (200, 236, 255))
    c.set(2, 2, (255, 255, 255))
    return c
