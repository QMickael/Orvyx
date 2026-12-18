"""Modèle de projet Tower defense : images, niveau décrit en texte, modèles
d'entités (ennemis, tours), vagues, HUD.

Les ennemis suivent la route de la carte ; le joueur construit des tours sur
les emplacements (clic : menu de construction), avec l'argent gagné en
battant les ennemis. Un ennemi arrivé au bout fait perdre une vie ; à zéro,
c'est la défaite. Après la dernière vague, la victoire.

Pur Python (ni Qt ni pyglet) : les images sont dessinées par le code
(:mod:`orvyx.core.td_art`), le niveau est une carte de
TileMapEd construite à partir d'un plan en caractères (une case de 16 px) :

=====  =====================================================================
``S``  départ de la route : les générateurs des vagues
``1``  points de passage de la route, dans l'ordre (``1`` à ``9``), en ligne
``…``  droite d'un point au suivant
``E``  bout de la route : la base à défendre
``o``  emplacement de tour
``T``  arbre (décor)
``F``  drapeau « vague suivante » (un clic appelle la vague en avance)
=====  =====================================================================

Tout le reste est de l'herbe. Les ennemis et les tours sont des modèles
d'entités (``prefabs/*.entity``) : on les modifie une fois, toutes les
copies changent. Les vagues sont des Générateurs posés au départ
(:data:`STARTER_WAVES`). L'argent (``argent``) et les vies (``vies``) de
départ sont donnés par le graphe ``logic/partie.graph``, au chargement de la
scène (donc aussi quand on recommence).
"""

from __future__ import annotations

import json
from pathlib import Path

from orvyx.core import prefab as prefab_format
from orvyx.core import td_art as art
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

#: Côté d'une case (pixels).
TILE = 16
#: Hauteur visée de la vue (pixels du monde) : voir :func:`camera_zoom`.
VIEW_HEIGHT = 180
#: Variables de partie : vies et argent (celui de l'inventaire).
LIVES, MONEY = "vies", "argent"
#: Vies et argent au départ.
START_LIVES, START_MONEY = 10, 40
#: Nom des points de la route sur la carte (« Route 1 », « Route 2 »…).
ROUTE = "Route"

#: Images écrites dans le projet.
TILESET_IMAGE = "assets/tilemaps/prairie.png"
TREE_IMAGE = "assets/sprites/arbre.png"
SPOT_IMAGE = "assets/sprites/socle.png"
BASE_IMAGE = "assets/sprites/base.png"
FLAG_IMAGE = "assets/sprites/drapeau.png"
GOBLIN_IMAGE = "assets/sprites/gobelin.png"
ORC_IMAGE = "assets/sprites/orc.png"
ARCHER_IMAGE = "assets/sprites/tour_archer.png"
ARCHER2_IMAGE = "assets/sprites/tour_archer2.png"
CANNON_IMAGE = "assets/sprites/tour_canon.png"
CANNON2_IMAGE = "assets/sprites/tour_canon2.png"
FROST_IMAGE = "assets/sprites/tour_givre.png"
FROST2_IMAGE = "assets/sprites/tour_givre2.png"
SNOW_IMAGE = "assets/sprites/flocon.png"
ARROW_IMAGE = "assets/sprites/fleche.png"
BALL_IMAGE = "assets/sprites/boulet.png"

#: Modèles d'entités écrits dans le projet.
GOBLIN = "prefabs/gobelin.entity"
ORC = "prefabs/orc.entity"
ARCHER = "prefabs/archer.entity"
ARCHER2 = "prefabs/archer2.entity"
CANNON = "prefabs/canon.entity"
CANNON2 = "prefabs/canon2.entity"
FROST = "prefabs/givre.entity"
FROST2 = "prefabs/givre2.entity"
#: Graphe qui donne les vies et l'argent de départ.
START_GRAPH = "logic/partie.graph"

#: Tuiles du tileset (indice local ; GID = indice + 1).
GRASS, GRASS2, ROAD = range(3)
TILESET_COLUMNS = 3
#: Puis les 16 bords du chemin (voir :mod:`orvyx.core.td_art`).
ROAD_EDGES = 3
TILESET_ROWS = 7

#: Petit niveau du modèle de projet (20 × 11 cases : une vue de 320 × 176).
STARTER_LEVEL = (
    "....................",
    "................o...",
    "S.....1.............",
    "........o....4.....E",
    "...o................",
    "...........o...o....",
    "T........o..........",
    "....................",
    ".T....2......3...T..",
    "..T...............FT",
    "....................",
)

#: Vagues du modèle : ``(vague, modèle, combien, intervalle, délai)``.
STARTER_WAVES = (
    (1, GOBLIN, 6, 1.2, 6.0),
    (2, GOBLIN, 8, 0.9, 8.0),
    (2, ORC, 2, 3.0, 12.0),
    (3, ORC, 5, 2.0, 8.0),
    (3, GOBLIN, 10, 0.7, 9.0),
)


# ── Images ───────────────────────────────────────────────────────────────────

def write_images(root: Path) -> None:
    """Écrit les images du modèle dans ``root`` (dessinées par :mod:`orvyx.core.td_art`)."""
    root = Path(root)
    art.tileset(TILESET_COLUMNS).save(root / TILESET_IMAGE)
    art.tree().save(root / TREE_IMAGE)
    art.spot().save(root / SPOT_IMAGE)
    art.base().save(root / BASE_IMAGE)
    art.flag().save(root / FLAG_IMAGE)
    art.creature("#6ab84a", 10).save(root / GOBLIN_IMAGE)
    art.creature("#7a9a4a", 14, tusks=True, helmet=True).save(root / ORC_IMAGE)
    art.tower("archer", "#3a6ad8").save(root / ARCHER_IMAGE)
    art.tower("archer", "#3a6ad8", 2).save(root / ARCHER2_IMAGE)
    art.tower("cannon", "#c84444").save(root / CANNON_IMAGE)
    art.tower("cannon", "#8a46c8", 2).save(root / CANNON2_IMAGE)
    art.tower("frost", "#7ad0f8").save(root / FROST_IMAGE)
    art.tower("frost", "#d8f4ff", 2).save(root / FROST2_IMAGE)
    art.arrow().save(root / ARROW_IMAGE)
    art.ball().save(root / BALL_IMAGE)
    art.snowflake().save(root / SNOW_IMAGE)


# ── Modèles d'entités ───────────────────────────────────────────────────────

def defeat_actions() -> list:
    """Actions d'un ennemi arrivé au bout : une vie de moins ; à zéro, la défaite."""
    return [{"action": "add", "var": LIVES, "value": -1},
            {"if": {"if": LIVES, "eq": 0},
             "then": [{"action": "open_menu", "menu": "defeat"}]}]


def make_enemy(name: str, image: str, size: int, life: int, speed: float,
               bounty: int) -> EntityData:
    """Un ennemi qui suit la route ; vaincu, il rapporte ``bounty`` pièces."""
    enemy = EntityData.create(name, 0, 0)
    enemy.tags = ["enemy"]
    enemy.add_component("Sprite").props["asset"] = image
    enemy.add_component("BoxCollider").props.update(width=size - 2.0, height=size - 2.0,
                                                    is_sensor=True)
    enemy.add_component("Health").props.update(
        maximum=life, current=life, invulnerable=0.0, blink=True, death_effect="smoke",
        on_death=[{"action": "add", "var": MONEY, "value": bounty}])
    enemy.add_component("Mover").props.update(path=ROUTE, speed=speed, pause=0.0, loop="remove",
                                              on_end=defeat_actions())
    return enemy


def make_tower(name: str, image: str, cost: int, upgrade: str, *, bullet: str, damage: int,
               reach: float, cooldown: float, speed: float, priority: str = "first",
               size: float = 4.0, slow: tuple[float, float] | None = None) -> EntityData:
    """Une tour : son prix, son amélioration, son tir (portée ``reach``) ;
    ``slow`` : ``(force, durée)`` du ralenti donné à qui est touché (givre)."""
    tower = EntityData.create(name, 0, 0)
    tower.add_component("Sprite").props["asset"] = image
    tower.add_component("Tower").props.update(cost=cost, upgrade=upgrade, sell=60, size=16.0)
    tower.add_component("Shooter").props.update(
        fire="auto", target="enemies", aim=True, range=reach, priority=priority, amount=damage,
        bullet=bullet, size=size, speed=speed, cooldown=cooldown, delay=0.0, offset_y=-4.0,
        life=reach / speed + 0.3, walls=False, effect="sparkles")
    if slow is not None:
        tower.add_component("Afflict").props.update(kind="slow", strength=slow[0],
                                                    duration=slow[1])
    return tower


def prefabs() -> dict[str, EntityData]:
    """Les modèles d'entités du modèle de projet, par chemin."""
    return {
        GOBLIN: make_enemy("Goblin", GOBLIN_IMAGE, 10, 3, 32.0, 3),
        ORC: make_enemy("Orc", ORC_IMAGE, 14, 10, 20.0, 6),
        ARCHER: make_tower("Archer", ARCHER_IMAGE, 15, ARCHER2, bullet=ARROW_IMAGE, damage=1,
                           reach=56.0, cooldown=0.6, speed=220.0),
        ARCHER2: make_tower("Archer II", ARCHER2_IMAGE, 20, "", bullet=ARROW_IMAGE, damage=2,
                            reach=64.0, cooldown=0.45, speed=240.0),
        CANNON: make_tower("Cannon", CANNON_IMAGE, 25, CANNON2, bullet=BALL_IMAGE, damage=3,
                           reach=48.0, cooldown=1.4, speed=160.0, priority="strongest", size=6.0),
        CANNON2: make_tower("Cannon II", CANNON2_IMAGE, 30, "", bullet=BALL_IMAGE, damage=5,
                            reach=56.0, cooldown=1.2, speed=170.0, priority="strongest",
                            size=6.0),
        FROST: make_tower("Frost", FROST_IMAGE, 20, FROST2, bullet=SNOW_IMAGE, damage=1,
                          reach=52.0, cooldown=1.0, speed=180.0, size=5.0, slow=(0.4, 2.0)),
        FROST2: make_tower("Frost II", FROST2_IMAGE, 20, "", bullet=SNOW_IMAGE, damage=1,
                           reach=60.0, cooldown=0.8, speed=190.0, size=5.0, slow=(0.6, 3.0)),
    }


def write_prefabs(root: Path) -> None:
    """Écrit les modèles d'entités (:func:`prefabs`) dans ``root``."""
    for path, entity in prefabs().items():
        target = Path(root) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        prefab_format.save(entity, target)


def start_graph(lives: int = START_LIVES, money: int = START_MONEY) -> dict:
    """Graphe ``logic/partie.graph`` : au chargement de la scène, les vies et l'argent."""
    return {"format": "orvyx.graph", "version": 1,
            "nodes": [
                {"id": "start", "type": "event", "x": 0, "y": 0, "params": {"event": "start"}},
                {"id": "lives", "type": "action", "x": 220, "y": 0,
                 "params": {"action": "set", "var": LIVES, "value": lives}},
                {"id": "money", "type": "action", "x": 440, "y": 0,
                 "params": {"action": "set", "var": MONEY, "value": money}}],
            "links": [{"from": "start", "out": "out", "to": "lives", "in": "in"},
                      {"from": "lives", "out": "out", "to": "money", "in": "in"}],
            "comments": []}


# ── Niveau ───────────────────────────────────────────────────────────────────

def _route(rows: list[str]) -> list[tuple[int, int]]:
    """Cases de la route dans l'ordre : départ, points 1 à 9, bout."""
    marks: dict[str, tuple[int, int]] = {}
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            if ch == "S" or ch == "E" or ch.isdigit():
                marks[ch] = (c, r)
    order = ["S", *sorted(k for k in marks if k.isdigit()), "E"]
    missing = [k for k in ("S", "E") if k not in marks]
    if missing:
        raise ValueError(f"le plan n'a pas de {' ni de '.join(missing)}")
    return [marks[k] for k in order]


def _road_cells(points: list[tuple[int, int]]) -> set[tuple[int, int]]:
    cells = set()
    for (c0, r0), (c1, r1) in zip(points, points[1:]):
        if c0 != c1 and r0 != r1:
            raise ValueError(f"la route va en diagonale de {(c0, r0)} à {(c1, r1)}")
        for c in range(min(c0, c1), max(c0, c1) + 1):
            for r in range(min(r0, r1), max(r0, r1) + 1):
                cells.add((c, r))
    return cells


def make_spot(x: float, y: float, name: str) -> EntityData:
    """Un emplacement de tour : l'archer, le canon ou le givre (qui ralentit)."""
    spot = EntityData.create(name, x, y)
    spot.add_component("Sprite").props["asset"] = SPOT_IMAGE
    spot.add_component("BuildSpot").props.update(tower_1=ARCHER, tower_2=CANNON, tower_3=FROST,
                                                 size=16.0)
    return spot


def make_spawner(x: float, y: float, wave: int, prefab: str, count: int, interval: float,
                 delay: float, name: str, on_done: list | None = None) -> EntityData:
    """Un générateur d'une vague, au départ de la route."""
    spawner = EntityData.create(name, x, y)
    spawner.add_component("Spawner").props.update(
        prefab=prefab, wave=wave, count=count, interval=interval, delay=delay,
        on_done=list(on_done or []))
    return spawner


def camera_zoom(window_height: int) -> float:
    """Zoom de la caméra (un entier : pixels nets) : la vue fait à peu près
    :data:`VIEW_HEIGHT` de haut."""
    return float(max(1, round(window_height / VIEW_HEIGHT)))


def build_level(rows, *, waves=STARTER_WAVES, victory: list | None = None,
                zoom: float = 2.0) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'un niveau décrit par ``rows`` (voir le module).

    Args:
        waves: ``(vague, modèle, combien, intervalle, délai)`` des générateurs.
        victory: actions quand la dernière vague est finie (les générateurs de
            la dernière vague les font si c'est fini : test ``waves_done``).
        zoom: zoom de la caméra.

    Returns:
        ``(carte, entités)``.
    """
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width, ".") for line in rows]
    height = len(rows)
    route = _route(rows)
    road = _road_cells(route)
    doc = TilemapDocument(width, height, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "prairie", f"../{TILESET_IMAGE}", TILE, TILE,
                               image_width=TILE * TILESET_COLUMNS,
                               image_height=TILE * TILESET_ROWS))
    ground = doc.layers[0]
    ground.name = "Ground"
    paths = doc.add_object_layer("Paths")
    for r in range(height):
        for c in range(width):
            tile = ROAD if (c, r) in road else (GRASS2 if (c * 7 + r * 3) % 5 == 0 else GRASS)
            if tile == ROAD:                                 # l'herbe déborde sur les bords
                mask = 0
                for bit, (dc, dr) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))):
                    cc, rr = c + dc, r + dr
                    if 0 <= cc < width and 0 <= rr < height and (cc, rr) not in road:
                        mask |= bit
                tile = ROAD_EDGES + mask if mask else ROAD
            ground.set(c, r, tile + 1)
    for i, (c, r) in enumerate(route[1:], 1):
        paths.add_object(TilemapObject(0, f"{ROUTE} {i}", "point", (c + 0.5) * TILE,
                                       (r + 0.5) * TILE))
    entities: list[EntityData] = []
    counts: dict[str, int] = {}

    def named(base: str) -> str:
        counts[base] = counts.get(base, 0) + 1
        return f"{base} {counts[base]}"

    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch == "o":
                entities.append(make_spot(x, y, named("Tower spot")))
            elif ch == "T":
                tree = EntityData.create(named("Tree"), x, y)
                tree.add_component("Sprite").props["asset"] = TREE_IMAGE
                entities.append(tree)
            elif ch == "F":
                flag = EntityData.create("Next wave", x, y)
                flag.add_component("Sprite").props["asset"] = FLAG_IMAGE
                flag.add_component("Clickable").props.update(on_click=[{"action": "wave"}],
                                                             size=16.0)
                entities.append(flag)
    end_c, end_r = route[-1]
    base = EntityData.create("Base", (end_c + 0.5) * TILE, (end_r + 0.5) * TILE)
    base.add_component("Sprite").props["asset"] = BASE_IMAGE
    base.add_component("Logic").props["graph"] = START_GRAPH
    entities.append(base)
    start_c, start_r = route[0]
    sx, sy = (start_c + 0.5) * TILE, (start_r + 0.5) * TILE
    last = max((w[0] for w in waves), default=0)
    done = [{"if": {"check": "waves_done"}, "then": list(victory)}] if victory else []
    for wave, prefab, count, interval, delay in waves:
        stem = Path(prefab).stem.capitalize()
        entities.append(make_spawner(sx, sy, wave, prefab, count, interval, delay,
                                     named(f"Wave {wave} {stem}"),
                                     done if wave == last else None))
    camera = EntityData.create("Camera", width * TILE / 2, height * TILE / 2)
    camera.add_component("Camera").props.update(is_main=True, zoom=zoom, smoothing=0.0,
                                                bg_color="#2e4a2a")
    entities.append(camera)
    return doc, entities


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
    options.setdefault("zoom", camera_zoom(height))
    tilemap, entities = build_level(rows, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    build_scene(name, map_file, entities, width, height).save(path)
    return path


def hud() -> dict:
    """Menu ``hud`` du modèle : vies, argent, vague."""
    return {"elements": [
        {"type": "text", "text": "Lives {vies}   Gold {argent}   Wave {vague}/{vagues}",
         "anchor": "top_left", "x": 20, "y": 20, "size": 18},
    ]}


def victory_menu() -> dict:
    """Menu ``victory`` du modèle."""
    return {"opaque": False, "back": False, "elements": [
        {"type": "text", "text": "Victory!", "size": 36, "margin": 30},
        {"type": "button", "text": "menu.restart", "action": {"action": "restart"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ]}


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_common(root: Path, *, lives: int = START_LIVES, money: int = START_MONEY) -> None:
    """Images, modèles d'entités, graphe de départ, HUD et menu de victoire."""
    root = Path(root)
    write_images(root)
    write_prefabs(root)
    _write_json(root / START_GRAPH, start_graph(lives, money))
    _write_json(root / "menus" / "hud.json", hud())
    _write_json(root / "menus" / "victory.json", victory_menu())


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Tout ce qu'il faut à un projet Tower defense et son premier niveau
    (:data:`STARTER_LEVEL`) ; rend le chemin de la scène."""
    write_common(root)
    return write_level(root, name, STARTER_LEVEL, width, height,
                       victory=[{"action": "wait", "seconds": 1.0},
                                {"action": "open_menu", "menu": "victory"}])
