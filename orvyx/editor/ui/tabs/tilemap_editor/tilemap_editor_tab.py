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
import logging
from pathlib import Path

from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

import qtawesome as qta

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QSplitter,
    QPushButton, QLabel, QMenuBar, QMessageBox, QDialog,
    QFormLayout, QSpinBox, QDialogButtonBox, QFrame,
)
from PySide6.QtGui import QAction, QKeySequence, QColor, QShortcut
from PySide6.QtCore import Qt, QSize

from orvyx.editor.ui.theme import icon_color, get_editor_theme, get_chrome_colors
from orvyx.core.fileio import atomic_write_json
from orvyx.core.tilemap import (
    TilemapDocument,
)
from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import (
    TilemapCanvas,
    TOOL_PENCIL, TOOL_ERASER, TOOL_FILL,
    TOOL_SELECT, TOOL_EYEDROP, TOOL_STAMP,
)
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.tilemap_editor.tileset_panel import TilesetPanel
from orvyx.editor.ui.tabs.tilemap_editor.layers_panel  import LayersPanel

log = logging.getLogger(__name__)

TOOL_I18N_KEYS = {
    TOOL_PENCIL:  QT_TRANSLATE_NOOP("TileMapEd", "Pencil  B"),
    TOOL_ERASER:  QT_TRANSLATE_NOOP("TileMapEd", "Eraser  E"),
    TOOL_FILL:    QT_TRANSLATE_NOOP("TileMapEd", "Fill  F"),
    TOOL_SELECT:  QT_TRANSLATE_NOOP("TileMapEd", "Select  S"),
    TOOL_EYEDROP: QT_TRANSLATE_NOOP("TileMapEd", "Eyedropper  I"),
    TOOL_STAMP:   QT_TRANSLATE_NOOP("TileMapEd", "Stamp  T"),
}

# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — NOUVELLE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class NewMapDialog(QDialog):
    def __init__(self, parent=None, *, tile_size: int = 16):
        """``tile_size`` : taille de tuile pré-remplie (réglage « Tile Size »)."""
        super().__init__(parent)
        self.setWindowTitle(translate("TileMapEd", "New map"))
        self.setModal(True)
        self.setMinimumWidth(320)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width   = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(20)
        self._height  = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(15)
        self._tw      = QSpinBox(); self._tw.setRange(1, 256);      self._tw.setValue(tile_size)
        self._th      = QSpinBox(); self._th.setRange(1, 256);      self._th.setValue(tile_size)

        form.addRow(translate("TileMapEd", "Width (tiles):"), self._width)
        form.addRow(translate("TileMapEd", "Height (tiles):"), self._height)
        form.addRow(translate("TileMapEd", "Tile width (px):"), self._tw)
        form.addRow(translate("TileMapEd", "Tile height (px):"), self._th)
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
        self.setWindowTitle(translate("TileMapEd", "Resize map"))
        self.setModal(True)
        self.setMinimumWidth(300)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(10)

        self._width  = QSpinBox(); self._width.setRange(1, 1000);  self._width.setValue(current_w)
        self._height = QSpinBox(); self._height.setRange(1, 1000); self._height.setValue(current_h)

        form.addRow(translate("TileMapEd", "New width (tiles):"), self._width)
        form.addRow(translate("TileMapEd", "New height (tiles):"), self._height)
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
        self._layer  = _lbl(translate("TileMapEd", "Layer 1"))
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
        self._gid.setText(translate("TileMapEd", "GID: ") + str(gid))

    def update_zoom(self, z: float):
        self._zoom.setText(f"{int(z * 100)} %")

    def update_tool(self, tool: str):
        self._tool.setText(translate("TileMapEd", TOOL_I18N_KEYS.get(tool, tool)))

    def update_layer(self, name: str):
        self._layer.setText(name)

    def update_size(self, w: int, h: int, tw: int, th: int):
        self._size.setText(f"{w}×{h} tuiles  ({w*tw}×{h*th} px)")


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class TilemapEditorTab(BaseEditorTab):
    """Widget racine de TileMapEd, instancié dans MainWindow."""

    session_key = "tilemaped"

    def __init__(self, app):
        super().__init__(app)

        self._doc:         TilemapDocument | None = None
        self._current_gid: int  = 1
        self._current_tool: str = TOOL_PENCIL
        self._status = TilemapStatusBar()

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)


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
        self._undo_btn.setToolTip(translate("TileMapEd", "Undo  Ctrl+Z"))
        self._undo_btn.setEnabled(False)
        self._undo_btn.clicked.connect(self._on_undo)

        self._redo_btn = QPushButton()
        self._redo_btn.setIcon(qta.icon("fa5s.redo", color=color))
        self._redo_btn.setFixedSize(26, 26)
        self._redo_btn.setObjectName("icon_btn")
        self._redo_btn.setToolTip(translate("TileMapEd", "Redo  Ctrl+Y"))
        self._redo_btn.setEnabled(False)
        self._redo_btn.clicked.connect(self._on_redo)

        self._grid_btn = QPushButton()
        self._grid_btn.setIcon(qta.icon("fa5s.th", color=color))
        self._grid_btn.setFixedSize(26, 26)
        self._grid_btn.setObjectName("icon_btn")
        self._grid_btn.setToolTip(translate("TileMapEd", "Show / hide grid  G"))
        self._grid_btn.setCheckable(True)
        self._grid_btn.setChecked(True)
        self._grid_btn.clicked.connect(self._on_toggle_grid)

        corner = QWidget(self.menu_bar)  # parent requis : PySide6 ne prend pas la propriété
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
        self.apply_theme(app.current_theme)

    # ══════════════════════════════════════════════════════════════════════
    #  CONSTRUCTION UI
    # ══════════════════════════════════════════════════════════════════════

    def _build_menu(self):
        fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
        for label, slot, sc in [
            (translate("TileMapEd", "New map…"),    self._on_new_map, "Ctrl+N"),
            (translate("TileMapEd", "Open…"),   self._on_open,    "Ctrl+O"),
            (translate("TileMapEd", "Save"),   self._on_save,    "Ctrl+S"),
            (translate("TileMapEd", "Save as…"), self._on_save_as, "Ctrl+Shift+S"),
        ]:
            a = QAction(label, self)
            a.setShortcut(sc)
            a.triggered.connect(slot)
            fm.addAction(a)
        fm.addSeparator()
        exp = fm.addMenu(translate("TileMapEd", "Export", "tilemapEd.menu.file.export"))
        for label, slot in [
            (translate("TileMapEd", "Export PNG…"),  self._on_export_png),
            (translate("TileMapEd", "Export JSON…"), self._on_export_json),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            exp.addAction(a)

        mm = self.menu_bar.addMenu(translate("TileMapEd", "Map"))
        for label, slot in [
            (translate("TileMapEd", "Resize…"),     self._on_resize_map),
            (translate("TileMapEd", "Properties…"), self._on_map_properties),
        ]:
            a = QAction(label, self)
            a.triggered.connect(slot)
            mm.addAction(a)

        vm = self.menu_bar.addMenu(translate("TileMapEd", "View"))
        for label, slot, sc in [
            (translate("TileMapEd", "Zoom in"),  lambda: self._canvas.zoom_in(),  "Ctrl+="),
            (translate("TileMapEd", "Zoom out"), lambda: self._canvas.zoom_out(), "Ctrl+-"),
            (translate("TileMapEd", "Fit"), lambda: self._canvas.zoom_fit(), "Ctrl+0"),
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
            btn.setToolTip(translate("TileMapEd", TOOL_I18N_KEYS[tool_id]))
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
            ("fa5s.search-plus",  QT_TRANSLATE_NOOP("TileMapEd", "Zoom in  Ctrl+="),  lambda: self._canvas.zoom_in()),
            ("fa5s.search-minus", QT_TRANSLATE_NOOP("TileMapEd", "Zoom out  Ctrl+-"), lambda: self._canvas.zoom_out()),
            ("fa5s.expand-alt",   QT_TRANSLATE_NOOP("TileMapEd", "Fit  Ctrl+0"), lambda: self._canvas.zoom_fit()),
        ]:
            b = QPushButton()
            b.setIcon(qta.icon(icon_n, color=color))
            b.setIconSize(QSize(16, 16))
            b.setFixedSize(28, 28)
            b.setObjectName("icon_btn")
            b.setToolTip(translate("TileMapEd", key))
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

    def apply_theme(self, theme_name: str) -> None:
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
    def retranslate(self, lang: str) -> None:
        self.menu_bar.clear()
        self._build_menu()

        self._undo_btn.setToolTip(translate("TileMapEd", "Undo  Ctrl+Z"))
        self._redo_btn.setToolTip(translate("TileMapEd", "Redo  Ctrl+Y"))
        self._grid_btn.setToolTip(translate("TileMapEd", "Show / hide grid  G"))

        for tool_id, btn in self._tool_btns.items():
            btn.setToolTip(translate("TileMapEd", TOOL_I18N_KEYS[tool_id]))

        for btn, key in self._zoom_btns:
            btn.setToolTip(translate("TileMapEd", key))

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

    # ── Modifications non enregistrées ────────────────────────────────────

    def maybe_save(self) -> bool:
        """Carte modifiée : propose de l'enregistrer. ``False`` = annulé."""
        if self._doc is None or not self._doc.modified:
            return True
        name = self._doc.path.name if self._doc.path else translate("TileMapEd", "Untitled map")
        choice = self.ask_save_changes(name)
        if choice == "cancel":
            return False
        if choice == "save":
            self._on_save()
            return not self._doc.modified
        return True

    def can_close(self) -> bool:
        return self.maybe_save()

    # ── Session ───────────────────────────────────────────────────────────

    def session_splitters(self):
        return [self._splitter]

    def session_state(self) -> dict:
        path = self._doc.path if self._doc is not None else None
        return {**super().session_state(), "map": str(path) if path else ""}

    def restore_session_state(self, state: dict) -> None:
        super().restore_session_state(state)
        path = state.get("map")
        if isinstance(path, str) and path and Path(path).is_file():
            try:
                self._load_doc(TilemapDocument.load(path))
            except Exception as e:          # carte devenue illisible : on l'ignore
                log.warning("Carte de la session non rouverte (%s) : %s", path, e)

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
        if not self.maybe_save():
            return
        path = self.app.file_manager.open_file(
            self, translate("TileMapEd", "Open a map"),
            translate("TileMapEd", "Tiled maps (*.tmj *.json);;All files (*)"), kind="tilemap")
        if not path:
            return
        try:
            doc = TilemapDocument.load(path)
            self._load_doc(doc)
        except Exception as e:
            QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                translate("TileMapEd", "Could not open:\n{error}").format(error=e))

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
            QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                translate("TileMapEd", "Could not save:\n{error}").format(error=e))

    def _on_save_as(self) -> None:
        if self._doc is None:
            return
        path = self.app.file_manager.save_file(
            self, translate("TileMapEd", "Save as…"),
            translate("TileMapEd", "Tiled maps (*.tmj *.json);;All files (*)"), kind="tilemap")
        if not path:
            return
        if not path.endswith((".tmj", ".json")):
            path += ".tmj"
        try:
            self._doc.save(path)
        except Exception as e:
            QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                translate("TileMapEd", "Could not save:\n{error}").format(error=e))


    # ══════════════════════════════════════════════════════════════════════
    #  MENU CARTE
    # ══════════════════════════════════════════════════════════════════════

    def _on_new_map(self) -> None:
        if not self.maybe_save():
            return
        dlg = NewMapDialog(self, tile_size=self.app.settings.get("tilemap.tile_size"))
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
            QMessageBox.information(self, translate("TileMapEd", "Properties"),
                                    translate("TileMapEd", "No map open."))
            return
        doc = self._doc
        info = "\n".join([
            translate("TileMapEd", "Dimensions: {w} × {h} tiles").format(w=doc.width, h=doc.height),
            translate("TileMapEd", "Tile size: {w} × {h} px").format(w=doc.tile_width, h=doc.tile_height),
            translate("TileMapEd", "Pixel size: {w} × {h} px").format(w=doc.pixel_width, h=doc.pixel_height),
            translate("TileMapEd", "Layers: {count}").format(count=len(doc.layers)),
            translate("TileMapEd", "Tilesets: {count}").format(count=len(doc.tilesets)),
            translate("TileMapEd", "Orientation: {orientation}").format(orientation=doc.orientation),
            translate("TileMapEd", "File: {path}").format(
                path=doc.path or translate("TileMapEd", "(not saved)")
            ),
        ])
        QMessageBox.information(self, translate("TileMapEd", "Map properties"), info)


    # ══════════════════════════════════════════════════════════════════════
    #  EXPORT
    # ══════════════════════════════════════════════════════════════════════
    def _on_export_json(self) -> None:
        if self._doc is None:
            return
        path = self.app.file_manager.save_file(
            self, translate("TileMapEd", "Export JSON"), "JSON (*.json *.tmj)", kind="export")
        if not path:
            return
        try:
            atomic_write_json(path, self._doc.to_tiled_dict())
            QMessageBox.information(self, translate("TileMapEd", "Export"),
                                    translate("TileMapEd", "Exported:\n{path}").format(path=path))
        except Exception as e:
            QMessageBox.critical(self, translate("TileMapEd", "Error"), str(e))

    def _on_export_png(self) -> None:
        if self._doc is None:
            return
        from PySide6.QtGui import QPixmap
        path = self.app.file_manager.save_file(
            self, translate("TileMapEd", "Export PNG"),
            translate("TileMapEd", "PNG images (*.png)"), kind="export")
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
            QMessageBox.information(self, translate("TileMapEd", "Export"),
                                    translate("TileMapEd", "Exported:\n{path}").format(path=path))
        else:
            QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                translate("TileMapEd", "Could not write PNG."))