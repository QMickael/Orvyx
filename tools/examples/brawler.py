"""Écrit la démo beat'em up d'Orvyx dans ``orvyx/examples/brawler``.

Outil de développement (non livré dans le paquet) : une rue en tuiles, des
combattants dessinés pixel par pixel, trois arènes et leurs vagues, un boss
à états (Cerveau), un HUD (vie, score, « GO → », vie du boss), un menu titre
et un écran de victoire. Tout passe par les composants du moteur (Attack,
Health, Brain, Wave), sans script. Relancer après une modification :

.. code-block:: bash

    .venv/bin/python tools/examples/brawler.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import pixel_people as people  # noqa: E402
from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "brawler"
WIDTH, HEIGHT = 960, 540
ZOOM = 2.0
TILE = 16
COLUMNS, ROWS = 150, 17                       # 2400 × 272 pixels
STREET_TOP = 10 * TILE                        # haut de la bande où l'on marche
TILESET = "assets/tilemaps/rue.png"
SKYLINE = "assets/backgrounds/toits.png"
HERO = "assets/sprites/heros.png"
THUG = "assets/sprites/voyou.png"
QUICK = "assets/sprites/rapide.png"
BOSS = "assets/sprites/boss.png"
APPLE = "assets/sprites/pomme.png"
LAMP = "assets/sprites/lampadaire.png"

#: Tuiles : façade, fenêtre, bord du toit, porte, trottoir, bordure, route, ligne ;
#: puis fenêtre éteinte, vitrine, store, enseignes au néon, plaque d'égout,
#: bouche d'égout, gouttière.
(BRICK, WINDOW, ROOF, DOOR, SIDEWALK, CURB, ROAD, LINE, WINDOW_DARK, SHOP, AWNING_TILE,
 SIGN_PINK, SIGN_CYAN, MANHOLE, DRAIN, PIPE) = range(16)

#: Combattants : cellule (largeur, hauteur) et colonnes de leur planche.
FIGHTER_CELL = (24, 32)
BOSS_CELL = (30, 40)
FRAMES = 8                                    # repos, marche ×2, coup ×2, pied, garde, sonné
CLIPS = {"idle": "0", "walk": "1,0,2,0", "attack": "3", "attack2": "4", "attack3": "5",
         "guard": "6", "hurt": "7"}

#: La rue la nuit : lampadaires, vitrines, néons et fenêtres éclairent.
NIGHT = {"ambient": "#4c4a72", "glow": 0.5, "vignette": 0.45, "saturation": 1.18,
         "contrast": 1.08, "brightness": 1.05, "tint": "#f2ecff"}
LAMP_LIGHT = {"color": "#ffd08a", "radius": 84.0, "intensity": 0.75, "flicker": 0.05}
POOL_LIGHT = {"color": "#ffd8a0", "radius": 72.0, "intensity": 0.45}
SHOP_LIGHT = {"color": "#ffb45a", "radius": 56.0, "intensity": 0.8}
NEON_LIGHT = {"radius": 56.0, "intensity": 1.1, "flicker": 0.1}
WINDOW_LIGHT = {"color": "#ffc070", "radius": 22.0, "intensity": 0.7}

#: Arènes : (nom, x, largeur) en pixels ; elles font la largeur de la vue.
VIEW_W = round(WIDTH / ZOOM)
ARENAS = (("Carrefour", 560, VIEW_W), ("Marché", 1200, VIEW_W), ("Impasse", 1920, VIEW_W))


# ── Images ───────────────────────────────────────────────────────────────────

BRICKS = px.ramp("#8c4e4c", 6, light=0.4)
MORTAR = px.ramp("#4a3a44", 3)
CORNICE = px.ramp("#8c8aa0", 5)
GLASS_LIT = [px.hex_rgb(h) for h in ("#c87a3a", "#f0a84a", "#ffd27a", "#fff0c0")]
GLASS_DARK = px.ramp("#2a3450", 4)
FRAME = px.ramp("#5a4a44", 4)
PAVING = px.ramp("#8e8a92", 6)
ASPHALT = px.ramp("#4a4a58", 5)
PAINT = px.ramp("#e8d27a", 4)
WOOD = px.ramp("#7a4a34", 5)
AWNING = (px.ramp("#c83a4a", 4), px.ramp("#ecdcc8", 4))
IRON = px.ramp("#4a4c5a", 5)
NEON = {"pink": ((255, 80, 170), (255, 200, 236)), "cyan": ((70, 230, 255), (210, 250, 255))}


def _brick(c: px.Canvas, ox: int, oy: int) -> None:
    """Briques de 8 × 4 décalées, chacune son ton, arête éclairée, joints creux."""
    for y in range(TILE):
        for x in range(TILE):
            row = y // 4
            shift = 4 if row % 2 else 0
            if y % 4 == 3 or (x + shift) % 8 == 7:
                c.set(ox + x, oy + y, MORTAR[1])
                continue
            tone = (px.hash01((x + shift) // 8 % 2, row % 4, 5) - 0.5) * 0.3
            level = 0.48 + tone + (px.noise(x / 2, y / 2, 3, period=8) - 0.5) * 0.15
            if y % 4 == 0:
                level += 0.15
            c.ramp_pixel(ox + x, oy + y, BRICKS, level)


def _window(c: px.Canvas, ox: int, oy: int, lit: bool) -> None:
    _brick(c, ox, oy)
    for y in range(2, 14):
        for x in range(3, 13):
            if x in (3, 12) or y == 2:
                c.ramp_pixel(ox + x, oy + y, FRAME, 0.6 if x == 3 or y == 2 else 0.3)
            elif x in (7, 8) or y == 7:
                c.ramp_pixel(ox + x, oy + y, FRAME, 0.4)
            elif lit:
                level = 0.85 - (y - 3) * 0.05 + (0.2 if x + y < 9 else 0)
                c.set(ox + x, oy + y, GLASS_LIT[px.dither(level, x, y, len(GLASS_LIT), band=0.2)])
            else:
                level = 0.35 + (0.4 if x - y == 1 or x - y == 6 else 0)
                c.ramp_pixel(ox + x, oy + y, GLASS_DARK, level)
    if lit:                                                     # rideaux
        for y in range(3, 12):
            c.ramp_pixel(ox + 4, oy + y, AWNING[0], 0.6)
            c.ramp_pixel(ox + 11, oy + y, AWNING[0], 0.4)
    for x in range(2, 14):                                      # appui
        c.ramp_pixel(ox + x, oy + 14, CORNICE, 0.8)
        c.ramp_pixel(ox + x, oy + 15, CORNICE, 0.2)


def _roof(c: px.Canvas, ox: int, oy: int) -> None:
    """Corniche : ciel nocturne au-dessus, rebord de pierre, denticules, briques."""
    _brick(c, ox, oy)
    for y in range(0, 7):
        for x in range(TILE):
            if y < 2:
                level = 0.9 if y == 0 else 0.55
            elif y < 4:
                level = 0.35
            else:
                level = 0.7 if x % 4 < 2 else 0.25                 # denticules
            c.ramp_pixel(ox + x, oy + y, CORNICE, level)
    for x in range(TILE):
        c.set(ox + x, oy + 7, (20, 16, 28, 150))


def _door(c: px.Canvas, ox: int, oy: int) -> None:
    _brick(c, ox, oy)
    for y in range(TILE):
        for x in range(2, 14):
            if x in (2, 13) or y == 0:
                c.ramp_pixel(ox + x, oy + y, CORNICE, 0.6 if x == 2 or y == 0 else 0.3)
                continue
            level = 0.5 - (0.2 if x % 4 == 1 else 0) - y * 0.01
            if y in (4, 11) and 4 <= x <= 11:
                level -= 0.2                                    # panneaux
            c.ramp_pixel(ox + x, oy + y, WOOD, level)
    c.set(ox + 11, oy + 9, (240, 200, 90))
    c.set(ox + 11, oy + 10, (160, 120, 50))


def _sidewalk(c: px.Canvas, ox: int, oy: int, crack: bool = False) -> None:
    """Dalles de trottoir, biseautées ; usure et taches."""
    for y in range(TILE):
        for x in range(TILE):
            if x == 15 or y == 15:
                c.ramp_pixel(ox + x, oy + y, PAVING, 0.1)
                continue
            level = 0.5 + (px.fbm(x / 3, y / 3, 2, seed=14, period=None) - 0.5) * 0.25
            if x == 0 or y == 0:
                level += 0.2
            c.ramp_pixel(ox + x, oy + y, PAVING, level)
    if crack:
        for x, y in ((3, 4), (4, 5), (5, 5), (6, 6), (6, 7), (7, 8), (9, 8), (10, 9)):
            c.set(ox + x, oy + y, PAVING[0])


def _curb(c: px.Canvas, ox: int, oy: int, drain: bool = False) -> None:
    for y in range(TILE):
        for x in range(TILE):
            if y < 3:
                c.ramp_pixel(ox + x, oy + y, PAVING, 0.95 if y == 0 else 0.7)
            elif y < 6:
                c.ramp_pixel(ox + x, oy + y, PAVING, 0.25 - (y - 3) * 0.05)
            else:
                c.ramp_pixel(ox + x, oy + y, ASPHALT, 0.25 + (y - 6) * 0.025
                             + (px.hash01(x, y, 2) - 0.5) * 0.2)
    if drain:
        for y in range(3, 6):
            for x in range(3, 13):
                c.set(ox + x, oy + y, (14, 12, 18) if x % 2 else IRON[2])


def _road(c: px.Canvas, ox: int, oy: int, line: bool = False, manhole: bool = False) -> None:
    """Asphalte grenu, à l'éclat de mouillé par endroits."""
    for y in range(TILE):
        for x in range(TILE):
            n = px.hash01(x, y, 6)
            level = 0.42 + (px.fbm(x / 4, y / 4, 2, seed=22, period=4) - 0.5) * 0.25
            if n > 0.93:
                level += 0.25
            elif n < 0.06:
                level -= 0.2
            c.ramp_pixel(ox + x, oy + y, ASPHALT, level)
    if line:
        for y in (7, 8):
            for x in range(0, 10):
                c.ramp_pixel(ox + x, oy + y, PAINT, 0.7 - (y - 7) * 0.3
                             - (0.3 if px.hash01(x, y, 9) > 0.8 else 0))
    if manhole:
        c.ellipse(ox + 8, oy + 8, 6, 3.6, IRON[1])
        c.ellipse(ox + 8, oy + 7.6, 5, 2.8, IRON[2])
        for x in range(4, 13, 2):
            c.set(ox + x, oy + 8, IRON[0])


def _shop(c: px.Canvas, ox: int, oy: int) -> None:
    """Vitrine éclairée : grand carreau chaud, étagères en ombre chinoise."""
    for y in range(TILE):
        for x in range(TILE):
            if y == 15:
                c.ramp_pixel(ox + x, oy + y, WOOD, 0.45)
                continue
            level = 0.75 - y * 0.02 + (0.15 if (x + y) % 11 == 0 else 0)
            c.set(ox + x, oy + y, GLASS_LIT[px.dither(level, x, y, len(GLASS_LIT), band=0.25)])
    for y in (5, 11):                                           # étagères et bocaux
        for x in range(1, 15):
            c.set(ox + x, oy + y, FRAME[0])
            if x % 3 == 1:
                c.set(ox + x, oy + y - 1, FRAME[1])
                c.set(ox + x, oy + y - 2, FRAME[1])


def _awning(c: px.Canvas, ox: int, oy: int) -> None:
    _brick(c, ox, oy)
    for y in range(4, TILE):
        for x in range(TILE):
            stripe = AWNING[(x // 4) % 2]
            level = 0.8 - (y - 4) * 0.04
            if y >= 13:
                level = 0.35 if (x % 4 in (1, 2)) else 0.0       # festons
                if y == 15 and x % 4 not in (1, 2):
                    continue
            c.ramp_pixel(ox + x, oy + y, stripe, level)


def _sign(c: px.Canvas, ox: int, oy: int, color: str) -> None:
    """Enseigne au néon : un tube qui dessine une étoile sur une plaque sombre."""
    _brick(c, ox, oy)
    tube, core = NEON[color]
    for y in range(2, 14):
        for x in range(1, 15):
            c.set(ox + x, oy + y, (26, 22, 34))
    star = [(8, 3), (8, 4), (9, 6), (12, 6), (10, 8), (11, 11), (8, 9), (5, 11), (6, 8),
            (4, 6), (7, 6), (8, 3)]
    for (x0, y0), (x1, y1) in zip(star, star[1:]):
        c.line(ox + x0, oy + y0, ox + x1, oy + y1, tube)
    for (x0, y0), (x1, y1) in zip(star, star[1:]):
        c.set(ox + round((x0 + x1) / 2) - 1, oy + round((y0 + y1) / 2) - 1, core)


def _pipe(c: px.Canvas, ox: int, oy: int) -> None:
    _brick(c, ox, oy)
    for y in range(TILE):
        for x, level in ((7, 0.8), (8, 0.55), (9, 0.3)):
            c.ramp_pixel(ox + x, oy + y, IRON, level + (0.2 if y % 8 == 0 else 0))


def tileset() -> px.Canvas:
    """Seize tuiles (deux rangées de huit), dans l'ordre des constantes."""
    c = px.Canvas(TILE * 8, TILE * 2)

    def at(i: int) -> tuple[int, int]:
        return i % 8 * TILE, i // 8 * TILE

    _brick(c, *at(BRICK))
    _window(c, *at(WINDOW), True)
    _roof(c, *at(ROOF))
    _door(c, *at(DOOR))
    _sidewalk(c, *at(SIDEWALK))
    _curb(c, *at(CURB))
    _road(c, *at(ROAD))
    _road(c, *at(LINE), line=True)
    _window(c, *at(WINDOW_DARK), False)
    _shop(c, *at(SHOP))
    _awning(c, *at(AWNING_TILE))
    _sign(c, *at(SIGN_PINK), "pink")
    _sign(c, *at(SIGN_CYAN), "cyan")
    _road(c, *at(MANHOLE), manhole=True)
    _curb(c, *at(DRAIN), drain=True)
    _pipe(c, *at(PIPE))
    return c


def skyline(width: int = 480, height: int = 32) -> px.Canvas:
    """Toits lointains sous le ciel de nuit : deux rangs d'immeubles, fenêtres
    allumées, une lune ; raccordés à droite et à gauche."""
    c = px.Canvas(width, height)
    sky = [px.hex_rgb(h) for h in ("#141430", "#1c1c44", "#2a2456", "#3e2c62", "#5a3468")]
    for y in range(height):
        for x in range(width):
            c.set(x, y, sky[px.dither(y / (height - 1), x, y, len(sky), band=0.3)])
    for k in range(40):
        c.set(int(px.hash01(k, 1, 3) * width), int(px.hash01(k, 2, 3) * 14), (200, 200, 240))
    c.sphere(380, 8, 5, 5, px.ramp("#f0ecd8", 4), bias=0.2)
    for layer, (base, color, lit) in enumerate(((14, "#2a2a4c", 0.25), (20, "#1a1a30", 0.4))):
        x = 0
        k = 0
        while x < width:
            bw = 14 + int(px.hash01(k, layer, 7) * 20)
            top = base - int(px.hash01(k, layer, 8) * (10 if layer == 0 else 8))
            for y in range(top, height):
                for xx in range(x, min(width, x + bw)):
                    window = (xx - x) % 4 == 2 and (y - top) % 4 == 2 and y < height - 2
                    if window and px.hash01(xx, y, layer) < lit:
                        c.set(xx, y, (250, 200, 110) if layer else (200, 160, 110))
                    else:
                        c.set(xx, y, px.shade(px.hex_rgb(color), 1.0 + (0.15 if xx == x else 0)))
            if px.hash01(k, layer, 9) > 0.6:                    # antenne, château d'eau
                c.rect(x + bw // 2, top - 4, x + bw // 2 + 1, top, px.hex_rgb(color))
            x += bw
            k += 1
    return c


def lamp_post() -> px.Canvas:
    """Lampadaire de 16 × 64 : mât de fonte, crosse, lanterne allumée."""
    c = px.Canvas(16, 64)
    for y in range(12, 62):
        c.ramp_pixel(7, y, IRON, 0.8)
        c.ramp_pixel(8, y, IRON, 0.4)
    for x in range(5, 11):                                     # socle
        for y in range(58, 64):
            c.ramp_pixel(x, y, IRON, 0.7 - (x - 5) * 0.08)
    c.line(8, 12, 12, 9, IRON[3])
    for y in range(2, 10):                                     # lanterne
        half = 2 + (y - 2) * 0.35
        for x in range(round(4 - half), round(4 + half) + 1):
            c.set(x + 4, y, GLASS_LIT[3 if abs(x - 4) < half - 0.6 else 1])
    for x in range(4, 13):
        c.set(x, 1, IRON[2])
        c.set(x, 10, IRON[1])
    c.outline(0.7)
    return c


def apple() -> px.Canvas:
    c = px.Canvas(12, 12)
    c.sphere(6, 7.2, 4.8, 4.4, px.ramp("#d83a44", 6), bias=0.05)
    c.set(6, 3, (60, 40, 24))
    c.set(6, 2, (80, 54, 30))
    for x, y in ((7, 1), (8, 1), (8, 2), (9, 2)):
        c.set(x, y, (90, 180, 70))
    c.set(4, 5, (255, 220, 220))
    c.outline(0.7)
    return c


HERO_STYLE = dict(people.BRAWLER)
THUG_STYLE = {**people.BRAWLER, "skin": "#c89068", "hair": "#141418", "shirt": "#c83838",
              "pants": "#4a4a52", "glove": "#c89068"}
QUICK_STYLE = {**people.BRAWLER, "skin": "#e6be9e", "hair": "#e8c83a", "shirt": "#3aa85a",
               "pants": "#26262e", "glove": "#e6be9e", "style": "spiky"}
BOSS_STYLE = {**people.BRAWLER, "skin": "#b88060", "hair": "#3a2418", "shirt": "#6a3a9a",
              "belt": "#e0b030", "pants": "#3a2450", "glove": "#2a2a2a", "style": "bald",
              "beard": True}


def write_images(root: Path) -> None:
    """Écrit les images de la démo."""
    tileset().save(root / TILESET)
    skyline().save(root / SKYLINE)
    for path, style, cell in ((HERO, HERO_STYLE, FIGHTER_CELL), (THUG, THUG_STYLE, FIGHTER_CELL),
                              (QUICK, QUICK_STYLE, FIGHTER_CELL), (BOSS, BOSS_STYLE, BOSS_CELL)):
        people.fighter_sheet(style, *cell).save(root / path)
    apple().save(root / APPLE)
    lamp_post().save(root / LAMP)


# ── Carte ────────────────────────────────────────────────────────────────────

def facade(c: int) -> dict[int, int]:
    """Tuiles de la façade de la colonne ``c`` (rangées 2 à 9) : immeubles de
    douze colonnes, un sur deux avec une boutique (store, vitrine, enseigne)."""
    block, local = divmod(c, 12)
    shop = block % 2 == 0
    tiles = {2: ROOF}
    for r in range(3, 10):
        tile = BRICK
        if r in (4, 7) and local % 4 == 1:
            tile = WINDOW if px.hash01(c, r, 3) < 0.55 else WINDOW_DARK
        if local == 11:
            tile = PIPE
        if shop and 1 <= local <= 4:
            if r == 7:
                tile = AWNING_TILE
            elif r in (8, 9):
                tile = SHOP
            elif r == 6 and local == 2:
                tile = SIGN_PINK if block % 4 == 0 else SIGN_CYAN
        if r == 9 and local == 6:
            tile = DOOR
        tiles[r] = tile
    return tiles


def lights() -> list[tuple[str, float, float, dict]]:
    """Lumières de la rue : lampadaires, vitrines, enseignes, fenêtres allumées."""
    out = []
    for k, x in enumerate(range(5 * TILE, COLUMNS * TILE, 10 * TILE)):
        out.append((f"Lampadaire {k + 1}", x + 12, 128, LAMP_LIGHT))
        out.append((f"Flaque {k + 1}", x + 12, 212, POOL_LIGHT))
    for c in range(COLUMNS):
        block, local = divmod(c, 12)
        for r, tile in facade(c).items():
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if tile == SHOP and r == 9 and local in (1, 3):
                out.append((f"Vitrine {c}", x + 8, y, SHOP_LIGHT))
            elif tile in (SIGN_PINK, SIGN_CYAN):
                color = "#ff4fb0" if tile == SIGN_PINK else "#4fe8ff"
                out.append((f"Néon {c}", x, y, {**NEON_LIGHT, "color": color}))
            elif tile == WINDOW:
                out.append((f"Fenêtre {c}-{r}", x, y, WINDOW_LIGHT))
    return out


def build_map() -> TilemapDocument:
    """La rue : façades en haut (des murs), trottoir et chaussée où l'on se bat."""
    doc = TilemapDocument(COLUMNS, ROWS, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "rue", f"../{TILESET}", TILE, TILE,
                               image_width=TILE * 8, image_height=TILE * 2))
    ground = doc.layers[0]
    ground.name = "Rue"
    for c in range(COLUMNS):
        for r, tile in facade(c).items():
            ground.set(c, r, tile + 1)
        for r in (10, 11):
            ground.set(c, r, SIDEWALK + 1)
        ground.set(c, 12, (DRAIN if c % 24 == 15 else CURB) + 1)
        for r in range(13, ROWS):
            tile = LINE if r == 14 and c % 2 == 0 else ROAD
            if r == 15 and c % 20 == 9:
                tile = MANHOLE
            ground.set(c, r, tile + 1)
    walls = doc.add_object_layer("Collisions")
    walls.add_object(TilemapObject(0, "Façades", "rect", 0, 0, COLUMNS * TILE, STREET_TOP))
    events = doc.add_object_layer("Événements")
    for name, x, width in ARENAS:
        last = name == ARENAS[-1][0]
        end = ([{"action": "wait", "seconds": 1.0},
                {"action": "open_menu", "menu": "victory"}] if last
               else [{"action": "set", "var": "go", "value": True}])
        events.add_object(TilemapObject(0, name, "rect", x, 0, width, ROWS * TILE, properties={
            "arene": True,
            "action": json.dumps({"action": "set", "var": "go", "value": False}),
            "fin": json.dumps(end, ensure_ascii=False)}))
    return doc


# ── Entités ──────────────────────────────────────────────────────────────────

def _animated(entity: EntityData, sheet: str) -> None:
    entity.add_component("Sprite").props["asset"] = sheet
    entity.add_component("Animation").props.update(columns=FRAMES, rows=2,
                                                   directions="right,left", fps=8.0, **CLIPS)


def _body(entity: EntityData, width: float, height: float, offset_y: float,
          mass: float = 1.0) -> None:
    entity.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0, mass=mass)
    entity.add_component("BoxCollider").props.update(width=width, height=height,
                                                     offset_y=offset_y)


def make_player(x: float, y: float) -> EntityData:
    """Le héros : suite de trois coups, garde, une caméra qui le suit."""
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    _animated(player, HERO)
    _body(player, 14.0, 8.0, 12.0)
    player.add_component("PlayerController").props.update(speed=90.0, guard=True)
    player.add_component("Health").props.update(maximum=12, current=12, invulnerable=0.8)
    player.add_component("Attack").props.update(
        amount=1, target="enemies", range=16.0, width=14.0, cooldown=0.22, knockback=120.0,
        effect="sparkles", stun=0.45, combo=3, finisher=1, shake=1.5)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=ZOOM, smoothing=0.1,
                                                bg_color="#26304f")
    player.children.append(camera)
    return player


#: Sortes d'ennemis : image, vie, points, réglages d'attaque et de Cerveau.
ENEMIES = {
    "Voyou": {"sheet": THUG, "life": 4, "score": 100,
              "attack": {"amount": 1, "range": 14.0, "windup": 0.35, "cooldown": 1.2,
                         "knockback": 140.0, "stun": 0.3, "shake": 2.0},
              "brain": {"run_speed": 45.0}},
    # Il frappe vite, puis recule quand on le touche (états du Cerveau).
    "Rapide": {"sheet": QUICK, "life": 3, "score": 150,
               "attack": {"amount": 1, "range": 12.0, "windup": 0.18, "cooldown": 0.8,
                          "knockback": 100.0, "stun": 0.25, "shake": 1.0},
               "brain": {"run_speed": 70.0, "states": [
                   {"name": "Approche", "behaviour": "chase", "x": 40, "y": 40, "transitions": [
                       {"to": "Recul", "when": {"check": "event", "event": "health.hit"}}]},
                   {"name": "Recul", "behaviour": "flee", "run_speed": 80.0, "x": 260, "y": 40,
                    "transitions": [{"to": "Approche",
                                     "when": {"check": "timer", "seconds": 0.8}}]}]}},
    # Le boss : plus lent, plus lourd ; en furie sous la moitié de sa vie.
    "Boss": {"sheet": BOSS, "life": 24, "score": 1000, "cell": BOSS_CELL, "steady": True,
             "attack": {"amount": 2, "range": 18.0, "width": 18.0, "windup": 0.5,
                        "cooldown": 1.4, "knockback": 260.0, "stun": 0.5, "shake": 4.0,
                        "effect": "dust"},
             "brain": {"run_speed": 35.0, "states": [
                 {"name": "Approche", "behaviour": "chase", "x": 40, "y": 40, "transitions": [
                     {"to": "Furie", "when": {"check": "health_below", "percent": 50}}]},
                 {"name": "Furie", "behaviour": "chase", "run_speed": 60.0, "x": 260, "y": 40,
                  "enter": [{"action": "camera_shake", "intensity": 5, "duration": 0.6}]}]}},
}


def make_enemy(kind: str, name: str, x: float, y: float, arena: str, wave: int,
               enter: str = "here", delay: float = 0.0) -> EntityData:
    """Un ennemi de la sorte ``kind``, qui arrive avec la vague ``wave`` de ``arena``."""
    spec = ENEMIES[kind]
    enemy = EntityData.create(name, x, y)
    enemy.tags = ["enemy"]
    _animated(enemy, spec["sheet"])
    if spec.get("cell") == BOSS_CELL:
        _body(enemy, 20.0, 10.0, 15.0, mass=4.0)
    else:
        _body(enemy, 14.0, 8.0, 12.0)
    enemy.add_component("Health").props.update(
        maximum=spec["life"], current=spec["life"], invulnerable=0.0, blink=False,
        steady=spec.get("steady", False),
        death_effect="dust", on_death=[{"action": "add", "var": "score", "value": spec["score"]}])
    enemy.add_component("Attack").props.update({"target": "player", "effect": "sparkles",
                                                **spec["attack"]})
    brain = {"behaviour": "chase", "sight": 600.0, "give_up": 5000.0, "grid": 0.0,
             "speed": 40.0, **spec["brain"]}
    enemy.add_component("Brain").props.update(brain)
    enemy.add_component("Wave").props.update(arena=arena, wave=wave, enter=enter, delay=delay)
    return enemy


def make_apple(name: str, x: float, y: float) -> EntityData:
    """Une pomme qui rend trois points de vie."""
    apple = EntityData.create(name, x, y)
    apple.add_component("Sprite").props["asset"] = APPLE
    apple.add_component("Pickup").props.update(heal=3, reach=6.0)
    return apple


def build_entities() -> list[EntityData]:
    """Pommes, ennemis de chaque vague, puis le joueur."""
    entities = [make_apple("Pomme 1", 1120, 200), make_apple("Pomme 2", 1820, 230)]
    waves = [
        ("Carrefour", 1, [("Voyou", 900, 190, "here", 0.0), ("Voyou", 0, 235, "right", 0.6)]),
        ("Carrefour", 2, [("Rapide", 0, 200, "left", 0.0), ("Voyou", 0, 225, "right", 1.0)]),
        ("Marché", 1, [("Rapide", 0, 185, "right", 0.0), ("Rapide", 0, 240, "left", 0.4)]),
        ("Marché", 2, [("Voyou", 0, 200, "right", 0.0), ("Voyou", 0, 245, "right", 0.8),
                       ("Rapide", 0, 215, "left", 1.5)]),
        ("Impasse", 1, [("Boss", 2280, 215, "here", 0.0), ("Voyou", 0, 190, "left", 4.0),
                        ("Rapide", 0, 240, "right", 9.0)]),
    ]
    counts: dict[str, int] = {}
    for arena, wave, members in waves:
        ax = next(x for n, x, _w in ARENAS if n == arena)
        for kind, x, y, enter, delay in members:
            counts[kind] = counts.get(kind, 0) + 1
            name = kind if kind == "Boss" else f"{kind} {counts[kind]}"
            entities.append(make_enemy(kind, name, x or ax + VIEW_W / 2, y, arena, wave,
                                       enter, delay))
    entities.append(make_player(80, 200))
    return entities


def build_scene() -> SceneDocument:
    """La scène : toits lointains en parallaxe, la rue, les entités."""
    doc = SceneDocument.blank(name="rue", width=WIDTH, height=HEIGHT)
    skyline = EntityData.create("Skyline", 0, 0)
    skyline.add_component("Parallax").props.update(asset=SKYLINE, factor_x=0.3, factor_y=1.0,
                                                   repeat_x=True)
    doc.entities.append(skyline)
    for k, x in enumerate(range(5 * TILE, COLUMNS * TILE, 10 * TILE)):
        lamp = EntityData.create(f"Lampadaire {k + 1}", x + 8, STREET_TOP - 24)
        lamp.add_component("Sprite").props["asset"] = LAMP
        doc.entities.append(lamp)
    street = EntityData.create("Map", 0, 0)
    street.add_component("TilemapRenderer").props["asset"] = "maps/rue.tmj"
    doc.entities.append(street)
    doc.entities.extend(build_entities())
    doc.mark_saved()
    return doc


# ── Menus et textes ──────────────────────────────────────────────────────────

HUD = {
    "elements": [
        {"type": "text", "text": "hud.score", "anchor": "top_right", "x": -90, "y": 25,
         "size": 18},
        {"type": "bar", "entity": "Boss", "anchor": "bottom", "y": -30, "width": 320,
         "height": 12, "color": "#e08a2c"},
        {"type": "text", "text": "hud.go", "anchor": "right", "x": -70, "size": 30,
         "color": "#ffd966", "if": "go"},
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
        "hud.score": "SCORE {score}", "hud.go": "GO →",
        "victory.title": "La rue est à toi !", "victory.score": "Score : {score}",
        "victory.again": "Rejouer"}},
    "en": {"language": "English", "texts": {
        "hud.score": "SCORE {score}", "hud.go": "GO →",
        "victory.title": "The street is yours!", "victory.score": "Score: {score}",
        "victory.again": "Play again"}},
}


def title_background() -> px.Canvas:
    """Fond du menu titre : la rue la nuit, le héros face au caïd sous un lampadaire."""
    w, h = vitrine.TITLE_SIZE
    c = px.Canvas(w, h)
    c.paste(skyline(w, 60), 0, 0)
    tiles = tileset()

    def tile(i: int, x: int, y: int) -> None:
        part = px.Canvas(16, 16)
        part.image.paste(tiles.image.crop((i % 8 * 16, i // 8 * 16, i % 8 * 16 + 16,
                                           i // 8 * 16 + 16)))
        c.paste(part, x, y)

    top = 40
    for col in range(w // 16):
        for r, t in facade(col + 6).items():
            tile(t, col * 16, top + (r - 2) * 16)
        for r in (8, 9):
            tile(SIDEWALK, col * 16, top + r * 16)
        tile(CURB, col * 16, top + 10 * 16)
        for r in range(11, 14):
            tile(LINE if r == 12 and col % 2 == 0 else ROAD, col * 16, top + r * 16)
    lamps = []
    for x in (60, 404):
        c.paste(lamp_post(), x, top + 8 * 16 - 52)
        lamps.append((x + 12, top + 8 * 16 - 50, 84, (255, 208, 138), 0.75))
    glow = []
    for col in range(w // 16):
        for r, t in facade(col + 6).items():
            x, y = col * 16 + 8, top + (r - 2) * 16 + 8
            if t == WINDOW:
                glow.append((x, y, 22, (255, 192, 112), 0.7))
            elif t == SHOP and r == 9:
                glow.append((x, y, 56, (255, 180, 90), 0.6))
            elif t in (SIGN_PINK, SIGN_CYAN):
                glow.append((x, y, 60, (255, 79, 176) if t == SIGN_PINK else (79, 232, 255), 1.1))
    hero = people.fighter_frame(HERO_STYLE, 0)
    boss = people.fighter_frame(BOSS_STYLE, 6, *BOSS_CELL).mirrored()
    c.paste(hero.image.resize((48, 64), 0), 150, top + 9 * 16 - 40)
    c.paste(boss.image.resize((60, 80), 0), 250, top + 9 * 16 - 56)
    return vitrine.night(c, (0.42, 0.42, 0.6), lamps + glow, 0.5)


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Empty", title="Baston !", author="Orvyx",
        width=WIDTH, height=HEIGHT, render_mode="nearest", gravity=False,
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()
    write_images(root)
    (root / "maps").mkdir(parents=True, exist_ok=True)
    build_map().save(root / "maps" / "rue.tmj")
    build_scene().save(root / "scenes" / "rue.scene")
    vitrine.add_ambience(root / "scenes" / "rue.scene", NIGHT, lights())
    vitrine.write_title(root, title_background(),
                        px.logo("BASTON!", "#ff5a8a", scale=6, outline=(30, 10, 34), shadow=3),
                        background="#141430", color="#f2ecff", selected="#ff8ac0",
                        flow_y="40%")
    data["scenes"] = ["scenes/rue.scene"]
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
