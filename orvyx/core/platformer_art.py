"""Images du modèle Platformer, en pixel art dessiné par le code.

Style commun aux modèles (:mod:`orvyx.core.pixelart`) : dégradés à teinte
décalée, lumière en haut à gauche, contours sombres colorés. Un monde de
plein jour, gai : herbe vive, terre chaude, ciel profond.

Les tuiles se raccordent à leurs voisines (bruit périodique de 16 pixels) ;
le ciel et les collines se raccordent à droite et à gauche (ils défilent).
"""

from __future__ import annotations

import math

from orvyx.core import pixelart as px

TILE = 16

GRASS = px.ramp("#5fbf3f", 6)
SOIL = px.ramp("#a8693a", 6, dark=0.9)
PEBBLE = px.ramp("#b4a896", 4)
BRICK = px.ramp("#d0784c", 5)
MORTAR = px.ramp("#6e5a5a", 3)
WOOD = px.ramp("#c48a4a", 5)
METAL = px.ramp("#a8b2c8", 5)
GOLD = px.ramp("#f2b836", 6)
FLAG_RED = px.ramp("#e84848", 5)
SLIME = px.ramp("#7ad44a", 6)
HEART = px.ramp("#ec4466", 5)
STONE = px.ramp("#a29a8e", 5)


# ── Tuiles ───────────────────────────────────────────────────────────────────

def _grass_edge(x: int) -> int:
    """Hauteur (pixels) du tapis d'herbe à la colonne ``x`` : festonnée, périodique."""
    return 4 + round(px.noise(x / 4, 0.5, 31, period=4) * 2.4) + (1 if x % 5 == 2 else 0)


def _soil(c: px.Canvas, ox: int, top: int = 0) -> None:
    """Terre : grumeleuse, plus sombre en profondeur, cailloux et racines."""
    for y in range(top, TILE):
        for x in range(TILE):
            n = px.fbm(x / 4, y / 4, 3, seed=5, period=4)
            level = 0.42 + (n - 0.5) * 0.55
            c.ramp_pixel(ox + x, y, SOIL, level)
    for sx, sy, r in ((3.5, 11.5, 1.3), (12.5, 5.5, 0.9)):
        if sy - r >= top:
            c.sphere(ox + sx, sy, r + 0.4, r, PEBBLE[:3], bias=-0.1)


def _grass_tile(c: px.Canvas, ox: int) -> None:
    _soil(c, ox)
    for x in range(TILE):
        edge = _grass_edge(x)
        for y in range(edge):
            level = 0.95 - y / edge * 0.55
            if y == 0:
                level = 1.0 if px.hash01(x, 0, 3) > 0.35 else 0.82
            c.ramp_pixel(ox + x, y, GRASS, level)
        c.set(ox + x, edge, GRASS[0])                       # bord ombré
        c.set(ox + x, edge + 1, SOIL[0])                    # ombre portée sur la terre
    for x in (2, 9, 13):                                    # fleurettes
        c.set(ox + x, 1, (255, 246, 210) if x != 9 else (255, 214, 80))


def _brick_tile(c: px.Canvas, ox: int) -> None:
    """Deux rangées de briques biseautées, joints creux."""
    for row in range(2):
        y0 = row * 8
        shift = 0 if row == 0 else 8
        for b in range(-1, 2):
            x0 = b * 16 + shift
            for y in range(y0, y0 + 8):
                for x in range(max(0, x0), min(TILE, x0 + 16)):
                    lx, ly = x - x0, y - y0
                    if ly == 7 or lx == 15:
                        c.set(ox + x, y, MORTAR[1])
                        continue
                    level = 0.55 + (px.fbm(x / 3, y / 3, 2, seed=row * 7 + b, period=None)
                                    - 0.5) * 0.3
                    if ly == 0 or lx == 0:
                        level = 0.95
                    elif ly == 6 or lx == 14:
                        level = 0.2
                    c.ramp_pixel(ox + x, y, BRICK, level)


def _plank_tile(c: px.Canvas, ox: int) -> None:
    """Planche traversable : bois veiné, clous, ombre dessous."""
    for y in range(6):
        for x in range(TILE):
            level = {0: 0.95, 4: 0.25}.get(y, 0.55 + (px.noise(x / 6, y * 1.7, 9) - 0.5) * 0.4)
            if y == 5:
                c.set(ox + x, y, WOOD[0])
                continue
            c.ramp_pixel(ox + x, y, WOOD, level)
        c.set(ox + 15, 1, WOOD[1])
    for x in (2, 13):
        c.set(ox + x, 2, METAL[3])
        c.set(ox + x, 3, METAL[1])
    for x in range(TILE):
        c.set(ox + x, 6, (40, 30, 30, 70))


def _spikes_tile(c: px.Canvas, ox: int) -> None:
    """Deux pics d'acier sur une semelle."""
    for k in range(2):
        cx = k * 8 + 3.5
        for y in range(5, 14):
            half = (y - 5) / 9 * 3.6
            for x in range(math.floor(cx - half), math.ceil(cx + half) + 1):
                if abs(x + 0.5 - (cx + 0.5)) <= half + 0.2:
                    level = 0.9 if x <= cx else 0.3
                    c.set(ox + x, y, METAL[px.dither(level, x, y, len(METAL), band=0)])
        c.set(ox + round(cx), 5, METAL[4])
    for y in (14, 15):
        for x in range(TILE):
            c.set(ox + x, y, METAL[2] if y == 14 else METAL[0])


def _flag_tile(c: px.Canvas, ox: int) -> None:
    """Drapeau de reprise : mât, boule dorée, fanion qui ondule."""
    for y in range(2, TILE):
        c.set(ox + 3, y, METAL[4])
        c.set(ox + 4, y, METAL[2])
    c.sphere(ox + 4, 1.5, 1.8, 1.6, GOLD)
    for x in range(5, 15):
        wave = math.sin((x - 5) / 9 * math.pi * 1.4) * 1.2
        top, bottom = 3 + wave, 10 + wave - (x - 5) * 0.25
        for y in range(round(top), round(bottom)):
            level = 0.75 - (y - top) / (bottom - top) * 0.35 + math.cos((x - 5) / 9 * 4.4) * 0.15
            c.ramp_pixel(ox + x, y, FLAG_RED, level)
    c.set(ox + 3, 15, METAL[0])
    c.set(ox + 4, 15, METAL[0])


def _door(c: px.Canvas, ox: int) -> None:
    """Porte de sortie 16 × 32, posée sur deux tuiles : arche de pierre, battant de bois."""
    door = px.Canvas(16, 32)
    for y in range(32):
        for x in range(16):
            dx = (x + 0.5 - 8) / 8
            arch_y = 8 - math.sqrt(max(0.0, 1 - dx * dx)) * 8
            if y < arch_y:
                continue
            inner = abs(x + 0.5 - 8) < 5.5 and y >= arch_y + 2.5
            if not inner:                                   # encadrement de pierre
                block = (y // 4 + (1 if x > 7 else 0)) % 2
                level = 0.7 if x < 8 else 0.4
                if y % 4 == 0:
                    level += 0.15
                door.ramp_pixel(x, y, STONE, level - block * 0.08)
            else:
                plank = (x - 3) // 3
                level = 0.55 - (0.15 if (x - 3) % 3 == 2 else 0) - plank * 0.03
                door.ramp_pixel(x, y, WOOD, level)
    for y in (13, 24):                                      # pentures de fer
        for x in range(3, 13):
            door.set(x, y, METAL[1])
    door.sphere(11, 19, 1.2, 1.2, GOLD)
    for x in range(16):
        door.set(x, 31, STONE[0])
    c.paste(_slice(door, 16, 32), ox, 0)
    c.paste(_slice(door, 0, 16), ox + TILE, 0)


def _slice(c: px.Canvas, y0: int, y1: int) -> px.Canvas:
    out = px.Canvas(c.w, y1 - y0)
    out.image.paste(c.image.crop((0, y0, c.w, y1)))
    out._px = out.image.load()
    return out


def tileset(columns: int = 8) -> px.Canvas:
    """Les tuiles, dans l'ordre du modèle : herbe, terre, briques, planche,
    pics, drapeau, bas et haut de la porte."""
    c = px.Canvas(TILE * columns, TILE)
    _grass_tile(c, 0)
    _soil(c, TILE)
    _brick_tile(c, TILE * 2)
    _plank_tile(c, TILE * 3)
    _spikes_tile(c, TILE * 4)
    _flag_tile(c, TILE * 5)
    _door(c, TILE * 6)
    return c


# ── Héros ────────────────────────────────────────────────────────────────────

HERO = {"skin": px.ramp("#f2c08e", 5), "hair": px.ramp("#6a3a22", 5),
        "hood": px.ramp("#2f9ec4", 5), "scarf": px.ramp("#f28a2c", 5),
        "pants": px.ramp("#3c4274", 5), "shoes": px.ramp("#ece6dc", 4)}


def _limb(c: px.Canvas, x0: float, y0: float, x1: float, y1: float, colors, level: float,
          width: int = 2) -> None:
    """Un membre de ``width`` pixels, de l'articulation ``(x0, y0)`` à ``(x1, y1)``."""
    n = max(1, round(max(abs(x1 - x0), abs(y1 - y0))))
    for k in range(n + 1):
        x = round(x0 + (x1 - x0) * k / n)
        y = round(y0 + (y1 - y0) * k / n)
        for w in range(width):
            c.ramp_pixel(x + w, y, colors, level - w * 0.25)


def hero_frame(frame: int) -> px.Canvas:
    """Héros tourné vers la droite (16 × 24) : 0 repos, 1 et 2 marche, 3 saut, 4 chute."""
    r = HERO
    c = px.Canvas(16, 24)
    bob = 1 if frame in (1, 2) else 0
    # jambes : (hanche → pied) du fond, puis de devant
    legs = {0: ((6, 9), (9, 9)), 1: ((4, 8), (11, 8)), 2: ((10, 9), (5, 8)),
            3: ((5, 7), (10, 5)), 4: ((4, 9), (11, 8))}[frame]
    hip = 17 + bob
    for k, (foot_x, length) in enumerate(legs):
        level = 0.3 if k == 0 else 0.6
        fy = min(23, hip + length - (3 if frame == 3 and k == 1 else 0))
        _limb(c, 7 + k, hip, foot_x, fy - 2, r["pants"], level)
        c.ramp_pixel(foot_x, fy - 1, r["shoes"], level + 0.2)
        c.ramp_pixel(foot_x + 1, fy - 1, r["shoes"], level + 0.1)
        c.ramp_pixel(foot_x + 2, fy - 1, r["shoes"], level)
        c.set(foot_x, fy, (196, 70, 58))
        c.set(foot_x + 1, fy, (196, 70, 58))
        c.set(foot_x + 2, fy, (150, 50, 46))
    # bras du fond
    arm_up = frame in (3, 4)
    back_arm = {1: (11, 15), 2: (4, 16)}.get(frame, (5, 16) if not arm_up else (3, 7))
    _limb(c, 6, 12 + bob, back_arm[0], back_arm[1] + bob, r["hood"], 0.2, 1)
    # corps (sweat à capuche), écharpe qui flotte derrière
    for y in range(11 + bob, 18 + bob):
        for x in range(4, 12):
            n = (x + 0.5 - 8) / 4
            if abs(n) > 1 - (0.25 if y == 17 + bob else 0):
                continue
            level = px.lit(n, 0.2, math.sqrt(max(0.0, 1 - n * n)), 0.25)
            c.ramp_pixel(x, y, r["hood"], level)
    c.set(8, 16 + bob, r["hood"][1])                        # poche
    c.set(9, 16 + bob, r["hood"][1])
    flutter = {0: 0, 1: 1, 2: -1, 3: 2, 4: -2}[frame]
    for x in range(5, 12):
        c.ramp_pixel(x, 11 + bob, r["scarf"], 0.8)
    for k in range(4):
        c.ramp_pixel(4 - k, 11 + bob + k // 2 + (flutter if k > 1 else 0) * (k - 1) // 2,
                     r["scarf"], 0.55 - k * 0.08)
    # tête
    hx, hy = 8.5, 6.5 + bob
    c.sphere(hx, hy, 4.8, 4.6, r["skin"], bias=0.05)
    for y in range(round(hy - 6), round(hy + 3)):
        for x in range(round(hx - 6), round(hx + 6)):
            dx, dy = (x + 0.5 - hx) / 5.2, (y + 0.5 - hy) / 5.0
            if dx * dx + dy * dy > 1:
                continue
            fringe = dy < -0.25 + (0.15 if (x % 3 == 0 and dx > 0) else 0)
            back = dx < -0.25 and dy < 0.5
            if fringe or back:
                level = px.lit(dx, dy, math.sqrt(max(0.0, 1 - dx * dx - dy * dy)), 0.3)
                c.ramp_pixel(x, y, r["hair"], level)
    c.ramp_pixel(round(hx - 1), round(hy - 5.2), r["hair"], 0.7)   # mèche rebelle
    c.ramp_pixel(round(hx - 2), round(hy - 6.0), r["hair"], 0.6)
    eye_x, eye_y = 10, round(hy)
    c.set(eye_x, eye_y, (28, 24, 40))
    c.set(eye_x, eye_y - 1, (28, 24, 40) if frame != 4 else r["skin"][3])
    c.set(eye_x + 2, eye_y + 1, (236, 130, 120))           # joue
    # bras de devant
    front = {1: (4, 15), 2: (11, 15)}.get(frame, (9, 16) if not arm_up else (12, 6))
    _limb(c, 9, 12 + bob, front[0], front[1] + bob, r["hood"], 0.7, 2)
    c.ramp_pixel(front[0], front[1] + bob + 1, r["skin"], 0.7)
    c.ramp_pixel(front[0] + 1, front[1] + bob + 1, r["skin"], 0.5)
    c.outline(0.72)
    return c


def hero_sheet() -> px.Canvas:
    """Planche du héros : 5 images (repos, marche ×2, saut, chute), vers la
    droite puis vers la gauche."""
    right = [hero_frame(f) for f in range(5)]
    return px.sheet([right, [f.mirrored() for f in right]])


# ── Limace, objets ───────────────────────────────────────────────────────────

def slime_frame(frame: int) -> px.Canvas:
    """Limace (16 × 12) tournée vers la droite : 0 aplatie, 1 étirée."""
    c = px.Canvas(16, 12)
    rx, ry, cy = (7.4, 6.4, 11.5) if frame == 0 else (6.4, 8.2, 11.5)
    for y in range(12):
        for x in range(16):
            dx, dy = (x + 0.5 - 7.8) / rx, (y + 0.5 - cy) / ry
            d = dx * dx + dy * dy
            if d > 1 or y > 10:
                continue
            nz = math.sqrt(max(0.0, 1 - d))
            level = px.lit(dx, dy, nz, 0.3)
            if y == 10:
                level -= 0.25                               # ventre à l'ombre
            c.ramp_pixel(x, y, SLIME, level)
    top = round(cy - ry) + 1
    c.set(5, top + 1, (240, 255, 230))                      # reflets
    c.set(4, top + 2, (240, 255, 230))
    c.set(6, top + 1, SLIME[5])
    for ex in (9, 12):                                       # yeux, vers l'avant
        ey = round(cy - ry * 0.62)
        c.set(ex, ey, (255, 255, 255))
        c.set(ex, ey + 1, (255, 255, 255))
        c.set(ex + 1, ey, (30, 40, 30))
        c.set(ex + 1, ey + 1, (30, 40, 30))
    c.outline(0.75)
    return c


def slime_sheet() -> px.Canvas:
    """Planche de la limace : 2 images, vers la droite puis vers la gauche."""
    right = [slime_frame(f) for f in range(2)]
    return px.sheet([right, [f.mirrored() for f in right]])


def coin() -> px.Canvas:
    """Pièce d'or bombée, frappée d'une étoile."""
    c = px.Canvas(12, 12)
    c.sphere(6, 6, 5.6, 5.6, GOLD, bias=0.05)
    for y in range(12):
        for x in range(12):
            d = math.hypot(x + 0.5 - 6, y + 0.5 - 6)
            if 3.6 < d < 4.4 and c.opaque(x, y):
                c.set(x, y, GOLD[2] if x + y > 11 else GOLD[5])
    for x, y in ((5, 4), (6, 4), (5, 5), (6, 5), (4, 5), (7, 5), (5, 6), (6, 6), (4, 7), (7, 7)):
        c.set(x, y, GOLD[5] if x < 6 else GOLD[3])
    c.set(3, 3, (255, 255, 240))
    c.outline(0.7)
    return c


def heart() -> px.Canvas:
    """Cœur rebondi, avec son reflet."""
    c = px.Canvas(12, 12)
    for y in range(12):
        for x in range(12):
            u, v = (x + 0.5 - 6) / 5.2, (5.2 - y) / 5.2
            if (u * u + v * v - 1) ** 3 - u * u * v ** 3 > 0:
                continue
            nx = u * 0.8
            ny = -v * 0.6
            level = px.lit(nx, ny, math.sqrt(max(0.1, 1 - nx * nx - ny * ny)), 0.3)
            c.ramp_pixel(x, y, HEART, level)
    c.set(3, 3, (255, 236, 240))
    c.set(3, 4, (255, 200, 210))
    c.outline(0.7)
    return c


def platform(width: int = 48, height: int = 8) -> px.Canvas:
    """Nacelle mobile : planches cerclées de métal, rivets."""
    c = px.Canvas(width, height)
    for y in range(height):
        for x in range(width):
            if y in (0, height - 1) or x in (0, width - 1):
                level = 0.85 if y == 0 else 0.15
                c.ramp_pixel(x, y, METAL, level)
            else:
                level = 0.6 - y * 0.06 - (0.2 if x % 12 == 0 else 0)
                c.ramp_pixel(x, y, WOOD, level + (px.noise(x / 5, y, 4) - 0.5) * 0.25)
    for x in range(6, width, 12):
        c.set(x, 2, METAL[4])
        c.set(x, 3, METAL[1])
    return c


# ── Ciel et collines (calques de parallaxe) ──────────────────────────────────

SKY = [px.hex_rgb(h) for h in ("#3a78d8", "#4a8ae0", "#5c9ee6", "#74b2ec", "#92c6f0",
                               "#b2daf4", "#d2ecf6")]
CLOUD = [px.hex_rgb(h) for h in ("#90a8d4", "#b6cae6", "#dbe6f4", "#f4f8fc", "#ffffff")]


def _cloud(c: px.Canvas, cx: float, cy: float, size: float, seed: int) -> None:
    """Un nuage en boules, à fond plat, éclairé d'en haut ; recopié de part et
    d'autre pour se raccorder."""
    puffs = [(0, 0, 1.0)]
    for k in range(5):
        a = px.hash01(k, seed, 1)
        puffs.append(((a - 0.5) * 2.6, -px.hash01(k, seed, 2) * 0.7, 0.55 + 0.4 * px.hash01(k, seed, 3)))
    for wrap in (-c.w, 0, c.w):
        for dx, dy, s in sorted(puffs, key=lambda p: p[1]):
            rx = size * s
            for y in range(math.floor(cy + dy * size - rx * 0.8), math.ceil(cy + size * 0.35)):
                for x in range(math.floor(cx + wrap + dx * size - rx), math.ceil(cx + wrap + dx * size + rx)):
                    ex = (x + 0.5 - cx - wrap - dx * size) / rx
                    ey = (y + 0.5 - cy - dy * size) / (rx * 0.8)
                    d = ex * ex + ey * ey
                    if d > 1 or y > cy + size * 0.35 or not 0 <= x < c.w:
                        continue
                    level = px.lit(ex * 0.6, ey, math.sqrt(1 - d), 0.35) + 0.15
                    level -= max(0.0, (y - cy) / (size * 0.35)) * 0.35   # dessous à l'ombre
                    c.set(x, y, CLOUD[px.dither(level, x, y, len(CLOUD), band=0.25)])


def sky(width: int = 480, height: int = 270) -> px.Canvas:
    """Ciel de plein jour : dégradé tramé, nuages joufflus (raccordés)."""
    c = px.Canvas(width, height)
    for y in range(height):
        for x in range(width):
            c.set(x, y, SKY[px.dither((y / (height - 1)) ** 0.9, x, y, len(SKY), band=0.3)])
    kx, ky = width / 480, height / 270
    for k, (cx, cy, size) in enumerate(((60, 50, 22), (210, 30, 15), (340, 86, 26),
                                        (440, 150, 13), (140, 140, 16))):
        _cloud(c, cx * kx, cy * ky, size * min(kx, ky), k)
    return c


def hills(width: int = 640, height: int = 180) -> px.Canvas:
    """Collines (transparentes au-dessus) : une ligne lointaine bleutée, puis
    des collines vertes semées d'arbres ronds ; raccordées à droite et à gauche."""
    c = px.Canvas(width, height)
    far = px.ramp("#7cb4a8", 5)
    near = px.ramp("#5aac44", 6)
    tree = px.ramp("#3f9a3a", 6)
    trunk = px.ramp("#6a4a34", 3)
    k = height / 180

    def ridge(base, amp, seed, colors, haze, waves):
        seed_i = int(seed * 10)
        tops = []
        for x in range(width):
            a = 2 * math.pi * x / width
            top = base - amp * (0.55 * math.sin(a * waves + seed)
                                + 0.3 * math.sin(a * waves * 2.5 + seed * 2)
                                + 0.15 * math.sin(a * waves * 5.5 + seed))
            tops.append(top)
            for y in range(max(0, int(top)), height):
                depth = y - top
                level = haze - y / height * 0.35 - min(depth, 40) * 0.003
                level += (px.fbm(x / 20, y / 12, 2, seed=seed_i) - 0.5) * 0.3
                if depth < 2:
                    level += 0.2                                # crête éclairée
                c.set(x, y, colors[px.dither(level, x, y, len(colors), band=0.12)])
        return tops

    ridge(62 * k, 26 * k, 1.3, far, 0.8, 3)
    tops = ridge(108 * k, 20 * k, 4.1, near, 0.85, 4)
    for n in range(int(34 * width / 640)):                   # bosquets sur les crêtes
        x = int(px.hash01(n, 7, 5) * width)
        size = (6 + px.hash01(n, 8, 5) * 7) * k
        ground = tops[x] + 4
        for wrap in (-width, 0, width):
            c.rect(x + wrap, ground - size * 0.4, x + wrap + 2, ground + 3, trunk[0])
            c.sphere(x + wrap + 1, ground - size, size * 0.8, size, tree, bias=0.05)
    return c
