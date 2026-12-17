"""Images du modèle de course (vue de dessus), en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : pelouse tondue,
asphalte grenu, vibreurs rouges et blancs au bord de la piste, piles de
pneus et arbres ombrés ; voitures de course lustrées vues d'en haut.

Les vibreurs sont des tuiles à part (16 masques : bits 1 haut, 2 droite,
4 bas, 8 gauche, du côté où la piste s'arrête), posées sur un calque au-dessus du sol.
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

TILE = 16

GRASS = px.ramp("#58a83c", 6)
ASPHALT = px.ramp("#5a5c66", 6)
SAND = px.ramp("#dcc088", 5)
MUD = px.ramp("#7a5434", 5)
ICE = [px.hex_rgb(h) for h in ("#9cc8e8", "#bcdcf2", "#d8ecf8", "#f2faff")]
RUBBER = px.ramp("#38383e", 5)
TIRE_RED = px.ramp("#d84038", 5)
LEAF = px.ramp("#3a8a3a", 6)
KERB_RED, KERB_WHITE = (214, 52, 46), (240, 240, 236)


def _grass(c: px.Canvas, ox: int, oy: int, flowers: bool = False) -> None:
    """Pelouse tondue : bandes douces, touffes, fleurs (seconde variante)."""
    for y in range(TILE):
        for x in range(TILE):
            n = px.fbm(x / 4, y / 4, 2, seed=2, period=4)
            level = 0.5 + (n - 0.5) * 0.35
            if px.hash01(x, y, 4) > 0.9:
                level += 0.25
            c.ramp_pixel(ox + x, oy + y, GRASS, level)
    if flowers:
        for x, y, col in ((3, 4, (255, 240, 120)), (11, 9, (255, 255, 255)), (6, 13, (240, 140, 200))):
            c.set(ox + x, oy + y, col)


def _asphalt(c: px.Canvas, ox: int, oy: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            n = px.hash01(x, y, 8)
            level = 0.45 + (px.fbm(x / 4, y / 4, 2, seed=6, period=4) - 0.5) * 0.18
            if n > 0.9:
                level += 0.18
            elif n < 0.08:
                level -= 0.15
            c.ramp_pixel(ox + x, oy + y, ASPHALT, level)


def _sand(c: px.Canvas, ox: int, oy: int) -> None:
    """Bac à sable : rides du vent, grains plus sombres."""
    for y in range(TILE):
        for x in range(TILE):
            ripple = math.sin((x + y * 2) / 16 * 2 * math.pi * 2)
            level = 0.55 + ripple * 0.12 + (px.hash01(x, y, 3) - 0.5) * 0.15
            c.ramp_pixel(ox + x, oy + y, SAND, level)


def _mud(c: px.Canvas, ox: int, oy: int) -> None:
    """Boue : ornières sombres, flaques qui luisent."""
    for y in range(TILE):
        for x in range(TILE):
            n = px.fbm(x / 8, y / 8, 3, seed=19, period=2)
            level = 0.45 + (n - 0.5) * 0.3 + (0.12 if (y % 8) in (2, 3) else 0)
            if px.hash01(x, y, 19) > 0.93:
                level -= 0.25
            if n > 0.7:
                c.set(ox + x, oy + y, (106, 96, 92) if (x - y) % 6 else (160, 150, 146))
                continue
            c.ramp_pixel(ox + x, oy + y, MUD, level)


def _ice(c: px.Canvas, ox: int, oy: int) -> None:
    """Glace : bleu pâle, reflets en biais, fines rayures."""
    for y in range(TILE):
        for x in range(TILE):
            level = 0.45 + (px.fbm(x / 4, y / 4, 2, seed=27, period=4) - 0.5) * 0.3
            if (x - y) % 16 in (0, 1):
                level += 0.35
            if (x + 2 * y) % 23 == 0:
                level -= 0.3
            c.set(ox + x, oy + y, ICE[px.dither(level, x, y, len(ICE), band=0.15)])


def _tires(c: px.Canvas, ox: int, oy: int) -> None:
    """Pile de pneus : quatre pneus vus de dessus, un sur deux cerclé de rouge."""
    for k, (cx, cy) in enumerate(((4, 4), (12, 4), (4, 12), (12, 12))):
        colors = TIRE_RED if k in (1, 2) else RUBBER
        for y in range(cy - 4, cy + 4):
            for x in range(cx - 4, cx + 4):
                d = math.hypot(x + 0.5 - cx, y + 0.5 - cy)
                if d > 4:
                    continue
                if d < 1.6:
                    c.set(ox + x, oy + y, (24, 22, 26))         # le trou
                    continue
                nx, ny = (x + 0.5 - cx) / 4, (y + 0.5 - cy) / 4
                level = px.lit(nx, ny, 0.6, 0.3)
                if d < 2.4:
                    level = 1 - level                          # bord intérieur
                c.ramp_pixel(ox + x, oy + y, colors, level)


def _tree(c: px.Canvas, ox: int, oy: int) -> None:
    """Arbre vu de dessus : ombre portée, houppier en boules."""
    _grass(c, ox, oy)
    c.ellipse(ox + 9.5, oy + 10, 6.5, 5.5, (20, 50, 20, 120))
    leaves = lambda x, y: (px.noise(x / 2, y / 2, 5) - 0.5) * 2   # noqa: E731
    c.sphere(ox + 7.5, oy + 7.5, 6.6, 6.6, LEAF, texture=leaves)
    c.sphere(ox + 6, oy + 6, 3.2, 3.0, LEAF, bias=0.15, texture=leaves)


def _finish(c: px.Canvas, ox: int, oy: int) -> None:
    for y in range(TILE):
        for x in range(TILE):
            white = ((x // 4) + (y // 4)) % 2
            c.set(ox + x, oy + y, (236, 236, 232) if white else (28, 28, 32))


def _kerb(c: px.Canvas, ox: int, oy: int, mask: int) -> None:
    """Vibreur : bande rouge et blanche de 3 pixels le long des bords du masque."""
    for y in range(TILE):
        for x in range(TILE):
            for bit, dist, along in ((1, y, x), (2, 15 - x, y), (4, 15 - y, x), (8, x, y)):
                if mask & bit and dist < 3:
                    col = KERB_RED if (along // 4) % 2 else KERB_WHITE
                    if dist == 2:
                        col = px.shade(col, 0.75)              # le bord du vibreur
                    c.set(ox + x, oy + y, col)


SNOW = [px.hex_rgb(h) for h in ("#a8b8d0", "#c8d4e6", "#e4ecf6", "#f8fbff")]
PINE = px.ramp("#2e6a4a", 5)


def _snow(c: px.Canvas, ox: int, oy: int) -> None:
    """Neige : congères douces, ombres bleues, scintillements."""
    for y in range(TILE):
        for x in range(TILE):
            level = 0.6 + (px.fbm(x / 4, y / 4, 2, seed=33, period=4) - 0.5) * 0.4
            if px.hash01(x, y, 33) > 0.97:
                level = 1.0
            c.set(ox + x, oy + y, SNOW[px.dither(level, x, y, len(SNOW), band=0.15)])


def _snowy_pine(c: px.Canvas, ox: int, oy: int) -> None:
    """Sapin enneigé vu de dessus : étoile de branches, neige sur le dessus."""
    _snow(c, ox, oy)
    c.ellipse(ox + 9.5, oy + 10, 6, 5, (60, 80, 120, 110))
    for y in range(TILE):
        for x in range(TILE):
            dx, dy = x + 0.5 - 7.5, y + 0.5 - 7.5
            r = math.hypot(dx, dy)
            spikes = 6.6 - 1.4 * abs(math.cos(math.atan2(dy, dx) * 4))
            if r > spikes:
                continue
            level = px.lit(dx / 7, dy / 7, 0.7, 0.3)
            if r < 3 or (r < 5 and (x + y) % 3 == 0 and dx + dy < 0):
                c.set(ox + x, oy + y, SNOW[3 if dx + dy < 0 else 2])
                continue
            c.ramp_pixel(ox + x, oy + y, PINE, level)


#: Première tuile de vibreur (après les neuf tuiles du sol).
KERBS = 9
#: Puis la neige et le sapin enneigé (variante d'hiver de l'herbe et de l'arbre).
SNOW_TILE, PINE_TILE = KERBS + 16, KERBS + 17


def tileset(columns: int = 9) -> px.Canvas:
    """Tuiles : herbe, herbe fleurie, route, sable, boue, glace, pneus, arbre,
    damier ; puis les 16 vibreurs (masque 0 : vide), la neige, le sapin enneigé."""
    rows = math.ceil((PINE_TILE + 1) / columns)
    c = px.Canvas(TILE * columns, TILE * rows)

    def at(i: int) -> tuple[int, int]:
        return i % columns * TILE, i // columns * TILE

    _grass(c, *at(0))
    _grass(c, *at(1), flowers=True)
    _asphalt(c, *at(2))
    _sand(c, *at(3))
    _mud(c, *at(4))
    _ice(c, *at(5))
    _tires(c, *at(6))
    _tree(c, *at(7))
    _finish(c, *at(8))
    for mask in range(16):
        _kerb(c, *at(KERBS + mask), mask)
    _snow(c, *at(SNOW_TILE))
    _snowy_pine(c, *at(PINE_TILE))
    return c


def car(body: str, stripe: str = "#f4f4f0", width: int = 12, height: int = 8) -> px.Canvas:
    """Voiture de course vue de dessus, tournée vers la droite : carrosserie
    lustrée, bande, cockpit, aileron, roues."""
    colors = px.ramp(body, 6)
    c = px.Canvas(width, height)
    for x in (2, 3, 8, 9):                                     # roues
        c.set(x, 0, RUBBER[1])
        c.set(x, height - 1, RUBBER[0])
    cy = height / 2
    for y in range(1, height - 1):
        for x in range(width):
            n = (y + 0.5 - cy) / (cy - 1)
            taper = 1 if x < width - 3 else 1 - (x - width + 3) * 0.25
            if abs(n) > taper or (x == 0 and abs(n) > 0.6):
                continue
            level = px.lit(0.0, n, math.sqrt(max(0.0, 1 - n * n)), 0.3)
            c.ramp_pixel(x, y, colors, level)
    stripe_c = px.hex_rgb(stripe)
    for x in range(1, width - 1):
        if not (6 <= x <= 7):
            c.set(x, round(cy) - 1, stripe_c)
    for y in range(round(cy) - 2, round(cy) + 2):              # cockpit
        c.set(6, y, (40, 50, 70))
        c.set(7, y, (120, 180, 220) if y < cy else (70, 110, 150))
    for y in range(1, height - 1):                             # aileron
        c.set(0, y, colors[1])
    c.set(width - 1, round(cy) - 2, (255, 240, 170))
    c.set(width - 1, round(cy) + 1, (255, 240, 170))
    return c
