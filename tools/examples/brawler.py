"""Écrit la démo beat'em up d'Orvyx dans ``orvyx/examples/brawler``.

Outil de développement (non livré dans le paquet) : une rue en tuiles, des
combattants dessinés pixel par pixel, trois arènes et leurs vagues, un boss
à états (Cerveau), un HUD (vie, score, « GO → », vie du boss), un menu titre
et un écran de victoire. Tout passe par les composants du moteur (Attack,
Health, Brain, Wave), sans script. Relancer après une modification :

.. code-block:: bash

    .venv/bin/python tools/examples/brawler.py
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import parallax  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument, TilemapObject, TilesetRef  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "brawler"
WIDTH, HEIGHT = 960, 540
ZOOM = 2.0
TILE = 16
COLUMNS, ROWS = 150, 17                       # 2400 × 272 pixels
STREET_TOP = 10 * TILE                        # haut de la bande où l'on marche
TILESET = "assets/tilemaps/rue.png"
SKYLINE = "assets/backgrounds/toits.png"
HERO = "assets/sprites/heros.png"
THUG = "assets/sprites/voyou.png"
QUICK = "assets/sprites/rapide.png"
BOSS = "assets/sprites/boss.png"
APPLE = "assets/sprites/pomme.png"

#: Tuiles : façade, fenêtre, bord du toit, porte, trottoir, bordure, route, ligne.
BRICK, WINDOW, ROOF, DOOR, SIDEWALK, CURB, ROAD, LINE = range(8)

#: Combattants : cellule (largeur, hauteur) et colonnes de leur planche.
FIGHTER_CELL = (24, 32)
BOSS_CELL = (30, 40)
FRAMES = 8                                    # repos, marche ×2, coup ×2, pied, garde, sonné
CLIPS = {"idle": "0", "walk": "1,0,2,0", "attack": "3", "attack2": "4", "attack3": "5",
         "guard": "6", "hurt": "7"}

#: Arènes : (nom, x, largeur) en pixels ; elles font la largeur de la vue.
VIEW_W = round(WIDTH / ZOOM)
ARENAS = (("Carrefour", 560, VIEW_W), ("Marché", 1200, VIEW_W), ("Impasse", 1920, VIEW_W))


# ── Images ───────────────────────────────────────────────────────────────────

def _noise(x: int, y: int) -> int:
    return (x * 37 + y * 101 + (x * y) % 5) % 6


def _tile(tile: int, x: int, y: int) -> tuple[int, int, int, int]:
    n = _noise(x, y)
    if tile in (BRICK, WINDOW, ROOF, DOOR):
        row = y // 4
        mortar = y % 4 == 3 or (x + (4 if row % 2 else 0)) % 8 == 7
        brick = (90, 70, 80, 255) if mortar else (150 + n * 3, 75 + n * 2, 70, 255)
        if tile == WINDOW and 3 <= x <= 12 and 2 <= y <= 13:
            if x in (3, 12) or y in (2, 13) or x == 7 or y == 7:
                return 60, 50, 60, 255
            return (250, 220, 120, 255) if (x + y) % 9 else (255, 240, 170, 255)
        if tile == ROOF and y < 5:
            return (70, 70, 85, 255) if y < 3 else (50, 50, 60, 255)
        if tile == DOOR and 2 <= x <= 13:
            if x in (2, 13) or y == 0:
                return 60, 40, 30, 255
            return (110, 70, 45, 255) if x % 4 else (90, 55, 35, 255)
        return brick
    if tile == SIDEWALK:
        if y == 15 or x == 15:
            return 120, 120, 130, 255
        return 170 + n * 2, 170 + n * 2, 175 + n * 2, 255
    if tile == CURB:
        if y < 4:
            return 200, 200, 205, 255
        if y < 6:
            return 110, 110, 120, 255
        return 70 + n, 70 + n, 80 + n, 255
    base = (70 + n, 70 + n, 80 + n, 255)
    if tile == LINE and 7 <= y <= 8 and x < 10:
        return 230, 220, 150, 255
    return base


def _skyline(x: int, y: int) -> tuple[int, int, int, int]:
    """Toits lointains : silhouettes sombres, quelques fenêtres."""
    block = x // 20
    top = 6 + (block * 7) % 17
    if y < top:
        return 0, 0, 0, 0
    if (x % 20) in (4, 5, 12, 13) and (y - top) % 6 == 3 and (block + y) % 3:
        return 240, 200, 110, 255
    return 40, 45, 75, 255


def _fighter(colors: dict, cell: tuple[int, int]):
    """Peintre d'une planche de combattant (``FRAMES`` colonnes ; lignes :
    droite, gauche), dessiné dans un repère de 24 × 32 mis à l'échelle."""
    w, h = cell
    scale = w / 24

    def paint(x: int, y: int) -> tuple[int, int, int, int]:
        frame, row = x // w, y // h
        bx, by = (x % w) / scale, (y % h) / scale
        if row == 1:
            bx = 23.99 - bx
        lean = -2 if frame == 7 else (1 if frame in (3, 4) else 0)
        skin, dark = colors["skin"], colors["shade"]

        def box(x0, x1, y0, y1):
            return x0 <= bx <= x1 + 0.99 and y0 <= by <= y1 + 0.99

        # Bras de devant et poing (au-dessus de tout).
        if frame == 3 and (box(15, 21, 12, 13) or box(21, 23, 11, 14)):
            return skin if bx < 21 else colors["glove"]
        if frame == 4 and (box(10, 21, 14, 15) or box(21, 23, 13, 16)):
            return skin if bx < 21 else colors["glove"]
        if frame == 6 and (box(16, 17, 5, 13) or box(19, 20, 6, 13)):
            return colors["glove"] if by < 8 else skin
        if frame in (0, 1, 2, 5) and box(15 + lean, 16 + lean, 11, 18):
            return skin
        if frame == 4 and box(15, 16, 11, 14):
            return skin
        # Tête.
        hx = 12 + lean
        if math.hypot(bx - hx, by - 6) < 4.3:
            if round(bx) == hx + 2 and round(by) == 6:
                return 20, 20, 25, 255                          # l'œil
            if by < 3.5 or bx < hx - 1.5:
                return colors["hair"]
            return skin
        # Corps.
        if box(8 + lean, 15 + lean, 10, 19):
            return colors["shirt"]
        if box(8, 15, 20, 20):
            return colors["belt"]
        # Jambes.
        legs = {1: (-2, 2), 2: (1, -1)}.get(frame, (0, 0))
        if frame == 5:
            if box(14, 22, 18, 20) or box(12, 14, 20, 22):
                return colors["pants"] if bx < 21 else colors["shoes"]
        for i, (x0, x1) in enumerate(((9, 11), (12, 14))):
            if frame == 5 and i == 1:
                continue
            dx = legs[i]
            if box(x0 + dx, x1 + dx, 21, 31):
                return colors["shoes"] if by >= 29.5 else colors["pants"]
        # Bras de derrière.
        if frame == 7 and box(3, 7, 9, 10):
            return dark
        if frame in (0, 1, 2, 3, 5) and box(6, 7, 11, 17):
            return dark
        return 0, 0, 0, 0

    return paint


def _apple(x: int, y: int) -> tuple[int, int, int, int]:
    if x in (5, 6) and y < 3:
        return 90, 60, 30, 255
    if 7 <= x <= 9 and 1 <= y <= 2:
        return 80, 170, 70, 255
    d = math.hypot(x - 5.5, y - 7)
    if d > 4.8:
        return 0, 0, 0, 0
    return (255, 170, 170, 255) if (x, y) == (4, 5) else (210, 40, 50, 255)


HERO_COLORS = {"skin": (240, 195, 150, 255), "shade": (200, 150, 110, 255),
               "hair": (60, 40, 25, 255), "shirt": (240, 240, 245, 255),
               "belt": (30, 30, 30, 255), "pants": (40, 70, 160, 255),
               "shoes": (30, 30, 35, 255), "glove": (210, 40, 40, 255)}
THUG_COLORS = {**HERO_COLORS, "skin": (200, 150, 110, 255), "shade": (160, 115, 80, 255),
               "hair": (20, 20, 20, 255), "shirt": (200, 50, 50, 255),
               "pants": (60, 60, 65, 255), "glove": (200, 150, 110, 255)}
QUICK_COLORS = {**HERO_COLORS, "skin": (230, 190, 160, 255), "hair": (230, 200, 60, 255),
                "shirt": (60, 170, 90, 255), "pants": (30, 30, 40, 255),
                "glove": (230, 190, 160, 255)}
BOSS_COLORS = {**HERO_COLORS, "skin": (180, 130, 100, 255), "shade": (140, 100, 75, 255),
               "hair": (180, 130, 100, 255), "shirt": (100, 50, 140, 255),
               "belt": (220, 180, 50, 255), "pants": (50, 30, 70, 255),
               "glove": (40, 40, 40, 255)}


def write_images(root: Path) -> None:
    """Écrit les images de la démo."""
    write = parallax.write_png
    write(root / TILESET, TILE * 8, TILE, lambda x, y: _tile(x // TILE, x % TILE, y))
    write(root / SKYLINE, 240, 32, _skyline)
    for path, colors, cell in ((HERO, HERO_COLORS, FIGHTER_CELL), (THUG, THUG_COLORS, FIGHTER_CELL),
                               (QUICK, QUICK_COLORS, FIGHTER_CELL), (BOSS, BOSS_COLORS, BOSS_CELL)):
        write(root / path, cell[0] * FRAMES, cell[1] * 2, _fighter(colors, cell))
    write(root / APPLE, 12, 12, _apple)


# ── Carte ────────────────────────────────────────────────────────────────────

def build_map() -> TilemapDocument:
    """La rue : façades en haut (des murs), trottoir et chaussée où l'on se bat."""
    doc = TilemapDocument(COLUMNS, ROWS, TILE, TILE)
    doc.add_tileset(TilesetRef(1, "rue", f"../{TILESET}", TILE, TILE,
                               image_width=TILE * 8, image_height=TILE))
    ground = doc.layers[0]
    ground.name = "Rue"
    for c in range(COLUMNS):
        ground.set(c, 2, ROOF + 1)
        for r in range(3, 10):
            window = r in (4, 7) and c % 4 == 1
            door = r == 9 and c % 12 == 6
            ground.set(c, r, (WINDOW if window else DOOR if door else BRICK) + 1)
        for r in (10, 11):
            ground.set(c, r, SIDEWALK + 1)
        ground.set(c, 12, CURB + 1)
        for r in range(13, ROWS):
            ground.set(c, r, (LINE if r == 14 and c % 2 == 0 else ROAD) + 1)
    walls = doc.add_object_layer("Collisions")
    walls.add_object(TilemapObject(0, "Façades", "rect", 0, 0, COLUMNS * TILE, STREET_TOP))
    events = doc.add_object_layer("Événements")
    for name, x, width in ARENAS:
        last = name == ARENAS[-1][0]
        end = ([{"action": "wait", "seconds": 1.0},
                {"action": "open_menu", "menu": "victory"}] if last
               else [{"action": "set", "var": "go", "value": True}])
        events.add_object(TilemapObject(0, name, "rect", x, 0, width, ROWS * TILE, properties={
            "arene": True,
            "action": json.dumps({"action": "set", "var": "go", "value": False}),
            "fin": json.dumps(end, ensure_ascii=False)}))
    return doc


# ── Entités ──────────────────────────────────────────────────────────────────

def _animated(entity: EntityData, sheet: str) -> None:
    entity.add_component("Sprite").props["asset"] = sheet
    entity.add_component("Animation").props.update(columns=FRAMES, rows=2,
                                                   directions="right,left", fps=8.0, **CLIPS)


def _body(entity: EntityData, width: float, height: float, offset_y: float,
          mass: float = 1.0) -> None:
    entity.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0, mass=mass)
    entity.add_component("BoxCollider").props.update(width=width, height=height,
                                                     offset_y=offset_y)


def make_player(x: float, y: float) -> EntityData:
    """Le héros : suite de trois coups, garde, une caméra qui le suit."""
    player = EntityData.create("Player", x, y)
    player.tags = ["player"]
    _animated(player, HERO)
    _body(player, 14.0, 8.0, 12.0)
    player.add_component("PlayerController").props.update(speed=90.0, guard=True)
    player.add_component("Health").props.update(maximum=12, current=12, invulnerable=0.8)
    player.add_component("Attack").props.update(
        amount=1, target="enemies", range=16.0, width=14.0, cooldown=0.22, knockback=120.0,
        effect="sparkles", stun=0.45, combo=3, finisher=1, shake=1.5)
    camera = EntityData.create("Camera", x, y)
    camera.add_component("Camera").props.update(is_main=True, zoom=ZOOM, smoothing=0.1,
                                                bg_color="#26304f")
    player.children.append(camera)
    return player


#: Sortes d'ennemis : image, vie, points, réglages d'attaque et de Cerveau.
ENEMIES = {
    "Voyou": {"sheet": THUG, "life": 4, "score": 100,
              "attack": {"amount": 1, "range": 14.0, "windup": 0.35, "cooldown": 1.2,
                         "knockback": 140.0, "stun": 0.3, "shake": 2.0},
              "brain": {"run_speed": 45.0}},
    # Il frappe vite, puis recule quand on le touche (états du Cerveau).
    "Rapide": {"sheet": QUICK, "life": 3, "score": 150,
               "attack": {"amount": 1, "range": 12.0, "windup": 0.18, "cooldown": 0.8,
                          "knockback": 100.0, "stun": 0.25, "shake": 1.0},
               "brain": {"run_speed": 70.0, "states": [
                   {"name": "Approche", "behaviour": "chase", "x": 40, "y": 40, "transitions": [
                       {"to": "Recul", "when": {"check": "event", "event": "health.hit"}}]},
                   {"name": "Recul", "behaviour": "flee", "run_speed": 80.0, "x": 260, "y": 40,
                    "transitions": [{"to": "Approche",
                                     "when": {"check": "timer", "seconds": 0.8}}]}]}},
    # Le boss : plus lent, plus lourd ; en furie sous la moitié de sa vie.
    "Boss": {"sheet": BOSS, "life": 24, "score": 1000, "cell": BOSS_CELL, "steady": True,
             "attack": {"amount": 2, "range": 18.0, "width": 18.0, "windup": 0.5,
                        "cooldown": 1.4, "knockback": 260.0, "stun": 0.5, "shake": 4.0,
                        "effect": "dust"},
             "brain": {"run_speed": 35.0, "states": [
                 {"name": "Approche", "behaviour": "chase", "x": 40, "y": 40, "transitions": [
                     {"to": "Furie", "when": {"check": "health_below", "percent": 50}}]},
                 {"name": "Furie", "behaviour": "chase", "run_speed": 60.0, "x": 260, "y": 40,
                  "enter": [{"action": "camera_shake", "intensity": 5, "duration": 0.6}]}]}},
}


def make_enemy(kind: str, name: str, x: float, y: float, arena: str, wave: int,
               enter: str = "here", delay: float = 0.0) -> EntityData:
    """Un ennemi de la sorte ``kind``, qui arrive avec la vague ``wave`` de ``arena``."""
    spec = ENEMIES[kind]
    enemy = EntityData.create(name, x, y)
    enemy.tags = ["enemy"]
    _animated(enemy, spec["sheet"])
    if spec.get("cell") == BOSS_CELL:
        _body(enemy, 20.0, 10.0, 15.0, mass=4.0)
    else:
        _body(enemy, 14.0, 8.0, 12.0)
    enemy.add_component("Health").props.update(
        maximum=spec["life"], current=spec["life"], invulnerable=0.0, blink=False,
        steady=spec.get("steady", False),
        death_effect="dust", on_death=[{"action": "add", "var": "score", "value": spec["score"]}])
    enemy.add_component("Attack").props.update({"target": "player", "effect": "sparkles",
                                                **spec["attack"]})
    brain = {"behaviour": "chase", "sight": 600.0, "give_up": 5000.0, "grid": 0.0,
             "speed": 40.0, **spec["brain"]}
    enemy.add_component("Brain").props.update(brain)
    enemy.add_component("Wave").props.update(arena=arena, wave=wave, enter=enter, delay=delay)
    return enemy


def make_apple(name: str, x: float, y: float) -> EntityData:
    """Une pomme qui rend trois points de vie."""
    apple = EntityData.create(name, x, y)
    apple.add_component("Sprite").props["asset"] = APPLE
    apple.add_component("Pickup").props.update(heal=3, reach=6.0)
    return apple


def build_entities() -> list[EntityData]:
    """Pommes, ennemis de chaque vague, puis le joueur."""
    entities = [make_apple("Pomme 1", 1120, 200), make_apple("Pomme 2", 1820, 230)]
    waves = [
        ("Carrefour", 1, [("Voyou", 900, 190, "here", 0.0), ("Voyou", 0, 235, "right", 0.6)]),
        ("Carrefour", 2, [("Rapide", 0, 200, "left", 0.0), ("Voyou", 0, 225, "right", 1.0)]),
        ("Marché", 1, [("Rapide", 0, 185, "right", 0.0), ("Rapide", 0, 240, "left", 0.4)]),
        ("Marché", 2, [("Voyou", 0, 200, "right", 0.0), ("Voyou", 0, 245, "right", 0.8),
                       ("Rapide", 0, 215, "left", 1.5)]),
        ("Impasse", 1, [("Boss", 2280, 215, "here", 0.0), ("Voyou", 0, 190, "left", 4.0),
                        ("Rapide", 0, 240, "right", 9.0)]),
    ]
    counts: dict[str, int] = {}
    for arena, wave, members in waves:
        ax = next(x for n, x, _w in ARENAS if n == arena)
        for kind, x, y, enter, delay in members:
            counts[kind] = counts.get(kind, 0) + 1
            name = kind if kind == "Boss" else f"{kind} {counts[kind]}"
            entities.append(make_enemy(kind, name, x or ax + VIEW_W / 2, y, arena, wave,
                                       enter, delay))
    entities.append(make_player(80, 200))
    return entities


def build_scene() -> SceneDocument:
    """La scène : toits lointains en parallaxe, la rue, les entités."""
    doc = SceneDocument.blank(name="rue", width=WIDTH, height=HEIGHT)
    skyline = EntityData.create("Skyline", 0, 0)
    skyline.add_component("Parallax").props.update(asset=SKYLINE, factor_x=0.3, factor_y=1.0,
                                                   repeat_x=True)
    doc.entities.append(skyline)
    street = EntityData.create("Map", 0, 0)
    street.add_component("TilemapRenderer").props["asset"] = "maps/rue.tmj"
    doc.entities.append(street)
    doc.entities.extend(build_entities())
    doc.mark_saved()
    return doc


# ── Menus et textes ──────────────────────────────────────────────────────────

HUD = {
    "elements": [
        {"type": "text", "text": "hud.score", "anchor": "top_right", "x": -90, "y": 25,
         "size": 18},
        {"type": "bar", "entity": "Boss", "anchor": "bottom", "y": -30, "width": 320,
         "height": 12, "color": "#e08a2c"},
        {"type": "text", "text": "hud.go", "anchor": "right", "x": -70, "size": 30,
         "color": "#ffd966", "if": "go"},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.score", "margin": 12},
        {"type": "text", "text": "menu.new_record", "color": "#ffd966", "margin": 18,
         "if": {"check": "new_record"}},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.score": "SCORE {score}", "hud.go": "GO →",
        "victory.title": "La rue est à toi !", "victory.score": "Score : {score}",
        "victory.again": "Rejouer"}},
    "en": {"language": "English", "texts": {
        "hud.score": "SCORE {score}", "hud.go": "GO →",
        "victory.title": "The street is yours!", "victory.score": "Score: {score}",
        "victory.again": "Play again"}},
}


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Empty", title="Baston !", author="Orvyx",
        width=WIDTH, height=HEIGHT, render_mode="nearest", gravity=False,
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()
    write_images(root)
    (root / "maps").mkdir(parents=True, exist_ok=True)
    build_map().save(root / "maps" / "rue.tmj")
    build_scene().save(root / "scenes" / "rue.scene")
    data["scenes"] = ["scenes/rue.scene"]
    data["engine"]["title_screen"] = True
    data["version"] = "1.0"
    core_project.write_project(core_project.project_file_path(root, data), data)
    write_json(root / "menus" / "hud.json", HUD)
    write_json(root / "menus" / "victory.json", VICTORY)
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", texts)
    return root


if __name__ == "__main__":
    print(build())
