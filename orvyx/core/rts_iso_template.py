"""Modèle de projet Stratégie en vue isométrique.

La même partie que :mod:`orvyx.core.rts_template` (mêmes camps, mêmes
bâtiments, même carte de départ, même IA), mais :

- la carte est en losanges (tuiles de 64 × 32, une case de 32 px de
  l'espace de la carte), son sol est celui de :mod:`orvyx.core.iso_template`
  (herbe ; l'eau, peinte avec le terrain « Eau », bloque ses cases : tuiles
  solides) ;
- tout compte deux fois plus (:data:`K`) : tailles, vitesses, vues, portées ;
- les images sont dessinées en isométrique (:mod:`orvyx.core.rts_iso_art`),
  chacune avec la hauteur de ses pieds (réglage ``foot`` du Sprite), et
  les fermes sont posées au sol ; un bâtiment détruit laisse sa ruine
  (:mod:`orvyx.core.ruins`) :data:`RUIN_TIME` secondes ;
- le rendu est lissé (``render_mode: linear``) : ces images ne sont pas du
  pixel art.

Pur Python (ni Qt ni pyglet).
"""

from __future__ import annotations

from pathlib import Path

from PIL import Image

from orvyx.core import iso_template as iso
from orvyx.core import prefab as prefab_format
from orvyx.core import rts_art
from orvyx.core import rts_iso_art as art
from orvyx.core import rts_template as rts
from orvyx.core import ruins, technology
from orvyx.core.isometric import ISOMETRIC
from orvyx.core.scene import EntityData
from orvyx.core.solid_tiles import set_solidity, set_water
from orvyx.core.tilemap import TilemapDocument, TilesetRef

#: Échelle par rapport au modèle vu de dessus (une case : 16 → 32 px).
K = 2.0
#: Hauteur visée de la vue (pixels de l'espace de la carte).
VIEW_HEIGHT = rts.VIEW_HEIGHT * K
#: Deuxième image d'arbre (un sur deux est un chêne).
OAK_IMAGE = "assets/sprites/chene.png"
#: Dessins des bâtiments.
BUILDERS = {"forum": art.town_center, "maison": art.house, "ferme": art.farm,
            "entrepot": art.storehouse, "caserne": art.barracks,
            "camp_de_tir": art.archery_range, "tour": art.tower,
            "forge": art.forge, "eglise": art.church, "atelier": art.workshop, "port": art.dock, "palissade": art.palisade,
            "porte": art.gate}
#: Bâtiments posés au sol (sous les personnages).
GROUND_BUILDINGS = ("ferme",)
#: Bâtiments qui laissent une ruine (:mod:`orvyx.core.ruins`), et combien de
#: temps (secondes).
RUINED = ("forum", "maison", "entrepot", "caserne", "camp_de_tir", "tour", "forge", "eglise", "atelier", "port")
RUIN_TIME = 30.0


def ruin_path(camp: int, name: str) -> str:
    """Image de la ruine du bâtiment ``name`` du camp ``camp``."""
    return f"assets/sprites/{camp}/{name}_ruine.png"
#: Composants et réglages multipliés par :data:`K`.
SCALED = (("BoxCollider", ("width", "height")), ("Unit", ("speed", "sight", "size")),
          ("Building", ("sight", "size")), ("Attack", ("range", "width")),
          ("Shooter", ("range", "speed", "size", "splash")), ("Deposit", ("size",)),
          ("Healer", ("range",)))


# ── Images ───────────────────────────────────────────────────────────────────

def _save(img: Image.Image, root: Path, path: str) -> None:
    target = Path(root) / path
    target.parent.mkdir(parents=True, exist_ok=True)
    img.save(target)


def write_images(root: Path, camp_count: int = 2) -> dict[str, float]:
    """Écrit le sol et les images de chaque camp et des gisements ; rend la
    hauteur des pieds de chaque image (chemin → pixels)."""
    root = Path(root)
    feet: dict[str, float] = {}
    (root / iso.GROUND_IMAGE).parent.mkdir(parents=True, exist_ok=True)
    iso.ground_canvas().save(root / iso.GROUND_IMAGE)
    for camp in range(1, camp_count + 1):
        drawn = (camp - 1) % len(art.CAMPS) + 1
        for name in rts.UNITS:
            img, foot = art.unit(drawn, name)
            _save(img, root, rts.image_path(camp, name))
            feet[rts.image_path(camp, name)] = foot
        for name, size in rts.BUILDING_SIZES.items():
            img, foot = BUILDERS[name](drawn, int(size * K))
            _save(img, root, rts.image_path(camp, name))
            feet[rts.image_path(camp, name)] = foot
            if name in RUINED:
                _save(ruins.ruin(img, foot, size * K, seed=camp * 10 + len(name)), root,
                      ruin_path(camp, name))
    for path, (img, foot) in ((rts.TREE_IMAGE, art.pine(1)), (OAK_IMAGE, art.oak(2)),
                              (rts.BUSH_IMAGE, art.berry_bush()),
                              (rts.GOLD_IMAGE, art.mine(True)),
                              (rts.STONE_IMAGE, art.mine(False)),
                              (rts.FISH_IMAGE, art.fish())):
        _save(img, root, path)
        feet[path] = foot
    _save(art.arrow(), root, rts.ARROW_IMAGE)
    _save(art.stone_ball(), root, rts.BALL_IMAGE)
    for name in rts.TECHS:                                # icônes du panneau, les mêmes
        rts_art.tech_icon(name).save(root / rts.tech_icon_path(name))
    return feet


# ── Modèles d'entités ───────────────────────────────────────────────────────

def scale(entity: EntityData, feet: dict[str, float]) -> EntityData:
    """Met ``entity`` (un modèle vu de dessus) à l'échelle : réglages ×K
    (:data:`SCALED`), position ×K, pieds de son image."""
    for name, keys in SCALED:
        component = entity.get_component(name)
        if component is not None:
            for key in keys:
                if key in component.props:
                    component.props[key] = float(component.props[key]) * K
    tech = entity.get_component("Technology")
    if tech is not None:                                  # les effets sur ces réglages aussi
        scaled = {(name, key) for name, keys in SCALED for key in keys}
        for field in technology.EFFECT_KEYS:
            effect = technology.parse_effect(tech.props.get(field, ""))
            if effect is not None and effect[:2] in scaled:
                tech.props[field] = f"{effect[0]}.{effect[1]}{effect[2] * K:+g}"
    entity.x, entity.y = entity.x * K, entity.y * K
    transform = entity.get_component("Transform")
    if transform is not None:
        transform.props.update(x=entity.x, y=entity.y)
    sprite = entity.get_component("Sprite")
    if sprite is not None:
        sprite.props["foot"] = feet.get(str(sprite.props.get("asset", "")), 0.0)
    return entity


def _building_size(entity: EntityData, name: str) -> None:
    """Emprise du bâtiment (placement et dessin au sol)."""
    entity.get_component("Building").props["size"] = float(rts.BUILDING_SIZES[name])
    if name in GROUND_BUILDINGS:
        entity.get_component("Sprite").props["ground"] = True


def prefabs(feet: dict[str, float], camp_count: int = 2) -> dict[str, EntityData]:
    """Les modèles d'entités, à l'échelle de la carte isométrique."""
    found = {}
    for camp in range(1, camp_count + 1):
        for name in rts.UNITS:
            found[rts.prefab_path(camp, name)] = scale(rts.make_unit(camp, name), feet)
        for name in rts.BUILDINGS:
            building = rts.make_building(camp, name)
            _building_size(building, name)
            if name in RUINED:
                building.get_component("Health").props.update(remains=ruin_path(camp, name),
                                                              corpse_time=RUIN_TIME)
            found[rts.prefab_path(camp, name)] = scale(building, feet)
        for name in rts.TECHS:
            found[rts.prefab_path(camp, name)] = scale(rts.make_technology(name), feet)
    return found


def write_prefabs(root: Path, feet: dict[str, float], camp_count: int = 2) -> None:
    """Écrit les modèles d'entités (:func:`prefabs`) dans ``root``."""
    for path, entity in prefabs(feet, camp_count).items():
        target = Path(root) / path
        target.parent.mkdir(parents=True, exist_ok=True)
        prefab_format.save(entity, target)


# ── Carte ───────────────────────────────────────────────────────────────────

def ground_cells(rows: list[str]) -> dict[tuple[int, int], int]:
    """GID du sol de chaque case : herbe, eau, et les rives entre les deux
    (chaque case prend la tuile de ses quatre coins, voir
    :func:`orvyx.core.iso_template.ground_cells`)."""
    height, width = len(rows), len(rows[0])
    vertex: dict[tuple[int, int], bool] = {}
    for j, line in enumerate(rows):
        for i, ch in enumerate(line):
            if ch in rts.WATER_CHARS:
                for di, dj in iso.CORNER_BITS:
                    vertex[(i + di, j + dj)] = True
    cells = {}
    for j in range(height):
        for i in range(width):
            mask = sum(bit for (di, dj), bit in iso.CORNER_BITS.items()
                       if vertex.get((i + di, j + dj)))
            cells[(i, j)] = iso.GRASS if mask == 0 else \
                iso.WATER if mask == 15 else 1 + iso.WATER_BLOCK + mask
    return cells


def build_map(rows: list[str]) -> TilemapDocument:
    """Carte isométrique décrite par ``rows`` (voir :mod:`orvyx.core.rts_template`)."""
    doc = TilemapDocument(len(rows[0]), len(rows), iso.TILE_W, iso.TILE_H)
    doc.orientation = ISOMETRIC
    doc.add_tileset(TilesetRef(first_gid=1, name="sol", image="../" + iso.GROUND_IMAGE,
                               tile_width=iso.TILE_W, tile_height=iso.TILE_H,
                               image_width=iso.TILE_W * iso.GROUND_COLUMNS,
                               image_height=iso.TILE_H * iso.GROUND_COUNT // iso.GROUND_COLUMNS))
    ground_set = doc.tilesets[0]
    ground_set.wangsets.extend(iso.terrain_sets())
    set_solidity(ground_set, iso.WATER - 1, 1.0)
    set_water(ground_set, iso.WATER - 1, True)         # les bateaux y naviguent
    for mask in range(16):                             # la rive : l'eau là où elle couvre le milieu
        water = bin(mask).count("1")
        if water >= 3:
            set_solidity(ground_set, iso.WATER_BLOCK + mask, 1.0 if water == 4 else 0.5)
        if water == 4:
            set_water(ground_set, iso.WATER_BLOCK + mask, True)
    ground = doc.layers[0]
    ground.name = "Ground"
    for (i, j), gid in ground_cells(rows).items():
        ground.set(i, j, gid)
    doc.add_object_layer("Collisions")                 # pour les murs dessinés à la main
    return doc


def camera_zoom(window_height: int) -> float:
    """Zoom de la caméra : la vue fait à peu près :data:`VIEW_HEIGHT` de haut
    (au quart près, au moins 1)."""
    return max(1.0, round(window_height / VIEW_HEIGHT * 4) / 4)


def build_level(rows, feet: dict[str, float], *, zoom: float = 1.0,
                **options) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'une partie décrite par ``rows`` (options : voir
    :func:`orvyx.core.rts_template.build_level`)."""
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width, ".") for line in rows]
    _, entities = rts.build_level(rows, zoom=zoom, **options)
    trees = 0
    for entity in entities:
        sprite = entity.get_component("Sprite")
        if sprite is not None and sprite.props.get("asset") == rts.TREE_IMAGE:
            trees += 1
            if trees % 2 == 0:
                sprite.props["asset"] = OAK_IMAGE
        building = entity.get_component("Building")
        if building is not None and entity.prefab:
            name = Path(entity.prefab).stem
            _building_size(entity, name)
            if name in RUINED:
                camp = int(building.props.get("camp", 1))
                entity.get_component("Health").props.update(remains=ruin_path(camp, name),
                                                            corpse_time=RUIN_TIME)
        if entity.has_component("Camera"):
            entity.x, entity.y = entity.x * K, entity.y * K
            entity.get_component("Transform").props.update(x=entity.x, y=entity.y)
            entity.get_component("Camera").props["bg_color"] = "#3f6e33"
        else:
            scale(entity, feet)
    return build_map(rows), entities


def write_level(root: Path, name: str, rows, width: int, height: int,
                feet: dict[str, float], **options) -> Path:
    """Écrit la carte ``maps/<name>.tmj`` et la scène ``scenes/<name>.scene``
    d'une partie ; rend le chemin de la scène."""
    root = Path(root)
    options.setdefault("zoom", camera_zoom(height))
    tilemap, entities = build_level(rows, feet, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    rts.build_scene(name, map_file, entities, width, height).save(path)
    return path


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Tout ce qu'il faut à un projet Stratégie isométrique et sa première
    partie (:data:`orvyx.core.rts_template.STARTER_MAP`) ; rend le chemin de
    la scène."""
    root = Path(root)
    feet = write_images(root)
    rts.write_sounds(root)
    write_prefabs(root, feet)
    rts._write_json(root / "menus" / "hud.json", rts.hud())
    rts._write_json(root / "menus" / "victory.json", rts.victory_menu())
    rts._write_json(root / "menus" / "defeat.json", rts.defeat_menu())
    return write_level(root, name, rts.STARTER_MAP, width, height, feet)
