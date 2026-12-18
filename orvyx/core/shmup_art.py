"""Images du modèle Shoot'em up, en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : vaisseaux ombrés,
coques claires éclairées d'en haut, réacteurs incandescents ; une caverne
de roche violette aux cristaux turquoise ; l'espace profond, ses nébuleuses
et ses étoiles (qui se raccordent à droite et à gauche, elles défilent).
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

TILE = 16

ROCK = px.ramp("#5e4a7e", 6)
CRYSTAL = px.ramp("#3ad8d0", 5)
HULL = px.ramp("#c8d2e8", 6)
BLUE = px.ramp("#3a6ad8", 5)
GLASS = px.ramp("#58d8ff", 5)
FLAME = [px.hex_rgb(h) for h in ("#d8401e", "#ff8a2a", "#ffd04a", "#fff6c8")]
RED = px.ramp("#d8404a", 6)
GREEN = px.ramp("#4ab85a", 6)
STEEL = px.ramp("#8a8ca8", 6)
PURPLE = px.ramp("#7a46b8", 6)
CORE = [px.hex_rgb(h) for h in ("#ff6a2a", "#ffa84a", "#ffe07a", "#fffbe0")]


# ── Roche ────────────────────────────────────────────────────────────────────

def _rock(c: px.Canvas, ox: int, top: bool = False, under: bool = False) -> None:
    """Roche violette ; ``top`` : surface couverte de cristaux, ``under`` :
    dessous en stalactites (transparentes entre les pointes)."""
    for y in range(TILE):
        for x in range(TILE):
            if under:
                drip = 12 + round(px.noise(x / 4, 0.5, 17, period=4) * 2) \
                    - (3 if x % 7 == 3 else 0) - (2 if x % 5 == 1 else 0)
                if y > drip:
                    continue
            n = px.fbm(x / 4, y / 4, 3, seed=44, period=4)
            level = 0.42 + (n - 0.5) * 0.5
            if (x + 2 * y) % 13 == 0 and n < 0.5:
                level -= 0.25                                    # fissures
            if under and y > 9:
                level -= 0.15
            c.ramp_pixel(ox + x, y, ROCK, level)
    if top:
        for x in range(TILE):
            height = 2 + round(px.noise(x / 2, 0.5, 9, period=8) * 2)
            for y in range(height):
                level = 0.85 - y * 0.2
                c.ramp_pixel(ox + x, y, CRYSTAL, level)
            c.set(ox + x, height, ROCK[0])
        for x in (3, 11):                                        # gros cristaux
            for y in range(0, 5):
                c.ramp_pixel(ox + x, y, CRYSTAL, 1.0 - y * 0.1)
            c.ramp_pixel(ox + x + 1, 1, CRYSTAL, 0.5)


def tileset(columns: int = 3) -> px.Canvas:
    """Tuiles : surface de la roche, roche pleine, dessous de la roche."""
    c = px.Canvas(TILE * columns, TILE)
    _rock(c, 0, top=True)
    _rock(c, TILE)
    _rock(c, TILE * 2, under=True)
    return c


# ── Vaisseaux ────────────────────────────────────────────────────────────────

def ship(width: int = 24, height: int = 14) -> px.Canvas:
    """Vaisseau du joueur, tourné vers la droite : coque claire, ailes bleues,
    verrière, réacteur."""
    c = px.Canvas(width, height)
    cy = height / 2
    # ailes (derrière la coque)
    for x in range(5, 14):
        span = 6.6 - (x - 5) * 0.45
        for y in range(round(cy - span), round(cy + span)):
            if abs(y + 0.5 - cy) < 2:
                continue
            c.ramp_pixel(x, y, BLUE, 0.75 if y < cy else 0.35)
    # coque : un fuseau ombré
    for x in range(3, width):
        t = (x - 3) / (width - 3)
        half = 3.4 * math.sqrt(max(0.0, 1 - t ** 3)) + 0.4
        for y in range(math.floor(cy - half), math.ceil(cy + half)):
            n = (y + 0.5 - cy) / half
            if abs(n) > 1:
                continue
            level = px.lit(0.1, n, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            c.ramp_pixel(x, y, HULL, level)
    c.rect(9, cy - 0.5, 17, cy + 0.5, BLUE[2])                   # liseré
    for x in range(13, 18):                                      # verrière
        for y in range(round(cy - 3), round(cy)):
            if (x - 15.5) ** 2 / 6 + (y + 0.5 - cy + 0.5) ** 2 / 4 <= 1:
                level = 0.95 if x + y < 15 else 0.5
                c.ramp_pixel(x, y, GLASS, level)
    for y in range(round(cy - 2), round(cy + 2)):                # réacteur
        c.set(2, y, FLAME[2])
        c.set(1, y, FLAME[1])
        c.set(0, y, FLAME[0] if abs(y + 0.5 - cy) < 1.5 else None)
    c.set(3, round(cy - 1), FLAME[3])
    c.set(3, round(cy), FLAME[3])
    c.outline(0.72)
    return c


def laser(width: int = 8, height: int = 3) -> px.Canvas:
    """Tir du joueur : un trait vert d'eau au cœur blanc, plus vif à l'avant."""
    c = px.Canvas(width, height)
    for x in range(width):
        fade = x / (width - 1)
        c.set(x, 0, (90, 255, 210, round(120 + 120 * fade)))
        c.set(x, 1, (230, 255, 245, round(160 + 95 * fade)))
        c.set(x, 2, (90, 255, 210, round(120 + 120 * fade)))
    return c


def drone(width: int = 16, height: int = 14) -> px.Canvas:
    """Soucoupe rouge : disque ombré, dôme de verre, feux."""
    c = px.Canvas(width, height)
    c.sphere(7.5, 5.5, 3.6, 3.6, GLASS, bias=0.05)
    for y in range(height):
        for x in range(width):
            dx, dy = (x + 0.5 - 8) / 7.8, (y + 0.5 - 9) / 3.6
            d = dx * dx + dy * dy
            if d > 1:
                continue
            level = px.lit(dx * 0.4, dy, math.sqrt(1 - d), 0.25)
            c.ramp_pixel(x, y, RED, level)
    for x in (3, 8, 13):
        c.set(x, 9, (255, 236, 140))
    c.outline(0.7)
    return c


def fighter(width: int = 16, height: int = 12) -> px.Canvas:
    """Chasseur vert en flèche, tourné vers la gauche, réacteur à l'arrière."""
    c = px.Canvas(width, height)
    cy = height / 2
    for x in range(width - 2):
        half = (x + 1) / (width - 2) * (height / 2 - 0.5)
        for y in range(math.floor(cy - half), math.ceil(cy + half)):
            n = (y + 0.5 - cy) / max(half, 0.5)
            level = 0.85 - (n + 1) * 0.3
            if abs(n) < 0.25:
                level += 0.1
            c.ramp_pixel(x, y, GREEN, level)
    for x in range(5, 9):
        c.ramp_pixel(x, round(cy - 1), GLASS, 0.8)
    for y in range(round(cy - 1.5), round(cy + 1.5)):
        c.set(width - 2, y, FLAME[2])
        c.set(width - 1, y, FLAME[1])
    c.outline(0.7)
    return c


def turret(width: int = 16, height: int = 16) -> px.Canvas:
    """Tourelle : dôme d'acier posé au sol, canon vers le haut, œil rouge."""
    c = px.Canvas(width, height)
    for y in range(0, 7):
        c.ramp_pixel(7, y, STEEL, 0.85)
        c.ramp_pixel(8, y, STEEL, 0.45)
    c.rect(6, 0, 10, 2, STEEL[1])
    for y in range(6, height):
        for x in range(width):
            dx, dy = (x + 0.5 - 8) / 7.6, (y + 0.5 - 15.5) / 9.5
            d = dx * dx + dy * dy
            if d > 1:
                continue
            c.ramp_pixel(x, y, STEEL, px.lit(dx, dy, math.sqrt(1 - d), 0.25))
    c.sphere(8, 11, 1.7, 1.5, RED, bias=0.3)
    c.outline(0.7)
    return c


def boss(width: int = 48, height: int = 48) -> px.Canvas:
    """Croiseur violet tourné vers la gauche : coque en plaques, canons, cœur incandescent."""
    c = px.Canvas(width, height)
    cy = height / 2
    for x in range(width):                                     # ailerons, à l'arrière
        if x > width * 0.62:
            t = (x - width * 0.62) / (width * 0.38)
            for y in list(range(1, round(cy - 6))) + list(range(round(cy + 6), height - 1)):
                edge = abs(y + 0.5 - cy) / cy
                if edge < 0.35 + t * 0.65:
                    c.ramp_pixel(x, y, PURPLE, 0.55 if y < cy else 0.2)
    for x in range(width):
        t = x / (width - 1)
        half = (0.18 + 0.82 * min(1.0, t * 1.8)) * (height / 2 - 9) if x < width - 3 else 0
        for y in range(math.floor(cy - half), math.ceil(cy + half)):
            n = (y + 0.5 - cy) / max(half, 0.5)
            level = px.lit(-0.2, n, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            if (x % 10 == 0) or (abs(n) > 0.5 and abs(n) < 0.56):
                level -= 0.25                                   # joints des plaques
            c.ramp_pixel(x, y, PURPLE, level)
    for y0 in (cy - 15, cy + 12):                               # canons
        for x in range(0, 12):
            for y in range(round(y0), round(y0 + 3)):
                c.ramp_pixel(x + 2, y, STEEL, 0.8 if y == round(y0) else 0.35)
    for x in range(30, 44, 4):                                  # hublots
        for y in (round(cy - 10), round(cy + 9)):
            c.set(x, y, GLASS[3])
    for y in range(height):                                     # cœur
        for x in range(width):
            d = math.hypot(x + 0.5 - width / 2, y + 0.5 - cy) / 6.5
            if d < 1:
                c.set(x, y, CORE[px.dither(1 - d, x, y, len(CORE), band=0.2)])
    c.outline(0.72)
    return c


def power() -> px.Canvas:
    """Amélioration : orbe bleu frappé d'un « P »."""
    c = px.Canvas(12, 12)
    c.sphere(6, 6, 5.6, 5.6, px.ramp("#3a8aff", 6), bias=0.1)
    for x, y in ((4, 3), (4, 4), (4, 5), (4, 6), (4, 7), (4, 8), (5, 3), (6, 3), (7, 4),
                 (7, 5), (5, 6), (6, 6)):
        c.set(x, y, (255, 255, 255))
    c.set(3, 2, (220, 240, 255))
    c.outline(0.6)
    return c


# ── Espace ───────────────────────────────────────────────────────────────────

def far_space(width: int = 320, height: int = 180) -> px.Canvas:
    """Fond lointain : dégradé de nuit, nébuleuses violettes et turquoise
    (raccordées à droite et à gauche), étoiles pâles."""
    c = px.Canvas(width, height)
    base = [px.hex_rgb(h) for h in ("#06061a", "#0a0a26", "#120e34", "#1c1242")]
    violet, teal = px.hex_rgb("#6a2a8a"), px.hex_rgb("#1a6a8a")
    period = 8
    for y in range(height):
        for x in range(width):
            col = base[px.dither(y / (height - 1), x, y, len(base), band=0.3)]
            u, v = x / width * period, y / height * period * height / width
            n1 = px.fbm(u, v, 4, seed=3, period=period)
            n2 = px.fbm(u + 3.7, v, 4, seed=9, period=period)
            a1 = max(0.0, n1 - 0.55) * 1.6
            a2 = max(0.0, n2 - 0.6) * 1.4
            a1 = round(a1 * 4) / 4                              # paliers : pixel art
            a2 = round(a2 * 4) / 4
            col = px.mix(col, violet, min(0.3, a1))
            col = px.mix(col, teal, min(0.25, a2))
            c.set(x, y, col)
    for k in range(160):
        x, y = int(px.hash01(k, 1, 5) * width), int(px.hash01(k, 2, 5) * height)
        b = px.hash01(k, 3, 5)
        c.set(x, y, (120, 130, 180) if b < 0.7 else (190, 200, 240))
    return c


def near_stars(width: int = 320, height: int = 180) -> px.Canvas:
    """Étoiles proches (transparent autour) : blanches, dorées, bleutées ;
    les plus vives scintillent en croix."""
    c = px.Canvas(width, height)
    for k in range(70):
        x, y = int(px.hash01(k, 1, 8) * width), int(px.hash01(k, 2, 8) * height)
        b = px.hash01(k, 3, 8)
        tint = ((255, 255, 255), (255, 228, 170), (180, 210, 255))[k % 3]
        c.set(x, y, tint)
        if b > 0.8:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                c.set((x + dx) % width, y + dy, (*tint, 150))
        if b > 0.95:
            for dx, dy in ((2, 0), (-2, 0), (0, 2), (0, -2)):
                c.set((x + dx) % width, y + dy, (*tint, 70))
    return c
