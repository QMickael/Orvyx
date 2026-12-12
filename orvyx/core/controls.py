"""Commandes du jeu : actions nommées liées à des touches et à la manette (pur Python).

Le jeu ne lit pas les touches mais des **actions** (``move_left``, ``attack``,
``dash``…). Chaque action est liée à des touches du clavier, des boutons et
des axes de manette. Le moteur a ses actions par défaut
(:data:`DEFAULT_CONTROLS`) ; la section ``input`` du manifeste en change les
liaisons ou en ajoute :

.. code-block:: json

    "input": {
      "dash": {"keys": ["LSHIFT"], "buttons": ["b"], "label": "Foncer"},
      "attack": {"keys": ["K"]}
    }

Une liste donnée remplace celle par défaut (``attack`` ci-dessus garde ses
boutons de manette) ; ``label`` est le nom montré au joueur dans la page
« Commandes » des options (un texte ou une clé des fichiers de langue). Le
joueur peut ensuite changer ses touches : ses choix, gardés dans ses
préférences, ont le même format et passent par-dessus.

Noms :

- touches : ceux de ``pyglet.window.key`` (:data:`KEYS` : ``A``…``Z``,
  ``_0``…``_9``, ``F1``…``F12``, ``LSHIFT``, ``SPACE``, ``ENTER``…) ;
- boutons (:data:`BUTTONS`) : ``a``, ``b``, ``x``, ``y``, ``start``, ``back``,
  ``guide``, ``leftshoulder``, ``rightshoulder``, ``leftthumb``, ``rightthumb`` ;
- axes (:data:`AXES`) : une direction d'un stick ou de la croix
  (``leftstick_up``, ``dpad_left``…) ou une gâchette (``lefttrigger``).

Ce module ne dépend ni de pyglet ni de Qt : le moteur, l'éditeur et la
vérification du projet (:mod:`orvyx.core.checks`) le partagent.
"""

from __future__ import annotations

import re
import string
from dataclasses import dataclass, field
from typing import Any

#: Section du manifeste.
SECTION = "input"

#: Champs d'une action.
FIELDS = ("keys", "buttons", "axes")

#: Nom d'une action : lettres, chiffres et ``_``, en commençant par une lettre.
ACTION_PATTERN = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")

#: Touches qu'on peut lier (noms de ``pyglet.window.key``).
KEYS: tuple[str, ...] = (
    *string.ascii_uppercase,
    *(f"_{d}" for d in range(10)),
    *(f"F{n}" for n in range(1, 13)),
    "UP", "DOWN", "LEFT", "RIGHT",
    "SPACE", "ENTER", "BACKSPACE", "TAB", "ESCAPE",
    "LSHIFT", "RSHIFT", "LCTRL", "RCTRL", "LALT", "RALT", "CAPSLOCK",
    "INSERT", "DELETE", "HOME", "END", "PAGEUP", "PAGEDOWN",
    *(f"NUM_{d}" for d in range(10)),
    "NUM_ENTER", "NUM_ADD", "NUM_SUBTRACT", "NUM_MULTIPLY", "NUM_DIVIDE", "NUM_DECIMAL",
    "COMMA", "PERIOD", "MINUS", "EQUAL", "SLASH", "SEMICOLON", "APOSTROPHE",
    "BRACKETLEFT", "BRACKETRIGHT", "BACKSLASH", "GRAVE",
)

#: Autres noms acceptés pour une touche (``RETURN`` est ``ENTER`` pour pyglet).
KEY_ALIASES = {"RETURN": "ENTER", "ESC": "ESCAPE", "SHIFT": "LSHIFT", "CTRL": "LCTRL",
               "ALT": "LALT"}

#: Boutons de manette (attributs des manettes de pyglet).
BUTTONS: tuple[str, ...] = ("a", "b", "x", "y", "start", "back", "guide",
                            "leftshoulder", "rightshoulder", "leftthumb", "rightthumb")

#: Axes de manette : direction d'un stick ou de la croix, ou gâchette.
AXES: tuple[str, ...] = (
    *(f"{stick}_{side}" for stick in ("leftstick", "rightstick", "dpad")
      for side in ("up", "down", "left", "right")),
    "lefttrigger", "righttrigger",
)

#: Touches affichées autrement que par leur nom.
KEY_LABELS = {
    "UP": "↑", "DOWN": "↓", "LEFT": "←", "RIGHT": "→",
    "SPACE": "Space", "ENTER": "Enter", "BACKSPACE": "Backspace", "TAB": "Tab",
    "ESCAPE": "Esc", "LSHIFT": "Shift", "RSHIFT": "Right Shift", "LCTRL": "Ctrl",
    "RCTRL": "Right Ctrl", "LALT": "Alt", "RALT": "AltGr", "CAPSLOCK": "Caps Lock",
    "INSERT": "Insert", "DELETE": "Delete", "HOME": "Home", "END": "End",
    "PAGEUP": "Page Up", "PAGEDOWN": "Page Down", "NUM_ENTER": "Num Enter",
    "NUM_ADD": "Num +", "NUM_SUBTRACT": "Num -", "NUM_MULTIPLY": "Num *",
    "NUM_DIVIDE": "Num /", "NUM_DECIMAL": "Num .", "COMMA": ",", "PERIOD": ".",
    "MINUS": "-", "EQUAL": "=", "SLASH": "/", "SEMICOLON": ";", "APOSTROPHE": "'",
    "BRACKETLEFT": "[", "BRACKETRIGHT": "]", "BACKSLASH": "\\", "GRAVE": "`",
}

#: Boutons et axes affichés (manette type Xbox).
PAD_LABELS = {
    "a": "A", "b": "B", "x": "X", "y": "Y", "start": "Start", "back": "Back",
    "guide": "Guide", "leftshoulder": "LB", "rightshoulder": "RB", "leftthumb": "L3",
    "rightthumb": "R3", "lefttrigger": "LT", "righttrigger": "RT",
}

#: Actions qui ne servent que dans les menus et les dialogues : une touche peut
#: les partager avec une action du jeu sans conflit (« cancel » et « dash » sur B).
MENU_ACTIONS = frozenset({"cancel"})

#: Paires d'actions du jeu qui partagent une touche sans conflit : « confirm »
#: parle à qui est à portée, sinon « jump » saute (Espace et A, comme dans
#: la plupart des jeux de plateforme).
SHARED_ACTIONS = frozenset({frozenset({"confirm", "jump"})})


def compatible(first: str, second: str) -> bool:
    """``first`` et ``second`` peuvent-elles partager une touche ?

    Oui si l'une ne sert qu'aux menus et l'autre au jeu (:data:`MENU_ACTIONS`),
    ou si elles forment une paire de :data:`SHARED_ACTIONS`.
    """
    if (first in MENU_ACTIONS) != (second in MENU_ACTIONS):
        return True
    return frozenset({first, second}) in SHARED_ACTIONS


@dataclass
class Control:
    """Une action et ce qui la déclenche.

    Attributes:
        name: nom de l'action (``"attack"``).
        keys: noms des touches (:data:`KEYS`).
        buttons: boutons de manette (:data:`BUTTONS`).
        axes: axes de manette (:data:`AXES`).
        label: nom montré au joueur (texte ou clé) ; vide : :func:`label_key`.
        builtin: action du moteur (elle ne peut pas être retirée).
    """

    name: str
    keys: list[str] = field(default_factory=list)
    buttons: list[str] = field(default_factory=list)
    axes: list[str] = field(default_factory=list)
    label: str = ""
    builtin: bool = False

    def inputs(self) -> list[tuple[str, str]]:
        """``(champ, nom)`` de chaque touche, bouton et axe."""
        return [(f, n) for f in FIELDS for n in getattr(self, f)]

    def to_dict(self) -> dict:
        """Forme du manifeste (sans le nom)."""
        data: dict[str, Any] = {f: list(getattr(self, f)) for f in FIELDS}
        if self.label:
            data["label"] = self.label
        return data


def _c(keys=(), buttons=(), axes=()) -> dict:
    return {"keys": list(keys), "buttons": list(buttons), "axes": list(axes)}


#: Actions du moteur et leurs liaisons par défaut.
DEFAULT_CONTROLS: dict[str, dict] = {
    "move_up": _c(("UP", "W", "Z"), (), ("leftstick_up", "dpad_up")),
    "move_down": _c(("DOWN", "S"), (), ("leftstick_down", "dpad_down")),
    "move_left": _c(("LEFT", "A", "Q"), (), ("leftstick_left", "dpad_left")),
    "move_right": _c(("RIGHT", "D"), (), ("leftstick_right", "dpad_right")),
    "confirm": _c(("ENTER", "SPACE"), ("a",)),
    "cancel": _c(("BACKSPACE", "X"), ("b",)),
    "attack": _c(("J", "C"), ("x",)),
    "jump": _c(("SPACE",), ("a",)),
    "guard": _c(("V", "H"), ("rightshoulder",)),
    "inventory": _c(("I", "TAB"), ("y",)),
    "quests": _c(("L",), ("back",)),
    "pause": _c(("P", "ESCAPE"), ("start",)),
}


# ── Noms ─────────────────────────────────────────────────────────────────────

def key_name(name: Any) -> str | None:
    """Nom canonique d'une touche (``"return"`` → ``"ENTER"``) ; ``None`` : inconnue."""
    if not isinstance(name, str):
        return None
    upper = name.strip().upper()
    if len(upper) == 1 and upper.isdigit():
        upper = f"_{upper}"                       # « 1 » → « _1 »
    upper = KEY_ALIASES.get(upper, upper)
    return upper if upper in KEYS else None


def key_label(name: str) -> str:
    """Nom d'une touche pour le joueur (``"LSHIFT"`` → ``"Shift"``, ``"_1"`` → ``"1"``)."""
    if name in KEY_LABELS:
        return KEY_LABELS[name]
    if name.startswith("NUM_") and name[4:].isdigit():
        return f"Num {name[4:]}"
    return name[1:] if name.startswith("_") else name


def pad_label(name: str) -> str:
    """Nom d'un bouton ou d'un axe de manette pour le joueur."""
    if name in PAD_LABELS:
        return PAD_LABELS[name]
    stick, _, side = name.partition("_")
    arrow = {"up": "↑", "down": "↓", "left": "←", "right": "→"}.get(side, side)
    short = {"leftstick": "L", "rightstick": "R", "dpad": "D-pad"}.get(stick, stick)
    return f"{short} {arrow}"


def label_key(action: str) -> str:
    """Clé du texte qui nomme ``action`` dans les options (``"input.attack"``)."""
    return f"input.{action}"


# ── Lecture ──────────────────────────────────────────────────────────────────

def _names(field_name: str, value: Any) -> list[str]:
    """Noms valides d'un champ (les autres sont écartés)."""
    if not isinstance(value, list):
        return []
    out: list[str] = []
    for item in value:
        name = key_name(item) if field_name == "keys" else (
            item.strip().lower() if isinstance(item, str) else None)
        known = KEYS if field_name == "keys" else BUTTONS if field_name == "buttons" else AXES
        if name in known and name not in out:
            out.append(name)
    return out


def _apply(controls: dict[str, Control], section: Any, *, add: bool) -> None:
    if not isinstance(section, dict):
        return
    for name, spec in section.items():
        if not isinstance(name, str) or not ACTION_PATTERN.match(name) or not isinstance(spec, dict):
            continue
        control = controls.get(name)
        if control is None:
            if not add:
                continue                           # le joueur ne crée pas d'action
            control = controls[name] = Control(name)
        for f in FIELDS:
            if f in spec:
                setattr(control, f, _names(f, spec[f]))
        if add and isinstance(spec.get("label"), str):
            control.label = spec["label"].strip()


def resolve(section: Any = None, player: Any = None) -> dict[str, Control]:
    """Les actions du jeu : celles du moteur, la section ``input`` du manifeste,
    puis les choix du joueur (qui ne changent que des actions existantes).

    Les noms invalides sont ignorés (la vérification du projet les signale).
    """
    controls = {name: Control(name, builtin=True, **{f: list(spec[f]) for f in FIELDS})
                for name, spec in DEFAULT_CONTROLS.items()}
    _apply(controls, section, add=True)
    _apply(controls, player, add=False)
    return controls


def section_of(controls: dict[str, Control]) -> dict:
    """Section ``input`` à écrire : seulement ce qui diffère des actions du moteur."""
    out: dict[str, dict] = {}
    for name, control in controls.items():
        default = DEFAULT_CONTROLS.get(name)
        if default is None:
            out[name] = control.to_dict()
            continue
        diff = {f: list(getattr(control, f)) for f in FIELDS if getattr(control, f) != default[f]}
        if control.label:
            diff["label"] = control.label
        if diff:
            out[name] = diff
    return out


def player_overrides(value: Any) -> dict[str, dict[str, list[str]]] | None:
    """Choix du joueur valides (préférences) ; ``None`` si ``value`` n'en est pas."""
    if not isinstance(value, dict):
        return None
    out: dict[str, dict[str, list[str]]] = {}
    for name, spec in value.items():
        if isinstance(name, str) and ACTION_PATTERN.match(name) and isinstance(spec, dict):
            fields = {f: _names(f, spec[f]) for f in FIELDS if f in spec}
            if fields:
                out[name] = fields
    return out


# ── Conflits et vérification ─────────────────────────────────────────────────

def conflicts(controls: dict[str, Control]) -> dict[tuple[str, str], list[str]]:
    """Touches, boutons et axes liés à plusieurs actions du jeu.

    Une action des menus (:data:`MENU_ACTIONS`) peut partager une touche avec
    une action du jeu : elles ne servent jamais en même temps ; de même pour
    les paires de :data:`SHARED_ACTIONS` (voir :func:`compatible`).

    Returns:
        ``{(champ, nom): [actions]}``, seulement pour les liaisons en conflit.
    """
    users: dict[tuple[str, str], list[str]] = {}
    for name, control in controls.items():
        for entry in control.inputs():
            users.setdefault(entry, []).append(name)
    out = {}
    for entry, names in users.items():
        if any(not compatible(a, b) for i, a in enumerate(names) for b in names[i + 1:]):
            out[entry] = names
    return out


def validate(section: Any) -> list[tuple[str, str]]:
    """Problèmes de la section ``input`` du manifeste.

    Returns:
        ``(action, message)`` ; action vide : la section elle-même.
    """
    if section is None:
        return []
    if not isinstance(section, dict):
        return [("", "la section « input » doit être un objet")]
    problems: list[tuple[str, str]] = []
    for name, spec in section.items():
        if not isinstance(name, str) or not ACTION_PATTERN.match(name):
            problems.append((str(name), f"nom d'action invalide « {name} »"))
            continue
        if not isinstance(spec, dict):
            problems.append((name, "une action doit être un objet (keys, buttons, axes)"))
            continue
        for key in spec:
            if key not in (*FIELDS, "label"):
                problems.append((name, f"réglage inconnu « {key} »"))
        for f, known, what in (("keys", None, "touche inconnue"),
                               ("buttons", BUTTONS, "bouton de manette inconnu"),
                               ("axes", AXES, "axe de manette inconnu")):
            value = spec.get(f, [])
            if not isinstance(value, list):
                problems.append((name, f"« {f} » doit être une liste"))
                continue
            for item in value:
                ok = key_name(item) is not None if known is None else \
                    isinstance(item, str) and item.strip().lower() in known
                if not ok:
                    problems.append((name, f"{what} « {item} »"))
        if name not in DEFAULT_CONTROLS and not any(spec.get(f) for f in FIELDS):
            problems.append((name, "action liée à aucune touche ni bouton"))
    return problems


def input_label(field_name: str, name: str) -> str:
    """Nom d'une touche, d'un bouton ou d'un axe pour le joueur."""
    return key_label(name) if field_name == "keys" else pad_label(name)
