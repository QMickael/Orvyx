"""
sidebar.py — Barre latérale de la fenêtre principale : les onglets des
éditeurs (empilés, texte horizontal) et, dessous, des boutons de commande
(« tout enregistrer », « lancer le jeu »).
"""
from __future__ import annotations

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QHBoxLayout, QSizePolicy, QStyle, QStyleOptionTab, QStylePainter, QTabBar, QToolButton,
    QVBoxLayout, QWidget,
)

from orvyx.editor.ui.common.metrics import Metrics, Spacing

SIDEBAR_WIDTH = 120


class HorizontalTabBar(QTabBar):
    """Onglets empilés verticalement, texte horizontal."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setShape(QTabBar.Shape.RoundedWest)  # empile verticalement

    def tabSizeHint(self, index):  # noqa: N802 (API Qt)
        """Qt : largeur fixe de la barre latérale, hauteur naturelle."""
        s = super().tabSizeHint(index)
        return QSize(SIDEBAR_WIDTH, s.width())    # largeur fixe, hauteur naturelle d'un onglet

    def paintEvent(self, event):  # noqa: N802 (API Qt)
        """Qt : dessine chaque onglet avec son texte à l'horizontale."""
        painter = QStylePainter(self)
        for i in range(self.count()):
            opt = QStyleOptionTab()
            self.initStyleOption(opt, i)
            opt.shape = QTabBar.Shape.RoundedNorth  # texte horizontal
            painter.drawControl(QStyle.ControlElement.CE_TabBarTabShape, opt)
            painter.drawText(opt.rect, Qt.AlignmentFlag.AlignCenter, opt.text)


class EditorSidebar(QWidget):
    """``tab_bar`` : onglets des éditeurs ; :meth:`add_button` : bouton d'une action."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(SIDEBAR_WIDTH)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, Spacing.SM)
        lay.setSpacing(0)
        self.tab_bar = HorizontalTabBar()
        lay.addWidget(self.tab_bar)
        buttons = QWidget()
        buttons.setFixedHeight(80)
        self._buttons = QHBoxLayout(buttons)
        self._buttons.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        self._buttons.setSpacing(Spacing.SM)
        lay.addWidget(buttons)
        lay.addStretch()

    def add_button(self, action: QAction) -> QToolButton:
        """Bouton (icône seule) qui partage texte, icône et état de ``action``."""
        button = QToolButton()
        button.setDefaultAction(action)
        button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        button.setIconSize(QSize(Metrics.ICON_MD, Metrics.ICON_MD))
        button.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        button.setMinimumHeight(30)
        self._buttons.addWidget(button)
        return button
