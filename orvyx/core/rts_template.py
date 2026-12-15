"""Modèle de projet Stratégie : un jeu de stratégie en temps réel, sans script.

Chaque camp part d'un forum (il reçoit toutes les ressources et forme des
villageois), de quelques villageois et d'un milicien. Les villageois
récoltent (arbres, buissons de baies, or, pierre, fermes) et construisent
maisons, fermes, entrepôt, caserne, camp de tir et tour de guet ; la caserne forme
des miliciens, le camp de tir des archers. Le camp 2 est mené par l'IA. Le
camp qui n'a plus ni unité ni bâtiment a perdu.

Pur Python (ni Qt ni pyglet) : les images sont dessinées pixel par pixel
(:func:`~orvyx.core.parallax.write_png`), chaque camp a les siennes (sa
couleur) ; la carte est décrite en caractères, une case de 16 px :

=====  =====================================================================
``.``  herbe
``~``  eau (infranchissable)
``T``  arbre (bois)
``B``  buisson de baies (nourriture)
``G``  or
``P``  pierre
``1``  forum du camp 1 (le joueur), ``2`` à ``4`` : ceux des adversaires
=====  =====================================================================

Les unités et les bâtiments sont des modèles d'entités
(``prefabs/<camp>/*.entity``) : on les modifie une fois, toutes les copies
changent.
"""

from __future__ import annotations

import json
from pathlib import Path

from orvyx.core import parallax
from orvyx.core import prefab as prefab_format
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef

#: Côté d'une case (pixels).
TILE = 16
#: Hauteur visée de la vue (pixels du monde) : voir :func:`camera_zoom`.
VIEW_HEIGHT = 270
#: Couleurs des camps (de :mod:`orvyx.runtime.camps`, repris ici : pur Python).
CAMP_COLORS = ((70, 140, 255), (230, 60, 60), (80, 200, 90), (240, 200, 50))
#: Réserves de départ de chaque camp.
START = {"food": 200, "wood": 200, "gold": 100, "stone": 150}
#: Difficulté de l'IA des adversaires par défaut.
DEFAULT_AI = "normal"

#: Images communes.
TILESET_IMAGE = "assets/tilemaps/terres.png"
TREE_IMAGE = "assets/sprites/arbre.png"
BUSH_IMAGE = "assets/sprites/baies.png"
GOLD_IMAGE = "assets/sprites/or.png"
STONE_IMAGE = "assets/sprites/pierre.png"
ARROW_IMAGE = "assets/sprites/fleche.png"

#: Unités et bâtiments : nom du fichier (image et modèle d'entité).
UNITS = ("villageois", "milicien", "archer")
BUILDINGS = ("forum", "maison", "ferme", "entrepot", "caserne", "camp_de_tir", "tour")
#: Ce que construisent les villageois (``build_1`` à ``build_6``).
VILLAGER_BUILDS = ("maison", "ferme", "entrepot", "caserne", "camp_de_tir", "tour")

#: Tuiles du tileset (indice local ; GID = indice + 1).
GRASS, GRASS2, WATER = range(3)
TILESET_COLUMNS = 3

#: Carte du modèle de projet (40 × 26 cases).
STARTER_MAP = (
    "........................................",
    ".TTTT..............................TTTT.",
    ".TTT......B.................B.......TTT.",
    ".TT..........................P.......TT.",
    ".T.....1..........~~~~~.........G.....T.",
    "..................~~~~~.................",
    "......B.....P.....~~~~~.......B.........",
    "..G...............~~~~~.................",
    "....TT.............~~~..........TT......",
    "....TTT........................TTT......",
    "...............TTT......................",
    "........................................",
    "........G.............TT......P.........",
    "....................TTTTT...............",
    "...P....................................",
    "..........TTT................G..........",
    "........................................",
    "......TTT................~~~~~....TT....",
    "..B......................~~~~~..........",
    ".........G...............~~~~~......B...",
    ".T.......................~~~~~.....2...T",
    ".TT...........P.....................TT..",
    ".TTT.........................B.....TTT..",
    ".TTTT..............................TTTT.",
    "........................................",
    "........................................",
)


def prefab_path(camp: int, name: str) -> str:
    """Modèle d'entité ``name`` du camp ``camp`` (``prefabs/2/caserne.entity``)."""
    return f"prefabs/{camp}/{name}.entity"


def image_path(camp: int, name: str) -> str:
    """Image ``name`` du camp ``camp``."""
    return f"assets/sprites/{camp}/{name}.png"


# ── Images ───────────────────────────────────────────────────────────────────

_CLEAR = (0, 0, 0, 0)


def _shade(color: tuple[int, int, int], k: float) -> tuple[int, int, int, int]:
    return (*(max(0, min(255, round(c * k))) for c in color), 255)


def _tileset(x: int, y: int) -> tuple[int, int, int, int]:
    tile, px = divmod(x, TILE)
    if tile == WATER:
        wave = (px + y * 2) % 9 == 0
        return (90, 150, 210, 255) if wave else (50, 105, 170, 255)
    n = (px * 31 + y * 17 + tile * 7 + (px * y) % 3) % 7
    if tile == GRASS2 and n == 0:
        return 130, 175, 80, 255
    return 78 + n * 3, 138 + n * 4, 62 + n * 2, 255


def _tree(x: int, y: int) -> tuple[int, int, int, int]:
    if 7 <= x <= 8 and y >= 12:
        return 100, 70, 40, 255
    width = (y + 1) * 0.55
    if y <= 13 and abs(x - 7.5) <= width:
        return (25, 85, 40, 255) if (x + y) % 4 else (40, 110, 55, 255)
    return _CLEAR


def _bush(x: int, y: int) -> tuple[int, int, int, int]:
    if (x - 5.5) ** 2 + (y - 6) ** 2 <= 25:
        if (x * 3 + y * 5) % 7 == 0:
            return 210, 40, 70, 255                                  # baies
        return 50, 120, 50, 255
    return _CLEAR


def _rocks(color: tuple[int, int, int], fleck: tuple[int, int, int] | None):
    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        inside = ((x - 5) ** 2 + (y - 9) ** 2 <= 20 or (x - 10) ** 2 + (y - 8) ** 2 <= 22
                  or (x - 8) ** 2 + (y - 12) ** 2 <= 14)
        if not inside:
            return _CLEAR
        if fleck is not None and (x * 7 + y * 3) % 6 == 0:
            return (*fleck, 255)
        return _shade(color, 0.8 if (x + y) % 5 == 0 else 1.0)
    return pixel


def _arrow(x: int, y: int) -> tuple[int, int, int, int]:
    if y == 1:
        return (230, 230, 220, 255) if x >= 5 else (150, 110, 60, 255)
    return (230, 230, 220, 255) if x == 6 else _CLEAR


def _person(color: tuple[int, int, int], kind: str):
    """Un petit personnage de face : tunique de la couleur du camp."""
    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        if (x - 5.5) ** 2 + (y - 2.5) ** 2 <= 5:
            if kind == "milicien" and y <= 2:
                return 150, 150, 160, 255                             # casque
            return 235, 195, 160, 255                                 # tête
        if 3 <= x <= 8 and 5 <= y <= 10:
            return _shade(color, 0.85 if x in (3, 8) else 1.0)        # tunique
        if y >= 11 and x in (4, 7):
            return 80, 60, 40, 255                                    # jambes
        if kind == "villageois" and x == 10 and 3 <= y <= 9:
            return 140, 100, 60, 255                                  # manche d'outil
        if kind == "milicien" and x == 10 and 1 <= y <= 9:
            return 200, 200, 210, 255                                 # épée
        if kind == "archer" and (x - 10) ** 2 + (y - 6) ** 2 in (9, 10) and x >= 9:
            return 140, 100, 60, 255                                  # arc
        return _CLEAR
    return pixel


def _building(color: tuple[int, int, int], size: int, kind: str):
    """Un bâtiment vu de face, toit de la couleur du camp."""
    roof_h = size * 2 // 5

    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        mid = (size - 1) / 2
        if kind == "ferme":                                             # sillons, clôture
            if x in (0, size - 1) or y in (0, size - 1):
                return _shade(color, 0.9) if (x + y) % 3 else (120, 85, 55, 255)
            if y % 4 == 1:
                return 110, 80, 45, 255
            return (200, 180, 80, 255) if (x * 5 + y) % 7 else (150, 160, 60, 255)
        if kind == "tour":
            if y < 5 and x % 4 in (0, 1) and 3 <= x <= size - 4:
                return 140, 135, 125, 255
            if 3 <= x <= size - 4 and y >= 5:
                if x == size // 2 and y >= size - 7:
                    return 60, 40, 30, 255
                return (165, 160, 150, 255) if (x + y) % 5 else (140, 135, 125, 255)
            if y < 5 and 2 <= x <= size - 3 and y == 4:
                return _shade(color, 1.0)
            return _CLEAR
        if y < roof_h:
            if abs(x - mid) <= (y + 1) * (size / 2) / roof_h:
                return _shade(color, 0.75 if (x + y) % 6 == 0 else 1.0)
            return _CLEAR
        if 1 <= x <= size - 2:
            door = abs(x - mid) <= max(2, size // 8) and y >= size - max(5, size // 3)
            if door:
                return 70, 45, 30, 255
            if kind == "forum" and y == roof_h + 3 and x % 6 in (2, 3):
                return 60, 80, 110, 255                                 # fenêtres
            if kind == "entrepot" and (y - roof_h) % 5 == 0:
                return 120, 85, 55, 255
            wall = (205, 185, 150) if kind in ("maison", "entrepot") else (175, 170, 160)
            return _shade(wall, 0.85 if (x * 3 + y) % 11 == 0 else 1.0)
        return _CLEAR
    return pixel


#: Taille des bâtiments (côté, en pixels).
BUILDING_SIZES = {"forum": 48, "maison": 32, "ferme": 32, "entrepot": 32,
                  "caserne": 40, "camp_de_tir": 40, "tour": 24}
#: Nourriture d'une ferme (puis on la reconstruit).
FARM_FOOD = 250
#: Taille des unités (largeur, hauteur).
UNIT_SIZE = (12, 14)


def write_images(root: Path, camp_count: int = 2) -> None:
    """Écrit les images du modèle : terrain, gisements, et celles de chaque camp."""
    root = Path(root)
    parallax.write_png(root / TILESET_IMAGE, TILE * TILESET_COLUMNS, TILE, _tileset)
    parallax.write_png(root / TREE_IMAGE, 16, 16, _tree)
    parallax.write_png(root / BUSH_IMAGE, 12, 12, _bush)
    parallax.write_png(root / GOLD_IMAGE, 16, 16, _rocks((120, 110, 90), (250, 210, 60)))
    parallax.write_png(root / STONE_IMAGE, 16, 16, _rocks((165, 165, 170), None))
    parallax.write_png(root / ARROW_IMAGE, 8, 3, _arrow)
    for camp in range(1, camp_count + 1):
        color = CAMP_COLORS[(camp - 1) % len(CAMP_COLORS)]
        for name in UNITS:
            parallax.write_png(root / image_path(camp, name), *UNIT_SIZE, _person(color, name))
        for name, size in BUILDING_SIZES.items():
            parallax.write_png(root / image_path(camp, name), size, size,
                               _building(color, size, name))


# ── Modèles d'entités ───────────────────────────────────────────────────────

def _health(entity: EntityData, life: int, *, points: int = 0) -> None:
    entity.add_component("Health").props.update(
        maximum=life, current=life, invulnerable=0.0, blink=False, death_effect="dust",
        points=points)


def make_unit(camp: int, name: str) -> EntityData:
    """Une unité du camp ``camp`` : villageois, milicien ou archer."""
    label = {"villageois": "Villager", "milicien": "Militia", "archer": "Archer"}[name]
    unit = EntityData.create(label, 0, 0)
    unit.add_component("Sprite").props["asset"] = image_path(camp, name)
    unit.add_component("BoxCollider").props.update(width=10.0, height=12.0, is_sensor=True)
    stats = {
        "villageois": dict(life=25, speed=45.0, sight=100.0, cost={"cost_food": 50}, time=8.0),
        "milicien": dict(life=60, speed=40.0, sight=110.0,
                         cost={"cost_food": 60, "cost_gold": 20}, time=10.0),
        "archer": dict(life=35, speed=42.0, sight=140.0,
                       cost={"cost_wood": 25, "cost_gold": 45}, time=11.0),
    }[name]
    unit.add_component("Unit").props.update(camp=camp, speed=stats["speed"], sight=stats["sight"],
                                            size=12.0, time=stats["time"], population=1,
                                            **stats["cost"])
    _health(unit, stats["life"], points=0 if camp == 1 else 10)
    if name == "villageois":
        unit.add_component("Attack").props.update(target="foes", amount=1, range=6.0,
                                                  width=12.0, cooldown=1.0, knockback=0.0,
                                                  stun=0.0)
        unit.add_component("Worker").props.update(
            capacity=10, gather_rate=0.8, build_rate=1.0,
            **{f"build_{i}": prefab_path(camp, b) for i, b in enumerate(VILLAGER_BUILDS, 1)})
    elif name == "milicien":
        unit.add_component("Attack").props.update(target="foes", amount=6, range=8.0,
                                                  width=14.0, cooldown=1.0, knockback=0.0,
                                                  stun=0.0, effect="sparkles")
    else:
        unit.add_component("Shooter").props.update(
            fire="actions", target="foes", aim=True, range=110.0, amount=4, bullet=ARROW_IMAGE,
            size=3.0, speed=220.0, cooldown=1.4, delay=0.0, life=0.8, walls=False,
            effect="sparkles")
    return unit


def make_building(camp: int, name: str) -> EntityData:
    """Un bâtiment du camp ``camp``."""
    label = {"forum": "Town center", "maison": "House", "entrepot": "Storehouse",
             "ferme": "Farm", "caserne": "Barracks", "camp_de_tir": "Archery range",
             "tour": "Watch tower"}[name]
    size = BUILDING_SIZES[name]
    building = EntityData.create(label, 0, 0)
    building.add_component("Sprite").props["asset"] = image_path(camp, name)
    building.add_component("BoxCollider").props.update(width=float(size), height=float(size),
                                                       is_sensor=True)
    stats = {
        "forum": dict(life=600, cost={"cost_wood": 275, "cost_stone": 100}, time=60.0,
                      population=5, sight=192.0, drops=("food", "wood", "gold", "stone"),
                      units=("villageois",)),
        "maison": dict(life=150, cost={"cost_wood": 30}, time=12.0, population=5),
        "ferme": dict(life=100, cost={"cost_wood": 60}, time=10.0),
        "entrepot": dict(life=200, cost={"cost_wood": 100}, time=15.0,
                         drops=("food", "wood", "gold", "stone")),
        "caserne": dict(life=350, cost={"cost_wood": 175}, time=25.0, units=("milicien",)),
        "camp_de_tir": dict(life=350, cost={"cost_wood": 175}, time=25.0, units=("archer",)),
        "tour": dict(life=300, cost={"cost_wood": 50, "cost_stone": 100}, time=30.0,
                     sight=160.0),
    }[name]
    props = building.add_component("Building").props
    props.update(camp=camp, time=stats["time"], population=stats.get("population", 0),
                 sight=stats.get("sight", 128.0), **stats["cost"])
    for resource in stats.get("drops", ()):
        props[f"drop_{resource}"] = True
    for i, unit in enumerate(stats.get("units", ()), 1):
        props[f"unit_{i}"] = prefab_path(camp, unit)
    _health(building, stats["life"], points=0 if camp == 1 else 50)
    if name == "ferme":                                   # un gisement de nourriture
        building.add_component("Deposit").props.update(resource="food", amount=FARM_FOOD,
                                                       size=float(size))
    if name in ("forum", "tour"):
        building.add_component("Shooter").props.update(
            fire="auto", target="foes", aim=True, range=120.0, amount=3 if name == "forum" else 4,
            bullet=ARROW_IMAGE, size=3.0, speed=220.0, cooldown=2.0 if name == "forum" else 1.5,
            delay=0.0, life=0.8, walls=False, effect="sparkles")
    return building


def make_deposit(name: str, image: str, resource: str, amount: int, size: float) -> EntityData:
    """Un gisement : arbre, buisson, or, pierre."""
    deposit = EntityData.create(name, 0, 0)
    deposit.add_component("Sprite").props["asset"] = image
    deposit.add_component("Deposit").props.update(resource=resource, amount=amount, size=size)
    return deposit


def prefabs(camp_count: int = 2) -> dict[str, EntityData]:
    """Les modèles d'entités du modèle de projet, par chemin."""
    found = {}
    for camp in range(1, camp_count + 1):
        for name in UNITS:
            found[prefab_path(camp, name)] = make_unit(camp, name)
        for name in BUILDINGS:
            found[prefab_path(camp, name)] = make_building(camp, name)
    return found


def write_prefabs(root: Path, camp_count: int = 2) -> None:
    """Écrit les modèles d'entités (:func:`prefabs`) dans ``root``."""
    for path, entity in prefabs(camp_count).items():
        target = Path(root) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        prefab_format.save(entity, target)


# ── Carte ───────────────────────────────────────────────────────────────────

def make_camp(camp: int, ai: str = DEFAULT_AI, **stocks) -> EntityData:
    """Réglages d'un camp : réserves de départ, et l'IA qui le mène (sauf le joueur)."""
    entity = EntityData.create(f"Camp {camp}", 0, 0)
    values = {**START, **stocks}
    entity.add_component("Camp").props.update(camp=camp, ai="none" if camp == 1 else ai,
                                              max_population=75, **values)
    return entity


def camera_zoom(window_height: int) -> float:
    """Zoom de la caméra (un entier : pixels nets) : la vue fait à peu près
    :data:`VIEW_HEIGHT` de haut."""
    return float(max(1, round(window_height / VIEW_HEIGHT)))


def _water_runs(rows: list[str]) -> list[tuple[int, int, int]]:
    """Bandes d'eau ``(colonne, ligne, longueur)``, ligne par ligne."""
    runs = []
    for r, line in enumerate(rows):
        c = 0
        while c < len(line):
            if line[c] == "~":
                start = c
                while c < len(line) and line[c] == "~":
                    c += 1
                runs.append((start, r, c - start))
            else:
                c += 1
    return runs


def build_level(rows, *, ais: dict[int, str] | None = None, zoom: float = 2.0,
                stocks: dict[int, dict] | None = None) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'une partie décrite par ``rows`` (voir le module).

    Args:
        ais: difficulté de l'IA de chaque adversaire (par défaut :data:`DEFAULT_AI`).
        zoom: zoom de la caméra.
        stocks: réserves de départ de certains camps (par défaut :data:`START`).

    Returns:
        ``(carte, entités)``.
    """
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width, ".") for line in rows]
    height = len(rows)
    doc = TilemapDocument(width, height, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "terres", f"../{TILESET_IMAGE}", TILE, TILE,
                               image_width=TILE * TILESET_COLUMNS, image_height=TILE))
    ground = doc.layers[0]
    ground.name = "Ground"
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            tile = WATER if ch == "~" else (GRASS2 if (c * 7 + r * 3) % 5 == 0 else GRASS)
            ground.set(c, r, tile + 1)
    walls = doc.add_object_layer("Collisions")
    for i, (c, r, length) in enumerate(_water_runs(rows), 1):
        walls.add_object(TilemapObject(i, f"Water {i}", "rect", c * TILE, r * TILE,
                                       length * TILE, TILE))
    entities: list[EntityData] = []
    counts: dict[str, int] = {}

    def named(base: str) -> str:
        counts[base] = counts.get(base, 0) + 1
        return f"{base} {counts[base]}"

    deposits = {"T": ("Tree", TREE_IMAGE, "wood", 100, 14.0),
                "B": ("Berry bush", BUSH_IMAGE, "food", 150, 12.0),
                "G": ("Gold", GOLD_IMAGE, "gold", 800, 16.0),
                "P": ("Stone", STONE_IMAGE, "stone", 400, 16.0)}
    starts: dict[int, tuple[float, float]] = {}
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch in deposits:
                name, image, resource, amount, size = deposits[ch]
                deposit = make_deposit(named(name), image, resource, amount, size)
                deposit.x, deposit.y = x, y
                deposit.get_component("Transform").props.update(x=x, y=y)
                entities.append(deposit)
            elif ch.isdigit() and 1 <= int(ch) <= len(CAMP_COLORS):
                starts[int(ch)] = (c * TILE + TILE, r * TILE + TILE)   # coin d'une case : 48 px alignés
    if 1 not in starts:
        raise ValueError("la carte n'a pas de forum du joueur (1)")
    for camp, (x, y) in sorted(starts.items()):
        entities.append(make_camp(camp, (ais or {}).get(camp, DEFAULT_AI),
                                  **(stocks or {}).get(camp, {})))
        entities.extend(_starting_entities(camp, x, y))
    cx, cy = starts[1]
    camera = EntityData.create("Camera", cx, cy)
    camera.add_component("Camera").props.update(is_main=True, zoom=zoom, smoothing=0.0,
                                                bg_color="#3c6a35", free=True, minimap=True,
                                                fog=True)
    entities.append(camera)
    return doc, entities


def _starting_entities(camp: int, x: float, y: float) -> list[EntityData]:
    """Le forum d'un camp, trois villageois et un milicien devant."""
    placed = []
    forum = prefab_format.instantiate(make_building(camp, "forum"), x, y,
                                      f"Town center {camp}")
    forum.prefab = prefab_path(camp, "forum")
    placed.append(forum)
    for i, (dx, dy) in enumerate(((-20, 40), (0, 40), (20, 40))):
        villager = prefab_format.instantiate(make_unit(camp, "villageois"), x + dx, y + dy,
                                             f"Villager {camp}.{i + 1}")
        villager.prefab = prefab_path(camp, "villageois")
        placed.append(villager)
    militia = prefab_format.instantiate(make_unit(camp, "milicien"), x + 40, y + 20,
                                        f"Militia {camp}")
    militia.prefab = prefab_path(camp, "milicien")
    placed.append(militia)
    return placed


def build_scene(name: str, map_file: str, entities: list[EntityData],
                width: int, height: int) -> SceneDocument:
    """Scène d'une partie : la carte, puis les entités."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = map_file
    doc.entities.append(carte)
    doc.entities.extend(entities)
    doc.mark_saved()
    return doc


def write_level(root: Path, name: str, rows, width: int, height: int, **options) -> Path:
    """Écrit la carte ``maps/<name>.tmj`` et la scène ``scenes/<name>.scene``
    d'une partie (options : voir :func:`build_level`) ; rend le chemin de la scène."""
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
    """Menu ``hud`` du modèle : les réserves et la population."""
    return {"elements": [
        {"type": "text", "anchor": "top_left", "x": 16, "y": 12, "size": 16,
         "text": "Food {nourriture}   Wood {bois}   Gold {or}   Stone {pierre}   "
                 "Population {population}/{population_max}"},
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


def write_common(root: Path, camp_count: int = 2) -> None:
    """Images, modèles d'entités, HUD et menu de victoire."""
    root = Path(root)
    write_images(root, camp_count)
    write_prefabs(root, camp_count)
    _write_json(root / "menus" / "hud.json", hud())
    _write_json(root / "menus" / "victory.json", victory_menu())


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Tout ce qu'il faut à un projet Stratégie et sa première partie
    (:data:`STARTER_MAP`) ; rend le chemin de la scène."""
    write_common(root)
    return write_level(root, name, STARTER_MAP, width, height)
