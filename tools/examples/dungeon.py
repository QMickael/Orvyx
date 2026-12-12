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
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import parallax  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import topdown_template as td  # noqa: E402
from orvyx.core.scene import EntityData  # noqa: E402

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
    # Le gardien.
    put(38, 9, "W")
    put(27, 15, "h")
    put(50, 15, "h")
    return ["".join(line) for line in grid]


# ── Ennemis ──────────────────────────────────────────────────────────────────

SKELETON_COLORS = {"skin": (230, 226, 210, 255), "hair": (200, 196, 180, 255),
                   "tunic": (110, 100, 120, 255), "belt": (70, 60, 70, 255),
                   "legs": (200, 196, 180, 255), "blade": (170, 170, 180, 255)}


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
}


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
    parallax.write_png(root / SKELETON, td.PERSON_CELL * 4, td.PERSON_CELL * 4,
                       td.person_painter(SKELETON_COLORS))
    parallax.write_png(root / GUARDIAN, 64, 32,
                       td.slime_painter((150, 80, 190, 255), size=32, crown=True))
    gc, gr, gw, gh = ROOMS["Gardien"]
    td.write_level(
        root, "donjon", _plan(), WIDTH, HEIGHT, legend=LEGEND,
        exit_actions=[{"action": "open_menu", "menu": "victory"}],
        zones=[("Salle du gardien", gc, gr + 2, gw, gh - 2,
                {"action": json.dumps({"action": "set", "var": "combat", "value": True})})])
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
