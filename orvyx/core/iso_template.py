"""Projets isométriques : ce que le lanceur ajoute à un nouveau projet quand
on choisit la vue isométrique (pur Python, sans Qt).

- deux jeux de tuiles dessinés ici : le **sol** (herbe, chemin, sable, eau,
  des losanges de 64 × 32) et le **décor** (un arbre et un bloc de pierre,
  64 × 96 : plus hauts qu'une case, ils passent devant ou derrière les
  personnages) ;
- une carte ``maps/main.tmj`` de 16 × 16 cases d'orientation ``isometric`` :
  calques « Sol » et « Décor », « Collisions » (le pied des arbres, les
  pierres et l'eau) et « Événements » (vide) ;
- dans la scène, la carte, puis selon le modèle le joueur (au milieu de la
  carte, avec son sprite, son corps et sa caméra) et un personnage.

Les positions sont dans l'espace de la carte (voir :mod:`orvyx.core.isometric`).
"""

from __future__ import annotations

from pathlib import Path

from orvyx.core.isometric import ISOMETRIC
from orvyx.core.parallax import write_png
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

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
PLAYER_IMAGE = "assets/sprites/joueur_iso.png"
NPC_IMAGE = "assets/sprites/pnj_iso.png"

#: Tuiles du sol, dans l'ordre de l'image : couleur (claire, sombre).
GROUND = (((96, 176, 80), (78, 150, 66)),      # herbe
          ((196, 160, 104), (170, 136, 86)),   # chemin
          ((226, 208, 140), (204, 186, 120)),  # sable
          ((70, 130, 200), (56, 110, 178)))    # eau
GRASS, PATH, SAND, WATER = 1, 2, 3, 4           # GID (premier jeu : 1)
TREE, ROCK = 5, 6                               # GID du décor

TREES = ((3, 4), (4, 11), (11, 3), (12, 12), (6, 13))
ROCKS = ((10, 9), (10, 10))
POND = ((12, 6), (13, 6), (12, 7), (13, 7))


def _in_diamond(x: float, y: float) -> bool:
    """Le pixel ``(x, y)`` d'une case 64 × 32 est-il dans son losange ?"""
    return abs(x + 0.5 - TILE_W / 2) / (TILE_W / 2) + abs(y + 0.5 - TILE_H / 2) / (TILE_H / 2) <= 1.0


def _ground(x: int, y: int) -> tuple[int, int, int, int]:
    tile, lx = divmod(x, TILE_W)
    if not _in_diamond(lx, y):
        return 0, 0, 0, 0
    light, dark = GROUND[tile]
    edge = abs(lx + 0.5 - TILE_W / 2) / (TILE_W / 2) + abs(y + 0.5 - TILE_H / 2) / (TILE_H / 2) > 0.9
    speck = (lx * 7 + y * 13) % 23 == 0
    return (*(dark if edge or speck else light), 255)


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
    write_png(root / GROUND_IMAGE, TILE_W * len(GROUND), TILE_H, _ground)
    write_png(root / DECOR_IMAGE, TILE_W * 2, DECOR_H, _decor)
    write_png(root / PLAYER_IMAGE, 16, 30, _person((60, 90, 200)))
    write_png(root / NPC_IMAGE, 16, 30, _person((190, 80, 60)))


def build_map() -> TilemapDocument:
    """La carte de départ (voir le module)."""
    doc = TilemapDocument(MAP_SIZE, MAP_SIZE, TILE_W, TILE_H)
    doc.orientation = ISOMETRIC
    doc.add_tileset(TilesetRef(first_gid=1, name="sol", image="../" + GROUND_IMAGE,
                               tile_width=TILE_W, tile_height=TILE_H,
                               image_width=TILE_W * len(GROUND), image_height=TILE_H))
    doc.add_tileset(TilesetRef(first_gid=1 + len(GROUND), name="decor", image="../" + DECOR_IMAGE,
                               tile_width=TILE_W, tile_height=DECOR_H,
                               image_width=TILE_W * 2, image_height=DECOR_H))
    ground = doc.layers[0]
    ground.name = "Sol"
    middle = MAP_SIZE // 2
    for j in range(MAP_SIZE):
        for i in range(MAP_SIZE):
            gid = GRASS
            if i == middle or (j == middle and i < middle):
                gid = PATH
            if (i, j) in POND:
                gid = WATER
            elif any(abs(i - a) + abs(j - b) == 1 for a, b in POND) and gid == GRASS:
                gid = SAND
            ground.set(i, j, gid)
    decor = doc.add_tile_layer("Décor")
    for i, j in TREES:
        decor.set(i, j, TREE)
    for i, j in ROCKS:
        decor.set(i, j, ROCK)
    walls = doc.add_object_layer("Collisions")
    for n, (i, j) in enumerate(TREES, 1):
        walls.add_object(TilemapObject(0, f"Arbre {n}", "rect", i * TILE_H + 10, j * TILE_H + 10,
                                       12, 12))
    for n, (i, j) in enumerate(ROCKS, 1):
        walls.add_object(TilemapObject(0, f"Pierre {n}", "rect", i * TILE_H, j * TILE_H,
                                       TILE_H, TILE_H))
    i0, j0 = min(p[0] for p in POND), min(p[1] for p in POND)
    walls.add_object(TilemapObject(0, "Étang", "rect", i0 * TILE_H, j0 * TILE_H,
                                   2 * TILE_H, 2 * TILE_H))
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
        player.add_component("PlayerController").props["speed"] = 90.0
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

