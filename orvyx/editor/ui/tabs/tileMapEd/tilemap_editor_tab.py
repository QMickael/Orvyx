"""
tilemap_editor_tab.py
═════════════════════
Widget principal de TileMapEd — s'intègre dans OrvyxEd comme SpriteEditorTab.

Architecture :
  ┌─────────────────────────────────────────────────────┐
  │  Menu bar  │  Toolbar (outils + zoom + grille)       │
  ├──────────────────────────────────────────────────────┤
  │  LayersPanel  │  TilemapCanvas  │  TilesetPanel      │
  │   (gauche)   │    (centre)     │    (droite)         │
  ├──────────────────────────────────────────────────────┤
  │  Status bar (coords, zoom, outil, infos couche)      │
  └──────────────────────────────────────────────────────┘
"""
from __future__ import annotations

import json
from pathlib import Path

import qtawesome as qta

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QLabel, QMenuBar, QMenu, QToolBar,
    QFileDialog, QInputDialog, QMessageBox, QDialog,
    QFormLayout, QSpinBox, QDialogButtonBox, QCheckBox,
    QComboBox, QFrame, QSizePolicy, QColorDialog,
)
from PyQt6.QtGui import QAction, QKeySequence, QColor, QShortcut
from PyQt6.QtCore import Qt, QSize, pyqtSignal, QRect

from orvyx.editor.ui.theme import icon_color, get_editor_theme
from orvyx.editor.ui.tabs.tileMapEd.tilemap_document import (
    TilemapDocument, TilesetRef, TileLayer, ObjectLayer, ImageLayer,
)
from orvyx.editor.ui.tabs.tileMapEd.tilemap_canvas import (
    TilemapCanvas,
    TOOL_PENCIL, TOOL_ERASER, TOOL_FILL,
    TOOL_SELECT, TOOL_EYEDROP, TOOL_STAMP,
)
from orvyx.editor.ui.tabs.tileMapEd.tileset_panel import TilesetPanel
from orvyx.editor.ui.tabs.tileMapEd.layers_panel  import LayersPanel


# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — NOUVELLE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class NewMapDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Nouvelle carte")
        self.setModal(True)
        self.setMinimumWidth(320)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width   = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(20)
        self._height  = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(15)
        self._tw      = QSpinBox(); self._tw.setRange(1, 256);      self._tw.setValue(16)
        self._th      = QSpinBox(); self._th.setRange(1, 256);      self._th.setValue(16)

        form.addRow("Largeur (tuiles) :", self._width)
        form.addRow("Hauteur (tuiles) :", self._height)
        form.addRow("Largeur d'une tuile (px) :", self._tw)
        form.addRow("Hauteur d'une tuile (px) :", self._th)
        lo.addLayout(form)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lo.addWidget(btns)

        self._apply_style()

    def _apply_style(self):
        self.setStyleSheet("""
            QDialog { background:#1e1e2e; color:#cdd6f4; }
            QLabel  { color:#cdd6f4; font-size:12px; }
            QSpinBox {
                background:#252530; color:#cdd6f4;
                border:1px solid #313244; border-radius:4px;
                padding:4px 8px; font-size:12px;
            }
            QPushButton {
                background:#252530; color:#abb2bf;
                border:1px solid #313244; border-radius:4px;
                padding:5px 16px; font-size:12px;
            }
            QPushButton:hover { background:#313244; color:#cdd6f4; }
        """)

    def get_data(self) -> dict:
        return {
            "width":       self._width.value(),
            "height":      self._height.value(),
            "tile_width":  self._tw.value(),
            "tile_height": self._th.value(),
        }


# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — RESIZE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class ResizeMapDialog(QDialog):
    def __init__(self, current_w: int, current_h: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Redimensionner la carte")
        self.setModal(True)
        self.setMinimumWidth(300)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width  = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(current_w)
        self._height = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(current_h)

        form.addRow("Nouvelle largeur (tuiles) :", self._width)
        form.addRow("Nouvelle hauteur (tuiles) :", self._height)
        lo.addLayout(form)

        btns = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok |
            QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self.accept)
        btns.rejected.connect(self.reject)
        lo.addWidget(btns)

        self.setStyleSheet("""
            QDialog { background:#1e1e2e; color:#cdd6f4; }
            QLabel  { color:#cdd6f4; font-size:12px; }
            QSpinBox {
                background:#252530; color:#cdd6f4;
                border:1px solid #313244; border-radius:4px; padding:4px 8px;
            }
            QPushButton {
                background:#252530; color:#abb2bf;
                border:1px solid #313244; border-radius:4px; padding:5px 16px;
            }
            QPushButton:hover { background:#313244; color:#cdd6f4; }
        """)

    def get_data(self) -> tuple[int, int]:
        return self._width.value(), self._height.value()


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE DE STATUT
# ══════════════════════════════════════════════════════════════════════════════

class TilemapStatusBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(24)
        self.setObjectName("tm_status")

        lo = QHBoxLayout(self)
        lo.setContentsMargins(8, 0, 8, 0)
        lo.setSpacing(0)

        def _lbl(text="", hi=False):
            l = QLabel(text)
            c = "#cdd6f4" if hi else "#6c7086"
            l.setStyleSheet(f"color:{c};font-size:11px;padding:0 8px;")
            return l

        def _sep():
            l = QLabel("│")
            l.setStyleSheet("color:#313244;font-size:11px;padding:0 4px;")
            return l

        self._coord  = _lbl("—", hi=True)
        self._gid    = _lbl("GID: —")
        self._zoom   = _lbl("100 %", hi=True)
        self._tool   = _lbl("Crayon")
        self._layer  = _lbl("Layer 1")
        self._size   = _lbl("")

        lo.addWidget(self._coord)
        lo.addWidget(_sep())
        lo.addWidget(self._gid)
        lo.addWidget(_sep())
        lo.addWidget(self._layer)
        lo.addStretch()
        lo.addWidget(self._tool)
        lo.addWidget(_sep())
        lo.addWidget(self._zoom)
        lo.addWidget(_sep())
        lo.addWidget(self._size)

        self._apply_style()

    def _apply_style(self):
        self.setStyleSheet("""
            QWidget#tm_status {
                background:#181825;
                border-top:1px solid #313244;
            }
        """)

    def apply_theme(self, theme_name: str):
        self._apply_style()

    def update_coord(self, tx: int, ty: int):
        self._coord.setText(f"({tx}, {ty})")

    def update_gid(self, gid: int):
        self._gid.setText(f"GID: {gid}")

    def update_zoom(self, z: float):
        self._zoom.setText(f"{int(z * 100)} %")

    def update_tool(self, tool: str):
        names = {
            TOOL_PENCIL:  "Crayon",
            TOOL_ERASER:  "Gomme",
            TOOL_FILL:    "Remplissage",
            TOOL_SELECT:  "Sélection",
            TOOL_EYEDROP: "Pipette",
            TOOL_STAMP:   "Stamp",
        }
        self._tool.setText(names.get(tool, tool))

    def update_layer(self, name: str):
        self._layer.setText(name)

    def update_size(self, w: int, h: int, tw: int, th: int):
        self._size.setText(f"{w}×{h} tuiles  ({w*tw}×{h*th} px)")


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class TilemapEditorTab(QWidget):
    """Widget racine de TileMapEd, instancié dans MainWindow."""

    def __init__(self, app):
        super().__init__()
        self.app  = app
        self.i18n = app.i18n

        self._doc:         TilemapDocument | None = None
        self._current_gid: int  = 1
        self._current_tool: str = TOOL_PENCIL

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # Signaux app
        app.signals.theme_changed.connect(self._on_theme_changed)

        # ── Menu bar ──────────────────────────────────────────────────────
        self.menu_bar = QMenuBar()
        self.menu_bar.setMaximumHeight(30)
        # _build_menu() est appelé APRÈS la création du canvas (plus bas)

        color = icon_color(app.current_theme)

        # Coin droit menu bar : undo/redo + grille
        self._undo_btn = QPushButton()
        self._undo_btn.setIcon(qta.icon("fa5s.undo", color=color))
        self._undo_btn.setFixedSize(26, 26)
        self._undo_btn.setToolTip("Annuler  Ctrl+Z")
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self._on_undo)

        self._redo_btn = QPushButton()
        self._redo_btn.setIcon(qta.icon("fa5s.redo", color=color))
        self._redo_btn.setFixedSize(26, 26)
        self._redo_btn.setToolTip("Rétablir  Ctrl+Y")
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self._on_redo)

        self._grid_btn = QPushButton()
        self._grid_btn.setIcon(qta.icon("fa5s.th", color=color))
        self._grid_btn.setFixedSize(26, 26)
        self._grid_btn.setToolTip("Afficher / masquer la grille  G")
        self._grid_btn.setCheckable(True)
        self._grid_btn.setChecked(True)
        self._grid_btn.clicked.connect(self._on_toggle_grid)

        corner = QWidget()
        clo = QHBoxLayout(corner)
        clo.setContentsMargins(0, 0, 4, 0)
        clo.setSpacing(2)
        for b in (self._undo_btn, self._redo_btn, self._grid_btn):
            clo.addWidget(b)
        self.menu_bar.setCornerWidget(corner, Qt.Corner.TopRightCorner)

        lo.addWidget(self.menu_bar)

        # ── Toolbar outils ────────────────────────────────────────────────
        self._toolbar = QWidget()
        self._toolbar.setFixedHeight(38)
        tlo = QHBoxLayout(self._toolbar)
        tlo.setContentsMargins(6, 4, 6, 4)
        tlo.setSpacing(2)
        self._build_toolbar(tlo, color)
        lo.addWidget(self._toolbar)

        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet("color:#2a2a30;")
        lo.addWidget(sep)

        # ── Splitter principal ────────────────────────────────────────────
        self._splitter = QSplitter(Qt.Orientation.Horizontal)
        self._splitter.setHandleWidth(4)
        self._splitter.setStyleSheet(
            "QSplitter::handle{background:#2a2a30;}"
            "QSplitter::handle:hover{background:#7aa2f7;}"
        )

        self._layers_panel  = LayersPanel(app)
        self._layers_panel.setMinimumWidth(180)
        self._layers_panel.setMaximumWidth(280)
        self._layers_panel.layer_selected.connect(self._on_layer_selected)
        self._layers_panel.layers_changed.connect(self._on_layers_changed)

        self._canvas = TilemapCanvas()
        self._canvas.setMinimumSize(300, 200)
        self._canvas.tile_hovered.connect(self._on_tile_hovered)
        self._canvas.tile_painted.connect(self._on_tile_painted)
        self._canvas.tile_picked.connect(self._on_tile_picked)
        self._canvas.undo_redo_changed.connect(self._refresh_undo_redo)

        self._tileset_panel = TilesetPanel(app)
        self._tileset_panel.setMinimumWidth(200)
        self._tileset_panel.setMaximumWidth(400)
        self._tileset_panel.tile_selected.connect(self._on_tileset_tile_selected)
        self._tileset_panel.stamp_selected.connect(self._on_stamp_selected)

        self._splitter.addWidget(self._layers_panel)
        self._splitter.addWidget(self._canvas)
        self._splitter.addWidget(self._tileset_panel)
        self._splitter.setStretchFactor(0, 0)
        self._splitter.setStretchFactor(1, 1)
        self._splitter.setStretchFactor(2, 0)
        lo.addWidget(self._splitter, 1)

        # ── Status bar ────────────────────────────────────────────────────
        self._status = TilemapStatusBar()
        lo.addWidget(self._status)


        # Outil par défaut (canvas disponible)
        self._select_tool(TOOL_PENCIL, emit=False)

        # ── Menu bar (après canvas) ───────────────────────────────────────
        self._build_menu()
        # ── Raccourcis ────────────────────────────────────────────────────
        self._bind_shortcuts()

        # ── Splitter sizes initiales ──────────────────────────────────────
        self._splitter.setSizes([200, 600, 260])

        # Appliquer le thème courant
        self._on_theme_changed(app.current_theme)

    # ══════════════════════════════════════════════════════════════════════
    #  CONSTRUCTION UI
    # ══════════════════════════════════════════════════════════════════════

    def _build_menu(self):

        fm = self.menu_bar.addMenu("Fichier")
        for label, slot, sc in [
            ("Nouvelle carte…",      self._on_new_map,    "Ctrl+N"),
            ("Ouvrir…",              self._on_open,       "Ctrl+O"),
            ("Enregistrer",          self._on_save,       "Ctrl+S"),
            ("Enregistrer sous…",    self._on_save_as,    "Ctrl+Shift+S"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            fm.addAction(a)
        fm.addSeparator()
        exp = fm.addMenu("Exporter")
        for label, slot in [
            ("Exporter PNG…",       self._on_export_png),
            ("Exporter JSON…",      self._on_export_json),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            exp.addAction(a)

        mm = self.menu_bar.addMenu("Carte")
        for label, slot in [
            ("Redimensionner…",     self._on_resize_map),
            ("Propriétés…",         self._on_map_properties),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            mm.addAction(a)

        vm = self.menu_bar.addMenu("Vue")
        for label, slot, sc in [
            ("Zoom avant",   lambda: self._canvas.zoom_in(),  "Ctrl+="),
            ("Zoom arrière", lambda: self._canvas.zoom_out(), "Ctrl+-"),
            ("Ajuster",      lambda: self._canvas.zoom_fit(), "Ctrl+0"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            vm.addAction(a)

        # Shortcut Ctrl+S local
        sc = QShortcut(QKeySequence("Ctrl+S"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self._on_save)

    def _build_toolbar(self, tlo: QHBoxLayout, color: str):
        """Crée les boutons d'outils dans la toolbar."""
        self._tool_btns: dict[str, QPushButton] = {}

        tools = [
            (TOOL_PENCIL,  "fa5s.pen",         "Crayon  B"),
            (TOOL_ERASER,  "fa5s.eraser",      "Gomme  E"),
            (TOOL_FILL,    "fa5s.fill-drip",   "Remplissage  F"),
            (TOOL_SELECT,  "fa5s.vector-square","Sélection  S"),
            (TOOL_EYEDROP, "fa5s.eye-dropper", "Pipette  I"),
            (TOOL_STAMP,   "fa5s.stamp",        "Stamp  T"),
        ]

        for tool_id, icon_name, tip in tools:
            btn = QPushButton()
            btn.setIcon(qta.icon(icon_name, color=color))
            btn.setIconSize(QSize(16, 16))
            btn.setFixedSize(28, 28)
            btn.setToolTip(tip)
            btn.setCheckable(True)
            btn.setObjectName(f"tool_{tool_id}")
            btn.clicked.connect(lambda checked, t=tool_id: self._select_tool(t))
            tlo.addWidget(btn)
            self._tool_btns[tool_id] = btn

        # Séparateur
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color:#2a2a30;")
        tlo.addWidget(sep)

        # Zoom
        for icon_n, tip, slot in [
            ("fa5s.search-plus",  "Zoom avant  Ctrl+=", lambda: self._canvas.zoom_in()),
            ("fa5s.search-minus", "Zoom arrière  Ctrl+-", lambda: self._canvas.zoom_out()),
            ("fa5s.expand-alt",   "Ajuster  Ctrl+0",    lambda: self._canvas.zoom_fit()),
        ]:
            b = QPushButton()
            b.setIcon(qta.icon(icon_n, color=color))
            b.setIconSize(QSize(16, 16))
            b.setFixedSize(28, 28)
            b.setToolTip(tip)
            b.clicked.connect(slot)
            tlo.addWidget(b)

        tlo.addStretch()


    def _bind_shortcuts(self):
        shortcuts = [
            ("B", TOOL_PENCIL),
            ("E", TOOL_ERASER),
            ("F", TOOL_FILL),
            ("S", TOOL_SELECT),
            ("I", TOOL_EYEDROP),
            ("T", TOOL_STAMP),
        ]
        for key, tool in shortcuts:
            sc = QShortcut(QKeySequence(key), self)
            sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            sc.activated.connect(lambda t=tool: self._select_tool(t))

        sc_g = QShortcut(QKeySequence("G"), self)
        sc_g.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc_g.activated.connect(self._on_toggle_grid)

        sc_z = QShortcut(QKeySequence("Ctrl+Z"), self)
        sc_z.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc_z.activated.connect(self._on_undo)

        sc_y = QShortcut(QKeySequence("Ctrl+Y"), self)
        sc_y.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc_y.activated.connect(self._on_redo)

    # ══════════════════════════════════════════════════════════════════════
    #  THÈME
    # ══════════════════════════════════════════════════════════════════════

    def _on_theme_changed(self, theme_name: str) -> None:
        color = icon_color(theme_name)

        # Reconstruire icônes
        for btn in self._tool_btns.values():
            tool_id = btn.objectName().replace("tool_", "")
            icons = {
                TOOL_PENCIL:  "fa5s.pen",
                TOOL_ERASER:  "fa5s.eraser",
                TOOL_FILL:    "fa5s.fill-drip",
                TOOL_SELECT:  "fa5s.vector-square",
                TOOL_EYEDROP: "fa5s.eye-dropper",
                TOOL_STAMP:   "fa5s.stamp",
            }
            if tool_id in icons:
                btn.setIcon(qta.icon(icons[tool_id], color=color))

        self._undo_btn.setIcon(qta.icon("fa5s.undo",  color=color))
        self._redo_btn.setIcon(qta.icon("fa5s.redo",  color=color))
        self._grid_btn.setIcon(qta.icon("fa5s.th",    color=color))

        et = get_editor_theme(theme_name)
        bg = et["editor"]["bg"]
        self._canvas._bg_color = QColor(et["editor"].get("bg", "#16161b"))

        self._layers_panel.apply_theme(theme_name)
        self._tileset_panel.apply_theme(theme_name)
        self._status.apply_theme(theme_name)

        tb_bg = "#111114" if theme_name == "dark" else "#e8e8ec"
        sep_c = "#2a2a30" if theme_name == "dark" else "#c0c0cc"
        btn_c = "#252530" if theme_name == "dark" else "#d8d8e0"
        fg_c  = "#abb2bf" if theme_name == "dark" else "#333333"

        self._toolbar.setStyleSheet(f"""
            QWidget {{ background:{tb_bg}; border-bottom:1px solid {sep_c}; }}
            QPushButton {{
                background:{btn_c}; color:{fg_c};
                border:1px solid {sep_c}; border-radius:4px;
            }}
            QPushButton:hover   {{ background:{sep_c}; }}
            QPushButton:checked {{
                background:rgba(122,162,247,0.25);
                border-color:#7aa2f7;
            }}
        """)
        self.menu_bar.setStyleSheet(
            f"QMenuBar{{background:{tb_bg};color:{fg_c};}}"
            f"QMenuBar::item:selected{{background:{btn_c};}}"
        )
        self._canvas.update()

    # ══════════════════════════════════════════════════════════════════════
    #  OUTILS
    # ══════════════════════════════════════════════════════════════════════

    def _select_tool(self, tool: str, emit: bool = True) -> None:
        self._current_tool = tool
        for tid, btn in self._tool_btns.items():
            btn.setChecked(tid == tool)
        self._canvas.set_tool(tool)
        self._status.update_tool(tool)

    # ══════════════════════════════════════════════════════════════════════
    #  DOCUMENT
    # ══════════════════════════════════════════════════════════════════════

    def _load_doc(self, doc: TilemapDocument) -> None:
        self._doc = doc
        self._canvas.set_document(doc)
        self._layers_panel.set_document(doc)
        self._tileset_panel.set_document(doc)
        self._refresh_undo_redo()
        self._status.update_size(
            doc.width, doc.height, doc.tile_width, doc.tile_height
        )
        self._update_layer_status()

    def _update_layer_status(self) -> None:
        if not self._doc:
            return
        idx   = self._layers_panel.active_index
        layer = self._doc.layer_at(idx)
        if layer:
            self._status.update_layer(layer.name)

    # ══════════════════════════════════════════════════════════════════════
    #  SLOTS CANVAS
    # ══════════════════════════════════════════════════════════════════════

    def _on_tile_hovered(self, tx: int, ty: int) -> None:
        self._status.update_coord(tx, ty)
        self._status.update_zoom(self._canvas.zoom)

    def _on_tile_painted(self, layer_idx: int, tx: int, ty: int, gid: int) -> None:
        self._refresh_undo_redo()

    def _on_tile_picked(self, gid: int) -> None:
        self._current_gid = gid
        self._canvas.set_gid(gid)
        self._tileset_panel.select_gid(gid)
        self._status.update_gid(gid)

    # ══════════════════════════════════════════════════════════════════════
    #  SLOTS LAYERS
    # ══════════════════════════════════════════════════════════════════════

    def _on_layer_selected(self, idx: int) -> None:
        self._canvas.set_active_layer(idx)
        self._update_layer_status()

    def _on_layers_changed(self) -> None:
        self._canvas.update()
        self._update_layer_status()

    # ══════════════════════════════════════════════════════════════════════
    #  SLOTS TILESET
    # ══════════════════════════════════════════════════════════════════════

    def _on_tileset_tile_selected(self, gid: int) -> None:
        self._current_gid = gid
        self._canvas.set_gid(gid)
        self._canvas.set_stamp([[gid]])
        self._status.update_gid(gid)
        # Passer automatiquement en mode crayon si on était en eyedrop
        if self._current_tool == TOOL_EYEDROP:
            self._select_tool(TOOL_PENCIL)

    def _on_stamp_selected(self, stamp: list) -> None:
        self._canvas.set_stamp(stamp)
        self._select_tool(TOOL_STAMP)
        if stamp and stamp[0]:
            self._current_gid = stamp[0][0]
            self._status.update_gid(self._current_gid)

    # ══════════════════════════════════════════════════════════════════════
    #  UNDO / REDO
    # ══════════════════════════════════════════════════════════════════════

    def _on_undo(self) -> None:
        if self._doc:
            self._doc.undo()
            self._canvas.update()
            self._refresh_undo_redo()

    def _on_redo(self) -> None:
        if self._doc:
            self._doc.redo()
            self._canvas.update()
            self._refresh_undo_redo()

    def _refresh_undo_redo(self) -> None:
        if self._doc:
            self._undo_btn.setEnabled(self._doc.can_undo)
            self._redo_btn.setEnabled(self._doc.can_redo)
        else:
            self._undo_btn.setEnabled(False)
            self._redo_btn.setEnabled(False)

    # ══════════════════════════════════════════════════════════════════════
    #  GRILLE
    # ══════════════════════════════════════════════════════════════════════

    def _on_toggle_grid(self) -> None:
        v = self._grid_btn.isChecked()
        self._canvas.set_show_grid(v)

    # ══════════════════════════════════════════════════════════════════════
    #  MENU FICHIER
    # ══════════════════════════════════════════════════════════════════════

    def _on_new_map(self) -> None:
        dlg = NewMapDialog(self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        doc  = TilemapDocument(
            width       = data["width"],
            height      = data["height"],
            tile_width  = data["tile_width"],
            tile_height = data["tile_height"],
        )
        self._load_doc(doc)

    def _on_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Ouvrir une carte", "",
            "Cartes Tiled (*.tmj *.json);;Tous les fichiers (*)"
        )
        if not path:
            return
        try:
            doc = TilemapDocument.load(path)
            self._load_doc(doc)
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible d'ouvrir :\n{e}")

    def _on_save(self) -> None:
        if self._doc is None:
            self._on_new_map()
            return
        if self._doc.path is None:
            self._on_save_as()
            return
        try:
            self._doc.save()
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de sauvegarder :\n{e}")

    def _on_save_as(self) -> None:
        if self._doc is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Enregistrer sous…", "",
            "Cartes Tiled (*.tmj *.json);;Tous les fichiers (*)"
        )
        if not path:
            return
        if not path.endswith((".tmj", ".json")):
            path += ".tmj"
        try:
            self._doc.save(path)
        except Exception as e:
            QMessageBox.critical(self, "Erreur", f"Impossible de sauvegarder :\n{e}")

    # ══════════════════════════════════════════════════════════════════════
    #  MENU CARTE
    # ══════════════════════════════════════════════════════════════════════

    def _on_resize_map(self) -> None:
        if self._doc is None:
            return
        dlg = ResizeMapDialog(self._doc.width, self._doc.height, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        new_w, new_h = dlg.get_data()
        self._doc.resize(new_w, new_h)
        self._canvas.update()
        self._status.update_size(
            new_w, new_h, self._doc.tile_width, self._doc.tile_height
        )

    def _on_map_properties(self) -> None:
        if self._doc is None:
            QMessageBox.information(self, "Propriétés", "Aucune carte ouverte.")
            return
        doc = self._doc
        info = (
            f"Dimensions : {doc.width} × {doc.height} tuiles\n"
            f"Taille tuile : {doc.tile_width} × {doc.tile_height} px\n"
            f"Taille px : {doc.pixel_width} × {doc.pixel_height} px\n"
            f"Couches : {len(doc.layers)}\n"
            f"Tilesets : {len(doc.tilesets)}\n"
            f"Orientation : {doc.orientation}\n"
            f"Fichier : {doc.path or '(non sauvegardé)'}"
        )
        QMessageBox.information(self, "Propriétés de la carte", info)

    # ══════════════════════════════════════════════════════════════════════
    #  EXPORT
    # ══════════════════════════════════════════════════════════════════════

    def _on_export_json(self) -> None:
        if self._doc is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter JSON", "",
            "JSON (*.json *.tmj)"
        )
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps(self._doc.to_tiled_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            QMessageBox.information(self, "Export", f"Exporté :\n{path}")
        except Exception as e:
            QMessageBox.critical(self, "Erreur", str(e))

    def _on_export_png(self) -> None:
        """Exporte la carte aplatie en PNG via QPixmap."""
        if self._doc is None:
            return
        from PyQt6.QtGui import QPixmap
        from PyQt6.QtCore import QSize

        path, _ = QFileDialog.getSaveFileName(
            self, "Exporter PNG", "", "Images PNG (*.png)"
        )
        if not path:
            return

        pw = self._doc.pixel_width
        ph = self._doc.pixel_height
        if pw <= 0 or ph <= 0:
            return

        pm = QPixmap(pw, ph)
        pm.fill(QColor(0, 0, 0, 0))

        from PyQt6.QtGui import QPainter
        painter = QPainter(pm)
        # Rendre temporairement le canvas dans le pixmap
        # On sauvegarde l'état du canvas et on force le rendu à 1:1
        old_zoom = self._canvas._zoom
        old_ox   = self._canvas._ox
        old_oy   = self._canvas._oy

        self._canvas._zoom = 1.0
        self._canvas._ox   = 0.0
        self._canvas._oy   = 0.0

        self._canvas.render(painter)

        self._canvas._zoom = old_zoom
        self._canvas._ox   = old_ox
        self._canvas._oy   = old_oy

        painter.end()

        if pm.save(path, "PNG"):
            QMessageBox.information(self, "Export", f"Image exportée :\n{path}")
        else:
            QMessageBox.critical(self, "Erreur", "Impossible d'écrire le PNG.")