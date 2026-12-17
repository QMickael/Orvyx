"""Images du modèle Top-down (donjon vu de dessus), en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : dalles chaudes,
murs d'ardoise bleutée vus en légère plongée (leur face au nord, une ombre à
leur pied), eau profonde aux rides claires ; objets ombrés, cerclés de sombre.

Les tuiles de bord (mur, eau) suivent le masque de :mod:`orvyx.core.topdown_template` :
bits 1 haut, 2 droite, 4 bas, 8 gauche, du côté où se trouve le mur ou l'eau.
"""

from __future__ import annotations

import math

from orvyx.core import pixel_people as people
from orvyx.core import pixelart as px

TILE = 16

SLAB = px.ramp("#86807a", 6, dark=0.7)
GROUT = px.ramp("#4a4048", 3)
WALL_TOP = px.ramp("#3e425e", 5)
WALL_FACE = px.ramp("#6a6e92", 6)
WATER = [px.hex_rgb(h) for h in ("#17305e", "#1f4580", "#2a5ea4", "#3a78c0", "#62a2dc",
                                 "#b4dcf4")]
FOAM = (226, 240, 250)
WOOD = px.ramp("#a8683a", 5)
RED_WOOD = px.ramp("#a83a44", 5)
IRON = px.ramp("#7c8296", 5)
GOLD = px.ramp("#f0b83a", 6)
STONE = px.ramp("#a49c90", 6)
RUNE = px.ramp("#5ab4f0", 5)
FLAME = [px.hex_rgb(h) for h in ("#c83a1e", "#f07a22", "#ffb83a", "#ffe68a", "#fffbe6")]


# ── Tuiles ───────────────────────────────────────────────────────────────────

def _slab_level(x: int, y: int) -> float:
    """Éclairement d'une grande dalle (16 × 8, rangées décalées) : ton propre,
    usure douce, arête éclairée en haut."""
    shift = 8 if (y // 8) % 2 else 0
    ly = y % 8
    slab = ((x + shift) // 16 % 2, y // 8 % 2)
    tone = (px.hash01(*slab, 41) - 0.5) * 0.14
    level = 0.48 + tone + (px.fbm(x / 4, y / 4, 2, seed=8, period=4) - 0.5) * 0.18
    if ly == 1:
        level += 0.12
    return level


def _floor(c: px.Canvas, ox: int, oy: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            shift = 8 if (y // 8) % 2 else 0
            if (x + shift) % 16 == 0 or y % 8 == 0:
                c.set(ox + x, oy + y, SLAB[1])
            else:
                c.ramp_pixel(ox + x, oy + y, SLAB, _slab_level(x, y))
    for x, y in ((11, 3), (12, 4)):                             # une fissure
        c.set(ox + x, oy + y, SLAB[1])


def _wall_top(c: px.Canvas, ox: int, oy: int) -> None:
    """Le dessus d'un mur épais : gros moellons sombres, peu contrastés."""
    for y in range(TILE):
        for x in range(TILE):
            shift = 5 if (y // 5) % 2 else 0
            joint = y % 5 == 4 or (x + shift) % 10 == 9
            level = 0.45 + (px.fbm(x / 4, y / 4, 2, seed=3, period=4) - 0.5) * 0.3
            if joint:
                level = 0.05
            elif y % 5 == 0:
                level += 0.15
            c.ramp_pixel(ox + x, oy + y, WALL_TOP, level)


def _water_level(x: int, y: int, t: float = 0.0) -> float:
    n = px.fbm(x / 8 + t, y / 4, 2, seed=12, period=2)
    ripple = math.sin((x + 2 * y) / 16 * 2 * math.pi * 2 + n * 4)
    level = 0.45 + (n - 0.5) * 0.4
    if ripple > 0.86:
        level += 0.35
    return level


def _water(c: px.Canvas, ox: int, oy: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            c.set(ox + x, oy + y, WATER[px.dither(_water_level(x, y), x, y, len(WATER), band=0.1)])


def _stairs(c: px.Canvas, ox: int, oy: int) -> None:
    """Escalier qui descend vers le haut de l'image, dans l'ombre."""
    for y in range(TILE):
        for x in range(TILE):
            if x < 2 or x > 13:
                c.ramp_pixel(ox + x, oy + y, WALL_FACE, 0.5 if x < 2 else 0.2)
                continue
            step = y // 4
            level = 0.15 + step * 0.17
            if y % 4 == 3:
                level += 0.2                                  # nez de marche
            elif y % 4 == 0:
                level -= 0.1
            c.ramp_pixel(ox + x, oy + y, STONE, level)


def _edge_distance(mask: int, x: int, y: int) -> float:
    d = 99.0
    for bit, dist in ((1, y), (2, 15 - x), (4, 15 - y), (8, x)):
        if mask & bit:
            d = min(d, dist)
    return d


def _wall_edge(c: px.Canvas, ox: int, oy: int, mask: int) -> None:
    """Sol au pied d'un mur : la face du mur au nord, un rebord ailleurs, une ombre."""
    _floor(c, ox, oy)
    for y in range(TILE):
        for x in range(TILE):
            px_ = (ox + x, oy + y)
            if mask & 1 and y < 5:                            # face du mur, vue de biais
                brick = (x + (4 if y < 2 else 0)) % 8 == 0 or y == 2
                level = 0.62 - y * 0.06 + (px.noise(x / 3, y, 4) - 0.5) * 0.15
                c.ramp_pixel(*px_, WALL_FACE, 0.15 if brick else level)
                if y == 4:
                    c.set(*px_, WALL_FACE[0])
                continue
            if mask & 8 and x < 2:
                c.ramp_pixel(*px_, WALL_FACE, 0.75 if x == 1 else 0.35)
                continue
            if mask & 2 and x > 13:
                c.ramp_pixel(*px_, WALL_FACE, 0.2 if x == 14 else 0.35)
                continue
            if mask & 4 and y > 14:
                c.ramp_pixel(*px_, WALL_FACE, 0.85)
                continue
            shadow = 0.0
            if mask & 1:
                shadow = max(shadow, 1 - (y - 5) / 4)
            if mask & 8:
                shadow = max(shadow, 1 - (x - 2) / 3)
            if mask & 2:
                shadow = max(shadow, (1 - (13 - x) / 2) * 0.6)
            if shadow > 0:
                dark = (18, 14, 30, round(140 * min(1.0, shadow)))
                if shadow > 0.66 or (shadow > 0.33 and (x + y) % 2 == 0):
                    c.set(*px_, dark)


def _water_edge(c: px.Canvas, ox: int, oy: int, mask: int) -> None:
    """Sol au bord de l'eau : l'eau, une ligne d'écume ondulée, la pierre mouillée."""
    _floor(c, ox, oy)
    for y in range(TILE):
        for x in range(TILE):
            wobble = (px.noise((x + y) / 4, 0.5, 21, period=8) - 0.5) * 1.6
            d = _edge_distance(mask, x, y) + wobble
            if d < 3:
                level = _water_level(x, y) - (0.15 if d > 2 else 0)
                c.set(ox + x, oy + y, WATER[px.dither(level, x, y, len(WATER), band=0.1)])
            elif d < 4:
                c.set(ox + x, oy + y, FOAM if (x + y) % 3 else WATER[4])
            elif d < 5.5:
                c.set(ox + x, oy + y, (20, 40, 70, 70))       # pierre mouillée


def tileset(columns: int = 4, count: int = 36, wall_edges: int = 4,
            water_edges: int = 20) -> px.Canvas:
    """Tuiles : sol, mur, eau, escalier, puis 16 bords de mur et 16 bords d'eau."""
    c = px.Canvas(TILE * columns, TILE * (count // columns))

    def at(index: int) -> tuple[int, int]:
        return index % columns * TILE, index // columns * TILE

    _floor(c, *at(0))
    _wall_top(c, *at(1))
    _water(c, *at(2))
    _stairs(c, *at(3))
    for mask in range(16):
        _wall_edge(c, *at(wall_edges + mask), mask)
        _water_edge(c, *at(water_edges + mask), mask)
    return c


# ── Personnages ──────────────────────────────────────────────────────────────

HERO = {**people.HERO}


def person_sheet(style: dict | None = None) -> px.Canvas:
    """Planche 4 × 4 d'un petit personnage (voir :func:`pixel_people.small_frame`)."""
    return people.small_sheet(style or HERO)


def slime_sheet(body: str = "#5cc24a", size: int = 16, crown: bool = False) -> px.Canvas:
    """Gelée vue de face : deux images côte à côte (haute, puis tassée), de
    ``size`` pixels de côté ; ``crown`` : une couronne d'or (un chef)."""
    colors = px.ramp(body, 6)
    k = size / 16
    frames = []
    for frame in range(2):
        c = px.Canvas(size, size)
        rx, ry = ((6.4, 5.4) if frame == 0 else (7.2, 4.6))
        rx, ry = rx * k, ry * k
        cy = size - 0.5 - ry
        for y in range(size):
            for x in range(size):
                dx, dy = (x + 0.5 - size / 2) / rx, (y + 0.5 - cy) / ry
                d = dx * dx + dy * dy
                if d > 1 or y + 0.5 > size - 0.5:
                    continue
                level = px.lit(dx, dy, math.sqrt(max(0.0, 1 - d)), 0.3)
                if dy > 0.6:
                    level -= 0.2
                c.ramp_pixel(x, y, colors, level)
        top = cy - ry
        for hx, hy in ((0.32, 0.25), (0.26, 0.32)):
            c.set(round(size * hx), round(top + size * hy * 0.6) + 1, (240, 255, 235))
        for side in (-1, 1):                                   # yeux
            ex = round(size / 2 + side * 2 * k - (1 if side < 0 else 0))
            ey = round(cy - ry * 0.1)
            for j in range(max(1, round(k))):
                for i in range(max(1, round(k))):
                    c.set(ex + i, ey + j, (22, 20, 34))
            c.set(ex, ey - 1, (255, 255, 255))
        if crown:
            base = round(top) + 1
            for x in range(round(size * 0.3), round(size * 0.7)):
                for y in range(base - round(3 * k), base):
                    tooth = (x - round(size * 0.3)) % max(2, round(3 * k))
                    if y >= base - round(1.2 * k) or tooth == 0:
                        c.ramp_pixel(x, y, GOLD, 0.85 - (y - base + 3 * k) * 0.08)
            c.set(size // 2, base - round(2 * k), (230, 60, 80))
        c.outline(0.72)
        frames.append(c)
    return px.sheet([frames])


# ── Objets ───────────────────────────────────────────────────────────────────

def chest(opened: bool) -> px.Canvas:
    """Coffre de bois cerclé d'or ; ouvert, son couvercle relevé et son trésor."""
    c = px.Canvas(16, 16)
    body_top = 7
    for y in range(body_top, 15):
        for x in range(1, 15):
            level = 0.62 - (y - body_top) * 0.05 - (0.12 if x > 11 else 0)
            if y == body_top:
                level = 0.85
            c.ramp_pixel(x, y, WOOD, level)
    if opened:
        for y in range(2, 6):                                   # couvercle relevé, vu par-dessous
            for x in range(2, 14):
                c.ramp_pixel(x, y, WOOD, 0.3 + (y - 2) * 0.05)
        for y in range(5, 8):
            for x in range(3, 13):
                c.ramp_pixel(x, y, GOLD, 0.75 - abs(x - 7.5) * 0.06 + (0.2 if (x + y) % 4 == 0 else 0))
        c.set(5, 5, (255, 255, 230))
    else:
        for y in range(3, body_top):                            # couvercle bombé
            for x in range(1, 15):
                n = (y - 3) / 4
                c.ramp_pixel(x, y, WOOD, 0.95 - n * 0.35 - (0.12 if x > 11 else 0))
        for y in range(7, 11):                                  # serrure
            c.ramp_pixel(7, y, GOLD, 0.9)
            c.ramp_pixel(8, y, GOLD, 0.5)
        c.set(7, 9, (30, 20, 20))
    for x in (3, 12):                                           # cerclage
        for y in range(3 if not opened else 7, 15):
            c.ramp_pixel(x, y, GOLD, 0.7 if x == 3 else 0.4)
    c.outline(0.7)
    return c


def door(wood: str = "#a8683a", metal: str = "#e8b23a") -> px.Canvas:
    """Porte verrouillée dans son encadrement de pierre ; serrure au milieu."""
    planks, band = px.ramp(wood, 5), px.ramp(metal, 5)
    c = px.Canvas(16, 16)
    for y in range(16):
        for x in range(16):
            if x < 2 or x > 13 or y < 2:
                c.ramp_pixel(x, y, STONE, 0.7 if (x < 2 or y < 2) and x < 14 else 0.3)
                continue
            level = 0.55 - (0.25 if (x - 2) % 4 == 3 else 0) - (y - 2) * 0.015
            c.ramp_pixel(x, y, planks, level)
    for y in (4, 12):
        for x in range(2, 14):
            c.ramp_pixel(x, y, band, 0.75 if y == 4 else 0.55)
    c.sphere(7.5, 8, 2.2, 2.4, band)
    c.set(7, 8, (24, 16, 20))
    c.set(7, 9, (24, 16, 20))
    return c


def gate() -> px.Canvas:
    """Grille de fer : barreaux ronds (on voit au travers), traverses rivetées."""
    c = px.Canvas(16, 16)
    for x in range(1, 16, 4):
        for y in range(16):
            c.ramp_pixel(x, y, IRON, 0.85)
            c.ramp_pixel(x + 1, y, IRON, 0.35)
    for y in (1, 13):
        for yy in (y, y + 1):
            for x in range(16):
                c.ramp_pixel(x, yy, IRON, 0.65 if yy == y else 0.25)
        for x in range(2, 16, 4):
            c.set(x, y, IRON[4])
    return c


def lever(on: bool) -> px.Canvas:
    """Levier sur son socle : penché à gauche, ou tiré à droite (pommeau vert)."""
    c = px.Canvas(16, 16)
    for y in range(11, 15):
        for x in range(3, 13):
            c.ramp_pixel(x, y, IRON, 0.85 if y == 11 else 0.4 - (x - 3) * 0.02)
    tip = (12.0 if on else 3.5, 3.0)
    c.line(7.5, 11, tip[0], tip[1] + 1, lambda x, y: WOOD[3])
    c.line(8.5, 11, tip[0] + 1, tip[1] + 1, lambda x, y: WOOD[1])
    knob = px.ramp("#58c85a" if on else "#e04848", 5)
    c.sphere(tip[0] + 0.5, tip[1], 2.2, 2.2, knob)
    c.outline(0.7)
    return c


def plate(on: bool) -> px.Canvas:
    """Dalle à presser ; enfoncée, sa rune s'allume."""
    c = px.Canvas(16, 16)
    for y in range(1, 15):
        for x in range(1, 15):
            edge = x in (1, 14) or y in (1, 14)
            if on:
                level = 0.3 if edge else 0.42
                if edge and (x == 14 or y == 14):
                    level = 0.6
            else:
                level = 0.55
                if x == 2 or y == 2:
                    level = 0.85
                elif x == 13 or y == 13:
                    level = 0.25
                if edge:
                    level = 0.2
            c.ramp_pixel(x, y, STONE, level)
    rune = [(7, 5), (8, 5), (6, 6), (9, 6), (6, 7), (9, 7), (7, 8), (8, 8), (7, 9), (8, 9),
            (7, 10), (8, 10)]
    for x, y in rune:
        if on:
            c.set(x, y + 1, RUNE[4 if (x + y) % 2 else 3])
        else:
            c.set(x, y, STONE[1])
    return c


def block() -> px.Canvas:
    """Bloc à pousser : pierre taillée, biseautée, un carré gravé."""
    c = px.Canvas(16, 16)
    for y in range(16):
        for x in range(16):
            level = 0.55 + (px.fbm(x / 3, y / 3, 2, seed=30) - 0.5) * 0.2
            if x == 1 or y == 1:
                level = 0.92
            elif x == 14 or y == 14:
                level = 0.2
            if x in (0, 15) or y in (0, 15):
                level = 0.05
            if 5 <= x <= 10 and 5 <= y <= 10 and (x in (5, 10) or y in (5, 10)):
                level = 0.3 if (x == 5 or y == 5) else 0.8
            c.ramp_pixel(x, y, STONE, level)
    return c


def heart() -> px.Canvas:
    """Petit cœur rebondi (12 × 12)."""
    from orvyx.core import platformer_art
    return platformer_art.heart()


def key(color: str, big: bool) -> px.Canvas:
    """Icône de clé (12 × 12) : anneau, tige, panneton ; la grande porte une gemme."""
    colors = px.ramp(color, 5)
    c = px.Canvas(12, 12)
    radius = 3.2 if big else 2.7
    for y in range(12):
        for x in range(12):
            d = math.hypot(x + 0.5 - 3.5, y + 0.5 - 3.8)
            if 1.3 <= d <= radius:
                c.ramp_pixel(x, y, colors, 0.9 - (x + y) * 0.06)
    for x in range(5, 11):
        c.ramp_pixel(x, 3, colors, 0.85)
        c.ramp_pixel(x, 4, colors, 0.45)
    for x, depth in ((8, 7 if big else 6), (10, 8 if big else 6)):
        for y in range(5, depth + 1):
            c.ramp_pixel(x, y, colors, 0.55)
    if big:
        c.set(3, 3, (90, 200, 255))
        c.set(4, 4, (40, 120, 200))
    c.outline(0.7)
    return c


def torch(frame: int) -> px.Canvas:
    """Torche fixée au mur (16 × 16) : support de fer, flamme (deux images)."""
    c = px.Canvas(16, 16)
    for y in range(8, 14):                                      # manche
        c.ramp_pixel(7, y, WOOD, 0.7)
        c.ramp_pixel(8, y, WOOD, 0.35)
    for x in range(5, 11):                                      # coupelle de fer
        c.ramp_pixel(x, 8, IRON, 0.8 - (x - 5) * 0.08)
    c.ramp_pixel(6, 9, IRON, 0.4)
    c.ramp_pixel(9, 9, IRON, 0.3)
    for x in range(6, 10):
        c.ramp_pixel(x, 14, IRON, 0.5)
    lean = 0.6 if frame else -0.4
    for y in range(1, 8):
        t = (y - 1) / 7                                         # 0 en haut, 1 en bas
        half = 0.6 + t * 2.2
        cx = 7.5 + lean * (1 - t) * 1.5
        for x in range(6 - 2, 12):
            d = abs(x + 0.5 - cx - 0.5) / half
            if d > 1:
                continue
            level = (1 - d) * 0.6 + t * 0.4 + (0.1 if frame else 0)
            c.set(x, y, FLAME[px.dither(level, x, y, len(FLAME), band=0.2)])
    c.outline(0.6)
    return c


def torch_sheet() -> px.Canvas:
    """Deux images de torche côte à côte."""
    return px.sheet([[torch(0), torch(1)]])
