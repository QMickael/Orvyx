"""Recherche de chemin : une grille de cases libres ou bloquées, et un A\\*.

Pur Python, sans moteur : la grille est construite à partir d'une fonction
« cette case est-elle bloquée ? » (l'AIManager la tire des murs de la
physique, voir :meth:`orvyx.runtime.managers.ai.AIManager.grid`), puis
:func:`find_path` rend une suite de points du monde.

Les déplacements se font dans les huit directions ; une diagonale n'est
permise que si les deux cases qu'elle longe sont libres (pas de coin coupé).
Le chemin trouvé est ensuite lissé : un point est sauté quand la ligne droite
entre ses voisins ne traverse que des cases libres.

Sur une carte à estrades (voir :mod:`orvyx.core.levels`), chaque case a son
**étage** : on ne passe d'une case à sa voisine que si leurs étages diffèrent
d'au plus 1 (par les escaliers).
"""

from __future__ import annotations

import heapq
import math
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

Cell = tuple[int, int]
Point = tuple[float, float]

#: Coût d'un pas en diagonale (un pas droit coûte 1).
DIAGONAL = math.sqrt(2.0)
#: Voisins d'une case : (dx, dy, coût).
NEIGHBOURS = ((1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
              (1, 1, DIAGONAL), (1, -1, DIAGONAL), (-1, 1, DIAGONAL), (-1, -1, DIAGONAL))
#: Nombre de cases au-delà duquel la recherche abandonne (carte immense, but
#: inaccessible) : l'IA reprend alors l'évitement simple.
MAX_VISITED = 20000
#: Distance (en cases) à laquelle on cherche une case libre quand le départ
#: ou le but tombe dans une case bloquée (le long d'un mur).
SNAP_RADIUS = 3


@dataclass
class Grid:
    """Grille de cases carrées posée sur le monde.

    Attributes:
        x: bord gauche, dans le monde.
        y: bord du haut (y vers le bas).
        cell: côté d'une case, en pixels.
        cols: nombre de colonnes.
        rows: nombre de lignes.
        blocked: ``True`` pour chaque case bloquée, ligne par ligne.
        floors: étage de chaque case, ligne par ligne (vide : tout au même étage).
    """

    x: float
    y: float
    cell: float
    cols: int
    rows: int
    blocked: list[bool] = field(default_factory=list)
    floors: list[int] = field(default_factory=list)

    @classmethod
    def build(cls, bounds: tuple[float, float, float, float], cell: float,
              is_blocked: Callable[[float, float], bool],
              floor_of: Callable[[float, float], int] | None = None) -> Grid:
        """Grille qui couvre ``bounds`` (``x, y, largeur, hauteur``) ; une case est
        bloquée si ``is_blocked(cx, cy)`` (son centre, dans le monde) le dit, et
        à l'étage ``floor_of(cx, cy)``."""
        x, y, w, h = bounds
        cell = max(1.0, float(cell))
        cols, rows = max(1, math.ceil(w / cell)), max(1, math.ceil(h / cell))
        grid = cls(float(x), float(y), cell, cols, rows)
        centers = [grid.center((c, r)) for r in range(rows) for c in range(cols)]
        grid.blocked = [is_blocked(*c) for c in centers]
        if floor_of is not None:
            grid.floors = [floor_of(*c) for c in centers]
        return grid

    def floor(self, cell: Cell) -> int:
        """Étage de la case (0 hors de la grille ou sans étages)."""
        if not self.floors or not self.inside(cell):
            return 0
        return self.floors[cell[1] * self.cols + cell[0]]

    def linked(self, a: Cell, b: Cell) -> bool:
        """Passe-t-on de ``a`` à ``b`` (étages voisins) ?"""
        return not self.floors or abs(self.floor(a) - self.floor(b)) <= 1

    def inside(self, cell: Cell) -> bool:
        """La case est-elle dans la grille ?"""
        return 0 <= cell[0] < self.cols and 0 <= cell[1] < self.rows

    def free(self, cell: Cell) -> bool:
        """La case est-elle dans la grille et libre ?"""
        return self.inside(cell) and not self.blocked[cell[1] * self.cols + cell[0]]

    def cell_of(self, point: Point) -> Cell:
        """Case qui contient ``point`` (peut être hors de la grille)."""
        return (math.floor((point[0] - self.x) / self.cell),
                math.floor((point[1] - self.y) / self.cell))

    def center(self, cell: Cell) -> Point:
        """Centre de la case, dans le monde."""
        return (self.x + (cell[0] + 0.5) * self.cell, self.y + (cell[1] + 0.5) * self.cell)

    def nearest_free(self, cell: Cell, radius: int = SNAP_RADIUS) -> Cell | None:
        """La case libre la plus proche de ``cell``, à ``radius`` cases au plus."""
        if self.free(cell):
            return cell
        best, best_d = None, math.inf
        for dy in range(-radius, radius + 1):
            for dx in range(-radius, radius + 1):
                other = (cell[0] + dx, cell[1] + dy)
                d = dx * dx + dy * dy
                if d < best_d and self.free(other):
                    best, best_d = other, d
        return best

    def neighbours(self, cell: Cell) -> Iterator[tuple[Cell, float]]:
        """Cases voisines libres et coût du pas ; pas de coin coupé."""
        cx, cy = cell
        for dx, dy, cost in NEIGHBOURS:
            other = (cx + dx, cy + dy)
            if not self.free(other) or not self.linked(cell, other):
                continue
            if dx and dy:
                sides = ((cx + dx, cy), (cx, cy + dy))
                if not all(self.free(s) and self.linked(cell, s) and self.linked(s, other)
                           for s in sides):
                    continue
            yield other, cost

    def clear_line(self, a: Cell, b: Cell) -> bool:
        """Toutes les cases traversées par le segment entre les centres de ``a``
        et ``b`` sont-elles libres ? (Échantillonné au quart de case.)"""
        (ax, ay), (bx, by) = self.center(a), self.center(b)
        steps = max(1, math.ceil(math.hypot(bx - ax, by - ay) / (self.cell * 0.25)))
        previous = a
        for i in range(steps + 1):
            t = i / steps
            here = self.cell_of((ax + (bx - ax) * t, ay + (by - ay) * t))
            if not self.free(here) or not self.linked(previous, here):
                return False
            previous = here
        return True


def astar(grid: Grid, start: Cell, goal: Cell, max_visited: int = MAX_VISITED) -> list[Cell] | None:
    """Plus court chemin de cases de ``start`` à ``goal`` (les deux compris),
    ``None`` s'il n'y en a pas (ou si la recherche dépasse ``max_visited`` cases)."""
    if not (grid.free(start) and grid.free(goal)):
        return None
    if start == goal:
        return [start]

    def h(cell: Cell) -> float:                         # distance « octile », jamais trop grande
        dx, dy = abs(cell[0] - goal[0]), abs(cell[1] - goal[1])
        return max(dx, dy) + (DIAGONAL - 1.0) * min(dx, dy)

    came: dict[Cell, Cell] = {}
    cost: dict[Cell, float] = {start: 0.0}
    tie = 0                                             # départage : ordre d'entrée
    todo: list[tuple[float, int, Cell]] = [(h(start), tie, start)]
    closed: set[Cell] = set()
    while todo:
        _f, _t, cell = heapq.heappop(todo)
        if cell == goal:
            path = [cell]
            while cell in came:
                cell = came[cell]
                path.append(cell)
            return path[::-1]
        if cell in closed:
            continue
        closed.add(cell)
        if len(closed) > max_visited:
            return None
        for other, step in grid.neighbours(cell):
            new = cost[cell] + step
            if new < cost.get(other, math.inf):
                cost[other] = new
                came[other] = cell
                tie += 1
                heapq.heappush(todo, (new + h(other), tie, other))
    return None


def smooth(grid: Grid, cells: list[Cell]) -> list[Cell]:
    """Retire les cases intermédiaires inutiles : de chaque case gardée, on va
    tout droit jusqu'à la plus lointaine visible."""
    if len(cells) <= 2:
        return list(cells)
    out = [cells[0]]
    i = 0
    while i < len(cells) - 1:
        j = len(cells) - 1
        while j > i + 1 and not grid.clear_line(cells[i], cells[j]):
            j -= 1
        out.append(cells[j])
        i = j
    return out


def find_path(grid: Grid, start: Point, goal: Point) -> list[Point] | None:
    """Points du monde à suivre de ``start`` à ``goal`` (sans le départ ; le
    dernier est ``goal`` lui-même), ``None`` si aucun chemin n'existe.

    Un départ ou un but qui tombe dans une case bloquée (contre un mur) est
    ramené à la case libre la plus proche.
    """
    a = grid.nearest_free(grid.cell_of(start))
    b = grid.nearest_free(grid.cell_of(goal))
    if a is None or b is None:
        return None
    cells = astar(grid, a, b)
    if cells is None:
        return None
    points = [grid.center(c) for c in smooth(grid, cells)[1:]]
    if grid.free(grid.cell_of(goal)):
        if points:
            points[-1] = (float(goal[0]), float(goal[1]))
        else:
            points = [(float(goal[0]), float(goal[1]))]
    return points or [grid.center(b)]
