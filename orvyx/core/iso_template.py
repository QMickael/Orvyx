"""Projets isométriques : ce que le lanceur ajoute à un nouveau projet quand
on choisit la vue isométrique (pur Python, sans Qt).

- deux jeux de tuiles dessinés ici : le **sol** (herbe, chemin, sable, eau,
  des losanges de 64 × 32) et le **décor** (un arbre et un bloc de pierre,
  64 × 96 : plus hauts qu'une case, ils passent devant ou derrière les
  personnages) ;
- dans le sol, deux **terrains** de 16 tuiles (modèle « coins », voir
  :mod:`orvyx.core.autotile`) : « Chemin » (herbe et chemin) et « Eau »
  (herbe et eau, avec une rive de sable). Les coins d'une case sont ses
  sommets : haut, droite, bas, gauche du losange. Le pinceau de terrain de
  TileMapEd s'en sert dès l'ouverture du projet ;
- un jeu de tuiles de **relief** (64 × 64) : un bloc d'estrade et un
  escalier (propriété ``escalier``, voir :mod:`orvyx.core.levels`) ;
- une carte ``maps/main.tmj`` de 16 × 16 cases d'orientation ``isometric`` :
  calques « Sol » (le chemin et la mare sont peints avec les terrains),
  « Estrade » (niveau 1 : une estrade de 3 × 3 cases, son escalier est dans
  « Décor ») et « Décor », « Collisions » et « Événements » (vides).
  Les murs viennent des **tuiles solides** (voir :mod:`orvyx.core.solid_tiles`) :
  l'eau et les pierres bloquent toute leur case, un arbre son tronc ;
- dans la scène, la carte, puis selon le modèle le joueur (au milieu de la
  carte, avec son sprite, son corps et sa caméra) et un personnage.

Les positions sont dans l'espace de la carte (voir :mod:`orvyx.core.isometric`).
"""

from __future__ import annotations

import math
from pathlib import Path

from orvyx.core.autotile import CORNER, WangColor, WangSet, corner_template, full_wangid
from orvyx.core.isometric import ISOMETRIC
from orvyx.core.levels import LEVEL_KEYS, STAIR_KEYS
from orvyx.core.parallax import write_png
from orvyx.core.solid_tiles import set_solidity
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilesetRef

#: Vues proposées à la création d'un projet.
VIEWS = ("orthogonal", ISOMETRIC)
#: Modèles qui peuvent être isométriques (un jeu de plateforme reste de côté).
ISOMETRIC_TEMPLATES = ("Empty", "Top-down", "RPG")

TILE_W, TILE_H = 64, 32
DECOR_H = 96
MAP_SIZE = 16
MAP_FILE = "maps/main.tmj"
GROUND_IMAGE = "assets/tilemaps/iso_sol.png"
DECOR_IMAGE = "assets/tilemaps/iso_decor.png"
RELIEF_IMAGE = "assets/tilemaps/iso_relief.png"
PLAYER_IMAGE = "assets/sprites/joueur_iso.png"
NPC_IMAGE = "assets/sprites/pnj_iso.png"

#: Tuiles du sol, dans l'ordre de l'image : couleur (claire, sombre).
GROUND = (((96, 176, 80), (78, 150, 66)),      # herbe
          ((196, 160, 104), (170, 136, 86)),   # chemin
          ((226, 208, 140), (204, 186, 120)),  # sable
          ((70, 130, 200), (56, 110, 178)))    # eau
GRASS, PATH, SAND, WATER = 1, 2, 3, 4           # GID (premier jeu : 1)
#: Image du sol : 4 colonnes ; la première ligne a les tuiles pleines, puis un
#: bloc de 4 × 4 par terrain (tuile ``origine + masque``, voir :func:`corner_template`).
GROUND_COLUMNS = 4
PATH_BLOCK, WATER_BLOCK = 4, 20                 # numéros locaux du début des blocs
GROUND_COUNT = 36
TREE, ROCK = GROUND_COUNT + 1, GROUND_COUNT + 2  # GID du décor
BLOCK, STAIRS = ROCK + 1, ROCK + 2              # GID du relief
RELIEF_H = 64
#: Coins d'une case → bit du masque de :func:`orvyx.core.autotile.corner_wangid`.
CORNER_BITS = {(0, 0): 1, (1, 0): 2, (1, 1): 4, (0, 1): 8}
TRUNK = 0.4                                     # emprise au sol d'un arbre (côté de la case)

TREES = ((3, 4), (4, 11), (11, 3), (12, 12), (6, 13))
ROCKS = ((10, 9), (10, 10))
POND = ((12, 6), (13, 6), (12, 7), (13, 7))
#: L'estrade (niveau 1), et son escalier qui y monte depuis la droite de l'écran.
PLATFORM = tuple((i, j) for j in (0, 1, 2) for i in (1, 2, 3))
STAIRS_CELL = (4, 1)


def _in_diamond(x: float, y: float) -> bool:
    """Le pixel ``(x, y)`` d'une case 64 × 32 est-il dans son losange ?"""
    return abs(x + 0.5 - TILE_W / 2) / (TILE_W / 2) + abs(y + 0.5 - TILE_H / 2) / (TILE_H / 2) <= 1.0


def _block_mask(tile: int) -> tuple[int, int] | None:
    """``(terrain, masque)`` d'une tuile des blocs (terrain : indice dans
    :data:`GROUND`), ``None`` pour une tuile pleine."""
    for terrain, origin in ((PATH - 1, PATH_BLOCK), (WATER - 1, WATER_BLOCK)):
        if origin <= tile < origin + 16:
            return terrain, tile - origin
    return None


def _coverage(mask: int, lx: float, y: float) -> float:
    """Part du terrain au pixel ``(lx, y)`` d'une tuile de transition :
    interpolation de ses quatre coins (sommets du losange), un peu ondulée."""
    u = (lx + 0.5 - TILE_W / 2) / TILE_W + (y + 0.5) / TILE_H
    v = (y + 0.5) / TILE_H - (lx + 0.5 - TILE_W / 2) / TILE_W
    corner = {bit: 1.0 if mask & bit else 0.0 for bit in (1, 2, 4, 8)}
    value = (corner[1] * (1 - u) * (1 - v) + corner[2] * u * (1 - v)
             + corner[4] * u * v + corner[8] * (1 - u) * v)
    # ondulation nulle sur les bords : les tuiles voisines se raccordent
    return value + 0.07 * math.sin(2 * math.pi * u) * math.sin(4 * math.pi * v)


def _ground(x: int, y: int) -> tuple[int, int, int, int]:
    column, lx = divmod(x, TILE_W)
    row, ly = divmod(y, TILE_H)
    if not _in_diamond(lx, ly):
        return 0, 0, 0, 0
    tile = row * GROUND_COLUMNS + column
    block = _block_mask(tile)
    if block is None:
        kind = tile
    else:
        terrain, mask = block
        f = _coverage(mask, lx, ly)
        kind = terrain if f > 0.5 else SAND - 1 if terrain == WATER - 1 and f > 0.36 else GRASS - 1
    light, dark = GROUND[kind]
    edge = abs(lx + 0.5 - TILE_W / 2) / (TILE_W / 2) + abs(ly + 0.5 - TILE_H / 2) / (TILE_H / 2) > 0.9
    speck = (lx * 7 + ly * 13) % 23 == 0
    return (*(dark if edge or speck else light), 255)


def terrain_sets() -> list[WangSet]:
    """Les deux terrains du sol : « Chemin » et « Eau » (fond : l'herbe).
    Les tuiles pleines de la première ligne en font partie : peindre à côté
    d'elles les change aussi."""
    sets = []
    for name, color, terrain, origin in (("Chemin", "#b07a46", PATH, PATH_BLOCK),
                                         ("Eau", "#3f7fd0", WATER, WATER_BLOCK)):
        tiles = corner_template(origin, GROUND_COLUMNS)
        tiles[GRASS - 1] = full_wangid(CORNER, 1)
        tiles[terrain - 1] = full_wangid(CORNER, 2)
        colors = [WangColor("Herbe", "#5fa83a", GRASS - 1), WangColor(name, color, terrain - 1)]
        sets.append(WangSet(name, CORNER, colors, tiles, terrain - 1))
    return sets


def _decor(x: int, y: int) -> tuple[int, int, int, int]:
    tile, lx = divmod(x, TILE_W)
    if tile == 0:                                       # arbre
        if (lx - 32) ** 2 / 26 ** 2 + (y - 34) ** 2 / 30 ** 2 <= 1:
            shade = 0.8 if lx > 38 and y > 34 else 1.0
            return round(46 * shade), round(124 * shade), round(52 * shade), 255
        if 28 <= lx <= 36 and 56 <= y <= 82:
            return 112, 74, 40, 255
        return 0, 0, 0, 0
    # bloc de pierre : un cube posé sur le losange du bas
    top = DECOR_H - TILE_H - 32                         # dessus du cube
    dx = abs(lx + 0.5 - 32) / 32
    if y < top + 16 * dx or y > DECOR_H - 16 * dx or lx < 0 or lx >= TILE_W:
        return 0, 0, 0, 0
    if y < top + 32 - 16 * dx:                          # dessus
        return 168, 168, 176, 255
    return (128, 128, 138, 255) if lx < 32 else (104, 104, 114, 255)


def _relief() -> list[list[tuple[int, int, int, int]]]:
    """Image du relief (128 × 64) : un bloc d'estrade, puis un escalier qui
    monte vers le ``x`` décroissant de la carte (le haut gauche de l'écran),
    dessinés en boîtes, du fond vers l'avant."""
    pixels = [[(0, 0, 0, 0)] * (2 * TILE_W) for _ in range(RELIEF_H)]

    def point(tile: int, u: float, v: float, z: float) -> tuple[float, float]:
        return (tile * TILE_W + TILE_W / 2 + (u - v) * TILE_W / 2,
                RELIEF_H - TILE_H + (u + v) * TILE_H / 2 - z)

    def fill(polygon, color) -> None:
        xs, ys = [p[0] for p in polygon], [p[1] for p in polygon]
        for y in range(max(0, math.floor(min(ys))), min(RELIEF_H, math.ceil(max(ys)))):
            for x in range(max(0, math.floor(min(xs))), min(2 * TILE_W, math.ceil(max(xs)))):
                px, py, inside = x + 0.5, y + 0.5, False
                for (ax, ay), (bx, by) in zip(polygon, polygon[1:] + polygon[:1]):
                    if (ay > py) != (by > py) and px < ax + (py - ay) * (bx - ax) / (by - ay):
                        inside = not inside
                if inside:
                    pixels[y][x] = (*color, 255)

    def box(tile, u0, u1, v0, v1, h, top, left, right) -> None:
        fill([point(tile, u0, v1, 0), point(tile, u1, v1, 0), point(tile, u1, v1, h),
              point(tile, u0, v1, h)], left)
        fill([point(tile, u1, v0, 0), point(tile, u1, v1, 0), point(tile, u1, v1, h),
              point(tile, u1, v0, h)], right)
        fill([point(tile, u0, v0, h), point(tile, u1, v0, h), point(tile, u1, v1, h),
              point(tile, u0, v1, h)], top)

    box(0, 0, 1, 0, 1, TILE_H, GROUND[0][0], (150, 112, 72), (120, 88, 56))
    steps = 4
    for k in range(steps):                               # la plus haute marche au fond
        box(1, k / steps, (k + 1) / steps, 0, 1, TILE_H * (steps - k) / steps,
            (176, 176, 184), (136, 136, 146), (112, 112, 122))
    return pixels


def _person(color: tuple[int, int, int]):
    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        if (x - 8) ** 2 + (y - 6) ** 2 <= 30:          # tête
            return 236, 196, 160, 255
        if 3 <= x <= 12 and 11 <= y <= 25:              # corps
            return (*color, 255)
        if (4 <= x <= 6 or 9 <= x <= 11) and 26 <= y <= 29:
            return 60, 50, 44, 255
        return 0, 0, 0, 0
    return pixel


def write_images(root: Path) -> None:
    """Écrit les images des tuiles et des personnages dans le projet ``root``."""
    write_png(root / GROUND_IMAGE, TILE_W * GROUND_COLUMNS,
              TILE_H * GROUND_COUNT // GROUND_COLUMNS, _ground)
    write_png(root / DECOR_IMAGE, TILE_W * 2, DECOR_H, _decor)
    relief = _relief()
    write_png(root / RELIEF_IMAGE, TILE_W * 2, RELIEF_H, lambda x, y: relief[y][x])
    write_png(root / PLAYER_IMAGE, 16, 30, _person((60, 90, 200)))
    write_png(root / NPC_IMAGE, 16, 30, _person((190, 80, 60)))


def ground_cells() -> dict[tuple[int, int], int]:
    """GID du sol de chaque case : chaque sommet de la grille a un terrain
    (le chemin, la mare, sinon l'herbe), chaque case prend la tuile de ses
    quatre coins."""
    middle = MAP_SIZE // 2
    vertex: dict[tuple[int, int], int] = {}
    path = [(middle, j) for j in range(MAP_SIZE)] + [(i, middle) for i in range(middle)]
    for cells, terrain in ((path, PATH), (POND, WATER)):
        for i, j in cells:
            for di, dj in CORNER_BITS:
                vertex[(i + di, j + dj)] = terrain
    cells = {}
    for j in range(MAP_SIZE):
        for i in range(MAP_SIZE):
            terrains = {vertex.get((i + di, j + dj), GRASS) for di, dj in CORNER_BITS}
            other = terrains - {GRASS}
            if not other:
                cells[(i, j)] = GRASS
                continue
            terrain = other.pop()                      # le chemin et la mare ne se touchent pas
            mask = sum(bit for (di, dj), bit in CORNER_BITS.items()
                       if vertex.get((i + di, j + dj)) == terrain)
            if mask == 15:
                cells[(i, j)] = terrain
            else:
                cells[(i, j)] = 1 + (PATH_BLOCK if terrain == PATH else WATER_BLOCK) + mask
    return cells


def build_map() -> TilemapDocument:
    """La carte de départ (voir le module)."""
    doc = TilemapDocument(MAP_SIZE, MAP_SIZE, TILE_W, TILE_H)
    doc.orientation = ISOMETRIC
    doc.add_tileset(TilesetRef(first_gid=1, name="sol", image="../" + GROUND_IMAGE,
                               tile_width=TILE_W, tile_height=TILE_H,
                               image_width=TILE_W * GROUND_COLUMNS,
                               image_height=TILE_H * GROUND_COUNT // GROUND_COLUMNS))
    doc.add_tileset(TilesetRef(first_gid=TREE, name="decor", image="../" + DECOR_IMAGE,
                               tile_width=TILE_W, tile_height=DECOR_H,
                               image_width=TILE_W * 2, image_height=DECOR_H))
    ground_set = doc.tilesets[0]
    ground_set.wangsets.extend(terrain_sets())
    set_solidity(ground_set, WATER - 1, 1.0)
    for mask in range(16):                             # la rive : l'eau là où elle couvre le milieu
        water = bin(mask).count("1")
        if water >= 3:
            set_solidity(ground_set, WATER_BLOCK + mask, 1.0 if water == 4 else 0.5)
    set_solidity(doc.tilesets[1], TREE - TREE, TRUNK)
    set_solidity(doc.tilesets[1], ROCK - TREE, 1.0)
    doc.add_tileset(TilesetRef(first_gid=BLOCK, name="relief", image="../" + RELIEF_IMAGE,
                               tile_width=TILE_W, tile_height=RELIEF_H,
                               image_width=TILE_W * 2, image_height=RELIEF_H))
    doc.tilesets[2].extra["tiles"] = [{"id": STAIRS - BLOCK, "properties": [
        {"name": STAIR_KEYS[0], "type": "bool", "value": True}]}]
    ground = doc.layers[0]
    ground.name = "Sol"
    for (i, j), gid in ground_cells().items():
        ground.set(i, j, gid)
    platform = doc.add_tile_layer("Estrade")
    platform.properties = [{"name": LEVEL_KEYS[0], "type": "int", "value": 1}]
    for i, j in PLATFORM:
        platform.set(i, j, BLOCK)
    decor = doc.add_tile_layer("Décor")
    decor.set(*STAIRS_CELL, STAIRS)
    for i, j in TREES:
        decor.set(i, j, TREE)
    for i, j in ROCKS:
        decor.set(i, j, ROCK)
    doc.add_object_layer("Collisions")                 # pour les murs dessinés à la main
    doc.add_object_layer("Événements")
    return doc


def build_scene(template: str, name: str, width: int, height: int) -> SceneDocument:
    """La scène de départ : la carte, puis selon ``template`` le joueur et un personnage."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = MAP_FILE
    doc.entities.append(carte)
    centre = MAP_SIZE * TILE_H / 2
    if template in ("Top-down", "RPG"):
        player = EntityData.create("Player", centre + TILE_H / 2, centre + TILE_H / 2)
        player.tags = ["player"]
        player.add_component("Sprite").props["asset"] = PLAYER_IMAGE
        player.add_component("RigidBody").props.update(is_static=False, gravity_scale=0.0,
                                                        friction=0.0)
        player.add_component("BoxCollider").props.update(width=10.0, height=10.0)
        player.add_component("PlayerController").props.update(speed=90.0, click_to_move=True)
        camera = EntityData.create("Camera", player.x, player.y)
        camera.add_component("Camera").props.update(is_main=True, zoom=2.0)
        player.children.append(camera)
        doc.entities.append(player)
        if template == "RPG":
            npc = EntityData.create("NPC_01", centre + 2.5 * TILE_H, centre - 1.5 * TILE_H)
            npc.add_component("Sprite").props["asset"] = NPC_IMAGE
            npc.add_component("BoxCollider").props.update(width=10.0, height=10.0)
            doc.entities.append(npc)
    doc.mark_saved()
    return doc


def write_project_files(root: Path, template: str, name: str, width: int, height: int) -> Path:
    """Images, carte et scène ``scenes/<name>.scene`` d'un projet isométrique ;
    rend le chemin de la scène."""
    write_images(root)
    (root / "maps").mkdir(parents=True, exist_ok=True)
    build_map().save(root / MAP_FILE)
    path = root / "scenes" / f"{name}.scene"
    build_scene(template, name, width, height).save(path)
    return path

