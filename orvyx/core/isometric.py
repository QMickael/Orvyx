"""Cartes isométriques : passage de la carte à l'écran, et retour (pur Python).

Dans une carte Tiled d'orientation ``isometric``, le jeu reste **dans
l'espace de la carte** : la physique, les collisions, les zones, l'IA et la
recherche de chemin y travaillent comme sur une carte orthogonale. Seul
l'affichage est projeté.

L'espace de la carte est celui des objets de Tiled en isométrique : une case
y est un carré de ``tile_height`` × ``tile_height`` pixels ; la case
``(i, j)`` va de ``(i * th, j * th)`` à ``((i + 1) * th, (j + 1) * th)``.
À l'écran, elle devient un losange de ``tile_width`` × ``tile_height``
pixels, dont le sommet du haut est l'image du coin ``(i * th, j * th)`` :

.. code-block:: text

    x de l'écran = (x - y) × tile_width / (2 × tile_height)
    y de l'écran = (x + y) / 2

L'axe ``x`` de la carte descend vers la droite de l'écran, l'axe ``y`` vers la
gauche. La projection est linéaire (l'origine reste l'origine) : elle sert
aussi aux vitesses et aux directions.

La **profondeur** d'un point est son ``y`` à l'écran : ce qui est plus bas à
l'écran (plus près de la caméra) est dessiné par-dessus.

**Relief** (voir :mod:`orvyx.core.relief`) : une projection peut porter le sol
d'une carte à collines (:attr:`IsoProjection.ground`). :meth:`IsoProjection.to_screen`
monte alors chaque point de la hauteur du sol sous lui, et
:meth:`IsoProjection.to_map` retrouve le point du sol sous un point de
l'écran. La profondeur reste celle du sol à plat ; les vecteurs
(:meth:`~IsoProjection.screen_vector`) et le placement des tuiles restent à plat.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field

#: Orientation Tiled des cartes isométriques (en losanges).
ISOMETRIC = "isometric"

Point = tuple[float, float]
Rect = tuple[float, float, float, float]


@dataclass(frozen=True)
class IsoProjection:
    """Projection d'une carte isométrique.

    Attributes:
        tile_width: largeur d'une case à l'écran (pixels).
        tile_height: hauteur d'une case à l'écran, et côté d'une case dans
            l'espace de la carte.
    """

    tile_width: float
    tile_height: float
    #: Hauteur à l'écran (pixels) du sol au point ``(x, y)`` (relief), ``None`` : plat.
    ground: Callable[[float, float], float] | None = field(default=None, compare=False)

    @property
    def ratio(self) -> float:
        """Étirement horizontal : ``tile_width / (2 × tile_height)`` (1 pour des cases 2:1)."""
        return self.tile_width / (2.0 * self.tile_height)

    # --- points -----------------------------------------------------------

    def flat_screen(self, x: float, y: float) -> Point:
        """Point de la carte → point de l'écran, sans le relief."""
        return (x - y) * self.ratio, (x + y) / 2.0

    def flat_map(self, sx: float, sy: float) -> Point:
        """Point de l'écran → point de la carte, sans le relief (inverse de :meth:`flat_screen`)."""
        d = sx / self.ratio
        return (2.0 * sy + d) / 2.0, (2.0 * sy - d) / 2.0

    def lift(self, x: float, y: float) -> float:
        """Hauteur à l'écran du sol au point de la carte ``(x, y)`` (0 sans relief)."""
        return self.ground(x, y) if self.ground is not None else 0.0

    def to_screen(self, x: float, y: float) -> Point:
        """Point de la carte → point de l'écran (pixels du monde affiché),
        monté de la hauteur du sol."""
        sx, sy = self.flat_screen(x, y)
        return sx, sy - self.lift(x, y)

    def to_map(self, sx: float, sy: float) -> Point:
        """Point de l'écran → point de la carte (inverse de :meth:`to_screen`) :
        avec du relief, le point du sol dont l'image tombe là (pentes douces :
        voir :data:`orvyx.core.relief.MAX_DIFF`)."""
        if self.ground is None:
            return self.flat_map(sx, sy)
        # Point fixe : le point à plat sous (sx, sy + hauteur du sol en ce point).
        best = self.flat_map(sx, sy)
        lift = self.lift(*best)
        for _ in range(12):
            point = self.flat_map(sx, sy + lift)
            new = self.lift(*point)
            best = point
            if abs(new - lift) < 0.05:
                break
            lift = lift + (new - lift) * 0.7
        return best

    def depth(self, x: float, y: float) -> float:
        """Profondeur du point de la carte ``(x, y)`` : son ``y`` à l'écran."""
        return (x + y) / 2.0

    # --- cases ------------------------------------------------------------

    def cell_top(self, i: float, j: float) -> Point:
        """Sommet du haut du losange de la case ``(i, j)``, à l'écran."""
        th = self.tile_height
        return self.flat_screen(i * th, j * th)

    def cell_center(self, i: float, j: float) -> Point:
        """Centre du losange de la case ``(i, j)``, à l'écran."""
        return self.cell_top(i + 0.5, j + 0.5)

    def cell_at(self, x: float, y: float) -> tuple[int, int]:
        """Case de la carte qui contient le point de la carte ``(x, y)``."""
        th = self.tile_height
        return math.floor(x / th), math.floor(y / th)

    def cell_at_screen(self, sx: float, sy: float) -> tuple[int, int]:
        """Case sous le point de l'écran ``(sx, sy)``."""
        return self.cell_at(*self.to_map(sx, sy))

    def diamond(self, i: float, j: float) -> list[Point]:
        """Losange de la case ``(i, j)`` à l'écran : haut, droite, bas, gauche."""
        return [self.cell_top(i, j), self.cell_top(i + 1, j),
                self.cell_top(i + 1, j + 1), self.cell_top(i, j + 1)]

    def tile_image_rect(self, i: float, j: float, width: float, height: float,
                        offset: Point = (0.0, 0.0)) -> Rect:
        """Rectangle ``(x, y, largeur, hauteur)`` à l'écran de l'image d'une
        tuile de ``width`` × ``height`` pixels posée sur la case ``(i, j)`` :
        comme Tiled, son bas est calé sur le bas du losange, et elle est
        centrée sur lui (une tuile plus haute qu'une case, un arbre ou un mur,
        monte au-dessus)."""
        tx, ty = self.cell_top(i, j)
        return (tx - width / 2.0 + offset[0], ty + self.tile_height - height + offset[1],
                width, height)

    # --- surfaces ---------------------------------------------------------

    def map_size(self, columns: int, rows: int) -> Point:
        """Taille d'une carte de ``columns`` × ``rows`` cases dans l'espace de la carte."""
        return columns * self.tile_height, rows * self.tile_height

    def screen_bounds(self, rect: Rect) -> Rect:
        """Rectangle de l'écran qui contient le rectangle de la carte ``rect``."""
        x, y, w, h = rect
        corners = [self.flat_screen(px, py) for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
        xs, ys = [c[0] for c in corners], [c[1] for c in corners]
        return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)

    # --- directions ---------------------------------------------------------

    def screen_vector(self, dx: float, dy: float) -> Point:
        """Déplacement de la carte → déplacement à l'écran."""
        return self.flat_screen(dx, dy)

    def map_vector(self, dx: float, dy: float) -> Point:
        """Déplacement voulu à l'écran → déplacement de la carte de même longueur
        (un joueur qui pousse « à droite » va à droite de l'écran, à sa vitesse)."""
        mx, my = self.flat_map(dx, dy)
        length, wanted = math.hypot(mx, my), math.hypot(dx, dy)
        if length < 1e-12:
            return 0.0, 0.0
        return mx * wanted / length, my * wanted / length


#: Huit directions, dans l'ordre des angles à l'écran (0 : droite, sens horaire, y vers le bas).
DIRECTIONS_8 = ("right", "down_right", "down", "down_left", "left", "up_left", "up", "up_right")


def direction_8(dx: float, dy: float) -> str | None:
    """Direction parmi :data:`DIRECTIONS_8` d'un déplacement à l'écran
    (``None`` : immobile)."""
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    angle = math.degrees(math.atan2(dy, dx)) % 360.0
    return DIRECTIONS_8[int((angle + 22.5) // 45) % 8]


def direction_4(dx: float, dy: float) -> str | None:
    """Direction parmi haut, bas, gauche, droite (axe dominant ; ``None`` : immobile)."""
    if abs(dx) < 1e-9 and abs(dy) < 1e-9:
        return None
    if abs(dx) > abs(dy):
        return "right" if dx > 0 else "left"
    return "down" if dy > 0 else "up"


#: Propriétés d'un calque de tuiles isométrique : trié avec les entités ou non.
SORT_KEYS = ("trier", "sort")


def layer_flag(layer, keys: tuple[str, ...], default: bool) -> bool:
    """Propriété booléenne ``keys`` (casse ignorée) du calque, sinon ``default``."""
    from orvyx.core.tilemap import property_items

    for name, value in property_items(layer.properties):
        if str(name).strip().lower() in keys:
            if isinstance(value, str):
                return value.strip().lower() in ("1", "true", "oui", "vrai", "yes")
            return bool(value)
    return default


def layer_sorted(layer, first: bool) -> bool:
    """Un calque de tuiles d'une carte isométrique est-il trié avec les entités
    (arbres, murs) ? Sa propriété ``trier`` / ``sort`` ; sinon tous sauf le
    premier calque de tuiles (``first`` : le sol)."""
    return layer_flag(layer, SORT_KEYS, not first)


def is_isometric(orientation: str) -> bool:
    """L'orientation Tiled est-elle isométrique (en losanges) ?"""
    return str(orientation or "").strip().lower() == ISOMETRIC


class MapGeometry:
    """Géométrie d'une carte à l'écran des éditeurs : orthogonale, isométrique
    ou isométrique décalée (``staggered``, voir :mod:`orvyx.core.staggered`).

    Trois espaces :

    - les **cases** ``(i, j)`` ;
    - l'espace de la **carte** (celui des objets de Tiled et du jeu) : une case
      fait ``tile_width`` × ``tile_height`` en orthogonal, ``tile_height`` ×
      ``tile_height`` en isométrique ;
    - l'espace **affiché** : l'image de la carte, coin haut-gauche en
      ``(0, 0)``. En isométrique, comme dans Tiled, le losange de la carte y
      tient dans un rectangle de ``(colonnes + lignes) × tile_width / 2`` sur
      ``(colonnes + lignes) × tile_height / 2`` ; le sommet du haut de la case
      ``(0, 0)`` est en ``(lignes × tile_width / 2, 0)``.

    En orthogonal, la carte et l'affichage sont le même espace. Une carte
    décalée aussi (ses objets sont en pixels de l'écran, comme dans Tiled) ;
    ses cases sont des losanges en quinconce, et l'aimant des objets va de
    demi-case en demi-case.
    """

    def __init__(self, orientation: str, columns: int, rows: int,
                 tile_width: float, tile_height: float, tallest: float = 0.0,
                 stagger_axis: str = "y", stagger_index: str = "odd") -> None:
        from orvyx.core.staggered import StaggerGrid, is_staggered

        self.columns, self.rows = int(columns), int(rows)
        self.tile_width, self.tile_height = float(tile_width), float(tile_height)
        self.isometric = is_isometric(orientation)
        self.projection = IsoProjection(self.tile_width, self.tile_height) \
            if self.isometric else None
        #: Carte décalée : sa grille en quinconce, ``None`` sinon.
        self.stagger = StaggerGrid(columns, rows, tile_width, tile_height, stagger_axis,
                                   stagger_index) if is_staggered(orientation) else None
        #: Cases en losanges (isométrique ou décalée) : tuiles calées sur le bas du losange.
        self.diamonds = self.isometric or self.stagger is not None
        #: Décalage de l'origine de la carte dans l'espace affiché.
        self.origin_x = self.rows * self.tile_width / 2.0 if self.isometric else 0.0
        #: Marge au-dessus de l'image de la carte : les tuiles plus hautes qu'une
        #: case (``tallest`` pixels) dépassent de la première rangée (losanges).
        self.top = max(0.0, float(tallest) - self.tile_height) if self.diamonds else 0.0

    @classmethod
    def of(cls, document) -> MapGeometry:
        """Géométrie d'une carte (:class:`~orvyx.core.tilemap.TilemapDocument`)."""
        tallest = max((ts.tile_height for ts in getattr(document, "tilesets", ())),
                      default=document.tile_height)
        return cls(document.orientation, document.width, document.height,
                   document.tile_width, document.tile_height, tallest,
                   getattr(document, "stagger_axis", "y"), getattr(document, "stagger_index", "odd"))

    # --- tailles ----------------------------------------------------------

    @property
    def cell_size(self) -> Point:
        """Taille d'une case dans l'espace de la carte (pas de l'aimant ; une
        demi-case pour une carte décalée)."""
        if self.isometric:
            return self.tile_height, self.tile_height
        if self.stagger is not None:
            return self.tile_width / 2, self.tile_height / 2
        return self.tile_width, self.tile_height

    @property
    def map_size(self) -> Point:
        """Taille de la carte dans l'espace de la carte."""
        if self.stagger is not None:
            return self.stagger.size
        cw, ch = self.cell_size
        return self.columns * cw, self.rows * ch

    @property
    def image_size(self) -> Point:
        """Taille d'une image de toute la carte : :attr:`size` plus :attr:`top` en haut."""
        width, height = self.size
        return width, height + self.top

    @property
    def size(self) -> Point:
        """Taille de l'image de la carte (espace affiché)."""
        if self.isometric:
            n = self.columns + self.rows
            return n * self.tile_width / 2.0, n * self.tile_height / 2.0
        if self.stagger is not None:
            return self.stagger.size
        return self.columns * self.tile_width, self.rows * self.tile_height

    # --- points -------------------------------------------------------------

    def to_display(self, x: float, y: float) -> Point:
        """Point de la carte → point affiché."""
        if self.projection is None:
            return x, y
        sx, sy = self.projection.to_screen(x, y)
        return sx + self.origin_x, sy

    def to_map(self, x: float, y: float) -> Point:
        """Point affiché → point de la carte."""
        if self.projection is None:
            return x, y
        return self.projection.to_map(x - self.origin_x, y)

    # --- cases ----------------------------------------------------------------

    def cell_at(self, x: float, y: float) -> tuple[int, int]:
        """Case qui contient le point de la carte ``(x, y)``."""
        if self.stagger is not None:
            return self.stagger.cell_at(x, y)
        cw, ch = self.cell_size
        return math.floor(x / cw), math.floor(y / ch)

    def cell_at_display(self, x: float, y: float) -> tuple[int, int]:
        """Case sous le point affiché ``(x, y)``."""
        return self.cell_at(*self.to_map(x, y))

    def cell_origin(self, i: float, j: float) -> Point:
        """Coin ``(i, j)`` de la grille dans l'espace de la carte (carte
        décalée : le sommet du haut du losange de la case)."""
        if self.stagger is not None:
            return self.stagger.diamond(int(i), int(j))[0]
        cw, ch = self.cell_size
        return i * cw, j * ch

    def cell_polygon(self, i: float, j: float, w: float = 1, h: float = 1) -> list[Point]:
        """Contour affiché des cases ``(i, j)`` à ``(i + w, j + h)`` : un rectangle,
        ou un losange (haut, droite, bas, gauche). Carte décalée : le losange
        d'une case, ou le rectangle qui contient ceux de plusieurs."""
        if self.stagger is not None:
            if w == 1 and h == 1:
                return self.stagger.diamond(int(i), int(j))
            corners = [p for a in (int(i), int(i + w) - 1) for b in (int(j), int(j + h) - 1)
                       for p in self.stagger.diamond(a, b)]
            if (i, j, w, h) == (0, 0, self.columns, self.rows):
                corners = [(0.0, 0.0), self.stagger.size]
            xs, ys = [p[0] for p in corners], [p[1] for p in corners]
            return [(min(xs), min(ys)), (max(xs), min(ys)), (max(xs), max(ys)), (min(xs), max(ys))]
        return [self.to_display(*self.cell_origin(a, b))
                for a, b in ((i, j), (i + w, j), (i + w, j + h), (i, j + h))]

    def cell_bounds(self, i: float, j: float) -> Rect:
        """Rectangle affiché qui contient la case ``(i, j)``."""
        points = self.cell_polygon(i, j)
        xs, ys = [p[0] for p in points], [p[1] for p in points]
        return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)

    def tile_rect(self, i: float, j: float, width: float, height: float) -> Rect:
        """Où dessiner l'image d'une tuile posée sur la case ``(i, j)`` : la case
        en orthogonal (l'image y est étirée) ; en isométrique, l'image à sa
        taille, son bas sur le bas du losange (comme Tiled)."""
        if self.stagger is not None:
            return self.stagger.tile_rect(int(i), int(j), width, height)
        if self.projection is None:
            return i * self.tile_width, j * self.tile_height, self.tile_width, self.tile_height
        x, y, w, h = self.projection.tile_image_rect(i, j, width, height)
        return x + self.origin_x, y, w, h

    def draw_order(self) -> list[tuple[int, int]]:
        """Cases de la carte dans l'ordre de dessin (du fond vers l'avant)."""
        if self.stagger is not None:
            return self.stagger.draw_order()
        return [(i, j) for j in range(self.rows) for i in range(self.columns)]

    def snap(self, x: float, y: float, centre: bool = False) -> Point:
        """Point de la carte posé sur la grille : au coin le plus proche, ou
        (``centre``) au centre de sa case."""
        cw, ch = self.cell_size
        if centre:
            return math.floor(x / cw) * cw + cw / 2, math.floor(y / ch) * ch + ch / 2
        return round(x / cw) * cw, round(y / ch) * ch
