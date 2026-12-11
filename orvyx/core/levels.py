"""Hauteur : estrades et escaliers d'une carte (pur Python).

Un calque de tuiles qui porte la propriété ``niveau`` (ou ``level``) ``N``
(entier, 1 et plus) est un **niveau** : chacune de ses cases non vides est
un sol à la hauteur ``N`` (une estrade, un toit). Les autres cases sont au
niveau 0. Une tuile qui porte la propriété ``escalier`` (ou ``stairs``),
posée dans un calque de niveau ``N`` (0 sans propriété), est un **escalier** :
sa case relie les niveaux ``N`` et ``N + 1``.

La hauteur d'un niveau à l'écran est la propriété de carte
``hauteur_niveau`` (ou ``level_height``), en pixels ; par défaut, la
hauteur d'une case. Le calque lui-même n'est pas décalé : ses tuiles se
dessinent comme les autres (un bloc de 64 × 64 sur une case de 64 × 32 a
son dessus à 32 pixels du sol). Ce qui est posé *sur* une estrade (un arbre)
va dans un calque de même niveau, décalé vers le haut dans Tiled.

On travaille en **étages** : ``2 × N`` sur le sol du niveau ``N``, ``2 × N + 1``
sur un escalier qui monte de ``N`` à ``N + 1``. On passe d'une case à sa
voisine si leurs étages diffèrent d'au plus 1 : d'un sol à l'escalier qui
y mène, de l'escalier aux deux sols qu'il relie, jamais d'un sol à un autre
plus haut ou plus bas (le bord d'une estrade est un mur, d'en haut comme
d'en bas).

Les positions sont dans l'espace de la carte (celui des objets de Tiled).
"""

from __future__ import annotations

import math

from orvyx.core.isometric import is_isometric
from orvyx.core.tilemap import TileLayer, property_items

LEVEL_KEYS = ("niveau", "level")
STAIR_KEYS = ("escalier", "stairs")
HEIGHT_KEYS = ("hauteur_niveau", "level_height")
#: Étage le plus haut (deux par niveau) : les murs de chaque étage ont leur bit de filtre.
MAX_FLOOR = 23

Rect = tuple[float, float, float, float]
Cell = tuple[int, int]

#: Voisines d'une case, pour trouver le haut d'un escalier.
_SIDES = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _truthy(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("1", "true", "oui", "vrai", "yes")
    return bool(value)


def _named(raw, keys: tuple[str, ...]):
    for name, value in property_items(raw):
        if str(name).strip().lower() in keys:
            return value
    return None


def layer_level(layer) -> int:
    """Niveau du calque : sa propriété ``niveau`` (0 sans elle ou si elle est fausse)."""
    value = _named(layer.properties, LEVEL_KEYS)
    try:
        return max(0, int(float(str(value).replace(",", ".")))) if value is not None else 0
    except ValueError:
        return 0


def _tile_properties(tileset, local: int):
    for entry in tileset.extra.get("tiles") or ():
        if isinstance(entry, dict) and entry.get("id") == local:
            return entry.get("properties") or []
    return []


def is_stairs(tileset, local: int) -> bool:
    """La tuile ``local`` est-elle un escalier ?"""
    value = _named(_tile_properties(tileset, local), STAIR_KEYS)
    return value is not None and _truthy(value)


def set_stairs(tileset, local: int, stairs: bool) -> None:
    """Fait de la tuile ``local`` un escalier ou non (propriété ``escalier``
    de Tiled, le reste de la tuile gardé)."""
    from orvyx.core.solid_tiles import set_tile_property
    set_tile_property(tileset, local, STAIR_KEYS,
                      {"name": STAIR_KEYS[0], "type": "bool", "value": True} if stairs else None)


def set_layer_level(layer, level: int) -> None:
    """Donne au calque le niveau ``level`` (propriété ``niveau`` ; 0 la retire),
    ses autres propriétés gardées."""
    from orvyx.core.tilemap import properties_like
    items = [(n, v) for n, v in property_items(layer.properties)
             if str(n).strip().lower() not in LEVEL_KEYS]
    if level > 0:
        items.append((LEVEL_KEYS[0], int(level)))
    layer.properties = properties_like(layer.properties if layer.properties else [], items)


class LevelMap:
    """Étages des cases d'une carte.

    Attributes:
        floors: étage de chaque case qui n'est pas au sol du niveau 0.
        cell: taille d'une case dans l'espace de la carte ``(largeur, hauteur)``.
        size: nombre de cases ``(colonnes, lignes)``.
        height: hauteur d'un niveau à l'écran (pixels de la carte).
    """

    def __init__(self, document) -> None:
        th = float(document.tile_height)
        self.cell = (th, th) if is_isometric(document.orientation) else (float(document.tile_width), th)
        self.size = (int(document.width), int(document.height))
        height = _named(document.properties, HEIGHT_KEYS)
        try:
            self.height = float(height) if height is not None else th
        except (TypeError, ValueError):
            self.height = th
        self.floors: dict[Cell, int] = {}
        stairs: dict[Cell, int] = {}
        cache: dict[tuple[int, int], bool] = {}
        for layer in document.layers:
            if not isinstance(layer, TileLayer) or not layer.visible:
                continue
            level = min(layer_level(layer), MAX_FLOOR // 2)
            for j in range(layer.height):
                for i in range(layer.width):
                    gid = layer.get(i, j)
                    tileset = document.tileset_for_gid(gid) if gid else None
                    if tileset is None:
                        continue
                    local = tileset.gid_to_local(gid)
                    key = (id(tileset), local)
                    if key not in cache:
                        cache[key] = is_stairs(tileset, local)
                    if cache[key]:
                        stairs[(i, j)] = min(2 * level + 1, MAX_FLOOR)
                    elif level:
                        self.floors[(i, j)] = max(self.floors.get((i, j), 0), 2 * level)
        self.floors.update(stairs)                     # un escalier l'emporte sur le sol
        self.floors = {c: f for c, f in self.floors.items() if f}

    @property
    def active(self) -> bool:
        """La carte a-t-elle des estrades ou des escaliers ?"""
        return bool(self.floors)

    @property
    def top(self) -> int:
        """Étage le plus haut de la carte."""
        return max(self.floors.values(), default=0)

    # --- cases ----------------------------------------------------------

    def cell_at(self, x: float, y: float) -> Cell:
        """Case qui contient le point de la carte ``(x, y)``."""
        return math.floor(x / self.cell[0]), math.floor(y / self.cell[1])

    def floor(self, i: int, j: int) -> int:
        """Étage de la case ``(i, j)``."""
        return self.floors.get((i, j), 0)

    def floor_at(self, x: float, y: float) -> int:
        """Étage de la case sous le point de la carte ``(x, y)``."""
        return self.floor(*self.cell_at(x, y))

    def blocked(self, floor: int) -> list[Cell]:
        """Cases où l'on ne va pas depuis l'étage ``floor``."""
        cols, rows = self.size
        return [(i, j) for j in range(rows) for i in range(cols)
                if abs(self.floor(i, j) - floor) > 1]

    def blocked_rects(self, floor: int) -> list[Rect]:
        """Murs de l'étage ``floor`` dans l'espace de la carte : les cases de
        :meth:`blocked`, réunies par rangées."""
        cw, ch = self.cell
        rects: list[Rect] = []
        run: list[int] | None = None                   # [i début, i fin, j]
        for i, j in self.blocked(floor) + [(-2, -2)]:
            if run is not None and (j != run[2] or i != run[1] + 1):
                rects.append((run[0] * cw, run[2] * ch, (run[1] - run[0] + 1) * cw, ch))
                run = None
            if i >= 0:
                run = [i, i, j] if run is None else [run[0], i, j]
        return rects

    # --- personnages ------------------------------------------------------

    def next_floor(self, x: float, y: float, current: int) -> int:
        """Étage d'un personnage arrivé en ``(x, y)`` depuis l'étage
        ``current`` : celui de la case s'il y mène, sinon le même."""
        floor = self.floor_at(x, y)
        return floor if abs(floor - current) <= 1 else current

    def lift(self, x: float, y: float, floor: int) -> float:
        """Hauteur à l'écran (pixels de la carte) d'un personnage à l'étage
        ``floor`` en ``(x, y)`` : celle de son niveau, et sur un escalier, de
        plus en plus haut vers le sol du dessus."""
        if floor % 2 == 0:
            return self.height * floor / 2
        below = (floor - 1) // 2
        i, j = self.cell_at(x, y)
        fx, fy = x / self.cell[0] - i, y / self.cell[1] - j
        for di, dj in _SIDES:
            if self.floor(i + di, j + dj) == floor + 1:
                t = (fx if di > 0 else 1 - fx) if di else (fy if dj > 0 else 1 - fy)
                return self.height * (below + max(0.0, min(1.0, t)))
        return self.height * (below + 0.5)
