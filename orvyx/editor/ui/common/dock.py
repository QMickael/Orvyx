"""
orvyx/editor/ui/common/dock.py
══════════════════════════════
Panneau ancrable commun (calques, tilesets, inspecteur…) : un en-tête avec
titre et petites actions, puis le contenu.

    dock = OrvyxDockWidget("layers", QT_TRANSLATE_NOOP("TileMapEd", "Layers"), tr_context="TileMapEd")
    dock.add_title_action("layer.add", QT_TRANSLATE_NOOP("TileMapEd", "Add layer"), "list.add",
                          self._add_layer)
    dock.setWidget(layer_list)
    main_window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, dock)

``dock_id`` devient l'``objectName`` : indispensable pour que
``QMainWindow.saveState()`` / ``restoreState()`` retrouvent les panneaux
(futur ``SessionManager``).
"""
from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QDockWidget, QHBoxLayout, QLabel, QToolButton, QWidget

from orvyx.editor.ui.common._themed import (
    ThemedMixin, configure_action, recolor_action, retranslate_action,
)
from orvyx.editor.ui.common.metrics import Metrics, Spacing


class _TitleBar(QWidget):
    """En-tête du dock : titre à gauche, boutons d'action à droite."""

    def __init__(self, parent: QWidget):
        super().__init__(parent)
        self.setObjectName("orvyx_dock_title")
        self.setFixedHeight(Metrics.PANEL_HEADER_HEIGHT)
        self.label = QLabel(self)
        self.label.setObjectName("orvyx_dock_title_label")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(Spacing.MD, 0, Spacing.SM, 0)
        lay.setSpacing(Spacing.XS)
        lay.addWidget(self.label)
        lay.addStretch()
        self.buttons = lay

    # QDockWidget place le contenu sous la *taille conseillée* de l'en-tête :
    # sans ceci, elle vaut celle du label (13 px) et le contenu recouvre le titre.
    def sizeHint(self) -> QSize:  # noqa: N802 (API Qt)
        return QSize(super().sizeHint().width(), Metrics.PANEL_HEADER_HEIGHT)

    def minimumSizeHint(self) -> QSize:  # noqa: N802 (API Qt)
        return QSize(super().minimumSizeHint().width(), Metrics.PANEL_HEADER_HEIGHT)


class OrvyxDockWidget(ThemedMixin, QDockWidget):
    """Panneau ancrable thémé.

    Args:
        dock_id: identifiant stable (``objectName``) pour sauver/restaurer la disposition.
        title: titre source (anglais), traduit dans ``tr_context``.
        tr_context: contexte de traduction (``None`` : pas de traduction).
        closable: le dock peut être fermé.
        floatable: le dock peut être détaché de la fenêtre.
        movable: le dock peut être déplacé.
    """

    def __init__(self, dock_id: str, title: str, parent: QWidget | None = None, *,
                 tr_context: str | None = None, closable: bool = False,
                 floatable: bool = True, movable: bool = True):
        super().__init__(parent)
        self.setObjectName(dock_id)
        self._title_source = title
        self._actions: dict[str, QAction] = {}

        F = QDockWidget.DockWidgetFeature
        features = F.NoDockWidgetFeatures
        if closable:
            features |= F.DockWidgetClosable
        if floatable:
            features |= F.DockWidgetFloatable
        if movable:
            features |= F.DockWidgetMovable
        self.setFeatures(features)

        self._title_bar = _TitleBar(self)
        self.setTitleBarWidget(self._title_bar)
        self._init_themed(tr_context)
        self._retranslate()

    @property
    def dock_id(self) -> str:
        """Identifiant stable du panneau (sauvegarde de la disposition)."""
        return self.objectName()

    def title_label(self) -> QLabel:
        """Le libellé du titre (en majuscules) de l'en-tête."""
        return self._title_bar.label

    # ── Actions de l'en-tête ──────────────────────────────────────────────

    def add_title_action(self, action_id: str, text: str, icon: str,
                         slot: Callable | None = None, *, tooltip: str | None = None,
                         icon_role: str = "text.secondary") -> QAction:
        """Ajoute un petit bouton (icône seule) dans l'en-tête ; renvoie son action."""
        if action_id in self._actions:
            raise ValueError(f"action déjà présente : {action_id!r}")
        action = QAction(self)
        action.setObjectName(action_id)
        action.setData(action_id)
        configure_action(action, self, text, icon=icon, icon_role=icon_role, tooltip=tooltip)
        if slot is not None:
            action.triggered.connect(slot)
        button = QToolButton(self._title_bar)
        button.setDefaultAction(action)
        button.setAutoRaise(True)
        button.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._title_bar.buttons.addWidget(button)
        self._actions[action_id] = action
        return action

    def title_action(self, action_id: str) -> QAction:
        """Action ``action_id`` de l'en-tête (``KeyError`` si absente)."""
        return self._actions[action_id]

    # ── Thème / langue ────────────────────────────────────────────────────

    def _retranslate(self) -> None:
        title = self.tr_text(self._title_source)
        self.setWindowTitle(title)            # utilisé par le menu des docks de Qt
        self._title_bar.label.setText(title.upper())
        for action in self._actions.values():
            retranslate_action(action, self)

    def _apply_theme(self) -> None:
        t, s = self.theme, Spacing
        self.setStyleSheet(f"""
            QDockWidget {{ color: {t.get_css("text")}; }}
            QWidget#orvyx_dock_title {{
                background: {t.get_css("surface")};
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QLabel#orvyx_dock_title_label {{
                color: {t.get_css("text.secondary")};
                font-size: 9px;
                font-weight: bold;
                letter-spacing: 1px;
            }}
            QWidget#orvyx_dock_title QToolButton {{
                border: none; border-radius: {Metrics.RADIUS}px; padding: {s.XS}px;
            }}
            QWidget#orvyx_dock_title QToolButton:hover {{
                background: {t.get_css("surface.hover")};
            }}
        """)
        for action in self._actions.values():
            recolor_action(action, self.theme)
