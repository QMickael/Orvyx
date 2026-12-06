"""
terrains_panel.py — Panneau « Terrains » de TileMapEd : les ensembles de
tuiles automatiques du jeu de tuiles affiché (voir :mod:`orvyx.core.autotile`).

* **Nouvel ensemble** : le modèle 16 tuiles (coins) posé sur un bloc de 4 × 4
  tuiles qui commence à la tuile choisie dans le jeu de tuiles ; on nomme le
  fond (herbe) et le terrain (terre).
* **Terrains** : un clic sur un terrain le prend comme pinceau (outil
  Terrain) : peint sur la carte, il pose la bonne tuile et met à jour les
  voisines.
* **Tuile pleine** : la tuile choisie dans le jeu de tuiles devient une tuile
  pleine du terrain choisi (l'herbe déjà posée sur la carte, par exemple),
  pour que le pinceau la reconnaisse.

Les ensembles sont enregistrés dans la carte au format de Tiled (*wang
sets*) ; ceux faits dans Tiled s'affichent et se peignent aussi.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QLabel, QLineEdit, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from orvyx.core.autotile import CORNER, EDGE, WangSet, corner_set, full_wangid
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing

#: Libellés des types d'ensembles.
TYPE_LABELS = {
    CORNER: QT_TRANSLATE_NOOP("TileMapEd", "corners"),
    EDGE: QT_TRANSLATE_NOOP("TileMapEd", "edges"),
    "mixed": QT_TRANSLATE_NOOP("TileMapEd", "edges and corners"),
}


class NewTerrainSetDialog(QDialog):
    """Nom de l'ensemble, du fond et du terrain d'un nouvel ensemble 16 tuiles."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(translate("TileMapEd", "New terrain set"))
        form = QFormLayout(self)
        self.name = QLineEdit(translate("TileMapEd", "Path"))
        self.background = QLineEdit(translate("TileMapEd", "Grass"))
        self.terrain = QLineEdit(translate("TileMapEd", "Dirt"))
        info = QLabel(translate(
            "TileMapEd", "16 tiles (corners), in a block of 4 × 4 starting at the selected tile: "
                         "row r, column c has the terrain in the corners of mask 4r + c "
                         "(1 top left, 2 top right, 4 bottom right, 8 bottom left)."))
        info.setWordWrap(True)
        form.addRow(info)
        form.addRow(translate("TileMapEd", "Name"), self.name)
        form.addRow(translate("TileMapEd", "Background"), self.background)
        form.addRow(translate("TileMapEd", "Terrain"), self.terrain)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        form.addRow(buttons)


class TerrainsPanel(OrvyxDockWidget):
    """Ensembles de terrains du jeu de tuiles affiché.

    Args:
        tilesets: le panneau des jeux de tuiles (jeu affiché, tuile choisie).
        image_base: dossier des images de jeux de tuiles (celui de la carte).

    Signals:
        terrain_chosen(object, object, int): jeu de tuiles, ensemble et numéro
            du terrain à peindre (ensemble ``None`` : aucun).
        edited(): les ensembles ont changé (annuler / refaire).
    """

    terrain_chosen = Signal(object, object, int)
    edited = Signal()

    def __init__(self, tilesets, parent=None, *, image_base: Callable[[], Path | None] | None = None,
                 ask_names: Callable[[], tuple[str, str, str] | None] | None = None) -> None:
        self._tilesets = tilesets
        self._image_base = image_base or (lambda: None)
        self._ask_names = ask_names
        self._doc = None
        self._sheet: QPixmap | None = None
        self._filling = False
        super().__init__("tilemap.terrains", QT_TRANSLATE_NOOP("TileMapEd", "Terrains"), parent,
                         tr_context="TileMapEd", floatable=True, movable=True)
        self.add_title_action("terrain.new", QT_TRANSLATE_NOOP("TileMapEd", "New terrain set (16 tiles)…"),
                              "list.add", self._on_new_set)
        self.add_title_action("terrain.remove", QT_TRANSLATE_NOOP("TileMapEd", "Remove the terrain set"),
                              "list.remove", self._on_remove_set)
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        lay.setSpacing(Spacing.SM)
        self.set_combo = QComboBox()
        self.set_combo.currentIndexChanged.connect(self._on_set_changed)
        self.colors = QListWidget()
        self.colors.setIconSize(QSize(Metrics.ICON_LG, Metrics.ICON_LG))
        self.colors.currentRowChanged.connect(self._on_color_changed)
        self.colors.itemClicked.connect(lambda _item: self._emit_choice())
        self.full_button = QPushButton()
        self.full_button.clicked.connect(self.use_selected_tile)
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        lay.addWidget(self.set_combo)
        lay.addWidget(self.colors, 1)
        lay.addWidget(self.full_button)
        lay.addWidget(self.hint)
        self.setWidget(content)
        tilesets.current_changed.connect(self.refresh)
        self._retranslate()
        self.refresh()

    # --- état ----------------------------------------------------------------

    def set_document(self, doc) -> None:
        """Carte éditée."""
        self._doc = doc
        self.refresh()

    @property
    def tileset(self):
        """Le jeu de tuiles affiché."""
        return self._tilesets.current_tileset()

    @property
    def wangset(self) -> WangSet | None:
        """L'ensemble choisi."""
        ts = self.tileset
        i = self.set_combo.currentIndex()
        return ts.wangsets[i] if ts is not None and 0 <= i < len(ts.wangsets) else None

    @property
    def color(self) -> int:
        """Numéro du terrain choisi (0 : aucun)."""
        return self.colors.currentRow() + 1 if self.wangset is not None else 0

    # --- actions -------------------------------------------------------------

    def create_corner_set(self, name: str, background: str, terrain: str,
                          origin: int | None = None) -> WangSet | None:
        """Nouvel ensemble 16 tuiles sur le bloc qui commence à ``origin``
        (par défaut la tuile choisie) ; ``None`` si le bloc ne tient pas."""
        ts = self.tileset
        origin = self._tilesets.selected_local() if origin is None else origin
        if self._doc is None or ts is None or origin is None:
            return None
        col, row = ts.local_to_cell(origin)
        rows = ts.tile_count // max(1, ts.columns)
        if col + 4 > ts.columns or row + 4 > rows:
            return None
        wangset = corner_set(name.strip() or translate("TileMapEd", "Terrain"), origin, ts.columns,
                             background.strip(), terrain.strip())
        self._doc.add_wangset(ts, wangset)
        self.refresh()
        self.set_combo.setCurrentIndex(len(ts.wangsets) - 1)
        self.colors.setCurrentRow(1)
        self._emit_choice()
        self.edited.emit()
        return wangset

    def remove_set(self) -> None:
        """Retire l'ensemble choisi."""
        if self._doc is not None and self.wangset is not None:
            self._doc.remove_wangset(self.tileset, self.wangset)
            self.refresh()
            self.edited.emit()

    def use_selected_tile(self) -> bool:
        """La tuile choisie devient une tuile pleine du terrain choisi."""
        local = self._tilesets.selected_local()
        wangset, color = self.wangset, self.color
        if self._doc is None or wangset is None or not color or local is None:
            return False
        self._doc.set_wangtile(wangset, local, full_wangid(wangset.type, color))
        self.refresh()
        self.edited.emit()
        return True

    def choose(self, set_index: int, color: int) -> None:
        """Choisit l'ensemble ``set_index`` et son terrain ``color`` comme pinceau."""
        self.set_combo.setCurrentIndex(set_index)
        self.colors.setCurrentRow(color - 1)
        self._emit_choice()

    def _emit_choice(self) -> None:
        self.terrain_chosen.emit(self.tileset, self.wangset, self.color)

    def _on_new_set(self) -> None:
        if self._tilesets.selected_local() is None:
            QMessageBox.information(self, translate("TileMapEd", "New terrain set"), translate(
                "TileMapEd", "First select, in the tileset, the top left tile of the 4 × 4 block."))
            return
        names = self._ask_names() if self._ask_names else self._dialog_names()
        if names is None:
            return
        if self.create_corner_set(*names) is None:
            QMessageBox.warning(self, translate("TileMapEd", "New terrain set"), translate(
                "TileMapEd", "The 4 × 4 block starting at the selected tile does not fit in the tileset."))

    def _dialog_names(self) -> tuple[str, str, str] | None:
        dialog = NewTerrainSetDialog(self)
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return None
        return dialog.name.text(), dialog.background.text(), dialog.terrain.text()

    def _on_remove_set(self) -> None:
        self.remove_set()

    def _on_set_changed(self, _index: int) -> None:
        if not self._filling:
            self._fill_colors()
            self._emit_choice()

    def _on_color_changed(self, _row: int) -> None:
        if not self._filling:
            self._update_buttons()
            self._emit_choice()

    # --- affichage -------------------------------------------------------------

    def _retranslate(self) -> None:
        super()._retranslate()
        if not hasattr(self, "hint"):
            return
        self.full_button.setText(translate("TileMapEd", "Selected tile: full tile of this terrain"))
        self.hint.setText(translate(
            "TileMapEd", "Click a terrain, then paint the map: edges and corners are placed by "
                         "themselves. Tiles of the map that are not in the set are left as they are."))
        self.refresh()

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if hasattr(self, "hint"):
            self.hint.setStyleSheet(f"color: {self.theme.get_css('text.dim')};")

    def refresh(self) -> None:
        """Relit les ensembles du jeu de tuiles affiché."""
        if not hasattr(self, "colors"):
            return
        ts = self.tileset
        self._load_sheet(ts)
        keep = self.set_combo.currentIndex()
        self._filling = True
        try:
            self.set_combo.clear()
            for wangset in (ts.wangsets if ts is not None else []):
                kind = translate("TileMapEd", TYPE_LABELS.get(wangset.type, TYPE_LABELS["mixed"]))
                self.set_combo.addItem(f"{wangset.name} ({kind}, {len(wangset.tiles)})")
            if self.set_combo.count():
                self.set_combo.setCurrentIndex(min(max(keep, 0), self.set_combo.count() - 1))
        finally:
            self._filling = False
        self._fill_colors()

    def _fill_colors(self) -> None:
        keep = self.colors.currentRow()
        self._filling = True
        try:
            self.colors.clear()
            wangset = self.wangset
            for number, color in enumerate(wangset.colors if wangset else [], start=1):
                count = sum(1 for ids in wangset.tiles.values() if ids == full_wangid(wangset.type, number))
                item = QListWidgetItem(self._color_icon(color), color.name or f"#{number}")
                item.setToolTip(translate("TileMapEd", "{n} full tile(s)").format(n=count))
                self.colors.addItem(item)
            if self.colors.count():
                self.colors.setCurrentRow(min(max(keep, 0), self.colors.count() - 1))
        finally:
            self._filling = False
        self._update_buttons()
        has_doc = self._doc is not None and self.tileset is not None
        self.title_action("terrain.new").setEnabled(has_doc)
        self.title_action("terrain.remove").setEnabled(has_doc and self.wangset is not None)

    def _update_buttons(self) -> None:
        self.full_button.setEnabled(self.wangset is not None and self.color > 0)

    def _load_sheet(self, ts) -> None:
        self._sheet = None
        if ts is None or not ts.image:
            return
        path = Path(ts.image)
        base = self._image_base()
        if not path.is_absolute() and base is not None:
            path = Path(base) / path
        sheet = QPixmap(str(path))
        self._sheet = None if sheet.isNull() else sheet

    def _color_icon(self, color) -> QIcon:
        size = Metrics.ICON_LG
        pixmap = QPixmap(size, size)
        pixmap.fill(QColor(color.color))                      # couleur du terrain (donnée de la carte)
        ts = self.tileset
        if self._sheet is not None and ts is not None and color.tile >= 0:
            x, y, w, h = ts.tile_rect(color.tile)
            painter = QPainter(pixmap)
            painter.drawPixmap(2, 2, size - 4, size - 4, self._sheet, x, y, w, h)
            painter.end()
        return QIcon(pixmap)
