"""Modèle de projet Top-down : un donjon vu de dessus, décrit en texte.

Pur Python (ni Qt ni pyglet) : les images sont dessinées pixel par pixel
(:func:`~orvyx.core.parallax.write_png`), les cartes sont construites à
partir d'un plan en caractères :

=====  =====================================================================
``#``  mur (tuile automatique « Murs » : les cases voisines ont un rebord)
``~``  eau (tuile automatique « Eau » : infranchissable, rive sur les voisines)
``.``  sol
``S``  escalier de sortie : zone qui mène à la scène suivante (ou fait les
       actions de fin)
``P``  départ du joueur
``e``  gelée (ennemi qui poursuit le joueur quand il le voit)
``h``  cœur (rend deux points de vie)
``k``  coffre qui contient une petite clé (``cle``)
``L``  porte verrouillée : s'ouvre avec une petite clé
``l``  levier (variable ``levier``) ; ``g`` : grille ouverte par le levier
``_``  dalle (variable ``dalle``) ; ``G`` : grille ouverte par la dalle
``O``  bloc à pousser
=====  =====================================================================

Les murs et l'eau sont des **tuiles automatiques** du modèle « bords »
(:func:`orvyx.core.autotile.edge_template`) : dans TileMapEd, le pinceau de
terrain « Murs » ou « Eau » pose la tuile pleine et donne leur rebord aux
voisines ; une case de mur seule fait un pilier, un couloir d'une case reste
un couloir. Les tuiles pleines sont solides (:mod:`orvyx.core.solid_tiles`).

Le modèle de projet écrit une petite salle (:data:`STARTER_LEVEL`) ; la démo
du donjon (``orvyx/examples/dungeon``) écrit les siennes avec
:func:`write_level`, et ajoute ses caractères au plan (``legend``).
"""

from __future__ import annotations

import json
import math
from collections.abc import Callable
from pathlib import Path

from orvyx.core import parallax
from orvyx.core.autotile import EDGE, WangColor, WangSet, edge_template, full_wangid
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.solid_tiles import set_solidity
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

#: Côté d'une case (pixels).
TILE = 16
#: Zoom de la caméra.
CAMERA_ZOOM = 2.0

#: Images écrites dans le projet.
TILESET_IMAGE = "assets/tilemaps/donjon.png"
HERO_IMAGE = "assets/sprites/heros.png"
SLIME_IMAGE = "assets/sprites/gelee.png"
HEART_IMAGE = "assets/sprites/coeur.png"
CHEST_IMAGE = "assets/sprites/coffre.png"
CHEST_OPEN_IMAGE = "assets/sprites/coffre_ouvert.png"
DOOR_IMAGE = "assets/sprites/porte.png"
BOSS_DOOR_IMAGE = "assets/sprites/porte_boss.png"
GATE_IMAGE = "assets/sprites/grille.png"
LEVER_IMAGE = "assets/sprites/levier.png"
LEVER_ON_IMAGE = "assets/sprites/levier_tire.png"
PLATE_IMAGE = "assets/sprites/dalle.png"
PLATE_ON_IMAGE = "assets/sprites/dalle_enfoncee.png"
BLOCK_IMAGE = "assets/sprites/bloc.png"
KEY_ICON = "assets/items/cle.png"
BIG_KEY_ICON = "assets/items/grande_cle.png"

#: Tuiles (numéro local ; GID = numéro + 1). Première ligne : sol, mur, eau,
#: escalier ; puis un bloc de 4 × 4 par terrain (tuile ``origine + masque``).
FLOOR, WALL, WATER, STAIRS = range(4)
TILESET_COLUMNS = 4
WALL_EDGES, WATER_EDGES = 4, 20
TILE_COUNT = 36

#: Petite clé et grande clé (objets du projet).
KEY, BIG_KEY = "cle", "grande_cle"

#: Personnages : une planche de 4 colonnes (repos, marche ×2, coup) et 4
#: lignes (bas, gauche, droite, haut) de cases de 16 × 16.
PERSON_CELL = 16
PERSON_CLIPS = {"idle": "0", "walk": "1,0,2,0", "attack": "3"}
#: Collider des personnages : leurs pieds.
PERSON_BOX = (10.0, 6.0, 5.0)

#: Petite salle du modèle de projet.
STARTER_LEVEL = (
    "##############################",
    "#............................#",
    "#..k.........................#",
    "#...............~~~~.........#",
    "#..............~~~~~~........#",
    "#...P...........~~~~.....e...#",
    "#............................#",
    "#............................#",
    "#.......##########L#######...#",
    "#.......#................#...#",
    "#.......#......h.........#...#",
    "#.......#................#...#",
    "#.......##################...#",
    "#............................#",
    "#............................#",
    "#............................#",
    "#............................#",
    "##############################",
)

Color = tuple[int, int, int, int]
CLEAR: Color = (0, 0, 0, 0)


# ── Images : tuiles ──────────────────────────────────────────────────────────

def _noise(x: int, y: int) -> int:
    return (x * 37 + y * 101 + (x * y) % 7) % 5


def _floor(x: int, y: int) -> Color:
    """Dalles de pierre de 8 × 8, décalées d'une rangée à l'autre."""
    shift = 4 if (y // 8) % 2 else 0
    if y % 8 == 0 or (x + shift) % 8 == 0:
        return 84, 76, 70, 255
    n = _noise(x, y)
    return 122 + n * 3, 112 + n * 3, 100 + n * 2, 255


def _wall(x: int, y: int) -> Color:
    """Le dessus du mur : de gros moellons sombres."""
    shift = 5 if (y // 5) % 2 else 0
    if y % 5 == 4 or (x + shift) % 10 == 9:
        return 40, 40, 56, 255
    n = _noise(x, y)
    return 78 + n * 3, 80 + n * 3, 104 + n * 2, 255


def _water(x: int, y: int) -> Color:
    wave = math.sin((x + 2 * y) * 0.7) + math.sin((x - y) * 0.45)
    if wave > 1.45:
        return 140, 196, 240, 255
    return (48, 104, 186, 255) if (x + y) % 9 else (56, 116, 198, 255)


def _stairs(x: int, y: int) -> Color:
    if x in (0, 15):
        return 60, 56, 54, 255
    step = y // 4
    shade = 40 + step * 18
    return (shade + 30, shade + 24, shade + 18, 255) if y % 4 else (shade, shade - 4, shade - 8, 255)


def _edge_distance(mask: int, x: int, y: int) -> float:
    """Distance (pixels) du pixel au plus proche des bords du masque (1 haut,
    2 droite, 4 bas, 8 gauche) ; très grande s'il n'y en a pas."""
    d = 99.0
    for bit, dist in ((1, y), (2, 15 - x), (4, 15 - y), (8, x)):
        if mask & bit:
            d = min(d, dist)
    return d


def _wall_edge(mask: int, x: int, y: int) -> Color:
    """Sol au pied d'un mur : un rebord de pierre, puis une ombre."""
    d = _edge_distance(mask, x, y)
    if d < 2:
        return _wall(x, y)
    if d < 3:
        return 150, 152, 172, 255
    if d < 5:
        r, g, b, a = _floor(x, y)
        return r - 34, g - 32, b - 28, a
    return _floor(x, y)


def _water_edge(mask: int, x: int, y: int) -> Color:
    """Sol au bord de l'eau : l'eau, une écume, le sol mouillé."""
    d = _edge_distance(mask, x, y) + 0.6 * math.sin((x + y) * 0.9)
    if d < 2:
        return _water(x, y)
    if d < 3:
        return 214, 234, 248, 255
    if d < 4:
        r, g, b, a = _floor(x, y)
        return r - 24, g - 18, b - 6, a
    return _floor(x, y)


def _tile(tile: int, x: int, y: int) -> Color:
    if tile == FLOOR:
        return _floor(x, y)
    if tile == WALL:
        return _wall(x, y)
    if tile == WATER:
        return _water(x, y)
    if tile == STAIRS:
        return _stairs(x, y)
    if WALL_EDGES <= tile < WALL_EDGES + 16:
        return _wall_edge(tile - WALL_EDGES, x, y)
    if WATER_EDGES <= tile < WATER_EDGES + 16:
        return _water_edge(tile - WATER_EDGES, x, y)
    return CLEAR


def _tileset(x: int, y: int) -> Color:
    column, lx = divmod(x, TILE)
    row, ly = divmod(y, TILE)
    return _tile(row * TILESET_COLUMNS + column, lx, ly)


# ── Images : personnages ─────────────────────────────────────────────────────

HERO_COLORS = {"skin": (240, 196, 150, 255), "hair": (150, 90, 40, 255),
               "tunic": (60, 150, 80, 255), "belt": (110, 70, 30, 255),
               "legs": (90, 70, 50, 255), "blade": (225, 228, 240, 255)}


def person_painter(colors: dict) -> Callable[[int, int], Color]:
    """Peintre d'une planche de personnage (voir :data:`PERSON_CLIPS`) ;
    ``colors`` : ``skin``, ``hair``, ``tunic``, ``belt``, ``legs``, ``blade``."""

    def paint(x: int, y: int) -> Color:
        frame, bx = divmod(x, PERSON_CELL)
        row, by = divmod(y, PERSON_CELL)
        direction = ("down", "left", "right", "up")[min(row, 3)]
        if frame == 3:                                        # l'épée
            blade = {"down": 11 <= by <= 15 and bx == 12, "up": 0 <= by <= 6 and bx == 3,
                     "left": by == 11 and 0 <= bx <= 4, "right": by == 11 and 11 <= bx <= 15}
            hilt = {"down": by == 10 and 11 <= bx <= 13, "up": by == 7 and 2 <= bx <= 4,
                    "left": bx == 5 and 10 <= by <= 12, "right": bx == 10 and 10 <= by <= 12}
            if blade[direction]:
                return colors["blade"]
            if hilt[direction]:
                return colors["belt"]
        # Tête.
        if math.hypot(bx - 7.5, by - 4.5) < 3.8:
            if direction == "up" or by < 3:
                return colors["hair"]
            if direction == "left" and bx > 9:
                return colors["hair"]
            if direction == "right" and bx < 6:
                return colors["hair"]
            eyes = {"down": ((6, 5), (9, 5)), "left": ((5, 5),), "right": ((10, 5),)}
            if (bx, by) in eyes.get(direction, ()):
                return 30, 30, 40, 255
            return colors["skin"]
        # Corps et bras.
        if 5 <= bx <= 10 and 8 <= by <= 12:
            return colors["belt"] if by == 11 else colors["tunic"]
        swing = {1: 1, 2: -1}.get(frame, 0)
        if bx in (4, 11) and 8 + (swing if bx == 4 else -swing) <= by <= 11:
            return colors["skin"] if by >= 10 else colors["tunic"]
        # Jambes.
        for leg, (x0, x1) in enumerate(((5, 7), (8, 10))):
            lift = 1 if (frame == 1 and leg == 0) or (frame == 2 and leg == 1) else 0
            if x0 <= bx <= x1 and 13 <= by <= 15 - lift:
                return colors["legs"]
        return CLEAR

    return paint


def slime_painter(body: Color, size: int = 16, crown: bool = False) -> Callable[[int, int], Color]:
    """Peintre d'une gelée : deux images côte à côte (``size`` pixels de côté)."""
    scale = size / 16
    light = tuple(min(255, c + 70) for c in body[:3]) + (255,)
    dark = tuple(max(0, c - 50) for c in body[:3]) + (255,)

    def paint(x: int, y: int) -> Color:
        frame, px = divmod(x, size)
        bx, by = px / scale, y / scale
        rx, ry = (6.5, 5.0) if frame == 0 else (7.2, 4.4)
        cy = 15.5 - ry
        if crown and 4.5 <= bx <= 11.5 and cy - ry - 3 <= by <= cy - ry + 0.8:
            if by > cy - ry - 1.2 or int(bx) % 3 == 0:
                return 240, 200, 60, 255
        d = ((bx - 8) / rx) ** 2 + ((by - cy) / ry) ** 2
        if d > 1:
            return CLEAR
        if (round(bx), round(by)) in ((6, round(cy)), (10, round(cy))):
            return 20, 20, 30, 255
        if d > 0.8:
            return dark
        if bx < 7 and by < cy - 1:
            return light
        return body

    return paint


# ── Images : objets ──────────────────────────────────────────────────────────

def _chest(opened: bool) -> Callable[[int, int], Color]:
    def paint(x: int, y: int) -> Color:
        if not 1 <= x <= 14 or not 2 <= y <= 14:
            return CLEAR
        if opened and y <= 6:
            if y <= 3:
                return 120, 74, 36, 255                        # couvercle relevé
            return (250, 210, 70, 255) if (x + y) % 3 else (255, 240, 150, 255)
        if x in (1, 14) or y in (2, 14):
            return 70, 40, 20, 255
        if not opened and y == 7:
            return 70, 40, 20, 255
        if x in (4, 11):
            return 200, 170, 60, 255                           # cerclage
        if not opened and 7 <= x <= 8 and 7 <= y <= 9:
            return 230, 200, 70, 255                           # serrure
        return (150, 94, 46, 255) if y % 4 else (128, 80, 40, 255)
    return paint


def _door(wood: Color, metal: Color) -> Callable[[int, int], Color]:
    def paint(x: int, y: int) -> Color:
        if x in (0, 15) or y in (0, 15):
            return 50, 44, 48, 255
        if 7 <= x <= 8 and 6 <= y <= 10:
            return (20, 16, 16, 255) if y >= 8 else metal      # serrure
        if y in (4, 12):
            return metal
        if x % 4 == 0:
            return tuple(max(0, c - 30) for c in wood[:3]) + (255,)
        return wood
    return paint


def _gate(x: int, y: int) -> Color:
    if y in (0, 1, 14, 15) or x % 4 == 1:
        return (60, 62, 74, 255) if y in (0, 1, 14, 15) or x % 4 else (150, 152, 168, 255)
    if x % 4 == 2:
        return 36, 38, 46, 255
    return CLEAR


def _lever(on: bool) -> Callable[[int, int], Color]:
    def paint(x: int, y: int) -> Color:
        if 3 <= x <= 12 and 11 <= y <= 14:
            return (90, 90, 104, 255) if y > 11 else (130, 130, 146, 255)
        # le manche, penché à gauche (tiré : à droite)
        t = (11 - y) / 8
        cx = 7.5 + (t * 4 if on else -t * 4)
        if 0 <= t <= 1 and abs(x - cx) < 1:
            return 140, 100, 60, 255
        knob = (7.5 + (4.5 if on else -4.5), 2.5)
        if math.hypot(x - knob[0], y - knob[1]) < 1.9:
            return (90, 210, 90, 255) if on else (220, 60, 60, 255)
        return CLEAR
    return paint


def _plate(on: bool) -> Callable[[int, int], Color]:
    def paint(x: int, y: int) -> Color:
        if not 1 <= x <= 14 or not 1 <= y <= 14:
            return CLEAR
        if x in (1, 14) or y in (1, 14):
            return (60, 58, 64, 255) if on else (90, 88, 96, 255)
        if on:
            return (110, 170, 230, 255) if 6 <= x <= 9 and 6 <= y <= 9 else (100, 100, 112, 255)
        return (176, 174, 186, 255) if x == 2 or y == 2 else (148, 146, 158, 255)
    return paint


def _block(x: int, y: int) -> Color:
    if x in (0, 15) or y in (0, 15):
        return 50, 46, 44, 255
    if x == 1 or y == 1:
        return 196, 186, 170, 255
    if x == 14 or y == 14:
        return 106, 98, 90, 255
    if 5 <= x <= 10 and 5 <= y <= 10 and (x in (5, 10) or y in (5, 10)):
        return 128, 120, 110, 255
    return 160, 150, 136, 255


def _heart(x: int, y: int) -> Color:
    u, v = (x - 5.5) / 5, (y - 4.5) / 5
    if (u * u + v * v - 0.3) ** 3 - u * u * v ** 3 * 1.2 <= 0 and y < 11:
        return (255, 170, 180, 255) if (x, y) == (3, 3) else (220, 40, 60, 255)
    return CLEAR


def _key(color: Color, big: bool) -> Callable[[int, int], Color]:
    def paint(x: int, y: int) -> Color:
        ring = math.hypot(x - 3.5, y - 3.5)
        if 1.2 <= ring <= (3.2 if big else 2.6):
            return color
        if y in (3, 4) and 5 <= x <= 11:
            return color
        if x in (8, 10) and 5 <= y <= (8 if big else 6):
            return color
        return CLEAR
    return paint


def write_images(root: Path) -> None:
    """Écrit les images du modèle (tuiles, personnages, objets) dans ``root``."""
    write = parallax.write_png
    root = Path(root)
    write(root / TILESET_IMAGE, TILE * TILESET_COLUMNS, TILE * TILE_COUNT // TILESET_COLUMNS,
          _tileset)
    write(root / HERO_IMAGE, PERSON_CELL * 4, PERSON_CELL * 4, person_painter(HERO_COLORS))
    write(root / SLIME_IMAGE, 32, 16, slime_painter((90, 190, 80, 255)))
    write(root / HEART_IMAGE, 12, 12, _heart)
    write(root / CHEST_IMAGE, 16, 16, _chest(False))
    write(root / CHEST_OPEN_IMAGE, 16, 16, _chest(True))
    write(root / DOOR_IMAGE, 16, 16, _door((140, 90, 50, 255), (200, 170, 60, 255)))
    write(root / BOSS_DOOR_IMAGE, 16, 16, _door((150, 40, 50, 255), (240, 200, 70, 255)))
    write(root / GATE_IMAGE, 16, 16, _gate)
    write(root / LEVER_IMAGE, 16, 16, _lever(False))
    write(root / LEVER_ON_IMAGE, 16, 16, _lever(True))
    write(root / PLATE_IMAGE, 16, 16, _plate(False))
    write(root / PLATE_ON_IMAGE, 16, 16, _plate(True))
    write(root / BLOCK_IMAGE, 16, 16, _block)
    write(root / KEY_ICON, 12, 12, _key((230, 200, 70, 255), False))
    write(root / BIG_KEY_ICON, 12, 12, _key((240, 120, 60, 255), True))


def write_items(root: Path, names: dict[str, str] | None = None) -> None:
    """Écrit la petite clé et la grande clé (``items/``) ; ``names`` : leur
    nom affiché (clé de texte ou texte), par objet."""
    names = names or {}
    for item, icon, stack, default in ((KEY, KEY_ICON, True, "Small key"),
                                       (BIG_KEY, BIG_KEY_ICON, False, "Big key")):
        path = Path(root) / "items" / f"{item}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        data = {"name": names.get(item, default), "icon": icon, "stack": stack}
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


# ── Entités ──────────────────────────────────────────────────────────────────

def _person(entity: EntityData, sheet: str, speed: float | None = None) -> None:
    entity.add_component("Sprite").props["asset"] = sheet
    entity.add_component("Animation").props.update(columns=4, rows=4,
                                                   directions="down,left,right,up", fps=8.0,
                                                   **PERSON_CLIPS)
    entity.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    w, h, dy = PERSON_BOX
    entity.add_component("BoxCollider").props.update(width=w, height=h, offset_y=dy)


def make_player(x: float, y: float) -> EntityData:
    """Le héros : quatre directions, une épée, six points de vie, une caméra."""
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    _person(player, HERO_IMAGE)
    player.add_component("PlayerController").props.update(speed=80.0)
    player.add_component("Health").props.update(maximum=6, current=6, invulnerable=1.0)
    player.add_component("Attack").props.update(
        amount=1, target="enemies", range=14.0, width=16.0, cooldown=0.3, knockback=160.0,
        effect="sparkles", stun=0.3)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=CAMERA_ZOOM, smoothing=0.12,
                                                bg_color="#14121c")
    player.children.append(camera)
    return player


def make_slime(x: float, y: float, name: str = "Gelée") -> EntityData:
    """Une gelée : elle poursuit le joueur qu'elle voit, blesse au contact."""
    slime = EntityData.create(name, x, y)
    slime.tags = ["enemy"]
    slime.add_component("Sprite").props["asset"] = SLIME_IMAGE
    slime.add_component("Animation").props.update(columns=2, rows=1, directions="down",
                                                  idle="0,1", walk="0,1", fps=3.0)
    slime.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    slime.add_component("BoxCollider").props.update(width=12.0, height=8.0, offset_y=3.0)
    slime.add_component("Brain").props.update(behaviour="chase", speed=30.0, run_speed=34.0,
                                              sight=90.0)
    slime.add_component("Health").props.update(maximum=2, current=2, invulnerable=0.0,
                                               death_effect="dust")
    # Au contact : 8 px (une gelée arrêtée à côté du joueur le touche encore).
    slime.add_component("Damage").props.update(amount=1, knockback=150.0, reach=8.0)
    return slime


def make_heart(x: float, y: float, name: str = "Cœur") -> EntityData:
    """Un cœur qui rend deux points de vie."""
    heart = EntityData.create(name, x, y)
    heart.add_component("Sprite").props["asset"] = HEART_IMAGE
    heart.add_component("Pickup").props.update(heal=2)
    return heart


def make_chest(x: float, y: float, item: str = KEY, name: str = "Coffre",
               count: int = 1, actions=None) -> EntityData:
    """Un coffre qui contient ``count`` ``item`` (composant ``Chest``)."""
    chest = EntityData.create(name, x, y)
    chest.add_component("Sprite").props["asset"] = CHEST_IMAGE
    chest.add_component("BoxCollider").props.update(width=14.0, height=12.0, offset_y=2.0)
    chest.add_component("Chest").props.update(item=item, count=count,
                                              opened_image=CHEST_OPEN_IMAGE,
                                              actions=list(actions or []))
    return chest


def make_door(x: float, y: float, key: str = KEY, name: str = "Porte",
              image: str = DOOR_IMAGE) -> EntityData:
    """Une porte verrouillée qui s'ouvre avec ``key`` (composant ``Lock``)."""
    door = EntityData.create(name, x, y)
    door.add_component("Sprite").props["asset"] = image
    door.add_component("BoxCollider").props.update(width=16.0, height=16.0)
    door.add_component("Lock").props.update(key=key)
    return door


def make_gate(x: float, y: float, variable: str, name: str = "Grille") -> EntityData:
    """Une grille qui s'ouvre quand ``variable`` devient vraie (composant ``Lock``)."""
    gate = EntityData.create(name, x, y)
    gate.add_component("Sprite").props["asset"] = GATE_IMAGE
    gate.add_component("BoxCollider").props.update(width=16.0, height=16.0)
    gate.add_component("Lock").props.update(key="", variable=variable)
    return gate


def make_lever(x: float, y: float, variable: str = "levier", name: str = "Levier") -> EntityData:
    """Un levier qui bascule ``variable`` (composant ``Switch``)."""
    lever = EntityData.create(name, x, y)
    lever.add_component("Sprite").props["asset"] = LEVER_IMAGE
    lever.add_component("BoxCollider").props.update(width=10.0, height=6.0, offset_y=4.0)
    lever.add_component("Switch").props.update(variable=variable, mode="lever",
                                               on_image=LEVER_ON_IMAGE)
    return lever


def make_plate(x: float, y: float, variable: str = "dalle", name: str = "Dalle") -> EntityData:
    """Une dalle : ``variable`` est vraie tant qu'on est dessus (composant ``Switch``)."""
    plate = EntityData.create(name, x, y)
    plate.add_component("Sprite").props.update(asset=PLATE_IMAGE, ground=True)  # sous les pieds
    plate.add_component("Switch").props.update(variable=variable, mode="plate",
                                               on_image=PLATE_ON_IMAGE)
    return plate


def make_block(x: float, y: float, name: str = "Bloc") -> EntityData:
    """Un bloc qu'on pousse d'une case (composant ``Pushable``)."""
    block = EntityData.create(name, x, y)
    block.add_component("Sprite").props["asset"] = BLOCK_IMAGE
    block.add_component("BoxCollider").props.update(width=16.0, height=16.0)
    block.add_component("Pushable")
    return block


#: Caractères du plan → fabrique ``(x, y, nom) -> entité`` et nom de base.
Factory = Callable[[float, float, str], EntityData]
LEGEND: dict[str, tuple[Factory, str]] = {
    "P": (lambda x, y, n: make_player(x, y), "Player"),
    "e": (make_slime, "Gelée"),
    "h": (make_heart, "Cœur"),
    "k": (lambda x, y, n: make_chest(x, y, KEY, n), "Coffre"),
    "L": (lambda x, y, n: make_door(x, y, KEY, n), "Porte"),
    "l": (lambda x, y, n: make_lever(x, y, "levier", n), "Levier"),
    "g": (lambda x, y, n: make_gate(x, y, "levier", n), "Grille"),
    "_": (lambda x, y, n: make_plate(x, y, "dalle", n), "Dalle"),
    "G": (lambda x, y, n: make_gate(x, y, "dalle", n), "Grille"),
    "O": (make_block, "Bloc"),
}
#: Dessinées en premier (sous les personnages).
UNDERNEATH = ("_",)


# ── Cartes ───────────────────────────────────────────────────────────────────

def terrain_sets() -> list[WangSet]:
    """Les deux terrains : « Murs » et « Eau » (fond : le sol), modèle « bords »."""
    sets = []
    for name, color, full, origin in (("Murs", "#4e5068", WALL, WALL_EDGES),
                                      ("Eau", "#3068ba", WATER, WATER_EDGES)):
        # Bloc complet sauf 0 (le sol) et 15 (quatre bords : c'est la tuile pleine).
        tiles = edge_template(origin, TILESET_COLUMNS, masks=range(1, 15))
        tiles[FLOOR] = full_wangid(EDGE, 1)
        tiles[full] = full_wangid(EDGE, 2)
        colors = [WangColor("Sol", "#7a7064", FLOOR), WangColor(name, color, full)]
        sets.append(WangSet(name, EDGE, colors, tiles, full))
    return sets


def _neighbour_mask(rows: list[str], c: int, r: int, chars: str, outside: bool) -> int:
    mask = 0
    for bit, (dc, dr) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))):
        nr, nc = r + dr, c + dc
        if 0 <= nr < len(rows) and 0 <= nc < len(rows[nr]):
            hit = rows[nr][nc] in chars
        else:
            hit = outside
        if hit:
            mask |= bit
    return mask


def ground_cells(rows) -> dict[tuple[int, int], int]:
    """Numéro local de la tuile de chaque case du plan : mur et eau pleins,
    escalier, sinon le sol — avec le rebord des murs (d'abord) ou la rive."""
    rows = [str(line) for line in rows]
    cells = {}
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "#":
                cells[(c, r)] = WALL
            elif ch == "~":
                cells[(c, r)] = WATER
            elif ch == "S":
                cells[(c, r)] = STAIRS
            else:
                walls = _neighbour_mask(rows, c, r, "#", outside=True)
                water = _neighbour_mask(rows, c, r, "~", outside=False)
                cells[(c, r)] = (WALL_EDGES + walls if walls else
                                 WATER_EDGES + water if water else FLOOR)
    return cells


def build_level(rows, *, legend: dict[str, tuple[Factory, str]] | None = None,
                exit_target: str = "", exit_actions=None,
                zones=()) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'un plan (voir le module).

    Args:
        rows: les lignes du plan (même longueur).
        legend: caractères en plus de :data:`LEGEND` (ou qui les remplacent).
        exit_target: scène où mène l'escalier ``S`` (sinon ``exit_actions``).
        exit_actions: actions de l'escalier quand il n'y a pas de scène suivante.
        zones: zones en plus : ``(nom, colonne, ligne, largeur, hauteur,
            propriétés)`` (en cases), dans le calque « Événements ».
    """
    rows = [str(line) for line in rows]
    columns = max(len(line) for line in rows)
    rows = [line.ljust(columns, "#") for line in rows]
    doc = TilemapDocument(columns, len(rows), TILE, TILE)
    doc.add_tileset(TilesetRef(1, "donjon", f"../{TILESET_IMAGE}", TILE, TILE,
                               image_width=TILE * TILESET_COLUMNS,
                               image_height=TILE * TILE_COUNT // TILESET_COLUMNS))
    tileset = doc.tilesets[0]
    tileset.wangsets.extend(terrain_sets())
    for local in (WALL, WATER):
        set_solidity(tileset, local, 1.0)
    ground = doc.layers[0]
    ground.name = "Sol"
    for (c, r), local in ground_cells(rows).items():
        ground.set(c, r, local + 1)

    events = doc.add_object_layer("Événements")
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch != "S":
                continue
            props = {"cible": exit_target} if exit_target else {
                "action": json.dumps(list(exit_actions or []), ensure_ascii=False)}
            events.add_object(TilemapObject(0, "Sortie", "rect", c * TILE + 3, r * TILE + 3,
                                            TILE - 6, TILE - 6, properties=props))
    for name, c, r, w, h, props in zones:
        events.add_object(TilemapObject(0, name, "rect", c * TILE, r * TILE, w * TILE, h * TILE,
                                        properties=dict(props)))

    legend = {**LEGEND, **(legend or {})}
    counts: dict[str, int] = {}
    totals = {ch: sum(line.count(ch) for line in rows) for ch in legend}
    below, above, player = [], [], []
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch not in legend:
                continue
            factory, base = legend[ch]
            counts[ch] = counts.get(ch, 0) + 1
            name = base if totals[ch] == 1 else f"{base} {counts[ch]}"
            entity = factory((c + 0.5) * TILE, (r + 0.5) * TILE, name)
            (player if "player" in entity.tags else below if ch in UNDERNEATH else above) \
                .append(entity)
    return doc, below + above + player


def build_scene(name: str, map_file: str, entities: list[EntityData],
                width: int, height: int) -> SceneDocument:
    """Scène d'un niveau : la carte, puis les entités."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
    doc.entities.extend(entities)
    doc.mark_saved()
    return doc


def write_level(root: Path, name: str, rows, width: int, height: int, **options) -> Path:
    """Écrit la carte ``maps/<name>.tmj`` et la scène ``scenes/<name>.scene``
    d'un niveau (options : voir :func:`build_level`) ; rend le chemin de la scène."""
    root = Path(root)
    tilemap, entities = build_level(rows, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    build_scene(name, map_file, entities, width, height).save(path)
    return path


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Images, clés et première salle (:data:`STARTER_LEVEL`) d'un projet
    Top-down ; rend le chemin de la scène."""
    write_images(root)
    write_items(root)
    return write_level(root, name, STARTER_LEVEL, width, height)
