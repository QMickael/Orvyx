"""
check_box.py — Le dessin des cases à cocher de tout l'éditeur.

Une seule apparence, tirée du thème courant (Design System) : une case aux
coins arrondis, une vraie coche quand elle est cochée, un trait quand elle
est « partielle » ; bord de la couleur d'accent au survol et au focus,
couleurs éteintes quand elle est désactivée.

:class:`OrvyxStyle` est le style de l'application (Fusion, sauf les cases) :
:class:`ThemeManager <orvyx.editor.ui.common.theme_manager.ThemeManager>`
l'installe une fois, et il lit ses couleurs dans le thème au moment de
dessiner (voir :meth:`ThemeManager.check_box_colors
<orvyx.editor.ui.common.theme_manager.ThemeManager.check_box_colors>`). Pas de
feuille de style globale : elle ralentirait tous les widgets. Aucun autre
fichier ne doit styler ``QCheckBox::indicator`` (un test le vérifie) : une
feuille de style locale remplacerait ce dessin.
"""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QPainterPath, QPen
from PySide6.QtWidgets import QProxyStyle, QStyle, QStyleFactory

#: Côté de la case, en pixels.
SIZE = 16
#: Coche et trait, dans une case de 16 × 16.
TICK = ((4.2, 8.4), (6.9, 11.1), (11.9, 5.2))
DASH = ((4.5, 8.0), (11.5, 8.0))

#: Primitives dessinées ici : la case d'un QCheckBox et celle d'une ligne de liste.
_INDICATORS = (QStyle.PrimitiveElement.PE_IndicatorCheckBox,
               QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck)


def indicator_state(state: QStyle.StateFlag) -> tuple[str, bool, bool]:
    """``(marque, survol ou focus, actif)`` d'une case : marque ``"checked"``,
    ``"partial"`` ou ``"unchecked"``."""
    flag = QStyle.StateFlag
    if state & flag.State_NoChange:
        mark = "partial"
    elif state & flag.State_On:
        mark = "checked"
    else:
        mark = "unchecked"
    hot = bool(state & (flag.State_MouseOver | flag.State_HasFocus))
    return mark, hot, bool(state & flag.State_Enabled)


def paint_indicator(painter, rect: QRectF, mark: str, hot: bool, enabled: bool,
                    colors: dict) -> None:
    """Dessine une case dans ``rect`` (voir :meth:`ThemeManager.check_box_colors`)."""
    side = min(rect.width(), rect.height())
    box = QRectF(0, 0, side, side)
    box.moveCenter(rect.center())
    scale = side / SIZE
    filled = mark != "unchecked"
    if not enabled:
        fill, edge = (colors["dim"] if filled else None), colors["dim"]
        ink = colors["box"]
    elif filled:
        fill = edge = colors["hover"] if hot else colors["accent"]
        ink = colors["mark"]
    else:
        fill, edge, ink = colors["box"], (colors["accent"] if hot else colors["edge"]), None
    painter.save()
    painter.setRenderHint(painter.RenderHint.Antialiasing, True)
    if not enabled:
        painter.setOpacity(painter.opacity() * 0.6)
    painter.setPen(QPen(edge, 1.5 * scale))
    painter.setBrush(fill if fill is not None else Qt.BrushStyle.NoBrush)
    inner = box.adjusted(scale, scale, -scale, -scale)
    painter.drawRoundedRect(inner, 3 * scale, 3 * scale)
    if filled and ink is not None:
        points = TICK if mark == "checked" else DASH
        path = QPainterPath()
        for i, (x, y) in enumerate(points):
            point = QPointF(box.left() + x * scale, box.top() + y * scale)
            path.moveTo(point) if i == 0 else path.lineTo(point)
        pen = QPen(ink, 2 * scale)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(path)
    painter.restore()


class OrvyxStyle(QProxyStyle):
    """Style Fusion, avec les cases à cocher du Design System."""

    def __init__(self) -> None:
        super().__init__(QStyleFactory.create("fusion"))

    def pixelMetric(self, metric, option=None, widget=None) -> int:  # noqa: N802 (API Qt)
        """Taille des cases : :data:`SIZE`."""
        if metric in (QStyle.PixelMetric.PM_IndicatorWidth, QStyle.PixelMetric.PM_IndicatorHeight):
            return SIZE
        return super().pixelMetric(metric, option, widget)

    def drawPrimitive(self, element, option, painter, widget=None) -> None:  # noqa: N802 (API Qt)
        """Dessine les cases à cocher ; le reste est laissé à Fusion."""
        if element in _INDICATORS:
            from orvyx.editor.ui.common.theme_manager import ThemeManager
            mark, hot, enabled = indicator_state(option.state)
            paint_indicator(painter, QRectF(option.rect), mark, hot, enabled,
                            ThemeManager.instance().check_box_colors())
            return
        super().drawPrimitive(element, option, painter, widget)
