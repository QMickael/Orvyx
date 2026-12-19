"""Relief des cartes isométriques : collines et vallons en pente douce (pur Python).

Une carte isométrique peut avoir une **hauteur par coin de case** : un niveau
entier, de 0 (la plaine) à :data:`MAX_LEVEL`. Chaque niveau monte l'image du
sol de :attr:`Relief.step` pixels à l'écran. Une case dont les coins n'ont pas
le même niveau est une **pente** : son losange se déforme (chaque coin monte
de sa hauteur) et elle est éclairée selon son orientation (voir
:meth:`Relief.shade`) ; c'est ce qui fait voir le relief.

Le relief ne touche que l'affichage et le combat : le jeu reste dans
l'espace de la carte (physique, chemins, zones). Un personnage sur une colline
est dessiné à la hauteur du sol sous ses pieds (voir
:class:`orvyx.core.isometric.IsoProjection`).

Deux coins voisins (diagonales comprises) ne diffèrent jamais de plus de
:data:`MAX_DIFF` niveau : :meth:`Relief.raise_corner` entraîne les voisins,
et une colline monte en pente douce.

Le relief est rangé dans les **propriétés de la carte** (lisibles dans
Tiled) : ``relief``, une ligne de caractères par rangée de coins (``0`` à
``9`` puis ``a`` à ``z``), séparées par des virgules, et ``relief_step``, la
hauteur d'un niveau en pixels.
"""

from __future__ import annotations

import math

from orvyx.core.tilemap import properties_like, property_items

#: Propriété de la carte : les niveaux des coins.
RELIEF_KEY = "relief"
#: Propriété de la carte : la hauteur d'un niveau à l'écran (pixels).
STEP_KEY = "relief_step"
#: Chiffres d'un niveau dans la propriété ``relief``.
DIGITS = "0123456789abcdefghijklmnopqrstuvwxyz"
#: Niveau le plus haut.
MAX_LEVEL = len(DIGITS) - 1
#: Écart de niveaux le plus grand entre deux coins voisins.
MAX_DIFF = 1
#: Force de l'éclairage des pentes (voir :meth:`Relief.shade`) : celles
#: tournées vers la lumière, et celles qui lui tournent le dos (plus marquées :
#: éclaircir une herbe déjà claire la brûle).
SHADE_STRENGTH = (1.4, 2.8)
#: Lumière la plus faible et la plus forte d'une pente.
SHADE_RANGE = (0.45, 1.28)

Point = tuple[float, float]


def default_step(tile_height: float) -> int:
    """Hauteur d'un niveau pour des cases de ``tile_height`` pixels : un quart de case."""
    return max(1, round(float(tile_height) / 4))


class Relief:
    """Les niveaux des coins d'une carte de ``columns`` × ``rows`` cases.

    Le coin ``(i, j)`` est le sommet du haut du losange de la case ``(i, j)``
    (il y a ``columns + 1`` × ``rows + 1`` coins). La case ``(i, j)`` a pour
    coins ``(i, j)`` en haut, ``(i + 1, j)`` à droite, ``(i + 1, j + 1)`` en
    bas et ``(i, j + 1)`` à gauche.

    Attributes:
        columns: cases en largeur.
        rows: cases en hauteur.
        step: hauteur d'un niveau à l'écran (pixels).
        cell: côté d'une case dans l'espace de la carte (``tile_height``).
    """

    def __init__(self, columns: int, rows: int, step: float, cell: float,
                 levels: list[list[int]] | None = None) -> None:
        self.columns, self.rows = int(columns), int(rows)
        self.step, self.cell = float(step), float(cell)
        self._levels = [[0] * (self.columns + 1) for _ in range(self.rows + 1)]
        self._memo: dict[tuple, object] = {}     # lumière et hauteurs des cases, vidé au modelage
        for j, row in enumerate((levels or [])[:self.rows + 1]):
            for i, value in enumerate(row[:self.columns + 1]):
                self._levels[j][i] = max(0, min(MAX_LEVEL, int(value)))

    # --- carte ----------------------------------------------------------------

    @classmethod
    def of(cls, document, create: bool = False) -> Relief | None:
        """Le relief de la carte ``document`` ; ``None`` si elle n'en a pas
        (ou un relief plat si ``create``). Un relief plus petit que la carte
        (carte agrandie) est complété par la plaine."""
        props = dict(property_items(getattr(document, "properties", {})))
        text = props.get(RELIEF_KEY)
        if not text and not create:
            return None
        try:
            step = float(props.get(STEP_KEY) or 0) or default_step(document.tile_height)
        except (TypeError, ValueError):
            step = default_step(document.tile_height)
        levels = [[DIGITS.index(c) if c in DIGITS else 0 for c in row.strip().lower()]
                  for row in str(text or "").split(",")]
        return cls(document.width, document.height, step, float(document.tile_height), levels)

    def write(self, document) -> None:
        """Range le relief dans les propriétés de ``document`` (les retire s'il est plat)."""
        items = [(k, v) for k, v in property_items(document.properties)
                 if k not in (RELIEF_KEY, STEP_KEY)]
        if not self.flat:
            items += [(RELIEF_KEY, self.text()), (STEP_KEY, int(round(self.step)))]
        document.properties = properties_like(document.properties, items)

    def text(self) -> str:
        """Les niveaux, comme dans la propriété ``relief``."""
        return ",".join("".join(DIGITS[v] for v in row) for row in self._levels)

    def copy(self) -> Relief:
        """Une copie indépendante."""
        return Relief(self.columns, self.rows, self.step, self.cell, self._levels)

    # --- niveaux ---------------------------------------------------------------

    @property
    def flat(self) -> bool:
        """Tous les coins sont-ils au niveau 0 ?"""
        return not any(any(row) for row in self._levels)

    @property
    def top(self) -> int:
        """Niveau le plus haut de la carte."""
        return max(max(row) for row in self._levels)

    def inside(self, i: int, j: int) -> bool:
        """Le coin ``(i, j)`` existe-t-il ?"""
        return 0 <= i <= self.columns and 0 <= j <= self.rows

    def level(self, i: int, j: int) -> int:
        """Niveau du coin ``(i, j)`` (le coin le plus proche hors de la carte)."""
        i = max(0, min(self.columns, int(i)))
        j = max(0, min(self.rows, int(j)))
        return self._levels[j][i]

    def set_level(self, i: int, j: int, value: int) -> None:
        """Met le coin ``(i, j)`` au niveau ``value`` (sans toucher aux voisins)."""
        if self.inside(i, j):
            self._levels[j][i] = max(0, min(MAX_LEVEL, int(value)))
            self._memo.clear()

    def levels(self) -> list[list[int]]:
        """Copie des niveaux, par rangée de coins."""
        return [list(row) for row in self._levels]

    def cell_levels(self, i: int, j: int) -> tuple[int, int, int, int]:
        """Niveaux des coins de la case ``(i, j)`` : haut, droite, bas, gauche."""
        return (self.level(i, j), self.level(i + 1, j), self.level(i + 1, j + 1),
                self.level(i, j + 1))

    def cell_heights(self, i: int, j: int) -> tuple[float, float, float, float]:
        """Hauteurs à l'écran (pixels) des coins de la case ``(i, j)`` : haut, droite, bas, gauche."""
        return self._cached(("heights", i, j),
                            lambda: tuple(v * self.step for v in self.cell_levels(i, j)))

    def sloped(self, i: int, j: int) -> bool:
        """La case ``(i, j)`` est-elle en pente (ses coins pas tous au même niveau) ?"""
        return len(set(self.cell_levels(i, j))) > 1

    def height(self, x: float, y: float) -> float:
        """Hauteur à l'écran (pixels) du sol au point ``(x, y)`` de l'espace de
        la carte : celles des coins de sa case, fondues (bilinéaire)."""
        u = max(0.0, min(float(self.columns), x / self.cell))
        v = max(0.0, min(float(self.rows), y / self.cell))
        i, j = min(self.columns - 1, int(u)), min(self.rows - 1, int(v))
        top, right, bottom, left = self.cell_heights(i, j)
        return bilinear(top, right, bottom, left, u - i, v - j)

    # --- lumière ---------------------------------------------------------------

    def gradient(self, i: int, j: int) -> Point:
        """Pente du sol au coin ``(i, j)`` : montée (pixels de hauteur par pixel
        de carte) le long de ``x`` et de ``y`` de la carte."""
        gx = (self.level(i + 1, j) - self.level(i - 1, j)) / 2.0
        gy = (self.level(i, j + 1) - self.level(i, j - 1)) / 2.0
        return gx * self.step / self.cell, gy * self.step / self.cell

    def _cached(self, key: tuple, make):
        if key not in self._memo:
            self._memo[key] = make()
        return self._memo[key]

    def shade(self, i: int, j: int) -> float:
        """Lumière du sol au coin ``(i, j)`` : 1 sur le plat, plus sur une pente
        tournée vers la lumière (elle vient du haut-gauche de l'écran : de
        ``-x`` de la carte), moins sur celle qui lui tourne le dos."""
        gx, gy = self.gradient(i, j)
        light = gx * 0.85 + gy * 0.3
        low, high = SHADE_RANGE
        strength = SHADE_STRENGTH[0] if light > 0 else SHADE_STRENGTH[1]
        return max(low, min(high, 1.0 + strength * light))

    def cell_shades(self, i: int, j: int) -> tuple[float, float, float, float]:
        """Lumière des coins de la case ``(i, j)`` : haut, droite, bas, gauche."""
        return self._cached(("shades", i, j), lambda: (
            self.shade(i, j), self.shade(i + 1, j), self.shade(i + 1, j + 1),
            self.shade(i, j + 1)))

    def lit(self, i: int, j: int) -> bool:
        """La case ``(i, j)`` a-t-elle une lumière qui n'est pas celle du plat ?"""
        return any(abs(s - 1.0) > 1e-3 for s in self.cell_shades(i, j))

    def warps(self, i: int, j: int) -> bool:
        """Une tuile du sol posée sur la case ``(i, j)`` est-elle déformée (case
        en pente, ou éclairée par une pente voisine) ?"""
        return self._cached(("warps", i, j), lambda: self.sloped(i, j) or self.lit(i, j))

    def tile_lift(self, i: int, j: int, sort: bool) -> float:
        """Hauteur (pixels) dont monter une tuile non déformée de la case
        ``(i, j)`` : le centre de sa case pour une tuile triée (un arbre, un
        mur), son coin pour une tuile du sol."""
        if sort:
            return self.height((i + 0.5) * self.cell, (j + 0.5) * self.cell)
        return self.cell_heights(i, j)[0]

    # --- modelage ----------------------------------------------------------------

    def raise_corner(self, i: int, j: int, delta: int) -> set[tuple[int, int]]:
        """Monte (``delta`` > 0) ou descend le coin ``(i, j)`` de ``delta``
        niveaux ; les voisins suivent pour que deux coins voisins ne diffèrent
        jamais de plus de :data:`MAX_DIFF`. Rend les coins changés."""
        if not self.inside(i, j) or not delta:
            return set()
        return self.set_corner(i, j, self.level(i, j) + int(delta))

    def set_corner(self, i: int, j: int, value: int) -> set[tuple[int, int]]:
        """Met le coin ``(i, j)`` au niveau ``value`` et entraîne ses voisins
        (voir :meth:`raise_corner`). Rend les coins changés."""
        if not self.inside(i, j):
            return set()
        value = max(0, min(MAX_LEVEL, int(value)))
        changed: set[tuple[int, int]] = set()
        up = value > self._levels[j][i]
        todo = [(i, j, value)]
        while todo:
            # Les voisins ne suivent que dans le sens du changement : un coin
            # monté n'est jamais redescendu par ceux qu'il a entraînés.
            ci, cj, goal = todo.pop()
            current = self._levels[cj][ci]
            if (goal <= current) if up else (goal >= current):
                continue
            self._levels[cj][ci] = goal
            self._memo.clear()
            changed.add((ci, cj))
            for di in (-1, 0, 1):
                for dj in (-1, 0, 1):
                    ni, nj = ci + di, cj + dj
                    if (di or dj) and self.inside(ni, nj):
                        near = self._levels[nj][ni]
                        if up and near < goal - MAX_DIFF:
                            todo.append((ni, nj, goal - MAX_DIFF))
                        elif not up and near > goal + MAX_DIFF:
                            todo.append((ni, nj, goal + MAX_DIFF))
        return changed

    def flatten(self, corners, value: int) -> set[tuple[int, int]]:
        """Met les coins ``corners`` au niveau ``value`` (un plateau) ; rend les coins changés."""
        changed: set[tuple[int, int]] = set()
        for i, j in corners:
            changed |= self.set_corner(i, j, value)
        return changed

    def smooth(self, corners) -> set[tuple[int, int]]:
        """Adoucit les coins ``corners`` : chacun prend la moyenne arrondie de
        ses voisins. Rend les coins changés."""
        goals = {}
        for i, j in corners:
            if not self.inside(i, j):
                continue
            around = [self.level(i + di, j + dj) for di in (-1, 0, 1) for dj in (-1, 0, 1)
                      if self.inside(i + di, j + dj)]
            goals[(i, j)] = round(sum(around) / len(around))
        changed: set[tuple[int, int]] = set()
        for (i, j), goal in goals.items():
            changed |= self.set_corner(i, j, goal)
        return changed

    def hill(self, ci: float, cj: float, radius: float, height: int) -> set[tuple[int, int]]:
        """Monte une colline ronde de ``height`` niveaux, centrée sur le coin
        ``(ci, cj)`` (fractionnaire), de ``radius`` cases de rayon ; ne
        descend aucun coin. Rend les coins changés."""
        changed: set[tuple[int, int]] = set()
        r = max(0.5, float(radius))
        for j in range(max(0, math.floor(cj - r)), min(self.rows, math.ceil(cj + r)) + 1):
            for i in range(max(0, math.floor(ci - r)), min(self.columns, math.ceil(ci + r)) + 1):
                d = math.hypot(i - ci, j - cj) / r
                if d >= 1.0:
                    continue
                goal = round(height * (0.5 + 0.5 * math.cos(math.pi * d)))
                if goal > self._levels[j][i]:
                    changed |= self.set_corner(i, j, goal)
        return changed


def bilinear(top: float, right: float, bottom: float, left: float, u: float, v: float) -> float:
    """Valeur au point ``(u, v)`` d'une case (0 à 1 le long de ``x`` et de ``y``
    de la carte) dont les coins valent ``top``, ``right``, ``bottom``, ``left``."""
    return (top * (1 - u) * (1 - v) + right * u * (1 - v) + bottom * u * v
            + left * (1 - u) * v)


def corner_nearest(x: float, y: float, cell: float) -> tuple[int, int]:
    """Coin de la grille le plus proche du point ``(x, y)`` de l'espace de la carte."""
    return round(x / cell), round(y / cell)


class TileMesh:
    """Maillage d'une image de tuile posée sur une case en pente.

    L'image est découpée en ``segments`` × ``segments`` petits quadrilatères ;
    chaque sommet monte de la hauteur du sol sous lui (celle des coins de la
    case, fondue ; hors du losange, celle de son bord) et prend la lumière du
    sol. Tout est à l'écran, y vers le bas.

    Attributes:
        points: sommets ``(x, y)`` à l'écran.
        uvs: place de chaque sommet dans l'image (0 à 1 depuis le coin haut-gauche).
        shades: lumière de chaque sommet.
        triangles: indices des sommets, trois par triangle.
    """

    def __init__(self, rect: tuple[float, float, float, float], top: Point, half: Point,
                 heights: tuple[float, float, float, float],
                 shades: tuple[float, float, float, float], segments: int = 8) -> None:
        x0, y0, w, h = rect
        tx, ty = top
        hw, hh = half
        n = max(1, int(segments))
        self.points: list[Point] = []
        self.uvs: list[Point] = []
        self.shades: list[float] = []
        for row in range(n + 1):
            fy = row / n
            for col in range(n + 1):
                fx = col / n
                px, py = x0 + fx * w, y0 + fy * h
                u, v = cell_uv(px - tx, py - ty, hw, hh)
                self.points.append((px, py - bilinear(*heights, u, v)))
                self.uvs.append((fx, fy))
                self.shades.append(bilinear(*shades, u, v))
        self.triangles: list[int] = []
        for row in range(n):
            for col in range(n):
                a = row * (n + 1) + col
                b, c, d = a + 1, a + n + 2, a + n + 1
                self.triangles += [a, b, c, a, c, d]


def cell_uv(dx: float, dy: float, half_w: float, half_h: float) -> Point:
    """Place ``(u, v)`` (0 à 1, bornée) dans une case d'un point de l'écran à
    ``(dx, dy)`` du sommet du haut de son losange (demi-largeur ``half_w``,
    demi-hauteur ``half_h``)."""
    a, b = dx / half_w, dy / half_h
    u, v = (a + b) / 2.0, (b - a) / 2.0
    return max(0.0, min(1.0, u)), max(0.0, min(1.0, v))


def warp_tile(image, tile_size: Point, heights: tuple[float, float, float, float],
              shades: tuple[float, float, float, float], grid: int = 8):
    """Image (PIL, RGBA) d'une tuile posée sur une case en pente, pour les
    éditeurs : chaque point monte de la hauteur du sol sous lui et prend sa
    lumière, comme :class:`TileMesh` dans le jeu.

    Args:
        image: l'image de la tuile, calée comme dans Tiled : son bas sur le bas
            du losange, centrée sur lui.
        tile_size: ``(tile_width, tile_height)`` de la carte.
        heights: hauteurs (pixels) des coins de la case : haut, droite, bas, gauche.
        shades: lumière des coins.
        grid: pas (pixels) du maillage.

    Returns:
        ``(image, montée)`` : l'image déformée, plus haute que l'originale de
        l'écart des hauteurs, à dessiner ``montée`` pixels plus haut que
        l'originale.
    """
    from PIL import Image

    image = image.convert("RGBA")
    w, h = image.size
    tw, th = tile_size
    top, half = (w / 2.0, h - th), (tw / 2.0, th / 2.0)
    high = max(heights)
    extra = math.ceil(high - min(heights))
    out_h = h + extra

    def ground(x: float, y: float) -> tuple[float, float]:
        u, v = cell_uv(x - top[0], y - top[1], *half)
        return bilinear(*heights, u, v), bilinear(*shades, u, v)

    def source_y(x: float, out_y: float) -> float:
        # Le point de l'image source dont l'image tombe à out_y : y - hauteur + high.
        y = out_y
        for _ in range(8):
            y = out_y + ground(x, y)[0] - high
        return y

    xs = list(range(0, w, grid)) + [w]
    ys = list(range(0, out_h, grid)) + [out_h]
    src = {(x, y): (x, source_y(x, y)) for x in xs for y in ys}
    mesh = []
    for a, b in zip(xs, xs[1:]):
        for c, d in zip(ys, ys[1:]):
            (x0, y0), (x1, y1) = src[(a, c)], src[(a, d)]
            (x2, y2), (x3, y3) = src[(b, d)], src[(b, c)]
            mesh.append(((a, c, b, d), (x0, y0, x1, y1, x2, y2, x3, y3)))
    warped = image.transform((w, out_h), Image.Transform.MESH, mesh, Image.Resampling.BILINEAR)
    # La lumière : une petite carte, agrandie, qui multiplie les couleurs (128 = 1).
    light = Image.new("L", (len(xs), len(ys)))
    light.putdata([max(0, min(255, round(ground(x, src[(x, y)][1])[1] * 128)))
                   for y in ys for x in xs])
    light = light.resize((w, out_h), Image.Resampling.BILINEAR)
    from PIL import ImageChops
    r, g, b, a = warped.split()
    double = [min(255, 2 * v) for v in range(256)]
    r, g, b = (ImageChops.multiply(band, light).point(double) for band in (r, g, b))
    return Image.merge("RGBA", (r, g, b, a)), high
