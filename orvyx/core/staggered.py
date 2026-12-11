"""Cartes isométriques « décalées » (orientation ``staggered`` de Tiled), pur Python.

Les cases sont des losanges de ``tile_width`` × ``tile_height`` rangés en
quinconce : la carte est un rectangle à l'écran, et une rangée sur deux
(``stagger_axis = "y"``) ou une colonne sur deux (``"x"``) est décalée d'une
demi-case. ``stagger_index`` dit lesquelles : ``"odd"`` (impaires) ou
``"even"`` (paires). Comme dans Tiled, les objets d'une carte décalée sont
**en pixels de l'écran** (le coin haut-gauche de la carte en ``(0, 0)``).

:class:`StaggerGrid` place les cases à l'écran et retrouve celle sous un
point ; TileMapEd s'en sert pour éditer la carte telle quelle.

Pour jouer, une carte décalée est **la même chose qu'une carte isométrique**
dont on n'aurait gardé qu'un rectangle de l'écran : chaque case décalée est
une case ``(i, j)`` d'une grille isométrique plus grande.
:func:`to_isometric` fait cette carte isométrique (les tuiles à leur place,
les objets passés dans l'espace de la carte isométrique, des murs sur les
cases hors du rectangle) : le moteur et ScenEd jouent et montrent celle-là,
avec tout ce que l'isométrique sait faire (tri, estrades, tuiles solides,
recherche de chemin). Le dessin est le même, au pixel près.
"""

from __future__ import annotations

import math

STAGGERED = "staggered"
AXES = ("x", "y")
INDEXES = ("odd", "even")
#: Nom du calque de murs ajouté autour du rectangle de la carte (voir :func:`to_isometric`).
OUTSIDE_LAYER = "Collisions (hors de la carte)"

Point = tuple[float, float]
Cell = tuple[int, int]


def is_staggered(orientation: str) -> bool:
    """L'orientation Tiled est-elle « décalée » ?"""
    return str(orientation or "").strip().lower() == STAGGERED


class StaggerGrid:
    """Cases d'une carte décalée à l'écran (pixels de la carte, y vers le bas).

    Attributes:
        columns, rows: taille de la carte en cases.
        tile_width, tile_height: taille d'un losange.
        axis: ``"y"`` (rangées décalées) ou ``"x"`` (colonnes décalées).
        index: ``"odd"`` ou ``"even"`` : les rangées (colonnes) décalées.
    """

    def __init__(self, columns: int, rows: int, tile_width: float, tile_height: float,
                 axis: str = "y", index: str = "odd") -> None:
        self.columns, self.rows = int(columns), int(rows)
        self.tile_width, self.tile_height = float(tile_width), float(tile_height)
        self.axis = axis if axis in AXES else "y"
        self.index = index if index in INDEXES else "odd"

    @classmethod
    def of(cls, document) -> StaggerGrid:
        """Grille d'une carte (:class:`~orvyx.core.tilemap.TilemapDocument`)."""
        return cls(document.width, document.height, document.tile_width, document.tile_height,
                   getattr(document, "stagger_axis", "y"), getattr(document, "stagger_index", "odd"))

    # --- cases ----------------------------------------------------------

    def shifted(self, c: int, r: int) -> bool:
        """La case est-elle dans une rangée (colonne) décalée ?"""
        n = r if self.axis == "y" else c
        return (n % 2 == 1) == (self.index == "odd")

    @property
    def size(self) -> Point:
        """Taille de la carte à l'écran."""
        tw, th = self.tile_width, self.tile_height
        if self.axis == "y":
            return self.columns * tw + tw / 2, (self.rows + 1) * th / 2
        return (self.columns + 1) * tw / 2, self.rows * th + th / 2

    def center(self, c: float, r: float) -> Point:
        """Centre du losange de la case ``(c, r)``."""
        tw, th = self.tile_width, self.tile_height
        half = 0.5 if self.shifted(int(c), int(r)) else 0.0
        if self.axis == "y":
            return c * tw + tw / 2 + half * tw, (r + 1) * th / 2
        return (c + 1) * tw / 2, r * th + th / 2 + half * th

    def diamond(self, c: int, r: int) -> list[Point]:
        """Losange de la case : haut, droite, bas, gauche."""
        x, y = self.center(c, r)
        hw, hh = self.tile_width / 2, self.tile_height / 2
        return [(x, y - hh), (x + hw, y), (x, y + hh), (x - hw, y)]

    def tile_rect(self, c: int, r: int, width: float, height: float) -> tuple[float, float, float, float]:
        """Où dessiner l'image d'une tuile : à sa taille, centrée sur le
        losange, son bas sur le bas du losange (comme Tiled)."""
        x, y = self.center(c, r)
        return x - width / 2, y + self.tile_height / 2 - height, width, height

    def cell_at(self, x: float, y: float) -> Cell:
        """Case dont le losange contient le point ``(x, y)`` (peut être hors de la carte)."""
        tw, th = self.tile_width, self.tile_height
        best, score = (-1, -1), math.inf
        if self.axis == "y":
            r0 = math.floor(y / (th / 2)) - 1
            candidates = [(math.floor(x / tw) + dc, r) for r in range(r0 - 1, r0 + 3)
                          for dc in (-1, 0, 1)]
        else:
            c0 = math.floor(x / (tw / 2)) - 1
            candidates = [(c, math.floor(y / th) + dr) for c in range(c0 - 1, c0 + 3)
                          for dr in (-1, 0, 1)]
        for c, r in candidates:
            cx, cy = self.center(c, r)
            d = abs(x - cx) / (tw / 2) + abs(y - cy) / (th / 2)
            if d < score:
                best, score = (c, r), d
        return best

    def inside(self, c: int, r: int) -> bool:
        """La case est-elle sur la carte ?"""
        return 0 <= c < self.columns and 0 <= r < self.rows

    def draw_order(self) -> list[Cell]:
        """Cases de la carte du fond vers l'avant (les plus hautes à l'écran d'abord)."""
        if self.axis == "y":
            return [(c, r) for r in range(self.rows) for c in range(self.columns)]
        order = []
        for r in range(self.rows):
            order += [(c, r) for c in range(self.columns) if not self.shifted(c, r)]
            order += [(c, r) for c in range(self.columns) if self.shifted(c, r)]
        return order

    # --- la carte isométrique qui va avec ---------------------------------

    def iso_layout(self) -> tuple[dict[Cell, Cell], tuple[int, int], Point]:
        """Place de chaque case dans la grille isométrique équivalente.

        Returns:
            ``{(c, r): (i, j)}``, la taille ``(largeur, hauteur)`` de la grille
            isométrique, et le décalage ``(dx, dy)`` : un point ``(x, y)`` de la
            carte décalée est le point ``(x - dx, y - dy)`` de l'écran de la
            carte isométrique (le sommet de sa case ``(0, 0)`` en ``(0, 0)``).
        """
        hw, hh = self.tile_width / 2, self.tile_height / 2
        raw = {}
        for r in range(self.rows):
            for c in range(self.columns):
                x, y = self.center(c, r)
                a, b = round(x / hw), round(y / hh) - 1     # i - j + k, i + j
                raw[(c, r)] = ((a + b - 1) // 2, (b - a + 1) // 2)
        if not raw:
            return {}, (1, 1), (0.0, 0.0)
        ki = -min(i for i, _ in raw.values())
        kj = -min(j for _, j in raw.values())
        cells = {cell: (i + ki, j + kj) for cell, (i, j) in raw.items()}
        width = max(i for i, _ in cells.values()) + 1
        height = max(j for _, j in cells.values()) + 1
        (c, r), (i, j) = next(iter(cells.items()))
        x, y = self.center(c, r)
        return cells, (width, height), (x - (i - j) * hw, y - (i + j + 1) * hh)


def to_isometric(document):
    """La carte isométrique qui joue la carte décalée ``document`` (voir le module).

    Les tuiles vont dans la case isométrique de leur case ; les objets (en
    pixels de l'écran) passent dans l'espace de la carte isométrique : un
    rectangle devient un losange (un polygone), un point reste un point, un
    objet tuile garde son image, posée au même endroit. Un calque de murs
    (:data:`OUTSIDE_LAYER`) bloque les cases hors du rectangle de la carte.
    Le décalage des calques d'image suit, pour qu'ils restent au même endroit.
    """
    from orvyx.core.isometric import ISOMETRIC, IsoProjection
    from orvyx.core.tilemap import ImageLayer, ObjectLayer, TileLayer, TilemapDocument

    grid = StaggerGrid.of(document)
    cells, (width, height), (dx, dy) = grid.iso_layout()
    th = float(document.tile_height)
    iso = IsoProjection(float(document.tile_width), th)

    def point(x: float, y: float) -> Point:
        return iso.to_map(x - dx, y - dy)

    out = TilemapDocument(width, height, document.tile_width, document.tile_height)
    out.orientation = ISOMETRIC
    out.properties = document.properties
    out.tilesets = document.tilesets
    out.layers = []
    out._path = getattr(document, "_path", None)
    # Les images s'alignent comme dans Tiled : leur (0, 0) est le coin haut-gauche
    # du rectangle qui contient le losange de la carte isométrique, à
    # ``height × tile_width / 2`` à gauche du sommet de sa case (0, 0).
    shift = (height * document.tile_width / 2 - dx, -dy)
    for layer in document.layers:
        if isinstance(layer, TileLayer):
            copy = TileLayer(layer.name, width, height, id=layer.id, opacity=layer.opacity,
                             visible=layer.visible)
            copy.offset_x, copy.offset_y = layer.offset_x, layer.offset_y
            copy.properties = layer.properties
            for (c, r), (i, j) in cells.items():
                if c < layer.width and r < layer.height:
                    copy.set(i, j, layer.get(c, r))
            out.layers.append(copy)
        elif isinstance(layer, ObjectLayer):
            copy = layer.clone()
            copy.objects = [_object_to_iso(obj, point) for obj in layer.objects]
            out.layers.append(copy)
        elif isinstance(layer, ImageLayer):
            copy = layer.clone()
            copy.offset_x, copy.offset_y = layer.offset_x + shift[0], layer.offset_y + shift[1]
            out.layers.append(copy)
    outside = ObjectLayer(OUTSIDE_LAYER)
    outside.visible = False
    outside.properties = [{"name": "collision", "type": "bool", "value": True}]
    taken = set(cells.values())
    from orvyx.core.tilemap import TilemapObject
    n = 0
    for j in range(height):
        i = 0
        while i < width:
            if (i, j) in taken:
                i += 1
                continue
            start = i
            while i < width and (i, j) not in taken:
                i += 1
            n += 1
            outside.objects.append(TilemapObject(-n, "", "rect", start * th, j * th,
                                                 (i - start) * th, th))
    out.layers.append(outside)
    return out


def _object_to_iso(obj, point):
    """Objet d'une carte décalée (pixels de l'écran) → objet de la carte
    isométrique (``point`` : la conversion d'un point)."""
    new = obj.copy()
    new.rotation = 0.0
    if obj.gid:                                       # l'image : en bas à gauche → en bas au milieu
        new.x, new.y = point(float(obj.x) + float(obj.width) / 2, float(obj.y))
        return new
    outline = obj.outline()
    if outline is None:                               # un point (ou un objet sans surface)
        new.x, new.y = point(float(obj.x), float(obj.y))
        return new
    pts = [point(x, y) for x, y in outline]
    x0, y0 = pts[0]
    new.x, new.y = x0, y0
    new.width = new.height = 0.0
    new.type = "polygon" if obj.type in ("rect", "ellipse", "polygon", "") else obj.type
    new.polygon = [{"x": x - x0, "y": y - y0} for x, y in pts]
    return new
