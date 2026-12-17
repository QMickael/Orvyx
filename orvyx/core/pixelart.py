"""Pixel art dessiné par le code : palettes, ombrage, bruit, tramage, contours.

Outils communs aux images des modèles de projet et des exemples d'Orvyx, pour
qu'elles partagent un même style :

- **dégradés** (:func:`ramp`) : d'une couleur, une suite de teintes du plus
  sombre au plus clair ; les ombres tirent vers le bleu violacé, les lumières
  vers le jaune, comme en peinture, au lieu d'un simple assombrissement ;
- **ombrage** : une lumière vient d'en haut à gauche (:data:`LIGHT`) ; une
  forme donne sa normale, :func:`lit` en tire un éclairement de 0 à 1 et
  :meth:`Canvas.ramp_pixel` le pose en tramant entre deux teintes ;
- **bruit** (:func:`noise`, :func:`fbm`) : textures déterministes, périodiques
  au besoin (des tuiles qui se raccordent) ;
- **contours** (:meth:`Canvas.outline`) : un trait sombre de la couleur
  voisine, pas un noir uniforme ;
- **isométrique** (:func:`iso_point`, :meth:`Canvas.iso_box`) : volumes vus
  de trois quarts, face gauche éclairée, face droite dans l'ombre.

Les images sont des :class:`PIL.Image.Image` RGBA ; rien ici ne dépend de Qt
ni d'OpenGL.
"""

from __future__ import annotations

import colorsys
import math
from collections.abc import Callable, Sequence
from pathlib import Path

from PIL import Image

RGB = tuple[int, int, int]
RGBA = tuple[int, int, int, int]
Point = tuple[float, float]
#: Ce qu'on peint : une couleur, ou une fonction ``(x, y) → couleur`` (``None`` : rien).
Paint = RGB | RGBA | Callable[[int, int], "RGB | RGBA | None"]

CLEAR: RGBA = (0, 0, 0, 0)
#: Direction de la lumière (vers la source) : en haut à gauche, un peu devant.
LIGHT = (-0.55, -0.65, 0.52)
#: Matrice de Bayer 4 × 4 (tramage ordonné).
BAYER = ((0, 8, 2, 10), (12, 4, 14, 6), (3, 11, 1, 9), (15, 7, 13, 5))


# ── Couleurs ─────────────────────────────────────────────────────────────────

def hex_rgb(text: str) -> RGB:
    """``"#rrggbb"`` → ``(r, g, b)``."""
    text = text.lstrip("#")
    return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)


def _clamp(v: float) -> int:
    return max(0, min(255, round(v)))


def mix(a: Sequence[int], b: Sequence[int], t: float) -> RGB:
    """Couleur entre ``a`` (t = 0) et ``b`` (t = 1)."""
    return tuple(_clamp(x + (y - x) * t) for x, y in zip(a[:3], b[:3]))  # type: ignore[return-value]


def shade(color: Sequence[int], k: float) -> RGB:
    """``color`` éclaircie (k > 1) ou assombrie (k < 1), avec décalage de teinte
    (voir :func:`shift`)."""
    return shift(color, (k - 1.0))


def shift(color: Sequence[int], amount: float) -> RGB:
    """Couleur éclairée (``amount`` > 0) ou ombrée (< 0) à la façon d'un peintre :
    l'ombre bleuit et se sature, la lumière jaunit et se désature un peu."""
    r, g, b = (c / 255 for c in color[:3])
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    if amount >= 0:
        target = 50 / 360                                  # jaune chaud
        h = _toward_hue(h, target, min(1.0, amount) * 0.18 * (1 if s > 0.08 else 0))
        s = max(0.0, s * (1 - 0.25 * min(1.0, amount)))
        v = min(1.0, v + (1 - v) * min(1.0, amount) * 0.9 + 0.12 * amount)
    else:
        a = min(1.0, -amount)
        target = 250 / 360                                 # bleu violacé
        h = _toward_hue(h, target, a * 0.22 * (1 if s > 0.08 else 0.5))
        s = min(1.0, s + (1 - s) * a * 0.22 + (0.12 * a if s < 0.08 else 0.0))
        v = v * (1 - 0.72 * a)
    r, g, b = colorsys.hsv_to_rgb(h % 1.0, s, v)
    return _clamp(r * 255), _clamp(g * 255), _clamp(b * 255)


def _toward_hue(h: float, target: float, t: float) -> float:
    d = (target - h + 0.5) % 1.0 - 0.5
    return h + d * t


def ramp(base: Sequence[int] | str, steps: int = 6, dark: float = 0.85,
         light: float = 0.55) -> list[RGB]:
    """Dégradé de ``steps`` couleurs, du plus sombre au plus clair ; ``base``
    est vers le milieu (un peu au-dessus)."""
    if isinstance(base, str):
        base = hex_rgb(base)
    mid = (steps - 1) * 0.55
    out = []
    for i in range(steps):
        if i < mid:
            out.append(shift(base, -dark * (mid - i) / mid))
        else:
            out.append(shift(base, light * (i - mid) / max(1e-6, steps - 1 - mid)))
    return out


def lit(nx: float, ny: float, nz: float, ambient: float = 0.28) -> float:
    """Éclairement (0 à 1) d'une surface de normale ``(nx, ny, nz)`` (y vers le
    bas de l'image, z vers l'œil) par :data:`LIGHT`."""
    length = math.sqrt(nx * nx + ny * ny + nz * nz) or 1.0
    lx, ly, lz = LIGHT
    ll = math.sqrt(lx * lx + ly * ly + lz * lz)
    d = (nx * lx + ny * ly + nz * lz) / (length * ll)
    return max(0.0, min(1.0, ambient + (1 - ambient) * max(0.0, d)))


#: Largeur de la bande tramée entre deux teintes (0 : aplats, 0,5 : tout tramé).
DITHER_BAND = 0.14


def dither(level: float, x: int, y: int, levels: int, band: float = DITHER_BAND) -> int:
    """Indice (0 à ``levels`` - 1) d'une teinte pour l'éclairement ``level``
    (0 à 1) : des aplats, tramés seulement près de la limite entre deux teintes."""
    f = max(0.0, min(1.0, level)) * (levels - 1)
    i = int(f)
    if i >= levels - 1:
        return levels - 1
    t = f - i
    if band <= 0 or t < 0.5 - band:
        return i if t < 0.5 else i + 1
    if t > 0.5 + band:
        return i + 1
    t = (t - (0.5 - band)) / (2 * band)
    return i + 1 if t > (BAYER[y % 4][x % 4] + 0.5) / 16 else i


# ── Bruit ────────────────────────────────────────────────────────────────────

def hash01(x: int, y: int, seed: int = 0) -> float:
    """Nombre pseudo-aléatoire de 0 à 1, toujours le même pour ``(x, y, seed)``."""
    n = (x * 374761393 + y * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFFFF) / 0xFFFFFF


def noise(x: float, y: float, seed: int = 0, period: int | None = None) -> float:
    """Bruit de valeur lissé (0 à 1) ; ``period`` : il se répète tous les
    ``period`` en x et en y (une tuile qui se raccorde à elle-même)."""
    x0, y0 = math.floor(x), math.floor(y)
    fx, fy = x - x0, y - y0
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)

    def h(i: int, j: int) -> float:
        if period:
            i, j = i % period, j % period
        return hash01(i, j, seed)

    a, b = h(x0, y0), h(x0 + 1, y0)
    c, d = h(x0, y0 + 1), h(x0 + 1, y0 + 1)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def fbm(x: float, y: float, octaves: int = 3, seed: int = 0, period: int | None = None) -> float:
    """Somme de bruits de plus en plus fins (0 à 1)."""
    total, amp, norm, f = 0.0, 1.0, 0.0, 1
    for o in range(octaves):
        total += amp * noise(x * f, y * f, seed + o * 17, period * f if period else None)
        norm += amp
        amp *= 0.5
        f *= 2
    return total / norm


# ── Isométrique ──────────────────────────────────────────────────────────────

def iso_point(ox: float, oy: float, cells: float = 1.0, tw: int = 64,
              th: int = 32) -> Callable[..., Point]:
    """Point de l'image d'un objet d'emprise ``cells`` × ``cells`` cases de
    ``tw`` × ``th`` dont le coin avant (u = v = ``cells``) est en ``(ox, oy)`` :
    ``point(u, v, z)``, z vers le haut."""
    def point(u: float, v: float, z: float = 0.0) -> Point:
        return ox + (u - v) * tw / 2, oy - (2 * cells - u - v) * th / 2 - z
    return point


def iso_uv(lx: float, ly: float, tw: int = 64, th: int = 32) -> tuple[float, float]:
    """Coordonnées ``(u, v)`` (0 à 1 dans le losange) du pixel ``(lx, ly)``
    d'une tuile ``tw`` × ``th`` dont le losange touche le haut de l'image."""
    u = (lx + 0.5 - tw / 2) / tw + (ly + 0.5) / th
    v = (ly + 0.5) / th - (lx + 0.5 - tw / 2) / tw
    return u, v


# ── Toile ────────────────────────────────────────────────────────────────────

class Canvas:
    """Une image RGBA où l'on peint pixel par pixel.

    Attributes:
        image: l'image PIL.
        w: largeur.
        h: hauteur.
    """

    def __init__(self, width: int, height: int) -> None:
        self.image = Image.new("RGBA", (width, height), CLEAR)
        self.w, self.h = width, height
        self._px = self.image.load()

    @classmethod
    def open(cls, path: str | Path) -> Canvas:
        """Toile à partir d'une image existante."""
        image = Image.open(path).convert("RGBA")
        canvas = cls(*image.size)
        canvas.image.paste(image)
        return canvas

    # --- pixels ------------------------------------------------------------

    def get(self, x: int, y: int) -> RGBA:
        """Couleur du pixel ``(x, y)`` ; transparent hors de l'image."""
        if 0 <= x < self.w and 0 <= y < self.h:
            return self._px[x, y]
        return CLEAR

    def set(self, x: int, y: int, color: Sequence[int] | None, alpha: float = 1.0) -> None:
        """Pose ``color`` en ``(x, y)`` ; ``alpha`` < 1 : mélangée à ce qui y est."""
        if color is None or not (0 <= x < self.w and 0 <= y < self.h):
            return
        a = (color[3] / 255 if len(color) > 3 else 1.0) * alpha
        if a <= 0:
            return
        if a >= 1:
            self._px[x, y] = (*color[:3], 255)
            return
        old = self._px[x, y]
        if old[3] == 0:
            self._px[x, y] = (*color[:3], round(255 * a))
            return
        self._px[x, y] = (*mix(old, color, a), max(old[3], round(255 * a)))

    def opaque(self, x: int, y: int) -> bool:
        """Le pixel ``(x, y)`` est-il peint ?"""
        return self.get(x, y)[3] > 0

    def _paint(self, paint: Paint, x: int, y: int):
        return paint(x, y) if callable(paint) else paint

    def ramp_pixel(self, x: int, y: int, colors: Sequence[RGB], level: float) -> None:
        """Pose la teinte de ``colors`` qui correspond à l'éclairement ``level``, tramée."""
        self.set(x, y, colors[dither(level, x, y, len(colors))])

    # --- formes ------------------------------------------------------------

    def rect(self, x0: float, y0: float, x1: float, y1: float, paint: Paint) -> None:
        """Remplit le rectangle ``[x0, x1[ × [y0, y1[``."""
        for y in range(max(0, math.floor(y0)), min(self.h, math.ceil(y1))):
            for x in range(max(0, math.floor(x0)), min(self.w, math.ceil(x1))):
                self.set(x, y, self._paint(paint, x, y))

    def poly(self, points: Sequence[Point], paint: Paint) -> None:
        """Remplit un polygone (centre des pixels dedans)."""
        ys = [p[1] for p in points]
        edges = list(zip(points, list(points[1:]) + [points[0]]))
        for y in range(max(0, math.floor(min(ys))), min(self.h, math.ceil(max(ys)) + 1)):
            py = y + 0.5
            crossings = sorted(ax + (py - ay) * (bx - ax) / (by - ay)
                               for (ax, ay), (bx, by) in edges if (ay > py) != (by > py))
            for a, b in zip(crossings[0::2], crossings[1::2]):
                for x in range(max(0, math.ceil(a - 0.5)), min(self.w, math.ceil(b - 0.5))):
                    self.set(x, y, self._paint(paint, x, y))

    def ellipse(self, cx: float, cy: float, rx: float, ry: float, paint: Paint) -> None:
        """Remplit une ellipse."""
        for y in range(max(0, math.floor(cy - ry)), min(self.h, math.ceil(cy + ry) + 1)):
            for x in range(max(0, math.floor(cx - rx)), min(self.w, math.ceil(cx + rx) + 1)):
                if ((x + 0.5 - cx) / rx) ** 2 + ((y + 0.5 - cy) / ry) ** 2 <= 1:
                    self.set(x, y, self._paint(paint, x, y))

    def sphere(self, cx: float, cy: float, rx: float, ry: float, colors: Sequence[RGB],
               *, bias: float = 0.0, texture: Callable[[int, int], float] | None = None,
               only_empty: bool = False) -> None:
        """Une boule ombrée (feuillage, rocher, tête) : éclairée en haut à
        gauche ; ``texture(x, y)`` ajoute un relief (-1 à 1)."""
        for y in range(max(0, math.floor(cy - ry)), min(self.h, math.ceil(cy + ry) + 1)):
            for x in range(max(0, math.floor(cx - rx)), min(self.w, math.ceil(cx + rx) + 1)):
                dx, dy = (x + 0.5 - cx) / rx, (y + 0.5 - cy) / ry
                d = dx * dx + dy * dy
                if d > 1 or (only_empty and self.opaque(x, y)):
                    continue
                level = lit(dx, dy, math.sqrt(max(0.0, 1 - d))) + bias
                if texture is not None:
                    level += texture(x, y) * 0.22
                self.ramp_pixel(x, y, colors, level)

    def line(self, x0: float, y0: float, x1: float, y1: float, paint: Paint) -> None:
        """Trait d'un pixel d'épaisseur."""
        n = max(1, round(max(abs(x1 - x0), abs(y1 - y0))))
        for k in range(n + 1):
            x = round(x0 + (x1 - x0) * k / n - 0.5)
            y = round(y0 + (y1 - y0) * k / n - 0.5)
            self.set(x, y, self._paint(paint, x, y))

    # --- isométrique -------------------------------------------------------

    def iso_box(self, point: Callable[..., Point], u0: float, u1: float, v0: float, v1: float,
                z0: float, z1: float, colors: Sequence[RGB], *,
                top: Paint | None = None, left: Paint | None = None,
                right: Paint | None = None, levels: tuple[float, float, float] = (1.0, 0.6, 0.4)
                ) -> None:
        """Pavé vu en isométrique : dessus, face avant gauche (éclairée), face
        avant droite (ombre) ; teintes tirées de ``colors`` selon ``levels``
        (dessus, gauche, droite), sauf peinture donnée."""
        def pick(level):                                 # faces planes : aplats, sans trame
            return lambda x, y: colors[dither(level, x, y, len(colors), band=0)]
        t, lft, rgt = (pick(lv) for lv in levels)
        self.poly([point(u0, v1, z0), point(u1, v1, z0), point(u1, v1, z1), point(u0, v1, z1)],
                  left or lft)
        self.poly([point(u1, v0, z0), point(u1, v1, z0), point(u1, v1, z1), point(u1, v0, z1)],
                  right or rgt)
        self.poly([point(u0, v0, z1), point(u1, v0, z1), point(u1, v1, z1), point(u0, v1, z1)],
                  top or t)

    # --- finitions ---------------------------------------------------------

    def outline(self, darken: float = 0.62, *, color: Sequence[int] | None = None,
                diagonal: bool = False) -> None:
        """Trait autour des formes : chaque pixel vide qui touche une forme
        prend la couleur voisine, très assombrie (ou ``color``)."""
        steps = [(1, 0), (-1, 0), (0, 1), (0, -1)]
        if diagonal:
            steps += [(1, 1), (-1, -1), (1, -1), (-1, 1)]
        found = []
        for y in range(self.h):
            for x in range(self.w):
                if self._px[x, y][3] > 0:
                    continue
                for dx, dy in steps:
                    n = self.get(x + dx, y + dy)
                    if n[3] > 160:
                        found.append((x, y, n))
                        break
        for x, y, n in found:
            self._px[x, y] = (*(color[:3] if color is not None else shift(n, -darken)), 255)

    def inner_edge(self, amount: float = 0.35, side: str = "bottom-right") -> None:
        """Assombrit le bord intérieur d'une forme du côté opposé à la lumière
        (ou l'éclaircit, ``amount`` < 0) : du volume à bon compte."""
        dx, dy = (1, 1) if side == "bottom-right" else (-1, -1)
        changes = []
        for y in range(self.h):
            for x in range(self.w):
                p = self._px[x, y]
                if p[3] == 0:
                    continue
                if self.get(x + dx, y)[3] == 0 or self.get(x, y + dy)[3] == 0:
                    changes.append((x, y, shift(p, -amount) if amount > 0 else shift(p, -amount)))
        for x, y, c in changes:
            self._px[x, y] = (*c, self._px[x, y][3])

    def paste(self, other: Canvas | Image.Image, x: int, y: int) -> None:
        """Pose ``other`` par-dessus, son coin haut-gauche en ``(x, y)``."""
        image = other.image if isinstance(other, Canvas) else other
        self.image.alpha_composite(image, (int(x), int(y)))
        self._px = self.image.load()

    def mirrored(self) -> Canvas:
        """Copie retournée de gauche à droite."""
        copy = Canvas(self.w, self.h)
        copy.image.paste(self.image.transpose(Image.Transpose.FLIP_LEFT_RIGHT))
        copy._px = copy.image.load()
        return copy

    def save(self, path: str | Path) -> Path:
        """Écrit l'image en PNG (dossiers créés au besoin)."""
        path = Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        self.image.save(path, optimize=True)
        return path


def sheet(frames: Sequence[Sequence[Canvas]]) -> Canvas:
    """Planche d'animation : ``frames[ligne][colonne]``, toutes de même taille."""
    fw, fh = frames[0][0].w, frames[0][0].h
    out = Canvas(fw * max(len(row) for row in frames), fh * len(frames))
    for r, row in enumerate(frames):
        for c, frame in enumerate(row):
            out.paste(frame, c * fw, r * fh)
    return out


# ── Police pixel (logos) ─────────────────────────────────────────────────────

#: Lettres de 5 × 7 pixels (``#`` : plein), pour les titres et les logos.
FONT: dict[str, tuple[str, ...]] = {
    "A": (".###.", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "B": ("####.", "#...#", "#...#", "####.", "#...#", "#...#", "####."),
    "C": (".###.", "#...#", "#....", "#....", "#....", "#...#", ".###."),
    "D": ("####.", "#...#", "#...#", "#...#", "#...#", "#...#", "####."),
    "E": ("#####", "#....", "#....", "####.", "#....", "#....", "#####"),
    "F": ("#####", "#....", "#....", "####.", "#....", "#....", "#...."),
    "G": (".###.", "#...#", "#....", "#.###", "#...#", "#...#", ".####"),
    "H": ("#...#", "#...#", "#...#", "#####", "#...#", "#...#", "#...#"),
    "I": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "#####"),
    "J": ("..###", "...#.", "...#.", "...#.", "#..#.", "#..#.", ".##.."),
    "K": ("#...#", "#..#.", "#.#..", "##...", "#.#..", "#..#.", "#...#"),
    "L": ("#....", "#....", "#....", "#....", "#....", "#....", "#####"),
    "M": ("#...#", "##.##", "#.#.#", "#.#.#", "#...#", "#...#", "#...#"),
    "N": ("#...#", "##..#", "#.#.#", "#..##", "#...#", "#...#", "#...#"),
    "O": (".###.", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "P": ("####.", "#...#", "#...#", "####.", "#....", "#....", "#...."),
    "Q": (".###.", "#...#", "#...#", "#...#", "#.#.#", "#..#.", ".##.#"),
    "R": ("####.", "#...#", "#...#", "####.", "#.#..", "#..#.", "#...#"),
    "S": (".####", "#....", "#....", ".###.", "....#", "....#", "####."),
    "T": ("#####", "..#..", "..#..", "..#..", "..#..", "..#..", "..#.."),
    "U": ("#...#", "#...#", "#...#", "#...#", "#...#", "#...#", ".###."),
    "V": ("#...#", "#...#", "#...#", "#...#", "#...#", ".#.#.", "..#.."),
    "W": ("#...#", "#...#", "#...#", "#.#.#", "#.#.#", "##.##", "#...#"),
    "X": ("#...#", "#...#", ".#.#.", "..#..", ".#.#.", "#...#", "#...#"),
    "Y": ("#...#", "#...#", ".#.#.", "..#..", "..#..", "..#..", "..#.."),
    "Z": ("#####", "....#", "...#.", "..#..", ".#...", "#....", "#####"),
    "0": (".###.", "#..##", "#.#.#", "#.#.#", "##..#", "#...#", ".###."),
    "1": ("..#..", ".##..", "..#..", "..#..", "..#..", "..#..", ".###."),
    "2": (".###.", "#...#", "....#", "...#.", "..#..", ".#...", "#####"),
    "!": ("..#..", "..#..", "..#..", "..#..", "..#..", ".....", "..#.."),
    "'": ("..#..", "..#..", ".#...", ".....", ".....", ".....", "....."),
    "-": (".....", ".....", ".....", ".###.", ".....", ".....", "....."),
    " ": (".....",) * 7,
}
#: Lettres accentuées : la lettre, et son accent (ligne au-dessus).
ACCENTS = {"É": ("E", "..##."), "È": ("E", ".##.."), "À": ("A", ".##.."), "Ç": ("C", None)}


def text_width(text: str, scale: int = 1, spacing: int = 1) -> int:
    """Largeur en pixels de ``text`` écrit avec :data:`FONT`."""
    return max(0, len(text) * (5 + spacing) - spacing) * scale


def draw_text(canvas: Canvas, text: str, x: int, y: int, colors: Sequence[RGB], *,
              scale: int = 1, spacing: int = 1, outline: Sequence[int] | None = (24, 18, 30),
              shadow: int = 1) -> None:
    """Écrit ``text`` (majuscules de :data:`FONT`) en ``(x, y)`` : chaque pixel
    de la police devient un carré de ``scale`` pixels, éclairé en haut
    (``colors`` : dégradé, du sombre au clair), avec un contour et une ombre portée."""
    layer = Canvas(canvas.w, canvas.h)
    height = 7 * scale
    for k, ch in enumerate(text.upper()):
        accent = None
        if ch in ACCENTS:
            ch, accent = ACCENTS[ch]
        rows = FONT.get(ch, FONT[" "])
        ox = x + k * (5 + spacing) * scale
        if accent:
            for c, mark in enumerate(accent):
                if mark == "#":
                    layer.rect(ox + c * scale, y - 2 * scale, ox + (c + 1) * scale, y - scale,
                               colors[-1])
        for r, row in enumerate(rows):
            for c, mark in enumerate(row):
                if mark != "#":
                    continue
                for dy in range(scale):
                    for dx in range(scale):
                        level = 1.0 - (r * scale + dy) / height * 0.85
                        if dy == 0 and (r == 0 or rows[r - 1][c] != "#"):
                            level = 1.0                      # arête éclairée
                        layer.set(ox + c * scale + dx, y + r * scale + dy,
                                  colors[dither(level, dx, dy, len(colors), band=0)])
    if outline is not None:
        layer.outline(color=outline, diagonal=True)
    if shadow:
        shade_layer = Canvas(canvas.w, canvas.h)
        for yy in range(layer.h):
            for xx in range(layer.w):
                if layer.opaque(xx, yy):
                    shade_layer.set(xx + shadow, yy + shadow, (10, 8, 20, 170))
        canvas.paste(shade_layer, 0, 0)
    canvas.paste(layer, 0, 0)


def logo(text: str, base: str | Sequence[int], *, scale: int = 4,
         outline: Sequence[int] = (30, 20, 34), shadow: int = 2, steps: int = 6) -> Canvas:
    """Logo d'un jeu : ``text`` en lettres de :data:`FONT` agrandies ``scale``
    fois, dégradé de ``base`` (éclairé en haut), contour et ombre portée."""
    width = text_width(text, scale) + 4 + shadow
    canvas = Canvas(width, 7 * scale + 4 + shadow + (2 * scale if set(text) & set(ACCENTS) else 0))
    top = 2 + (2 * scale if set(text) & set(ACCENTS) else 0)
    draw_text(canvas, text, 2, top, ramp(base, steps), scale=scale, outline=outline,
              shadow=shadow)
    return canvas
