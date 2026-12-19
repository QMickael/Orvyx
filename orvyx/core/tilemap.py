"""
orvyx/core/tilemap.py
═════════════════════
Modèle de données tilemap partagé entre OrvyxEd et l'engine Orvyx.

Deux formats de sérialisation :
  • Tiled JSON (1.10)  — interop avec l'éditeur Tiled
  • Orvyx JSON         — format natif, métadonnées Orvyx supplémentaires

Classes publiques :
  TilemapDocument  — carte complète (multi-layers, undo/redo)
  TileLayer        — couche de tuiles (grille 2-D d'entiers, 0 = vide)
  ObjectLayer      — couche d'objets libres (rects, points, polygones)
  ImageLayer       — couche image de fond
  TilesetRef       — référence à un tileset (embedded)
  TilemapObject    — objet dans une ObjectLayer
  TileFlip         — retournement d'une tuile (bits hauts du GID, comme Tiled)
  (UndoStack / UndoCommand : voir orvyx.core.undo)
"""
from __future__ import annotations

import copy
import json
import math
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from orvyx.core.autotile import WangSet, terrain_changes
from orvyx.core.fileio import atomic_write_json
from orvyx.core.undo import UndoCommand, UndoStack  # noqa: F401  (réexportés)

# Version du format natif Orvyx — à incrémenter si le schéma change
ORVYX_FORMAT_VERSION = "1.0"


# ══════════════════════════════════════════════════════════════════════════════
#  RETOURNEMENT DES TUILES (bits hauts du GID, format Tiled)
# ══════════════════════════════════════════════════════════════════════════════

FLIP_HORIZONTAL = 0x80000000
FLIP_VERTICAL = 0x40000000
FLIP_DIAGONAL = 0x20000000
ROTATE_HEX_120 = 0x10000000           # cartes hexagonales : lu, ignoré
#: Bits du numéro de tuile, sans les retournements.
GID_MASK = 0x0FFFFFFF


@dataclass(frozen=True)
class TileFlip:
    """Retournement d'une tuile posée, lu dans les bits hauts de son GID.

    Tiled applique d'abord la diagonale (échange des axes x et y), puis les
    miroirs horizontal et vertical. Tiled tourne une tuile ainsi : de 90° dans
    le sens horaire = diagonale + horizontal ; de 180° = horizontal + vertical.
    """

    horizontal: bool = False
    vertical: bool = False
    diagonal: bool = False

    @property
    def any(self) -> bool:
        """La tuile est-elle retournée ?"""
        return self.horizontal or self.vertical or self.diagonal

    def as_rotation(self) -> tuple[float, bool, bool]:
        """Le même retournement en ``(angle, miroir_x, miroir_y)`` : l'image est
        d'abord retournée par les miroirs, puis tournée de ``angle`` degrés dans
        le sens horaire (à l'écran, y vers le bas) autour de son centre."""
        if not self.diagonal:
            return 0.0, self.horizontal, self.vertical
        # diagonale = miroir vertical puis quart de tour horaire ; un miroir
        # placé avant une rotation en inverse le sens.
        angle = 90.0 if self.horizontal == self.vertical else -90.0
        return angle, self.horizontal, not self.vertical


def split_gid(raw: int) -> tuple[int, TileFlip]:
    """Sépare un GID de carte en numéro de tuile et retournement."""
    raw = int(raw)
    return raw & GID_MASK, TileFlip(bool(raw & FLIP_HORIZONTAL), bool(raw & FLIP_VERTICAL),
                                    bool(raw & FLIP_DIAGONAL))


# ══════════════════════════════════════════════════════════════════════════════
#  OBJETS (ObjectLayer)
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class TilemapObject:
    """Objet d'un calque d'objets (zone, point, polygone, ellipse, tuile), au format Tiled.

    Un **objet tuile** (``gid`` non nul, avec les bits de retournement de
    Tiled) affiche l'image d'une tuile ; ``width`` et ``height`` sont la
    taille de cette image. Voir :mod:`orvyx.core.tile_objects`.
    """
    id: int
    name: str = ""
    type: str = ""          # "rect" | "point" | "polygon" | "ellipse"
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    rotation: float = 0.0
    visible: bool = True
    polygon: list[dict] = field(default_factory=list)   # [{x, y}, ...]
    properties: dict = field(default_factory=dict)
    gid: int = 0            # objet tuile : GID (bits de retournement compris), 0 sinon

    # ── géométrie (repère de la carte, en pixels) ────────────────────────

    #: Nombre de côtés du polygone qui approche une ellipse.
    ELLIPSE_SEGMENTS = 16

    @property
    def shape(self) -> str:
        """Forme : ``"rect"``, ``"ellipse"``, ``"point"``, ``"polygon"`` ou
        ``"tile"`` (objet tuile)."""
        if self.gid:
            return "tile"
        kind = (self.type or "rect").lower()
        if kind == "polygon" and self.polygon:
            return "polygon"
        return kind if kind in ("ellipse", "point") else "rect"

    def local_to_map(self, lx: float, ly: float) -> tuple[float, float]:
        """Point du repère de l'objet (origine en ``(x, y)``, non tourné) →
        point de la carte. Comme Tiled, l'objet tourne autour de ``(x, y)``."""
        if self.rotation:
            a = math.radians(float(self.rotation))
            lx, ly = lx * math.cos(a) - ly * math.sin(a), lx * math.sin(a) + ly * math.cos(a)
        return float(self.x) + lx, float(self.y) + ly

    def map_to_local(self, mx: float, my: float) -> tuple[float, float]:
        """Point de la carte → repère de l'objet (inverse de :meth:`local_to_map`)."""
        lx, ly = mx - float(self.x), my - float(self.y)
        if self.rotation:
            a = -math.radians(float(self.rotation))
            lx, ly = lx * math.cos(a) - ly * math.sin(a), lx * math.sin(a) + ly * math.cos(a)
        return lx, ly

    def local_outline(self) -> list[tuple[float, float]]:
        """Contour dans le repère de l'objet (vide pour un point et un objet
        tuile, dont l'emprise dépend de la carte : voir
        :func:`orvyx.core.tile_objects.footprint`)."""
        w, h = float(self.width), float(self.height)
        shape = self.shape
        if shape == "polygon":
            return [(float(p.get("x", 0.0)), float(p.get("y", 0.0))) for p in self.polygon]
        if shape == "ellipse":
            n = self.ELLIPSE_SEGMENTS
            return [(w / 2 + w / 2 * math.cos(2 * math.pi * i / n),
                     h / 2 + h / 2 * math.sin(2 * math.pi * i / n)) for i in range(n)]
        if shape == "rect":
            return [(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]
        return []

    def outline(self) -> list[tuple[float, float]] | None:
        """Contour dans le repère de la carte (rotation comprise) ; ``None`` pour
        un point ou un objet sans surface."""
        local = self.local_outline()
        if len(local) < 3:
            return None
        if self.shape != "polygon" and (self.width <= 0 or self.height <= 0):
            return None
        return [self.local_to_map(x, y) for x, y in local]

    def contains(self, mx: float, my: float, tolerance: float = 0.0) -> bool:
        """Le point ``(mx, my)`` de la carte touche-t-il l'objet ? ``tolerance`` :
        distance acceptée (en pixels de la carte) autour d'un point ou d'un bord."""
        lx, ly = self.map_to_local(mx, my)
        shape = self.shape
        if shape == "point":
            return math.hypot(lx, ly) <= max(tolerance, 1.0)
        if shape == "polygon":
            pts = self.local_outline()
            if _point_in_polygon(lx, ly, pts):
                return True
            return any(_segment_distance(lx, ly, a, b) <= tolerance
                       for a, b in zip(pts, pts[1:] + pts[:1]))
        w, h = float(self.width), float(self.height)
        if shape == "tile":                  # image posée au-dessus de (x, y), comme dans Tiled
            return -tolerance <= lx <= w + tolerance and -h - tolerance <= ly <= tolerance
        if shape == "ellipse" and w > 0 and h > 0:
            rx, ry = w / 2 + tolerance, h / 2 + tolerance
            return ((lx - w / 2) / rx) ** 2 + ((ly - h / 2) / ry) ** 2 <= 1.0
        return -tolerance <= lx <= w + tolerance and -tolerance <= ly <= h + tolerance

    def copy(self) -> "TilemapObject":
        """Copie indépendante (polygone et propriétés compris)."""
        return copy.deepcopy(self)

    def to_tiled(self) -> dict:
        """Objet au format JSON de Tiled."""
        d: dict[str, Any] = {
            "id":       self.id,
            "name":     self.name,
            "type":     self.type,
            "x":        self.x,
            "y":        self.y,
            "width":    self.width,
            "height":   self.height,
            "rotation": self.rotation,
            "visible":  self.visible,
        }
        if self.polygon:
            d["polygon"] = self.polygon
        if self.properties:
            d["properties"] = self.properties
        if self.gid:
            d["gid"] = self.gid
        return d

    def to_orvyx(self) -> dict:
        """Format natif — identique à Tiled pour les objets."""
        return self.to_tiled()

    @staticmethod
    def from_tiled(d: dict) -> "TilemapObject":
        """Objet lu depuis le JSON de Tiled."""
        return TilemapObject(
            id         = d.get("id", 0),
            name       = d.get("name", ""),
            type       = d.get("type", "rect"),
            x          = d.get("x", 0.0),
            y          = d.get("y", 0.0),
            width      = d.get("width", 0.0),
            height     = d.get("height", 0.0),
            rotation   = d.get("rotation", 0.0),
            visible    = d.get("visible", True),
            polygon    = d.get("polygon", []),
            properties = d.get("properties", {}),
            gid        = int(d.get("gid", 0) or 0),
        )

    @staticmethod
    def from_orvyx(d: dict) -> "TilemapObject":
        """Objet lu depuis le format Orvyx (identique à Tiled)."""
        return TilemapObject.from_tiled(d)


def _point_in_polygon(x: float, y: float, pts: list[tuple[float, float]]) -> bool:
    inside = False
    n = len(pts)
    for i in range(n):
        (x0, y0), (x1, y1) = pts[i], pts[(i + 1) % n]
        if (y0 > y) != (y1 > y) and x < (x1 - x0) * (y - y0) / (y1 - y0) + x0:
            inside = not inside
    return inside


def _segment_distance(x: float, y: float, a: tuple[float, float],
                      b: tuple[float, float]) -> float:
    (ax, ay), (bx, by) = a, b
    dx, dy = bx - ax, by - ay
    length = dx * dx + dy * dy
    t = 0.0 if length == 0 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / length))
    return math.hypot(x - (ax + t * dx), y - (ay + t * dy))


def property_items(raw) -> list[tuple[str, Any]]:
    """Propriétés d'un objet ou d'un calque, dans l'ordre : ``[(nom, valeur)]``.

    Accepte les deux formes : dictionnaire (``{"cible": "..."}``) ou liste de
    Tiled (``[{"name": "cible", "type": "string", "value": "..."}]``).
    """
    if isinstance(raw, dict):
        return [(str(k), v) for k, v in raw.items()]
    if isinstance(raw, list):
        return [(str(p.get("name", "")), p.get("value")) for p in raw
                if isinstance(p, dict) and p.get("name")]
    return []


def properties_like(raw, items: list[tuple[str, Any]]):
    """Propriétés ``items`` dans la même forme que ``raw`` (liste de Tiled ou
    dictionnaire) ; un nom vide est ignoré, le dernier doublon l'emporte."""
    clean: dict[str, Any] = {}
    for name, value in items:
        name = str(name).strip()
        if name:
            clean[name] = value
    if isinstance(raw, list):
        types = {p.get("name"): p.get("type", "string") for p in raw if isinstance(p, dict)}
        return [{"name": k, "type": types.get(k, _tiled_type(v)), "value": v}
                for k, v in clean.items()]
    return clean


def _tiled_type(value: Any) -> str:
    if isinstance(value, bool):
        return "bool"
    if isinstance(value, int):
        return "int"
    if isinstance(value, float):
        return "float"
    return "string"


# ══════════════════════════════════════════════════════════════════════════════
#  COUCHES
# ══════════════════════════════════════════════════════════════════════════════

class TileLayer:
    """Couche de tuiles — grille width×height d'entiers (GID, 0 = vide)."""

    def __init__(self, name: str, width: int, height: int,
                 id: int = 0, opacity: float = 1.0, visible: bool = True):
        self.id       = id
        self.name     = name
        self.width    = width
        self.height   = height
        self.opacity  = opacity
        self.visible  = visible
        self.locked   = False
        self.offset_x = 0
        self.offset_y = 0
        self.properties: dict = {}
        self.data: list[int] = [0] * (width * height)

    # ── accès grille ──────────────────────────────────────────────────────

    def get(self, x: int, y: int) -> int:
        """GID de la tuile (x, y) ; 0 : vide ou hors du calque."""
        if 0 <= x < self.width and 0 <= y < self.height:
            return self.data[y * self.width + x]
        return 0

    def set(self, x: int, y: int, gid: int) -> None:
        """Pose le GID ``gid`` en (x, y) ; hors du calque : ignoré."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.data[y * self.width + x] = gid

    def resize(self, new_w: int, new_h: int) -> None:
        """Change la taille du calque ; les tuiles hors de la nouvelle taille sont perdues."""
        new_data = [0] * (new_w * new_h)
        for y in range(min(self.height, new_h)):
            for x in range(min(self.width, new_w)):
                new_data[y * new_w + x] = self.data[y * self.width + x]
        self.data   = new_data
        self.width  = new_w
        self.height = new_h

    # ── sérialisation Tiled ───────────────────────────────────────────────

    def to_tiled(self) -> dict:
        """Calque au format JSON de Tiled."""
        return {
            "id":         self.id,
            "type":       "tilelayer",
            "name":       self.name,
            "width":      self.width,
            "height":     self.height,
            "x":          self.offset_x,
            "y":          self.offset_y,
            "opacity":    self.opacity,
            "visible":    self.visible,
            "data":       list(self.data),
            "properties": self.properties,
        }

    @staticmethod
    def from_tiled(d: dict) -> "TileLayer":
        """Calque lu depuis le JSON de Tiled."""
        w   = d.get("width", 1)
        h   = d.get("height", 1)
        lay = TileLayer(
            name    = d.get("name", "Layer"),
            width   = w,
            height  = h,
            id      = d.get("id", 0),
            opacity = d.get("opacity", 1.0),
            visible = d.get("visible", True),
        )
        lay.offset_x   = d.get("x", 0)
        lay.offset_y   = d.get("y", 0)
        lay.properties = d.get("properties", {})
        raw = d.get("data", [])
        if isinstance(raw, list):
            lay.data = [int(v) for v in raw[:w * h]]
            lay.data += [0] * (w * h - len(lay.data))
        return lay

    # ── sérialisation Orvyx ───────────────────────────────────────────────

    def to_orvyx(self) -> dict:
        """Format natif Orvyx — étend Tiled avec locked et offset."""
        d = self.to_tiled()
        d["locked"] = self.locked
        return d

    @staticmethod
    def from_orvyx(d: dict) -> "TileLayer":
        """Calque lu depuis le format Orvyx (Tiled + verrou)."""
        lay = TileLayer.from_tiled(d)
        lay.locked = d.get("locked", False)
        return lay

    def clone(self) -> "TileLayer":
        """Copie indépendante du calque."""
        c = TileLayer(self.name, self.width, self.height,
                      self.id, self.opacity, self.visible)
        c.locked     = self.locked
        c.offset_x   = self.offset_x
        c.offset_y   = self.offset_y
        c.properties = copy.deepcopy(self.properties)
        c.data       = list(self.data)
        return c


class ObjectLayer:
    """Couche d'objets (rects, points, polygones…)."""

    def __init__(self, name: str, id: int = 0,
                 opacity: float = 1.0, visible: bool = True):
        self.id         = id
        self.name       = name
        self.opacity    = opacity
        self.visible    = visible
        self.locked     = False
        self.color      = "#a0a0ff"
        self.properties: dict = {}
        self.objects: list[TilemapObject] = []
        self._next_obj_id = 1

    def add_object(self, obj: TilemapObject) -> TilemapObject:
        """Ajoute ``obj`` (identifiant attribué s'il vaut 0).

        Returns:
            L'objet ajouté.
        """
        if obj.id == 0:
            obj.id = self._next_obj_id
            self._next_obj_id += 1
        self.objects.append(obj)
        return obj

    def remove_object(self, obj_id: int) -> None:
        """Retire l'objet d'identifiant ``obj_id`` (absent : rien)."""
        self.objects = [o for o in self.objects if o.id != obj_id]

    def to_tiled(self) -> dict:
        """Calque au format JSON de Tiled."""
        return {
            "id":         self.id,
            "type":       "objectgroup",
            "name":       self.name,
            "opacity":    self.opacity,
            "visible":    self.visible,
            "color":      self.color,
            "objects":    [o.to_tiled() for o in self.objects],
            "properties": self.properties,
        }

    @staticmethod
    def from_tiled(d: dict) -> "ObjectLayer":
        """Calque lu depuis le JSON de Tiled."""
        lay = ObjectLayer(
            name    = d.get("name", "Objects"),
            id      = d.get("id", 0),
            opacity = d.get("opacity", 1.0),
            visible = d.get("visible", True),
        )
        lay.color      = d.get("color", "#a0a0ff")
        lay.properties = d.get("properties", {})
        for od in d.get("objects", []):
            obj = TilemapObject.from_tiled(od)
            lay.objects.append(obj)
            lay._next_obj_id = max(lay._next_obj_id, obj.id + 1)
        return lay

    def to_orvyx(self) -> dict:
        """Calque au format Orvyx (Tiled + verrou)."""
        d = self.to_tiled()
        d["locked"] = self.locked
        d["objects"] = [o.to_orvyx() for o in self.objects]
        return d

    @staticmethod
    def from_orvyx(d: dict) -> "ObjectLayer":
        """Calque lu depuis :meth:`to_orvyx`."""
        lay = ObjectLayer.from_tiled(d)
        lay.locked = d.get("locked", False)
        return lay

    def clone(self) -> "ObjectLayer":
        """Copie indépendante du calque (objets compris)."""
        c = ObjectLayer(self.name, self.id, self.opacity, self.visible)
        c.locked     = self.locked
        c.color      = self.color
        c.properties = copy.deepcopy(self.properties)
        c.objects    = [copy.deepcopy(o) for o in self.objects]
        return c


class ImageLayer:
    """Couche image de fond (image pleine, non tuilée)."""

    def __init__(self, name: str, image: str = "", id: int = 0,
                 opacity: float = 1.0, visible: bool = True):
        self.id         = id
        self.name       = name
        self.image      = image
        self.opacity    = opacity
        self.visible    = visible
        self.locked     = False
        self.offset_x   = 0
        self.offset_y   = 0
        self.properties: dict = {}

    def to_tiled(self) -> dict:
        """Calque au format JSON de Tiled."""
        return {
            "id":         self.id,
            "type":       "imagelayer",
            "name":       self.name,
            "image":      self.image,
            "x":          self.offset_x,
            "y":          self.offset_y,
            "opacity":    self.opacity,
            "visible":    self.visible,
            "properties": self.properties,
        }

    @staticmethod
    def from_tiled(d: dict) -> "ImageLayer":
        """Calque lu depuis le JSON de Tiled."""
        lay = ImageLayer(
            name    = d.get("name", "Image"),
            image   = d.get("image", ""),
            id      = d.get("id", 0),
            opacity = d.get("opacity", 1.0),
            visible = d.get("visible", True),
        )
        lay.offset_x   = d.get("x", 0)
        lay.offset_y   = d.get("y", 0)
        lay.properties = d.get("properties", {})
        return lay

    def to_orvyx(self) -> dict:
        """Calque au format Orvyx (Tiled + verrou)."""
        d = self.to_tiled()
        d["locked"] = self.locked
        return d

    @staticmethod
    def from_orvyx(d: dict) -> "ImageLayer":
        """Calque lu depuis :meth:`to_orvyx`."""
        lay = ImageLayer.from_tiled(d)
        lay.locked = d.get("locked", False)
        return lay

    def clone(self) -> "ImageLayer":
        """Copie indépendante du calque."""
        c = ImageLayer(self.name, self.image, self.id, self.opacity, self.visible)
        c.locked     = self.locked
        c.offset_x   = self.offset_x
        c.offset_y   = self.offset_y
        c.properties = copy.deepcopy(self.properties)
        return c


# Type union
AnyLayer = TileLayer | ObjectLayer | ImageLayer


# ══════════════════════════════════════════════════════════════════════════════
#  TILESET
# ══════════════════════════════════════════════════════════════════════════════

#: Clés d'un jeu de tuiles lues par :class:`TilesetRef` (les autres vont dans ``extra``).
_TILESET_KEYS = {"firstgid", "name", "image", "tilewidth", "tileheight", "spacing", "margin",
                 "imagewidth", "imageheight", "tilecount", "columns", "properties", "wangsets"}


@dataclass
class TilesetRef:
    """Référence à un tileset (embedded ou externe)."""
    first_gid:    int
    name:         str
    image:        str           # chemin relatif vers l'image PNG
    tile_width:   int = 16
    tile_height:  int = 16
    spacing:      int = 0
    margin:       int = 0
    image_width:  int = 0
    image_height: int = 0
    properties:   dict = field(default_factory=dict)
    #: Ensembles de terrains (tuiles automatiques), format de Tiled.
    wangsets:     list[WangSet] = field(default_factory=list)
    #: Clés de Tiled que l'éditeur ne lit pas (``tiles``, ``transformations``…) :
    #: réécrites telles quelles, pour ne rien perdre à l'aller-retour.
    extra:        dict = field(default_factory=dict)

    @property
    def columns(self) -> int:
        """Nombre de colonnes de tuiles dans l'image (marges et espacement déduits)."""
        if self.image_width == 0 or self.tile_width == 0:
            return 1
        return (self.image_width - self.margin * 2 + self.spacing) // (self.tile_width + self.spacing)

    @property
    def tile_count(self) -> int:
        """Nombre de tuiles dans l'image (0 : image non chargée)."""
        if self.image_height == 0 or self.tile_height == 0:
            return 0
        rows = (self.image_height - self.margin * 2 + self.spacing) // (self.tile_height + self.spacing)
        return self.columns * rows

    def gid_to_local(self, gid: int) -> int:
        """Numéro de la tuile dans ce jeu à partir de son GID (retournement ignoré)."""
        return (gid & GID_MASK) - self.first_gid

    def local_to_cell(self, local: int) -> tuple[int, int]:
        """Colonne et ligne d'une tuile (numéro local) dans l'image."""
        cols = self.columns
        if cols == 0:
            return 0, 0
        return local % cols, local // cols

    def tile_rect(self, local: int) -> tuple[int, int, int, int]:
        """Retourne (x, y, w, h) en pixels dans l'image du tileset."""
        col, row = self.local_to_cell(local)
        x = self.margin + col * (self.tile_width  + self.spacing)
        y = self.margin + row * (self.tile_height + self.spacing)
        return x, y, self.tile_width, self.tile_height

    def to_tiled(self) -> dict:
        """Jeu de tuiles au format JSON de Tiled."""
        data = {
            **self.extra,
            "firstgid":    self.first_gid,
            "name":        self.name,
            "image":       self.image,
            "tilewidth":   self.tile_width,
            "tileheight":  self.tile_height,
            "spacing":     self.spacing,
            "margin":      self.margin,
            "imagewidth":  self.image_width,
            "imageheight": self.image_height,
            "tilecount":   self.tile_count,
            "columns":     self.columns,
            "properties":  self.properties,
        }
        if self.wangsets:
            data["wangsets"] = [w.to_tiled() for w in self.wangsets]
        return data

    def to_orvyx(self) -> dict:
        """Format natif — identique à Tiled pour les tilesets."""
        return self.to_tiled()

    @staticmethod
    def from_tiled(d: dict) -> "TilesetRef":
        """Jeu de tuiles lu depuis le JSON de Tiled."""
        return TilesetRef(
            first_gid    = d.get("firstgid", 1),
            name         = d.get("name", ""),
            image        = d.get("image", ""),
            tile_width   = d.get("tilewidth", 16),
            tile_height  = d.get("tileheight", 16),
            spacing      = d.get("spacing", 0),
            margin       = d.get("margin", 0),
            image_width  = d.get("imagewidth", 0),
            image_height = d.get("imageheight", 0),
            properties   = d.get("properties", {}),
            wangsets     = [WangSet.from_tiled(w) for w in d.get("wangsets") or []
                            if isinstance(w, dict)],
            extra        = {k: v for k, v in d.items() if k not in _TILESET_KEYS},
        )

    @staticmethod
    def from_orvyx(d: dict) -> "TilesetRef":
        """Jeu de tuiles lu depuis le format Orvyx (identique à Tiled)."""
        return TilesetRef.from_tiled(d)


# ══════════════════════════════════════════════════════════════════════════════
#  UNDO STACK
# ══════════════════════════════════════════════════════════════════════════════

# UndoStack et UndoCommand sont définis dans orvyx.core.undo (importés plus haut).


# ══════════════════════════════════════════════════════════════════════════════
#  DOCUMENT PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class TilemapDocument:
    """
    Carte complète — modèle de données partagé editor/engine.

    Responsabilités :
      • Stocker layers (tile / object / image) et tilesets
      • Fournir les opérations de peinture (paint_tile, flood_fill, erase_rect…)
      • Gérer l'undo/redo via UndoStack
      • Sérialiser / désérialiser :
          - JSON Tiled (format 1.10)   → save() / load()
          - JSON Orvyx (format natif)  → save_orvyx() / load_orvyx()
    """

    TILED_VERSION = "1.10.2"

    def __init__(self, width: int = 20, height: int = 15,
                 tile_width: int = 16, tile_height: int = 16):
        self.width        = width
        self.height       = height
        self.tile_width   = tile_width
        self.tile_height  = tile_height
        self.orientation  = "orthogonal"
        #: Cartes décalées (``staggered``) : axe et rangées décalés (voir orvyx.core.staggered).
        self.stagger_axis  = "y"
        self.stagger_index = "odd"
        self.render_order = "right-down"
        self.infinite     = False
        self.background_color = ""
        self.properties: dict = {}

        self.layers:   list[AnyLayer]   = []
        self.tilesets: list[TilesetRef] = []

        self._undo     = UndoStack()
        self._modified = False
        self._path:    Path | None = None
        self._next_layer_id = 1

        # Couche par défaut
        self._add_layer_direct(TileLayer("Layer 1", width, height,
                                         id=self._alloc_layer_id()))

    # ── gestion interne ───────────────────────────────────────────────────

    def _alloc_layer_id(self) -> int:
        i = self._next_layer_id
        self._next_layer_id += 1
        return i

    def _add_layer_direct(self, layer: AnyLayer) -> None:
        self.layers.append(layer)

    def _mark_modified(self) -> None:
        self._modified = True

    # ── layers (API publique) ─────────────────────────────────────────────

    def add_tile_layer(self, name: str = "", index: int | None = None) -> TileLayer:
        """Ajoute un calque de tuiles (« Layer N » par défaut).

        Args:
            name: nom du calque.
            index: position (``None`` : au-dessus des autres).

        Returns:
            Le calque créé.
        """
        if not name:
            n = sum(1 for layer in self.layers if isinstance(layer, TileLayer)) + 1
            name = f"Layer {n}"
        layer = TileLayer(name, self.width, self.height, id=self._alloc_layer_id())
        self._insert_layer(layer, index)
        self._mark_modified()
        return layer

    def add_object_layer(self, name: str = "", index: int | None = None) -> ObjectLayer:
        """Ajoute un calque d'objets (« Objects N » par défaut).

        Args:
            name: nom du calque.
            index: position (``None`` : au-dessus des autres).

        Returns:
            Le calque créé.
        """
        if not name:
            n = sum(1 for layer in self.layers if isinstance(layer, ObjectLayer)) + 1
            name = f"Objects {n}"
        layer = ObjectLayer(name, id=self._alloc_layer_id())
        self._insert_layer(layer, index)
        self._mark_modified()
        return layer

    def add_image_layer(self, name: str = "", image: str = "",
                        index: int | None = None) -> ImageLayer:
        """Ajoute un calque d'image (« Image N » par défaut).

        Args:
            name: nom du calque.
            image: chemin de l'image.
            index: position (``None`` : au-dessus des autres).

        Returns:
            Le calque créé.
        """
        if not name:
            n = sum(1 for layer in self.layers if isinstance(layer, ImageLayer)) + 1
            name = f"Image {n}"
        layer = ImageLayer(name, image, id=self._alloc_layer_id())
        self._insert_layer(layer, index)
        self._mark_modified()
        return layer

    def _insert_layer(self, layer: AnyLayer, index: int | None) -> None:
        if index is None:
            self.layers.append(layer)
        else:
            self.layers.insert(index, layer)

    def remove_layer(self, index: int) -> None:
        """Supprime le calque ``index`` (hors limites : rien)."""
        if 0 <= index < len(self.layers):
            self.layers.pop(index)
            self._mark_modified()

    def move_layer(self, from_idx: int, to_idx: int) -> None:
        """Déplace le calque ``from_idx`` à la position ``to_idx``."""
        if from_idx == to_idx:
            return
        layer = self.layers.pop(from_idx)
        self.layers.insert(to_idx, layer)
        self._mark_modified()

    def layer_at(self, index: int) -> AnyLayer | None:
        """Le calque ``index`` (``None`` : hors limites)."""
        if 0 <= index < len(self.layers):
            return self.layers[index]
        return None

    # ── tilesets ──────────────────────────────────────────────────────────

    def add_tileset(self, ts: TilesetRef) -> None:
        """Ajoute un jeu de tuiles ; son premier GID suit ceux des jeux existants."""
        if not self.tilesets:
            ts.first_gid = 1
        else:
            last = self.tilesets[-1]
            ts.first_gid = last.first_gid + last.tile_count
        self.tilesets.append(ts)
        self._mark_modified()

    def tileset_for_gid(self, gid: int) -> TilesetRef | None:
        """Jeu de tuiles auquel appartient le GID ``gid`` (``None`` : aucun) ;
        les bits de retournement sont ignorés."""
        gid &= GID_MASK
        if not gid:
            return None
        result = None
        for ts in self.tilesets:
            if ts.first_gid <= gid:
                result = ts
        return result

    # ── opérations de peinture (avec undo) ───────────────────────────────

    def paint_tile(self, layer_idx: int, x: int, y: int, gid: int) -> None:
        """Pose ``gid`` en (x, y) sur un calque de tuiles (annulable).

        Autre type de calque, ou tuile déjà identique : rien.
        """
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, TileLayer):
            return
        old_gid = layer.get(x, y)
        if old_gid == gid:
            return

        def _undo():
            layer.set(x, y, old_gid)
            self._mark_modified()
        def _redo():
            layer.set(x, y, gid)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Paint ({x},{y})", _undo, _redo))

    def paint_rect(self, layer_idx: int, x: int, y: int,
                   w: int, h: int, gid: int) -> None:
        """Remplit un rectangle de tuiles avec ``gid`` (une seule annulation)."""
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, TileLayer):
            return
        old_data = {(cx, cy): layer.get(cx, cy)
                    for cy in range(y, y + h)
                    for cx in range(x, x + w)}

        def _undo():
            for (cx, cy), og in old_data.items():
                layer.set(cx, cy, og)
            self._mark_modified()

        def _redo():
            for cy in range(y, y + h):
                for cx in range(x, x + w):
                    layer.set(cx, cy, gid)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Paint rect ({x},{y},{w},{h})", _undo, _redo))

    def paint_stamp(self, layer_idx: int, origin_x: int, origin_y: int,
                    stamp: list[list[int]]) -> None:
        """Pose un stamp (grille 2-D de GID) à l'origine donnée.

        Args:
            layer_idx: indice du calque (ignoré si ce n'est pas un calque de tuiles).
            origin_x: colonne de la case en haut à gauche du stamp.
            origin_y: ligne de la case en haut à gauche du stamp.
            stamp: grille indexée ``stamp[row][col]`` ; un GID 0 n'écrase pas
                la case.
        """
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, TileLayer):
            return

        old: dict[tuple[int, int], int] = {}
        new: dict[tuple[int, int], int] = {}
        for row, row_data in enumerate(stamp):
            for col, gid in enumerate(row_data):
                if gid == 0:
                    continue
                cx, cy = origin_x + col, origin_y + row
                old[(cx, cy)] = layer.get(cx, cy)
                new[(cx, cy)] = gid

        if not new:
            return

        def _undo():
            for (cx, cy), og in old.items():
                layer.set(cx, cy, og)
            self._mark_modified()

        def _redo():
            for (cx, cy), ng in new.items():
                layer.set(cx, cy, ng)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand("Stamp", _undo, _redo))

    def paint_terrain(self, layer_idx: int, cells, tileset: TilesetRef, wangset: WangSet,
                      color: int) -> dict[tuple[int, int], int]:
        """Peint le terrain ``color`` de ``wangset`` sur ``cells`` : chaque case
        et ses voisines prennent la tuile qui va (une seule annulation).

        Returns:
            Les GID posés, par case (vide : rien n'a changé).
        """
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, TileLayer):
            return {}

        def get_local(x: int, y: int) -> int | None:
            gid = layer.get(x, y) & GID_MASK
            if gid == 0 or self.tileset_for_gid(gid) is not tileset:
                return None
            return gid - tileset.first_gid
        changes = terrain_changes(get_local, layer.width, layer.height, wangset, cells, color)
        new = {cell: tileset.first_gid + local for cell, local in changes.items()}
        new = {cell: gid for cell, gid in new.items() if layer.get(*cell) != gid}
        if not new:
            return {}
        old = {cell: layer.get(*cell) for cell in new}

        def _undo():
            for (cx, cy), gid in old.items():
                layer.set(cx, cy, gid)
            self._mark_modified()

        def _redo():
            for (cx, cy), gid in new.items():
                layer.set(cx, cy, gid)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Terrain {wangset.name}", _undo, _redo))
        return new

    def add_wangset(self, tileset: TilesetRef, wangset: WangSet) -> None:
        """Ajoute un ensemble de terrains au jeu de tuiles (annulable)."""
        def _undo():
            tileset.wangsets.remove(wangset)
            self._mark_modified()

        def _redo():
            tileset.wangsets.append(wangset)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Add terrain set {wangset.name}", _undo, _redo))

    def set_wangtile(self, wangset: WangSet, local: int, wangid: tuple[int, ...] | None) -> None:
        """Donne l'identifiant ``wangid`` à la tuile ``local`` de l'ensemble
        (``None`` : la retire de l'ensemble) ; annulable."""
        old = wangset.tiles.get(local)
        new = tuple(wangid) if wangid is not None else None
        if old == new:
            return

        def put(value):
            if value is None:
                wangset.tiles.pop(local, None)
            else:
                wangset.tiles[local] = value
            self._mark_modified()

        put(new)
        self._undo.push(UndoCommand(f"Terrain tile {local}", lambda: put(old), lambda: put(new)))

    def set_tile_solidity(self, tileset: TilesetRef, local: int, value: float) -> None:
        """Rend la tuile ``local`` de ``tileset`` solide (``value`` : 1 = toute
        sa case, 0 = pas solide ; voir :mod:`orvyx.core.solid_tiles`) ; annulable."""
        from orvyx.core import solid_tiles
        old = solid_tiles.solidity(tileset, local)
        new = max(0.0, min(1.0, float(value)))
        if abs(old - new) < 1e-9:
            return

        def put(v):
            solid_tiles.set_solidity(tileset, local, v)
            self._mark_modified()

        put(new)
        self._undo.push(UndoCommand(f"Solid tile {local}", lambda: put(old), lambda: put(new)))

    def set_tile_surface(self, tileset: TilesetRef, local: int, value) -> None:
        """Donne la surface ``value`` (:class:`~orvyx.core.surfaces.Surface`,
        ``None`` : aucune) à la tuile ``local`` de ``tileset`` ; annulable."""
        from orvyx.core import surfaces
        old = surfaces.surface(tileset, local)
        if old == value:
            return

        def put(v):
            surfaces.set_surface(tileset, local, v)
            self._mark_modified()

        put(value)
        self._undo.push(UndoCommand(f"Surface tile {local}", lambda: put(old), lambda: put(value)))

    def set_tile_stairs(self, tileset: TilesetRef, local: int, stairs: bool) -> None:
        """Fait de la tuile ``local`` de ``tileset`` un escalier ou non (voir
        :mod:`orvyx.core.levels`) ; annulable."""
        from orvyx.core import levels
        old, new = levels.is_stairs(tileset, local), bool(stairs)
        if old == new:
            return

        def put(v):
            levels.set_stairs(tileset, local, v)
            self._mark_modified()

        put(new)
        self._undo.push(UndoCommand(f"Stairs tile {local}", lambda: put(old), lambda: put(new)))

    def set_tile_cliff(self, tileset: TilesetRef, local: int, height: int) -> None:
        """Règle la hauteur (pixels) du dessus de la tuile ``local`` de
        ``tileset`` : le mur se prolonge dessous (voir :mod:`orvyx.core.solid_tiles`) ;
        annulable."""
        from orvyx.core import solid_tiles
        old = solid_tiles.cliff_height(tileset, local)
        new = max(0, min(solid_tiles.MAX_CLIFF, int(height)))
        if old == new:
            return

        def put(v):
            solid_tiles.set_cliff_height(tileset, local, v)
            self._mark_modified()

        put(new)
        self._undo.push(UndoCommand(f"Cliff tile {local}", lambda: put(old), lambda: put(new)))

    def set_tile_water(self, tileset: TilesetRef, local: int, water: bool) -> None:
        """Fait de la tuile ``local`` de ``tileset`` de l'eau ou non : les
        bateaux y naviguent (voir :mod:`orvyx.core.solid_tiles`) ; annulable."""
        from orvyx.core import solid_tiles
        old, new = solid_tiles.is_water(tileset, local), bool(water)
        if old == new:
            return

        def put(v):
            solid_tiles.set_water(tileset, local, v)
            self._mark_modified()

        put(new)
        self._undo.push(UndoCommand(f"Water tile {local}", lambda: put(old), lambda: put(new)))

    def set_layer_level(self, layer, level: int) -> None:
        """Donne au calque de tuiles ``layer`` le niveau ``level`` (estrades,
        voir :mod:`orvyx.core.levels`) ; annulable."""
        from orvyx.core import levels
        old, new = copy.deepcopy(layer.properties), max(0, int(level))
        if levels.layer_level(layer) == new:
            return
        levels.set_layer_level(layer, new)
        after = copy.deepcopy(layer.properties)

        def put(props):
            layer.properties = copy.deepcopy(props)
            self._mark_modified()

        self._mark_modified()
        self._undo.push(UndoCommand(f"Layer level {new}", lambda: put(old), lambda: put(after)))

    def record_properties(self, before, label: str) -> None:
        """Les propriétés de la carte ont changé depuis ``before`` (un coup de
        pinceau de relief, voir :mod:`orvyx.core.relief`) : rend le changement
        annulable d'un bloc."""
        old, new = copy.deepcopy(before), copy.deepcopy(self.properties)
        if old == new:
            return

        def put(props):
            self.properties = copy.deepcopy(props)
            self._mark_modified()

        self._mark_modified()
        self._undo.push(UndoCommand(label, lambda: put(old), lambda: put(new)))

    def remove_wangset(self, tileset: TilesetRef, wangset: WangSet) -> None:
        """Retire un ensemble de terrains du jeu de tuiles (annulable)."""
        if wangset not in tileset.wangsets:
            return
        index = tileset.wangsets.index(wangset)

        def _undo():
            tileset.wangsets.insert(index, wangset)
            self._mark_modified()

        def _redo():
            tileset.wangsets.remove(wangset)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Remove terrain set {wangset.name}", _undo, _redo))

    def erase_tile(self, layer_idx: int, x: int, y: int) -> None:
        """Efface la tuile (x, y) (GID 0, annulable)."""
        self.paint_tile(layer_idx, x, y, 0)

    def erase_rect(self, layer_idx: int, x: int, y: int,
                   w: int, h: int) -> None:
        """Efface un rectangle de tuiles (une seule annulation)."""
        self.paint_rect(layer_idx, x, y, w, h, 0)

    def flood_fill(self, layer_idx: int, x: int, y: int, gid: int) -> None:
        """Remplissage par diffusion (4-connexe)."""
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, TileLayer):
            return
        target = layer.get(x, y)
        if target == gid:
            return

        visited: set[tuple[int, int]] = set()
        queue   = [(x, y)]
        changed: dict[tuple[int, int], int] = {}

        while queue:
            cx, cy = queue.pop()
            if (cx, cy) in visited:
                continue
            if not (0 <= cx < layer.width and 0 <= cy < layer.height):
                continue
            if layer.get(cx, cy) != target:
                continue
            visited.add((cx, cy))
            changed[(cx, cy)] = layer.get(cx, cy)
            layer.set(cx, cy, gid)
            queue.extend([(cx+1,cy),(cx-1,cy),(cx,cy+1),(cx,cy-1)])

        if not changed:
            return

        def _undo():
            for (px, py), og in changed.items():
                layer.set(px, py, og)
            self._mark_modified()

        def _redo():
            for (px, py) in changed:
                layer.set(px, py, gid)
            self._mark_modified()

        self._undo.push(UndoCommand(f"Flood fill ({x},{y})", _undo, _redo))
        self._mark_modified()

    # ── undo / redo ───────────────────────────────────────────────────────


    # ── objets des calques d'objets (avec undo) ─────────────────────────

    def map_object(self, layer_idx: int, obj_id: int) -> TilemapObject | None:
        """Objet ``obj_id`` du calque d'objets ``layer_idx`` (``None`` : absent)."""
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, ObjectLayer):
            return None
        return next((o for o in layer.objects if o.id == obj_id), None)

    def add_map_object(self, layer_idx: int, obj: TilemapObject) -> TilemapObject | None:
        """Ajoute ``obj`` au calque d'objets ``layer_idx`` (annulable).

        Returns:
            L'objet ajouté (identifiant attribué), ``None`` si le calque n'est
            pas un calque d'objets.
        """
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, ObjectLayer):
            return None
        layer.add_object(obj)
        self._mark_modified()

        def _undo():
            layer.remove_object(obj.id)
            self._mark_modified()

        def _redo():
            layer.objects.append(obj)
            self._mark_modified()

        self._undo.push(UndoCommand(f"Add object {obj.id}", _undo, _redo))
        return obj

    def remove_map_object(self, layer_idx: int, obj_id: int) -> None:
        """Supprime l'objet ``obj_id`` (annulable ; il revient à sa place)."""
        layer = self.layer_at(layer_idx)
        if not isinstance(layer, ObjectLayer):
            return
        index = next((i for i, o in enumerate(layer.objects) if o.id == obj_id), None)
        if index is None:
            return
        obj = layer.objects[index]

        def _undo():
            layer.objects.insert(index, obj)
            self._mark_modified()

        def _redo():
            layer.remove_object(obj_id)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(f"Delete object {obj_id}", _undo, _redo))

    def set_map_object(self, layer_idx: int, obj_id: int, state: TilemapObject, *,
                       before: TilemapObject | None = None, text: str = "Edit object") -> None:
        """Donne à l'objet ``obj_id`` les valeurs de ``state`` (annulable).

        L'objet garde son identité (les vues qui le tiennent restent à jour).

        Args:
            state: nouvelles valeurs (nom, position, taille, rotation, polygone,
                propriétés…) ; son ``id`` est ignoré.
            before: valeurs d'avant, si l'objet a déjà été modifié en direct
                (glisser à la souris) ; sinon, ses valeurs actuelles.
        """
        obj = self.map_object(layer_idx, obj_id)
        if obj is None:
            return
        old = (before or obj).copy()
        new = state.copy()
        old.id = new.id = obj.id
        if old == new:
            if before is not None:
                _assign(obj, old)
            return

        def _undo():
            _assign(obj, old)
            self._mark_modified()

        def _redo():
            _assign(obj, new)
            self._mark_modified()

        _redo()
        self._undo.push(UndoCommand(text, _undo, _redo))

    def undo(self) -> str | None:
        """Annule la dernière modification.

        Returns:
            Le texte de l'action annulée, ou ``None`` s'il n'y en avait pas.
        """
        return self._undo.undo()
    def redo(self) -> str | None:
        """Rétablit la dernière modification annulée.

        Returns:
            Le texte de l'action rétablie, ou ``None`` s'il n'y en avait pas.
        """
        return self._undo.redo()

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self._undo.can_undo
    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._undo.can_redo

    # ── resize ────────────────────────────────────────────────────────────

    def resize(self, new_w: int, new_h: int) -> None:
        """Change la taille de la carte (en tuiles) et de tous ses calques de tuiles."""
        self.width  = new_w
        self.height = new_h
        for layer in self.layers:
            if isinstance(layer, TileLayer):
                layer.resize(new_w, new_h)
        self._mark_modified()

    # ── sérialisation JSON Tiled ──────────────────────────────────────────

    def to_tiled_dict(self) -> dict:
        """Carte au format JSON de Tiled (``.tmj``)."""
        data = self._tiled_dict()
        if self.orientation in ("staggered", "hexagonal"):
            data["staggeraxis"] = self.stagger_axis
            data["staggerindex"] = self.stagger_index
        return data

    def _tiled_dict(self) -> dict:
        return {
            "tiledversion":    self.TILED_VERSION,
            "version":         "1.10",
            "type":            "map",
            "orientation":     self.orientation,
            "renderorder":     self.render_order,
            "width":           self.width,
            "height":          self.height,
            "tilewidth":       self.tile_width,
            "tileheight":      self.tile_height,
            "infinite":        self.infinite,
            "backgroundcolor": self.background_color,
            "properties":      self.properties,
            "tilesets":        [ts.to_tiled() for ts in self.tilesets],
            "layers":          [layer.to_tiled() for layer in self.layers],
            "nextlayerid":     self._next_layer_id,
            "nextobjectid":    1,
        }

    def save(self, path: str | Path | None = None) -> None:
        """Sauvegarde au format Tiled JSON (.tmj / .json)."""
        target = Path(path) if path else self._path
        if target is None:
            raise ValueError("Pas de chemin de sauvegarde spécifié.")
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(target, self.to_tiled_dict())
        self._path     = target
        self._modified = False

    @staticmethod
    def load(path: str | Path) -> "TilemapDocument":
        """Charge depuis un fichier Tiled JSON (.tmj / .json)."""
        path = Path(path)
        raw  = json.loads(path.read_text(encoding="utf-8"))
        doc  = TilemapDocument.__new__(TilemapDocument)
        doc._init_from_tiled_dict(raw)
        doc._path = path
        return doc

    @staticmethod
    def load_file(path: str | Path) -> "TilemapDocument":
        """Charge une carte quel que soit son format, d'après l'extension.

        ``.omap`` : format natif (:meth:`load_orvyx`) ; ``.tmj``, ``.json`` ou
        autre : JSON de Tiled (:meth:`load`), le format de TileMapEd.
        """
        if Path(path).suffix.lower() == ".omap":
            return TilemapDocument.load_orvyx(path)
        return TilemapDocument.load(path)

    @staticmethod
    def _layer_from_tiled(ld: dict) -> AnyLayer:
        ltype = ld.get("type", "tilelayer")
        if ltype == "tilelayer":
            return TileLayer.from_tiled(ld)
        elif ltype == "objectgroup":
            return ObjectLayer.from_tiled(ld)
        elif ltype == "imagelayer":
            return ImageLayer.from_tiled(ld)
        raise ValueError(f"Type de layer inconnu : {ltype!r}")

    def _init_from_tiled_dict(self, raw: dict) -> None:
        self.width            = raw.get("width",      20)
        self.height           = raw.get("height",     15)
        self.tile_width       = raw.get("tilewidth",  16)
        self.tile_height      = raw.get("tileheight", 16)
        self.orientation      = raw.get("orientation",  "orthogonal")
        self.stagger_axis     = raw.get("staggeraxis",  "y")
        self.stagger_index    = raw.get("staggerindex", "odd")
        self.render_order     = raw.get("renderorder",  "right-down")
        self.infinite         = raw.get("infinite",     False)
        self.background_color = raw.get("backgroundcolor", "")
        self.properties       = raw.get("properties",  {})
        self._undo            = UndoStack()
        self._modified        = False
        self._next_layer_id   = raw.get("nextlayerid", 1)
        self.tilesets = [TilesetRef.from_tiled(t) for t in raw.get("tilesets", [])]
        self.layers   = [TilemapDocument._layer_from_tiled(ld)
                         for ld in raw.get("layers", [])]

    # ── sérialisation JSON Orvyx (format natif) ───────────────────────────

    def to_orvyx_dict(self) -> dict:
        """
        Format natif Orvyx — surensemble du format Tiled :
          • champ "orvyx_version" pour identifier le format
          • "locked" sur chaque layer
          • extensible (metadata, tags, etc.)
        """
        d = self.to_tiled_dict()
        # Remplacer les layers/tilesets par leurs variantes Orvyx
        d["layers"]   = [layer.to_orvyx()  for layer in self.layers]
        d["tilesets"] = [ts.to_orvyx() for ts in self.tilesets]
        # Métadonnées Orvyx
        d["orvyx_version"] = ORVYX_FORMAT_VERSION
        d["type"]          = "orvyx_tilemap"
        return d

    def save_orvyx(self, path: str | Path | None = None) -> None:
        """Sauvegarde au format natif Orvyx (.omap)."""
        target = Path(path) if path else (
            self._path.with_suffix(".omap") if self._path else None
        )
        if target is None:
            raise ValueError("Pas de chemin de sauvegarde spécifié.")
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(target, self.to_orvyx_dict())
        self._path     = target
        self._modified = False

    @staticmethod
    def load_orvyx(path: str | Path) -> "TilemapDocument":
        """Charge depuis un fichier natif Orvyx (.omap)."""
        path = Path(path)
        raw  = json.loads(path.read_text(encoding="utf-8"))

        # Reconvertir les layers Orvyx → instances
        def _layer_from_orvyx(ld: dict) -> AnyLayer:
            ltype = ld.get("type", "tilelayer")
            if ltype == "tilelayer":
                return TileLayer.from_orvyx(ld)
            elif ltype == "objectgroup":
                return ObjectLayer.from_orvyx(ld)
            elif ltype == "imagelayer":
                return ImageLayer.from_orvyx(ld)
            raise ValueError(f"Type de layer inconnu : {ltype!r}")

        doc = TilemapDocument.__new__(TilemapDocument)
        doc._init_from_tiled_dict(raw)   # champs communs
        # Réappliquer les champs Orvyx spécifiques (locked, etc.)
        doc.layers   = [_layer_from_orvyx(ld) for ld in raw.get("layers", [])]
        doc.tilesets = [TilesetRef.from_orvyx(t) for t in raw.get("tilesets", [])]
        doc._path    = path
        return doc

    # ── propriétés ────────────────────────────────────────────────────────

    @property
    def modified(self) -> bool:
        """La carte a-t-elle des modifications non enregistrées ?"""
        return self._modified
    @property
    def path(self) -> Path | None:
        """Fichier de la carte (``None`` : jamais enregistrée)."""
        return self._path
    @property
    def pixel_width(self) -> int:
        """Largeur de la carte en pixels."""
        return self.width  * self.tile_width
    @property
    def pixel_height(self) -> int:
        """Hauteur de la carte en pixels."""
        return self.height * self.tile_height


def _assign(obj: TilemapObject, values: TilemapObject) -> None:
    """Recopie les champs de ``values`` dans ``obj`` (sauf l'identifiant)."""
    for name in TilemapObject.__dataclass_fields__:
        if name != "id":
            setattr(obj, name, copy.deepcopy(getattr(values, name)))
