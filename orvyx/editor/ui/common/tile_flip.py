"""Dessin Qt d'une tuile retournée ou tournée (bits hauts du GID, format Tiled).

Partagé par TileMapEd (canevas) et ScenEd (image des cartes), pour qu'une
tuile s'y affiche comme dans le jeu.
"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QPointF, QRectF
from PySide6.QtGui import QPainter

from orvyx.core.tilemap import TileFlip


def draw_flipped(painter: QPainter, dest: QRectF, flip: TileFlip,
                 draw: Callable[[QRectF], None]) -> None:
    """Appelle ``draw(rect)`` pour dessiner la tuile dans ``dest``, retournée
    selon ``flip`` (centre de la tuile fixe)."""
    if not flip.any:
        draw(dest)
        return
    angle, flip_x, flip_y = flip.as_rotation()
    w, h = (dest.height(), dest.width()) if angle % 180 else (dest.width(), dest.height())
    painter.save()
    painter.translate(dest.center())
    painter.rotate(angle)                       # appliqué après le miroir
    painter.scale(-1 if flip_x else 1, -1 if flip_y else 1)
    draw(QRectF(QPointF(-w / 2, -h / 2), QPointF(w / 2, h / 2)))
    painter.restore()
