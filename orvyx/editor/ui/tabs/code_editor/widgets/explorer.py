"""
Explorateur de CodEd : panneau ancrable avec l'arborescence du dossier de
travail, et le dessin de ses lignes (icône du type, fichiers ouverts en
couleur d'accent).
"""
from __future__ import annotations

import logging


from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate

from pathlib import Path

from PySide6.QtWidgets import (
    QFileSystemModel,
    QWidget, QTreeView, QLabel, QPushButton,
    QStackedWidget, QStyle, QStyledItemDelegate,
    QStyleOptionViewItem, QVBoxLayout
)
from PySide6.QtGui import (
    QPainter,
)
from PySide6.QtCore import (
    Qt, QSize, QModelIndex, QRect
)
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.file_icons import icon_name_for
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager


log = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  DELEGATE ARBORESCENCE
# ══════════════════════════════════════════════════════════════════════════════

class OpenFilesDelegate(QStyledItemDelegate):
    """Ligne de l'explorateur : icône du type de fichier, fichiers ouverts
    en couleur d'accent et en gras."""

    def __init__(self, open_paths: set[str], model: QFileSystemModel, parent=None):
        super().__init__(parent)
        self._open_paths = open_paths
        self._model      = model
        self._load_colors()

    def _load_colors(self) -> None:
        t = ThemeManager.instance()
        self._BG_OPEN    = t.get_color("accent.soft")
        self._FG_OPEN    = t.get_color("accent")
        self._BG_HOVER   = t.get_color("surface.hover")
        self._FG         = t.get_color("text")
        self._BG_SELECT  = t.get_color("surface.selected")

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Relit les couleurs du thème."""
        self._load_colors()

    def paint(self, painter: QPainter, option: QStyleOptionViewItem,
              index: QModelIndex):
        """Qt : fond (sélection, fichier ouvert, survol), icône du type, nom."""
        path    = self._model.filePath(index)
        is_open = path in self._open_paths
        is_selected = bool(option.state & QStyle.StateFlag.State_Selected)
        is_hover    = bool(option.state & QStyle.StateFlag.State_MouseOver)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = option.rect

        bg = (self._BG_SELECT if is_selected else self._BG_OPEN if is_open
              else self._BG_HOVER if is_hover else None)
        if bg is not None:
            painter.setPen(Qt.PenStyle.NoPen)          # fond seul, sans contour
            painter.setBrush(bg)
            painter.drawRoundedRect(rect.adjusted(2, 1, -2, -1), Metrics.RADIUS, Metrics.RADIUS)

        icon_rect = QRect(rect.left() + Spacing.XS, rect.top(), Metrics.ICON_SM, rect.height())
        is_dir = self._model.isDir(index)
        icon = ThemeManager.instance().get_icon(
            icon_name_for(Path(path), is_dir),
            "accent" if is_open else "text.secondary" if is_dir else "text")
        icon.paint(painter, icon_rect, Qt.AlignmentFlag.AlignCenter)

        text      = index.data(Qt.ItemDataRole.DisplayRole) or ""
        text_rect = rect.adjusted(icon_rect.width() + Spacing.SM + Spacing.XS, 0, -Spacing.XS, 0)
        painter.setPen(self._FG_OPEN if is_open else self._FG)
        f = painter.font()
        f.setBold(is_open)
        painter.setFont(f)
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignVCenter, text)
        painter.restore()

    def sizeHint(self, option: QStyleOptionViewItem,
                 index: QModelIndex) -> QSize:
        """Qt : hauteur de ligne fixe (24 px)."""
        return QSize(super().sizeHint(option, index).width(), 24)



class ExplorerPanel(OrvyxDockWidget):
    """Panneau Explorateur : arborescence du dossier de travail (le projet).

    Sans dossier : un message et un bouton « Ouvrir un dossier ».
    """

    def __init__(self, open_paths: set[str], parent=None):
        """``open_paths`` : fichiers ouverts (mis en avant dans l'arborescence)."""
        self._content: QWidget | None = None
        super().__init__("code.explorer", QT_TRANSLATE_NOOP("CodEd", "Explorer"), parent,
                         tr_context="CodEd", floatable=True, movable=True)
        self.tree = QTreeView()
        self.tree.setMouseTracking(True)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setAnimated(True)
        self.tree.setExpandsOnDoubleClick(False)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        self.model = QFileSystemModel(self)
        self.model.setReadOnly(False)              # renommer / déplacer depuis le menu
        self.tree.setModel(self.model)
        for col in range(1, 4):
            self.tree.hideColumn(col)              # taille, type, date
        self.model.sort(0)
        self.delegate = OpenFilesDelegate(open_paths, self.model, self.tree)
        self.tree.setItemDelegate(self.delegate)

        self.empty = QWidget()
        el = QVBoxLayout(self.empty)
        el.setContentsMargins(Spacing.LG, Spacing.LG, Spacing.LG, Spacing.LG)
        el.addStretch()
        self.empty_label = QLabel()
        self.empty_label.setObjectName("code_explorer_hint")
        self.empty_label.setWordWrap(True)
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.open_button = QPushButton()
        self.open_button.setObjectName("code_explorer_open")
        el.addWidget(self.empty_label)
        el.addWidget(self.open_button, 0, Qt.AlignmentFlag.AlignCenter)
        el.addStretch()

        self.stack = QStackedWidget()
        self.stack.addWidget(self.empty)
        self.stack.addWidget(self.tree)
        self._content = QWidget()
        self._content.setObjectName("code_explorer_content")
        lay = QVBoxLayout(self._content)
        lay.setContentsMargins(0, Spacing.XS, 0, 0)
        lay.addWidget(self.stack)
        self.setWidget(self._content)
        self._retranslate()
        self._apply_theme()

    def show_tree(self, visible: bool) -> None:
        """Affiche l'arborescence, ou le message « aucun dossier »."""
        self.stack.setCurrentWidget(self.tree if visible else self.empty)

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:               # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#code_explorer_content, QStackedWidget > QWidget {{ background: {t.get_css("window.bg")}; }}
            QTreeView {{ background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                         border: none; outline: none; }}
            QTreeView::branch {{ background: {t.get_css("window.bg")}; }}
            QLabel#code_explorer_hint {{ color: {t.get_css("text.dim")}; }}
            QPushButton#code_explorer_open {{
                background: {t.get_css("surface")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")};
                border-radius: {Metrics.RADIUS}px; padding: {Spacing.XS}px {Spacing.MD}px;
            }}
            QPushButton#code_explorer_open:hover {{ background: {t.get_css("surface.hover")}; }}
        """)
        self.open_button.setIcon(t.get_icon("file.open"))
        self.tree.viewport().update()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self.empty_label.setText(translate("CodEd", "No project or folder open."))
            self.open_button.setText(translate("CodEd", "Open folder…"))
