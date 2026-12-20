"""
orvyx/core/scene.py

Modèle de données pur pour une scène Orvyx (format de fichier ``.scene``).
Zéro dépendance Qt / Pyglet — utilisable par l'éditeur ET le runtime.

Hiérarchie :
    SceneDocument
        └── EntityData  (entité = nœud de scène)
                └── ComponentData  (composant = comportement / donnée)

__editor_fields__ : métadonnées pour l'Inspector UI.
Chaque entrée est un dict :
    {
        "key":     str,          # nom de l'attribut Python
        "label":   str,          # clé i18n affichée dans l'Inspector
        "type":    str,          # "float" | "int" | "str" | "bool" | "color" | "vec2" | "asset"
        "default": Any,          # valeur par défaut
        # optionnels selon type :
        "min":     float | int,
        "max":     float | int,
        "step":    float,
        "accept":  str,          # filtre fichier pour "asset"  ex: "*.osprite"
    }
"""

from __future__ import annotations

import math

import json
import uuid
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, ClassVar

from orvyx.core import parallax as _parallax
from orvyx.core import particles as _particles
from orvyx.core.fileio import atomic_write_json
from orvyx.core.undo import SnapshotUndo


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:
    """Marqueur pour pyside6-lupdate (orvyx.core ne dépend pas de Qt) :
    renvoie le texte source, traduit plus tard par l'éditeur."""
    return text


# ══════════════════════════════════════════════════════════════════════════════
#  ComponentData
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class ComponentData:
    """
    Instance d'un composant attaché à une entité.

    `type_id`   : identifiant unique du type de composant  (ex: "Transform")
    `props`     : valeurs courantes  {key: value}
    """
    type_id: str
    props:   dict[str, Any] = field(default_factory=dict)

    # ------------------------------------------------------------------
    # Composants built-in avec leurs __editor_fields__
    # ------------------------------------------------------------------

    #: Champs de chaque type : ``key``, ``label``, ``type`` (float, int, str,
    #: bool, color, vec2, asset, choice), ``default`` ; facultatifs : ``min``,
    #: ``max``, ``step``, ``accept`` (asset), ``choices`` (choice), ``source``
    #: (str : liste de choix du projet, voir :mod:`orvyx.core.catalog`) ; type
    #: ``actions`` : liste d'actions (voir :mod:`orvyx.runtime.actions`).
    REGISTRY: ClassVar[dict[str, list[dict]]] = {}   # rempli par register_builtin()
    #: Valeurs liées : type → (propriété qui pilote, fonction(props) → valeurs par
    #: défaut des autres). Elles ne sont enregistrées que si on les change ;
    #: changer la propriété pilote les remet à leur défaut (choisir l'effet
    #: d'un émetteur donne sa vitesse, ses couleurs…).
    LINKED: ClassVar[dict[str, tuple[str, Any]]] = {}

    @classmethod
    def register_builtin(cls, type_id: str, editor_fields: list[dict]) -> None:
        """Déclare les champs éditables (``editor_fields``) d'un type de composant."""
        cls.REGISTRY[type_id] = editor_fields

    @classmethod
    def make(cls, type_id: str) -> "ComponentData":
        """Crée une instance avec les valeurs par défaut du registry."""
        fields = cls.REGISTRY.get(type_id, [])
        props  = {f["key"]: deepcopy(f["default"]) for f in fields}
        linked = cls.LINKED.get(type_id)
        if linked is not None:                   # valeurs liées : lues à la demande
            for key in linked[1](props):
                if key != linked[0]:
                    props.pop(key, None)
        return cls(type_id=type_id, props=props)

    def default_value(self, key: str) -> Any:
        """Valeur par défaut de ``key`` : celle liée aux autres propriétés
        (voir :attr:`LINKED`), sinon celle du registre."""
        linked = self.LINKED.get(self.type_id)
        if linked is not None:
            values = linked[1](self.props)
            if key in values:
                return values[key]
        return next((f["default"] for f in self.editor_fields if f["key"] == key), None)

    def reset_linked(self, key: str) -> list[str]:
        """``key`` vient de changer : les valeurs qu'elle pilote reprennent leur
        défaut (elles sont retirées des propriétés et lues par :meth:`default_value`).

        Returns:
            Les propriétés remises à leur défaut (vide si ``key`` ne pilote rien).
        """
        linked = self.LINKED.get(self.type_id)
        if linked is None or linked[0] != key:
            return []
        keys = [k for k in linked[1](self.props) if k != key]
        for k in keys:
            self.props.pop(k, None)
        return keys

    @property
    def editor_fields(self) -> list[dict]:
        """Champs que l'inspecteur affiche pour ce type de composant."""
        return self.REGISTRY.get(self.type_id, [])

    # ------------------------------------------------------------------
    # Sérialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Composant en dictionnaire JSON (propriétés copiées)."""
        return {"type_id": self.type_id, "props": deepcopy(self.props)}

    @classmethod
    def from_dict(cls, d: dict) -> "ComponentData":
        """Composant lu depuis :meth:`to_dict`."""
        return cls(type_id=d["type_id"], props=d.get("props", {}))


# ── Composants built-in ───────────────────────────────────────────────────────

ComponentData.register_builtin("Transform", [
    {"key": "x",        "label": QT_TRANSLATE_NOOP("Components", "X"),        "type": "float",  "default": 0.0},
    {"key": "y",        "label": QT_TRANSLATE_NOOP("Components", "Y"),        "type": "float",  "default": 0.0},
    {"key": "rotation", "label": QT_TRANSLATE_NOOP("Components", "Rotation"), "type": "float",  "default": 0.0,
     "min": -360.0, "max": 360.0, "step": 0.5},
    {"key": "scale_x",  "label": QT_TRANSLATE_NOOP("Components", "Scale X"),  "type": "float",  "default": 1.0,
     "min": 0.01, "step": 0.01},
    {"key": "scale_y",  "label": QT_TRANSLATE_NOOP("Components", "Scale Y"),  "type": "float",  "default": 1.0,
     "min": 0.01, "step": 0.01},
])

ComponentData.register_builtin("Sprite", [
    {"key": "asset",   "label": QT_TRANSLATE_NOOP("Components", "Asset"),   "type": "asset",  "default": "",
     "accept": "*.osprite *.png"},
    {"key": "visible", "label": QT_TRANSLATE_NOOP("Components", "Visible"), "type": "bool",   "default": True},
    {"key": "opacity", "label": QT_TRANSLATE_NOOP("Components", "Opacity"), "type": "float",  "default": 1.0,
     "min": 0.0, "max": 1.0, "step": 0.01},
    {"key": "tint",    "label": QT_TRANSLATE_NOOP("Components", "Tint"),    "type": "color",  "default": "#ffffff"},
    # Au sol : dessinée sous les personnages, sans tri par profondeur (dalle, tapis).
    {"key": "ground",  "label": QT_TRANSLATE_NOOP("Components", "On the ground (under characters)"),
     "type": "bool", "default": False},
    # Isométrique : les pieds (la position) sont à cette hauteur au-dessus du bas
    # de l'image, au centre de l'emprise au sol d'un bâtiment par exemple.
    {"key": "foot",    "label": QT_TRANSLATE_NOOP("Components", "Feet above the image bottom (isometric, px)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 1.0},
])

ComponentData.register_builtin("RigidBody", [
    {"key": "mass",         "label": QT_TRANSLATE_NOOP("Components", "Mass"),         "type": "float", "default": 1.0,
     "min": 0.001, "step": 0.1},
    {"key": "friction",     "label": QT_TRANSLATE_NOOP("Components", "Friction"),     "type": "float", "default": 0.5,
     "min": 0.0, "max": 1.0, "step": 0.01},
    {"key": "restitution",  "label": QT_TRANSLATE_NOOP("Components", "Restitution"),  "type": "float", "default": 0.0,
     "min": 0.0, "max": 1.0, "step": 0.01},
    {"key": "is_static",    "label": QT_TRANSLATE_NOOP("Components", "Is static"),    "type": "bool",  "default": False},
    {"key": "gravity_scale","label": QT_TRANSLATE_NOOP("Components", "Gravity scale"),"type": "float", "default": 1.0,
     "step": 0.1},
])

ComponentData.register_builtin("BoxCollider", [
    {"key": "width",    "label": QT_TRANSLATE_NOOP("Components", "Width"),    "type": "float", "default": 32.0,
     "min": 1.0},
    {"key": "height",   "label": QT_TRANSLATE_NOOP("Components", "Height"),   "type": "float", "default": 32.0,
     "min": 1.0},
    {"key": "offset_x", "label": QT_TRANSLATE_NOOP("Components", "Offset X"), "type": "float", "default": 0.0},
    {"key": "offset_y", "label": QT_TRANSLATE_NOOP("Components", "Offset Y"), "type": "float", "default": 0.0},
    {"key": "is_sensor","label": QT_TRANSLATE_NOOP("Components", "Is sensor"),"type": "bool",  "default": False},
])

ComponentData.register_builtin("CircleCollider", [
    {"key": "radius",   "label": QT_TRANSLATE_NOOP("Components", "Radius"),   "type": "float", "default": 16.0,
     "min": 1.0},
    {"key": "offset_x", "label": QT_TRANSLATE_NOOP("Components", "Offset X"), "type": "float", "default": 0.0},
    {"key": "offset_y", "label": QT_TRANSLATE_NOOP("Components", "Offset Y"), "type": "float", "default": 0.0},
    {"key": "is_sensor","label": QT_TRANSLATE_NOOP("Components", "Is sensor"),"type": "bool",  "default": False},
])

ComponentData.register_builtin("Camera", [
    {"key": "zoom",      "label": QT_TRANSLATE_NOOP("Components", "Zoom"),      "type": "float", "default": 1.0,
     "min": 0.1, "max": 10.0, "step": 0.1},
    {"key": "is_main",   "label": QT_TRANSLATE_NOOP("Components", "Main camera"),   "type": "bool",  "default": False},
    {"key": "bg_color",  "label": QT_TRANSLATE_NOOP("Components", "Background color"),  "type": "color", "default": "#1a1a2e"},
    # Suivi en jeu (CameraManager) : amorti, zone morte, secousse quand le joueur est touché.
    {"key": "smoothing", "label": QT_TRANSLATE_NOOP("Components", "Follow smoothing (s)"),
     "type": "float", "default": 0.15, "min": 0.0, "max": 5.0, "step": 0.05},
    {"key": "dead_zone_width", "label": QT_TRANSLATE_NOOP("Components", "Dead zone width"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 8.0},
    {"key": "dead_zone_height", "label": QT_TRANSLATE_NOOP("Components", "Dead zone height"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 8.0},
    {"key": "hit_shake", "label": QT_TRANSLATE_NOOP("Components", "Shake when the player is hit (px)"),
     "type": "float", "default": 3.0, "min": 0.0, "step": 1.0},
    # Défilement automatique (shoot'em up) : la vue avance seule, jusqu'au bord de la carte.
    {"key": "scroll_x", "label": QT_TRANSLATE_NOOP("Components", "Auto-scroll X (px/s)"),
     "type": "float", "default": 0.0, "step": 4.0},
    {"key": "scroll_y", "label": QT_TRANSLATE_NOOP("Components", "Auto-scroll Y (px/s)"),
     "type": "float", "default": 0.0, "step": 4.0},
    {"key": "on_scroll_end", "label": QT_TRANSLATE_NOOP("Components", "Actions at the end of the scroll"),
     "type": "actions", "default": []},
    # Vue libre (stratégie) : flèches, stick et bords de l'écran la déplacent.
    {"key": "free", "label": QT_TRANSLATE_NOOP("Components", "Free view (arrows, screen edges)"),
     "type": "bool", "default": False},
    {"key": "pan_speed", "label": QT_TRANSLATE_NOOP("Components", "Free view speed (screen px/s)"),
     "type": "float", "default": 480.0, "min": 0.0, "step": 40.0},
    # Jeu de stratégie : minicarte en haut à droite, brouillard de guerre.
    {"key": "minimap", "label": QT_TRANSLATE_NOOP("Components", "Minimap"),
     "type": "bool", "default": False},
    {"key": "fog", "label": QT_TRANSLATE_NOOP("Components", "Fog of war"),
     "type": "bool", "default": False},
])

ComponentData.register_builtin("Parallax", [
    {"key": "asset", "label": QT_TRANSLATE_NOOP("Components", "Image"), "type": "asset",
     "default": "", "accept": "*.png *.jpg *.jpeg"},
    {"key": "factor_x", "label": QT_TRANSLATE_NOOP("Components", "Horizontal scrolling"),
     "type": "float", "default": 0.5, "min": 0.0, "max": 2.0, "step": 0.05},
    {"key": "factor_y", "label": QT_TRANSLATE_NOOP("Components", "Vertical scrolling"),
     "type": "float", "default": 0.5, "min": 0.0, "max": 2.0, "step": 0.05},
    {"key": "repeat_x", "label": QT_TRANSLATE_NOOP("Components", "Repeat horizontally"),
     "type": "bool", "default": True},
    {"key": "repeat_y", "label": QT_TRANSLATE_NOOP("Components", "Repeat vertically"),
     "type": "bool", "default": False},
    {"key": "offset_x", "label": QT_TRANSLATE_NOOP("Components", "Offset X"),
     "type": "float", "default": 0.0, "step": 8.0},
    {"key": "offset_y", "label": QT_TRANSLATE_NOOP("Components", "Offset Y"),
     "type": "float", "default": 0.0, "step": 8.0},
    {"key": "speed_x", "label": QT_TRANSLATE_NOOP("Components", "Drift (px/s, horizontal)"),
     "type": "float", "default": 0.0, "step": 5.0},
    {"key": "speed_y", "label": QT_TRANSLATE_NOOP("Components", "Drift (px/s, vertical)"),
     "type": "float", "default": 0.0, "step": 5.0},
    {"key": "depth", "label": QT_TRANSLATE_NOOP("Components", "Depth (larger: further back)"),
     "type": "int", "default": 0, "min": 0, "max": 99},
    {"key": "front", "label": QT_TRANSLATE_NOOP("Components", "In front of the scene"),
     "type": "bool", "default": False},
    {"key": "opacity", "label": QT_TRANSLATE_NOOP("Components", "Opacity"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1},
])

# Éclairage (LightingManager) : une lampe qui suit l'entité (torche, fenêtre, feu).
ComponentData.register_builtin("Light", [
    {"key": "color", "label": QT_TRANSLATE_NOOP("Components", "Color"), "type": "color",
     "default": "#ffc878"},
    {"key": "radius", "label": QT_TRANSLATE_NOOP("Components", "Radius (px)"), "type": "float",
     "default": 96.0, "min": 1.0, "step": 8.0},
    {"key": "intensity", "label": QT_TRANSLATE_NOOP("Components", "Intensity"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "flicker", "label": QT_TRANSLATE_NOOP("Components", "Flicker (flame)"), "type": "float",
     "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "offset_x", "label": QT_TRANSLATE_NOOP("Components", "Offset X"), "type": "float",
     "default": 0.0, "step": 1.0},
    {"key": "offset_y", "label": QT_TRANSLATE_NOOP("Components", "Offset Y"), "type": "float",
     "default": 0.0, "step": 1.0},
])

# Effets visuels du sprite (shader commun, voir orvyx.runtime.visual_fx) :
# contour, vent, couleur de camp.
ComponentData.register_builtin("VisualFx", [
    {"key": "outline", "label": QT_TRANSLATE_NOOP("Components", "Outline (image pixels, 0: none)"),
     "type": "float", "default": 0.0, "min": 0.0, "max": 8.0, "step": 0.5},
    {"key": "outline_color", "label": QT_TRANSLATE_NOOP("Components", "Outline color"),
     "type": "color", "default": "#ffffff"},
    {"key": "sway", "label": QT_TRANSLATE_NOOP("Components", "Sway in the wind (px)"),
     "type": "float", "default": 0.0, "min": 0.0, "max": 64.0, "step": 0.5},
    {"key": "sway_speed", "label": QT_TRANSLATE_NOOP("Components", "Sway speed (per second)"),
     "type": "float", "default": 0.5, "min": 0.0, "max": 10.0, "step": 0.1},
    {"key": "team_color", "label": QT_TRANSLATE_NOOP("Components", "Team color (empty: none)"),
     "type": "color", "default": ""},
    {"key": "team_hue", "label": QT_TRANSLATE_NOOP("Components", "Hue to recolor (degrees, 240: blue)"),
     "type": "float", "default": 240.0, "min": 0.0, "max": 360.0, "step": 5.0},
    {"key": "team_range", "label": QT_TRANSLATE_NOOP("Components", "Hue range (degrees)"),
     "type": "float", "default": 30.0, "min": 1.0, "max": 180.0, "step": 5.0},
])

# Shaders du projet (orvyx.core.shaders) : un fichier .glsl sur le sprite, ou sur
# tout l'écran ; leurs réglages (les « uniform » du fichier) s'ajoutent dans l'inspecteur.
ComponentData.register_builtin("Shader", [
    {"key": "asset", "label": QT_TRANSLATE_NOOP("Components", "Shader file (.glsl)"),
     "type": "asset", "default": "", "accept": "*.glsl"},
])
ComponentData.register_builtin("ScreenShader", [
    {"key": "asset", "label": QT_TRANSLATE_NOOP("Components", "Shader file (.glsl)"),
     "type": "asset", "default": "", "accept": "*.glsl"},
])

# Ambiance de la scène (LightingManager) : lumière ambiante (la nuit), halo des
# lampes, étalonnage et vignettage de l'image.
ComponentData.register_builtin("Ambience", [
    {"key": "ambient", "label": QT_TRANSLATE_NOOP("Components", "Ambient light (white: daylight)"),
     "type": "color", "default": "#ffffff"},
    {"key": "glow", "label": QT_TRANSLATE_NOOP("Components", "Lamp glow"), "type": "float",
     "default": 0.35, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "vignette", "label": QT_TRANSLATE_NOOP("Components", "Vignette"), "type": "float",
     "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "saturation", "label": QT_TRANSLATE_NOOP("Components", "Saturation"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "contrast", "label": QT_TRANSLATE_NOOP("Components", "Contrast"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "brightness", "label": QT_TRANSLATE_NOOP("Components", "Brightness"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "tint", "label": QT_TRANSLATE_NOOP("Components", "Tint"), "type": "color",
     "default": "#ffffff"},
    # Effets d'écran (orvyx.runtime.post) : une dernière passe sur toute l'image.
    {"key": "bloom", "label": QT_TRANSLATE_NOOP("Components", "Bloom (bright parts glow)"),
     "type": "float", "default": 0.0, "min": 0.0, "max": 3.0, "step": 0.05},
    {"key": "bloom_threshold", "label": QT_TRANSLATE_NOOP("Components", "Bloom threshold"),
     "type": "float", "default": 0.7, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "aberration", "label": QT_TRANSLATE_NOOP("Components", "Chromatic aberration"),
     "type": "float", "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "pixelate", "label": QT_TRANSLATE_NOOP("Components", "Big pixels (game pixels)"),
     "type": "float", "default": 0.0, "min": 0.0, "max": 64.0, "step": 1.0},
    {"key": "crt", "label": QT_TRANSLATE_NOOP("Components", "CRT screen"), "type": "float",
     "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "grain", "label": QT_TRANSLATE_NOOP("Components", "Film grain"), "type": "float",
     "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "heat", "label": QT_TRANSLATE_NOOP("Components", "Heat haze"), "type": "float",
     "default": 0.0, "min": 0.0, "max": 1.0, "step": 0.05},
])

ComponentData.register_builtin("Script", [
    {"key": "path",      "label": QT_TRANSLATE_NOOP("Components", "Script path"),      "type": "asset", "default": "",
     "accept": "*.py"},
])

# Graphe de nœuds (logic/*.graph, LogicManager) : ses événements « pressed:dash »,
# « enter:Porte »… se déclenchent dans la scène ; « start » quand elle est chargée.
ComponentData.register_builtin("Logic", [
    {"key": "graph", "label": QT_TRANSLATE_NOOP("Components", "Logic graph"), "type": "asset",
     "default": "", "accept": "*.graph"},
])

ComponentData.register_builtin("AudioSource", [
    {"key": "asset",    "label": QT_TRANSLATE_NOOP("Components", "Audio file"),    "type": "asset",  "default": "",
     "accept": "*.wav *.ogg *.mp3"},
    {"key": "volume",   "label": QT_TRANSLATE_NOOP("Components", "Volume"),   "type": "float",  "default": 1.0,
     "min": 0.0, "max": 1.0, "step": 0.01},
    {"key": "loop",     "label": QT_TRANSLATE_NOOP("Components", "Loop"),     "type": "bool",   "default": False},
    {"key": "autoplay", "label": QT_TRANSLATE_NOOP("Components", "Autoplay"), "type": "bool",   "default": False},
])

ComponentData.register_builtin("TilemapRenderer", [
    {"key": "asset",    "label": QT_TRANSLATE_NOOP("Components", "Tilemap file"),    "type": "asset", "default": "",
     "accept": "*.tmj *.json *.omap"},
    {"key": "layer",    "label": QT_TRANSLATE_NOOP("Components", "Layer"),    "type": "str",   "default": "world"},
    {"key": "visible",  "label": QT_TRANSLATE_NOOP("Components", "Visible"),  "type": "bool",  "default": True},
])

# Animation par planche : une ligne par direction, une colonne par image.
# Les clips (« idle », « walk »…) listent les colonnes à enchaîner.
ComponentData.register_builtin("Animation", [
    {"key": "sheet",      "label": QT_TRANSLATE_NOOP("Components", "Sprite sheet"), "type": "asset", "default": "",
     "accept": "*.oanim *.png *.osprite"},
    {"key": "columns",    "label": QT_TRANSLATE_NOOP("Components", "Columns"),    "type": "int",   "default": 3,
     "min": 1},
    {"key": "rows",       "label": QT_TRANSLATE_NOOP("Components", "Rows"),       "type": "int",   "default": 4,
     "min": 1},
    {"key": "fps",        "label": QT_TRANSLATE_NOOP("Components", "Frames per second"), "type": "float", "default": 8.0,
     "min": 0.1, "step": 1.0},
    {"key": "directions", "label": QT_TRANSLATE_NOOP("Components", "Row directions"), "type": "str",
     "default": "down,left,right,up"},
    {"key": "idle",       "label": QT_TRANSLATE_NOOP("Components", "Idle frames"), "type": "str", "default": "0"},
    {"key": "walk",       "label": QT_TRANSLATE_NOOP("Components", "Walk frames"), "type": "str", "default": "1,2"},
    {"key": "attack",     "label": QT_TRANSLATE_NOOP("Components", "Attack frames"), "type": "str", "default": ""},
    {"key": "jump",       "label": QT_TRANSLATE_NOOP("Components", "Jump frames"), "type": "str", "default": ""},
    {"key": "fall",       "label": QT_TRANSLATE_NOOP("Components", "Fall frames"), "type": "str", "default": ""},
    # Combat : 2e et 3e coups d'une suite (Attack.combo), garde, sonné par un coup.
    {"key": "attack2",    "label": QT_TRANSLATE_NOOP("Components", "Second attack frames"), "type": "str",
     "default": ""},
    {"key": "attack3",    "label": QT_TRANSLATE_NOOP("Components", "Third attack frames"), "type": "str",
     "default": ""},
    {"key": "guard",      "label": QT_TRANSLATE_NOOP("Components", "Guard frames"), "type": "str", "default": ""},
    {"key": "hurt",       "label": QT_TRANSLATE_NOOP("Components", "Hurt frames"), "type": "str", "default": ""},
    # Mort : jouée une fois par le corps laissé au sol (Health.corpse_time).
    {"key": "death",      "label": QT_TRANSLATE_NOOP("Components", "Death frames"), "type": "str", "default": ""},
])

ComponentData.register_builtin("PlayerController", [
    {"key": "speed",      "label": QT_TRANSLATE_NOOP("Components", "Speed"),      "type": "float", "default": 64.0,
     "min": 0.0, "step": 1.0},
    # Carte isométrique : les flèches suivent les axes de la carte (diagonales de l'écran).
    {"key": "iso_axes",   "label": QT_TRANSLATE_NOOP("Components", "Follow the isometric axes"),
     "type": "bool", "default": False},
    # Un clic sur la carte : il y va, en contournant les murs.
    {"key": "click_to_move", "label": QT_TRANSLATE_NOOP("Components", "Click to move"),
     "type": "bool", "default": False},
    # Jeu de plateforme (gravité du projet) : hauteur du saut et sauts en l'air.
    {"key": "jump_height", "label": QT_TRANSLATE_NOOP("Components", "Jump height"),
     "type": "float", "default": 72.0, "min": 0.0, "step": 4.0},
    {"key": "air_jumps", "label": QT_TRANSLATE_NOOP("Components", "Jumps in the air"),
     "type": "int", "default": 0, "min": 0},
    # Plateforme : retomber sur un ennemi le blesse (0 : il blesse le joueur, comme avant).
    {"key": "stomp", "label": QT_TRANSLATE_NOOP("Components", "Damage when landing on an enemy"),
     "type": "int", "default": 1, "min": 0},
    # Combat : tenir « guard » (V, H, RB) l'arrête et pare les coups qui viennent de devant.
    {"key": "guard", "label": QT_TRANSLATE_NOOP("Components", "Can guard"),
     "type": "bool", "default": False},
    # Shoot'em up : emporté par le défilement, il ne sort pas de la vue.
    {"key": "on_screen", "label": QT_TRANSLATE_NOOP("Components", "Stays on screen"),
     "type": "bool", "default": False},
    # Course vue de dessus : haut accélère, bas freine, gauche/droite tournent ;
    # l'image regarde vers la droite et tourne avec le véhicule.
    {"key": "steering", "label": QT_TRANSLATE_NOOP("Components", "Movement"), "type": "choice",
     "default": "free", "choices": [
         ("free",    QT_TRANSLATE_NOOP("Components", "Free (walks where pushed)")),
         ("vehicle", QT_TRANSLATE_NOOP("Components", "Vehicle (accelerates and turns)")),
     ]},
    {"key": "acceleration", "label": QT_TRANSLATE_NOOP("Components", "Vehicle acceleration"),
     "type": "float", "default": 160.0, "min": 0.0, "step": 10.0},
    {"key": "turn_speed", "label": QT_TRANSLATE_NOOP("Components", "Vehicle turn speed (°/s)"),
     "type": "float", "default": 180.0, "min": 0.0, "step": 10.0},
    {"key": "grip", "label": QT_TRANSLATE_NOOP("Components", "Vehicle grip (0 to 1)"),
     "type": "float", "default": 0.85, "min": 0.0, "max": 1.0, "step": 0.05},
])

ComponentData.register_builtin("Health", [
    {"key": "maximum",    "label": QT_TRANSLATE_NOOP("Components", "Maximum"),    "type": "int",   "default": 10,
     "min": 1},
    {"key": "current",    "label": QT_TRANSLATE_NOOP("Components", "Current"),    "type": "int",   "default": 10,
     "min": 0},
    # Après un coup : rien ne la touche pendant ce temps, et elle clignote.
    {"key": "invulnerable", "label": QT_TRANSLATE_NOOP("Components", "Invulnerable after a hit (s)"),
     "type": "float", "default": 0.6, "min": 0.0, "step": 0.1},
    {"key": "blink",      "label": QT_TRANSLATE_NOOP("Components", "Blink when hit"), "type": "bool",
     "default": True},
    {"key": "flash",      "label": QT_TRANSLATE_NOOP("Components", "Flash when hit"), "type": "bool",
     "default": True},
    # Imperturbable (un boss) : les coups ne l'étourdissent pas, n'annulent pas son armement.
    {"key": "steady",     "label": QT_TRANSLATE_NOOP("Components", "Steady (not stunned by hits)"),
     "type": "bool", "default": False},
    # À 0 : effet de particules, actions (« self » : l'entité), puis elle disparaît
    # (sauf le joueur, ou si son Brain a un état « dead » / « mort »).
    {"key": "death_effect", "label": QT_TRANSLATE_NOOP("Components", "Effect at death"), "type": "str",
     "default": "dust", "source": "effect"},
    {"key": "on_death",   "label": QT_TRANSLATE_NOOP("Components", "Actions at death"), "type": "actions",
     "default": []},
    {"key": "remove",     "label": QT_TRANSLATE_NOOP("Components", "Disappears at death"), "type": "bool",
     "default": True},
    # Image laissée à sa place à la mort (la ruine d'un bâtiment), posée comme le Sprite.
    {"key": "remains",    "label": QT_TRANSLATE_NOOP("Components", "Remains image"), "type": "asset",
     "default": "", "accept": "*.png *.osprite"},
    # Le corps (clip « death » de l'Animation) ou les restes restent ces secondes, puis s'effacent.
    {"key": "corpse_time", "label": QT_TRANSLATE_NOOP("Components", "Remains stay (s)"), "type": "float",
     "default": 4.0, "min": 0.0, "max": 600.0},
    # Points ajoutés au score (variable « score ») quand elle est vaincue.
    {"key": "points",     "label": QT_TRANSLATE_NOOP("Components", "Points when defeated (score)"),
     "type": "int", "default": 0, "min": 0},
])

# Attaque (HealthManager) : la touche « attack » (le joueur), ou engine.health.attack,
# frappe devant l'entité une boîte de « range » × « width » pixels.
ComponentData.register_builtin("Attack", [
    {"key": "amount",    "label": QT_TRANSLATE_NOOP("Components", "Damage"), "type": "int",
     "default": 1, "min": 0},
    {"key": "target",    "label": QT_TRANSLATE_NOOP("Components", "Hurts"), "type": "choice",
     "default": "enemies", "choices": [
         ("enemies", QT_TRANSLATE_NOOP("Components", "Enemies")),
         ("player",  QT_TRANSLATE_NOOP("Components", "The player")),
         ("all",     QT_TRANSLATE_NOOP("Components", "Everyone")),
         ("foes",    QT_TRANSLATE_NOOP("Components", "Other camps")),
     ]},
    {"key": "range",     "label": QT_TRANSLATE_NOOP("Components", "Range in front (px)"), "type": "float",
     "default": 14.0, "min": 0.0, "step": 1.0},
    {"key": "width",     "label": QT_TRANSLATE_NOOP("Components", "Width (px)"), "type": "float",
     "default": 16.0, "min": 0.0, "step": 1.0},
    {"key": "cooldown",  "label": QT_TRANSLATE_NOOP("Components", "Cooldown (s)"), "type": "float",
     "default": 0.4, "min": 0.0, "step": 0.1},
    {"key": "knockback", "label": QT_TRANSLATE_NOOP("Components", "Knockback (px/s)"), "type": "float",
     "default": 160.0, "min": 0.0, "step": 10.0},
    {"key": "effect",    "label": QT_TRANSLATE_NOOP("Components", "Effect"), "type": "str",
     "default": "sparkles", "source": "effect"},
    {"key": "sound",     "label": QT_TRANSLATE_NOOP("Components", "Sound when it hits"),
     "type": "asset", "default": "", "accept": "*.wav *.ogg *.mp3"},
    # La cible ne bouge ni n'attaque pendant ce temps.
    {"key": "stun",      "label": QT_TRANSLATE_NOOP("Components", "Stuns for (s)"), "type": "float",
     "default": 0.2, "min": 0.0, "step": 0.05},
    # Temps d'armement : le coup part après ce délai, un coup reçu l'annule.
    {"key": "windup",    "label": QT_TRANSLATE_NOOP("Components", "Wind-up (s)"), "type": "float",
     "default": 0.0, "min": 0.0, "step": 0.05},
    # Suite de coups : attack, attack2, attack3 ; la dernière frappe fait plus mal.
    {"key": "combo",     "label": QT_TRANSLATE_NOOP("Components", "Hits in a combo"), "type": "int",
     "default": 1, "min": 1},
    {"key": "finisher",  "label": QT_TRANSLATE_NOOP("Components", "Extra damage of the last hit"),
     "type": "int", "default": 1, "min": 0},
    {"key": "shake",     "label": QT_TRANSLATE_NOOP("Components", "Camera shake on hit (px)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 0.5},
])

# Tir (ProjectileManager) : l'entité lance des projectiles ; « count » par salve,
# écartés de « spread » degrés, dans la direction « direction » (0 : à droite,
# 90 : en haut) ou vers sa cible (« aim »), tournée de « spin » à chaque salve.
ComponentData.register_builtin("Shooter", [
    {"key": "fire",      "label": QT_TRANSLATE_NOOP("Components", "Fires"), "type": "choice",
     "default": "auto", "choices": [
         ("auto",    QT_TRANSLATE_NOOP("Components", "On its own, when on screen")),
         ("key",     QT_TRANSLATE_NOOP("Components", "While the attack key is held (player)")),
         ("actions", QT_TRANSLATE_NOOP("Components", "Only with the fire action")),
     ]},
    {"key": "target",    "label": QT_TRANSLATE_NOOP("Components", "Hurts"), "type": "choice",
     "default": "player", "choices": [
         ("player",  QT_TRANSLATE_NOOP("Components", "The player")),
         ("enemies", QT_TRANSLATE_NOOP("Components", "Enemies")),
         ("all",     QT_TRANSLATE_NOOP("Components", "Everyone")),
         ("foes",    QT_TRANSLATE_NOOP("Components", "Other camps")),
     ]},
    {"key": "amount",    "label": QT_TRANSLATE_NOOP("Components", "Damage"), "type": "int",
     "default": 1, "min": 0},
    {"key": "bullet",    "label": QT_TRANSLATE_NOOP("Components", "Bullet image"), "type": "asset",
     "default": "", "accept": "*.png"},
    {"key": "color",     "label": QT_TRANSLATE_NOOP("Components", "Bullet color (without image)"),
     "type": "color", "default": "#ffe066"},
    {"key": "size",      "label": QT_TRANSLATE_NOOP("Components", "Bullet size (px)"), "type": "float",
     "default": 4.0, "min": 1.0, "step": 1.0},
    {"key": "speed",     "label": QT_TRANSLATE_NOOP("Components", "Bullet speed"), "type": "float",
     "default": 200.0, "min": 0.0, "step": 10.0},
    {"key": "direction", "label": QT_TRANSLATE_NOOP("Components", "Direction (°)"), "type": "float",
     "default": 180.0, "min": -360.0, "max": 360.0, "step": 15.0},
    {"key": "aim",       "label": QT_TRANSLATE_NOOP("Components", "Aims at its target"), "type": "bool",
     "default": False},
    {"key": "range",     "label": QT_TRANSLATE_NOOP("Components", "Range (px, 0: unlimited)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 8.0},
    {"key": "priority",  "label": QT_TRANSLATE_NOOP("Components", "Target"), "type": "choice",
     "default": "nearest", "choices": [
         ("nearest",   QT_TRANSLATE_NOOP("Components", "The nearest")),
         ("first",     QT_TRANSLATE_NOOP("Components", "The furthest along its path")),
         ("last",      QT_TRANSLATE_NOOP("Components", "The least far along its path")),
         ("weakest",   QT_TRANSLATE_NOOP("Components", "The weakest")),
         ("strongest", QT_TRANSLATE_NOOP("Components", "The strongest")),
     ]},
    {"key": "count",     "label": QT_TRANSLATE_NOOP("Components", "Bullets per shot"), "type": "int",
     "default": 1, "min": 1},
    {"key": "spread",    "label": QT_TRANSLATE_NOOP("Components", "Angle between bullets (°)"),
     "type": "float", "default": 15.0, "min": 0.0, "max": 360.0, "step": 5.0},
    {"key": "spin",      "label": QT_TRANSLATE_NOOP("Components", "Turns at each shot (°)"),
     "type": "float", "default": 0.0, "min": -360.0, "max": 360.0, "step": 5.0},
    {"key": "cooldown",  "label": QT_TRANSLATE_NOOP("Components", "Time between shots (s)"),
     "type": "float", "default": 1.0, "min": 0.02, "step": 0.05},
    {"key": "delay",     "label": QT_TRANSLATE_NOOP("Components", "First shot after (s)"),
     "type": "float", "default": 0.5, "min": 0.0, "step": 0.1},
    {"key": "offset_x",  "label": QT_TRANSLATE_NOOP("Components", "Muzzle X"), "type": "float",
     "default": 0.0, "step": 1.0},
    {"key": "offset_y",  "label": QT_TRANSLATE_NOOP("Components", "Muzzle Y"), "type": "float",
     "default": 0.0, "step": 1.0},
    {"key": "life",      "label": QT_TRANSLATE_NOOP("Components", "Bullet lifetime (s)"),
     "type": "float", "default": 4.0, "min": 0.1, "step": 0.5},
    {"key": "walls",     "label": QT_TRANSLATE_NOOP("Components", "Stopped by walls"), "type": "bool",
     "default": True},
    {"key": "trail",     "label": QT_TRANSLATE_NOOP("Components", "Trail of the bullet (effect)"),
     "type": "str", "default": "", "source": "effect"},
    {"key": "splash",    "label": QT_TRANSLATE_NOOP("Components", "Splash radius (px, 0: none)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 4.0},
    {"key": "vs_buildings", "label": QT_TRANSLATE_NOOP("Components", "Damage to buildings (×)"),
     "type": "float", "default": 1.0, "min": 0.0, "step": 0.5},
    {"key": "effect",    "label": QT_TRANSLATE_NOOP("Components", "Effect on hit"), "type": "str",
     "default": "sparkles", "source": "effect"},
    {"key": "sound",     "label": QT_TRANSLATE_NOOP("Components", "Sound"), "type": "asset",
     "default": "", "accept": "*.wav *.ogg *.mp3"},
])

# Dégâts au contact (HealthManager) : l'entité blesse celles qui ont une Health
# quand leurs colliders sont à moins de « reach » pixels l'un de l'autre.
ComponentData.register_builtin("Damage", [
    {"key": "amount",    "label": QT_TRANSLATE_NOOP("Components", "Damage"), "type": "int",
     "default": 1, "min": 0},
    {"key": "target",    "label": QT_TRANSLATE_NOOP("Components", "Hurts"), "type": "choice",
     "default": "player", "choices": [
         ("player",  QT_TRANSLATE_NOOP("Components", "The player")),
         ("enemies", QT_TRANSLATE_NOOP("Components", "Enemies")),
         ("all",     QT_TRANSLATE_NOOP("Components", "Everyone")),
         ("foes",    QT_TRANSLATE_NOOP("Components", "Other camps")),
     ]},
    # 10 px : un poursuivant de l'IA s'arrête à 14 px du joueur (centre à centre).
    {"key": "reach",     "label": QT_TRANSLATE_NOOP("Components", "Reach (px)"), "type": "float",
     "default": 10.0, "min": 0.0, "step": 1.0},
    {"key": "cooldown",  "label": QT_TRANSLATE_NOOP("Components", "Cooldown (s)"), "type": "float",
     "default": 1.0, "min": 0.0, "step": 0.1},
    {"key": "knockback", "label": QT_TRANSLATE_NOOP("Components", "Knockback (px/s)"), "type": "float",
     "default": 140.0, "min": 0.0, "step": 10.0},
])

# Effet infligé (EffectManager) : qui est blessé par cette entité — au contact,
# par ses coups ou ses projectiles — reçoit cet effet passager.
ComponentData.register_builtin("Afflict", [
    {"key": "kind", "label": QT_TRANSLATE_NOOP("Components", "Effect"), "type": "choice",
     "default": "slow", "choices": [
         ("slow",   QT_TRANSLATE_NOOP("Components", "Slow")),
         ("haste",  QT_TRANSLATE_NOOP("Components", "Haste")),
         ("poison", QT_TRANSLATE_NOOP("Components", "Poison")),
         ("regen",  QT_TRANSLATE_NOOP("Components", "Regeneration")),
         ("stun",   QT_TRANSLATE_NOOP("Components", "Stun")),
     ]},
    {"key": "duration", "label": QT_TRANSLATE_NOOP("Components", "Duration (s)"), "type": "float",
     "default": 3.0, "min": 0.1, "step": 0.5},
    {"key": "strength", "label": QT_TRANSLATE_NOOP("Components", "Strength (0: default)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 0.1},
    {"key": "chance", "label": QT_TRANSLATE_NOOP("Components", "Chance (0 to 1)"), "type": "float",
     "default": 1.0, "min": 0.0, "max": 1.0, "step": 0.1},
])

# Dialogue d'un personnage ou d'un objet : les répliques viennent du fichier
# de langue du projet (lang/<code>.json, section « dialogues »).
ComponentData.register_builtin("Dialogue", [
    {"key": "key",        "label": QT_TRANSLATE_NOOP("Components", "Dialogue key"), "type": "str", "default": "",
     "source": "dialogue"},
    {"key": "speaker",    "label": QT_TRANSLATE_NOOP("Components", "Speaker name"), "type": "str", "default": ""},
])

# Émetteur de particules (ParticleManager) : effet, débit, zone d'émission, puis
# réglages de l'effet (remplis par l'effet choisi, voir orvyx.core.particles).
_SMOKE = _particles.settings_of("smoke")
ComponentData.register_builtin("ParticleEmitter", [
    {"key": "effect",   "label": QT_TRANSLATE_NOOP("Components", "Effect"), "type": "choice",
     "default": "smoke", "choices": [
         ("fire",     QT_TRANSLATE_NOOP("Components", "Fire")),
         ("smoke",    QT_TRANSLATE_NOOP("Components", "Smoke")),
         ("snow",     QT_TRANSLATE_NOOP("Components", "Snow")),
         ("rain",     QT_TRANSLATE_NOOP("Components", "Rain")),
         ("water",    QT_TRANSLATE_NOOP("Components", "Water")),
         ("sparkles", QT_TRANSLATE_NOOP("Components", "Sparkles")),
         ("dust",     QT_TRANSLATE_NOOP("Components", "Dust")),
     ]},
    {"key": "rate",     "label": QT_TRANSLATE_NOOP("Components", "Particles per second"),
     "type": "float", "default": _SMOKE["rate"], "min": 0.0, "step": 1.0},
    {"key": "width",    "label": QT_TRANSLATE_NOOP("Components", "Width"),  "type": "float", "default": 0.0,
     "min": 0.0},
    {"key": "height",   "label": QT_TRANSLATE_NOOP("Components", "Height"), "type": "float", "default": 0.0,
     "min": 0.0},
    {"key": "screen",   "label": QT_TRANSLATE_NOOP("Components", "Whole screen"), "type": "bool",
     "default": False},
    {"key": "speed",    "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": _SMOKE["speed"], "min": 0.0, "step": 5.0},
    {"key": "direction", "label": QT_TRANSLATE_NOOP("Components", "Direction (°)"),
     "type": "float", "default": _SMOKE["direction"], "min": -360.0, "max": 360.0, "step": 15.0},
    {"key": "spread",   "label": QT_TRANSLATE_NOOP("Components", "Spread (°)"), "type": "float",
     "default": _SMOKE["spread"], "min": 0.0, "max": 360.0, "step": 10.0},
    {"key": "life",     "label": QT_TRANSLATE_NOOP("Components", "Lifetime (s)"), "type": "float",
     "default": _SMOKE["life"], "min": 0.01, "step": 0.1},
    {"key": "size_start", "label": QT_TRANSLATE_NOOP("Components", "Start size"), "type": "float",
     "default": _SMOKE["size_start"], "min": 0.0, "step": 0.5},
    {"key": "size_end", "label": QT_TRANSLATE_NOOP("Components", "End size"), "type": "float",
     "default": _SMOKE["size_end"], "min": 0.0, "step": 0.5},
    {"key": "color_start", "label": QT_TRANSLATE_NOOP("Components", "Start color"), "type": "color",
     "default": _SMOKE["color_start"]},
    {"key": "color_end", "label": QT_TRANSLATE_NOOP("Components", "End color"), "type": "color",
     "default": _SMOKE["color_end"]},
    {"key": "gravity",  "label": QT_TRANSLATE_NOOP("Components", "Gravity"), "type": "float",
     "default": _SMOKE["gravity"], "step": 10.0},
    {"key": "mode",     "label": QT_TRANSLATE_NOOP("Components", "Emission"), "type": "choice",
     "default": _particles.CONTINUOUS, "choices": [
         (_particles.CONTINUOUS, QT_TRANSLATE_NOOP("Components", "Continuous")),
         (_particles.BURST,      QT_TRANSLATE_NOOP("Components", "Bursts")),
     ]},
    {"key": "burst",    "label": QT_TRANSLATE_NOOP("Components", "Per burst"), "type": "int",
     "default": _SMOKE["burst"], "min": 0},
    {"key": "interval", "label": QT_TRANSLATE_NOOP("Components", "Burst every (s)"),
     "type": "float", "default": _SMOKE["interval"], "min": 0.0, "step": 0.1},
])
# Intelligence d'un PNJ ou d'un ennemi (AIManager, orvyx.runtime.managers.ai) :
# un comportement, et ce qu'il fait au calme (sans joueur en vue).
# Objet à ramasser (pièce, clé, cœur) : au contact du joueur, il donne un objet
# de l'inventaire et / ou ajoute à une variable de partie, fait ses actions,
# puis disparaît pour de bon.
ComponentData.register_builtin("Pickup", [
    {"key": "item", "label": QT_TRANSLATE_NOOP("Components", "Item"), "type": "str",
     "default": "", "source": "item"},
    {"key": "count", "label": QT_TRANSLATE_NOOP("Components", "Count"), "type": "int",
     "default": 1, "min": 1},
    {"key": "variable", "label": QT_TRANSLATE_NOOP("Components", "Adds to the variable"),
     "type": "str", "default": "", "source": "variable"},
    {"key": "value", "label": QT_TRANSLATE_NOOP("Components", "Amount"), "type": "int",
     "default": 1},
    {"key": "heal", "label": QT_TRANSLATE_NOOP("Components", "Heals"), "type": "int",
     "default": 0, "min": 0},
    {"key": "reach", "label": QT_TRANSLATE_NOOP("Components", "Reach (px)"), "type": "float",
     "default": 4.0, "min": 0.0, "step": 1.0},
    {"key": "effect", "label": QT_TRANSLATE_NOOP("Components", "Effect"), "type": "str",
     "default": "sparkles", "source": "effect"},
    {"key": "sound", "label": QT_TRANSLATE_NOOP("Components", "Sound"), "type": "asset",
     "default": "", "accept": "*.wav *.ogg *.mp3"},
    {"key": "actions", "label": QT_TRANSLATE_NOOP("Components", "Actions when picked up"),
     "type": "actions", "default": []},
])

# Plateforme mobile (ou tout objet qui fait des allers-retours) : suit un chemin
# de la carte, sinon va de sa position à sa position + distance.
ComponentData.register_builtin("Mover", [
    {"key": "path", "label": QT_TRANSLATE_NOOP("Components", "Path"), "type": "str",
     "default": "", "source": "path"},
    {"key": "distance_x", "label": QT_TRANSLATE_NOOP("Components", "Distance X"), "type": "float",
     "default": 0.0, "step": 8.0},
    {"key": "distance_y", "label": QT_TRANSLATE_NOOP("Components", "Distance Y"), "type": "float",
     "default": 0.0, "step": 8.0},
    {"key": "speed", "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": 40.0, "min": 0.0, "step": 5.0},
    {"key": "pause", "label": QT_TRANSLATE_NOOP("Components", "Pause (s)"), "type": "float",
     "default": 0.5, "min": 0.0, "step": 0.5},
    {"key": "loop", "label": QT_TRANSLATE_NOOP("Components", "At the end"), "type": "choice",
     "default": "back", "choices": [
         ("back",  QT_TRANSLATE_NOOP("Components", "Come back the same way")),
         ("cycle", QT_TRANSLATE_NOOP("Components", "Start again from the beginning")),
         ("stop",  QT_TRANSLATE_NOOP("Components", "Stop")),
         ("remove", QT_TRANSLATE_NOOP("Components", "Disappear")),
     ]},
    # Shoot'em up : immobile tant que la vue ne l'a pas atteinte.
    {"key": "on_screen", "label": QT_TRANSLATE_NOOP("Components", "Waits until it is on screen"),
     "type": "bool", "default": False},
    # Tower defense : l'ennemi arrivé au bout du chemin fait perdre une vie.
    {"key": "on_end", "label": QT_TRANSLATE_NOOP("Components", "Actions at the end of the path"),
     "type": "actions", "default": []},
])

# Briques de donjon (PuzzleManager) : coffre, porte verrouillée, interrupteur, bloc.
ComponentData.register_builtin("Chest", [
    {"key": "item",  "label": QT_TRANSLATE_NOOP("Components", "Item inside"), "type": "str",
     "default": "", "source": "item"},
    {"key": "count", "label": QT_TRANSLATE_NOOP("Components", "Count"), "type": "int",
     "default": 1, "min": 1},
    {"key": "opened_image", "label": QT_TRANSLATE_NOOP("Components", "Image when open"),
     "type": "asset", "default": "", "accept": "*.png"},
    {"key": "actions", "label": QT_TRANSLATE_NOOP("Components", "Actions when opened"),
     "type": "actions", "default": []},
])

ComponentData.register_builtin("Lock", [
    {"key": "key",      "label": QT_TRANSLATE_NOOP("Components", "Key item"), "type": "str",
     "default": "", "source": "item"},
    {"key": "consume",  "label": QT_TRANSLATE_NOOP("Components", "Uses up the key"), "type": "bool",
     "default": True},
    {"key": "variable", "label": QT_TRANSLATE_NOOP("Components", "Opens when variable is true"),
     "type": "str", "default": "", "source": "variable"},
    {"key": "message",  "label": QT_TRANSLATE_NOOP("Components", "Message without the key"),
     "type": "str", "default": "lock.locked"},
])

ComponentData.register_builtin("Switch", [
    {"key": "variable", "label": QT_TRANSLATE_NOOP("Components", "Variable"), "type": "str",
     "default": "", "source": "variable"},
    {"key": "mode",     "label": QT_TRANSLATE_NOOP("Components", "Kind"), "type": "choice",
     "default": "lever", "choices": [
         ("lever", QT_TRANSLATE_NOOP("Components", "Lever (confirm toggles it)")),
         ("plate", QT_TRANSLATE_NOOP("Components", "Pressure plate (on while pressed)")),
     ]},
    {"key": "on_image", "label": QT_TRANSLATE_NOOP("Components", "Image when on"),
     "type": "asset", "default": "", "accept": "*.png"},
    {"key": "actions_on",  "label": QT_TRANSLATE_NOOP("Components", "Actions when on"),
     "type": "actions", "default": []},
    {"key": "actions_off", "label": QT_TRANSLATE_NOOP("Components", "Actions when off"),
     "type": "actions", "default": []},
])

ComponentData.register_builtin("Pushable", [
    {"key": "step",  "label": QT_TRANSLATE_NOOP("Components", "Step (px)"), "type": "float",
     "default": 16.0, "min": 1.0, "step": 1.0},
    {"key": "speed", "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": 64.0, "min": 1.0, "step": 8.0},
    {"key": "push_time", "label": QT_TRANSLATE_NOOP("Components", "Push for (s)"), "type": "float",
     "default": 0.25, "min": 0.0, "step": 0.05},
])

# Générateur (SpawnManager) : fait apparaître des copies d'un modèle d'entité
# (prefabs/*.entity) à sa place, à intervalles réguliers.
ComponentData.register_builtin("Spawner", [
    {"key": "prefab", "label": QT_TRANSLATE_NOOP("Components", "Entity template"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "start", "label": QT_TRANSLATE_NOOP("Components", "Starts"), "type": "choice",
     "default": "auto", "choices": [
         ("auto",    QT_TRANSLATE_NOOP("Components", "With the scene")),
         ("screen",  QT_TRANSLATE_NOOP("Components", "When on screen")),
         ("actions", QT_TRANSLATE_NOOP("Components", "Only with the spawner action")),
     ]},
    {"key": "count", "label": QT_TRANSLATE_NOOP("Components", "How many (0: endless)"),
     "type": "int", "default": 5, "min": 0},
    {"key": "interval", "label": QT_TRANSLATE_NOOP("Components", "Time between two (s)"),
     "type": "float", "default": 1.0, "min": 0.0, "step": 0.1},
    {"key": "delay", "label": QT_TRANSLATE_NOOP("Components", "First one after (s)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 0.1},
    {"key": "alive", "label": QT_TRANSLATE_NOOP("Components", "At most at once (0: no limit)"),
     "type": "int", "default": 0, "min": 0},
    {"key": "spread", "label": QT_TRANSLATE_NOOP("Components", "Random spread (px)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 4.0},
    # Tower defense : le générateur part avec sa vague (0 : selon « Démarre »).
    {"key": "wave", "label": QT_TRANSLATE_NOOP("Components", "Wave (0: none)"),
     "type": "int", "default": 0, "min": 0},
    {"key": "on_done", "label": QT_TRANSLATE_NOOP("Components", "Actions when all are gone"),
     "type": "actions", "default": []},
])

# Prix d'une unité ou d'un bâtiment d'un jeu de stratégie, par ressource.
_COSTS = (
    {"key": "cost_food", "label": QT_TRANSLATE_NOOP("Components", "Costs food"),
     "type": "int", "default": 0, "min": 0},
    {"key": "cost_wood", "label": QT_TRANSLATE_NOOP("Components", "Costs wood"),
     "type": "int", "default": 0, "min": 0},
    {"key": "cost_gold", "label": QT_TRANSLATE_NOOP("Components", "Costs gold"),
     "type": "int", "default": 0, "min": 0},
    {"key": "cost_stone", "label": QT_TRANSLATE_NOOP("Components", "Costs stone"),
     "type": "int", "default": 0, "min": 0},
)

# Unité d'un jeu de stratégie (UnitManager) : son camp (1 : le joueur), sa vitesse,
# sa vue (elle attaque d'elle-même l'adversaire qui y entre), sa taille de sélection.
ComponentData.register_builtin("Unit", [
    {"key": "camp", "label": QT_TRANSLATE_NOOP("Components", "Camp (1: the player)"),
     "type": "int", "default": 1, "min": 1, "max": 8},
    {"key": "speed", "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": 40.0, "min": 0.0, "step": 5.0},
    {"key": "sight", "label": QT_TRANSLATE_NOOP("Components", "Sight range"), "type": "float",
     "default": 96.0, "min": 0.0, "step": 8.0},
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Selection size (px, without collider)"),
     "type": "float", "default": 16.0, "min": 1.0, "step": 2.0},
    # Formée dans un bâtiment (EconomyManager) : son prix, son temps, sa place.
    *_COSTS,
    {"key": "time", "label": QT_TRANSLATE_NOOP("Components", "Training time (s)"),
     "type": "float", "default": 10.0, "min": 0.1, "step": 1.0},
    {"key": "population", "label": QT_TRANSLATE_NOOP("Components", "Population"),
     "type": "int", "default": 1, "min": 0},
    {"key": "naval", "label": QT_TRANSLATE_NOOP("Components", "Sails (on water tiles only)"),
     "type": "bool", "default": False},
])

# Bâtiment d'un jeu de stratégie (EconomyManager) : camp, prix, construction, ce
# qu'il loge, reçoit et forme. Il bloque le passage des unités.
ComponentData.register_builtin("Building", [
    {"key": "camp", "label": QT_TRANSLATE_NOOP("Components", "Camp (1: the player)"),
     "type": "int", "default": 1, "min": 1, "max": 8},
    *_COSTS,
    {"key": "time", "label": QT_TRANSLATE_NOOP("Components", "Construction time (s)"),
     "type": "float", "default": 20.0, "min": 0.1, "step": 1.0},
    {"key": "population", "label": QT_TRANSLATE_NOOP("Components", "Houses (population)"),
     "type": "int", "default": 0, "min": 0},
    {"key": "sight", "label": QT_TRANSLATE_NOOP("Components", "Sight range"), "type": "float",
     "default": 128.0, "min": 0.0, "step": 8.0},
    {"key": "drop_food", "label": QT_TRANSLATE_NOOP("Components", "Receives food"),
     "type": "bool", "default": False},
    {"key": "drop_wood", "label": QT_TRANSLATE_NOOP("Components", "Receives wood"),
     "type": "bool", "default": False},
    {"key": "drop_gold", "label": QT_TRANSLATE_NOOP("Components", "Receives gold"),
     "type": "bool", "default": False},
    {"key": "drop_stone", "label": QT_TRANSLATE_NOOP("Components", "Receives stone"),
     "type": "bool", "default": False},
    *({"key": f"unit_{i}", "label": label, "type": "str", "default": "", "source": "prefab"}
      for i, label in enumerate((QT_TRANSLATE_NOOP("Components", "Trains unit 1"),
                                 QT_TRANSLATE_NOOP("Components", "Trains unit 2"),
                                 QT_TRANSLATE_NOOP("Components", "Trains unit 3"),
                                 QT_TRANSLATE_NOOP("Components", "Trains unit 4")), 1)),
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Selection size (px, without collider)"),
     "type": "float", "default": 32.0, "min": 1.0, "step": 4.0},
    {"key": "gate", "label": QT_TRANSLATE_NOOP("Components", "Gate (lets its camp through)"),
     "type": "bool", "default": False},
    {"key": "shore", "label": QT_TRANSLATE_NOOP("Components", "Built on the shore (dock)"),
     "type": "bool", "default": False},
    {"key": "burns", "label": QT_TRANSLATE_NOOP("Components", "Burns when badly damaged, ruin smokes"),
     "type": "bool", "default": False},
    {"key": "line", "label": QT_TRANSLATE_NOOP("Components", "Placed in a line (walls)"),
     "type": "bool", "default": False},
])

# Soigneur (avec une Unité) : un moine, qui rend la vie aux unités de son camp.
ComponentData.register_builtin("Healer", [
    {"key": "amount", "label": QT_TRANSLATE_NOOP("Components", "Heals (life per time)"),
     "type": "int", "default": 2, "min": 1},
    {"key": "cooldown", "label": QT_TRANSLATE_NOOP("Components", "Time between heals (s)"),
     "type": "float", "default": 1.0, "min": 0.05, "step": 0.1},
    {"key": "range", "label": QT_TRANSLATE_NOOP("Components", "Heal range (px)"),
     "type": "float", "default": 40.0, "min": 1.0, "step": 4.0},
    {"key": "buildings", "label": QT_TRANSLATE_NOOP("Components", "Also repairs buildings"),
     "type": "bool", "default": False},
    {"key": "effect", "label": QT_TRANSLATE_NOOP("Components", "Effect"), "type": "str",
     "default": "sparkles", "source": "effect"},
    {"key": "sound", "label": QT_TRANSLATE_NOOP("Components", "Sound"), "type": "asset",
     "default": "", "accept": "*.wav *.ogg *.mp3"},
])

# Technologie (sur un modèle, à la place d'une Unité) : un bâtiment la
# recherche comme il forme une unité ; une fois finie, ses effets
# (« Attack.amount+2 ») changent les entités du camp, présentes et à venir.
ComponentData.register_builtin("Technology", [
    {"key": "time", "label": QT_TRANSLATE_NOOP("Components", "Research time (s)"),
     "type": "float", "default": 30.0, "min": 0.1, "step": 1.0},
    *_COSTS,
    {"key": "only", "label": QT_TRANSLATE_NOOP("Components", "Only entities with (component)"),
     "type": "str", "default": ""},
    *({"key": f"effect_{i}", "label": label, "type": "str", "default": ""}
      for i, label in ((1, QT_TRANSLATE_NOOP("Components", "Effect 1 (Component.setting+value)")),
                       (2, QT_TRANSLATE_NOOP("Components", "Effect 2")),
                       (3, QT_TRANSLATE_NOOP("Components", "Effect 3")))),
])

# Ouvrier (avec une Unité) : récolte les gisements et construit des bâtiments.
ComponentData.register_builtin("Worker", [
    {"key": "capacity", "label": QT_TRANSLATE_NOOP("Components", "Carries at most"),
     "type": "int", "default": 10, "min": 1},
    {"key": "gather_rate", "label": QT_TRANSLATE_NOOP("Components", "Gathers per second"),
     "type": "float", "default": 1.0, "min": 0.0, "step": 0.1},
    {"key": "build_rate", "label": QT_TRANSLATE_NOOP("Components", "Building speed"),
     "type": "float", "default": 1.0, "min": 0.0, "step": 0.1},
    {"key": "build_sound", "label": QT_TRANSLATE_NOOP("Components", "Sound when building"),
     "type": "asset", "default": "", "accept": "*.wav *.ogg *.mp3"},
    {"key": "build_effect", "label": QT_TRANSLATE_NOOP("Components", "Effect when building"),
     "type": "str", "default": "", "source": "effect"},
    *({"key": f"build_{i}", "label": label, "type": "str", "default": "", "source": "prefab"}
      for i, label in enumerate((QT_TRANSLATE_NOOP("Components", "Builds 1"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 2"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 3"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 4"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 5"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 6"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 7"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 8"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 9"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 10"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 11"),
                                 QT_TRANSLATE_NOOP("Components", "Builds 12")), 1)),
])

# Gisement : un arbre, une mine, un buisson… que les ouvriers récoltent.
ComponentData.register_builtin("Deposit", [
    {"key": "resource", "label": QT_TRANSLATE_NOOP("Components", "Resource"), "type": "choice",
     "default": "wood", "choices": [
         ("food",  QT_TRANSLATE_NOOP("Components", "Food")),
         ("wood",  QT_TRANSLATE_NOOP("Components", "Wood")),
         ("gold",  QT_TRANSLATE_NOOP("Components", "Gold")),
         ("stone", QT_TRANSLATE_NOOP("Components", "Stone")),
     ]},
    {"key": "amount", "label": QT_TRANSLATE_NOOP("Components", "Amount (0: endless)"),
     "type": "int", "default": 100, "min": 0},
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Selection size (px, without collider)"),
     "type": "float", "default": 16.0, "min": 1.0, "step": 2.0},
    {"key": "water", "label": QT_TRANSLATE_NOOP("Components", "In the water (boats gather it)"),
     "type": "bool", "default": False},
    {"key": "sound", "label": QT_TRANSLATE_NOOP("Components", "Sound when gathered"),
     "type": "asset", "default": "", "accept": "*.wav *.ogg *.mp3"},
])

# Réglages d'un camp (sur n'importe quelle entité) : réserves de départ, population.
ComponentData.register_builtin("Camp", [
    {"key": "camp", "label": QT_TRANSLATE_NOOP("Components", "Camp (1: the player)"),
     "type": "int", "default": 1, "min": 1, "max": 8},
    {"key": "food", "label": QT_TRANSLATE_NOOP("Components", "Food at the start"),
     "type": "int", "default": 200, "min": 0},
    {"key": "wood", "label": QT_TRANSLATE_NOOP("Components", "Wood at the start"),
     "type": "int", "default": 200, "min": 0},
    {"key": "gold", "label": QT_TRANSLATE_NOOP("Components", "Gold at the start"),
     "type": "int", "default": 100, "min": 0},
    {"key": "stone", "label": QT_TRANSLATE_NOOP("Components", "Stone at the start"),
     "type": "int", "default": 100, "min": 0},
    {"key": "max_population", "label": QT_TRANSLATE_NOOP("Components", "Population at most"),
     "type": "int", "default": 200, "min": 0},
    # L'IA qui mène ce camp (StrategyManager) : jamais le camp 1, celui du joueur.
    {"key": "ai", "label": QT_TRANSLATE_NOOP("Components", "Led by the computer"),
     "type": "choice", "default": "none", "choices": [
         ("none",   QT_TRANSLATE_NOOP("Components", "No")),
         ("easy",   QT_TRANSLATE_NOOP("Components", "Easy")),
         ("normal", QT_TRANSLATE_NOOP("Components", "Normal")),
         ("hard",   QT_TRANSLATE_NOOP("Components", "Hard")),
     ]},
    {"key": "workers", "label": QT_TRANSLATE_NOOP("Components", "Computer: workers wanted"),
     "type": "int", "default": 12, "min": 0},
    {"key": "army", "label": QT_TRANSLATE_NOOP("Components", "Computer: attacks with (units)"),
     "type": "int", "default": 6, "min": 1},
    {"key": "first_attack", "label": QT_TRANSLATE_NOOP("Components", "Computer: first attack after (s)"),
     "type": "float", "default": 180.0, "min": 0.0, "step": 10.0},
    {"key": "alert", "label": QT_TRANSLATE_NOOP("Components", "Sound when attacked (the player)"),
     "type": "asset", "default": "", "accept": "*.wav *.ogg *.mp3"},
])

# Entité qui réagit au clic de la souris (ClickManager).
ComponentData.register_builtin("Clickable", [
    {"key": "on_click", "label": QT_TRANSLATE_NOOP("Components", "Actions when clicked"),
     "type": "actions", "default": []},
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Clickable size (px, without collider)"),
     "type": "float", "default": 24.0, "min": 1.0, "step": 4.0},
])

# Tower defense (TowerManager) : emplacement où construire, et tour construite.
ComponentData.register_builtin("BuildSpot", [
    {"key": "tower_1", "label": QT_TRANSLATE_NOOP("Components", "Tower 1"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "tower_2", "label": QT_TRANSLATE_NOOP("Components", "Tower 2"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "tower_3", "label": QT_TRANSLATE_NOOP("Components", "Tower 3"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "tower_4", "label": QT_TRANSLATE_NOOP("Components", "Tower 4"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Clickable size (px, without collider)"),
     "type": "float", "default": 24.0, "min": 1.0, "step": 4.0},
])

ComponentData.register_builtin("Tower", [
    {"key": "cost", "label": QT_TRANSLATE_NOOP("Components", "Price"), "type": "int",
     "default": 10, "min": 0},
    {"key": "upgrade", "label": QT_TRANSLATE_NOOP("Components", "Upgrades into"), "type": "str",
     "default": "", "source": "prefab"},
    {"key": "sell", "label": QT_TRANSLATE_NOOP("Components", "Sold back for (% of its cost)"),
     "type": "int", "default": 50, "min": 0, "max": 100},
    {"key": "size", "label": QT_TRANSLATE_NOOP("Components", "Clickable size (px, without collider)"),
     "type": "float", "default": 24.0, "min": 1.0, "step": 4.0},
])

# Course (RaceManager) : une porte à franchir, dans l'ordre (0 : la ligne
# de départ et d'arrivée) ; un rectangle centré sur l'entité, tourné avec elle.
ComponentData.register_builtin("RaceGate", [
    {"key": "order", "label": QT_TRANSLATE_NOOP("Components", "Order (0: finish line)"),
     "type": "int", "default": 1, "min": 0},
    {"key": "width", "label": QT_TRANSLATE_NOOP("Components", "Width"), "type": "float",
     "default": 16.0, "min": 1.0, "step": 4.0},
    {"key": "height", "label": QT_TRANSLATE_NOOP("Components", "Height"), "type": "float",
     "default": 64.0, "min": 1.0, "step": 4.0},
])

# Adversaire d'une course : il conduit seul, vers le prochain passage.
ComponentData.register_builtin("RaceDriver", [
    {"key": "speed", "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": 110.0, "min": 0.0, "step": 5.0},
    {"key": "acceleration", "label": QT_TRANSLATE_NOOP("Components", "Vehicle acceleration"),
     "type": "float", "default": 150.0, "min": 0.0, "step": 10.0},
    {"key": "turn_speed", "label": QT_TRANSLATE_NOOP("Components", "Vehicle turn speed (°/s)"),
     "type": "float", "default": 200.0, "min": 0.0, "step": 10.0},
    {"key": "grip", "label": QT_TRANSLATE_NOOP("Components", "Vehicle grip (0 to 1)"),
     "type": "float", "default": 0.85, "min": 0.0, "max": 1.0, "step": 0.05},
    {"key": "caution", "label": QT_TRANSLATE_NOOP("Components", "Slows down in tight turns (0 to 1)"),
     "type": "float", "default": 0.6, "min": 0.0, "max": 1.0, "step": 0.1},
])

# Réglages de la course de la scène (un seul, sur la ligne d'arrivée par exemple).
ComponentData.register_builtin("Race", [
    {"key": "laps", "label": QT_TRANSLATE_NOOP("Components", "Laps"), "type": "int",
     "default": 3, "min": 1},
    {"key": "start", "label": QT_TRANSLATE_NOOP("Components", "Starts"), "type": "choice",
     "default": "auto", "choices": [
         ("auto",    QT_TRANSLATE_NOOP("Components", "With the scene")),
         ("actions", QT_TRANSLATE_NOOP("Components", "With the race action")),
     ]},
    {"key": "countdown", "label": QT_TRANSLATE_NOOP("Components", "Countdown (s, 0: none)"),
     "type": "int", "default": 3, "min": 0},
    {"key": "on_lap", "label": QT_TRANSLATE_NOOP("Components", "Actions at each lap (player)"),
     "type": "actions", "default": []},
    {"key": "on_finish", "label": QT_TRANSLATE_NOOP("Components", "Actions at the finish (player)"),
     "type": "actions", "default": []},
])

# Vague d'une arène (WaveManager) : l'entité attend hors du jeu que le joueur entre
# dans la zone « arena » (propriété arene), puis arrive avec la vague « wave ».
ComponentData.register_builtin("Wave", [
    {"key": "arena", "label": QT_TRANSLATE_NOOP("Components", "Arena zone"), "type": "str",
     "default": "", "source": "object"},
    {"key": "wave",  "label": QT_TRANSLATE_NOOP("Components", "Wave"), "type": "int",
     "default": 1, "min": 1},
    {"key": "delay", "label": QT_TRANSLATE_NOOP("Components", "Delay after the wave starts (s)"),
     "type": "float", "default": 0.0, "min": 0.0, "step": 0.5},
    {"key": "enter", "label": QT_TRANSLATE_NOOP("Components", "Arrives"), "type": "choice",
     "default": "here", "choices": [
         ("here",  QT_TRANSLATE_NOOP("Components", "At its place")),
         ("left",  QT_TRANSLATE_NOOP("Components", "From the left of the screen")),
         ("right", QT_TRANSLATE_NOOP("Components", "From the right of the screen")),
     ]},
])

ComponentData.register_builtin("Brain", [
    {"key": "behaviour", "label": QT_TRANSLATE_NOOP("Components", "Behaviour"), "type": "choice",
     "default": "wander", "choices": [
         ("idle",   QT_TRANSLATE_NOOP("Components", "Stand still")),
         ("wander", QT_TRANSLATE_NOOP("Components", "Wander")),
         ("patrol", QT_TRANSLATE_NOOP("Components", "Patrol a path")),
         ("pace",   QT_TRANSLATE_NOOP("Components", "Walk back and forth")),
         ("chase",  QT_TRANSLATE_NOOP("Components", "Chase the player")),
         ("flee",   QT_TRANSLATE_NOOP("Components", "Flee the player")),
         ("return", QT_TRANSLATE_NOOP("Components", "Go back to its post")),
     ]},
    {"key": "calm", "label": QT_TRANSLATE_NOOP("Components", "When calm"), "type": "choice",
     "default": "wander", "choices": [
         ("idle",   QT_TRANSLATE_NOOP("Components", "Stand still")),
         ("wander", QT_TRANSLATE_NOOP("Components", "Wander")),
         ("patrol", QT_TRANSLATE_NOOP("Components", "Patrol a path")),
         ("pace",   QT_TRANSLATE_NOOP("Components", "Walk back and forth")),
         ("return", QT_TRANSLATE_NOOP("Components", "Go back to its post")),
     ]},
    {"key": "speed", "label": QT_TRANSLATE_NOOP("Components", "Speed"), "type": "float",
     "default": 30.0, "min": 0.0, "step": 5.0},
    {"key": "run_speed", "label": QT_TRANSLATE_NOOP("Components", "Running speed"),
     "type": "float", "default": 55.0, "min": 0.0, "step": 5.0},
    {"key": "sight", "label": QT_TRANSLATE_NOOP("Components", "Sight range"), "type": "float",
     "default": 80.0, "min": 0.0, "step": 8.0},
    {"key": "give_up", "label": QT_TRANSLATE_NOOP("Components", "Gives up beyond"),
     "type": "float", "default": 140.0, "min": 0.0, "step": 8.0},
    {"key": "pause", "label": QT_TRANSLATE_NOOP("Components", "Pause (s)"), "type": "float",
     "default": 1.5, "min": 0.0, "step": 0.5},
    {"key": "radius", "label": QT_TRANSLATE_NOOP("Components", "Wander radius"),
     "type": "float", "default": 48.0, "min": 0.0, "step": 8.0},
    {"key": "zone", "label": QT_TRANSLATE_NOOP("Components", "Wander zone"), "type": "str",
     "default": "", "source": "object"},
    {"key": "path", "label": QT_TRANSLATE_NOOP("Components", "Patrol path"), "type": "str",
     "default": "", "source": "path"},
    {"key": "grid", "label": QT_TRANSLATE_NOOP("Components", "Pathfinding cell (px)"),
     "type": "float", "default": 8.0, "min": 0.0, "step": 4.0},
    {"key": "turn", "label": QT_TRANSLATE_NOOP("Components", "Mirror when walking left"),
     "type": "bool", "default": False},
    # Jeu de plateforme : fait demi-tour au bord du vide au lieu d'y tomber.
    {"key": "ledges", "label": QT_TRANSLATE_NOOP("Components", "Turn back at ledges"),
     "type": "bool", "default": True},
])
ComponentData.LINKED["ParticleEmitter"] = (
    "effect", lambda props: _particles.settings_of(str(props.get("effect", "smoke"))))

# Noms affichables pour les composants (clés i18n)
COMPONENT_DISPLAY_NAMES: dict[str, str] = {
    "Transform":       QT_TRANSLATE_NOOP("Components", "Transform"),
    "Sprite":          QT_TRANSLATE_NOOP("Components", "Sprite"),
    "RigidBody":       QT_TRANSLATE_NOOP("Components", "Rigid Body"),
    "BoxCollider":     QT_TRANSLATE_NOOP("Components", "Box Collider"),
    "CircleCollider":  QT_TRANSLATE_NOOP("Components", "Circle Collider"),
    "Camera":          QT_TRANSLATE_NOOP("Components", "Camera"),
    "Script":          QT_TRANSLATE_NOOP("Components", "Script"),
    "AudioSource":     QT_TRANSLATE_NOOP("Components", "Audio Source"),
    "TilemapRenderer": QT_TRANSLATE_NOOP("Components", "Tilemap Renderer"),
    "Animation":       QT_TRANSLATE_NOOP("Components", "Animation"),
    "PlayerController": QT_TRANSLATE_NOOP("Components", "Player Controller"),
    "Health":          QT_TRANSLATE_NOOP("Components", "Health"),
    "Damage":          QT_TRANSLATE_NOOP("Components", "Contact damage"),
    "Attack":          QT_TRANSLATE_NOOP("Components", "Attack"),
    "Shooter":         QT_TRANSLATE_NOOP("Components", "Shooter"),
    "Afflict":         QT_TRANSLATE_NOOP("Components", "Inflicted effect"),
    "Spawner":         QT_TRANSLATE_NOOP("Components", "Spawner"),
    "Unit":            QT_TRANSLATE_NOOP("Components", "Unit"),
    "Building":        QT_TRANSLATE_NOOP("Components", "Building"),
    "Worker":          QT_TRANSLATE_NOOP("Components", "Worker"),
    "Healer":          QT_TRANSLATE_NOOP("Components", "Healer"),
    "Technology":      QT_TRANSLATE_NOOP("Components", "Technology"),
    "Deposit":         QT_TRANSLATE_NOOP("Components", "Resource deposit"),
    "Camp":            QT_TRANSLATE_NOOP("Components", "Camp"),
    "Clickable":       QT_TRANSLATE_NOOP("Components", "Clickable"),
    "BuildSpot":       QT_TRANSLATE_NOOP("Components", "Tower spot"),
    "Tower":           QT_TRANSLATE_NOOP("Components", "Tower"),
    "RaceGate":        QT_TRANSLATE_NOOP("Components", "Race gate"),
    "Race":            QT_TRANSLATE_NOOP("Components", "Race"),
    "RaceDriver":      QT_TRANSLATE_NOOP("Components", "Race driver"),
    "Dialogue":        QT_TRANSLATE_NOOP("Components", "Dialogue"),
    "ParticleEmitter": QT_TRANSLATE_NOOP("Components", "Particle Emitter"),
    "Brain":           QT_TRANSLATE_NOOP("Components", "Brain"),
    "Parallax":        QT_TRANSLATE_NOOP("Components", "Parallax"),
    "Light":           QT_TRANSLATE_NOOP("Components", "Light"),
    "VisualFx":        QT_TRANSLATE_NOOP("Components", "Visual effects"),
    "Shader":          QT_TRANSLATE_NOOP("Components", "Shader"),
    "ScreenShader":    QT_TRANSLATE_NOOP("Components", "Screen shader"),
    "Ambience":        QT_TRANSLATE_NOOP("Components", "Ambience"),
    "Mover":           QT_TRANSLATE_NOOP("Components", "Moving platform"),
    "Pickup":          QT_TRANSLATE_NOOP("Components", "Pickup"),
    "Wave":            QT_TRANSLATE_NOOP("Components", "Enemy wave"),
    "Chest":           QT_TRANSLATE_NOOP("Components", "Chest"),
    "Lock":            QT_TRANSLATE_NOOP("Components", "Locked door"),
    "Switch":          QT_TRANSLATE_NOOP("Components", "Switch"),
    "Pushable":        QT_TRANSLATE_NOOP("Components", "Pushable block"),
}

#: Composants disponibles à l'ajout depuis l'Inspector, rangés par thème
#: (un sous-menu par thème, dans cet ordre).
COMPONENT_GROUPS: list[tuple[str, list[str]]] = [
    (QT_TRANSLATE_NOOP("Components", "Display"),
     ["Sprite", "Animation", "TilemapRenderer", "Parallax", "Camera"]),
    (QT_TRANSLATE_NOOP("Components", "Visual effects & light"),
     ["Light", "Ambience", "VisualFx", "ParticleEmitter", "Shader", "ScreenShader"]),
    (QT_TRANSLATE_NOOP("Components", "Physics"),
     ["RigidBody", "BoxCollider", "CircleCollider", "Mover", "Pushable"]),
    (QT_TRANSLATE_NOOP("Components", "Control & logic"),
     ["PlayerController", "Brain", "Script", "Clickable", "Dialogue"]),
    (QT_TRANSLATE_NOOP("Components", "Combat"),
     ["Health", "Damage", "Attack", "Shooter", "Afflict", "Spawner", "Wave"]),
    (QT_TRANSLATE_NOOP("Components", "Objects & puzzles"),
     ["Pickup", "Chest", "Lock", "Switch"]),
    (QT_TRANSLATE_NOOP("Components", "Strategy"),
     ["Unit", "Building", "Worker", "Healer", "Technology", "Deposit", "Camp"]),
    (QT_TRANSLATE_NOOP("Components", "Tower defense"),
     ["BuildSpot", "Tower"]),
    (QT_TRANSLATE_NOOP("Components", "Racing"),
     ["Race", "RaceGate", "RaceDriver"]),
    (QT_TRANSLATE_NOOP("Components", "Sound"),
     ["AudioSource"]),
]

#: Tous les composants ajoutables (ordre des thèmes).
ADDABLE_COMPONENTS: list[str] = [t for _, types in COMPONENT_GROUPS for t in types]


# ══════════════════════════════════════════════════════════════════════════════
#  EntityData
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class EntityData:
    """
    Nœud de scène.  Toujours créé avec un Transform.

    `uid`        : identifiant unique stable (uuid4 hex)
    `name`       : nom affiché dans la Hiérarchie
    `components` : liste ordonnée de ComponentData
    `children`   : sous-entités (arbre)
    `visible`    : visibilité dans l'éditeur
    `locked`     : non-sélectionnable dans le canvas
    `tags`       : liste de tags libres
    """
    uid:        str                   = field(default_factory=lambda: uuid.uuid4().hex)
    name:       str                   = "Entity"
    components: list[ComponentData]   = field(default_factory=list)
    children:   list["EntityData"]    = field(default_factory=list)
    visible:    bool                  = True
    locked:     bool                  = False
    tags:       list[str]             = field(default_factory=list)

    # ------------------------------------------------------------------
    # Factories
    # ------------------------------------------------------------------

    @classmethod
    def create(cls, name: str = "Entity",
               x: float = 0.0, y: float = 0.0) -> "EntityData":
        """Crée une entité avec un Transform pré-configuré."""
        transform = ComponentData.make("Transform")
        transform.props["x"] = x
        transform.props["y"] = y
        e = cls(name=name)
        e.components.append(transform)
        return e

    # ------------------------------------------------------------------
    # Accès rapide
    # ------------------------------------------------------------------

    def get_component(self, type_id: str) -> ComponentData | None:
        """Premier composant de type ``type_id`` (``None`` : absent)."""
        for c in self.components:
            if c.type_id == type_id:
                return c
        return None

    def has_component(self, type_id: str) -> bool:
        """L'entité a-t-elle un composant de type ``type_id`` ?"""
        return self.get_component(type_id) is not None

    def add_component(self, type_id: str) -> ComponentData | None:
        """Ajoute un composant si pas déjà présent. Retourne l'instance."""
        if self.has_component(type_id):
            return None
        comp = ComponentData.make(type_id)
        self.components.append(comp)
        return comp

    def remove_component(self, type_id: str) -> bool:
        """Supprime le premier composant du type donné. Retourne True si trouvé."""
        if type_id == "Transform":   # Transform est obligatoire
            return False
        for i, c in enumerate(self.components):
            if c.type_id == type_id:
                self.components.pop(i)
                return True
        return False

    @property
    def x(self) -> float:
        """Position X monde (composant Transform ; 0 sans Transform)."""
        t = self.get_component("Transform")
        return float(t.props.get("x", 0.0)) if t else 0.0

    @property
    def y(self) -> float:
        """Position Y monde (composant Transform ; 0 sans Transform)."""
        t = self.get_component("Transform")
        return float(t.props.get("y", 0.0)) if t else 0.0

    @x.setter
    def x(self, value: float) -> None:
        t = self.get_component("Transform")
        if t:
            t.props["x"] = value

    @y.setter
    def y(self, value: float) -> None:
        t = self.get_component("Transform")
        if t:
            t.props["y"] = value

    # ------------------------------------------------------------------
    # Arbre enfants
    # ------------------------------------------------------------------

    def find_by_uid(self, uid: str) -> "EntityData | None":
        """L'entité ``uid`` parmi celle-ci et ses descendants (``None`` : absente)."""
        if self.uid == uid:
            return self
        for child in self.children:
            result = child.find_by_uid(uid)
            if result:
                return result
        return None

    def all_entities(self) -> list["EntityData"]:
        """Retourne self + tous les descendants (DFS)."""
        result = [self]
        for child in self.children:
            result.extend(child.all_entities())
        return result

    # ------------------------------------------------------------------
    # Sérialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Entité et ses enfants en dictionnaire JSON."""
        return {
            "uid":        self.uid,
            "name":       self.name,
            "visible":    self.visible,
            "locked":     self.locked,
            "tags":       self.tags,
            "components": [c.to_dict() for c in self.components],
            "children":   [ch.to_dict() for ch in self.children],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "EntityData":
        """Entité lue depuis :meth:`to_dict` (ou l'ancien format à plat)."""
        if "components" not in d:
            return cls._from_legacy_dict(d)
        e = cls(
            uid      = d.get("uid", uuid.uuid4().hex),
            name     = d.get("name", "Entity"),
            visible  = d.get("visible", True),
            locked   = d.get("locked", False),
            tags     = d.get("tags", []),
        )
        e.components = [ComponentData.from_dict(c) for c in d.get("components", [])]
        e.children   = [EntityData.from_dict(ch) for ch in d.get("children", [])]
        return e

    @classmethod
    def _from_legacy_dict(cls, d: dict) -> "EntityData":
        """Ancien format (scenes/main.json des projets créés avant l'unification du format de scène, nov. 2026) :
        ``{"name", "type", "x", "y", "layer"}`` à plat, sans composants.
        La position devient un Transform ; ``type`` et ``layer`` deviennent des tags."""
        e = cls.create(d.get("name", "Entity"),
                       x=float(d.get("x", 0.0)), y=float(d.get("y", 0.0)))
        e.tags = [f"{key}:{d[key]}" for key in ("type", "layer") if d.get(key)]
        return e

    def clone(self) -> "EntityData":
        """Clone profond : un nouvel uid pour elle et chacune de ses sous-entités."""
        cloned = EntityData.from_dict(self.to_dict())
        cloned.renew_uids()
        cloned.name = f"{self.name}_copy"
        return cloned

    def renew_uids(self) -> None:
        """Donne un nouvel uid à l'entité et à toutes ses sous-entités (une
        copie ne doit partager aucun uid avec l'original)."""
        for entity in self.all_entities():
            entity.uid = uuid.uuid4().hex

    def move_by(self, dx: float, dy: float) -> None:
        """Déplace l'entité et ses sous-entités (positions dans le monde)."""
        for entity in self.all_entities():
            entity.x += dx
            entity.y += dy


# ══════════════════════════════════════════════════════════════════════════════
#  SceneDocument
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class SceneDocument:
    """
    Document de scène complet.

    `name`       : nom de la scène (= nom du fichier sans extension)
    `width`      : largeur logique de la scène (px)
    `height`     : hauteur logique de la scène (px)
    `bg_color`   : couleur de fond (#rrggbb)
    `entities`   : liste des entités racines
    `_history`   : historique undo/redo (snapshots des entités)
    """
    name:     str             = "main"
    width:    int             = 1280
    height:   int             = 720
    bg_color: str             = "#1a1a2e"
    entities: list[EntityData] = field(default_factory=list)

    _history: SnapshotUndo = field(init=False, repr=False, compare=False)
    _saved: dict = field(init=False, repr=False, compare=False)   # état du dernier enregistrement
    _undo_group: Any = field(init=False, repr=False, compare=False, default=None)

    MAX_UNDO = 64

    def __post_init__(self) -> None:
        self._history = SnapshotUndo(
            capture=lambda: [e.to_dict() for e in self.entities],
            restore=self._restore_entities,
            limit=self.MAX_UNDO,
        )
        self.mark_saved()

    # ------------------------------------------------------------------
    # Modifications non enregistrées
    # ------------------------------------------------------------------

    def mark_saved(self) -> None:
        """L'état courant devient la référence (fichier chargé ou enregistré)."""
        self._saved = self.to_dict()

    @property
    def modified(self) -> bool:
        """``True`` si la scène diffère de la référence. Comparaison du
        contenu : défaire jusqu'à l'état enregistré redonne ``False``."""
        return self.to_dict() != self._saved

    def _restore_entities(self, snapshot: list[dict]) -> None:
        self.entities = [EntityData.from_dict(d) for d in snapshot]

    # ------------------------------------------------------------------
    # Factories
    # ------------------------------------------------------------------

    @classmethod
    def blank(cls, name: str = "main",
              width: int = 1280, height: int = 720) -> "SceneDocument":
        """Scène vide (sans entité), marquée enregistrée."""
        return cls(name=name, width=width, height=height)

    @classmethod
    def from_template(cls, template: str,
                      name: str = "main",
                      width: int = 1280, height: int = 720) -> "SceneDocument":
        """Génère une scène pré-peuplée selon le template projet."""
        doc = cls.blank(name=name, width=width, height=height)
        cx, cy = width / 2, height / 2

        if template == "Platformer":
            # Sans zoom de caméra : les calques sont agrandis pour couvrir la vue.
            grow = max(1, math.ceil(height / _parallax.SKY_SIZE[1]))
            for name, asset, props, scale in _parallax.TEMPLATE_LAYERS:
                scale *= grow
                layer = EntityData.create(name, 0, 0)
                layer.add_component("Parallax")
                layer.get_component("Parallax").props.update(asset=asset, **props)
                layer.get_component("Transform").props.update(scale_x=scale, scale_y=scale)
                if name == "Hills":                    # posées en bas de la scène
                    layer.get_component("Transform").props["y"] = \
                        height - _parallax.HILLS_SIZE[1] * scale
                doc.entities.append(layer)

            from orvyx.core.platformer_template import make_player

            doc.entities.append(make_player(cx, cy))    # caméra en sous-entité

        elif template == "Top-down":
            from orvyx.core.topdown_template import make_player as topdown_player

            doc.entities.append(topdown_player(cx, cy))  # caméra en sous-entité

        elif template == "Shmup":
            from orvyx.core import shmup_template

            zoom = shmup_template.camera_zoom(height)
            view_w, view_h = width / zoom, height / zoom
            doc.entities.append(shmup_template.make_camera(view_w / 2, view_h / 2, zoom))
            doc.entities.append(shmup_template.make_player(view_w / 6, view_h / 2))

        elif template in ("Tower-defense", "Racing", "Strategy"):
            from orvyx.core import td_template

            zoom = td_template.camera_zoom(height)
            camera = EntityData.create("Camera", width / zoom / 2, height / zoom / 2)
            camera.add_component("Camera").props.update(is_main=True, zoom=zoom, smoothing=0.0)
            doc.entities.append(camera)

        elif template == "RPG":
            player = EntityData.create("Player", cx, cy)
            player.add_component("Sprite")
            player.add_component("RigidBody")
            rb = player.get_component("RigidBody")
            if rb:
                rb.props["is_static"] = False
            doc.entities.append(player)

            npc = EntityData.create("NPC_01", cx + 100, cy)
            npc.add_component("Sprite")
            doc.entities.append(npc)

            camera = EntityData.create("Camera", cx, cy)
            camera.add_component("Camera")
            comp_cam = camera.get_component("Camera")
            if comp_cam:
                comp_cam.props["is_main"] = True
            doc.entities.append(camera)

        doc.mark_saved()          # scène neuve : rien à enregistrer tant qu'on n'y touche pas
        return doc

    # ------------------------------------------------------------------
    # Accès entités
    # ------------------------------------------------------------------

    def find_entity(self, uid: str) -> EntityData | None:
        """L'entité ``uid``, à n'importe quel niveau de l'arbre (``None`` : absente)."""
        for e in self.entities:
            result = e.find_by_uid(uid)
            if result:
                return result
        return None

    def all_entities(self) -> list[EntityData]:
        """Toutes les entités, racines puis descendants (parcours en profondeur)."""
        result: list[EntityData] = []
        for e in self.entities:
            result.extend(e.all_entities())
        return result

    def add_entity(self, entity: EntityData,
                   parent_uid: str | None = None, *, label: str = "Add entity") -> None:
        """Ajoute ``entity`` à la racine ou sous ``parent_uid`` (point d'annulation
        ``label``).

        Un parent introuvable place l'entité à la racine.
        """
        self.push_undo(label)
        if parent_uid:
            parent = self.find_entity(parent_uid)
            if parent:
                parent.children.append(entity)
                return
        self.entities.append(entity)

    def remove_entity(self, uid: str, *, undo: bool = True, label: str = "Delete entity",
                      group: Any = None) -> bool:
        """Supprime l'entité ``uid`` et ses enfants (point d'annulation, sauf
        avec ``undo=False`` : le moteur, en jeu).

        Returns:
            ``False`` si l'entité n'existe pas.
        """
        if undo:
            self.push_undo(label, group)
        # Racines
        for i, e in enumerate(self.entities):
            if e.uid == uid:
                self.entities.pop(i)
                return True
        # Descendants
        for root in self.entities:
            if self._remove_from_children(root, uid):
                return True
        return False

    @staticmethod
    def _remove_from_children(parent: EntityData, uid: str) -> bool:
        for i, child in enumerate(parent.children):
            if child.uid == uid:
                parent.children.pop(i)
                return True
            if SceneDocument._remove_from_children(child, uid):
                return True
        return False

    def duplicate_entity(self, uid: str, *, label: str = "Duplicate entity",
                         group: Any = None) -> EntityData | None:
        """Duplique l'entité ``uid`` (enfants compris), juste après elle sous le même parent.

        Returns:
            Le double, ou ``None`` si l'entité n'existe pas.
        """
        original = self.find_entity(uid)
        if not original:
            return None
        self.push_undo(label, group)
        clone = original.clone()
        # Juste après l'original, sous le même parent
        siblings = self.siblings_of(uid)
        siblings.insert(siblings.index(original) + 1, clone)
        return clone

    def siblings_of(self, uid: str) -> list[EntityData]:
        """Liste qui contient l'entité ``uid`` : les racines ou les enfants de
        son parent (liste vide si l'entité n'existe pas)."""
        def search(entities: list[EntityData]) -> list[EntityData] | None:
            for e in entities:
                if e.uid == uid:
                    return entities
                found = search(e.children)
                if found is not None:
                    return found
            return None
        found = search(self.entities)
        return found if found is not None else []

    def reparent_entity(self, uid: str, parent_uid: str | None,
                        index: int | None = None, *, label: str = "Move in the hierarchy") -> bool:
        """Déplace l'entité sous ``parent_uid`` (``None`` : à la racine), à la
        position ``index`` parmi ses nouveaux frères (``None`` : en dernier).

        Refusé (``False``) si l'une des entités n'existe pas, si le nouveau
        parent est l'entité elle-même ou l'un de ses descendants, ou si rien ne
        change. La position monde (x, y) de l'entité est conservée.
        """
        entity = self.find_entity(uid)
        if entity is None:
            return False
        if parent_uid is None:
            target = self.entities
        else:
            parent = self.find_entity(parent_uid)
            if parent is None or entity.find_by_uid(parent_uid) is not None:
                return False                     # inconnu, ou boucle dans l'arbre
            target = parent.children
        source = self.siblings_of(uid)
        old_index = next(i for i, e in enumerate(source) if e is entity)
        size = len(target) - (1 if source is target else 0)
        new_index = size if index is None else max(0, min(index, size))
        if source is target and new_index == old_index:
            return False
        self.push_undo(label)
        source.pop(old_index)
        target.insert(new_index, entity)
        return True

    # ------------------------------------------------------------------
    # Undo / Redo
    # ------------------------------------------------------------------

    def push_undo(self, label: str = "", group: Any = None) -> None:
        """Point d'annulation, à poser AVANT toute modification des entités.

        Args:
            label: ce que fait la modification (« Déplacer l'état Ronde ») :
                voir :attr:`undo_text`.
            group: clé d'une modification continue (un glisser, une frappe
                dans un champ) : tant que les points demandés portent la même
                clé, sans autre point entre eux, ils n'en font qu'un. Un point
                sans clé (ou d'une autre clé) ferme le groupe en cours.
        """
        if group is not None and group == self._undo_group:
            return
        self._history.checkpoint(label)
        self._undo_group = group

    def end_undo_group(self) -> None:
        """La prochaine modification aura son propre point d'annulation, même
        si elle porte la même clé que la précédente (fin d'un glisser…)."""
        self._undo_group = None

    def undo(self) -> bool:
        """Annule la dernière modification ; ``False`` s'il n'y en a pas."""
        self._undo_group = None
        return self._history.undo()

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée ; ``False`` s'il n'y en a pas."""
        self._undo_group = None
        return self._history.redo()

    @property
    def undo_text(self) -> str:
        """Libellé de la modification qu'annulerait :meth:`undo` (vide : aucune
        ou sans libellé)."""
        return self._history.undo_text

    @property
    def redo_text(self) -> str:
        """Libellé de la modification que rétablirait :meth:`redo`."""
        return self._history.redo_text

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._history.can_redo

    # ------------------------------------------------------------------
    # Sérialisation JSON  (.scene)
    # ------------------------------------------------------------------

    def to_dict(self) -> dict:
        """Scène en dictionnaire JSON (format ``.scene``)."""
        return {
            "name":     self.name,
            "width":    self.width,
            "height":   self.height,
            "bg_color": self.bg_color,
            "entities": [e.to_dict() for e in self.entities],
        }

    @classmethod
    def from_dict(cls, d: dict) -> "SceneDocument":
        """Scène lue depuis :meth:`to_dict`, marquée enregistrée."""
        doc = cls(
            name     = d.get("name", "main"),
            width    = d.get("width", 1280),
            height   = d.get("height", 720),
            bg_color = d.get("bg_color", "#1a1a2e"),
        )
        doc.entities = [EntityData.from_dict(e) for e in d.get("entities", [])]
        doc.mark_saved()
        return doc

    def save(self, path: str | Path) -> None:
        """Écrit la scène (JSON, écriture atomique) ; elle devient la référence de :attr:`modified`.

        Raises:
            OSError: écriture impossible.
        """
        data = self.to_dict()
        atomic_write_json(path, data)
        self._saved = data

    @classmethod
    def load(cls, path: str | Path) -> "SceneDocument":
        """Lit une scène ``.scene``.

        Raises:
            OSError: fichier illisible.
            ValueError: JSON invalide.
        """
        path = Path(path)
        with path.open("r", encoding="utf-8") as f:
            return cls.from_dict(json.load(f))