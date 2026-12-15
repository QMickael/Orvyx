"""Modèle de projet Course : course de voitures vue de dessus.

Le joueur conduit (Contrôle du joueur en mode « Véhicule ») contre des
adversaires (Pilote de course) sur un circuit : passages dans l'ordre,
tours, chrono, compte à rebours, place. Voir
:mod:`~orvyx.runtime.managers.race` et :mod:`~orvyx.runtime.vehicle`.

Pur Python (ni Qt ni pyglet) : les images sont dessinées pixel par pixel
(:func:`~orvyx.core.parallax.write_png`), le circuit est une carte de
TileMapEd construite à partir d'un plan en caractères (une case de 16 px) :

=====  =====================================================================
``#``  route
``.``  herbe (ralentit), ``:`` sable (ralentit, glisse), ``~`` boue (bien
       plus lent), ``i`` glace (glisse) : des surfaces de tuiles
``W``  pneus : un mur
``T``  arbre : un mur (son tronc)
``0``  ligne d'arrivée : un damier en travers de la route, et le passage
       d'ordre 0 ; elle porte aussi les réglages de la course
``1``  passages, dans l'ordre (``1`` à ``9``, puis ``a`` à ``h`` : 10 à 17) :
``…``  ils couvrent la route en travers ; les adversaires visent leur centre
``P``  départ du joueur, ``R`` départ d'un adversaire (sur la route)
=====  =====================================================================

Un passage couvre la route **en travers** : sur une ligne droite
horizontale, il est vertical (et inversement) ; sa longueur est la largeur
de la route à cet endroit. Les voitures partent tournées de
``heading`` degrés (0 : vers la droite).
"""

from __future__ import annotations

import json
from pathlib import Path

from orvyx.core import parallax, solid_tiles, surfaces
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilesetRef

#: Côté d'une case (pixels).
TILE = 16
#: Hauteur visée de la vue (pixels du monde) : voir :func:`camera_zoom`.
VIEW_HEIGHT = 180

#: Images écrites dans le projet.
TILESET_IMAGE = "assets/tilemaps/circuit.png"
PLAYER_IMAGE = "assets/sprites/voiture_rouge.png"
RIVAL_IMAGES = ("assets/sprites/voiture_bleue.png", "assets/sprites/voiture_verte.png",
                "assets/sprites/voiture_jaune.png", "assets/sprites/voiture_violette.png")

#: Tuiles du tileset (indice local ; GID = indice + 1).
GRASS, GRASS2, ROAD, SAND, MUD, ICE, TIRES, TREE, FINISH = range(9)
TILESET_COLUMNS = 9
#: Caractère du plan → tuile.
TILES = {".": GRASS, "#": ROAD, ":": SAND, "~": MUD, "i": ICE, "W": TIRES, "T": TREE}
#: Caractère d'un passage → son ordre (``0`` : la ligne d'arrivée).
GATES = {ch: i for i, ch in enumerate("0123456789abcdefgh")}
#: Caractères qui sont de la route (pour la largeur des passages).
TRACK = set("#PRi") | set(GATES)

#: Réglages des voitures : joueur, puis adversaires (du plus lent au plus rapide).
PLAYER_CAR = {"speed": 120.0, "acceleration": 170.0, "turn_speed": 200.0, "grip": 0.85}
RIVAL_SPEEDS = (100.0, 106.0, 112.0, 116.0)

#: Circuit du modèle de projet (40 × 24 cases : 640 × 384 pixels).
STARTER_TRACK = (
    "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
    "W...................T..................W",
    "W.::................................::.W",
    "W.:###R##P###########################:.W",
    "W..#########0##################1#####..W",
    "W..###R##R###########################..W",
    "W..###............................###..W",
    "W..###............................###..W",
    "W..#7#...T....................T...#2#..W",
    "W..###............................###..W",
    "W..###.........~~~~~~~~~~.........###..W",
    "W..###.........~~~~~~~~~~.........###..W",
    "W..###.........~~~~~~~~~~.........###..W",
    "W..###.........~~~~~~~~~~.........###..W",
    "W..###............................###..W",
    "W..#6#...T....................T...#3#..W",
    "W..###............................###..W",
    "W..###............................###..W",
    "W..###########iiiiiiiiiiii###########..W",
    "W..#####5#####iiiiiiiiiiii#####4#####..W",
    "W.:###########iiiiiiiiiiii###########:.W",
    "W.::................................::.W",
    "W.........T.................T..........W",
    "WWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWWW",
)


# ── Images ───────────────────────────────────────────────────────────────────

_CLEAR = (0, 0, 0, 0)


def _tile(tile: int, x: int, y: int) -> tuple[int, int, int, int]:
    n = (x * 31 + y * 17 + (x * y) % 3 + tile * 5) % 7
    if tile in (GRASS, GRASS2):
        if tile == GRASS2 and n == 0:
            return 120, 170, 70, 255
        return 70 + n * 3, 130 + n * 4, 60 + n * 2, 255
    if tile == ROAD:
        return 88 - n * 2, 90 - n * 2, 96 - n * 2, 255
    if tile == SAND:
        return 214 - n * 4, 190 - n * 4, 130 - n * 3, 255
    if tile == MUD:
        return 104 - n * 3, 76 - n * 3, 46 - n * 2, 255
    if tile == ICE:
        shine = 30 if (x + y) % 11 == 0 else 0
        return min(255, 196 + shine + n), min(255, 226 + shine), 250, 255
    if tile == TIRES:
        ring = (x % 8 - 3.5) ** 2 + (y % 8 - 3.5) ** 2
        if ring < 4:
            return 120, 120, 128, 255
        return (230, 60, 50, 255) if ((x // 8) + (y // 8)) % 2 else (30, 30, 34, 255)
    if tile == TREE:
        d = (x - 7.5) ** 2 + (y - 7.5) ** 2
        if d < 42:
            return 40 + n * 4, 110 + n * 5, 50, 255
        return _tile(GRASS, x, y)
    if tile == FINISH:
        return (240, 240, 240, 255) if ((x // 4) + (y // 4)) % 2 else (24, 24, 28, 255)
    return _CLEAR


def _tileset(x: int, y: int) -> tuple[int, int, int, int]:
    tile, px = divmod(x, TILE)
    return _tile(tile, px, y)


def _car(body: tuple[int, int, int]):
    """Une voiture de 12 × 8 qui regarde vers la droite."""
    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        if (x in (2, 3, 8, 9)) and y in (0, 7):
            return 20, 20, 22, 255                                 # roues
        if 1 <= y <= 6 and 0 <= x <= 11:
            if x in (0, 11) and y in (1, 6):
                return _CLEAR                                      # coins arrondis
            if x in (7, 8) and 2 <= y <= 5:
                return 150, 200, 230, 255                          # pare-brise
            if x == 11:
                return 250, 230, 140, 255                          # phares
            light = 30 if y in (2, 3) else 0
            return min(255, body[0] + light), min(255, body[1] + light), min(255, body[2] + light), 255
        return _CLEAR
    return pixel


def write_images(root: Path) -> None:
    """Écrit le tileset du circuit et les voitures dans ``root``."""
    root = Path(root)
    parallax.write_png(root / TILESET_IMAGE, TILE * TILESET_COLUMNS, TILE, _tileset)
    parallax.write_png(root / PLAYER_IMAGE, 12, 8, _car((210, 50, 45)))
    for path, color in zip(RIVAL_IMAGES, ((50, 90, 210), (50, 160, 70), (220, 180, 40),
                                          (140, 70, 190))):
        parallax.write_png(root / path, 12, 8, _car(color))


# ── Circuit ──────────────────────────────────────────────────────────────────

def _run(rows: list[str], c: int, r: int, dc: int, dr: int) -> int:
    """Dernière case de route depuis ``(c, r)`` dans la direction ``(dc, dr)``."""
    height, width = len(rows), len(rows[0])
    while 0 <= c + dc < width and 0 <= r + dr < height and rows[r + dr][c + dc] in TRACK:
        c, r = c + dc, r + dr
    return c if dc else r


def gate_rect(rows: list[str], c: int, r: int) -> tuple[float, float, float, float]:
    """Passage en ``(c, r)`` : ``(x, y, largeur, hauteur)`` (centre et taille,
    pixels) ; il couvre la route en travers."""
    left, right = _run(rows, c, r, -1, 0), _run(rows, c, r, 1, 0)
    top, bottom = _run(rows, c, r, 0, -1), _run(rows, c, r, 0, 1)
    across_h, across_v = right - left + 1, bottom - top + 1
    if across_h >= across_v:                         # route horizontale : passage vertical
        return (c + 0.5) * TILE, (top + bottom + 1) / 2 * TILE, float(TILE), across_v * TILE
    return (left + right + 1) / 2 * TILE, (r + 0.5) * TILE, across_h * TILE, float(TILE)


def _tileset_ref() -> TilesetRef:
    ts = TilesetRef(1, "circuit", f"../{TILESET_IMAGE}", TILE, TILE,
                    image_width=TILE * TILESET_COLUMNS, image_height=TILE)
    surfaces.set_surface(ts, GRASS, surfaces.GRASS)
    surfaces.set_surface(ts, GRASS2, surfaces.GRASS)
    surfaces.set_surface(ts, SAND, surfaces.SAND)
    surfaces.set_surface(ts, MUD, surfaces.MUD)
    surfaces.set_surface(ts, ICE, surfaces.ICE)
    solid_tiles.set_solidity(ts, TIRES, 1.0)
    solid_tiles.set_solidity(ts, TREE, 0.5)
    return ts


def make_car(name: str, x: float, y: float, image: str, heading: float) -> EntityData:
    """Une voiture : image, corps rond, cap de départ."""
    car = EntityData.create(name, x, y)
    car.add_component("Sprite").props["asset"] = image
    car.get_component("Transform").props["rotation"] = float(heading)
    car.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    car.add_component("CircleCollider").props.update(radius=5.0)
    return car


def make_player(x: float, y: float, heading: float, zoom: float) -> EntityData:
    """La voiture du joueur, et la caméra qui la suit."""
    car = make_car("Player", x, y, PLAYER_IMAGE, heading)
    car.tags = ["player"]
    car.add_component("PlayerController").props.update(steering="vehicle", **PLAYER_CAR)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=zoom, smoothing=0.1,
                                                bg_color="#3c6e32")
    car.children.append(camera)
    return car


def make_rival(n: int, x: float, y: float, heading: float, speed: float) -> EntityData:
    """Un adversaire (``n`` : 1, 2…)."""
    car = make_car(f"Rival {n}", x, y, RIVAL_IMAGES[(n - 1) % len(RIVAL_IMAGES)], heading)
    car.add_component("RaceDriver").props.update(speed=speed, acceleration=150.0,
                                                 turn_speed=210.0, grip=0.85, caution=0.6)
    return car


def camera_zoom(window_height: int) -> float:
    """Zoom de la caméra pour une vue d'environ :data:`VIEW_HEIGHT` pixels de haut."""
    return max(1.0, round(window_height / VIEW_HEIGHT * 2) / 2)


def build_track(rows, *, laps: int = 3, heading: float = 0.0, on_finish: list | None = None,
                zoom: float = 4.0, rival_speeds=RIVAL_SPEEDS
                ) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'un circuit décrit par ``rows`` (voir le module)."""
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width, ".") for line in rows]
    height = len(rows)
    doc = TilemapDocument(width, height, TILE, TILE)
    doc.add_tileset(_tileset_ref())
    ground = doc.layers[0]
    ground.name = "Ground"
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            tile = TILES.get(ch, ROAD if ch in TRACK else GRASS)
            if tile == GRASS and (c * 7 + r * 3) % 5 == 0:
                tile = GRASS2
            ground.set(c, r, tile + 1)
    entities: list[EntityData] = []
    rivals = 0
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch in GATES:
                gx, gy, gw, gh = gate_rect(rows, c, r)
                order = GATES[ch]
                gate = EntityData.create("Finish line" if order == 0 else f"Gate {order}", gx, gy)
                gate.add_component("RaceGate").props.update(order=order, width=gw, height=gh)
                if order == 0:
                    gate.add_component("Race").props.update(
                        laps=laps, countdown=3, on_finish=list(on_finish or []))
                    for i in range(round(gw / TILE)):      # le damier en travers
                        for j in range(round(gh / TILE)):
                            ground.set(int((gx - gw / 2) // TILE) + i,
                                       int((gy - gh / 2) // TILE) + j, FINISH + 1)
                entities.append(gate)
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch == "R":
                speed = rival_speeds[rivals % len(rival_speeds)]
                rivals += 1
                entities.append(make_rival(rivals, x, y, heading, speed))
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "P":
                entities.append(make_player((c + 0.5) * TILE, (r + 0.5) * TILE, heading, zoom))
    return doc, entities


def build_scene(name: str, map_file: str, entities: list[EntityData],
                width: int, height: int) -> SceneDocument:
    """Scène d'un circuit : la carte, puis les entités."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
    doc.entities.extend(entities)
    doc.mark_saved()
    return doc


def write_track(root: Path, name: str, rows, width: int, height: int, **options) -> Path:
    """Écrit la carte ``maps/<name>.tmj`` et la scène ``scenes/<name>.scene``
    d'un circuit (options : voir :func:`build_track`) ; rend le chemin de la scène."""
    root = Path(root)
    options.setdefault("zoom", camera_zoom(height))
    tilemap, entities = build_track(rows, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    build_scene(name, map_file, entities, width, height).save(path)
    return path


def hud() -> dict:
    """Menu ``hud`` du modèle : tour, chrono, meilleur tour, place, départ."""
    return {"elements": [
        {"type": "text", "text": "Lap {tour}/{tours}   {chrono}   Best {meilleur_tour}",
         "anchor": "top_left", "x": 20, "y": 16, "size": 18},
        {"type": "text", "text": "Pos {place}/{coureurs}", "anchor": "top_right",
         "x": -20, "y": 16, "size": 22},
        {"type": "text", "text": "{depart}", "anchor": "center", "size": 64},
    ]}


def finish_menu() -> dict:
    """Menu ``finish`` du modèle : la place et les temps du joueur."""
    return {"opaque": False, "back": False, "elements": [
        {"type": "text", "text": "Finished: {place}/{coureurs}", "size": 36, "margin": 20},
        {"type": "text", "text": "Time {chrono}   Best lap {meilleur_tour}", "margin": 30},
        {"type": "button", "text": "menu.restart", "action": {"action": "restart"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ]}


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_common(root: Path) -> None:
    """Images, HUD et menu d'arrivée."""
    root = Path(root)
    write_images(root)
    _write_json(root / "menus" / "hud.json", hud())
    _write_json(root / "menus" / "finish.json", finish_menu())


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Tout ce qu'il faut à un projet Course et son premier circuit
    (:data:`STARTER_TRACK`) ; rend le chemin de la scène."""
    write_common(root)
    return write_track(root, name, STARTER_TRACK, width, height,
                       on_finish=[{"action": "wait", "seconds": 1.5},
                                  {"action": "open_menu", "menu": "finish"}])
