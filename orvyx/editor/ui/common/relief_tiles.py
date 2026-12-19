"""Tuiles posées sur le relief d'une carte isométrique, pour les éditeurs.

Partagé par TileMapEd (canevas) et ScenEd (image des cartes) : une tuile du
sol sur une pente y est déformée et éclairée comme dans le jeu (voir
:func:`orvyx.core.relief.warp_tile`) ; les images sont gardées en cache, par
tuile, retournement, hauteurs et lumière des coins.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QImage

from orvyx.core.relief import warp_tile
from orvyx.core.tilemap import TileFlip


def pil_to_qimage(image) -> QImage:
    """Image PIL (RGBA) → QImage (copiée : indépendante des octets de PIL)."""
    image = image.convert("RGBA")
    data = image.tobytes("raw", "RGBA")
    return QImage(data, image.width, image.height, image.width * 4,
                  QImage.Format.Format_RGBA8888).copy()


class ReliefTiles:
    """Cache des tuiles déformées par le relief."""

    def __init__(self) -> None:
        self._sheets: dict[Path, object] = {}
        self._tiles: dict[tuple, tuple[QImage, float] | None] = {}

    def tile(self, sheet: str | Path, region: tuple[int, int, int, int], flip: TileFlip,
             tile_size: tuple[float, float], heights: tuple[float, float, float, float],
             shades: tuple[float, float, float, float]) -> tuple[QImage, float] | None:
        """La tuile ``region`` de l'image ``sheet``, retournée selon ``flip``,
        posée sur une case aux coins ``heights`` (pixels) et ``shades`` :
        ``(image, montée)``, à dessiner à la place de la tuile à plat, ``montée``
        pixels plus haut ; ``None`` si l'image est illisible."""
        base = min(heights)
        key = (Path(sheet), tuple(region), flip.horizontal, flip.vertical, flip.diagonal,
               tuple(round(h - base, 1) for h in heights), tuple(round(s, 2) for s in shades))
        if key not in self._tiles:
            source = self._sheet(Path(sheet))
            if source is None:
                self._tiles[key] = None
            else:
                x, y, w, h = region
                image = _flipped(source.crop((x, y, x + w, y + h)), flip)
                relative = tuple(v - base for v in heights)
                warped, up = warp_tile(image, tile_size, relative, key[6])
                self._tiles[key] = (pil_to_qimage(warped), up)
        found = self._tiles[key]
        return None if found is None else (found[0], found[1] + base)

    def clear(self) -> None:
        """Oublie les images (une image de jeu de tuiles a changé)."""
        self._sheets.clear()
        self._tiles.clear()

    def _sheet(self, path: Path):
        if path not in self._sheets:
            try:
                from PIL import Image

                with Image.open(path) as image:
                    self._sheets[path] = image.convert("RGBA")
            except OSError:
                self._sheets[path] = None
        return self._sheets[path]


def _flipped(image, flip: TileFlip):
    """L'image retournée comme la tuile (miroirs, puis quart de tour horaire)."""
    if not flip.any:
        return image
    from PIL import Image

    angle, flip_x, flip_y = flip.as_rotation()
    if flip_x:
        image = image.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    if flip_y:
        image = image.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
    if angle:
        image = image.rotate(-angle, expand=True)
    return image
