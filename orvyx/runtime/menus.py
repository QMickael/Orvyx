"""Menus déclaratifs : le format des écrans de ``menus/*.json`` (pur Python).

Un menu décrit un écran : son fond, et des **éléments** placés par ancrage.
Le moteur a ses menus par défaut (:data:`DEFAULT_MENUS` : ``title``,
``pause``, ``options``, ``controls``…) ; un fichier ``menus/<nom>.json`` du projet en
ajoute un, ou remplace celui qui a le même nom.

.. code-block:: json

    {
      "background": {"color": "#101828", "image": "assets/ui/fond.png"},
      "opaque": true,
      "back": false,
      "elements": [
        {"type": "image", "image": "assets/ui/logo.png", "anchor": "top", "y": 60},
        {"type": "button", "text": "menu.new_game", "action": {"action": "new_game"}},
        {"type": "button", "text": "Crédits", "action": {"action": "open_menu", "menu": "credits"}},
        {"type": "button", "text": "menu.quit", "action": {"action": "quit"}}
      ]
    }

Éléments (``type``) :

- ``text`` : un texte ; ``image`` : une image du projet ;
- ``button`` : un bouton, qui fait ses ``action`` (actions sans script, voir
  :mod:`orvyx.runtime.actions` ; ``open_menu`` ouvre un autre menu) ;
- ``slider`` : un curseur (``value`` : ``music_volume`` ou ``sound_volume``) ;
- ``checkbox`` : une case à cocher (``value`` : ``fullscreen``) ;
- ``choice`` : une valeur qu'on fait défiler (``value`` : ``language``) ;
- ``bar`` : la barre de vie de l'entité nommée ``entity`` (``player`` : le
  joueur), de ``width`` × ``height`` pixels (160 × 10), ``color`` et
  ``back`` (le fond) ; cachée quand l'entité n'est pas là ou qu'elle est
  morte : la vie d'un boss, au HUD.

Placement : ``anchor`` (``top_left``, ``top``, ``top_right``, ``left``,
``center``, ``right``, ``bottom_left``, ``bottom``, ``bottom_right``) et un
décalage ``x``, ``y`` (pixels, ou ``"10%"`` de la fenêtre ; y vers le bas).
Un élément sans ``anchor`` suit la **colonne** du menu (``flow`` : ancrage,
position et écart entre les éléments), dans l'ordre de la liste.

Style : ``size`` (taille du texte), ``color``, ``selected_color``, ``font``
(nom de police ou fichier ``.ttf`` du projet), ``width`` / ``height`` (image).
Les valeurs par défaut du menu (``size``, ``color``, ``selected_color``,
``font``) valent pour tous ses éléments.

Les textes sont traduits par la langue du jeu (une clé de ``texts``, ou le
texte lui-même) ; ``{title}`` est le titre du jeu, ``{value}`` la valeur d'un
curseur, d'une case ou d'un choix, ``{nom}`` la variable de partie ``nom``
(0 si elle n'existe pas encore).

Le menu ``hud`` (``menus/hud.json``), s'il existe, est dessiné par-dessus le
jeu (voir :mod:`orvyx.runtime.managers.ui`) ; ``"health_bar": false`` y cache
la barre de vie. ``if`` n'affiche l'élément que si la
condition est vraie (``{"check": "saved"}`` : une sauvegarde existe).
``order`` change l'ordre de navigation au clavier et à la manette.
"""

from __future__ import annotations

import copy
import json
from dataclasses import dataclass
from typing import Any, Callable

#: Sortes d'éléments, et celles qu'on peut choisir (clavier, manette, souris).
ELEMENT_TYPES = ("text", "image", "button", "slider", "checkbox", "choice", "bar")
FOCUSABLE = ("button", "slider", "checkbox", "choice")

#: Valeurs réglables par un curseur, une case ou un choix.
BINDINGS = {"slider": ("music_volume", "sound_volume"), "checkbox": ("fullscreen", "rumble"),
            "choice": ("language",)}

#: Ancrages : fraction de la largeur et de la hauteur de la fenêtre.
ANCHORS: dict[str, tuple[float, float]] = {
    "top_left": (0.0, 0.0), "top": (0.5, 0.0), "top_right": (1.0, 0.0),
    "left": (0.0, 0.5), "center": (0.5, 0.5), "right": (1.0, 0.5),
    "bottom_left": (0.0, 1.0), "bottom": (0.5, 1.0), "bottom_right": (1.0, 1.0),
}

#: Réglages d'un menu et de ses éléments.
MENU_KEYS = ("name", "background", "opaque", "pauses_game", "back", "close_on_pause", "flow",
             "elements", "size", "color", "selected_color", "font", "health_bar", "board")
ELEMENT_KEYS = ("type", "id", "text", "image", "action", "value", "anchor", "x", "y", "width",
                "height", "size", "color", "selected_color", "font", "if", "order", "margin",
                "after", "hide_if_failed", "step", "entity", "back")

#: Barre de vie (``bar``) : taille et couleurs par défaut.
BAR_SIZE = (160.0, 10.0)
BAR_COLOR = (220, 60, 60, 255)
BAR_BACK = (0, 0, 0, 150)

#: Icône d'un bouton (réglage ``image``) : côté (part de la taille du texte), écart au texte.
ICON_RATIO = 1.4
ICON_GAP = 10

#: Mise en page par défaut.
TEXT_SIZE = 20
TEXT_COLOR = "#f0f0f0"
SELECTED_COLOR = "#ffd966"
FLOW = {"anchor": "top", "x": 0, "y": "30%", "spacing": 44}
SLIDER_WIDTH, SLIDER_HEIGHT, SLIDER_GAP = 140, 10, 16
CHECK_SIZE, CHECK_GAP = 16, 12

#: Menus du moteur (remplaçables par ``menus/<nom>.json``).
DEFAULT_MENUS: dict[str, dict] = {
    "title": {
        "opaque": True, "back": False,
        "elements": [
            {"type": "text", "text": "{title}", "size": 32, "margin": 36},
            {"type": "button", "id": "continue", "text": "menu.continue",
             "action": {"action": "continue"}, "if": {"check": "saved"},
             "hide_if_failed": True},
            {"type": "button", "id": "new_game", "text": "menu.new_game",
             "action": {"action": "new_game"}},
            {"type": "button", "id": "scores", "text": "menu.scores",
             "action": {"action": "open_menu", "menu": "scores"}, "if": {"check": "has_scores"}},
            {"type": "button", "id": "options", "text": "menu.options",
             "action": {"action": "open_menu", "menu": "options"}},
            {"type": "button", "id": "quit", "text": "menu.quit", "action": {"action": "quit"}},
        ],
    },
    "pause": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "text": "menu.pause", "size": 32, "margin": 36},
            {"type": "button", "id": "resume", "text": "menu.resume",
             "action": {"action": "close_menu"}},
            {"type": "button", "id": "save", "text": "menu.save", "action": {"action": "save"},
             "after": {"ok": "menu.saved", "failed": "menu.save_failed"}},
            {"type": "button", "id": "inventory", "text": "menu.inventory",
             "action": {"action": "open_menu", "menu": "inventory"}},
            {"type": "button", "id": "quests", "text": "menu.quests",
             "action": {"action": "open_menu", "menu": "quests"}},
            {"type": "button", "id": "options", "text": "menu.options",
             "action": {"action": "open_menu", "menu": "options"}},
            {"type": "button", "id": "main_menu", "text": "menu.main_menu",
             "action": {"action": "open_menu", "menu": "title"},
             "if": {"check": "title_screen"}},
            {"type": "button", "id": "quit", "text": "menu.quit_game",
             "action": {"action": "quit"}},
        ],
    },
    "options": {
        "opaque": None,                      # comme le menu d'où l'on vient
        "elements": [
            {"type": "text", "text": "menu.options", "size": 32, "margin": 36},
            {"type": "checkbox", "id": "fullscreen", "text": "options.fullscreen",
             "value": "fullscreen"},
            {"type": "choice", "id": "language", "text": "options.language", "value": "language",
             "if": {"check": "languages"}},
            {"type": "slider", "id": "music", "text": "options.music", "value": "music_volume"},
            {"type": "slider", "id": "sounds", "text": "options.sounds",
             "value": "sound_volume"},
            {"type": "checkbox", "id": "rumble", "text": "options.rumble", "value": "rumble",
             "if": {"check": "controller"}},
            {"type": "button", "id": "controls", "text": "menu.controls",
             "action": {"action": "open_menu", "menu": "controls"}},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Touches du joueur (ControlsScreen) : « actions » devient une ligne par action
    # (valider une ligne attend la nouvelle touche), « message » dit ce qui s'est
    # passé, « reset » rend les commandes du jeu.
    "controls": {
        "opaque": None,
        "flow": {"y": "10%", "spacing": 30},
        "elements": [
            {"type": "text", "text": "menu.controls", "size": 32, "margin": 16},
            {"type": "text", "id": "actions", "text": "", "size": 18},
            {"type": "text", "id": "message", "text": "", "size": 16, "color": "#ffd966"},
            {"type": "button", "id": "reset", "text": "controls.reset"},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Les objets du joueur (InventoryScreen) : « items » devient une ligne par objet,
    # « description » montre celle de l'objet choisi.
    "inventory": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "text": "menu.inventory", "size": 32, "margin": 24},
            {"type": "text", "id": "money", "text": "menu.money", "size": 16},
            {"type": "text", "id": "items", "text": "menu.inventory_empty"},
            {"type": "text", "id": "description", "text": "", "size": 16, "margin": 12},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Journal (QuestsScreen) : « active » devient le titre et l'étape de chaque
    # quête en cours, « finished » les quêtes terminées (sous « finished_title »).
    "quests": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "text": "menu.quests", "size": 32, "margin": 24},
            {"type": "text", "id": "active", "text": "menu.quests_none"},
            {"type": "text", "id": "finished_title", "text": "menu.quests_done", "size": 22,
             "margin": 4},
            {"type": "text", "id": "finished", "text": "", "size": 16, "color": "#a0a0a0"},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Meilleurs scores (ScoresScreen) : « table » devient une ligne par score
    # (le texte de « table » reste quand elle est vide).
    "scores": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "text": "menu.scores", "size": 32, "margin": 24},
            {"type": "text", "id": "table", "text": "menu.scores_none", "size": 20},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Boutique (action « shop », ShopScreen) : « items » devient une ligne par objet
    # à acheter (ou à vendre), « money » l'argent du joueur, « message » le résultat
    # du dernier achat, « mode » passe de l'achat à la vente (si la boutique achète).
    "shop": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "id": "title", "text": "menu.shop", "size": 32, "margin": 16},
            {"type": "text", "id": "money", "text": "menu.money", "size": 16, "margin": 8},
            {"type": "text", "id": "items", "text": "menu.shop_empty"},
            {"type": "text", "id": "description", "text": "", "size": 16},
            {"type": "text", "id": "message", "text": "", "size": 16, "color": "#ffd966"},
            {"type": "button", "id": "mode", "text": "menu.shop_sell"},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Construction d'une tour (tower defense, voir TowerManager) : « towers » devient
    # une ligne par tour proposée (ou Améliorer / Vendre pour une tour construite).
    "build": {
        "close_on_pause": True,
        "elements": [
            {"type": "text", "id": "title", "text": "menu.build", "size": 28, "margin": 12},
            {"type": "text", "id": "money", "text": "menu.money", "size": 16, "margin": 8},
            {"type": "text", "id": "towers", "text": "menu.build_empty"},
            {"type": "text", "id": "message", "text": "", "size": 16, "color": "#ffd966"},
            {"type": "button", "id": "back", "text": "menu.back",
             "action": {"action": "close_menu"}},
        ],
    },
    # Ouvert quand le joueur tombe à 0 (voir ScreenManager) ; le jeu reste visible, assombri.
    "defeat": {
        "back": False,
        "elements": [
            {"type": "text", "text": "menu.defeat", "size": 32, "margin": 36},
            {"type": "text", "id": "score", "text": "menu.final_score", "size": 20,
             "if": {"if": "score", "gt": 0}},
            {"type": "text", "id": "record", "text": "menu.new_record", "size": 20,
             "color": "#ffd966", "margin": 24, "if": {"check": "new_record"}},
            {"type": "button", "id": "load_game", "text": "menu.load_game",
             "action": {"action": "load_game"}, "if": {"check": "saved"},
             "hide_if_failed": True},
            {"type": "button", "id": "restart", "text": "menu.restart",
             "action": {"action": "restart"}},
            {"type": "button", "id": "main_menu", "text": "menu.main_menu",
             "action": {"action": "open_menu", "menu": "title"},
             "if": {"check": "title_screen"}},
            {"type": "button", "id": "quit", "text": "menu.quit_game",
             "action": {"action": "quit"}},
        ],
    },
}


def default_menu(name: str) -> dict | None:
    """Copie du menu par défaut ``name`` (``None`` : il n'y en a pas)."""
    menu = DEFAULT_MENUS.get(name)
    return copy.deepcopy(menu) if menu is not None else None


def read(text: str) -> dict:
    """Menu lu dans le texte d'un fichier ``menus/*.json``.

    Raises:
        ValueError: JSON invalide, ou pas un objet.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON invalide : {e}") from e
    if not isinstance(data, dict):
        raise ValueError("un objet JSON est attendu")
    return data


def validate(menu: Any, *, check_actions: Callable[[Any], list[str]] | None = None,
             check_condition: Callable[[Any], list[str]] | None = None) -> list[str]:
    """Problèmes d'un menu (liste vide : tout va bien)."""
    if not isinstance(menu, dict):
        return ["un objet JSON est attendu"]
    problems = [f"réglage inconnu : {k}" for k in menu if k not in MENU_KEYS]
    elements = menu.get("elements", [])
    if not isinstance(elements, list):
        return [*problems, "« elements » attend une liste"]
    for i, element in enumerate(elements, 1):
        where = f"élément {i}"
        if not isinstance(element, dict):
            problems.append(f"{where} : un objet est attendu")
            continue
        kind = element.get("type")
        if kind not in ELEMENT_TYPES:
            problems.append(f"{where} : type inconnu « {kind} »")
            continue
        unknown = [k for k in element if k not in ELEMENT_KEYS]
        if unknown:
            problems.append(f"{where} : réglage inconnu : {', '.join(unknown)}")
        if element.get("anchor") is not None and element["anchor"] not in ANCHORS:
            problems.append(f"{where} : ancrage inconnu « {element['anchor']} »")
        if kind == "image" and not element.get("image"):
            problems.append(f"{where} : image sans fichier")
        if kind == "bar" and not element.get("entity"):
            problems.append(f"{where} : barre sans entité (« entity »)")
        if kind in BINDINGS and element.get("value") not in BINDINGS[kind]:
            problems.append(f"{where} : « value » doit être "
                            + " ou ".join(BINDINGS[kind]))
        if kind == "button" and check_actions and "action" in element:
            problems += [f"{where} : {p}" for p in check_actions(element["action"])]
        if "if" in element and check_condition:
            problems += [f"{where} : {p}" for p in check_condition(element["if"])]
    return problems


# --- mise en page ----------------------------------------------------------------------

def length(value: Any, total: float) -> float:
    """Longueur en pixels : un nombre, ou ``"25%"`` de ``total``."""
    if isinstance(value, str) and value.strip().endswith("%"):
        try:
            return float(value.strip()[:-1]) / 100 * total
        except ValueError:
            return 0.0
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


@dataclass
class Placed:
    """Un élément placé : sa boîte, en pixels de la fenêtre (y vers le bas).

    Attributes:
        index: position de l'élément dans la liste du menu.
        element: l'élément.
        label: texte affiché (traduit, valeur comprise).
        x: bord gauche.
        y: bord haut.
        width: largeur.
        height: hauteur.
    """

    index: int
    element: dict
    label: str
    x: float
    y: float
    width: float
    height: float

    def contains(self, px: float, py: float) -> bool:
        """Le point ``(px, py)`` est-il dans la boîte ?"""
        return self.x <= px <= self.x + self.width and self.y <= py <= self.y + self.height

    @property
    def center(self) -> tuple[float, float]:
        """Centre de la boîte."""
        return self.x + self.width / 2, self.y + self.height / 2


def style(menu: dict, element: dict, key: str, default: Any) -> Any:
    """Réglage de style d'un élément (sinon celui du menu, sinon ``default``)."""
    if element.get(key) is not None:
        return element[key]
    if menu.get(key) is not None:
        return menu[key]
    return default


def icon_size(text_size: float) -> float:
    """Côté de l'icône d'un bouton (``image``) pour un texte de ``text_size``."""
    return round(text_size * ICON_RATIO)


def element_size(menu: dict, element: dict, label: str,
                 measure: Callable[[str, float, str | None], tuple[float, float]],
                 image_size: Callable[[str], tuple[float, float]]) -> tuple[float, float]:
    """Taille de la boîte d'un élément."""
    kind = element.get("type")
    if kind == "image":
        w, h = image_size(str(element.get("image", "")))
        want_w, want_h = element.get("width"), element.get("height")
        if want_w and want_h:
            return float(want_w), float(want_h)
        if want_w and w:
            return float(want_w), h * float(want_w) / w
        if want_h and h:
            return w * float(want_h) / h, float(want_h)
        return w, h
    if kind == "bar":
        return (length(element.get("width") or BAR_SIZE[0], 0.0),
                length(element.get("height") or BAR_SIZE[1], 0.0))
    size = float(style(menu, element, "size", TEXT_SIZE))
    w, h = measure(label, size, style(menu, element, "font", None))
    if kind == "button" and element.get("image"):          # icône devant le texte
        icon = icon_size(size)
        return icon + ICON_GAP + w, max(h, icon)
    if kind == "slider":
        return w + SLIDER_GAP + SLIDER_WIDTH, max(h, SLIDER_HEIGHT)
    if kind == "checkbox":
        return CHECK_SIZE + CHECK_GAP + w, max(h, CHECK_SIZE)
    return w, h


def layout(menu: dict, shown: list[tuple[int, dict, str]], view: tuple[float, float],
           measure: Callable[[str, float, str | None], tuple[float, float]],
           image_size: Callable[[str], tuple[float, float]]) -> list[Placed]:
    """Place les éléments affichés.

    Args:
        shown: ``(index, élément, texte affiché)`` des éléments visibles.
        view: taille de la fenêtre.
        measure: ``measure(texte, taille, police) -> (largeur, hauteur)``.
        image_size: ``image_size(chemin) -> (largeur, hauteur)``.
    """
    width, height = view
    flow = {**FLOW, **(menu.get("flow") or {})}
    fx, fy = ANCHORS.get(flow.get("anchor"), ANCHORS["top"])
    column_x = fx * width + length(flow.get("x"), width)
    cursor = fy * height + length(flow.get("y"), height)       # centre de l'élément suivant
    spacing = float(flow.get("spacing", FLOW["spacing"]))
    placed: list[Placed] = []
    previous_h = None
    for index, element, label in shown:
        w, h = element_size(menu, element, label, measure, image_size)
        anchor = element.get("anchor")
        if anchor in ANCHORS:
            ax, ay = ANCHORS[anchor]
            px = ax * width + length(element.get("x"), width)
            py = ay * height + length(element.get("y"), height)
            placed.append(Placed(index, element, label, px - ax * w, py - ay * h, w, h))
            continue
        if previous_h is not None:
            cursor += max(spacing, (previous_h + h) / 2 + 8)
        cx = column_x + length(element.get("x"), width)
        cy = cursor + length(element.get("y"), height)
        placed.append(Placed(index, element, label, cx - fx * w, cy - h / 2, w, h))
        previous_h = h
        cursor += float(element.get("margin", 0) or 0)
    return placed


def color(value: Any, default: tuple[int, int, int, int] = (240, 240, 240, 255)
          ) -> tuple[int, int, int, int]:
    """Couleur ``"#rgb"``, ``"#rrggbb"``, ``"#rrggbbaa"`` ou ``[r, g, b(, a)]`` en
    ``(r, g, b, a)`` ; ``default`` si elle est invalide."""
    if isinstance(value, (list, tuple)) and len(value) in (3, 4):
        try:
            rgba = tuple(max(0, min(255, int(v))) for v in value)
        except (TypeError, ValueError):
            return default
        return rgba if len(rgba) == 4 else (*rgba, 255)          # type: ignore[return-value]
    text = str(value or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    if len(text) not in (6, 8):
        return default
    try:
        parts = [int(text[i:i + 2], 16) for i in range(0, len(text), 2)]
    except ValueError:
        return default
    return tuple(parts) if len(parts) == 4 else (*parts, 255)    # type: ignore[return-value]
