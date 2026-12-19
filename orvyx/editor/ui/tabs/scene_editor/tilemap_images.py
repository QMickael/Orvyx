"""
orvyx/editor/ui/tabs/scene_editor/tilemap_images.py

Images des composants TilemapRenderer pour le canevas de ScenEd.

La carte (``.tmj`` de TileMapEd, ``.json`` de Tiled ou ``.omap``) est rendue
une fois dans une image à sa taille en pixels : calques de tuiles et calques
d'image visibles, avec leur opacité et leur décalage. Les calques d'objets
(collisions, événements) ne sont pas dessinés : ils n'apparaissent pas en jeu.

Les chemins des jeux de tuiles sont relatifs au fichier de la carte, comme
dans TileMapEd. L'image est relue quand la carte ou l'une de ses images
change sur le disque (carte modifiée puis enregistrée dans TileMapEd).

Une carte isométrique est rendue en losanges (voir
:class:`orvyx.core.isometric.MapGeometry`), avec une marge en haut pour les
tuiles plus hautes qu'une case : :meth:`TilemapImageCache.geometry` la donne.
Une carte décalée (``staggered``) est montrée, comme dans le jeu, par la carte
isométrique qui la joue (voir :func:`orvyx.core.staggered.to_isometric`) : les
entités de la scène sont dans l'espace de celle-ci.

Une carte isométrique à collines (voir :mod:`orvyx.core.relief`) est rendue
comme dans le jeu : tuiles du sol déformées et éclairées sur les pentes, tuiles
triées montées de la hauteur de leur case ; la marge du haut compte le plus
haut sommet. :meth:`TilemapImageCache.relief` donne ce relief (pour poser les
entités sur le sol).
"""

from __future__ import annotations

import logging
import math
from pathlib import Path

from PySide6.QtCore import QPointF, QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from orvyx.core.isometric import MapGeometry, layer_sorted
from orvyx.core.relief import Relief
from orvyx.core.staggered import is_staggered, to_isometric
from orvyx.core.tilemap import ImageLayer, ObjectLayer, TileLayer, TilemapDocument, split_gid
from orvyx.editor.ui.common.relief_tiles import ReliefTiles
from orvyx.editor.ui.common.tile_flip import draw_flipped
from orvyx.editor.ui.tabs.scene_editor.sprite_images import resolve_asset

log = logging.getLogger(__name__)


def _image_path(image: str, map_path: Path) -> Path:
    """Chemin réel d'une image de la carte (relatif au dossier de la carte)."""
    p = Path(image)
    return p if p.is_absolute() else map_path.parent / p


def _mtime(path: Path) -> float | None:
    try:
        return path.stat().st_mtime
    except OSError:
        return None


def map_relief(doc: TilemapDocument) -> Relief | None:
    """Relief d'une carte isométrique, ``None`` si elle est plate (ou orthogonale)."""
    if not MapGeometry.of(doc).isometric:
        return None
    relief = Relief.of(doc)
    return relief if relief is not None and not relief.flat else None


def top_margin(doc: TilemapDocument) -> int:
    """Marge en haut de l'image d'une carte isométrique : de quoi montrer les
    tuiles plus hautes qu'une case sur la première rangée, et le plus haut
    sommet du relief (0 en orthogonal)."""
    relief = map_relief(doc)
    lift = relief.top * relief.step if relief is not None else 0.0
    return int(math.ceil(MapGeometry.of(doc).top + lift))


def render_tilemap(doc: TilemapDocument, map_path: Path) -> tuple[QImage, list[Path]]:
    """Rend la carte dans une image à sa taille en pixels (en isométrique : son
    losange, plus :func:`top_margin` en haut).

    Returns:
        L'image, et les fichiers d'images utilisés (pour savoir quand la relire).
    """
    geometry = MapGeometry.of(doc)
    top = top_margin(doc)
    width, height = geometry.size
    img = QImage(max(1, int(width)), max(1, int(height) + top),
                 QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    sheets: dict[Path, QImage | None] = {}

    def sheet(image: str) -> QImage | None:
        path = _image_path(image, map_path)
        if path not in sheets:
            loaded = QImage(str(path))
            sheets[path] = None if loaded.isNull() else loaded
        return sheets[path]

    painter = QPainter(img)
    tw, th = doc.tile_width, doc.tile_height
    relief = map_relief(doc)
    warped = ReliefTiles()
    first_tiles = True
    for layer in doc.layers:
        if not layer.visible:
            continue
        painter.setOpacity(max(0.0, min(1.0, float(layer.opacity))))
        if isinstance(layer, TileLayer):
            sort = layer_sorted(layer, first_tiles)
            first_tiles = False
            for tx, ty in geometry.draw_order():
                if tx < layer.width and ty < layer.height:
                    gid = layer.get(tx, ty)
                    ts = doc.tileset_for_gid(gid) if gid else None
                    src = sheet(ts.image) if ts else None
                    if ts is None or src is None:
                        continue
                    source = QRect(*ts.tile_rect(ts.gid_to_local(gid)))
                    if geometry.diamonds:
                        x, y, w, h = geometry.tile_rect(tx, ty, source.width(), source.height())
                        dest = QRectF(layer.offset_x + x, layer.offset_y + y + top, w, h)
                        if relief is not None and not sort and relief.warps(tx, ty):
                            found = warped.tile(_image_path(ts.image, map_path),
                                                ts.tile_rect(ts.gid_to_local(gid)),
                                                split_gid(gid)[1], (tw, th),
                                                relief.cell_heights(tx, ty),
                                                relief.cell_shades(tx, ty))
                            if found is not None:
                                painter.drawImage(QPointF(dest.x(), dest.y() - found[1]), found[0])
                                continue
                        if relief is not None:
                            dest.translate(0, -relief.tile_lift(tx, ty, sort))
                    else:
                        dest = QRectF(layer.offset_x + tx * tw, layer.offset_y + ty * th, tw, th)
                    draw_flipped(painter, dest,
                                 split_gid(gid)[1],
                                 lambda rect, src=src, source=source:
                                     painter.drawImage(rect, src, QRectF(source)))
        elif isinstance(layer, ImageLayer) and layer.image:
            src = sheet(layer.image)
            if src is not None:
                painter.drawImage(layer.offset_x, layer.offset_y + top, src)
        elif isinstance(layer, ObjectLayer):               # objets tuiles, de haut en bas
            for obj in sorted((o for o in layer.objects if o.gid and o.visible),
                              key=lambda o: o.y):
                ts = doc.tileset_for_gid(obj.gid)
                src = sheet(ts.image) if ts else None
                if ts is None or src is None:
                    continue
                source = QRect(*ts.tile_rect(ts.gid_to_local(obj.gid)))
                w, h = float(obj.width) or source.width(), float(obj.height) or source.height()
                ax, ay = geometry.to_display(float(obj.x), float(obj.y))
                if relief is not None:
                    ay -= relief.height(float(obj.x), float(obj.y))
                left = ax - w / 2 if geometry.isometric else ax
                draw_flipped(painter, QRectF(left, ay - h + top, w, h), split_gid(obj.gid)[1],
                             lambda rect, src=src, source=source:
                                 painter.drawImage(rect, src, QRectF(source)))
    painter.end()
    return img, list(sheets)


class TilemapImageCache:
    """Cache des images de cartes, invalidé par les dates de modification
    de la carte et de ses images."""

    def __init__(self) -> None:
        # chemin → (date de la carte, {image: date}, image rendue, (géométrie, marge))
        self._images: dict[Path, tuple] = {}

    def image(self, path: str, root: str | Path | None) -> QImage | None:
        """Image de la carte ``path`` (``None`` : vide, introuvable ou illisible)."""
        cached = self._entry(path, root)
        return cached[2] if cached is not None else None

    def relief(self, path: str, root: str | Path | None) -> Relief | None:
        """Relief de la carte ``path`` (``None`` : plate, introuvable ou illisible)."""
        cached = self._entry(path, root)
        return cached[4] if cached is not None and len(cached) > 4 else None

    def geometry(self, path: str, root: str | Path | None) -> tuple[MapGeometry, int] | None:
        """Géométrie de la carte ``path`` et marge du haut de son image
        (``None`` : introuvable ou illisible)."""
        cached = self._entry(path, root)
        return cached[3] if cached is not None else None

    def _entry(self, path: str, root: str | Path | None) -> tuple | None:
        real = resolve_asset(path, root)
        if real is None:
            return None
        mtime = _mtime(real)
        if mtime is None:
            return None
        cached = self._images.get(real)
        if (cached is None or cached[0] != mtime
                or any(_mtime(p) != t for p, t in cached[1].items())):
            try:
                doc = TilemapDocument.load_file(real)
                if is_staggered(doc.orientation):
                    doc = to_isometric(doc)
                img, deps = render_tilemap(doc, real)
                cached = (mtime, {p: _mtime(p) for p in deps}, img,
                          (MapGeometry.of(doc), top_margin(doc)), map_relief(doc))
            except Exception as e:              # fichier abîmé : pas d'image
                log.warning("Carte illisible (%s) : %s", real, e)
                cached = (mtime, {}, None, None)
            self._images[real] = cached
        return cached

    def clear(self) -> None:
        """Oublie les cartes en cache (changement de projet)."""
        self._images.clear()
