"""Écrit la démo de course d'Orvyx dans ``orvyx/examples/racing``.

Outil de développement (non livré dans le paquet) : la démo est faite avec
les briques du modèle de projet Course (:mod:`orvyx.core.race_template`),
comme un projet créé depuis le lanceur, puis complétée de deux circuits,
d'un menu titre, d'un HUD traduit et d'un écran d'arrivée. Les plans des
circuits sont tracés ici à partir de leurs virages (:func:`plan`).
Relancer après une modification du modèle :

.. code-block:: bash

    .venv/bin/python tools/examples/racing.py
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from orvyx.core import pixelart as px  # noqa: E402
from orvyx.core import project as core_project  # noqa: E402
from orvyx.core import race_art as art  # noqa: E402
from orvyx.core import race_template as tpl  # noqa: E402
from orvyx.core.scene import EntityData, SceneDocument  # noqa: E402

import vitrine  # noqa: E402

TARGET = ROOT / "orvyx" / "examples" / "racing"
WIDTH, HEIGHT = 960, 540                 # vue de 320 × 180 (zoom 3)
#: Ordre des passages : ``1`` à ``9``, puis ``a`` à ``h``.
GATE_CHARS = "123456789abcdefgh"


def plan(width: int, height: int, corners: list[tuple[int, int]], *, road: int = 3,
         rivals: int = 3, zones=(), trees=()) -> list[str]:
    """Plan d'un circuit fermé qui passe par ``corners`` (cases, en lignes
    droites horizontales ou verticales), ``road`` cases de large, bordé de
    pneus. Un passage avant et après chaque virage ; la ligne d'arrivée sur
    le premier tronçon, la grille derrière elle. ``zones`` : ``(caractère,
    c0, r0, c1, r1)`` posés ensuite (sable, boue, glace…) ; ``trees`` : cases
    d'arbres."""
    g = [["."] * width for _ in range(height)]
    for c in range(width):
        g[0][c] = g[height - 1][c] = "W"
    for r in range(height):
        g[r][0] = g[r][width - 1] = "W"
    half = road // 2
    loop = list(corners) + [corners[0]]
    for (c0, r0), (c1, r1) in zip(loop, loop[1:]):
        for c in range(min(c0, c1) - half, max(c0, c1) + half + 1):
            for r in range(min(r0, r1) - half, max(r0, r1) + half + 1):
                g[r][c] = "#"
    # Bacs à sable à l'extérieur des virages.
    cx = sum(c for c, _ in corners) / len(corners)
    cy = sum(r for _, r in corners) / len(corners)
    for c, r in corners:
        sc = 1 if c > cx else -1
        sr = 1 if r > cy else -1
        for dc in range(half + 1, half + 3):
            for dr in range(half + 1, half + 3):
                cc, rr = c + sc * dc, r + sr * dr
                if 0 < cc < width - 1 and 0 < rr < height - 1 and g[rr][cc] == ".":
                    g[rr][cc] = ":"
    for ch, c0, r0, c1, r1 in zones:
        for r in range(r0, r1 + 1):
            for c in range(c0, c1 + 1):
                if ch != "i" or g[r][c] == "#":         # la glace : sur la route
                    g[r][c] = ch
    for c, r in trees:
        g[r][c] = "T"
    # Passages : à 3 cases de chaque virage, sur chaque tronçon.
    gates = []
    for (c0, r0), (c1, r1) in zip(loop, loop[1:]):
        dc, dr = (c1 > c0) - (c1 < c0), (r1 > r0) - (r1 < r0)
        length = abs(c1 - c0) + abs(r1 - r0)
        if length >= 10:
            gates.append((c0 + dc * 4, r0 + dr * 4))
        gates.append((c1 - dc * 3, r1 - dr * 3))
    # La ligne : 8 cases après le premier virage ; la grille derrière.
    (c0, r0), (c1, r1) = loop[0], loop[1]
    dc, dr = (c1 > c0) - (c1 < c0), (r1 > r0) - (r1 < r0)
    line = (c0 + dc * 10, r0 + dr * 10)
    g[line[1]][line[0]] = "0"
    for ch, (c, r) in zip(GATE_CHARS, gates[1:] + gates[:1]):
        g[r][c] = ch
    slots = [(-2, -1), (-2, 1), (-4, -1), (-4, 1), (-6, -1)][:rivals + 1]
    for i, (back, side) in enumerate(slots):
        c = line[0] + dc * back - dr * side
        r = line[1] + dr * back + dc * side
        g[r][c] = "P" if i == 0 else "R"
    return ["".join(row) for row in g]


#: Le Parc : un circuit en créneau, des arbres, un bac de boue au milieu.
PARK = plan(50, 30, [(5, 5), (44, 5), (44, 24), (31, 24), (31, 14), (18, 14), (18, 24), (5, 24)],
            zones=[("~", 9, 9, 14, 19), ("~", 36, 9, 40, 19)],
            trees=[(10, 2), (25, 2), (40, 2), (24, 19), (25, 19), (10, 27), (38, 27), (24, 9),
                   (2, 14), (47, 14)])
#: Le Lac gelé : deux longues lignes droites sur la glace.
LAKE = plan(56, 34, [(5, 5), (50, 5), (50, 16), (30, 16), (30, 28), (5, 28)], rivals=4,
            zones=[("i", 12, 2, 42, 8), ("i", 8, 25, 26, 31), ("~", 36, 21, 48, 30)],
            trees=[(15, 12), (20, 12), (25, 12), (15, 20), (20, 20), (40, 11), (45, 11),
                   (53, 25), (2, 16)])

HUD = {
    "elements": [
        {"type": "text", "text": "hud.lap", "anchor": "top_left", "x": 20, "y": 16, "size": 18},
        {"type": "text", "text": "hud.place", "anchor": "top_right", "x": -20, "y": 16, "size": 22},
        {"type": "text", "text": "{depart}", "anchor": "center", "size": 64},
    ],
}

FINISH = {
    "opaque": False, "back": False,
    "elements": [
        {"type": "text", "text": "finish.title", "size": 36, "margin": 20},
        {"type": "text", "text": "finish.times", "margin": 30},
        {"type": "button", "text": "finish.next", "action": [
            {"action": "close_menu"}, {"action": "goto", "scene": "scenes/lac.scene"}],
         "if": {"check": "scene", "scene": "scenes/parc.scene"}},
        {"type": "button", "text": "menu.restart", "action": {"action": "restart"}},
        {"type": "button", "text": "menu.main_menu",
         "action": {"action": "open_menu", "menu": "title"}},
    ],
}

TEXTS = {
    "fr": {"language": "Français", "texts": {
        "hud.lap": "Tour {tour}/{tours}    {chrono}    Meilleur {meilleur_tour}",
        "hud.place": "Place {place}/{coureurs}",
        "finish.title": "Arrivée : place {place} sur {coureurs}",
        "finish.times": "Temps {chrono}    Meilleur tour {meilleur_tour}",
        "finish.next": "Circuit suivant",
    }},
    "en": {"language": "English", "texts": {
        "hud.lap": "Lap {tour}/{tours}    {chrono}    Best {meilleur_tour}",
        "hud.place": "Pos {place}/{coureurs}",
        "finish.title": "Finished: {place} of {coureurs}",
        "finish.times": "Time {chrono}    Best lap {meilleur_tour}",
        "finish.next": "Next track",
    }},
}


#: Le Parc : plein soleil d'après-midi. Le Lac gelé : froid bleuté, neige qui tombe.
SUNNY = {"saturation": 1.12, "contrast": 1.05, "brightness": 1.02, "vignette": 0.3,
         "tint": "#fff6e6"}
FROZEN = {"ambient": "#e4ecf8", "saturation": 1.0, "contrast": 1.06, "brightness": 1.06,
          "vignette": 0.4, "tint": "#e8f0ff"}


def add_snow(scene_path: Path) -> None:
    """Neige sur tout l'écran (la météo de la scène)."""
    doc = SceneDocument.load(scene_path)
    weather = EntityData.create("Météo", 0, 0)
    weather.add_component("ParticleEmitter").props.update(effect="snow", screen=True, rate=40.0)
    doc.entities.append(weather)
    doc.save(scene_path)


def title_background() -> px.Canvas:
    """Fond du menu titre : la ligne droite des stands vue d'en haut, la grille
    qui s'élance, pneus, arbres et bacs à sable."""
    w, h = vitrine.TITLE_SIZE
    c = px.Canvas(w, h)
    tiles = art.tileset(tpl.TILESET_COLUMNS)

    def tile(i: int, x: int, y: int) -> None:
        cols = tpl.TILESET_COLUMNS
        part = px.Canvas(16, 16)
        part.image.paste(tiles.image.crop((i % cols * 16, i // cols * 16, i % cols * 16 + 16,
                                           i // cols * 16 + 16)))
        c.paste(part, x, y)

    road = range(11, 15)                                       # rangées de la piste
    for r in range(h // 16 + 1):
        for col in range(w // 16 + 1):
            x, y = col * 16, r * 16
            if r in road:
                tile(tpl.FINISH if col == 20 else tpl.ROAD, x, y)
                mask = (1 if r == road[0] else 0) | (4 if r == road[-1] else 0)
                if mask:
                    tile(tpl.KERBS + mask, x, y)
            elif r in (10, 15) and col % 5 in (0, 1, 2):
                tile(tpl.SAND, x, y)
            elif r == 16:
                tile(tpl.TIRES, x, y)
            else:
                tile(tpl.GRASS2 if px.hash01(col, r, 2) < 0.2 else tpl.GRASS, x, y)
    for col, r in ((1, 7), (6, 8), (13, 7), (24, 8), (28, 6), (3, 17), (18, 17), (26, 18)):
        tile(tpl.TREE, col * 16, r * 16)
    colors = (("#d8383a", "#f4f4f0"), ("#3a64d8", "#f4f4f0"), ("#3aa85a", "#f4e05a"),
              ("#e8b830", "#2a2a30"))
    for k, ((body, stripe), (x, y)) in enumerate(zip(colors, ((350, 186), (300, 200),
                                                              (250, 186), (200, 202)))):
        car = art.car(body, stripe)
        c.paste(car.image.resize((36, 24), 0), x, y)
        for t in range(12):                                     # traces de gomme
            c.set(x - 4 - t * 3, y + 4, (30, 30, 34, 120 - t * 9))
            c.set(x - 4 - t * 3, y + 19, (30, 30, 34, 120 - t * 9))
    return c


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def build(target: Path = TARGET) -> Path:
    """Écrit la démo dans ``target`` (remplacée si elle existe) ; rend sa racine."""
    if target.exists():
        shutil.rmtree(target)
    root, data = core_project.create_project(
        target.name, target.parent, template="Racing", title="Grand Prix",
        author="Orvyx", width=WIDTH, height=HEIGHT, render_mode="nearest",
        languages=["fr", "en"], default_lang="fr")
    (root / core_project.MAIN_SCENE).unlink()            # remplacé par les circuits
    (root / "maps" / "main.tmj").unlink()
    finish = [{"action": "wait", "seconds": 1.5}, {"action": "open_menu", "menu": "finish"}]
    first = tpl.write_track(root, "parc", PARK, WIDTH, HEIGHT, laps=3, on_finish=finish)
    second = tpl.write_track(root, "lac", LAKE, WIDTH, HEIGHT, laps=2, on_finish=finish,
                             rival_speeds=(104.0, 108.0, 112.0, 116.0), winter=True)
    vitrine.add_ambience(first, SUNNY)
    vitrine.add_ambience(second, FROZEN)
    add_snow(second)
    vitrine.write_title(root, title_background(),
                        px.logo("GRAND PRIX", "#ff4a3a", scale=6, outline=(30, 16, 20), shadow=3),
                        background="#3c6e32", color="#ffffff", selected="#ffd84a", flow_y="28%")
    data["scenes"] = [p.relative_to(root).as_posix() for p in (first, second)]
    data["engine"]["title_screen"] = True
    data["version"] = "1.0"
    core_project.write_project(core_project.project_file_path(root, data), data)
    write_json(root / "menus" / "hud.json", HUD)
    write_json(root / "menus" / "finish.json", FINISH)
    for code, texts in TEXTS.items():
        write_json(root / "lang" / f"{code}.json", texts)
    return root


if __name__ == "__main__":
    if "--plans" in sys.argv:
        for rows in (PARK, LAKE):
            print("\n".join(rows), end="\n\n")
    else:
        print(build())
