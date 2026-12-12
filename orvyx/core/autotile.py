"""
autotile.py — Tuiles automatiques : les *wang sets* de Tiled, et le choix
de la tuile qui va selon ses voisines.

Un **ensemble de terrains** (wang set) appartient à un jeu de tuiles. Il a
des **terrains** (couleurs numérotées à partir de 1 : herbe, terre, eau…) et,
pour chaque tuile qui en fait partie, son **identifiant wang** : le terrain
de ses 8 positions, dans l'ordre de Tiled ::

    0 haut, 1 coin haut-droit, 2 droite, 3 coin bas-droit,
    4 bas, 5 coin bas-gauche, 6 gauche, 7 coin haut-gauche

(0 : position sans terrain). Le **type** dit quelles positions comptent :

* ``corner`` (coins, le modèle 16 tuiles), ``edge`` (bords) ou ``mixed``
  (bords et coins, le modèle 47 tuiles).

Peindre une case, comme dans Tiled, lui donne le terrain à toutes ses
positions ; ses voisines le prennent aux positions qu'elles partagent avec
elle (le bord commun, les coins communs), gardent les autres, et reçoivent
la tuile de transition qui va.

Le format est celui de Tiled (clé ``wangsets`` d'un jeu de tuiles) : une
carte faite dans Tiled garde ses terrains dans Orvyx, et inversement.
"""
from __future__ import annotations

from dataclasses import dataclass, field

CORNER, EDGE, MIXED = "corner", "edge", "mixed"
TYPES = (CORNER, EDGE, MIXED)
#: Positions de l'identifiant wang : (dx, dy) de la case voisine dans cette direction.
POSITION_OFFSETS = ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1))
EDGES = (0, 2, 4, 6)
CORNERS = (1, 3, 5, 7)
#: Bits du modèle 16 tuiles : coin haut-gauche, haut-droit, bas-droit, bas-gauche.
TEMPLATE_CORNER_BITS = {7: 1, 1: 2, 3: 4, 5: 8}


#: Couleurs proposées aux nouveaux terrains (repères dans l'éditeur, comme dans Tiled).
DEFAULT_COLORS = ("#5fa83a", "#b07a46", "#3f7fd0", "#d8c070", "#8a8a96", "#c050a0")


def positions(kind: str) -> tuple[int, ...]:
    """Positions de l'identifiant qui comptent pour ce type d'ensemble."""
    return CORNERS if kind == CORNER else EDGES if kind == EDGE else tuple(range(8))


@dataclass
class WangColor:
    """Un terrain d'un ensemble (herbe, terre…)."""

    name: str
    color: str = "#808080"
    tile: int = -1                       # tuile qui le représente (-1 : aucune)
    probability: float = 1.0
    extra: dict = field(default_factory=dict)

    def to_tiled(self) -> dict:
        """Forme du JSON de Tiled."""
        return {**self.extra, "name": self.name, "color": self.color, "tile": self.tile,
                "probability": self.probability}

    @classmethod
    def from_tiled(cls, d: dict) -> WangColor:
        """Depuis le JSON de Tiled."""
        known = {"name", "color", "tile", "probability"}
        return cls(str(d.get("name", "")), str(d.get("color", "#808080")),
                   int(d.get("tile", -1)), float(d.get("probability", 1.0)),
                   {k: v for k, v in d.items() if k not in known})


@dataclass
class WangSet:
    """Un ensemble de terrains d'un jeu de tuiles.

    Attributes:
        name: son nom (« Chemin »).
        type: ``corner``, ``edge`` ou ``mixed``.
        colors: les terrains ; le terrain ``n`` est ``colors[n - 1]``.
        tiles: identifiant wang (8 terrains) de chaque tuile (numéro local).
        tile: tuile qui représente l'ensemble (-1 : aucune).
        extra: clés de Tiled que l'éditeur ne connaît pas (gardées telles quelles).
    """

    name: str
    type: str = CORNER
    colors: list[WangColor] = field(default_factory=list)
    tiles: dict[int, tuple[int, ...]] = field(default_factory=dict)
    tile: int = -1
    extra: dict = field(default_factory=dict)

    # --- lecture des tuiles ----------------------------------------------------

    def wangid(self, local: int) -> tuple[int, ...] | None:
        """Identifiant de la tuile ``local`` (``None`` : hors de l'ensemble)."""
        return self.tiles.get(local)

    def cell_color(self, local: int) -> int:
        """Terrain d'une case (bords et mixte) : le plus grand de ses positions
        (une case de transition appartient au terrain qui s'y dessine)."""
        wangid = self.tiles.get(local)
        if not wangid:
            return 0
        return max((wangid[p] for p in positions(self.type)), default=0)

    def best_tiles(self, wanted: tuple[int, ...]) -> list[int]:
        """Tuiles qui vont le mieux pour l'identifiant ``wanted`` (0 : peu
        importe) : le moins de positions différentes."""
        best, score = [], None
        used = positions(self.type)
        for local, wangid in self.tiles.items():
            miss = sum(1 for p in used if wanted[p] and wangid[p] != wanted[p])
            if score is None or miss < score:
                best, score = [local], miss
            elif miss == score:
                best.append(local)
        return sorted(best)

    # --- fichier -------------------------------------------------------------

    def to_tiled(self) -> dict:
        """Forme du JSON de Tiled."""
        return {**self.extra, "name": self.name, "type": self.type, "tile": self.tile,
                "colors": [c.to_tiled() for c in self.colors],
                "wangtiles": [{"tileid": local, "wangid": list(wangid)}
                              for local, wangid in sorted(self.tiles.items())]}

    @classmethod
    def from_tiled(cls, d: dict) -> WangSet:
        """Depuis le JSON de Tiled (Tiled 1.5 et plus)."""
        known = {"name", "type", "tile", "colors", "wangtiles"}
        tiles = {}
        for entry in d.get("wangtiles") or []:
            try:
                wangid = tuple(int(v) for v in entry["wangid"])
                if len(wangid) == 8:
                    tiles[int(entry["tileid"])] = wangid
            except (KeyError, TypeError, ValueError):
                continue
        kind = str(d.get("type", CORNER))
        return cls(str(d.get("name", "")), kind if kind in TYPES else MIXED,
                   [WangColor.from_tiled(c) for c in d.get("colors") or [] if isinstance(c, dict)],
                   tiles, int(d.get("tile", -1)), {k: v for k, v in d.items() if k not in known})

    def copy(self) -> WangSet:
        """Copie indépendante."""
        return WangSet.from_tiled(self.to_tiled())


# ══════════════════════════════════════════════════════════════════════════════
#  Modèle 16 tuiles
# ══════════════════════════════════════════════════════════════════════════════

def corner_wangid(mask: int, background: int, terrain: int) -> tuple[int, ...]:
    """Identifiant d'une tuile du modèle 16 tuiles : ``mask`` dit quels coins
    sont du terrain (1 haut-gauche, 2 haut-droit, 4 bas-droit, 8 bas-gauche)."""
    wangid = [0] * 8
    for position, bit in TEMPLATE_CORNER_BITS.items():
        wangid[position] = terrain if mask & bit else background
    return tuple(wangid)


def corner_set(name: str, origin: int, columns: int, background: str,
               terrain: str) -> WangSet:
    """Ensemble « coins » du modèle 16 tuiles posé à partir de la tuile
    ``origin`` (voir :func:`corner_template`), avec ses deux terrains."""
    colors = [WangColor(background, DEFAULT_COLORS[0], origin),
              WangColor(terrain, DEFAULT_COLORS[1], origin + 3 * columns + 3)]
    return WangSet(name, CORNER, colors, corner_template(origin, columns), origin + 3 * columns + 3)


def full_wangid(kind: str, color: int) -> tuple[int, ...]:
    """Identifiant d'une tuile pleine du terrain ``color``."""
    used = positions(kind)
    return tuple(color if p in used else 0 for p in range(8))


def corner_template(origin: int, columns: int, background: int = 1,
                    terrain: int = 2) -> dict[int, tuple[int, ...]]:
    """Tuiles du modèle 16 tuiles posé sur un bloc de 4 × 4 à partir de la
    tuile ``origin`` : la tuile ``(colonne c, ligne r)`` du bloc a les coins
    de terrain du masque ``r * 4 + c`` (voir :func:`corner_wangid`) — la
    première est tout fond, la dernière tout terrain."""
    tiles = {}
    for mask in range(16):
        local = origin + (mask // 4) * columns + mask % 4
        tiles[local] = corner_wangid(mask, background, terrain)
    return tiles


# ══════════════════════════════════════════════════════════════════════════════
#  Modèle 16 tuiles « bords »
# ══════════════════════════════════════════════════════════════════════════════

#: Bord d'une tuile → bit du masque de :func:`edge_wangid`.
TEMPLATE_EDGE_BITS = {0: 1, 2: 2, 4: 4, 6: 8}


def edge_wangid(mask: int, background: int, terrain: int) -> tuple[int, ...]:
    """Identifiant d'une tuile « bords » : ``mask`` dit quels bords sont du
    terrain (1 haut, 2 droite, 4 bas, 8 gauche) ; les coins ne comptent pas."""
    wangid = [0] * 8
    for position, bit in TEMPLATE_EDGE_BITS.items():
        wangid[position] = terrain if mask & bit else background
    return tuple(wangid)


def edge_template(origin: int, columns: int, background: int = 1, terrain: int = 2,
                  masks=range(16)) -> dict[int, tuple[int, ...]]:
    """Tuiles « bords » posées sur un bloc de 4 × 4 à partir de la tuile
    ``origin`` : la tuile ``(colonne c, ligne r)`` du bloc a les bords de
    terrain du masque ``r * 4 + c`` (voir :func:`edge_wangid`). ``masks`` :
    ceux qui font partie de l'ensemble (les autres tuiles du bloc restent
    libres).

    Le modèle « bords » va aux murs fins : une case de mur a ses quatre bords
    de mur, ses voisines ont un rebord du côté du mur ; un couloir d'une case
    reste un couloir."""
    return {origin + (mask // 4) * columns + mask % 4: edge_wangid(mask, background, terrain)
            for mask in masks}


# ══════════════════════════════════════════════════════════════════════════════
#  Pinceau de terrain
# ══════════════════════════════════════════════════════════════════════════════

def _point(x: int, y: int, position: int) -> tuple[int, int]:
    """Point de la position ``position`` de la case ``(x, y)`` dans la grille doublée."""
    dx, dy = POSITION_OFFSETS[position]
    return 2 * x + 1 + dx, 2 * y + 1 + dy


def _pick(candidates: list[int], x: int, y: int) -> int:
    """Une tuile parmi les meilleures, toujours la même pour une case."""
    return candidates[(x * 73856093 ^ y * 19349663) % len(candidates)]


def terrain_changes(get_local, width: int, height: int, wangset: WangSet,
                    cells, color: int) -> dict[tuple[int, int], int]:
    """Tuiles à poser pour peindre le terrain ``color`` sur ``cells``.

    Args:
        get_local: ``(x, y) -> numéro local`` de la tuile de la case dans le
            jeu de tuiles de l'ensemble, ``None`` si la case est vide ou
            d'un autre jeu.
        width, height: taille de la carte (en cases).
        wangset: l'ensemble de terrains.
        cells: cases peintes.
        color: terrain peint (numéro, à partir de 1).

    Returns:
        ``{(x, y): numéro local}`` des cases qui changent : les cases peintes
        et leurs voisines de l'ensemble. Une case dont la tuile va déjà garde
        la sienne ; une voisine hors de l'ensemble (une autre tuile) n'est pas
        touchée et ses positions comptent pour « peu importe ».
    """
    painted = {(x, y) for x, y in cells if 0 <= x < width and 0 <= y < height}
    if not painted or not 1 <= color <= max(1, len(wangset.colors)):
        return {}
    wanted: dict[tuple[int, int], list[int]] = {}

    def current(x: int, y: int) -> tuple[int, ...] | None:
        local = get_local(x, y)
        return wangset.wangid(local) if local is not None else None

    affected = set(painted)
    for x, y in painted:
        for dx, dy in POSITION_OFFSETS:
            nx, ny = x + dx, y + dy
            if 0 <= nx < width and 0 <= ny < height and (nx, ny) not in painted \
                    and current(nx, ny) is not None:
                affected.add((nx, ny))

    # Chaque position d'une case est un point de la grille doublée (bords au
    # milieu, coins aux sommets) : une position partagée avec une case peinte
    # prend le terrain ; la case peinte le prend partout.
    used = positions(wangset.type)
    points = {_point(x, y, p) for x, y in painted for p in used}
    for x, y in affected:
        ids = [0] * 8 if (x, y) in painted else list(current(x, y) or (0,) * 8)
        for position in used:
            if _point(x, y, position) in points:
                ids[position] = color
        wanted[(x, y)] = ids

    changes = {}
    for (x, y), ids in wanted.items():
        target = tuple(ids)
        have = current(x, y)
        used = positions(wangset.type)
        if have is not None and all(not target[p] or have[p] == target[p] for p in used):
            continue                                    # la tuile en place va déjà
        candidates = wangset.best_tiles(target)
        if candidates:
            changes[(x, y)] = _pick(candidates, x, y)
    return changes
