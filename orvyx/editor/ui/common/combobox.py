"""Liste déroulante thémée : menu ouvert sous le champ, survol coloré.

    from orvyx.editor.ui.common import OrvyxComboBox
    combo = OrvyxComboBox()
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QComboBox, QStyle, QStyledItemDelegate

from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Largeur de la barre d'accent à gauche de l'élément survolé ou choisi
_ACCENT_BAR = 3


class _HoverDelegate(QStyledItemDelegate):
    """Peint les éléments du menu avec les rôles du thème courant."""

    def paint(self, painter, option, index):
        """Qt : fond, barre d'accent et texte de l'élément."""
        tm = ThemeManager.instance()
        is_hover = bool(option.state & QStyle.StateFlag.State_MouseOver)
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        painter.save()
        background = "surface.hover" if is_hover else "surface.selected" if is_selected else "surface"
        painter.fillRect(option.rect, tm.get_color(background))
        if is_hover or is_selected:
            painter.fillRect(option.rect.x(), option.rect.y(), _ACCENT_BAR,
                             option.rect.height(), tm.get_color("accent"))
        painter.setPen(tm.get_color("text" if is_hover or is_selected else "text.secondary"))
        painter.drawText(option.rect.adjusted(Spacing.LG, 0, 0, 0),
                         Qt.AlignmentFlag.AlignVCenter, index.data())
        painter.restore()


class OrvyxComboBox(QComboBox):
    """Liste déroulante dont le menu s'ouvre sous le champ, avec survol coloré."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.view().setMouseTracking(True)
        self.view().setItemDelegate(_HoverDelegate(self.view()))

    def showPopup(self):  # noqa: N802 (API Qt)
        """Qt : ouvre le menu juste sous le champ."""
        super().showPopup()
        self.view().window().move(self.mapToGlobal(self.rect().bottomLeft()))
