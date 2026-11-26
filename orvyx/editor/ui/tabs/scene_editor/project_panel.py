"""
orvyx/editor/ui/tabs/scene_editor/project_panel.py

Panneau Projet de ScenEd (panneau ancrable commun) : l'arborescence du
dossier du projet ouvert.

  - Fichiers et dossiers cachés (``.git``…) et ``__pycache__`` masqués
  - Icônes du thème selon le type de fichier
  - Double-clic : une scène s'ouvre (``scene_open_requested``), une image ou
    un sprite s'ajoute à la scène (``asset_activated``)
  - Glisser une image ou un sprite vers la vue (crée une entité) ou vers le
    champ « Ressource » de l'inspecteur

Couleurs et icônes : rôles du ThemeManager ; textes : contexte « SceneEd ».
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QDir, QModelIndex, QSortFilterProxyModel, Qt, Signal
from PySide6.QtGui import QImageReader
from PySide6.QtWidgets import (
    QAbstractItemView, QFileSystemModel, QLabel, QStackedWidget, QTreeView, QVBoxLayout, QWidget,
)

from orvyx.core.project import PROJECT_EXTENSION
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

SCENE_SUFFIXES = {".scene"}
SPRITE_SUFFIX = ".osprite"
CODE_SUFFIXES = {".py", ".json", ".toml", ".txt", ".md", ".cfg", ".ini"}
MAP_SUFFIXES = {".tmj", ".tmx", ".tsj", ".tsx"}
AUDIO_SUFFIXES = {".wav", ".ogg", ".mp3", ".flac"}
HIDDEN_NAMES = {"__pycache__"}


def image_suffixes() -> set[str]:
    """Extensions d'images lisibles par Qt (``.png``, ``.jpg``…)."""
    return {"." + bytes(f).decode() for f in QImageReader.supportedImageFormats()}


def is_sprite_asset(path: str | Path) -> bool:
    """Fichier utilisable comme image de sprite : image ou ``.osprite``."""
    suffix = Path(path).suffix.lower()
    return suffix == SPRITE_SUFFIX or suffix in image_suffixes()


def icon_name_for(path: Path, is_dir: bool) -> str:
    """Nom d'icône (voir ``icons.ICONS``) selon le type de fichier."""
    if is_dir:
        return "file.folder"
    suffix = path.suffix.lower()
    if suffix in SCENE_SUFFIXES:
        return "file.scene"
    if suffix == PROJECT_EXTENSION:
        return "file.project"
    if suffix == SPRITE_SUFFIX or suffix in image_suffixes():
        return "file.image"
    if suffix in MAP_SUFFIXES:
        return "file.map"
    if suffix in AUDIO_SUFFIXES:
        return "file.audio"
    if suffix in CODE_SUFFIXES:
        return "file.code"
    return "file.generic"


class _ProjectFilter(QSortFilterProxyModel):
    """Masque les fichiers cachés et ``__pycache__`` ; icônes du thème."""

    def filterAcceptsRow(self, row: int, parent: QModelIndex) -> bool:  # noqa: N802 (API Qt)
        name = self.sourceModel().fileName(self.sourceModel().index(row, 0, parent))
        return not name.startswith(".") and name not in HIDDEN_NAMES

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DecorationRole and index.column() == 0:
            src = self.mapToSource(index)
            model: QFileSystemModel = self.sourceModel()
            t = ThemeManager.instance()
            is_dir = model.isDir(src)
            return t.get_icon(icon_name_for(Path(model.fileName(src)), is_dir),
                              "text.secondary" if is_dir else "text")
        return super().data(index, role)


class ProjectPanel(OrvyxDockWidget):
    """
    Panneau Projet.

    Signaux vers SceneEditorTab :
        scene_open_requested(path)    — double-clic sur une scène
        asset_activated(path)         — double-clic sur une image ou un sprite
    """

    scene_open_requested = Signal(str)
    asset_activated      = Signal(str)

    def __init__(self, parent=None) -> None:
        self._content: QWidget | None = None
        self._root: Path | None = None
        super().__init__("scene.project", QT_TRANSLATE_NOOP("SceneEd", "Project"), parent,
                         tr_context="SceneEd", floatable=True, movable=True)
        self._build_ui()

    # ──────────────────────────────────────────────────────────────────────────
    #  Construction UI
    # ──────────────────────────────────────────────────────────────────────────

    def _build_ui(self) -> None:
        self._model = QFileSystemModel(self)
        self._model.setFilter(QDir.Filter.AllEntries | QDir.Filter.NoDotAndDotDot)
        self._model.setReadOnly(True)               # pas de renommage ni de déplacement ici
        self._model.sort(0)                         # dossiers d'abord, puis par nom
        self._proxy = _ProjectFilter(self)
        self._proxy.setSourceModel(self._model)
        # L'index de la racine, calculé pendant le chargement, peut viser un
        # autre dossier une fois le modèle réorganisé : on le recalcule. En
        # différé, pour passer après la vue (une réinitialisation efface sa racine).
        queued = Qt.ConnectionType.QueuedConnection
        self._model.directoryLoaded.connect(self._sync_root_index, queued)
        self._proxy.layoutChanged.connect(self._sync_root_index, queued)
        self._proxy.rowsInserted.connect(self._sync_root_index, queued)
        self._proxy.modelReset.connect(self._sync_root_index, queued)

        tree = QTreeView()
        self._tree = tree
        tree.setModel(self._proxy)
        tree.setHeaderHidden(True)
        for col in range(1, self._model.columnCount()):
            tree.hideColumn(col)                    # taille, type, date
        tree.setAnimated(True)
        tree.setIndentation(14)
        tree.setUniformRowHeights(True)
        tree.setDragEnabled(True)
        tree.setDragDropMode(QAbstractItemView.DragDropMode.DragOnly)
        tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        tree.doubleClicked.connect(self._on_double_clicked)

        self._placeholder = QLabel()
        self._placeholder.setObjectName("scene_project_hint")
        self._placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._placeholder.setWordWrap(True)

        self._stack = QStackedWidget()
        self._stack.addWidget(self._placeholder)
        self._stack.addWidget(tree)

        self._content = QWidget()
        self._content.setObjectName("scene_project_content")
        lay = QVBoxLayout(self._content)
        lay.setContentsMargins(0, Spacing.XS, 0, 0)
        lay.addWidget(self._stack)
        self.setWidget(self._content)
        self._retranslate()
        self._apply_theme()
        self.set_root(None)

    # ──────────────────────────────────────────────────────────────────────────
    #  Thème / langue
    # ──────────────────────────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:               # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QWidget#scene_project_content {{ background: {t.get_css("window.bg")}; }}
            QLabel#scene_project_hint {{ color: {t.get_css("text.dim")}; padding: {Spacing.LG}px; }}
            QTreeView {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: none; outline: none;
            }}
            QTreeView::item {{ padding: 1px 0; }}
            QTreeView::item:hover {{ background: {t.get_css("surface.hover")}; }}
            QTreeView::item:selected {{ background: {t.get_css("accent.soft")}; color: {t.get_css("text")}; }}
        """)
        self._tree.viewport().update()          # icônes recolorées

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is not None:
            self._placeholder.setText(translate("SceneEd", "No project open"))
            self._tree.setToolTip(translate(
                "SceneEd", "Double-click a scene to open it.\n"
                           "Drag an image or a sprite into the view to add it to the scene."))

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    @property
    def root(self) -> Path | None:
        return self._root

    def set_root(self, root: str | Path | None) -> None:
        """Affiche le dossier ``root`` (``None`` : aucun projet ouvert)."""
        self._root = Path(root) if root else None
        if self._root is None:
            self._model.setRootPath("")
            self._stack.setCurrentWidget(self._placeholder)
            return
        self._model.setRootPath(str(self._root))
        self._sync_root_index()
        self._stack.setCurrentWidget(self._tree)

    def _sync_root_index(self, *_) -> None:
        """La vue part du dossier du projet (et pas d'un dossier voisin)."""
        if self._root is None:
            return
        wanted = self._proxy.mapFromSource(self._model.index(str(self._root)))
        if wanted.isValid() and self._tree.rootIndex() != wanted:
            self._tree.setRootIndex(wanted)

    def index_for(self, path: str | Path) -> QModelIndex:
        """Index (de la vue) du fichier ``path``, invalide s'il n'est pas affiché."""
        return self._proxy.mapFromSource(self._model.index(str(path)))

    def path_at(self, index: QModelIndex) -> Path:
        return Path(self._model.filePath(self._proxy.mapToSource(index)))

    # ──────────────────────────────────────────────────────────────────────────
    #  Handlers
    # ──────────────────────────────────────────────────────────────────────────

    def _on_double_clicked(self, index: QModelIndex) -> None:
        path = self.path_at(index)
        if path.is_dir():
            return                                  # la vue déplie le dossier
        if path.suffix.lower() in SCENE_SUFFIXES:
            self.scene_open_requested.emit(str(path))
        elif is_sprite_asset(path):
            self.asset_activated.emit(str(path))
