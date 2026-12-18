"""Outils communs aux générateurs des exemples : menu titre illustré, ambiance.

Pas un exemple : importé par ``tools/examples/<exemple>.py``. Chaque exemple
dessine son fond (480 × 270, affiché deux fois plus grand) et son logo (police
pixel de :mod:`orvyx.core.pixelart`) ; :func:`title_menu` en fait le menu titre.
"""

from __future__ import annotations

import json
from pathlib import Path

from orvyx.core.scene import EntityData, SceneDocument

#: Où les exemples rangent les images de leur menu titre.
TITLE_BACKGROUND = "assets/ui/titre_fond.png"
TITLE_LOGO = "assets/ui/titre_logo.png"
#: Taille du fond du menu titre (pixels de l'image ; affiché ×2 en 960 × 540).
TITLE_SIZE = (480, 270)


def write_json(path: Path, data: dict) -> None:
    """Écrit ``data`` en JSON lisible (dossiers créés au besoin)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def title_menu(logo_width: int, *, background: str = "#151838", color: str = "#f6ecff",
               selected: str = "#ffd27a", flow_y: str = "34%", logo_y: str = "9%",
               size: int = 24) -> dict:
    """Menu titre : le fond, le logo (``logo_width`` pixels à l'écran) et les
    boutons habituels (continuer si une partie est sauvée, nouvelle partie,
    options, quitter)."""
    return {
        "opaque": True, "back": False,
        "background": {"color": background, "image": TITLE_BACKGROUND},
        "size": size, "color": color, "selected_color": selected,
        "flow": {"anchor": "top", "y": flow_y, "spacing": 40},
        "elements": [
            {"type": "image", "image": TITLE_LOGO, "anchor": "top", "y": logo_y,
             "width": logo_width},
            {"type": "button", "id": "continue", "text": "menu.continue",
             "action": {"action": "continue"}, "if": {"check": "saved"},
             "hide_if_failed": True},
            {"type": "button", "id": "new_game", "text": "menu.new_game",
             "action": {"action": "new_game"}},
            {"type": "button", "id": "options", "text": "menu.options",
             "action": {"action": "open_menu", "menu": "options"}},
            {"type": "button", "id": "quit", "text": "menu.quit", "action": {"action": "quit"}},
        ],
    }


def write_title(root: Path, picture, logo, **menu) -> None:
    """Écrit le fond, le logo (affiché deux fois plus grand) et ``menus/title.json``."""
    picture.save(root / TITLE_BACKGROUND)
    logo.save(root / TITLE_LOGO)
    write_json(root / "menus" / "title.json", title_menu(logo.w * 2, **menu))


def add_ambience(scene_path: Path, settings: dict, lights=()) -> None:
    """Ajoute à la scène une entité « Ambiance » (composant Ambiance) et des
    lumières : ``lights`` = ``(nom, x, y, réglages du composant Lumière)``."""
    doc = SceneDocument.load(scene_path)
    mood = EntityData.create("Ambiance", 0, 0)
    mood.add_component("Ambience").props.update(settings)
    doc.entities.append(mood)
    for name, x, y, props in lights:
        lamp = EntityData.create(name, x, y)
        lamp.add_component("Light").props.update(props)
        doc.entities.append(lamp)
    doc.save(scene_path)


def night(canvas, ambient=(0.45, 0.45, 0.62), lights=(), glow: float = 0.5):
    """Applique à ``canvas`` la lumière du moteur (voir ``orvyx/runtime/post.py``) :
    une ambiance sombre et des lampes ``(x, y, rayon, couleur (r, g, b 0-255),
    intensité)`` ; pour cuire la nuit dans le fond d'un menu titre."""
    w, h = canvas.w, canvas.h
    light = [[list(ambient) for _ in range(w)] for _ in range(h)]
    for lx, ly, radius, color, power in lights:
        for y in range(max(0, int(ly - radius)), min(h, int(ly + radius) + 1)):
            for x in range(max(0, int(lx - radius)), min(w, int(lx + radius) + 1)):
                d = ((x - lx) ** 2 + (y - ly) ** 2) ** 0.5 / radius
                if d >= 1:
                    continue
                k = (1 - d * d) ** 2 * power                 # comme le moteur
                cell = light[y][x]
                for i in range(3):
                    cell[i] += color[i] / 255 * k
    for y in range(h):
        for x in range(w):
            r, g, b, a = canvas.get(x, y)
            if a == 0:
                continue
            out = []
            for v, lum, amb in zip((r, g, b), light[y][x], ambient):
                v /= 255
                v = v * lum + (v + 0.08) * max(lum - amb, 0.0) * glow
                out.append(max(0, min(255, round(v * 255))))
            canvas.set(x, y, (*out, a))
    return canvas
