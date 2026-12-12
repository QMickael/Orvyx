"""Modèle de projet Platformer : images, niveaux décrits en texte, scène.

Pur Python (ni Qt ni pyglet) : les images sont dessinées pixel par pixel
(:func:`~orvyx.core.parallax.write_png`), les niveaux sont des cartes de
TileMapEd construites à partir d'un plan en caractères :

=====  =====================================================================
``#``  sol (herbe en surface, terre dessous) — mur
``B``  briques — mur
``=``  planche traversable (on saute à travers par-dessous)
``^``  pics : zone de dégâts
``o``  pièce (objet à ramasser, variable ``pieces``)
``h``  cœur (soigne d'un point)
``E``  limace qui va et vient (ennemi qu'on écrase)
``M``  plateforme mobile (va et vient à l'horizontale)
``C``  drapeau : point de reprise
``D``  porte de sortie : la scène suivante, ou les actions de fin
``P``  départ du joueur
=====  =====================================================================

Sous la dernière ligne, une zone « Vide » fait perdre un point de vie et
ramène au dernier drapeau. Le modèle de projet écrit un petit niveau
(:data:`STARTER_LEVEL`) ; les démos (``orvyx/examples``) en écrivent
plusieurs avec :func:`write_level`.
"""

from __future__ import annotations

import json
import math
from pathlib import Path

from orvyx.core import parallax
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

#: Côté d'une case (pixels).
TILE = 16
#: Images écrites dans le projet.
TILESET_IMAGE = "assets/tilemaps/plateforme.png"
HERO_IMAGE = "assets/sprites/heros.png"
SLIME_IMAGE = "assets/sprites/limace.png"
COIN_IMAGE = "assets/sprites/piece.png"
HEART_IMAGE = "assets/sprites/coeur.png"
PLATFORM_IMAGE = "assets/sprites/nacelle.png"

#: Tuiles du tileset (indice local ; GID = indice + 1).
GRASS, DIRT, BRICK, PLANK, SPIKES, FLAG, DOOR_BOTTOM, DOOR_TOP = range(8)
TILESET_COLUMNS = 8

#: Joueur : taille de son collider, de ses images ; réglages.
HERO_BOX = (12.0, 22.0)
HERO_CELL = (16, 24)
#: Limace : collider et images.
SLIME_BOX = (14.0, 10.0)
SLIME_CELL = (16, 12)
#: Plateforme mobile : taille.
PLATFORM_SIZE = (48, 8)
#: Distance parcourue par défaut par une plateforme mobile (pixels).
PLATFORM_DISTANCE = 64.0
#: Zoom de la caméra (pixels nets : un entier).
CAMERA_ZOOM = 2.0

#: Petit niveau du modèle de projet.
STARTER_LEVEL = (
    "                                        ",
    "                                        ",
    "                                        ",
    "                       o o o            ",
    "                      =====             ",
    "            o                       D   ",
    "           BBB      E          C   ###  ",
    "  P               #####    ^^  ##########",
    "######   ####################   ########",
    "######   ####################   ########",
)


# ── Images ───────────────────────────────────────────────────────────────────

def _noise(x: int, y: int) -> int:
    """Petit bruit déterministe (0..7) pour la texture des tuiles."""
    return (x * 73 + y * 151 + (x * y) % 7) % 8


def _tile_pixel(tile: int, x: int, y: int) -> tuple[int, int, int, int]:
    """Pixel ``(x, y)`` (0..15) de la tuile ``tile``."""
    n = _noise(x, y)
    if tile in (GRASS, DIRT):
        if tile == GRASS and y < 4 + (1 if (x // 3) % 2 else 0):
            return (70, 170, 60, 255) if y < 3 else (50, 130, 45, 255)
        base = 120 + n * 3
        return base, round(base * 0.62), round(base * 0.38), 255
    if tile == BRICK:
        row = y // 4
        mortar = y % 4 == 3 or (x + (4 if row % 2 else 0)) % 8 == 7
        return (90, 80, 80, 255) if mortar else (170 + n * 4, 80 + n * 2, 60, 255)
    if tile == PLANK:
        if y >= 6:
            return 0, 0, 0, 0
        edge = y in (0, 5) or x % 8 == 0
        return (110, 70, 35, 255) if edge else (180, 120, 60, 255)
    if tile == SPIKES:
        local = x % 8
        height = 8 - abs(local - 3.5) * 2
        if y >= 16 - height:
            return (210, 210, 220, 255) if local < 4 else (150, 150, 165, 255)
        return 0, 0, 0, 0
    if tile == FLAG:
        if x in (3, 4):
            return 200, 200, 200, 255
        if 5 <= x <= 13 and 2 <= y <= 8 - abs(x - 9) // 3:
            return 220, 50, 50, 255
        return 0, 0, 0, 0
    if tile in (DOOR_BOTTOM, DOOR_TOP):
        yy = y + (16 if tile == DOOR_BOTTOM else 0)            # porte de 16 × 32
        if x < 2 or x > 13 or (tile == DOOR_TOP and math.hypot(x - 7.5, y - 8) > 7 and y < 8):
            return 0, 0, 0, 0
        frame = x in (2, 13) or yy == 0 or (tile == DOOR_TOP and math.hypot(x - 7.5, y - 8) > 5.6
                                             and y < 8)
        if frame:
            return 90, 60, 30, 255
        if (x, yy) in ((11, 18), (11, 19)):
            return 240, 210, 80, 255
        return (150, 95, 45, 255) if x % 4 else (120, 75, 35, 255)
    return 0, 0, 0, 0


def _tileset(x: int, y: int) -> tuple[int, int, int, int]:
    return _tile_pixel(x // TILE, x % TILE, y)


def _hero(x: int, y: int) -> tuple[int, int, int, int]:
    """Planche du héros : 5 colonnes (repos, marche ×2, saut, chute), 2 lignes
    (droite, gauche ; la gauche est le miroir de la droite)."""
    w, h = HERO_CELL
    frame, row = x // w, y // h
    lx, ly = x % w, y % h
    if row == 1:
        lx = w - 1 - lx
    skin, shirt, pants, hair = (245, 200, 160, 255), (50, 110, 210, 255), (40, 50, 90, 255), \
        (90, 50, 20, 255)
    if math.hypot(lx - 8, ly - 5) < 4.2:                       # tête
        if ly < 3 or (ly < 5 and lx < 6):
            return hair
        if (lx, ly) == (10, 5):
            return 20, 20, 20, 255                              # œil, du côté où il regarde
        return skin
    if 9 <= ly <= 16 and 4 <= lx <= 11:
        return shirt
    if ly >= 17:
        legs = {0: (5, 10), 1: (4, 11), 2: (6, 9), 3: (4, 10), 4: (6, 10)}[frame]
        lift = {3: 2, 4: 0}.get(frame, 0)
        for leg in legs:
            if leg <= lx <= leg + 1 and ly <= 23 - (lift if leg == legs[0] else 0):
                return pants
    if 10 <= ly <= 14 and lx in (3, 12) and frame != 3:
        return skin                                             # bras
    if frame == 3 and lx in (3, 12) and 6 <= ly <= 9:
        return skin                                             # bras levés
    return 0, 0, 0, 0


def _slime(x: int, y: int) -> tuple[int, int, int, int]:
    """Planche de la limace : 2 colonnes (aplatie, étirée), 2 lignes (droite, gauche)."""
    w, h = SLIME_CELL
    frame, row = x // w, y // h
    lx, ly = x % w, y % h
    if row == 1:
        lx = w - 1 - lx
    rx, top = (7.5, 3) if frame == 0 else (6.5, 1)
    if ly < top or abs(lx - 7.5) > rx * math.sqrt(max(0.0, 1 - ((ly - 11) / (11 - top + 1)) ** 2)):
        return 0, 0, 0, 0
    if (lx, ly) in ((10, top + 3), (12, top + 3)):
        return 20, 20, 20, 255
    return (120, 200, 90, 255) if ly > top + 1 else (170, 235, 140, 255)


def _coin(x: int, y: int) -> tuple[int, int, int, int]:
    d = math.hypot(x - 5.5, y - 5.5)
    if d > 5.6:
        return 0, 0, 0, 0
    if d > 4.4:
        return 200, 140, 20, 255
    return (255, 245, 170, 255) if (x, y) in ((4, 3), (4, 4), (3, 4)) else (250, 205, 50, 255)


def _heart(x: int, y: int) -> tuple[int, int, int, int]:
    u, v = (x - 5.5) / 5.5, (5.0 - y) / 5.5
    inside = (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0
    return (230, 50, 70, 255) if inside else (0, 0, 0, 0)


def _platform(x: int, y: int) -> tuple[int, int, int, int]:
    if y in (0, PLATFORM_SIZE[1] - 1) or x in (0, PLATFORM_SIZE[0] - 1) or x % 12 == 0:
        return 90, 90, 110, 255
    return (150, 150, 175, 255) if y < 3 else (120, 120, 140, 255)


def write_images(root: Path) -> None:
    """Écrit les images du modèle (tuiles, personnages, objets, fonds) dans ``root``."""
    root = Path(root)
    parallax.write_template_images(root)
    parallax.write_png(root / TILESET_IMAGE, TILE * TILESET_COLUMNS, TILE, _tileset)
    parallax.write_png(root / HERO_IMAGE, HERO_CELL[0] * 5, HERO_CELL[1] * 2, _hero)
    parallax.write_png(root / SLIME_IMAGE, SLIME_CELL[0] * 2, SLIME_CELL[1] * 2, _slime)
    parallax.write_png(root / COIN_IMAGE, 12, 12, _coin)
    parallax.write_png(root / HEART_IMAGE, 12, 12, _heart)
    parallax.write_png(root / PLATFORM_IMAGE, *PLATFORM_SIZE, _platform)


# ── Entités ──────────────────────────────────────────────────────────────────

def _on_ground(col: int, row: int, height: float) -> tuple[float, float]:
    """Centre d'une entité de ``height`` pixels posée au fond de la case."""
    return (col + 0.5) * TILE, (row + 1) * TILE - height / 2


def make_player(x: float, y: float) -> EntityData:
    """Le héros : image animée, corps, contrôle de plateforme, vie, caméra."""
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    player.add_component("Sprite").props["asset"] = HERO_IMAGE
    player.add_component("Animation").props.update(
        columns=5, rows=2, directions="right,left", idle="0", walk="1,2", jump="3", fall="4",
        fps=8.0)
    player.add_component("RigidBody").props.update(friction=0.0)
    player.add_component("BoxCollider").props.update(width=HERO_BOX[0], height=HERO_BOX[1],
                                                     offset_y=1.0)
    player.add_component("PlayerController").props.update(speed=110.0, jump_height=56.0)
    player.add_component("Health").props.update(maximum=3, current=3, invulnerable=1.0)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=CAMERA_ZOOM, smoothing=0.12,
                                                bg_color="#5c94dc")
    player.children.append(camera)
    return player


def make_slime(x: float, y: float, name: str = "Slime") -> EntityData:
    """Une limace qui va et vient, qu'on écrase en lui sautant dessus."""
    slime = EntityData.create(name, x, y)
    slime.tags = ["enemy"]
    slime.add_component("Sprite").props["asset"] = SLIME_IMAGE
    slime.add_component("Animation").props.update(columns=2, rows=2, directions="right,left",
                                                  idle="0", walk="0,1", fps=4.0)
    slime.add_component("RigidBody").props.update(friction=0.0)
    slime.add_component("BoxCollider").props.update(width=SLIME_BOX[0], height=SLIME_BOX[1])
    slime.add_component("Brain").props.update(behaviour="pace", speed=30.0)
    slime.add_component("Health").props.update(maximum=1, current=1, blink=False)
    slime.add_component("Damage").props.update(amount=1, knockback=160.0, reach=2.0)
    return slime


def make_pickup(x: float, y: float, kind: str, name: str = "") -> EntityData:
    """Une pièce (``"coin"``) ou un cœur (``"heart"``)."""
    coin = kind == "coin"
    entity = EntityData.create(name or ("Coin" if coin else "Heart"), x, y)
    entity.add_component("Sprite").props["asset"] = COIN_IMAGE if coin else HEART_IMAGE
    props = entity.add_component("Pickup").props
    if coin:
        props.update(variable="pieces", value=1)
    else:
        props.update(heal=1)
    return entity


def make_platform(x: float, y: float, name: str = "Platform", **mover) -> EntityData:
    """Une plateforme mobile (par défaut, :data:`PLATFORM_DISTANCE` pixels vers la droite)."""
    platform = EntityData.create(name, x, y)
    platform.add_component("Sprite").props["asset"] = PLATFORM_IMAGE
    platform.add_component("BoxCollider").props.update(width=float(PLATFORM_SIZE[0]),
                                                       height=float(PLATFORM_SIZE[1]))
    platform.add_component("Mover").props.update(
        {"distance_x": PLATFORM_DISTANCE, "speed": 40.0, "pause": 0.6, **mover})
    return platform


# ── Niveaux ──────────────────────────────────────────────────────────────────

def _solid_rects(rows: list[str], chars: str) -> list[tuple[int, int, int, int]]:
    """Rectangles ``(col, row, largeur, hauteur)`` (en cases) couvrant les
    caractères ``chars`` : suites horizontales, prolongées vers le bas."""
    cells = {(c, r) for r, line in enumerate(rows) for c, ch in enumerate(line) if ch in chars}
    rects = []
    while cells:
        c, r = min(cells, key=lambda p: (p[1], p[0]))
        w = 1
        while (c + w, r) in cells:
            w += 1
        h = 1
        while all((c + i, r + h) in cells for i in range(w)):
            h += 1
        for i in range(w):
            for j in range(h):
                cells.discard((c + i, r + j))
        rects.append((c, r, w, h))
    return rects


def build_level(rows, *, exit_target: str = "", exit_actions=None,
                movers: list | None = None, min_rows: int = 0
                ) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'un niveau décrit par ``rows`` (voir le module).

    Args:
        exit_target: scène où mène la porte ``D``.
        exit_actions: sinon, actions de la porte (fin du jeu).
        movers: réglages ``Mover`` des plateformes ``M``, dans l'ordre de lecture.
        min_rows: hauteur minimale en cases (des rangées vides sont ajoutées en haut).

    Returns:
        ``(carte, entités)`` ; le joueur est la dernière entité.
    """
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width) for line in rows]
    rows = [" " * width] * max(0, min_rows - len(rows)) + rows   # au moins la hauteur de la vue
    height = len(rows) + 1                                   # une rangée de vide en bas
    doc = TilemapDocument(width, height, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "plateforme", f"../{TILESET_IMAGE}", TILE, TILE,
                               image_width=TILE * TILESET_COLUMNS, image_height=TILE))
    ground = doc.layers[0]
    ground.name = "Sol"
    decor = doc.add_tile_layer("Décor")
    walls = doc.add_object_layer("Collisions")
    events = doc.add_object_layer("Événements")
    entities: list[EntityData] = []
    player = None
    movers = list(movers or [])
    counts: dict[str, int] = {}

    def named(base: str) -> str:
        counts[base] = counts.get(base, 0) + 1
        return f"{base} {counts[base]}"

    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            above = rows[r - 1][c] if r > 0 else " "
            if ch == "#":
                ground.set(c, r, (GRASS if above != "#" else DIRT) + 1)
            elif ch == "B":
                ground.set(c, r, BRICK + 1)
            elif ch == "=":
                ground.set(c, r, PLANK + 1)
            elif ch == "^":
                decor.set(c, r, SPIKES + 1)
                events.add_object(TilemapObject(0, named("Spikes"), "rect", c * TILE + 2,
                                                r * TILE + 9, TILE - 4, 7,
                                                properties={"degats": 1}))
            elif ch == "C":
                decor.set(c, r, FLAG + 1)
                events.add_object(TilemapObject(0, named("Flag"), "rect", c * TILE,
                                                (r - 2) * TILE, TILE, 3 * TILE,
                                                properties={"checkpoint": True}))
            elif ch == "D":
                decor.set(c, r, DOOR_BOTTOM + 1)
                if r > 0:
                    decor.set(c, r - 1, DOOR_TOP + 1)
                props = {"cible": exit_target} if exit_target else \
                    {"action": json.dumps(exit_actions or [], ensure_ascii=False)}
                events.add_object(TilemapObject(0, "Exit", "rect", c * TILE + 4, (r - 1) * TILE,
                                                TILE - 8, 2 * TILE, properties=props))
            elif ch == "o":
                entities.append(make_pickup((c + 0.5) * TILE, (r + 0.5) * TILE, "coin",
                                            named("Coin")))
            elif ch == "h":
                entities.append(make_pickup((c + 0.5) * TILE, (r + 0.5) * TILE, "heart",
                                            named("Heart")))
            elif ch == "E":
                entities.append(make_slime(*_on_ground(c, r, SLIME_BOX[1]), named("Slime")))
            elif ch == "M":
                settings = movers.pop(0) if movers else {}
                entities.append(make_platform((c + 0.5) * TILE, (r + 0.5) * TILE,
                                              named("Platform"), **settings))
            elif ch == "P":
                player = make_player(*_on_ground(c, r, HERO_BOX[1] + 2))
    for c, r, w, h in _solid_rects(rows, "#B"):
        walls.add_object(TilemapObject(0, "Wall", "rect", c * TILE, r * TILE, w * TILE, h * TILE))
    for c, r, w, _h in _solid_rects(rows, "="):
        walls.add_object(TilemapObject(0, "Plank", "rect", c * TILE, r * TILE, w * TILE, 6,
                                       properties={"traversable": True}))
    events.add_object(TilemapObject(0, "Void", "rect", 0, (height - 1) * TILE + 8,
                                    width * TILE, TILE - 8,
                                    properties={"degats": 1, "reprise": True}))
    if player is None:
        player = make_player(*_on_ground(1, 0, HERO_BOX[1] + 2))
    entities.append(player)
    return doc, entities


def build_scene(name: str, map_file: str, entities: list[EntityData],
                width: int, height: int, map_height: float | None = None) -> SceneDocument:
    """Scène d'un niveau : ciel et collines en parallaxe, la carte, les entités.

    Les collines sont posées pour que leur pied touche le bas de la vue quand
    la caméra est au bas de la carte (``map_height`` pixels de haut).
    """
    doc = SceneDocument.blank(name=name, width=width, height=height)
    view_h = height / CAMERA_ZOOM
    level_h = max(view_h, map_height if map_height is not None else view_h)
    for layer_name, asset, props, scale in parallax.TEMPLATE_LAYERS:
        layer = EntityData.create(layer_name, 0, 0)
        layer.add_component("Parallax").props.update(asset=asset, **props)
        layer.get_component("Transform").props.update(scale_x=scale, scale_y=scale)
        if layer_name == "Hills":
            # Haut de l'image à l'écran = ancre - facteur × (descente de la vue).
            factor = float(props.get("factor_y", 0.0))
            layer.get_component("Transform").props["y"] = \
                view_h - parallax.HILLS_SIZE[1] * scale + factor * (level_h - view_h)
        doc.entities.append(layer)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
    doc.entities.extend(entities)
    doc.mark_saved()
    return doc


def write_level(root: Path, name: str, rows, width: int, height: int, **options) -> Path:
    """Écrit la carte ``maps/<name>.tmj`` et la scène ``scenes/<name>.scene`` d'un
    niveau (options : voir :func:`build_level`) ; rend le chemin de la scène."""
    root = Path(root)
    options.setdefault("min_rows", math.ceil(height / CAMERA_ZOOM / TILE))
    tilemap, entities = build_level(rows, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    build_scene(name, map_file, entities, width, height,
                map_height=tilemap.height * TILE).save(path)
    return path


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Images et premier niveau (:data:`STARTER_LEVEL`) d'un projet Platformer ;
    rend le chemin de la scène."""
    write_images(root)
    return write_level(root, name, STARTER_LEVEL, width, height,
                       exit_actions=[{"action": "restart"}])
