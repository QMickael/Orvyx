"""Images du modèle Stratégie, en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : prairie, rivière aux
rives de sable et d'écume, arbres et gisements ombrés ; bâtiments vus de
trois quarts (façade, toit, ombre au sol), le toit ou la bannière à la
couleur du camp ; petites unités de face, tunique du camp.

Les rives suivent un masque : bits 1 haut, 2 droite, 4 bas, 8 gauche, du
côté où se trouve l'eau.
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

TILE = 16

GRASS = px.ramp("#62a844", 6)
WATER = [px.hex_rgb(h) for h in ("#1e4a8a", "#2a62a8", "#3a7cc0", "#5c9ed8", "#a8d4f0")]
SAND = px.ramp("#d8c488", 4)
FOAM = (230, 244, 250)
PINE = px.ramp("#2f7a44", 6)
BARK = px.ramp("#6a4430", 4)
LEAF = px.ramp("#3e8e3e", 6)
BERRY = px.ramp("#d83a5a", 4)
STONE = px.ramp("#a4a2a8", 6)
ORE = px.ramp("#8a7a62", 6)
GOLD = px.ramp("#f2c43a", 5)
SKIN = px.ramp("#eac09a", 4)
WALL = px.ramp("#d8c8a8", 6)
STONE_WALL = px.ramp("#b4b0a8", 6)
TIMBER = px.ramp("#6a4430", 5)
PLANKS = px.ramp("#a87a4a", 5)
WHEAT = px.ramp("#e0c050", 5)
STEEL = px.ramp("#b8bcc8", 5)
SHADOW = (20, 40, 20, 90)

#: Première tuile de rive (après herbe, herbe fleurie, eau).
SHORES = 3


# ── Terrain ──────────────────────────────────────────────────────────────────

def _grass(c: px.Canvas, ox: int, oy: int, flowers: bool = False) -> None:
    for y in range(TILE):
        for x in range(TILE):
            level = 0.5 + (px.fbm(x / 4, y / 4, 2, seed=6, period=4) - 0.5) * 0.4
            if px.hash01(x, y, 6) > 0.9:
                level += 0.25                                     # brins clairs
            elif px.hash01(x, y, 7) > 0.94:
                level -= 0.25
            c.ramp_pixel(ox + x, oy + y, GRASS, level)
    if flowers:
        for x, y, col in ((4, 3, (255, 236, 110)), (11, 10, (255, 255, 255)),
                          (12, 4, (200, 140, 230)), (3, 12, (255, 236, 110))):
            c.set(ox + x, oy + y, col)


def _water_level(x: int, y: int) -> float:
    n = px.fbm(x / 8, y / 8, 2, seed=15, period=2)
    level = 0.45 + (n - 0.5) * 0.4
    if (x + 2 * y + round(n * 6)) % 16 in (0, 1) and n > 0.45:
        level += 0.35                                            # rides
    return level


def _water(c: px.Canvas, ox: int, oy: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            c.set(ox + x, oy + y, WATER[px.dither(_water_level(x, y), x, y, len(WATER), band=0.1)])


def _shore(c: px.Canvas, ox: int, oy: int, mask: int) -> None:
    """Herbe au bord de l'eau : l'eau, l'écume, le sable, puis l'herbe."""
    _grass(c, ox, oy)
    for y in range(TILE):
        for x in range(TILE):
            d = 99.0
            for bit, dist in ((1, y), (2, 15 - x), (4, 15 - y), (8, x)):
                if mask & bit:
                    d = min(d, dist)
            d += (px.noise((x + y) / 4, 0.5, 23, period=8) - 0.5) * 1.6
            if d < 2.5:
                c.set(ox + x, oy + y, WATER[px.dither(_water_level(x, y) - 0.1, x, y,
                                                       len(WATER), band=0.1)])
            elif d < 3.5:
                c.set(ox + x, oy + y, FOAM if (x + y) % 3 else WATER[3])
            elif d < 6:
                c.ramp_pixel(ox + x, oy + y, SAND, 0.65 - (d - 3.5) * 0.08)


def tileset(columns: int = 3) -> px.Canvas:
    """Tuiles : herbe, herbe fleurie, eau, puis les 16 rives (masque 0 : herbe)."""
    rows = math.ceil((SHORES + 16) / columns)
    c = px.Canvas(TILE * columns, TILE * rows)

    def at(i: int) -> tuple[int, int]:
        return i % columns * TILE, i // columns * TILE

    _grass(c, *at(0))
    _grass(c, *at(1), flowers=True)
    _water(c, *at(2))
    for mask in range(16):
        _shore(c, *at(SHORES + mask), mask)
    return c


# ── Gisements ────────────────────────────────────────────────────────────────

def tree() -> px.Canvas:
    """Sapin de 16 × 16 : trois étages de branches ombrés, ombre portée."""
    c = px.Canvas(16, 16)
    c.ellipse(9, 14.5, 5.5, 1.6, SHADOW)
    c.rect(7, 12, 9, 15, BARK[1])
    c.set(7, 12, BARK[2])
    for k, (top, bottom, half) in enumerate(((0, 6, 3.5), (3, 9, 5.5), (6, 13, 7.2))):
        for y in range(top, bottom):
            t = (y - top + 1) / (bottom - top)
            w = half * t
            for x in range(math.floor(7.5 - w), math.ceil(7.5 + w) + 1):
                if abs(x + 0.5 - 8) > w + 0.3:
                    continue
                n = (x + 0.5 - 8) / max(w, 1)
                level = 0.75 - n * 0.35 - t * 0.2 + (0.1 if k == 0 else 0)
                c.ramp_pixel(x, y, PINE, level)
    c.outline(0.72)
    return c


def bush() -> px.Canvas:
    """Buisson à baies de 12 × 12."""
    c = px.Canvas(12, 12)
    c.ellipse(6.5, 10.5, 5, 1.4, SHADOW)
    leaves = lambda x, y: (px.noise(x / 2, y / 2, 3) - 0.5) * 2   # noqa: E731
    c.sphere(4.5, 7, 3.6, 3.4, LEAF, texture=leaves)
    c.sphere(7.5, 6.5, 3.8, 3.8, LEAF, texture=leaves)
    c.sphere(6, 4.5, 3, 2.8, LEAF, bias=0.1, texture=leaves)
    for x, y in ((3, 6), (6, 4), (8, 7), (5, 8), (9, 5)):
        c.set(x, y, BERRY[2])
        c.set(x, y - 1, BERRY[3])
    c.outline(0.72)
    return c


def rocks(gold: bool) -> px.Canvas:
    """Tas de rochers (16 × 16) ; ``gold`` : du minerai et ses pépites."""
    c = px.Canvas(16, 16)
    ramp = ORE if gold else STONE
    c.ellipse(8.5, 13.5, 7, 2, SHADOW)
    for cx, cy, rx, ry in ((5, 9.5, 4.2, 3.8), (10.5, 9, 4.6, 4.2), (8, 12, 4, 2.8)):
        c.sphere(cx, cy, rx, ry, ramp, texture=lambda x, y: (px.hash01(x, y, 4) - 0.5))
    if gold:
        for x, y in ((4, 8), (10, 7), (12, 10), (7, 12), (9, 9)):
            c.sphere(x + 0.5, y + 0.5, 1.2, 1.1, GOLD, bias=0.2)
    c.outline(0.7)
    return c


def arrow() -> px.Canvas:
    """Flèche des archers et des tours (8 × 3)."""
    c = px.Canvas(8, 3)
    for x in range(1, 6):
        c.set(x, 1, (150, 110, 60))
    c.set(6, 1, STEEL[3])
    c.set(7, 1, STEEL[4])
    c.set(0, 0, (240, 240, 230))
    c.set(0, 2, (240, 240, 230))
    return c


def tech_icon(kind: str) -> px.Canvas:
    """Icône (16 × 16) d'une technologie : ``forgeage`` (épée sur l'enclume),
    ``empennage`` (flèche), ``cotte`` (cotte de mailles), ``herbes`` (plantes
    médicinales), ``brouette``."""
    c = px.Canvas(16, 16)
    if kind == "forgeage":
        c.rect(3, 11, 12, 12, STEEL[1])
        c.rect(5, 13, 10, 14, STEEL[0])
        for i in range(9):                                         # lame en diagonale
            c.set(3 + i, 10 - i, STEEL[4])
            c.set(4 + i, 10 - i, STEEL[2])
        c.rect(2, 9, 5, 9, GOLD[2])
        c.set(1, 11, TIMBER[1])
    elif kind == "empennage":
        for i in range(11):
            c.set(2 + i, 13 - i, TIMBER[3])
        c.rect(12, 1, 14, 3, STEEL[4])
        c.set(14, 1, STEEL[2])
        for d in range(3):
            c.set(1 + d, 12 - d, (240, 240, 230))
            c.set(3 + d, 14 - d, (210, 210, 200))
    elif kind == "cotte":
        for y in range(3, 14):
            for x in range(3, 13):
                if (y < 6 and 6 <= x <= 9) or (y >= 6 and x in (3, 12) and y > 9):
                    continue
                c.ramp_pixel(x, y, STEEL, 0.85 if (x + y) % 2 else 0.35)
    elif kind == "herbes":
        for i, x in enumerate((4, 8, 12)):
            for y in range(6 + i % 2, 14):
                c.set(x, y, LEAF[1])
            for dy in (0, 3):
                c.ellipse(x - 1.5, 7 + i % 2 + dy, 1.6, 0.9, LEAF[4])
                c.ellipse(x + 1.5, 8 + i % 2 + dy, 1.6, 0.9, LEAF[3])
        c.rect(3, 14, 13, 15, BARK[1])
    else:                                                          # brouette
        c.rect(2, 6, 11, 10, PLANKS[3])
        c.rect(3, 7, 10, 9, PLANKS[2])
        c.sphere(11.5, 11.5, 2.4, 2.4, TIMBER, bias=-0.1)
        c.line(1, 10, 1, 14, TIMBER[1])
        c.line(2, 10, 0, 6, TIMBER[2])
        c.ellipse(6.5, 6, 3, 1.4, WHEAT[3])
    c.outline(0.72)
    return c


def boat(color, kind: str, width: int = 20, height: int = 14) -> px.Canvas:
    """Bateau de trois quarts : ``pecheur`` (barque à voile, filet) ou
    ``galere`` (rames, voile carrée aux couleurs du camp, archers)."""
    camp = px.ramp(color, 5)
    c = px.Canvas(width, height)
    w, h = width, height
    c.ellipse(w / 2, h - 2, w * 0.48, 1.6, (20, 40, 80, 110))           # remous
    hull_top = h - 6
    for x in range(1, w - 1):                                           # coque en pointe
        t = abs(x - (w - 1) / 2) / ((w - 1) / 2)
        top = hull_top + (1 if t > 0.8 else 0)
        bottom = h - 3 - (2 if t > 0.85 else 1 if t > 0.65 else 0)
        for y in range(top, bottom + 1):
            c.ramp_pixel(x, y, PLANKS, 0.75 if y == top else 0.45 - (y - top) * 0.08)
    c.line(2, hull_top, w - 3, hull_top, TIMBER[3])
    mast = w // 2 - (1 if kind == "galere" else 2)
    c.line(mast, 1, mast, hull_top, TIMBER[1])
    if kind == "galere":
        for x in range(mast - 6, mast + 7):                             # voile carrée
            for y in range(2, hull_top - 2):
                c.ramp_pixel(x, y, camp, 0.75 - abs(x - mast) * 0.03 - (0.2 if y in (5, 6) else 0))
        for x in range(3, w - 3, 3):                                    # rames
            c.line(x, h - 3, x - 2, h - 1, TIMBER[2])
        for x in (3, w - 5):                                            # boucliers sur le bord
            c.sphere(x + 0.5, hull_top + 0.5, 1.2, 1.2, camp, bias=0.1)
    else:
        for y in range(2, hull_top - 1):                                # voile latine
            for x in range(mast + 1, mast + 1 + (y - 1) // 1 // 2 + 2):
                c.ramp_pixel(x, y, WALL, 0.8 - (x - mast) * 0.05)
        c.line(mast, 2, mast + 4, 2, camp[3])                           # fanion du camp
        c.rect(3, hull_top - 2, 6, hull_top - 1, (150, 130, 100))      # filet
    c.outline(0.72)
    return c


def fish() -> px.Canvas:
    """Banc de poissons (16 × 12) : rides sur l'eau et dos argentés."""
    c = px.Canvas(16, 12)
    for cx, cy, r in ((8, 6, 6.5), (8, 6, 4)):                          # rides
        for a in range(0, 360, 12):
            x, y = cx + r * math.cos(math.radians(a)), cy + r * 0.55 * math.sin(math.radians(a))
            c.set(round(x), round(y), (190, 220, 240, 150))
    for fx, fy in ((5, 5), (10, 7), (8, 4)):
        c.line(fx - 1, fy, fx + 1, fy, (210, 220, 230))
        c.set(fx + 2, fy - 1, (150, 170, 190))
        c.set(fx - 1, fy + 1, (90, 110, 140))
    return c


def stone_ball() -> px.Canvas:
    """Boulet des catapultes (5 × 5)."""
    c = px.Canvas(5, 5)
    c.sphere(2.5, 2.5, 2.3, 2.3, STONE_WALL, bias=0.1)
    c.outline(0.7)
    return c


def catapult(color, width: int = 16, height: int = 14) -> px.Canvas:
    """Catapulte de trois quarts : châssis à roues, bras levé et sa cuiller,
    un fanion à la couleur du camp."""
    camp = px.ramp(color, 5)
    c = px.Canvas(width, height)
    c.ellipse(width / 2, height - 1.5, width * 0.45, 1.2, SHADOW)
    for x in range(1, width - 1):                               # châssis
        for y in (height - 6, height - 5):
            c.ramp_pixel(x, y, TIMBER, 0.6 if y == height - 6 else 0.35)
    for wx in (3, width - 4):                                   # roues
        c.sphere(wx + 0.5, height - 3.5, 2.2, 2.2, TIMBER, bias=-0.1)
        c.set(wx, height - 4, TIMBER[0])
    for y in range(height - 10, height - 5):                    # montants
        c.ramp_pixel(width // 2 - 2, y, TIMBER, 0.55)
        c.ramp_pixel(width // 2 + 2, y, TIMBER, 0.4)
    c.line(width // 2 - 2, height - 10, width // 2 + 2, height - 10, TIMBER[1])
    c.line(width // 2, height - 6, 3, 1, TIMBER[3])             # bras
    c.rect(1, 0, 4, 2, STONE_WALL[3])                           # cuiller chargée
    c.set(2, 0, STONE_WALL[4])
    c.line(width - 3, height - 7, width - 3, height - 12, TIMBER[1])   # fanion
    c.rect(width - 3, height - 12, width - 1, height - 10, camp[3])
    c.outline(0.72)
    return c


# ── Unités ───────────────────────────────────────────────────────────────────

def unit(color, kind: str, width: int = 12, height: int = 14) -> px.Canvas:
    """Une unité de face : tunique à la couleur du camp ; villageois (hache),
    milicien (casque, épée, bouclier), archer (capuche, arc), moine (bure,
    étole du camp, crosse)."""
    tunic = px.ramp(color, 5)
    c = px.Canvas(width, height)
    c.ellipse(6, 13, 3.5, 1, SHADOW)
    for x in (4, 7):                                            # jambes
        for y in range(10, 13):
            c.ramp_pixel(x, y, BARK, 0.5)
            c.ramp_pixel(x + 1, y, BARK, 0.3)
    for y in range(6, 11):                                      # tunique
        for x in range(3, 9):
            n = (x + 0.5 - 6) / 3
            c.ramp_pixel(x, y, tunic, px.lit(n, 0.2, math.sqrt(max(0.0, 1 - n * n)), 0.25))
    c.set(3, 9, SKIN[2])
    c.set(8, 9, SKIN[1])
    c.sphere(6, 3.6, 2.8, 2.7, SKIN, bias=0.05)                 # tête
    c.set(5, 4, (40, 30, 30))
    c.set(7, 4, (40, 30, 30))
    if kind == "milicien":
        for x in range(3, 9):                                   # casque
            c.ramp_pixel(x, 1, STEEL, 0.9)
            c.ramp_pixel(x, 2, STEEL, 0.6)
        c.set(6, 3, STEEL[2])
        for y in range(2, 10):                                  # épée
            c.ramp_pixel(10, y, STEEL, 0.9 - y * 0.05)
        c.set(9, 9, TIMBER[2])
        c.set(11, 9, TIMBER[2])
        c.sphere(2.5, 8.5, 2.2, 2.6, tunic, bias=0.2)           # bouclier
        c.set(2, 8, GOLD[3])
    elif kind == "moine":
        robe = px.ramp("#7a5a3a", 5)
        for y in range(6, 13):                                  # bure jusqu'aux pieds
            for x in range(3 - (y > 9), 9 + (y > 9)):
                n = (x + 0.5 - 6) / 3.5
                c.ramp_pixel(x, y, robe, px.lit(n, 0.2, math.sqrt(max(0.0, 1 - n * n)), 0.25))
        for x in range(5, 8):                                   # étole du camp
            c.ramp_pixel(x, 7, tunic, 0.7)
        c.ramp_pixel(6, 7, tunic, 0.6)
        c.ramp_pixel(6, 8, tunic, 0.5)
        for x in (3, 9):                                        # capuche rabattue
            for y in (4, 5):
                c.ramp_pixel(x, y, robe, 0.45)
        for x in range(4, 9):
            c.ramp_pixel(x, 6, robe, 0.35)
        for y in range(1, 12):                                  # crosse
            c.set(10, y, TIMBER[2])
        c.set(10, 0, GOLD[3])
        c.set(11, 1, GOLD[3])
    elif kind == "archer":
        hood = px.ramp("#4a6a3a", 4)
        for y in range(0, 4):
            for x in range(3, 9):
                if (x + 0.5 - 6) ** 2 / 9 + (y + 0.5 - 3) ** 2 / 9 < 1 and not (4 <= x <= 7 and y == 3):
                    c.ramp_pixel(x, y, hood, 0.7 - y * 0.1)
        for y in range(2, 12):                                  # arc
            bend = 1.5 * math.sin((y - 2) / 9 * math.pi)
            c.set(round(10 + bend), y, TIMBER[3])
        c.line(10, 2, 10, 11, (230, 230, 220, 160))
    else:
        for y in range(1, 3):                                   # chapeau de paille
            for x in range(2 + y - 1, 10 - y + 1):
                c.ramp_pixel(x, y, WHEAT, 0.8 - (y - 1) * 0.3)
        for y in range(4, 11):                                  # manche de hache
            c.set(10, y, TIMBER[2])
        c.rect(9, 3, 12, 6, STEEL[3])
        c.set(9, 5, STEEL[1])
    c.outline(0.72)
    return c


# ── Bâtiments ────────────────────────────────────────────────────────────────

def _roof(c: px.Canvas, x0: float, x1: float, top: float, bottom: float, colors,
          overhang: float = 2) -> None:
    """Toit vu de trois quarts : un pan en trapèze, tuiles en rangs, rive sombre."""
    for y in range(math.floor(top), math.ceil(bottom)):
        t = (y - top) / max(1.0, bottom - top)
        inset = (1 - t) * (x1 - x0) * 0.18
        for x in range(math.floor(x0 - overhang + inset), math.ceil(x1 + overhang - inset)):
            level = 0.85 - t * 0.45
            if (y - math.floor(top)) % 3 == 2:
                level -= 0.2                                     # rangs de tuiles
            if x < x0 - overhang + inset + 1:
                level += 0.1
            c.ramp_pixel(x, y, colors, level)
    for x in range(math.floor(x0 - overhang), math.ceil(x1 + overhang)):
        c.set(x, math.ceil(bottom) - 1, colors[0])


def _wall(c: px.Canvas, x0: float, x1: float, top: float, bottom: float, colors,
          stone: bool = False) -> None:
    for y in range(math.floor(top), math.ceil(bottom)):
        for x in range(math.floor(x0), math.ceil(x1)):
            level = 0.6 - (x - x0) / max(1, x1 - x0) * 0.25
            if stone and ((y % 4 == 3) or (x + (2 if y // 4 % 2 else 0)) % 6 == 5):
                level -= 0.25
            c.ramp_pixel(x, y, colors, level)


def _door(c: px.Canvas, cx: float, bottom: float, w: int, h: int) -> None:
    for y in range(round(bottom - h), round(bottom)):
        for x in range(round(cx - w / 2), round(cx + w / 2)):
            c.ramp_pixel(x, y, TIMBER, 0.35 - (0.15 if x == round(cx - w / 2) else 0))


def _window(c: px.Canvas, x: int, y: int) -> None:
    c.rect(x, y, x + 3, y + 3, (50, 70, 110))
    c.set(x, y, (140, 180, 220))
    c.rect(x - 1, y + 3, x + 4, y + 4, TIMBER[3])


def _banner(c: px.Canvas, x: int, y: int, colors) -> None:
    c.line(x, y, x, y + 9, TIMBER[1])
    for yy in range(y, y + 5):
        for xx in range(x + 1, x + 6 - (yy - y) // 2):
            c.ramp_pixel(xx, yy, colors, 0.8 - (xx - x) * 0.06)


def building(color, kind: str, size: int) -> px.Canvas:
    """Bâtiment ``kind`` de ``size`` × ``size`` pixels, vu de trois quarts."""
    camp = px.ramp(color, 6)
    c = px.Canvas(size, size)
    s = size
    c.ellipse(s / 2 + 2, s - 3, s * 0.48, s * 0.12, SHADOW)
    if kind == "ferme":
        for y in range(4, s - 2):                                # champ de blé, clôture
            for x in range(2, s - 2):
                level = 0.75 if (y % 4) < 2 else 0.4
                level += (px.hash01(x, y, 2) - 0.5) * 0.25
                c.ramp_pixel(x, y, WHEAT, level)
        for x in range(1, s - 1):
            for y in (3, s - 2):
                c.set(x, y, TIMBER[3] if x % 4 else TIMBER[1])
        for y in range(3, s - 1):
            for x in (1, s - 2):
                c.set(x, y, TIMBER[2] if y % 4 else TIMBER[1])
        _banner(c, 3, 0, camp)
        c.outline(0.75)
        return c
    if kind in ("palissade", "porte"):
        for x in range(0, s, 3):                                 # pieux pointus
            if kind == "porte" and s * 0.25 <= x < s * 0.75:
                continue
            for y in range(2, s - 2):
                level = 0.75 - (x % 3) * 0.2 - (0.25 if y < 4 else 0.0)
                c.ramp_pixel(x, y, TIMBER, level)
                c.ramp_pixel(x + 1, y, TIMBER, level - 0.2)
            c.set(x, 1, TIMBER[1])
        for x in range(0, s):                                    # traverse, à la couleur du camp
            c.ramp_pixel(x, s // 2, camp, 0.45)
        if kind == "porte":
            g0, g1 = round(s * 0.25), round(s * 0.75)
            for y in range(4, s - 2):                            # battants de planches
                for x in range(g0, g1):
                    c.ramp_pixel(x, y, PLANKS, 0.6 - (0.25 if x in (g0, (g0 + g1) // 2) else 0))
            for x in range(g0, g1):
                c.ramp_pixel(x, 6, camp, 0.7)                    # la couleur du camp
                c.set(x, s - 5, TIMBER[1])
        c.outline(0.75)
        return c
    if kind == "eglise":
        x0, x1 = 4, s - 4
        _wall(c, x0, x1, s * 0.42, s - 3, STONE_WALL, stone=True)
        _roof(c, x0, x1, s * 0.22, s * 0.43, camp, overhang=2)
        tx0, tx1 = round(s * 0.62), round(s * 0.62) + 8          # clocher
        _wall(c, tx0, tx1, 6, s * 0.45, STONE_WALL, stone=True)
        for y in range(0, 7):
            for x in range(tx0 - 1, tx1 + 1):
                if abs(x + 0.5 - (tx0 + tx1) / 2) <= (y + 1) * 0.75:
                    c.ramp_pixel(x, y, camp, 0.8 - y * 0.05)
        c.rect(tx0 + 3, 9, tx0 + 5, 12, (30, 26, 30))
        cx = round(s * 0.32)                                     # rosace et porte
        c.ellipse(cx, s * 0.55, 2.2, 2.2, (60, 80, 140))
        c.set(cx, round(s * 0.55), (200, 210, 250))
        _door(c, cx, s - 3, max(4, s // 7), max(6, s // 4))
        c.outline(0.75)
        return c
    if kind == "forge":
        x0, x1 = 4, s - 4
        _wall(c, x0, x1, s * 0.42, s - 3, STONE_WALL, stone=True)
        _roof(c, x0, x1, s * 0.2, s * 0.43, camp, overhang=2)
        cx0 = round(s * 0.66)                                      # cheminée
        _wall(c, cx0, cx0 + 5, 2, s * 0.3, STONE_WALL, stone=True)
        c.rect(cx0 + 1, 2, cx0 + 4, 3, (40, 34, 30))
        c.rect(round(s * 0.24), round(s * 0.6), round(s * 0.56), s - 3, (40, 30, 26))   # foyer ouvert
        for x in range(round(s * 0.3), round(s * 0.5)):
            c.set(x, s - 5, (250, 150, 50) if x % 2 else (230, 90, 30))
            c.set(x, s - 6, (255, 210, 90) if x % 3 == 0 else (40, 30, 26))
        ax = round(s * 0.72)                                       # enclume
        c.rect(ax, s - 7, ax + 5, s - 6, STEEL[1])
        c.rect(ax + 1, s - 5, ax + 3, s - 4, STEEL[0])
        _banner(c, x0 + 1, round(s * 0.2) - 6, camp)
        c.outline(0.75)
        return c
    if kind == "port":
        for y in range(s // 2, s - 2):                                  # ponton sur l'eau
            for x in range(1, s - 1):
                c.ramp_pixel(x, y, PLANKS, 0.65 if (x // 3) % 2 else 0.45)
        for x in (2, s - 3):
            for y in range(s // 2, s - 1):
                c.set(x, y, TIMBER[1])
        _wall(c, 5, s - 5, s * 0.22, s * 0.5, PLANKS)
        _roof(c, 5, s - 5, 2, s * 0.24, camp)
        _door(c, s / 2, s * 0.5, max(4, s // 7), max(5, s // 6))
        for bx in (6, s - 9):                                           # caisses et filets
            c.rect(bx, s - 8, bx + 3, s - 5, TIMBER[3])
        _banner(c, s - 8, 0, camp)
        c.outline(0.75)
        return c
    if kind == "atelier":
        for y in range(s // 2, s - 3):                           # cour en terre battue
            for x in range(2, s - 2):
                c.ramp_pixel(x, y, SAND, 0.4 + (px.hash01(x, y, 3) - 0.5) * 0.3)
        _wall(c, 3, s - 3, s * 0.36, s * 0.62, PLANKS)
        _roof(c, 3, s - 3, 3, s * 0.37, camp)
        c.rect(round(s * 0.3), round(s * 0.42), round(s * 0.7), round(s * 0.62), (40, 30, 26))
        for x in range(round(s * 0.62), s - 4):                  # poutres empilées
            for y in (s - 7, s - 5):
                c.ramp_pixel(x, y, TIMBER, 0.6 if y == s - 7 else 0.4)
        c.sphere(6.5, s - 5.5, 2.4, 2.4, TIMBER, bias=-0.1)       # roue en attente
        c.set(6, s - 6, TIMBER[0])
        c.outline(0.75)
        return c
    if kind == "tour":
        x0, x1 = 4, s - 4
        _wall(c, x0, x1, 7, s - 2, STONE_WALL, stone=True)
        for x in range(x0 - 1, x1 + 1):                          # créneaux
            for y in range(3, 7):
                if y >= 5 or (x - x0) % 4 < 2:
                    c.ramp_pixel(x, y, STONE_WALL, 0.8 if y < 5 else 0.5)
        for x in range(x0, x1):
            c.ramp_pixel(x, 7, camp, 0.6)
        _door(c, s / 2, s - 2, 4, 6)
        c.set(round(s / 2) - 1, 11, (30, 26, 30))
        c.set(round(s / 2) - 1, 12, (30, 26, 30))
        _banner(c, x1 - 2, 0, camp)
        c.outline(0.75)
        return c
    if kind == "camp_de_tir":
        for y in range(s // 2, s - 3):                           # cour en terre battue
            for x in range(2, s - 2):
                c.ramp_pixel(x, y, SAND, 0.4 + (px.hash01(x, y, 1) - 0.5) * 0.3)
        for x in range(2, s - 2, 3):                             # palissade
            for y in range(s // 2 - 3, s // 2 + 1):
                c.ramp_pixel(x, y, TIMBER, 0.6)
        _wall(c, 4, s * 0.55, s * 0.28, s * 0.5, PLANKS)
        _roof(c, 4, s * 0.55, s * 0.08, s * 0.3, camp)
        for tx in (s * 0.72, s * 0.86):                          # cibles
            for r, col in ((3.2, (240, 240, 230)), (2.2, (210, 50, 50)), (1.1, (240, 240, 230))):
                c.ellipse(tx, s * 0.68, r, r, col)
            c.line(tx, s * 0.68 + 3, tx, s - 4, TIMBER[1])
        c.outline(0.75)
        return c
    stone = kind in ("forum", "caserne")
    walls = STONE_WALL if stone else (PLANKS if kind == "entrepot" else WALL)
    wall_top = s * (0.45 if kind != "caserne" else 0.35)
    x0, x1 = 3, s - 3
    _wall(c, x0, x1, wall_top, s - 3, walls, stone=stone)
    if kind == "maison":
        for x in (x0, (x0 + x1) // 2, x1 - 1):                   # colombages
            c.rect(x, wall_top, x + 1, s - 3, TIMBER[1])
        c.rect(x0, wall_top + 4, x1, wall_top + 5, TIMBER[1])
    if kind == "entrepot":
        for x in range(x0, x1, 3):
            c.rect(x, wall_top, x + 1, s - 3, PLANKS[1])
    if kind == "caserne":
        for x in range(x0 - 1, x1 + 1):                          # créneaux
            for y in range(round(wall_top) - 4, round(wall_top)):
                if (x - x0) % 5 < 3:
                    c.ramp_pixel(x, y, STONE_WALL, 0.85)
        c.rect(x0, wall_top, x1, wall_top + 2, camp[2])
        _banner(c, x0 + 2, round(wall_top) - 13, camp)
        _banner(c, x1 - 7, round(wall_top) - 13, camp)
    else:
        _roof(c, x0, x1, 2 if kind != "forum" else 5, wall_top + 1, camp,
              overhang=2 if kind != "forum" else 3)
    if kind == "forum":
        for x in range(x0 + 3, x1 - 2, 6):                       # colonnes
            for y in range(round(wall_top) + 1, s - 3):
                c.ramp_pixel(x, y, STONE_WALL, 0.9)
                c.ramp_pixel(x + 1, y, STONE_WALL, 0.45)
        _banner(c, round(s / 2), 0, camp)
    door_w = max(4, s // 6)
    _door(c, s / 2, s - 3, door_w + (4 if kind == "entrepot" else 0), max(6, s // 4))
    if kind in ("maison", "forum", "caserne"):
        _window(c, x0 + 3, round(wall_top) + 5)
        _window(c, x1 - 6, round(wall_top) + 5)
    if kind == "entrepot":
        for bx in (x1 - 3, x0 + 2):                               # tonneaux
            c.sphere(bx + 0.5, s - 4.5, 2, 2.4, PLANKS, bias=0.05)
    c.outline(0.75)
    return c
