"""
orvyx/editor/ui/panels/project_panel.py

Panneau latéral gauche du hub principal :
  - boutons New Project / Open Project
  - QTreeView sur le dossier racine du projet courant
  - double-clic → switch d'onglet selon le type de fichier
"""

from __future__ import annotations
from orvyx.editor.i18n import translate

from pathlib import Path

import qtawesome as qta

from PySide6.QtWidgets import (
    QFileSystemModel,
    QWidget, QVBoxLayout, QHBoxLayout,
    QPushButton, QTreeView, QLabel, QSizePolicy
)
from PySide6.QtCore import Qt, QModelIndex, Signal, QDir

from orvyx.editor.ui.theme import icon_color


# Extension → index de l'onglet latéral
_EXT_TO_TAB: dict[str, int] = {
    ".py":      3,   # codEd
    ".png":     2,   # spritEd
    ".jpg":     2,
    ".jpeg":    2,
    ".gif":     2,
    ".tilemap": 1,   # tileMapEd
    ".tmj":     1,
    ".json":    1,
}


class ProjectPanel(QWidget):
    """
    Panneau projet affiché dans la zone gauche du MainTab.
    Émet request_open_tab(int) quand l'utilisateur double-clique sur un asset.
    """
    request_open_tab    = Signal(int)    # index onglet latéral
    request_new_project = Signal()
    request_open_project = Signal()

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.app = app
        self._build_ui()

        # Connecte le ProjectManager
        pm = app.project_manager
        pm.project_opened.connect(self._on_project_opened)
        pm.project_closed.connect(self._on_project_closed)

        # Restaure si projet déjà ouvert
        if pm.is_open:
            self._on_project_opened(str(pm.root))

    # ------------------------------------------------------------------ #
    # Construction UI                                                      #
    # ------------------------------------------------------------------ #
    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)

        # Titre
        self._title = QLabel(translate("MainWindow", "Project"))
        self._title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._title.setStyleSheet("font-weight: bold; padding: 2px;")
        layout.addWidget(self._title)

        # Boutons New / Open
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(4)

        self._btn_new = QPushButton()
        self._btn_new.setToolTip(translate("MainWindow", "New project"))
        self._btn_new.setIcon(
            qta.icon("fa5s.plus", color=icon_color(self.app.current_theme))
        )
        self._btn_new.clicked.connect(self.request_new_project)

        self._btn_open = QPushButton()
        self._btn_open.setToolTip(translate("MainWindow", "Open project"))
        self._btn_open.setIcon(
            qta.icon("fa5s.folder-open", color=icon_color(self.app.current_theme))
        )
        self._btn_open.clicked.connect(self.request_open_project)

        btn_layout.addWidget(self._btn_new)
        btn_layout.addWidget(self._btn_open)
        layout.addLayout(btn_layout)

        # Placeholder "aucun projet"
        self._placeholder = QLabel(translate("MainWindow", "No project open.\nCreate or open one to get started."))
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)
        self._placeholder.setStyleSheet("color: gray; font-style: italic;")
        layout.addWidget(self._placeholder)

        # Arbre de fichiers (caché tant qu'aucun projet)
        self._fs_model = QFileSystemModel()
        self._fs_model.setFilter(
            QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot
        )

        self._tree = QTreeView()
        self._tree.setModel(self._fs_model)
        self._tree.setHeaderHidden(True)
        # Cache les colonnes size/type/date
        for col in (1, 2, 3):
            self._tree.hideColumn(col)
        self._tree.setAnimated(True)
        self._tree.setIndentation(14)
        self._tree.setSizePolicy(
            QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding
        )
        self._tree.doubleClicked.connect(self._on_double_click)
        self._tree.hide()
        layout.addWidget(self._tree, 1)

    # ------------------------------------------------------------------ #
    # Slots projet                                                         #
    # ------------------------------------------------------------------ #
    def _on_project_opened(self, root_path: str):
        root = Path(root_path)
        idx = self._fs_model.setRootPath(str(root))
        self._tree.setRootIndex(idx)
        self._placeholder.hide()
        self._tree.show()

        # Met à jour le titre avec le nom du projet
        name = self.app.project_manager.data.get("name", root.name)
        self._title.setText(f"📁 {name}")

    def _on_project_closed(self):
        self._tree.hide()
        self._placeholder.show()
        self._title.setText(translate("MainWindow", "Project"))

    # ------------------------------------------------------------------ #
    # Double-clic sur un fichier                                           #
    # ------------------------------------------------------------------ #
    def _on_double_click(self, index: QModelIndex):
        path = Path(self._fs_model.filePath(index))
        if path.is_dir():
            return

        tab_index = _EXT_TO_TAB.get(path.suffix.lower())
        if tab_index is not None:
            self.request_open_tab.emit(tab_index)

    # ------------------------------------------------------------------ #
    # Mise à jour thème / langue                                           #
    # ------------------------------------------------------------------ #
    def refresh_theme(self):
        color = icon_color(self.app.current_theme)
        self._btn_new.setIcon(qta.icon("fa5s.plus", color=color))
        self._btn_open.setIcon(qta.icon("fa5s.folder-open", color=color))

    def refresh_i18n(self):
        self._title.setText(translate("MainWindow", "Project"))
        self._btn_new.setToolTip(translate("MainWindow", "New project"))
        self._btn_open.setToolTip(translate("MainWindow", "Open project"))
        self._placeholder.setText(translate("MainWindow", "No project open.\nCreate or open one to get started."))