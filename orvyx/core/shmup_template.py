"""Modèle de projet Shoot'em up : images, niveaux décrits en texte, scène.

Un shoot'em up à défilement horizontal : la caméra avance seule (défilement
automatique), le vaisseau du joueur reste dans l'écran et tire à la touche
d'attaque, les ennemis attendent que la vue les atteigne.

Pur Python (ni Qt ni pyglet) : les images sont dessinées pixel par pixel
(:func:`~orvyx.core.parallax.write_png`), les niveaux sont des cartes de
TileMapEd construites à partir d'un plan en caractères (une case de 16 px) :

=====  =====================================================================
``#``  roche : mur, qui blesse au contact
``P``  départ du joueur
``d``  drone : traverse l'écran vers la gauche en tirant droit devant
``z``  chasseur : traverse l'écran en zigzag (chemin de la carte)
``t``  tourelle : immobile, vise le joueur
``u``  amélioration du tir (trois projectiles en éventail)
``h``  cœur (soigne d'un point)
``B``  boss : monte et descend en tirant en spirale ; vaincu, les actions de fin
=====  =====================================================================

Quand la vue arrive au bout du niveau, la caméra fait ses actions de fin du
défilement (:func:`build_level` : ``end_target``, la scène suivante, ou
``end_actions``).

Chaque ennemi vaincu ajoute des points à la variable ``score``. Le modèle de
projet écrit un petit niveau (:data:`STARTER_LEVEL`) ; les démos
(``orvyx/examples``) en écrivent d'autres avec :func:`write_level`.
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
#: Hauteur visée de la vue (pixels du monde) : le zoom de la caméra est
#: l'entier qui s'en approche le plus pour la taille de la fenêtre.
VIEW_HEIGHT = 180
#: Vitesse du défilement (pixels du monde par seconde).
SCROLL_SPEED = 40.0
#: Variable du score.
SCORE = "score"
#: Délai entre la fin du défilement et le niveau suivant (secondes).
END_DELAY = 2.0

#: Images écrites dans le projet.
TILESET_IMAGE = "assets/tilemaps/roche.png"
SHIP_IMAGE = "assets/sprites/vaisseau.png"
LASER_IMAGE = "assets/sprites/laser.png"
DRONE_IMAGE = "assets/sprites/drone.png"
FIGHTER_IMAGE = "assets/sprites/chasseur.png"
TURRET_IMAGE = "assets/sprites/tourelle.png"
BOSS_IMAGE = "assets/sprites/boss.png"
POWER_IMAGE = "assets/sprites/amelioration.png"
HEART_IMAGE = "assets/sprites/coeur.png"
FAR_STARS = "assets/backgrounds/etoiles_loin.png"
NEAR_STARS = "assets/backgrounds/etoiles_pres.png"

#: Tuiles du tileset (indice local ; GID = indice + 1).
ROCK_EDGE, ROCK = range(2)
TILESET_COLUMNS = 2

#: Tailles des images (pixels) et des colliders.
SHIP_SIZE = (24, 14)
SHIP_BOX = (10.0, 6.0)                    # petit : on frôle les tirs
DRONE_SIZE = (16, 14)
FIGHTER_SIZE = (16, 12)
TURRET_SIZE = (16, 16)
BOSS_SIZE = (48, 48)
STARS_SIZE = (320, 180)

#: Couleur des tirs ennemis.
ENEMY_BULLET = "#ff5c8a"
#: Points rapportés par ennemi.
POINTS = {"drone": 100, "fighter": 150, "turret": 200, "boss": 5000}

#: Petit niveau du modèle de projet.
STARTER_LEVEL = (
    "                                                            ",
    "                                                            ",
    "                 d                 z                        ",
    "                                                            ",
    "  P                     d                  u                ",
    "                                                        B   ",
    "           d                  z                             ",
    "                                    h                       ",
    "                                                            ",
    "                     t                          t           ",
    "  ######        ##########            ###      ######       ",
    "############################################################",
)


# ── Images ───────────────────────────────────────────────────────────────────

_CLEAR = (0, 0, 0, 0)


def _rock(tile: int, x: int, y: int) -> tuple[int, int, int, int]:
    n = (x * 37 + y * 91 + (x * y) % 5) % 6
    if tile == ROCK_EDGE and y < 3:
        return (150, 120, 190, 255) if y == 0 else (110, 85, 150, 255)
    base = 70 + n * 4
    return base, round(base * 0.8), round(base * 1.15), 255


def _tileset(x: int, y: int) -> tuple[int, int, int, int]:
    return _rock(x // TILE, x % TILE, y)


def _ship(x: int, y: int) -> tuple[int, int, int, int]:
    """Vaisseau du joueur, tourné vers la droite."""
    cy = 6.5
    if x < 4 and abs(y - cy) < 2:                                  # flamme
        return (255, 200, 60, 255) if x >= 2 else (255, 120, 40, 255)
    half = 6.5 * (1 - (x - 4) / 20) if x >= 4 else 0
    if abs(y - cy) > half:
        if 6 <= x <= 12 and (y in (0, 1, 12, 13)):               # ailerons
            return 90, 110, 200, 255
        return _CLEAR
    if 13 <= x <= 17 and 4 <= y <= 8:
        return 120, 230, 255, 255                                  # cockpit
    return (220, 230, 245, 255) if y < cy else (160, 175, 210, 255)


def _laser(x: int, y: int) -> tuple[int, int, int, int]:
    if y == 1:
        return 255, 255, 230, 255
    return 120, 255, 200, 255 if x > 1 else 160


def _drone(x: int, y: int) -> tuple[int, int, int, int]:
    """Soucoupe rouge."""
    d = ((x - 7.5) / 7.5) ** 2 + ((y - 8) / 4) ** 2
    if d <= 1:
        return (220, 60, 70, 255) if y >= 8 else (250, 110, 110, 255)
    if math.hypot(x - 7.5, y - 5) < 3.5:
        return 255, 230, 120, 255
    return _CLEAR


def _fighter(x: int, y: int) -> tuple[int, int, int, int]:
    """Flèche verte tournée vers la gauche."""
    half = 6 * x / 15
    if abs(y - 5.5) > half:
        return _CLEAR
    if x > 11 and abs(y - 5.5) < 1.5:
        return 255, 180, 60, 255
    return (90, 210, 110, 255) if y < 6 else (50, 150, 80, 255)


def _turret(x: int, y: int) -> tuple[int, int, int, int]:
    """Dôme gris posé sur le sol, son canon au-dessus."""
    if 6 <= x <= 9 and y < 6:
        return 170, 170, 190, 255
    if y >= 6 and ((x - 7.5) / 7.5) ** 2 + ((y - 15) / 9) ** 2 <= 1:
        return (140, 140, 160, 255) if y > 10 else (190, 190, 210, 255)
    return _CLEAR


def _boss(x: int, y: int) -> tuple[int, int, int, int]:
    """Grand vaisseau violet tourné vers la gauche, son cœur au milieu."""
    w, h = BOSS_SIZE
    d = math.hypot(x - w / 2 + 0.5, y - h / 2 + 0.5)
    if d < 6:
        return (255, 240, 120, 255) if d < 3 else (255, 140, 60, 255)
    hull = abs(y - h / 2 + 0.5) <= (h / 2) * (0.4 + 0.6 * (w - 1 - x) / w)
    if hull and x < w - 3:
        return (120, 60, 170, 255) if (x // 6 + y // 6) % 2 else (150, 80, 200, 255)
    return _CLEAR


def _power(x: int, y: int) -> tuple[int, int, int, int]:
    d = math.hypot(x - 5.5, y - 5.5)
    if d > 5.6:
        return _CLEAR
    if 3 <= x <= 8 and 3 <= y <= 8 and (x == 3 or y in (3, 6) and x < 8 or x == 8 and y < 6):
        return 255, 255, 255, 255                                  # « P »
    return (60, 140, 255, 255) if d > 4 else (100, 180, 255, 255)


def _heart(x: int, y: int) -> tuple[int, int, int, int]:
    u, v = (x - 5.5) / 5.5, (5.0 - y) / 5.5
    return (230, 50, 70, 255) if (u * u + v * v - 1) ** 3 - u * u * v ** 3 <= 0 else _CLEAR


def _stars(far: bool):
    """Champ d'étoiles 320 × 180 qui se raccorde à droite et à gauche."""
    w, h = STARS_SIZE

    def pixel(x: int, y: int) -> tuple[int, int, int, int]:
        seed = (x * 7919 + y * 104729 + (11 if far else 3)) % 9973
        if far:
            if seed < 18:
                return 140, 150, 190, 255
            t = y / (h - 1)
            return round(8 + 10 * t), round(8 + 6 * t), round(26 + 20 * t), 255
        if seed < 6:
            return 255, 255, 255, 255
        if seed < 10:
            return 255, 230, 170, 255
        return _CLEAR
    return pixel


def write_images(root: Path) -> None:
    """Écrit les images du modèle (roche, vaisseaux, tirs, objets, étoiles) dans ``root``."""
    root = Path(root)
    parallax.write_png(root / TILESET_IMAGE, TILE * TILESET_COLUMNS, TILE, _tileset)
    parallax.write_png(root / SHIP_IMAGE, *SHIP_SIZE, _ship)
    parallax.write_png(root / LASER_IMAGE, 8, 3, _laser)
    parallax.write_png(root / DRONE_IMAGE, *DRONE_SIZE, _drone)
    parallax.write_png(root / FIGHTER_IMAGE, *FIGHTER_SIZE, _fighter)
    parallax.write_png(root / TURRET_IMAGE, *TURRET_SIZE, _turret)
    parallax.write_png(root / BOSS_IMAGE, *BOSS_SIZE, _boss)
    parallax.write_png(root / POWER_IMAGE, 12, 12, _power)
    parallax.write_png(root / HEART_IMAGE, 12, 12, _heart)
    parallax.write_png(root / FAR_STARS, *STARS_SIZE, _stars(True))
    parallax.write_png(root / NEAR_STARS, *STARS_SIZE, _stars(False))


# ── Entités ──────────────────────────────────────────────────────────────────

def make_player(x: float, y: float) -> EntityData:
    """Le vaisseau du joueur : reste dans l'écran, tire à la touche d'attaque."""
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    player.add_component("Sprite").props["asset"] = SHIP_IMAGE
    player.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    player.add_component("BoxCollider").props.update(width=SHIP_BOX[0], height=SHIP_BOX[1])
    player.add_component("PlayerController").props.update(speed=120.0, on_screen=True)
    player.add_component("Health").props.update(maximum=3, current=3, invulnerable=1.5,
                                                death_effect="fire")
    player.add_component("Shooter").props.update(
        fire="key", target="enemies", amount=1, bullet=LASER_IMAGE, size=4.0, speed=360.0,
        direction=0.0, cooldown=0.15, delay=0.0, offset_x=10.0, life=2.0)
    return player


def camera_zoom(window_height: int) -> float:
    """Zoom de la caméra (un entier : pixels nets) pour une fenêtre de
    ``window_height`` pixels, la vue faisant à peu près :data:`VIEW_HEIGHT` de haut."""
    return float(max(1, round(window_height / VIEW_HEIGHT)))


def make_camera(x: float, y: float, zoom: float = 2.0) -> EntityData:
    """La caméra principale, qui défile seule vers la droite."""
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=zoom, smoothing=0.0,
                                                bg_color="#0b0b1e", hit_shake=2.0,
                                                scroll_x=SCROLL_SPEED)
    return camera


def _enemy(name: str, x: float, y: float, image: str, size: tuple[int, int], life: int,
           points: int) -> EntityData:
    enemy = EntityData.create(name, x, y)
    enemy.tags = ["enemy"]
    enemy.add_component("Sprite").props["asset"] = image
    # Capteur : un ennemi ne pousse pas le vaisseau, il le blesse (Damage).
    enemy.add_component("BoxCollider").props.update(width=size[0] - 2.0, height=size[1] - 2.0,
                                                    is_sensor=True)
    enemy.add_component("Health").props.update(
        maximum=life, current=life, invulnerable=0.0, death_effect="fire",
        on_death=[{"action": "add", "var": SCORE, "value": points}])
    enemy.add_component("Damage").props.update(amount=1, reach=0.0, knockback=0.0)
    return enemy


def _enemy_gun(**settings) -> dict:
    return {"fire": "auto", "target": "player", "color": ENEMY_BULLET, "size": 4.0,
            "speed": 110.0, "direction": 180.0, "effect": "sparkles", **settings}


def make_drone(x: float, y: float, name: str = "Drone", view_width: float = 320.0) -> EntityData:
    """Un drone qui traverse l'écran vers la gauche en tirant droit devant."""
    drone = _enemy(name, x, y, DRONE_IMAGE, DRONE_SIZE, 1, POINTS["drone"])
    drone.add_component("Mover").props.update(distance_x=-(view_width + 64.0), speed=50.0,
                                              pause=0.0, loop="remove", on_screen=True)
    drone.add_component("Shooter").props.update(_enemy_gun(cooldown=1.8, delay=0.5))
    return drone


def make_fighter(x: float, y: float, path: str, name: str = "Fighter") -> EntityData:
    """Un chasseur qui suit le chemin ``path`` de la carte (un zigzag)."""
    fighter = _enemy(name, x, y, FIGHTER_IMAGE, FIGHTER_SIZE, 2, POINTS["fighter"])
    fighter.add_component("Mover").props.update(path=path, speed=80.0, pause=0.0,
                                                loop="remove", on_screen=True)
    fighter.add_component("Shooter").props.update(_enemy_gun(aim=True, cooldown=2.0, delay=0.8))
    return fighter


def make_turret(x: float, y: float, name: str = "Turret") -> EntityData:
    """Une tourelle immobile qui vise le joueur."""
    turret = _enemy(name, x, y, TURRET_IMAGE, TURRET_SIZE, 3, POINTS["turret"])
    turret.add_component("Shooter").props.update(_enemy_gun(aim=True, cooldown=1.5, delay=0.3,
                                                            offset_y=-6.0))
    return turret


def make_boss(x: float, y: float, actions: list | None = None, name: str = "Boss") -> EntityData:
    """Le boss : imperturbable, monte et descend, tire en spirale ; ``actions`` à sa mort."""
    boss = _enemy(name, x, y, BOSS_IMAGE, BOSS_SIZE, 40, POINTS["boss"])
    health = boss.get_component("Health").props
    health.update(steady=True, invulnerable=0.05)
    health["on_death"] = health["on_death"] + list(actions or [])
    boss.add_component("Mover").props.update(distance_y=-48.0, speed=30.0, pause=0.3,
                                             loop="back", on_screen=True)
    boss.add_component("Shooter").props.update(_enemy_gun(count=5, spread=72.0, spin=13.0,
                                                          speed=80.0, cooldown=0.35,
                                                          delay=1.0, life=6.0))
    return boss


def make_pickup(x: float, y: float, kind: str, name: str = "") -> EntityData:
    """Une amélioration du tir (``"power"``) ou un cœur (``"heart"``)."""
    power = kind == "power"
    entity = EntityData.create(name or ("Power-up" if power else "Heart"), x, y)
    entity.add_component("Sprite").props["asset"] = POWER_IMAGE if power else HEART_IMAGE
    props = entity.add_component("Pickup").props
    props["reach"] = 6.0
    if power:
        props["actions"] = [{"action": "shooter", "count": 3, "spread": 12}]
    else:
        props["heal"] = 1
    return entity


# ── Niveaux ──────────────────────────────────────────────────────────────────

def _rock_rects(rows: list[str]) -> list[tuple[int, int, int, int]]:
    """Rectangles ``(col, row, largeur, hauteur)`` (en cases) couvrant la roche."""
    cells = {(c, r) for r, line in enumerate(rows) for c, ch in enumerate(line) if ch == "#"}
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


def build_level(rows, *, boss_actions: list | None = None, end_target: str = "",
                end_actions: list | None = None,
                view: tuple[float, float] = (320.0, 180.0), zoom: float = 2.0
                ) -> tuple[TilemapDocument, list[EntityData]]:
    """Carte et entités d'un niveau décrit par ``rows`` (voir le module).

    Args:
        boss_actions: actions à la mort du boss (la fin du niveau).
        end_target: scène suivante, où l'on va :data:`END_DELAY` secondes
            après la fin du défilement.
        end_actions: sinon, actions à la fin du défilement.
        view: taille de la vue (pixels du monde) : des rangées vides sont
            ajoutées en haut pour la remplir ; les drones la traversent.
        zoom: zoom de la caméra.

    Returns:
        ``(carte, entités)`` ; la caméra est l'avant-dernière, le joueur la dernière.
    """
    view_width = view[0]
    rows = [line.rstrip("\n") for line in rows]
    width = max(len(line) for line in rows)
    rows = [line.ljust(width) for line in rows]
    rows = [" " * width] * max(0, math.ceil(view[1] / TILE) - len(rows)) + rows
    height = len(rows)
    doc = TilemapDocument(width, height, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "roche", f"../{TILESET_IMAGE}", TILE, TILE,
                               image_width=TILE * TILESET_COLUMNS, image_height=TILE))
    ground = doc.layers[0]
    ground.name = "Roche"
    walls = doc.add_object_layer("Collisions")
    events = doc.add_object_layer("Événements")
    paths = doc.add_object_layer("Chemins")
    entities: list[EntityData] = []
    player = None
    counts: dict[str, int] = {}

    def named(base: str) -> str:
        counts[base] = counts.get(base, 0) + 1
        return f"{base} {counts[base]}"

    for r, line in enumerate(rows):
        for c, ch in enumerate(line):
            x, y = (c + 0.5) * TILE, (r + 0.5) * TILE
            if ch == "#":
                above = rows[r - 1][c] if r > 0 else " "
                ground.set(c, r, (ROCK_EDGE if above != "#" else ROCK) + 1)
            elif ch == "P":
                player = make_player(x, y)
            elif ch == "d":
                entities.append(make_drone(x, y, named("Drone"), view_width))
            elif ch == "z":
                name = named("Fighter")
                path = f"{name} path"
                for i in range(1, 7):                            # zigzag vers la gauche
                    px = x - i * 2.5 * TILE
                    py = y + (2 * TILE if i % 2 else 0.0)
                    paths.add_object(TilemapObject(0, f"{path} {i}", "point", px, py))
                paths.add_object(TilemapObject(0, f"{path} 7", "point", x - view_width - 64.0, y))
                entities.append(make_fighter(x, y, path, name))
            elif ch == "t":
                entities.append(make_turret(x, (r + 1) * TILE - TURRET_SIZE[1] / 2,
                                            named("Turret")))
            elif ch == "u":
                entities.append(make_pickup(x, y, "power", named("Power-up")))
            elif ch == "h":
                entities.append(make_pickup(x, y, "heart", named("Heart")))
            elif ch == "B":
                entities.append(make_boss(x, y + TILE, boss_actions))
    for c, r, w, h in _rock_rects(rows):
        walls.add_object(TilemapObject(0, "Rock", "rect", c * TILE, r * TILE, w * TILE, h * TILE))
        # Frôler la roche blesse (le vaisseau n'est pas repoussé : il reste dans l'écran).
        events.add_object(TilemapObject(0, named("Rock hazard"), "rect", c * TILE - 1,
                                        r * TILE - 1, w * TILE + 2, h * TILE + 2,
                                        properties={"degats": 1}))
    if player is None:
        player = make_player(2.5 * TILE, height * TILE / 2)
    view_h = height * TILE
    camera = make_camera(view_width / 2, view_h / 2, zoom)
    if end_target:
        end_actions = [{"action": "wait", "seconds": END_DELAY},
                       {"action": "goto", "scene": end_target}]
    camera.get_component("Camera").props["on_scroll_end"] = list(end_actions or [])
    entities.append(camera)
    entities.append(player)
    return doc, entities


def build_scene(name: str, map_file: str, entities: list[EntityData],
                width: int, height: int) -> SceneDocument:
    """Scène d'un niveau : deux champs d'étoiles en parallaxe, la carte, les entités."""
    doc = SceneDocument.blank(name=name, width=width, height=height)
    for layer_name, asset, props in (
            ("Far stars", FAR_STARS, {"factor_x": 0.1, "factor_y": 0.0, "speed_x": -6.0,
                                      "depth": 10}),
            ("Near stars", NEAR_STARS, {"factor_x": 0.4, "factor_y": 0.0, "speed_x": -20.0,
                                        "depth": 5})):
        layer = EntityData.create(layer_name, 0, 0)
        layer.add_component("Parallax").props.update(asset=asset, repeat_x=True, **props)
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
    zoom = options.setdefault("zoom", camera_zoom(height))
    options.setdefault("view", (width / zoom, height / zoom))
    tilemap, entities = build_level(rows, **options)
    map_file = f"maps/{name}.tmj"
    (root / "maps").mkdir(parents=True, exist_ok=True)
    tilemap.save(root / map_file)
    path = root / "scenes" / f"{name}.scene"
    path.parent.mkdir(parents=True, exist_ok=True)
    build_scene(name, map_file, entities, width, height).save(path)
    return path


def write_project_files(root: Path, name: str, width: int, height: int) -> Path:
    """Images et premier niveau (:data:`STARTER_LEVEL`) d'un projet Shoot'em up ;
    rend le chemin de la scène."""
    write_images(root)
    write_hud(root)
    return write_level(root, name, STARTER_LEVEL, width, height,
                       boss_actions=[{"action": "restart"}])


def hud() -> dict:
    """Menu ``hud`` du modèle : le score et le meilleur score (la vie du joueur
    est toujours affichée)."""
    return {"elements": [
        {"type": "text", "text": "Score {score}", "anchor": "top_right", "x": -90, "y": 25,
         "size": 18},
        {"type": "text", "text": "Record {meilleur_score}", "anchor": "top_right", "x": -90,
         "y": 48, "size": 14, "color": "#a0a0a0"},
    ]}


def write_hud(root: Path) -> None:
    """Écrit ``menus/hud.json`` (:func:`hud`) dans ``root``."""
    path = Path(root) / "menus" / "hud.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(hud(), indent=2, ensure_ascii=False), encoding="utf-8")
