"""Découpe automatique d'une planche dont les images ne sont pas sur une
grille régulière (pur Python et PIL, sans Qt).

Une **figure** est un groupe de pixels qui se touchent (à ``gap`` pixels
près : l'arc écarté d'un archer reste avec lui) sur le **fond** de la
planche : la transparence, sinon les couleurs du bord de la planche (à
``tolerance`` près ; un fond texturé, de l'herbe, en a plusieurs ; ce fond
devient transparent). Les figures sont rangées en
**lignes** (celles qui se chevauchent en hauteur), de gauche à droite.

:func:`regular_sheet` en fait une planche régulière : une case de la taille
de la plus grande figure, chaque figure en bas au milieu de sa case (les
pieds alignés d'une image à l'autre), une ligne de la planche par ligne de
figures.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from PIL import Image, ImageChops, ImageFilter

#: Écart de couleur au fond toléré (somme des écarts R, G, B).
TOLERANCE = 48
#: Pixels d'écart encore réunis dans une même figure.
GAP = 2
#: Plus petite figure gardée (pixels de côté) : en dessous, une poussière.
MIN_SIZE = 8
#: Une figure plus petite que cette part de la figure médiane est un éclat.
FRAGMENT = 0.35
_RUN = re.compile(rb"[^\x00]+")


@dataclass(frozen=True)
class Box:
    """Rectangle d'une figure : ``x0, y0`` inclus, ``x1, y1`` exclus."""

    x0: int
    y0: int
    x1: int
    y1: int

    @property
    def width(self) -> int:
        """Largeur, en pixels."""
        return self.x1 - self.x0

    @property
    def height(self) -> int:
        """Hauteur, en pixels."""
        return self.y1 - self.y0


#: Couleurs retenues du fond (un fond texturé, de l'herbe, en a plusieurs).
BACKGROUND_COLORS = 12
#: Épaisseur du bord de la planche où l'on relève le fond (pixels).
BORDER = 3


def background(image: Image.Image) -> list[tuple[int, int, int]]:
    """Couleurs du fond : aucune si un coin est transparent (fond
    transparent), sinon les plus fréquentes du bord de la planche (au plus
    :data:`BACKGROUND_COLORS`)."""
    rgba = image.convert("RGBA")
    w, h = rgba.size
    corners = [rgba.getpixel(p) for p in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1))]
    if any(c[3] < 128 for c in corners):
        return []
    b = max(1, min(BORDER, w // 4, h // 4))
    rgb = rgba.convert("RGB")
    strips = [rgb.crop((0, 0, w, b)), rgb.crop((0, h - b, w, h)),
              rgb.crop((0, 0, b, h)), rgb.crop((w - b, 0, w, h))]
    data = b"".join(strip.tobytes() for strip in strips)   # les pixels des bandes, à la suite
    border = Image.frombytes("RGB", (len(data) // 3, 1), data)
    palette = border.quantize(BACKGROUND_COLORS, method=Image.Quantize.MEDIANCUT)
    counts = sorted(palette.getcolors() or [], reverse=True)
    flat = palette.getpalette()
    return [tuple(flat[i * 3:i * 3 + 3]) for _count, i in counts]


def opaque(image: Image.Image, tolerance: int = TOLERANCE) -> Image.Image:
    """``image`` en RGBA, son fond (voir :func:`background`) rendu transparent :
    les pixels à moins de ``tolerance`` d'une de ses couleurs."""
    rgba = image.convert("RGBA")
    colors = background(rgba)
    if not colors:
        return rgba
    rgb = rgba.convert("RGB")
    near = Image.new("L", rgba.size, 0)
    for color in colors:
        r, g, b = ImageChops.difference(rgb, Image.new("RGB", rgba.size, color)).split()
        total = ImageChops.add(ImageChops.add(r, g), b)        # plafonné à 255 : suffit
        near = ImageChops.lighter(near, total.point(lambda v: 255 if v <= tolerance else 0))
    keep = ImageChops.invert(near)
    rgba.putalpha(ImageChops.multiply(rgba.getchannel("A"), keep))
    return rgba


def _mask(image: Image.Image) -> Image.Image:
    return image.getchannel("A").point(lambda v: 255 if v >= 32 else 0)


def find_figures(image: Image.Image, *, tolerance: int = TOLERANCE, gap: int = GAP,
                 min_size: int = MIN_SIZE, region: Box | None = None) -> list[Box]:
    """Rectangles des figures de ``image`` (voir le module), dans le désordre ;
    seulement dans ``region`` si elle est donnée (rectangles toujours en
    pixels de ``image``)."""
    if region is not None:
        part = image.crop((region.x0, region.y0, region.x1, region.y1))
        return [Box(b.x0 + region.x0, b.y0 + region.y0, b.x1 + region.x0, b.y1 + region.y0)
                for b in find_figures(part, tolerance=tolerance, gap=gap, min_size=min_size)]
    mask = _mask(opaque(image, tolerance))
    # Ouverture : les poussières (une fleur dans l'herbe du fond) disparaissent.
    mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.MaxFilter(3))
    grown = mask.filter(ImageFilter.MaxFilter(2 * gap + 1)) if gap > 0 else mask
    w, h = grown.size
    data = grown.tobytes()
    parent: list[int] = []
    boxes: list[list[int]] = []

    def find(i: int) -> int:
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    previous: list[tuple[int, int, int]] = []          # (début, fin, run) de la ligne d'avant
    for y in range(h):
        current = []
        row = data[y * w:(y + 1) * w]
        k = 0
        for match in _RUN.finditer(row):
            start, end = match.span()
            run = len(parent)
            parent.append(run)
            boxes.append([start, y, end, y + 1])
            while k < len(previous) and previous[k][1] < start:  # (8 voisins : fin ≥ début − 1)
                k += 1
            j = k
            while j < len(previous) and previous[j][0] <= end:
                a, b = find(previous[j][2]), find(run)
                if a != b:
                    parent[b] = a
                j += 1
            current.append((start, end, run))
        previous = current
    merged: dict[int, list[int]] = {}
    for run, (x0, y0, x1, y1) in enumerate(boxes):
        root = find(run)
        box = merged.get(root)
        if box is None:
            merged[root] = [x0, y0, x1, y1]
        else:
            box[0], box[1] = min(box[0], x0), min(box[1], y0)
            box[2], box[3] = max(box[2], x1), max(box[3], y1)
    found = []
    for x0, y0, x1, y1 in merged.values():
        tight = mask.crop((x0, y0, x1, y1)).getbbox()   # sans la marge ajoutée par gap
        if tight is None:
            continue
        box = Box(x0 + tight[0], y0 + tight[1], x0 + tight[2], y0 + tight[3])
        if max(box.width, box.height) >= min_size:
            found.append(box)
    if len(found) >= 3:                                # les éclats, bien plus petits que les autres
        sizes = sorted(max(b.width, b.height) for b in found)
        smallest = sizes[len(sizes) // 2] * FRAGMENT
        found = [b for b in found if max(b.width, b.height) >= smallest]
    return found


def figure_rows(boxes: list[Box]) -> list[list[Box]]:
    """Les figures rangées en lignes (de haut en bas), chacune de gauche à
    droite : une figure rejoint la ligne dont elle chevauche la moitié de la
    hauteur."""
    rows: list[list[Box]] = []
    spans: list[list[int]] = []
    for box in sorted(boxes, key=lambda b: (b.y0 + b.y1) / 2):
        middle = (box.y0 + box.y1) / 2
        for row, span in zip(rows, spans):
            if span[0] <= middle <= span[1]:
                row.append(box)
                span[0], span[1] = min(span[0], box.y0), max(span[1], box.y1)
                break
        else:
            rows.append([box])
            spans.append([box.y0, box.y1])
    return [sorted(row, key=lambda b: b.x0) for row in rows]


def regular_sheet(image: Image.Image, rows: list[list[Box]], *, tolerance: int = TOLERANCE,
                  margin: int = 1) -> tuple[Image.Image, int, int]:
    """Planche régulière des figures (voir le module) : ``(planche, largeur
    d'une case, hauteur d'une case)`` ; ``margin`` pixels vides autour."""
    clean = opaque(image, tolerance)
    boxes = [box for row in rows for box in row]
    if not boxes:
        raise ValueError("aucune figure")
    cell_w = max(b.width for b in boxes) + 2 * margin
    cell_h = max(b.height for b in boxes) + 2 * margin
    columns = max(len(row) for row in rows)
    sheet = Image.new("RGBA", (cell_w * columns, cell_h * len(rows)), (0, 0, 0, 0))
    for r, row in enumerate(rows):
        for c, box in enumerate(row):
            figure = clean.crop((box.x0, box.y0, box.x1, box.y1))
            x = c * cell_w + (cell_w - box.width) // 2
            y = r * cell_h + cell_h - margin - box.height
            sheet.alpha_composite(figure, (x, y))
    return sheet, cell_w, cell_h
