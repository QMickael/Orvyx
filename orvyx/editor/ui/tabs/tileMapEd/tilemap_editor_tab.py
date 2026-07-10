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

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QLabel, QMenuBar, QMenu, QToolBar,
    QFileDialog, QInputDialog, QMessageBox, QDialog,
    QFormLayout, QSpinBox, QDialogButtonBox, QCheckBox,
    QComboBox, QFrame, QSizePolicy, QColorDialog,
)
from PySide6.QtGui import QAction, QKeySequence, QColor, QShortcut
from PySide6.QtCore import Qt, QSize, Signal, QRect

from orvyx.editor.ui.theme import icon_color, get_editor_theme, get_chrome_colors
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

TOOL_I18N_KEYS = {
    TOOL_PENCIL:  "tilemapEd.toolbar.pencil",
    TOOL_ERASER:  "tilemapEd.toolbar.eraser",
    TOOL_FILL:    "tilemapEd.toolbar.fill",
    TOOL_SELECT:  "tilemapEd.toolbar.select",
    TOOL_EYEDROP: "tilemapEd.toolbar.eyedrop",
    TOOL_STAMP:   "tilemapEd.toolbar.stamp",
}

# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — NOUVELLE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class NewMapDialog(QDialog):
    def __init__(self, i18n, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.setWindowTitle(self.i18n.t("tilemapEd.dialog.newMap.title"))
        self.setModal(True)
        self.setMinimumWidth(320)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width   = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(20)
        self._height  = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(15)
        self._tw      = QSpinBox(); self._tw.setRange(1, 256);      self._tw.setValue(16)
        self._th      = QSpinBox(); self._th.setRange(1, 256);      self._th.setValue(16)

        form.addRow(self.i18n.t("tilemapEd.dialog.newMap.width"), self._width)
        form.addRow(self.i18n.t("tilemapEd.dialog.newMap.height"), self._height)
        form.addRow(self.i18n.t("tilemapEd.dialog.newMap.tileWidth"), self._tw)
        form.addRow(self.i18n.t("tilemapEd.dialog.newMap.tileHeight"), self._th)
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
        et = get_editor_theme(self._theme_name if hasattr(self, "_theme_name") else "dark")["app"]
        self.setStyleSheet(f"""
            QWidget#tm_status {{
                background:{et['surface']};
                border-top:1px solid {et['border']};
            }}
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
        self.setWindowTitle(self.i18n.t("tilemapEd.dialog.resizeMap.title"))
        self.setModal(True)
        self.setMinimumWidth(300)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width  = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(current_w)
        self._height = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(current_h)

        form.addRow(self.i18n.t("tilemapEd.dialog.resizeMap.width"), self._width)
        form.addRow(self.i18n.t("tilemapEd.dialog.resizeMap.height"), self._height)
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
    def __init__(self, i18n, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self._theme_name = "dark"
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
        self._layer  = _lbl(self.i18n.t("tilemapEd.status.layerDefault"))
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
        et = get_editor_theme(self._theme_name)["app"]
        self.setStyleSheet(f"""
            QWidget#tm_status {{
                background:{et['surface']};
                border-top:1px solid {et['border']};
            }}
        """)
        for lbl, hi in [(self._coord, True), (self._gid, False), (self._zoom, True),
                        (self._tool, False), (self._layer, False), (self._size, False)]:
            c = et["fg"] if hi else et["fg_dim"]
            lbl.setStyleSheet(f"color:{c};font-size:11px;padding:0 8px;")

    def apply_theme(self, theme_name: str):
        self._theme_name = theme_name
        self._apply_style()

    def update_coord(self, tx: int, ty: int):
        self._coord.setText(f"({tx}, {ty})")

    def update_gid(self, gid: int):
        self._gid.setText(self.i18n.t("tilemapEd.status.gidPrefix") + str(gid))

    def update_zoom(self, z: float):
        self._zoom.setText(f"{int(z * 100)} %")

    def update_tool(self, tool: str):
        self._tool.setText(self.i18n.t(TOOL_I18N_KEYS.get(tool, tool)))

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
        self._status = TilemapStatusBar(self.i18n)

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # Signaux app
        app.signals.theme_changed.connect(self._on_theme_changed)
        app.signals.language_changed.connect(self._on_language_changed)

        # ── Menu bar ──────────────────────────────────────────────────────
        self.menu_bar = QMenuBar()
        self.menu_bar.setMaximumHeight(30)
        # _build_menu() est appelé APRÈS la création du canvas (plus bas)

        color = icon_color(app.current_theme)

        # Coin droit menu bar : undo/redo + grille
        self._undo_btn = QPushButton()
        self._undo_btn.setIcon(qta.icon("fa5s.undo", color=color))
        self._undo_btn.setFixedSize(26, 26)
        self._undo_btn.setObjectName("icon_btn")
        self._undo_btn.setToolTip(self.i18n.t("tilemapEd.menubar.undo"))
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self._on_undo)

        self._redo_btn = QPushButton()
        self._redo_btn.setIcon(qta.icon("fa5s.redo", color=color))
        self._redo_btn.setFixedSize(26, 26)
        self._redo_btn.setObjectName("icon_btn")
        self._redo_btn.setToolTip(self.i18n.t("tilemapEd.menubar.redo"))
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self._on_redo)

        self._grid_btn = QPushButton()
        self._grid_btn.setIcon(qta.icon("fa5s.th", color=color))
        self._grid_btn.setFixedSize(26, 26)
        self._grid_btn.setObjectName("icon_btn")
        self._grid_btn.setToolTip(self.i18n.t("tilemapEd.menubar.toggleGrid"))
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

        self._canvas = TilemapCanvas(self.i18n)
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
        self._status = TilemapStatusBar(self.i18n)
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
        fm = self.menu_bar.addMenu(self.i18n.t("tilemapEd.menu.file"))
        for label, slot, sc in [
            (self.i18n.t("tilemapEd.menu.file.new"),    self._on_new_map, "Ctrl+N"),
            (self.i18n.t("tilemapEd.menu.file.open"),   self._on_open,    "Ctrl+O"),
            (self.i18n.t("tilemapEd.menu.file.save"),   self._on_save,    "Ctrl+S"),
            (self.i18n.t("tilemapEd.menu.file.saveAs"), self._on_save_as, "Ctrl+Shift+S"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            fm.addAction(a)
        fm.addSeparator()
        exp = fm.addMenu(self.i18n.t("tilemapEd.menu.file.export"))
        for label, slot in [
            (self.i18n.t("tilemapEd.menu.file.exportPng"),  self._on_export_png),
            (self.i18n.t("tilemapEd.menu.file.exportJson"), self._on_export_json),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            exp.addAction(a)

        mm = self.menu_bar.addMenu(self.i18n.t("tilemapEd.menu.map"))
        for label, slot in [
            (self.i18n.t("tilemapEd.menu.map.resize"),     self._on_resize_map),
            (self.i18n.t("tilemapEd.menu.map.properties"), self._on_map_properties),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            mm.addAction(a)

        vm = self.menu_bar.addMenu(self.i18n.t("tilemapEd.menu.view"))
        for label, slot, sc in [
            (self.i18n.t("tilemapEd.menu.view.zoomIn"),  lambda: self._canvas.zoom_in(),  "Ctrl+="),
            (self.i18n.t("tilemapEd.menu.view.zoomOut"), lambda: self._canvas.zoom_out(), "Ctrl+-"),
            (self.i18n.t("tilemapEd.menu.view.zoomFit"), lambda: self._canvas.zoom_fit(), "Ctrl+0"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            vm.addAction(a)

        sc = QShortcut(QKeySequence("Ctrl+S"), self)
        sc.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        sc.activated.connect(self._on_save)

    def _build_toolbar(self, tlo: QHBoxLayout, color: str):
        """Crée les boutons d'outils dans la toolbar."""
        self._tool_btns: dict[str, QPushButton] = {}
        self._zoom_btns: list[tuple[QPushButton, str]] = []

        tools = [
            (TOOL_PENCIL,  "fa5s.pen"),
            (TOOL_ERASER,  "fa5s.eraser"),
            (TOOL_FILL,    "fa5s.fill-drip"),
            (TOOL_SELECT,  "fa5s.vector-square"),
            (TOOL_EYEDROP, "fa5s.eye-dropper"),
            (TOOL_STAMP,   "fa5s.stamp"),
        ]

        for tool_id, icon_name in tools:
            btn = QPushButton()
            btn.setIcon(qta.icon(icon_name, color=color))
            btn.setIconSize(QSize(16, 16))
            btn.setFixedSize(28, 28)
            btn.setObjectName("icon_btn")
            btn.setToolTip(self.i18n.t(TOOL_I18N_KEYS[tool_id]))
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked, t=tool_id: self._select_tool(t))
            tlo.addWidget(btn)
            self._tool_btns[tool_id] = btn

        # Séparateur
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.VLine)
        sep.setStyleSheet("color:#2a2a30;")
        tlo.addWidget(sep)

        # Zoom
        for icon_n, key, slot in [
            ("fa5s.search-plus",  "tilemapEd.toolbar.zoomIn",  lambda: self._canvas.zoom_in()),
            ("fa5s.search-minus", "tilemapEd.toolbar.zoomOut", lambda: self._canvas.zoom_out()),
            ("fa5s.expand-alt",   "tilemapEd.toolbar.zoomFit", lambda: self._canvas.zoom_fit()),
        ]:
            b = QPushButton()
            b.setIcon(qta.icon(icon_n, color=color))
            b.setIconSize(QSize(16, 16))
            b.setFixedSize(28, 28)
            b.setObjectName("icon_btn")
            b.setToolTip(self.i18n.t(key))
            b.clicked.connect(slot)
            tlo.addWidget(b)
            self._zoom_btns.append((b, key))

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

        for tool_id, btn in self._tool_btns.items():
            if tool_id in TOOL_I18N_KEYS:
                icons = {
                    TOOL_PENCIL:  "fa5s.pen",
                    TOOL_ERASER:  "fa5s.eraser",
                    TOOL_FILL:    "fa5s.fill-drip",
                    TOOL_SELECT:  "fa5s.vector-square",
                    TOOL_EYEDROP: "fa5s.eye-dropper",
                    TOOL_STAMP:   "fa5s.stamp",
                }
                btn.setIcon(qta.icon(icons[tool_id], color=color))

        self._undo_btn.setIcon(qta.icon("fa5s.undo",  color=color))
        self._redo_btn.setIcon(qta.icon("fa5s.redo",  color=color))
        self._grid_btn.setIcon(qta.icon("fa5s.th",    color=color))

        et = get_editor_theme(theme_name)
        self._canvas.apply_theme(theme_name)

        self._layers_panel.apply_theme(theme_name)
        self._tileset_panel.apply_theme(theme_name)
        self._status.apply_theme(theme_name)

        c = get_chrome_colors(theme_name)

        self._toolbar.setStyleSheet(f"""
            QWidget {{ background:{c['bg']}; border-bottom:1px solid {c['border']}; }}
            QPushButton {{
                background:{c['btn_bg']}; color:{c['fg']};
                border:1px solid {c['border']}; border-radius:4px;
                padding: 0;
            }}
            QPushButton:hover   {{ background:{c['border']}; }}
            QPushButton:checked {{
                background:rgba(122,162,247,0.25);
                border-color:{c['accent']};
            }}
        """)
        self.menu_bar.setStyleSheet(
            f"QMenuBar{{background:{c['bg']};color:{c['fg']};}}"
            f"QMenuBar::item:selected{{background:{c['btn_bg']};}}"
        )
        self._canvas.update()

    # ══════════════════════════════════════════════════════════════════════
    #  LANGUE
    # ══════════════════════════════════════════════════════════════════════
    def _on_language_changed(self, lang: str) -> None:
        self.menu_bar.clear()
        self._build_menu()

        self._undo_btn.setToolTip(self.i18n.t("tilemapEd.menubar.undo"))
        self._redo_btn.setToolTip(self.i18n.t("tilemapEd.menubar.redo"))
        self._grid_btn.setToolTip(self.i18n.t("tilemapEd.menubar.toggleGrid"))

        for tool_id, btn in self._tool_btns.items():
            btn.setToolTip(self.i18n.t(TOOL_I18N_KEYS[tool_id]))

        for btn, key in self._zoom_btns:
            btn.setToolTip(self.i18n.t(key))

        self._status.update_tool(self._current_tool)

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

    def _on_open(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, self.i18n.t("tilemapEd.dialog.open.title"), "",
            self.i18n.t("tilemapEd.dialog.open.filter")
        )
        if not path:
            return
        try:
            doc = TilemapDocument.load(path)
            self._load_doc(doc)
        except Exception as e:
            QMessageBox.critical(self, self.i18n.t("tilemapEd.error.title"),
                                self.i18n.t("tilemapEd.error.open").format(error=e))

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
            QMessageBox.critical(self, self.i18n.t("tilemapEd.error.title"),
                                self.i18n.t("tilemapEd.error.save").format(error=e))

    def _on_save_as(self) -> None:
        if self._doc is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.t("tilemapEd.dialog.saveAs.title"), "",
            self.i18n.t("tilemapEd.dialog.saveAs.filter")
        )
        if not path:
            return
        if not path.endswith((".tmj", ".json")):
            path += ".tmj"
        try:
            self._doc.save(path)
        except Exception as e:
            QMessageBox.critical(self, self.i18n.t("tilemapEd.error.title"),
                                self.i18n.t("tilemapEd.error.save").format(error=e))


    # ══════════════════════════════════════════════════════════════════════
    #  MENU CARTE
    # ══════════════════════════════════════════════════════════════════════

    def _on_new_map(self) -> None:
        dlg = NewMapDialog(self.i18n, self)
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

    def _on_resize_map(self) -> None:
        if self._doc is None:
            return
        dlg = ResizeMapDialog(self.i18n, self._doc.width, self._doc.height, self)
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
            QMessageBox.information(self, self.i18n.t("tilemapEd.properties.none.title"),
                                    self.i18n.t("tilemapEd.properties.none.text"))
            return
        doc = self._doc
        info = "\n".join([
            self.i18n.t("tilemapEd.properties.dimensions").format(w=doc.width, h=doc.height),
            self.i18n.t("tilemapEd.properties.tileSize").format(w=doc.tile_width, h=doc.tile_height),
            self.i18n.t("tilemapEd.properties.pixelSize").format(w=doc.pixel_width, h=doc.pixel_height),
            self.i18n.t("tilemapEd.properties.layers").format(count=len(doc.layers)),
            self.i18n.t("tilemapEd.properties.tilesets").format(count=len(doc.tilesets)),
            self.i18n.t("tilemapEd.properties.orientation").format(orientation=doc.orientation),
            self.i18n.t("tilemapEd.properties.file").format(
                path=doc.path or self.i18n.t("tilemapEd.properties.notSaved")
            ),
        ])
        QMessageBox.information(self, self.i18n.t("tilemapEd.properties.title"), info)


    # ══════════════════════════════════════════════════════════════════════
    #  EXPORT
    # ══════════════════════════════════════════════════════════════════════
    def _on_export_json(self) -> None:
        if self._doc is None:
            return
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.t("tilemapEd.dialog.exportJson.title"), "", "JSON (*.json *.tmj)"
        )
        if not path:
            return
        try:
            Path(path).write_text(
                json.dumps(self._doc.to_tiled_dict(), indent=2, ensure_ascii=False),
                encoding="utf-8"
            )
            QMessageBox.information(self, self.i18n.t("tilemapEd.export.title"),
                                    self.i18n.t("tilemapEd.export.success").format(path=path))
        except Exception as e:
            QMessageBox.critical(self, self.i18n.t("tilemapEd.error.title"), str(e))

    def _on_export_png(self) -> None:
        if self._doc is None:
            return
        from PySide6.QtGui import QPixmap
        path, _ = QFileDialog.getSaveFileName(
            self, self.i18n.t("tilemapEd.dialog.exportPng.title"), "",
            self.i18n.t("tilemapEd.dialog.exportPng.filter")
        )
        if not path:
            return
        pw = self._doc.pixel_width
        ph = self._doc.pixel_height
        if pw <= 0 or ph <= 0:
            return
        pm = QPixmap(pw, ph)
        pm.fill(QColor(0, 0, 0, 0))
        from PySide6.QtGui import QPainter
        painter = QPainter(pm)
        old_zoom, old_ox, old_oy = self._canvas._zoom, self._canvas._ox, self._canvas._oy
        self._canvas._zoom, self._canvas._ox, self._canvas._oy = 1.0, 0.0, 0.0
        self._canvas.render(painter)
        self._canvas._zoom, self._canvas._ox, self._canvas._oy = old_zoom, old_ox, old_oy
        painter.end()
        if pm.save(path, "PNG"):
            QMessageBox.information(self, self.i18n.t("tilemapEd.export.title"),
                                    self.i18n.t("tilemapEd.export.success").format(path=path))
        else:
            QMessageBox.critical(self, self.i18n.t("tilemapEd.error.title"),
                                self.i18n.t("tilemapEd.error.png"))