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
"""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QRect, QRectF, Qt
from PySide6.QtGui import QImage, QPainter

from orvyx.core.tilemap import ImageLayer, TileLayer, TilemapDocument, split_gid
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


def render_tilemap(doc: TilemapDocument, map_path: Path) -> tuple[QImage, list[Path]]:
    """Rend la carte dans une image à sa taille en pixels.

    Returns:
        L'image, et les fichiers d'images utilisés (pour savoir quand la relire).
    """
    img = QImage(max(1, doc.pixel_width), max(1, doc.pixel_height),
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
    for layer in doc.layers:
        if not layer.visible:
            continue
        painter.setOpacity(max(0.0, min(1.0, float(layer.opacity))))
        if isinstance(layer, TileLayer):
            for ty in range(layer.height):
                for tx in range(layer.width):
                    gid = layer.get(tx, ty)
                    ts = doc.tileset_for_gid(gid) if gid else None
                    src = sheet(ts.image) if ts else None
                    if ts is None or src is None:
                        continue
                    source = QRect(*ts.tile_rect(ts.gid_to_local(gid)))
                    draw_flipped(painter,
                                 QRectF(layer.offset_x + tx * tw, layer.offset_y + ty * th, tw, th),
                                 split_gid(gid)[1],
                                 lambda rect, src=src, source=source:
                                     painter.drawImage(rect, src, QRectF(source)))
        elif isinstance(layer, ImageLayer) and layer.image:
            src = sheet(layer.image)
            if src is not None:
                painter.drawImage(layer.offset_x, layer.offset_y, src)
    painter.end()
    return img, list(sheets)


class TilemapImageCache:
    """Cache des images de cartes, invalidé par les dates de modification
    de la carte et de ses images."""

    def __init__(self) -> None:
        # chemin → (date de la carte, {image: date}, image rendue)
        self._images: dict[Path, tuple[float, dict[Path, float | None], QImage | None]] = {}

    def image(self, path: str, root: str | Path | None) -> QImage | None:
        """Image de la carte ``path`` (``None`` : vide, introuvable ou illisible)."""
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
                img, deps = render_tilemap(TilemapDocument.load_file(real), real)
                cached = (mtime, {p: _mtime(p) for p in deps}, img)
            except Exception as e:              # fichier abîmé : pas d'image
                log.warning("Carte illisible (%s) : %s", real, e)
                cached = (mtime, {}, None)
            self._images[real] = cached
        return cached[2]

    def clear(self) -> None:
        """Oublie les cartes en cache (changement de projet)."""
        self._images.clear()
