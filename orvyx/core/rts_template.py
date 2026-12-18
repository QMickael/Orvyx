"""Modèle de projet Stratégie : un jeu de stratégie en temps réel, sans script.

Chaque camp part d'un forum (il reçoit toutes les ressources et forme des
villageois), de quelques villageois et d'un milicien. Les villageois
récoltent (arbres, buissons de baies, or, pierre, fermes) et construisent
maisons, fermes, entrepôt, caserne, camp de tir, tour de guet, église, atelier de
siège, forge, palissade et porte ; la caserne forme des miliciens, le camp de tir
des archers, l'église des moines (ils soignent), l'atelier des catapultes (dégâts
de zone, quatre fois plus aux bâtiments), le port (sur la rive) des bateaux de
pêche et des galères ; la forge, l'église et le forum recherchent des
technologies (attaque, portée, armure, soins, brouette). « F » sur la carte :
des poissons, dans l'eau. Le camp 2 est mené par l'IA. Le
camp qui n'a plus ni unité ni bâtiment a perdu.

Pur Python (ni Qt ni pyglet) : les images sont dessinées par le code
(:mod:`orvyx.core.rts_art`), chaque camp a les siennes (sa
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

from orvyx.core import prefab as prefab_format
from orvyx.core import rts_art as art
from orvyx.core import sfx, solid_tiles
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
BALL_IMAGE = "assets/sprites/boulet.png"
FISH_IMAGE = "assets/sprites/poissons.png"


def sound_path(name: str) -> str:
    """Bruitage ``name`` du modèle (voir :data:`orvyx.core.sfx.RECIPES`)."""
    return f"assets/sounds/{name}.wav"


#: Bruitage de la récolte de chaque ressource (les poissons : éclaboussure).
GATHER_SOUNDS = {"wood": "hache", "gold": "pioche", "stone": "pioche", "food": "cueillette"}

#: Unités et bâtiments : nom du fichier (image et modèle d'entité).
UNITS = ("villageois", "milicien", "archer", "moine", "catapulte", "pecheur", "galere")
#: Unités qui ne sont pas des personnages (dessin et taille à part).
MACHINES = {"catapulte": (16, 14), "pecheur": (20, 14), "galere": (24, 18)}
#: Unités qui naviguent (sur l'eau seulement).
BOATS = ("pecheur", "galere")
BUILDINGS = ("forum", "maison", "ferme", "entrepot", "caserne", "camp_de_tir", "tour",
             "forge", "eglise", "atelier", "port", "palissade", "porte")
#: Technologies : libellé, coût, temps, entités touchées (composant), effets.
TECHS = {
    "forgeage": dict(label="Forging: +2 melee attack", cost={"cost_food": 100, "cost_gold": 50},
                     time=30.0, only="Attack", effects=("Attack.amount+2",)),
    "empennage": dict(label="Fletching: +1 arrow damage, longer range",
                      cost={"cost_food": 100, "cost_wood": 50}, time=30.0, only="Unit",
                      effects=("Shooter.amount+1", "Shooter.range+16")),
    "cotte": dict(label="Mail armor: +10 life for soldiers",
                  cost={"cost_food": 100, "cost_gold": 75}, time=40.0, only="Attack",
                  effects=("Health.maximum+10",)),
    "herbes": dict(label="Herbal medicine: monks heal twice as fast",
                   cost={"cost_gold": 120}, time=30.0, only="Healer",
                   effects=("Healer.amount+2",)),
    "brouette": dict(label="Wheelbarrow: villagers faster, carry more",
                     cost={"cost_food": 150, "cost_wood": 50}, time=35.0, only="Worker",
                     effects=("Unit.speed+6", "Worker.capacity+5")),
}
#: Ce que construisent les villageois (``build_1`` à ``build_6``).
VILLAGER_BUILDS = ("maison", "ferme", "entrepot", "caserne", "camp_de_tir", "tour",
                   "forge", "eglise", "atelier", "port", "palissade", "porte")

#: Tuiles du tileset (indice local ; GID = indice + 1).
GRASS, GRASS2, WATER = range(3)
TILESET_COLUMNS = 3
#: Puis les 16 rives (herbe au bord de l'eau, voir :mod:`orvyx.core.rts_art`).
SHORES = 3
TILESET_ROWS = 7

#: Carte du modèle de projet (40 × 26 cases).
STARTER_MAP = (
    "........................................",
    ".TTTT..............................TTTT.",
    ".TTT......B.................B.......TTT.",
    ".TT..............~~~~~~......P.......TT.",
    ".T.....1........~~~~~~~~........G.....T.",
    "................~~~F~~~~~...............",
    "......B.....P...~~~~~~~~~.....B.........",
    "..G.............~~~~~~F~................",
    "....TT...........~~~~~~.........TT......",
    "....TTT...........~~~~.........TTT......",
    "...............TTT......................",
    "........................................",
    "........G.............TT......P.........",
    "....................TTTTT...............",
    "...P....................................",
    "..........TTT................G..........",
    "........................................",
    "......TTT................~~~~~....TT....",
    "..B......................~~F~~..........",
    ".........G...............~~~F~......B...",
    ".T.......................~~~~~.....2...T",
    ".TT...........P.....................TT..",
    ".TTT.........................B.....TTT..",
    ".TTTT..............................TTTT.",
    "........................................",
    "........................................",
)
#: Cases d'eau de la carte : « ~ », et « F » (des poissons dans l'eau).
WATER_CHARS = "~F"


def prefab_path(camp: int, name: str) -> str:
    """Modèle d'entité ``name`` du camp ``camp`` (``prefabs/2/caserne.entity``)."""
    return f"prefabs/{camp}/{name}.entity"


def image_path(camp: int, name: str) -> str:
    """Image ``name`` du camp ``camp``."""
    return f"assets/sprites/{camp}/{name}.png"


def tech_icon_path(name: str) -> str:
    """Icône de la technologie ``name`` (commune aux camps)."""
    return f"assets/sprites/techno_{name}.png"


# ── Images ───────────────────────────────────────────────────────────────────

#: Taille des bâtiments (côté, en pixels).
BUILDING_SIZES = {"forum": 48, "maison": 32, "ferme": 32, "entrepot": 32,
                  "caserne": 40, "camp_de_tir": 40, "tour": 24, "forge": 40, "eglise": 40,
                  "atelier": 40, "port": 40,
                  "palissade": 16,
                  "porte": 16}
#: Bâtiments posés en ligne (murs), et les portes parmi eux.
WALLS = ("palissade", "porte")
#: Nourriture d'une ferme (puis on la reconstruit).
FARM_FOOD = 250
#: Taille des unités (largeur, hauteur).
UNIT_SIZE = (12, 14)


def write_images(root: Path, camp_count: int = 2) -> None:
    """Écrit les images du modèle : terrain, gisements, et celles de chaque camp
    (dessinées par :mod:`orvyx.core.rts_art`)."""
    root = Path(root)
    art.tileset(TILESET_COLUMNS).save(root / TILESET_IMAGE)
    art.tree().save(root / TREE_IMAGE)
    art.bush().save(root / BUSH_IMAGE)
    art.rocks(True).save(root / GOLD_IMAGE)
    art.rocks(False).save(root / STONE_IMAGE)
    art.arrow().save(root / ARROW_IMAGE)
    art.stone_ball().save(root / BALL_IMAGE)
    art.fish().save(root / FISH_IMAGE)
    for camp in range(1, camp_count + 1):
        color = CAMP_COLORS[(camp - 1) % len(CAMP_COLORS)]
        for name in UNITS:
            if name in BOATS:
                drawing = art.boat(color, name, *MACHINES[name])
            elif name in MACHINES:
                drawing = art.catapult(color, *MACHINES[name])
            else:
                drawing = art.unit(color, name, *UNIT_SIZE)
            drawing.save(root / image_path(camp, name))
        for name, size in BUILDING_SIZES.items():
            art.building(color, name, size).save(root / image_path(camp, name))
    for name in TECHS:
        art.tech_icon(name).save(root / tech_icon_path(name))


# ── Modèles d'entités ───────────────────────────────────────────────────────

def _health(entity: EntityData, life: int, *, points: int = 0) -> None:
    entity.add_component("Health").props.update(
        maximum=life, current=life, invulnerable=0.0, blink=False, death_effect="dust",
        points=points)


def make_unit(camp: int, name: str) -> EntityData:
    """Une unité du camp ``camp`` : villageois, milicien ou archer."""
    label = {"villageois": "Villager", "milicien": "Militia", "archer": "Archer",
             "moine": "Monk", "catapulte": "Catapult", "pecheur": "Fishing boat",
             "galere": "War galley"}[name]
    unit = EntityData.create(label, 0, 0)
    unit.add_component("Sprite").props["asset"] = image_path(camp, name)
    width, height = {"pecheur": (16.0, 10.0), "galere": (20.0, 12.0)}.get(
        name, (14.0, 12.0) if name in MACHINES else (10.0, 12.0))
    unit.add_component("BoxCollider").props.update(width=width, height=height, is_sensor=True)
    stats = {
        "villageois": dict(life=25, speed=45.0, sight=100.0, cost={"cost_food": 50}, time=8.0),
        "milicien": dict(life=60, speed=40.0, sight=110.0,
                         cost={"cost_food": 60, "cost_gold": 20}, time=10.0),
        "archer": dict(life=35, speed=42.0, sight=140.0,
                       cost={"cost_wood": 25, "cost_gold": 45}, time=11.0),
        "moine": dict(life=30, speed=34.0, sight=120.0, cost={"cost_gold": 100}, time=15.0),
        "catapulte": dict(life=60, speed=22.0, sight=150.0,
                          cost={"cost_wood": 160, "cost_gold": 120}, time=20.0),
        "pecheur": dict(life=40, speed=40.0, sight=120.0, cost={"cost_wood": 75}, time=12.0),
        "galere": dict(life=120, speed=36.0, sight=170.0,
                       cost={"cost_wood": 90, "cost_gold": 40}, time=18.0),
    }[name]
    unit.add_component("Unit").props.update(camp=camp, speed=stats["speed"], sight=stats["sight"],
                                            size=14.0 if name in MACHINES else 12.0,
                                            naval=name in BOATS,
                                            time=stats["time"], population=1,
                                            **stats["cost"])
    _health(unit, stats["life"], points=0 if camp == 1 else 10)
    if name == "villageois":
        unit.add_component("Attack").props.update(target="foes", amount=1, range=6.0,
                                                  width=12.0, cooldown=1.0, knockback=0.0,
                                                  stun=0.0)
        unit.add_component("Worker").props.update(
            capacity=10, gather_rate=0.8, build_rate=1.0, build_sound=sound_path("marteau"),
            build_effect="dust",
            **{f"build_{i}": prefab_path(camp, b) for i, b in enumerate(VILLAGER_BUILDS, 1)})
    elif name == "pecheur":                               # pêche, livre au port
        unit.add_component("Worker").props.update(capacity=15, gather_rate=1.0, build_rate=0.0)
    elif name == "galere":                                # archers à bord
        unit.add_component("Shooter").props.update(
            fire="actions", target="foes", aim=True, range=150.0, amount=5, bullet=ARROW_IMAGE,
            size=3.0, speed=220.0, cooldown=1.6, delay=0.0, life=1.0, walls=False,
            effect="sparkles", sound=sound_path("arc"))
    elif name == "catapulte":                             # boulets : zone, bâtiments ×4
        unit.add_component("Shooter").props.update(
            fire="actions", target="foes", aim=True, range=170.0, amount=6, bullet=BALL_IMAGE,
            size=5.0, speed=160.0, cooldown=3.0, delay=0.0, life=1.4, walls=False,
            splash=14.0, vs_buildings=4.0, effect="dust", sound=sound_path("catapulte"),
            trail="smoke")
    elif name == "moine":                                 # soigne les unités de son camp
        unit.add_component("Healer").props.update(amount=2, cooldown=1.0, range=40.0,
                                                  buildings=False, effect="sparkles",
                                                  sound=sound_path("soin"))
    elif name == "milicien":
        unit.add_component("Attack").props.update(target="foes", amount=6, range=8.0,
                                                  width=14.0, cooldown=1.0, knockback=0.0,
                                                  stun=0.0, effect="sparkles",
                                                  sound=sound_path("epees"))
    else:
        unit.add_component("Shooter").props.update(
            fire="actions", target="foes", aim=True, range=110.0, amount=4, bullet=ARROW_IMAGE,
            size=3.0, speed=220.0, cooldown=1.4, delay=0.0, life=0.8, walls=False,
            effect="sparkles", sound=sound_path("arc"))
    return unit


def make_building(camp: int, name: str) -> EntityData:
    """Un bâtiment du camp ``camp``."""
    label = {"forum": "Town center", "maison": "House", "entrepot": "Storehouse",
             "ferme": "Farm", "caserne": "Barracks", "camp_de_tir": "Archery range",
             "tour": "Watch tower", "forge": "Blacksmith", "eglise": "Church",
             "atelier": "Siege workshop", "port": "Dock",
             "palissade": "Palisade",
             "porte": "Gate"}[name]
    size = BUILDING_SIZES[name]
    building = EntityData.create(label, 0, 0)
    building.add_component("Sprite").props["asset"] = image_path(camp, name)
    building.add_component("BoxCollider").props.update(width=float(size), height=float(size),
                                                       is_sensor=True)
    stats = {
        "forum": dict(life=600, cost={"cost_wood": 275, "cost_stone": 100}, time=60.0,
                      population=5, sight=192.0, drops=("food", "wood", "gold", "stone"),
                      units=("villageois", "brouette")),
        "maison": dict(life=150, cost={"cost_wood": 30}, time=12.0, population=5),
        "ferme": dict(life=100, cost={"cost_wood": 60}, time=10.0),
        "entrepot": dict(life=200, cost={"cost_wood": 100}, time=15.0,
                         drops=("food", "wood", "gold", "stone")),
        "caserne": dict(life=350, cost={"cost_wood": 175}, time=25.0, units=("milicien",)),
        "camp_de_tir": dict(life=350, cost={"cost_wood": 175}, time=25.0, units=("archer",)),
        "tour": dict(life=300, cost={"cost_wood": 50, "cost_stone": 100}, time=30.0,
                     sight=160.0),
        "forge": dict(life=350, cost={"cost_wood": 150}, time=30.0,
                      units=("forgeage", "empennage", "cotte")),
        "eglise": dict(life=400, cost={"cost_wood": 150, "cost_stone": 50}, time=35.0,
                       units=("moine", "herbes")),
        "atelier": dict(life=350, cost={"cost_wood": 200}, time=30.0, units=("catapulte",)),
        "port": dict(life=300, cost={"cost_wood": 150}, time=25.0, drops=("food",),
                     units=("pecheur", "galere")),
        "palissade": dict(life=200, cost={"cost_wood": 4}, time=4.0, sight=48.0),
        "porte": dict(life=300, cost={"cost_wood": 20}, time=8.0, sight=48.0),
    }[name]
    props = building.add_component("Building").props
    props.update(camp=camp, time=stats["time"], population=stats.get("population", 0),
                 sight=stats.get("sight", 128.0), **stats["cost"])
    if name in WALLS:
        props.update(line=True, gate=name == "porte")
    else:
        props["burns"] = name != "ferme"                  # flambe très endommagé, ruine qui fume
    if name == "port":
        props["shore"] = True
    for resource in stats.get("drops", ()):
        props[f"drop_{resource}"] = True
    for i, unit in enumerate(stats.get("units", ()), 1):
        props[f"unit_{i}"] = prefab_path(camp, unit)
    _health(building, stats["life"], points=0 if camp == 1 else 50)
    if name == "ferme":                                   # un gisement de nourriture
        building.add_component("Deposit").props.update(sound=sound_path("cueillette"))
        building.get_component("Deposit").props.update(resource="food", amount=FARM_FOOD,
                                                       size=float(size))
    if name in ("forum", "tour"):
        building.add_component("Shooter").props.update(
            fire="auto", target="foes", aim=True, range=120.0, amount=3 if name == "forum" else 4,
            bullet=ARROW_IMAGE, size=3.0, speed=220.0, cooldown=2.0 if name == "forum" else 1.5,
            delay=0.0, life=0.8, walls=False, effect="sparkles", sound=sound_path("arc"),
            trail="fire")                                 # flèches enflammées
    return building


def make_technology(name: str) -> EntityData:
    """Une technologie (recherchée par un bâtiment, une seule fois par camp)."""
    stats = TECHS[name]
    tech = EntityData.create(stats["label"], 0, 0)
    tech.add_component("Sprite").props["asset"] = tech_icon_path(name)
    props = tech.add_component("Technology").props
    props.update(time=stats["time"], only=stats["only"], **stats["cost"])
    for i, effect in enumerate(stats["effects"], 1):
        props[f"effect_{i}"] = effect
    return tech


def make_deposit(name: str, image: str, resource: str, amount: int, size: float) -> EntityData:
    """Un gisement : arbre, buisson, or, pierre."""
    deposit = EntityData.create(name, 0, 0)
    deposit.add_component("Sprite").props["asset"] = image
    deposit.add_component("Deposit").props.update(resource=resource, amount=amount, size=size,
                                                  sound=sound_path(GATHER_SOUNDS[resource]))
    return deposit


def prefabs(camp_count: int = 2) -> dict[str, EntityData]:
    """Les modèles d'entités du modèle de projet, par chemin."""
    found = {}
    for camp in range(1, camp_count + 1):
        for name in UNITS:
            found[prefab_path(camp, name)] = make_unit(camp, name)
        for name in BUILDINGS:
            found[prefab_path(camp, name)] = make_building(camp, name)
        for name in TECHS:
            found[prefab_path(camp, name)] = make_technology(name)
    return found


def write_sounds(root: Path) -> None:
    """Écrit les bruitages du modèle (synthétisés, :mod:`orvyx.core.sfx`)."""
    sfx.write_all(Path(root) / "assets" / "sounds")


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
    if camp == 1:                                         # « vous êtes attaqué »
        entity.get_component("Camp").props["alert"] = sound_path("cor")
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
            if line[c] in WATER_CHARS:
                start = c
                while c < len(line) and line[c] in WATER_CHARS:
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
                               image_width=TILE * TILESET_COLUMNS,
                               image_height=TILE * TILESET_ROWS))
    solid_tiles.set_water(doc.tilesets[0], WATER, True)  # les bateaux y naviguent
    ground = doc.layers[0]
    ground.name = "Ground"
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            tile = WATER if ch in WATER_CHARS else (GRASS2 if (c * 7 + r * 3) % 5 == 0 else GRASS)
            if tile != WATER:
                mask = 0
                for bit, (dc, dr) in ((1, (0, -1)), (2, (1, 0)), (4, (0, 1)), (8, (-1, 0))):
                    rr, cc = r + dr, c + dc
                    if 0 <= rr < height and 0 <= cc < width and rows[rr][cc] in WATER_CHARS:
                        mask |= bit
                if mask:
                    tile = SHORES + mask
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
                "P": ("Stone", STONE_IMAGE, "stone", 400, 16.0),
                "F": ("Fish", FISH_IMAGE, "food", 250, 14.0)}
    starts: dict[int, tuple[float, float]] = {}
    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch in deposits:
                name, image, resource, amount, size = deposits[ch]
                deposit = make_deposit(named(name), image, resource, amount, size)
                if ch in WATER_CHARS:                   # dans l'eau : pour les bateaux
                    deposit.get_component("Deposit").props.update(
                        water=True, sound=sound_path("eclaboussure"))
                    deposit.get_component("Sprite").props["ground"] = True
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


#: Lignes du bilan de fin de partie : libellé, statistique (voir
#: :data:`orvyx.runtime.managers.economy.STATS`).
STAT_LINES = (("Units trained", "trained"), ("Units lost", "lost"), ("Foes killed", "killed"),
              ("Buildings built", "built"), ("Buildings lost", "buildings_lost"),
              ("Buildings razed", "razed"), ("Resources gathered", "gathered"),
              ("Technologies", "researched"))


def end_menu(title: str, color: str) -> dict:
    """Menu de fin de partie : ``title``, la durée, le bilan du joueur face à
    ses adversaires (variables ``stat_*`` du moteur), et les boutons."""
    elements = [
        {"type": "text", "text": title, "size": 36, "color": color, "margin": 6},
        {"type": "text", "text": "Game time  {stat_time}", "size": 14, "margin": 12},
        {"type": "text", "text": "You  —  Enemy", "size": 14, "color": "#ffd966", "margin": 4},
    ]
    for label, key in STAT_LINES:
        elements.append({"type": "text", "size": 14,
                         "text": f"{label}   {{stat_{key}}}  —  {{stat_foe_{key}}}"})
    elements[-1]["margin"] = 16
    elements += [
        {"type": "button", "text": "menu.restart", "action": {"action": "restart"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ]
    return {"opaque": False, "back": False, "flow": {"y": "9%", "spacing": 24},
            "elements": elements}


def victory_menu() -> dict:
    """Menu ``victory`` du modèle, avec le bilan de la partie."""
    return end_menu("Victory!", "#ffe08a")


def defeat_menu() -> dict:
    """Menu ``defeat`` du modèle, avec le bilan de la partie."""
    return end_menu("Defeat", "#ff8a7a")


def _write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def write_common(root: Path, camp_count: int = 2) -> None:
    """Images, modèles d'entités, HUD et menus de fin de partie (victoire, défaite)."""
    root = Path(root)
    write_images(root, camp_count)
    write_sounds(root)
    write_prefabs(root, camp_count)
    _write_json(root / "menus" / "hud.json", hud())
    _write_json(root / "menus" / "victory.json", victory_menu())
    _write_json(root / "menus" / "defeat.json", defeat_menu())


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Tout ce qu'il faut à un projet Stratégie et sa première partie
    (:data:`STARTER_MAP`) ; rend le chemin de la scène."""
    write_common(root)
    return write_level(root, name, STARTER_MAP, width, height)
