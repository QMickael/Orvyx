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
"""

from __future__ import annotations

import math
from dataclasses import dataclass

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

    @property
    def ratio(self) -> float:
        """Étirement horizontal : ``tile_width / (2 × tile_height)`` (1 pour des cases 2:1)."""
        return self.tile_width / (2.0 * self.tile_height)

    # --- points -----------------------------------------------------------

    def to_screen(self, x: float, y: float) -> Point:
        """Point de la carte → point de l'écran (pixels du monde affiché)."""
        return (x - y) * self.ratio, (x + y) / 2.0

    def to_map(self, sx: float, sy: float) -> Point:
        """Point de l'écran → point de la carte (inverse de :meth:`to_screen`)."""
        d = sx / self.ratio
        return (2.0 * sy + d) / 2.0, (2.0 * sy - d) / 2.0

    def depth(self, x: float, y: float) -> float:
        """Profondeur du point de la carte ``(x, y)`` : son ``y`` à l'écran."""
        return (x + y) / 2.0

    # --- cases ------------------------------------------------------------

    def cell_top(self, i: float, j: float) -> Point:
        """Sommet du haut du losange de la case ``(i, j)``, à l'écran."""
        th = self.tile_height
        return self.to_screen(i * th, j * th)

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
        corners = [self.to_screen(px, py) for px, py in ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]
        xs, ys = [c[0] for c in corners], [c[1] for c in corners]
        return min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)

    # --- directions ---------------------------------------------------------

    def screen_vector(self, dx: float, dy: float) -> Point:
        """Déplacement de la carte → déplacement à l'écran."""
        return self.to_screen(dx, dy)

    def map_vector(self, dx: float, dy: float) -> Point:
        """Déplacement voulu à l'écran → déplacement de la carte de même longueur
        (un joueur qui pousse « à droite » va à droite de l'écran, à sa vitesse)."""
        mx, my = self.to_map(dx, dy)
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


def is_isometric(orientation: str) -> bool:
    """L'orientation Tiled est-elle isométrique (en losanges) ?"""
    return str(orientation or "").strip().lower() == ISOMETRIC
