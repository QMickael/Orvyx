"""Écrit la démo donjon d'Orvyx dans ``orvyx/examples/dungeon``.

Outil de développement (non livré dans le paquet) : une action-aventure vue
de dessus, construite avec le modèle Top-down (:mod:`orvyx.core.topdown_template`).
Cinq salles : l'entrée, le bassin, l'énigme du bloc, la crypte, le gardien.
Tout passe par les composants du moteur (Chest, Lock, Switch, Pushable,
Health, Attack, Damage, Brain), sans script :

1. l'entrée : un coffre donne une petite clé, qui ouvre la porte du bassin ;
2. le bassin : un levier ouvre la grille de l'est ; la porte du gardien
   (nord) veut la grande clé ;
3. l'énigme : un bloc poussé dans un couloir jusqu'à la dalle ouvre la
   grille d'un coffre (une petite clé) ;
4. la crypte (ouest, derrière une porte verrouillée) : des squelettes, et le
   coffre de la grande clé ;
5. le gardien : une gelée géante ; vaincue, elle ouvre la grille de
   l'escalier, qui finit la partie.

Relancer après une modification :

.. code-block:: bash

    .venv/bin/python tools/examples/dungeon.py
"""

from __future__ import annotations

import json
import math
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import pixel_people as people  # noqa: E402
from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import topdown_art as art  # noqa: E402
from orvyx.core import topdown_template as td  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "dungeon"
WIDTH, HEIGHT = 960, 540
SKELETON = "assets/sprites/squelette.png"
GUARDIAN = "assets/sprites/gardien.png"
COLUMNS, ROWS = 78, 52

#: Les salles : (colonne, ligne, largeur, hauteur) en cases.
ROOMS = {
    "Gardien": (25, 4, 28, 13),
    "Escalier": (37, 1, 3, 2),
    "Bassin": (25, 19, 28, 16),
    "Crypte": (1, 19, 22, 16),
    "Énigme": (55, 19, 22, 16),
    "Entrée": (28, 37, 22, 13),
}


# ── Le plan ──────────────────────────────────────────────────────────────────

def _plan() -> list[str]:
    grid = [["#"] * COLUMNS for _ in range(ROWS)]

    def room(c, r, w, h):
        for j in range(r, r + h):
            for i in range(c, c + w):
                grid[j][i] = "."

    def put(c, r, text):
        for i, ch in enumerate(text):
            grid[r][c + i] = ch

    for c, r, w, h in ROOMS.values():
        room(c, r, w, h)
    # Passages entre les salles (murs de deux cases) : porte côté de la salle d'arrivée.
    put(38, 35, ".")
    put(38, 36, "L")                                # entrée → bassin : petite clé
    put(53, 27, "g.")                               # bassin → énigme : grille du levier
    put(23, 27, ".")
    put(24, 27, "L")                                # bassin → crypte : petite clé
    put(38, 17, ".")
    put(38, 18, "B")                                # bassin → gardien : grande clé
    put(38, 3, "X")                                 # gardien → escalier : grille
    put(38, 1, "S")

    # L'entrée.
    put(33, 41, "k")
    put(44, 40, "e")
    put(31, 46, "e")
    put(38, 47, "P")
    # Le bassin : l'eau au milieu, le levier au fond à gauche.
    for r, text in ((23, "..~~~~~~.."), (24, ".~~~~~~~~."), (25, "~~~~~~~~~~"),
                    (26, "~~~~~~~~~~"), (27, "~~~~~~~~~~"), (28, "~~~~~~~~~~"),
                    (29, ".~~~~~~~~."), (30, "..~~~~~~..")):
        put(34, r, text)
    put(26, 20, "l")
    put(30, 22, "e")
    put(48, 24, "e")
    put(46, 31, "e")
    put(27, 33, "h")
    # L'énigme : le bloc à pousser jusqu'à la dalle, dans un couloir sans issue.
    put(59, 29, "###############")
    put(59, 30, ".......O..._###")
    put(59, 31, "###############")
    # La grille de la dalle ferme le réduit du coffre.
    for r in range(19, 24):
        put(69, r, "#")
    put(69, 24, "#####G##")
    put(72, 21, "k")
    put(58, 22, "s")
    put(64, 33, "s")
    put(75, 33, "h")
    # La crypte : squelettes, coffre de la grande clé.
    put(11, 26, "K")
    put(6, 21, "s")
    put(17, 22, "s")
    put(5, 31, "s")
    put(19, 33, "h")
    # Des torches au mur nord de chaque salle, régulièrement espacées.
    for name, (c, r, w, h) in ROOMS.items():
        if name == "Escalier":
            continue
        count = max(2, w // 7)
        for k in range(count):
            col = c + round((k + 0.5) * w / count)
            if grid[r][col] == "." and grid[r - 1][col] == "#":
                grid[r][col] = "T"
    # Le gardien.
    put(38, 9, "W")
    put(27, 15, "h")
    put(50, 15, "h")
    return ["".join(line) for line in grid]


# ── Ennemis ──────────────────────────────────────────────────────────────────



def make_skeleton(x: float, y: float, name: str) -> EntityData:
    """Un squelette : il voit de loin, s'approche et frappe de son épée."""
    skeleton = EntityData.create(name, x, y)
    skeleton.tags = ["enemy"]
    skeleton.add_component("Sprite").props["asset"] = SKELETON
    skeleton.add_component("Animation").props.update(columns=4, rows=4,
                                                     directions="down,left,right,up", fps=6.0,
                                                     **td.PERSON_CLIPS)
    skeleton.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    w, h, dy = td.PERSON_BOX
    skeleton.add_component("BoxCollider").props.update(width=w, height=h, offset_y=dy)
    skeleton.add_component("Health").props.update(maximum=3, current=3, invulnerable=0.0,
                                                  death_effect="dust")
    skeleton.add_component("Attack").props.update(
        amount=1, target="player", range=12.0, width=12.0, windup=0.4, cooldown=1.3,
        knockback=150.0, stun=0.2, effect="sparkles")
    skeleton.add_component("Brain").props.update(behaviour="chase", speed=32.0, run_speed=40.0,
                                                 sight=120.0)
    return skeleton


def make_guardian(x: float, y: float, name: str = "Gardien") -> EntityData:
    """Le gardien : une gelée géante qui recule quand on la touche ; en furie
    sous la moitié de sa vie.
    Vaincu, il met la variable ``gardien`` à vrai (la grille de l'escalier)."""
    guardian = EntityData.create(name, x, y)
    guardian.tags = ["enemy"]
    guardian.add_component("Sprite").props["asset"] = GUARDIAN
    guardian.add_component("Animation").props.update(columns=2, rows=1, directions="down",
                                                     idle="0,1", walk="0,1", fps=3.0)
    guardian.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0, mass=4.0)
    guardian.add_component("BoxCollider").props.update(width=24.0, height=14.0, offset_y=8.0)
    guardian.add_component("Health").props.update(
        maximum=14, current=14, invulnerable=0.2, steady=True, death_effect="dust",
        on_death=[{"action": "camera_shake", "intensity": 4, "duration": 0.5},
                  {"action": "set", "var": "gardien", "value": True},
                  {"action": "set", "var": "combat", "value": False}])
    guardian.add_component("Damage").props.update(amount=2, knockback=220.0, reach=8.0)
    # Il recule après chaque coup reçu (une ouverture), revient ; en furie sous la moitié.
    hit = {"check": "event", "event": "health.hit"}
    guardian.add_component("Brain").props.update(
        behaviour="chase", speed=26.0, run_speed=32.0, sight=150.0, give_up=5000.0, states=[
            {"name": "Approche", "behaviour": "chase", "x": 40, "y": 40, "transitions": [
                {"to": "Furie", "when": {"check": "health_below", "percent": 50}},
                {"to": "Recul", "when": hit}]},
            {"name": "Recul", "behaviour": "flee", "run_speed": 70.0, "x": 40, "y": 160,
             "transitions": [{"to": "Approche", "when": {"check": "timer", "seconds": 0.8}}]},
            {"name": "Furie", "behaviour": "chase", "run_speed": 52.0, "x": 260, "y": 40,
             "enter": [{"action": "camera_shake", "intensity": 3, "duration": 0.6}],
             "transitions": [{"to": "Repli", "when": hit}]},
            {"name": "Repli", "behaviour": "flee", "run_speed": 80.0, "x": 260, "y": 160,
             "transitions": [{"to": "Furie", "when": {"check": "timer", "seconds": 0.5}}]}])
    return guardian


LEGEND = {
    "s": (make_skeleton, "Squelette"),
    "W": (make_guardian, "Gardien"),
    "K": (lambda x, y, n: td.make_chest(x, y, td.BIG_KEY, n), "Coffre de la grande clé"),
    "B": (lambda x, y, n: td.make_door(x, y, td.BIG_KEY, n, td.BOSS_DOOR_IMAGE), "Porte du gardien"),
    "X": (lambda x, y, n: td.make_gate(x, y, "gardien", n), "Grille de l'escalier"),
    "T": (lambda x, y, n: td.make_torch(x, y - 5, n), "Torche"),
}

#: Le donjon dans le noir : les torches et la lanterne du héros éclairent.
DARKNESS = {"ambient": "#5c5878", "glow": 0.55, "vignette": 0.6, "saturation": 1.1,
            "contrast": 1.08, "brightness": 1.05, "tint": "#fff0e4"}
#: La lanterne du héros : un halo qui le suit.
LANTERN = {"color": "#ffd8a0", "radius": 72.0, "intensity": 0.75, "flicker": 0.15}


# ── Menus et textes ──────────────────────────────────────────────────────────

HUD = {
    "elements": [
        {"type": "image", "image": td.KEY_ICON, "anchor": "top_left", "x": 30, "y": 55,
         "width": 24, "height": 24},
        {"type": "text", "text": "hud.keys", "anchor": "top_left", "x": 64, "y": 55,
         "size": 18},
        {"type": "image", "image": td.BIG_KEY_ICON, "anchor": "top_left", "x": 110, "y": 55,
         "width": 24, "height": 24, "if": {"check": "has_item", "item": td.BIG_KEY}},
        {"type": "bar", "entity": "Gardien", "anchor": "bottom", "y": -30, "width": 320,
         "height": 12, "color": "#7bc043", "if": "combat"},
    ],
}

VICTORY = {
    "opaque": True, "back": False,
    "elements": [
        {"type": "text", "text": "victory.title", "size": 36, "margin": 30},
        {"type": "text", "text": "victory.text", "margin": 30},
        {"type": "button", "text": "victory.again", "action": {"action": "new_game"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
        {"type": "button", "text": "menu.quit_game", "action": {"action": "quit"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.keys": "× {items[cle]}",
        "item.cle": "Petite clé", "item.grande_cle": "Grande clé",
        "victory.title": "Le donjon est vaincu !",
        "victory.text": "Le gardien est tombé, l'escalier mène à la lumière.",
        "victory.again": "Rejouer"}},
    "en": {"language": "English", "texts": {
        "hud.keys": "× {items[cle]}",
        "item.cle": "Small key", "item.grande_cle": "Big key",
        "victory.title": "The dungeon is cleared!",
        "victory.text": "The guardian has fallen; the stairs lead to the light.",
        "victory.again": "Play again"}},
}


def title_background() -> px.Canvas:
    """Fond du menu titre : un mur de moellons, une grande arche ouverte sur
    l'escalier qui s'enfonce dans le noir, deux torches et leurs halos."""
    w, h = vitrine.TITLE_SIZE
    c = px.Canvas(w, h)
    stone = px.ramp("#4a4c6a", 6)
    for y in range(h):
        for x in range(w):
            row = y // 14
            shift = 12 if row % 2 else 0
            joint = y % 14 == 13 or (x + shift) % 24 == 23
            level = 0.42 + (px.fbm(x / 9, y / 7, 3, seed=2) - 0.5) * 0.35
            level += (px.hash01((x + shift) // 24, row, 9) - 0.5) * 0.2
            if y % 14 == 0 or (x + shift) % 24 == 0:
                level += 0.12
            c.ramp_pixel(x, y, stone, 0.05 if joint else level)
    # l'arche : un trou noir, l'escalier qui descend, une lueur tout au fond
    cx, top, bottom, half = w / 2, 92, h, 92
    for y in range(top - half, bottom):
        for x in range(int(cx - half - 12), int(cx + half + 12)):
            dy = max(0.0, top - y)
            inner = (x - cx) ** 2 + dy * dy
            if inner <= half * half:
                depth = (y - top + half) / (bottom - top + half)
                glow = max(0.0, 1 - math.hypot(x - cx, y - 150) / 70)
                col = px.mix((6, 5, 12), (120, 60, 30), glow ** 1.6 * 0.8)
                if y > 150 and (y - 150) % 10 < 2:
                    col = px.mix(col, (60, 50, 60), 0.5 * (1 - depth))      # nez des marches
                c.set(x, y, col)
            elif inner <= (half + 12) ** 2:                                # voussoirs
                angle = math.atan2(dy, x - cx)
                joint = int(angle / math.pi * 13) != int((angle + 0.02) / math.pi * 13)
                level = 0.75 - (x - cx + half) / (2 * half) * 0.4
                c.ramp_pixel(x, y, px.ramp("#7a7c98", 6), 0.1 if joint else level)
    # les marches vues de face, de plus en plus étroites
    for k in range(8):
        y0 = h - 14 - k * 11
        inset = k * 8
        for y in range(y0, y0 + 11):
            for x in range(int(cx - half + 14 + inset), int(cx + half - 14 - inset)):
                level = 0.55 - k * 0.07 - (0.25 if y >= y0 + 8 else 0)
                c.set(x, y, px.shade(px.ramp("#6a6478", 5)[2], max(0.1, level * 1.4)))
    # deux torches, et leur lumière sur la pierre
    for tx in (cx - half - 52, cx + half + 40):
        ty = 108
        for y in range(ty - 70, ty + 70):
            for x in range(int(tx - 70), int(tx + 70)):
                d = math.hypot(x - tx - 8, y - ty) / 70
                if 0 <= x < w and 0 <= y < h and d < 1:
                    r, g, b, _ = c.get(x, y)
                    k = (1 - d) ** 2 * 0.9
                    c.set(x, y, (min(255, round(r + 255 * k * 0.55)), min(255, round(g + 150 * k * 0.5)),
                                 min(255, round(b + 60 * k * 0.3))))
        flame = art.torch(0)
        c.paste(flame.image.resize((32, 32), 0), int(tx) - 8, ty - 24)
    # un squelette qui guette, une gelée au pied de l'arche
    skel = people.small_frame(people.SKELETON, "right", 0)
    c.paste(skel.image.resize((32, 32), 0), int(cx - half - 70), h - 44)
    slime = art.slime_sheet("#9a52c8", size=32, crown=True)
    part = px.Canvas(32, 32)
    part.image.paste(slime.image.crop((0, 0, 32, 32)))
    c.paste(part, int(cx + half + 30), h - 40)
    return c


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Top-down", title="Le Donjon", author="Orvyx",
        width=WIDTH, height=HEIGHT, render_mode="nearest", gravity=False,
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()
    (root / "maps" / "main.tmj").unlink()
    td.write_items(root, {td.KEY: "item.cle", td.BIG_KEY: "item.grande_cle"})
    people.small_sheet(people.SKELETON).save(root / SKELETON)
    art.slime_sheet("#9a52c8", size=32, crown=True).save(root / GUARDIAN)
    gc, gr, gw, gh = ROOMS["Gardien"]
    td.write_level(
        root, "donjon", _plan(), WIDTH, HEIGHT, legend=LEGEND,
        exit_actions=[{"action": "open_menu", "menu": "victory"}],
        zones=[("Salle du gardien", gc, gr + 2, gw, gh - 2,
                {"action": json.dumps({"action": "set", "var": "combat", "value": True})})])
    scene_path = root / "scenes" / "donjon.scene"
    doc = SceneDocument.load(scene_path)
    hero = next(e for e in doc.entities if "player" in e.tags)
    hero.add_component("Light").props.update(LANTERN)
    doc.save(scene_path)
    vitrine.add_ambience(scene_path, DARKNESS)
    vitrine.write_title(root, title_background(),
                        px.logo("LE DONJON", "#f0a850", scale=6, outline=(26, 16, 24), shadow=3),
                        background="#0e0c16", color="#efe6dc", selected="#ffb85a",
                        flow_y="42%")
    data["scenes"] = ["scenes/donjon.scene"]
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
