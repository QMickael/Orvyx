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
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import topdown_template as td  # noqa: E402
from orvyx.core.isometric import IsoProjection  # noqa: E402
from orvyx.core.levels import LEVEL_KEYS  # noqa: E402
from orvyx.core.parallax import write_png  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402
from orvyx.core.solid_tiles import set_solidity  # noqa: E402
from orvyx.core.staggered import StaggerGrid  # noqa: E402
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "village"
WIDTH, HEIGHT = 960, 540
TW, TH = iso.TILE_W, iso.TILE_H
SIZE = 22                                        # le village : 22 × 22 cases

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
#: La maison : 9 × 14 cases décalées ; sol, mur ; meubles.
INSIDE_COLS, INSIDE_ROWS = 9, 14
FLOOR_GID, WALL_GID = 1, 2
FURNITURE_GID = 3                                 # table, tonneau, armoire (64 × 80)
FURNITURE_H = 80

Color = tuple[int, int, int, int]
CLEAR: Color = (0, 0, 0, 0)


# ── Images ───────────────────────────────────────────────────────────────────

class Canvas:
    """Une image où l'on peint des polygones vus en isométrique."""

    def __init__(self, width: int, height: int) -> None:
        self.w, self.h = width, height
        self.pixels = [[CLEAR] * width for _ in range(height)]

    def fill(self, polygon, color, texture=None) -> None:
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        for y in range(max(0, math.floor(min(ys))), min(self.h, math.ceil(max(ys)))):
            for x in range(max(0, math.floor(min(xs))), min(self.w, math.ceil(max(xs)))):
                px, py, inside = x + 0.5, y + 0.5, False
                for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
                    if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                        inside = not inside
                if inside:
                    c = texture(x, y, color) if texture else color
                    self.pixels[y][x] = (*c[:3], 255)

    def write(self, path: Path) -> None:
        write_png(path, self.w, self.h, lambda x, y: self.pixels[y][x])


def _iso(ox: float, oy: float, cells: float):
    """Point de l'image d'un objet d'emprise ``cells`` × ``cells`` dont le coin
    avant (u = v = cells) est en ``(ox, oy)``, à la hauteur ``z``."""
    def point(u: float, v: float, z: float = 0.0) -> tuple[float, float]:
        return ox + (u - v) * TW / 2, oy - (2 * cells - u - v) * TH / 2 - z
    return point


def _shade(color, k: float):
    return tuple(max(0, min(255, round(c * k))) for c in color[:3])


def _bricks(x, y, color):
    return _shade(color, 0.86) if y % 6 == 0 or (x + (y // 6) * 5) % 12 == 0 else color


def _house(canvas: Canvas, offset: int, roof) -> None:
    """Une maison d'emprise 2 × 2, porte sur la face de droite."""
    p = _iso(offset + 64, 160, 2)
    wall, h = (222, 206, 170), 54
    canvas.fill([p(0, 2), p(2, 2), p(2, 2, h), p(0, 2, h)], _shade(wall, 0.92), _bricks)
    canvas.fill([p(2, 0), p(2, 2), p(2, 2, h), p(2, 0, h)], _shade(wall, 0.75), _bricks)
    # porte (face de droite, v de 1,15 à 1,85) et fenêtre (face de gauche)
    canvas.fill([p(2, 1.15), p(2, 1.85), p(2, 1.85, 34), p(2, 1.15, 34)], (110, 70, 40))
    canvas.fill([p(0.6, 2, 18), p(1.4, 2, 18), p(1.4, 2, 34), p(0.6, 2, 34)], (90, 140, 190))
    # toit à deux pans, faîte le long de u
    ridge = 40
    canvas.fill([p(-0.1, 2.1, h), p(2.1, 2.1, h), p(2.1, 1, h + ridge), p(-0.1, 1, h + ridge)],
                roof, lambda x, y, c: _shade(c, 0.85) if y % 5 == 0 else c)
    canvas.fill([p(2.1, -0.1, h), p(2.1, 2.1, h), p(2.1, 1, h + ridge)], _shade(roof, 0.7))
    canvas.fill([p(-0.1, -0.1, h), p(2.1, -0.1, h), p(2.1, 1, h + ridge), p(-0.1, 1, h + ridge)],
                _shade(roof, 0.8))


def _well(canvas: Canvas) -> None:
    p = _iso(32, 64, 1)
    stone = (150, 150, 160)
    canvas.fill([p(0.1, 0.9), p(0.9, 0.9), p(0.9, 0.9, 14), p(0.1, 0.9, 14)], _shade(stone, 0.9),
                _bricks)
    canvas.fill([p(0.9, 0.1), p(0.9, 0.9), p(0.9, 0.9, 14), p(0.9, 0.1, 14)], _shade(stone, 0.72),
                _bricks)
    canvas.fill([p(0.1, 0.1, 14), p(0.9, 0.1, 14), p(0.9, 0.9, 14), p(0.1, 0.9, 14)], (50, 80, 130))
    for u, v in ((0.15, 0.15), (0.85, 0.85)):
        canvas.fill([p(u - .05, v + .05, 14), p(u + .05, v - .05, 14), p(u + .05, v - .05, 40),
                     p(u - .05, v + .05, 40)], (110, 74, 44))
    canvas.fill([p(0.05, 0.05, 40), p(0.95, 0.95, 40), p(0.95, 0.95, 50), p(0.05, 0.05, 50)],
                (170, 60, 50))


def _inside_tiles(canvas: Canvas) -> None:
    """Deux tuiles de 64 × 96 : le plancher (en bas), un pan de mur."""
    floor = _iso(32, 96, 1)
    canvas.fill([floor(0, 0), floor(1, 0), floor(1, 1), floor(0, 1)], (170, 120, 70),
                lambda x, y, c: _shade(c, 0.82) if (x + 2 * y) % 16 == 0 else c)
    wall = _iso(96, 96, 1)
    color, h = (200, 186, 160), 64
    canvas.fill([wall(0, 1), wall(1, 1), wall(1, 1, h), wall(0, 1, h)], _shade(color, 0.9), _bricks)
    canvas.fill([wall(1, 0), wall(1, 1), wall(1, 1, h), wall(1, 0, h)], _shade(color, 0.74),
                _bricks)
    canvas.fill([wall(0, 0, h), wall(1, 0, h), wall(1, 1, h), wall(0, 1, h)], (120, 96, 80))


def _furniture(canvas: Canvas) -> None:
    """Table, tonneau, armoire (64 × 80 chacun)."""
    def box(k, u0, u1, v0, v1, z0, z1, color):
        p = _iso(k * 64 + 32, FURNITURE_H, 1)
        canvas.fill([p(u0, v1, z0), p(u1, v1, z0), p(u1, v1, z1), p(u0, v1, z1)], _shade(color, .9))
        canvas.fill([p(u1, v0, z0), p(u1, v1, z0), p(u1, v1, z1), p(u1, v0, z1)], _shade(color, .7))
        canvas.fill([p(u0, v0, z1), p(u1, v0, z1), p(u1, v1, z1), p(u0, v1, z1)], color)
    wood = (150, 100, 56)
    for u, v in ((0.2, 0.2), (0.8, 0.2), (0.2, 0.8), (0.8, 0.8)):
        box(0, u - .05, u + .05, v - .05, v + .05, 0, 18, _shade(wood, .8))
    box(0, 0.1, 0.9, 0.1, 0.9, 18, 22, wood)
    box(1, 0.25, 0.75, 0.25, 0.75, 0, 30, (130, 84, 46))
    box(1, 0.24, 0.76, 0.24, 0.76, 8, 11, (80, 80, 90))
    box(1, 0.24, 0.76, 0.24, 0.76, 20, 23, (80, 80, 90))
    box(2, 0.3, 0.8, 0.1, 0.9, 0, 52, (120, 80, 50))


def _wolf(x: int, y: int) -> Color:
    frame, bx = divmod(x, 24)
    leg = frame == 1
    if 4 <= bx <= 17 and 6 <= y <= 11:
        return (120, 120, 130, 255) if y > 7 else (150, 150, 160, 255)
    if 16 <= bx <= 22 and 2 <= y <= 8:                           # tête
        if (bx, y) == (20, 4):
            return 240, 200, 60, 255
        return 150, 150, 160, 255
    if bx in (17, 18) and y in (0, 1):
        return 110, 110, 120, 255                                 # oreille
    if 1 <= bx <= 4 and 4 <= y <= 6:
        return 130, 130, 140, 255                                 # queue
    for lx in ((5, 15) if not leg else (7, 13)):
        if bx in (lx, lx + 1) and 12 <= y <= 15:
            return 90, 90, 100, 255
    return CLEAR


def _door(canvas: Canvas) -> None:
    """La porte fermée de l'Ancienne, sur la face de droite de sa maison : son
    pied est à 16 pixels à gauche et 8 au-dessus du bas de l'image (le bord
    de la case devant la porte)."""
    def point(v: float, z: float) -> tuple[float, float]:
        return 16 - v, 56 + v / 2 - z
    canvas.fill([point(-11, 0), point(11, 0), point(11, 34), point(-11, 34)], (120, 72, 36),
                lambda x, y, c: _shade(c, 0.75) if x % 5 == 0 else c)
    canvas.fill([point(5, 14), point(8, 14), point(8, 18), point(5, 18)], (230, 200, 70))


def _locket(x: int, y: int) -> Color:
    if (x - 6) ** 2 + (y - 7) ** 2 <= 14:
        return (250, 210, 80, 255) if (x - 6) ** 2 + (y - 7) ** 2 > 6 else (190, 60, 90, 255)
    if x == 6 and y < 4:
        return 230, 200, 80, 255
    return CLEAR


def write_images(root: Path) -> None:
    """Images du village (en plus de celles du modèle isométrique)."""
    houses = Canvas(256, 160)
    _house(houses, 0, (60, 90, 170))
    _house(houses, 128, (170, 70, 60))
    houses.write(root / HOUSES_IMAGE)
    well = Canvas(64, 64)
    _well(well)
    well.write(root / WELL_IMAGE)
    inside = Canvas(128, 96)
    _inside_tiles(inside)
    inside.write(root / INSIDE_IMAGE)
    furniture = Canvas(192, FURNITURE_H)
    _furniture(furniture)
    furniture.write(root / FURNITURE_IMAGE)
    door = Canvas(64, 64)
    _door(door)
    door.write(root / DOOR)
    write_png(root / HERO, 64, 64, td.person_painter(td.HERO_COLORS))
    write_png(root / ELDER, 64, 64, td.person_painter({
        "skin": (236, 200, 170, 255), "hair": (220, 220, 230, 255), "tunic": (130, 70, 150, 255),
        "belt": (90, 50, 100, 255), "legs": (130, 70, 150, 255), "blade": (0, 0, 0, 0)}))
    write_png(root / WOLF, 48, 16, _wolf)
    for path, painter in ((td.CHEST_IMAGE, td._chest(False)), (td.CHEST_OPEN_IMAGE, td._chest(True))):
        write_png(root / path, 16, 16, painter)
    write_png(root / HOUSE_KEY_ICON, 12, 12, td._key((200, 160, 80, 255), False))
    write_png(root / LOCKET_ICON, 12, 12, _locket)


# ── Le village ───────────────────────────────────────────────────────────────

def _ground() -> dict[tuple[int, int], int]:
    """Gid du sol : le chemin (de la porte du sud-est au puits, puis aux
    maisons et à la colline) et la mare, peints aux sommets comme les terrains."""
    path = [(i, 18) for i in range(8, SIZE)] + [(11, j) for j in range(6, 19)] \
        + [(i, 6) for i in range(8, 15)] + [(8, j) for j in range(4, 7)] \
        + [(i, 12) for i in range(11, 17)] + [(i, 15) for i in range(6, 12)]
    vertex: dict[tuple[int, int], int] = {}
    for cells, terrain in ((path, iso.PATH), (POND, iso.WATER)):
        for i, j in cells:
            for di, dj in iso.CORNER_BITS:
                vertex[(i + di, j + dj)] = terrain
    cells = {}
    for j in range(SIZE):
        for i in range(SIZE):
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
    return (i + 0.5) * TH, (j + 0.5) * TH


def build_village() -> TilemapDocument:
    doc = iso.build_map()
    doc.width = doc.height = SIZE
    doc.layers = []
    ground = doc.add_tile_layer("Sol")
    for (i, j), gid in _ground().items():
        ground.set(i, j, gid)
    hill = doc.add_tile_layer("Colline")
    hill.properties = [{"name": LEVEL_KEYS[0], "type": "int", "value": 1}]
    for i, j in HILL:
        hill.set(i, j, iso.BLOCK)
    decor = doc.add_tile_layer("Décor")
    decor.set(*HILL_STAIRS, iso.STAIRS)
    for i, j in TREES:
        decor.set(i, j, iso.TREE)
    doc.add_tileset(TilesetRef(first_gid=HOUSES_GID, name="maisons", image="../" + HOUSES_IMAGE,
                               tile_width=128, tile_height=160, image_width=256,
                               image_height=160))
    doc.add_tileset(TilesetRef(first_gid=WELL_GID, name="puits", image="../" + WELL_IMAGE,
                               tile_width=64, tile_height=64, image_width=64, image_height=64))
    for local in (0, 1):
        set_solidity(doc.tilesets[-2], local, 1.0)
    set_solidity(doc.tilesets[-1], 0, 0.8)
    buildings = doc.add_object_layer("Bâtiments")
    for (i, j), kind in HOUSES:
        # Objet tuile : (x, y) est le coin avant de l'emprise (2 × 2 cases).
        buildings.add_object(TilemapObject(0, "Maison", "", (i + 2) * TH, (j + 2) * TH, 128, 160,
                                           gid=HOUSES_GID + kind))
    buildings.add_object(TilemapObject(0, "Puits", "", (WELL[0] + 1) * TH, (WELL[1] + 1) * TH,
                                       64, 64, gid=WELL_GID))
    walls = doc.add_object_layer("Collisions")
    side = SIZE * TH
    for x, y, w, h in ((-8, -8, side + 16, 8), (-8, side, side + 16, 8),
                       (-8, 0, 8, side), (side, 0, 8, side)):
        walls.add_object(TilemapObject(0, "Bord", "rect", x, y, w, h))
    events = doc.add_object_layer("Événements")
    di, dj = ELDER_DOOR
    events.add_object(TilemapObject(0, "Porte de l'Ancienne", "rect", di * TH + 6, dj * TH + 6,
                                    TH - 12, TH - 12, properties={
                                        "cible": "scenes/maison.scene", "arrivee": "Entrée"}))
    x, y = _center(di + 1.2, dj)
    events.add_object(TilemapObject(0, "Devant la maison", "point", x, y, 0, 0))
    return doc


def _player(x: float, y: float) -> EntityData:
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    player.add_component("Sprite").props["asset"] = HERO
    player.get_component("Transform").props.update(scale_x=1.5, scale_y=1.5)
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
                                                bg_color="#2a3a2a")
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
    elder.get_component("Transform").props.update(scale_x=1.5, scale_y=1.5)
    elder.add_component("Animation").props.update(columns=4, rows=4,
                                                  directions="down,left,right,up", idle="0",
                                                  walk="1,0,2,0", fps=6.0)
    elder.add_component("BoxCollider").props.update(width=10.0, height=10.0)
    elder.add_component("Dialogue").props.update(key="ancienne", speaker="npc.ancienne")
    wolf = EntityData.create("Loup", *_center(6, 8))
    wolf.tags = ["enemy"]
    wolf.add_component("Sprite").props["asset"] = WOLF
    wolf.get_component("Transform").props.update(scale_x=1.5, scale_y=1.5)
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


def build_scene(name: str, map_file: str, entities: list[EntityData]) -> SceneDocument:
    doc = SceneDocument.blank(name=name, width=WIDTH, height=HEIGHT)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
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
    build_scene("village", "maps/village.tmj", village_entities()) \
        .save(root / "scenes" / "village.scene")
    house = build_house()
    house.save(root / "maps" / "maison.tmj")
    build_scene("maison", "maps/maison.tmj", house_entities(house)) \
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
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", {"language": LANGUAGES[code], "texts": texts,
                                                    "dialogues": dialogues(code)})
    return root


if __name__ == "__main__":
    print(build())
