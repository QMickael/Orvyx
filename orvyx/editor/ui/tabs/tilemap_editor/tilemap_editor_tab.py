"""
tilemap_editor_tab.py
═════════════════════
Widget principal de TileMapEd — s'intègre dans OrvyxEd comme SpriteEditorTab.

Architecture (fenêtre interne, pour les panneaux ancrables) :
  ┌──────────────────────────────────────────────────────┐
  │  Menu bar                                            │
  │  OrvyxToolBar : outils │ zoom │ … │ annuler, grille  │
  ├────────────┬───────────────────────┬─────────────────┤
  │ LayersPanel│     TilemapCanvas     │  TilesetPanel   │
  │   (dock)   │       (centre)        │  ObjectPanel    │
  ├────────────┴───────────────────────┴─────────────────┤
  │  OrvyxStatusBar : position, GID, couche, outil, zoom │
  └──────────────────────────────────────────────────────┘

Apparence : composants communs et rôles du ThemeManager uniquement (aucune
couleur en dur) ; textes traduits dans le contexte « TileMapEd ».
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QMainWindow, QMenuBar, QMessageBox,
    QSpinBox, QVBoxLayout,
)

from orvyx.core.fileio import atomic_write_json
from orvyx.core.tilemap import TilemapDocument
from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.backend.settings import WHEEL_ZOOM
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.tilemap_editor.layers_panel import LayersPanel
from orvyx.editor.ui.tabs.tilemap_editor.object_panel import ObjectPanel
from orvyx.editor.ui.tabs.tilemap_editor.object_tools import (
    OBJECT_TOOLS, TOOL_OBJECT_ELLIPSE, TOOL_OBJECT_POINT, TOOL_OBJECT_POLYGON, TOOL_OBJECT_RECT,
    TOOL_OBJECT_SELECT, TOOL_OBJECT_TILE,
)
from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import (
    TOOL_EYEDROP, TOOL_ERASER, TOOL_FILL, TOOL_PENCIL, TOOL_RELIEF, TOOL_SELECT, TOOL_STAMP,
    TOOL_TERRAIN,
    TilemapCanvas,
)
from orvyx.editor.ui.tabs.tilemap_editor.terrains_panel import TerrainsPanel
from orvyx.editor.ui.tabs.tilemap_editor.tileset_panel import TilesetPanel

log = logging.getLogger(__name__)

#: Outil → (texte source, icône, raccourci)
TOOLS = {
    TOOL_PENCIL:  (QT_TRANSLATE_NOOP("TileMapEd", "Pencil"),     "tool.pencil", "B"),
    TOOL_ERASER:  (QT_TRANSLATE_NOOP("TileMapEd", "Eraser"),     "tool.eraser", "E"),
    TOOL_FILL:    (QT_TRANSLATE_NOOP("TileMapEd", "Fill"),       "tool.fill",   "F"),
    TOOL_SELECT:  (QT_TRANSLATE_NOOP("TileMapEd", "Select"),     "tool.rect",   "S"),
    TOOL_EYEDROP: (QT_TRANSLATE_NOOP("TileMapEd", "Eyedropper"), "tool.picker", "I"),
    TOOL_STAMP:   (QT_TRANSLATE_NOOP("TileMapEd", "Stamp"),      "tool.stamp",  "T"),
    TOOL_TERRAIN: (QT_TRANSLATE_NOOP("TileMapEd", "Terrain"),    "tool.terrain", "A"),
    TOOL_RELIEF:  (QT_TRANSLATE_NOOP("TileMapEd", "Elevation"),  "tool.relief", "H"),
}

#: Outils d'objets (calques d'objets) : même forme que TOOLS.
OBJECT_TOOL_INFO = {
    TOOL_OBJECT_SELECT:  (QT_TRANSLATE_NOOP("TileMapEd", "Select objects"), "tool.select",    "V"),
    TOOL_OBJECT_RECT:    (QT_TRANSLATE_NOOP("TileMapEd", "Rectangle object"), "tool.rectangle", "R"),
    TOOL_OBJECT_ELLIPSE: (QT_TRANSLATE_NOOP("TileMapEd", "Ellipse object"), "tool.circle",    "C"),
    TOOL_OBJECT_POINT:   (QT_TRANSLATE_NOOP("TileMapEd", "Point object"),   "tool.point",     "P"),
    TOOL_OBJECT_POLYGON: (QT_TRANSLATE_NOOP("TileMapEd", "Polygon object"), "tool.polygon",   "O"),
    TOOL_OBJECT_TILE:    (QT_TRANSLATE_NOOP("TileMapEd", "Tile object"),    "tool.tile",      "J"),
}
ALL_TOOLS = {**TOOLS, **OBJECT_TOOL_INFO}

# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — NOUVELLE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class NewMapDialog(QDialog):
    """Dialogue « Nouvelle carte » : orientation, taille de la carte et des tuiles.

    Args:
        parent: fenêtre parente.
        tile_size: taille de tuile proposée (réglage « Tile Size »).
        orientation: orientation proposée (``"orthogonal"``, ``"isometric"`` ou
            ``"staggered"`` ; celle du projet) ; en losanges, les tuiles sont
            deux fois plus larges que hautes.
    """
    def __init__(self, parent=None, *, tile_size: int = 16, orientation: str = "orthogonal"):
        """``tile_size`` : taille de tuile pré-remplie (réglage « Tile Size »)."""
        super().__init__(parent)
        self.setWindowTitle(translate("TileMapEd", "New map"))
        self.setModal(True)
        self.setMinimumWidth(320)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(Spacing.MD)

        self._width   = QSpinBox()
        self._width.setRange(1, 1000)
        self._width.setValue(20)
        self._height  = QSpinBox()
        self._height.setRange(1, 1000)
        self._height.setValue(15)
        self._tw      = QSpinBox()
        self._tw.setRange(1, 256)
        self._tw.setValue(tile_size)
        self._th      = QSpinBox()
        self._th.setRange(1, 256)
        self._th.setValue(tile_size)
        self._orientation = QComboBox()
        self._orientation.addItem(translate("TileMapEd", "Orthogonal (square tiles)"), "orthogonal")
        self._orientation.addItem(translate("TileMapEd", "Isometric (diamond tiles)"), "isometric")
        self._orientation.addItem(translate("TileMapEd", "Staggered isometric (rectangular map)"),
                                  "staggered")
        self._orientation.currentIndexChanged.connect(self._on_orientation)
        index = self._orientation.findData(orientation)
        if index > 0:
            self._orientation.setCurrentIndex(index)

        form.addRow(translate("TileMapEd", "Orientation:"), self._orientation)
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

    def _on_orientation(self, _index: int) -> None:
        """En losanges, 2:1 (une taille carrée double de largeur)."""
        if self._orientation.currentData() in ("isometric", "staggered") \
                and self._tw.value() == self._th.value():
            self._tw.setValue(self._th.value() * 2)
        elif self._orientation.currentData() == "orthogonal" and self._tw.value() == 2 * self._th.value():
            self._tw.setValue(self._th.value())

    def get_data(self) -> dict:
        """Valeurs saisies : ``orientation``, ``width``, ``height`` (en tuiles),
        ``tile_width``, ``tile_height`` (px)."""
        return {
            "orientation": self._orientation.currentData(),
            "width":       self._width.value(),
            "height":      self._height.value(),
            "tile_width":  self._tw.value(),
            "tile_height": self._th.value(),
        }


# ══════════════════════════════════════════════════════════════════════════════
#  DIALOG — RESIZE CARTE
# ══════════════════════════════════════════════════════════════════════════════

class ResizeMapDialog(QDialog):
    """Dialogue « Redimensionner la carte ».

    Args:
        current_w, current_h: taille actuelle (en tuiles).
        parent: fenêtre parente.
    """
    def __init__(self, current_w: int, current_h: int, parent=None):
        super().__init__(parent)
        self.setWindowTitle(translate("TileMapEd", "Resize map"))
        self.setModal(True)
        self.setMinimumWidth(300)

        lo = QVBoxLayout(self)
        form = QFormLayout()
        form.setSpacing(Spacing.MD)

        self._width  = QSpinBox()
        self._width.setRange(1, 1000)
        self._width.setValue(current_w)
        self._height = QSpinBox()
        self._height.setRange(1, 1000)
        self._height.setValue(current_h)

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

    def get_data(self) -> tuple[int, int]:
        """Nouvelle taille (largeur, hauteur) en tuiles."""
        return self._width.value(), self._height.value()


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE DE STATUT
# ══════════════════════════════════════════════════════════════════════════════

class TilemapStatusBar(OrvyxStatusBar):
    """Barre d'état commune, avec les champs de TileMapEd."""

    def __init__(self, parent=None):
        super().__init__("TileMapEd", parent)
        self.add_field("coord", "—", min_width=70,
                       tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Tile under the cursor"))
        self.add_field("gid", "", tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Selected tile (GID)"))
        self.add_field("layer", "", tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Active layer"))
        self.add_field("tool", "")
        self.add_field("zoom", "100 %", min_width=60, tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Zoom"))
        self.add_field("size", "", tooltip=QT_TRANSLATE_NOOP("TileMapEd", "Map size"))
        self._gid_value: int | None = None
        self._size: tuple[int, int, int, int] | None = None
        self._tool_id = ""

    def _retranslate(self) -> None:
        super()._retranslate()
        if not getattr(self, "_fields", None) or "size" not in self._fields:
            return                                  # constructeur pas fini
        self._show_gid()
        self._show_size()
        self.update_tool(self._tool_id)

    def update_coord(self, tx: int, ty: int):
        """Affiche la tuile sous le curseur."""
        self.set_field("coord", f"{tx}, {ty}")

    def update_gid(self, gid: int):
        """Affiche la tuile sélectionnée (GID)."""
        self._gid_value = gid
        self._show_gid()

    def _show_gid(self) -> None:
        if self._gid_value is not None:
            self.set_field("gid", translate("TileMapEd", "GID: {gid}").format(gid=self._gid_value))

    def update_zoom(self, z: float):
        """Affiche le zoom en pourcentage."""
        self.set_field("zoom", f"{round(z * 100)} %")

    def update_tool(self, tool: str):
        """Affiche le nom (traduit) de l'outil courant."""
        self._tool_id = tool
        if tool in ALL_TOOLS:
            self.set_field("tool", translate("TileMapEd", ALL_TOOLS[tool][0]))

    def update_layer(self, name: str):
        """Affiche le nom du calque actif."""
        self.set_field("layer", name)

    def update_size(self, w: int, h: int, tw: int, th: int):
        """Affiche la taille de la carte en tuiles et en pixels."""
        self._size = (w, h, tw, th)
        self._show_size()

    def _show_size(self) -> None:
        if self._size:
            w, h, tw, th = self._size
            self.set_field("size", translate("TileMapEd", "{w}×{h} tiles ({pw}×{ph} px)").format(
                w=w, h=h, pw=w * tw, ph=h * th))


# ══════════════════════════════════════════════════════════════════════════════
#  WIDGET PRINCIPAL
# ══════════════════════════════════════════════════════════════════════════════

class TilemapEditorTab(BaseEditorTab):
    """Widget racine de TileMapEd, instancié dans MainWindow."""

    session_key = "tilemaped"
    tr_context = "TileMapEd"

    def __init__(self, app):
        super().__init__(app)

        self._doc:         TilemapDocument | None = None
        self._current_gid: int  = 1
        self._current_tool: str = TOOL_PENCIL
        app.project_manager.project_opened.connect(self._on_project_opened)

        lo = QVBoxLayout(self)
        lo.setContentsMargins(0, 0, 0, 0)
        lo.setSpacing(0)

        # ── Menu bar ──────────────────────────────────────────────────────
        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        lo.addWidget(self.menu_bar)

        # ── Fenêtre interne : barre d'outils, docks, barre d'état ─────────
        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        self._window.setDockOptions(QMainWindow.DockOption.AnimatedDocks |
                                    QMainWindow.DockOption.AllowTabbedDocks)
        lo.addWidget(self._window, 1)

        self._canvas = TilemapCanvas()
        self._canvas.setMinimumSize(300, 200)
        self._canvas.tile_hovered.connect(self._on_tile_hovered)
        self._canvas.tile_painted.connect(self._on_tile_painted)
        self._canvas.tile_picked.connect(self._on_tile_picked)
        self._canvas.undo_redo_changed.connect(self._refresh_undo_redo)
        self._canvas.object_selected.connect(self._on_object_selected)
        self._canvas.object_changed.connect(self._on_object_changed)
        self._canvas.layer_requested.connect(self._on_layer_requested)
        self._canvas.object_layer_needed.connect(self._on_object_layer_needed)
        self._window.setCentralWidget(self._canvas)

        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self._layers_panel = LayersPanel(app, self._window)
        self._layers_panel.setMinimumWidth(180)
        self._layers_panel.layer_selected.connect(self._on_layer_selected)
        self._layers_panel.layers_changed.connect(self._on_layers_changed)
        self._window.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea, self._layers_panel)

        self._tileset_panel = TilesetPanel(app, self._window)
        self._tileset_panel.setMinimumWidth(200)
        self._tileset_panel.tile_selected.connect(self._on_tileset_tile_selected)
        self._tileset_panel.stamp_selected.connect(self._on_stamp_selected)
        self._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._tileset_panel)
        self._window.resizeDocks([self._layers_panel, self._tileset_panel], [220, 260],
                                 Qt.Orientation.Horizontal)

        self._object_panel = ObjectPanel(app, self._window)
        self._object_panel.setMinimumWidth(200)
        self._object_panel.edited.connect(self._on_object_panel_edited)
        self._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._object_panel)
        self._window.splitDockWidget(self._tileset_panel, self._object_panel,
                                     Qt.Orientation.Vertical)

        self._terrains = TerrainsPanel(
            self._tileset_panel, self._window,
            image_base=lambda: self._doc.path.parent if self._doc and self._doc.path else None)
        self._terrains.terrain_chosen.connect(self._on_terrain_chosen)
        self._terrains.edited.connect(self._refresh_undo_redo)
        self._tileset_panel.edited.connect(self._on_solid_edited)
        self._window.tabifyDockWidget(self._object_panel, self._terrains)
        self._object_panel.raise_()

        self._status = TilemapStatusBar()
        self._window.setStatusBar(self._status)
        self._canvas.zoom_changed.connect(self._status.update_zoom)

        # Grille : réglages « tilemap.show_grid » et « tilemap.grid_color »
        settings = app.settings
        self._apply_show_grid(settings.get("tilemap.show_grid"))
        self._canvas.set_grid_color(settings.get("tilemap.grid_color"))
        self._apply_snap(settings.get("tilemap.snap"))
        for key in ("tilemap.other_layers", "editor.wheel_zoom"):
            self._on_setting_changed(key, settings.get(key))
        settings.changed.connect(self._on_setting_changed)

        self._select_tool(settings.get("tilemap.default_tool"), emit=False)
        self._build_menu()
        self._refresh_undo_redo()
        self.apply_theme()

    # ══════════════════════════════════════════════════════════════════════
    #  CONSTRUCTION UI
    # ══════════════════════════════════════════════════════════════════════

    def _build_menu(self):
        self.reset_menu_actions()       # actions de menu : recréées à chaque traduction
        tb = self._toolbar
        fm = self.menu_bar.addMenu(translate("TileMapEd", "File"))
        for action_id in ("file.new", "file.open", "file.save"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        fm.addSeparator()
        exp = fm.addMenu(translate("TileMapEd", "Export", "tilemapEd.menu.file.export"))
        exp.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Export PNG…"),
                                           self._on_export_png))
        exp.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Export JSON…"),
                                           self._on_export_json))

        em = self.menu_bar.addMenu(translate("TileMapEd", "Edit"))
        em.addAction(tb.action("edit.undo"))
        em.addAction(tb.action("edit.redo"))
        em.addSeparator()
        em.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Delete object"),
                                          self._on_delete_object))

        mm = self.menu_bar.addMenu(translate("TileMapEd", "Map"))
        mm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Resize…"),
                                          self._on_resize_map))
        mm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Properties…"),
                                          self._on_map_properties))

        vm = self.menu_bar.addMenu(translate("TileMapEd", "View"))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Zoom in"),
                                          lambda: self._canvas.zoom_in(), "Ctrl+="))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("TileMapEd", "Zoom out"),
                                          lambda: self._canvas.zoom_out(), "Ctrl+-"))
        vm.addAction(tb.action("zoom.actual"))
        vm.addAction(tb.action("zoom.fit"))
        vm.addSeparator()
        vm.addAction(tb.action("view.grid"))
        vm.addAction(tb.action("view.snap"))
        vm.addSeparator()
        for dock in (self._layers_panel, self._tileset_panel, self._object_panel, self._terrains):
            vm.addAction(dock.toggleViewAction())   # rouvrir un panneau fermé ou détaché

    def _build_toolbar(self) -> OrvyxToolBar:
        """Barre d'outils commune ; ses actions servent aussi aux menus."""
        tb = OrvyxToolBar("TileMapEd", self._window)
        tb.setObjectName("tilemap.toolbar")
        cmd = self.app.commands                  # ouvrir, enregistrer, annuler : commandes

        tb.add_action("file.new", QT_TRANSLATE_NOOP("TileMapEd", "New map…"), "file.new",
                      self._on_new_map, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("TileMapEd", "Open…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("TileMapEd", "Save"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()

        # Un seul groupe (un outil à la fois) : tuiles, puis objets
        tools = tb.add_group([(f"tool.{tid}", text, icon, sc)
                              for tid, (text, icon, sc) in ALL_TOOLS.items()])
        tools.triggered.connect(lambda a: self._select_tool(a.data().removeprefix("tool.")))
        tb.add_separator()
        # Ni « − » ni « + » : la molette et Ctrl+= / Ctrl+− (menu Vue) suffisent
        tb.add_action("zoom.actual", QT_TRANSLATE_NOOP("TileMapEd", "Actual size"), "zoom.actual",
                      lambda: self._canvas.zoom_reset(), shortcut="Ctrl+1")
        tb.add_action("zoom.fit", QT_TRANSLATE_NOOP("TileMapEd", "Fit to view"), "zoom.fit",
                      lambda: self._canvas.zoom_fit(), shortcut="Ctrl+0")
        tb.add_stretch()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("TileMapEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("TileMapEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")
        tb.add_separator()
        tb.add_action("view.grid", QT_TRANSLATE_NOOP("TileMapEd", "Show / hide grid"),
                      "view.grid", self._on_toggle_grid, shortcut="G", checkable=True)
        tb.add_action("view.snap", QT_TRANSLATE_NOOP("TileMapEd", "Snap objects to grid"),
                      "view.snap", self._on_toggle_snap, checkable=True)
        # Les raccourcis des actions valent dans tout l'onglet, pas seulement la barre
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        return tb

    # ══════════════════════════════════════════════════════════════════════
    #  THÈME
    # ══════════════════════════════════════════════════════════════════════

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Barre d'outils, barre d'état et panneaux suivent le ThemeManager
        d'eux-mêmes ; restent le canevas et la barre de menus."""
        t = self.app.theme
        self._canvas.apply_theme()
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self._window.setStyleSheet(f"""
            QMainWindow::separator {{ background: {t.get_css("border")}; width: 1px; height: 1px; }}
            QMainWindow::separator:hover {{ background: {t.get_css("accent")}; }}
        """)

    # ══════════════════════════════════════════════════════════════════════
    #  LANGUE
    # ══════════════════════════════════════════════════════════════════════
    def retranslate(self, lang: str) -> None:
        # Barre d'outils, barre d'état et panneaux se retraduisent seuls
        """Reconstruit les menus dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()

    # ══════════════════════════════════════════════════════════════════════
    #  OUTILS
    # ══════════════════════════════════════════════════════════════════════

    def _select_tool(self, tool: str, emit: bool = True) -> None:
        self._current_tool = tool
        self._toolbar.action(f"tool.{tool}").setChecked(True)
        self._canvas.set_tool(tool)
        self._status.update_tool(tool)
        if tool in OBJECT_TOOLS:
            self._activate_object_layer()
        if tool == TOOL_RELIEF:
            self._status.show_message(QT_TRANSLATE_NOOP(
                "TileMapEd", "Elevation (isometric maps): click raises a corner, right-click "
                             "lowers it, Shift flattens, Ctrl smooths"), 8000)

    def _activate_object_layer(self) -> None:
        """Outil d'objets choisi sur un calque de tuiles : passe au calque
        d'objets le plus haut, s'il y en a un."""
        if self._doc is None or hasattr(self._doc.layer_at(self._layers_panel.active_index),
                                        "objects"):
            return
        for idx in range(len(self._doc.layers) - 1, -1, -1):
            if hasattr(self._doc.layers[idx], "objects"):
                self._layers_panel.set_active_layer(idx)
                return

    # ══════════════════════════════════════════════════════════════════════
    #  GRILLE
    # ══════════════════════════════════════════════════════════════════════

    def _on_toggle_grid(self, checked: bool) -> None:
        """Bouton / touche G : change le réglage, qui met tout à jour."""
        self.app.settings.set("tilemap.show_grid", bool(checked))

    def _apply_show_grid(self, visible: bool) -> None:
        self._toolbar.action("view.grid").setChecked(visible)
        self._canvas.set_show_grid(visible)

    def _on_toggle_snap(self, checked: bool) -> None:
        self.app.settings.set("tilemap.snap", bool(checked))

    def _apply_snap(self, on: bool) -> None:
        self._toolbar.action("view.snap").setChecked(on)
        self._canvas.set_snap(on)

    def _on_setting_changed(self, key: str, value) -> None:
        if key == "tilemap.snap":
            self._apply_snap(value)
        elif key == "tilemap.show_grid":
            self._apply_show_grid(value)
        elif key == "tilemap.grid_color":
            self._canvas.set_grid_color(value)
        elif key == "tilemap.other_layers":
            self._canvas.set_other_layers_opacity(value / 100)
        elif key == "editor.wheel_zoom":
            self._canvas.wheel_factor = WHEEL_ZOOM.get(value, WHEEL_ZOOM["normal"])

    # ══════════════════════════════════════════════════════════════════════
    #  DOCUMENT
    # ══════════════════════════════════════════════════════════════════════

    # ── Modifications non enregistrées ────────────────────────────────────

    # ── Commandes standard (BaseEditorTab ; voir orvyx.editor.commands) ──

    def open_document(self) -> None:
        """Ouvre une carte (dialogue)."""
        self._on_open()

    def save_document_as(self) -> None:
        """Enregistre la carte sous un autre fichier (dialogue)."""
        self._on_save_as()

    def document_has_file(self) -> bool:
        """La carte a-t-elle déjà un fichier ?"""
        return self._doc is not None and self._doc.path is not None

    def save_document(self) -> None:
        """Enregistre la carte (« Enregistrer sous » si elle n'a pas de fichier)."""
        self._on_save()

    def has_unsaved_changes(self) -> bool:
        """La carte a-t-elle des modifications non enregistrées ?"""
        return self._doc is not None and self._doc.modified

    def undo_edit(self) -> None:
        """Annule la dernière modification de la carte."""
        self._on_undo()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        self._on_redo()

    def reveal(self, path, ref: tuple = ()) -> bool:
        """Ouvre la carte ``path`` ; ``ref`` ``("object", calque, id)`` y
        sélectionne l'objet."""
        path = Path(path)
        current = self._doc.path if self._doc is not None else None
        if current is None or Path(current).resolve() != path.resolve():
            if not self.maybe_save():
                return False
            try:
                self._load_doc(TilemapDocument.load_file(path))
            except Exception as e:  # noqa: BLE001 — carte illisible : on le dit
                QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                     translate("TileMapEd", "Could not open:\n{error}").format(error=e))
                return False
        if len(ref) == 3 and ref[0] == "object":
            self._layers_panel.set_active_layer(ref[1])
            self._canvas.select_object(ref[1], ref[2])
            self._object_panel.show_object(ref[1], ref[2])
        return True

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
        """Voir :meth:`maybe_save`."""
        return self.maybe_save()

    def can_leave_project(self) -> bool:
        """La carte modifiée est à enregistrer avant de changer de projet."""
        return self.maybe_save()

    def _on_project_opened(self, root: str) -> None:
        """Un autre projet s'ouvre : la carte d'un autre projet est fermée."""
        if self._doc is not None and not (self._doc.path and self.in_project(self._doc.path, root)):
            self._close_doc()

    def _close_doc(self) -> None:
        """Plus aucune carte ouverte (l'éditeur revient à son état de départ)."""
        self._doc = None
        for panel in (self._canvas, self._layers_panel, self._tileset_panel,
                      self._object_panel, self._terrains):
            panel.set_document(None)
        self._refresh_undo_redo()
        self._canvas.update()

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Carte ouverte et disposition des panneaux (position, taille, détachés)."""
        path = self._doc.path if self._doc is not None else None
        return {**super().session_state(), "map": str(path) if path else "",
                "docks": encode_bytes(self._window.saveState())}

    def restore_session_state(self, state: dict) -> None:
        """Disposition des panneaux et carte de la session précédente (si elle
        existe encore et appartient au projet ouvert)."""
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
        path = state.get("map")
        if isinstance(path, str) and path and Path(path).is_file() and self.in_project(path):
            try:
                self._load_doc(TilemapDocument.load(path))
            except Exception as e:          # carte devenue illisible : on l'ignore
                log.warning("Carte de la session non rouverte (%s) : %s", path, e)

    def _load_doc(self, doc: TilemapDocument) -> None:
        self._doc = doc
        self._canvas.set_document(doc)
        self._layers_panel.set_document(doc)
        self._tileset_panel.set_document(doc)
        self._object_panel.set_document(doc)
        self._terrains.set_document(doc)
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
        self._canvas.refresh_objects()
        self._update_layer_status()

    # ══════════════════════════════════════════════════════════════════════
    #  OBJETS
    # ══════════════════════════════════════════════════════════════════════

    def _on_object_selected(self, layer_idx: int, obj_id: int) -> None:
        self._object_panel.show_object(layer_idx if layer_idx >= 0 else None, obj_id)

    def _on_object_changed(self) -> None:
        self._object_panel.refresh()

    def _on_object_panel_edited(self) -> None:
        self._canvas.refresh_objects()
        self._refresh_undo_redo()

    def _on_layer_requested(self, idx: int) -> None:
        self._layers_panel.set_active_layer(idx)

    def _on_object_layer_needed(self) -> None:
        self._status.show_message(QT_TRANSLATE_NOOP(
            "TileMapEd", "Select an object layer (or add one) to create objects."), 4000)

    def _on_delete_object(self) -> None:
        self._canvas.objects.delete_selected()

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

    def _on_terrain_chosen(self, tileset, wangset, color: int) -> None:
        """Un terrain du panneau Terrains devient le pinceau (outil Terrain)."""
        self._canvas.set_terrain(tileset, wangset, color)
        if wangset is not None and color and self._current_tool != TOOL_TERRAIN:
            self._select_tool(TOOL_TERRAIN)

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
            self._canvas.refresh_objects()
            self._terrains.refresh()
            self._tileset_panel.refresh_solid()
            self._layers_panel.refresh_items()
            self._refresh_undo_redo()

    def _on_redo(self) -> None:
        if self._doc:
            self._doc.redo()
            self._canvas.refresh_objects()
            self._terrains.refresh()
            self._tileset_panel.refresh_solid()
            self._layers_panel.refresh_items()
            self._refresh_undo_redo()

    def _on_solid_edited(self) -> None:
        """Une tuile devient solide ou ne l'est plus : les murs se redessinent."""
        self._canvas.update()
        self._refresh_undo_redo()

    def _refresh_undo_redo(self) -> None:
        tb = self._toolbar
        tb.action("edit.undo").setEnabled(bool(self._doc and self._doc.can_undo))
        tb.action("edit.redo").setEnabled(bool(self._doc and self._doc.can_redo))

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
            translate("TileMapEd", "Tiled maps (*.tmj *.json);;All files (*)"), kind="tilemap",
            name=str(self._doc.path) if self._doc.path else "map.tmj")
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
        view = (self.app.project_manager.data.get("engine") or {}).get("view", "orthogonal") \
            if self.app.project_manager.is_open else "orthogonal"
        dlg = NewMapDialog(self, tile_size=self.app.settings.get("tilemap.tile_size"),
                           orientation=view)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        data = dlg.get_data()
        doc  = TilemapDocument(
            width       = data["width"],
            height      = data["height"],
            tile_width  = data["tile_width"],
            tile_height = data["tile_height"],
        )
        doc.orientation = data["orientation"]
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
        path = self.app.file_manager.save_file(
            self, translate("TileMapEd", "Export PNG"),
            translate("TileMapEd", "PNG images (*.png)"), kind="export")
        if not path:
            return
        pw, ph = self._canvas.export_size()
        if pw <= 0 or ph <= 0:
            return
        pm = QPixmap(pw, ph)
        pm.fill(Qt.GlobalColor.transparent)
        painter = QPainter(pm)
        self._canvas.render_map(painter)      # couches seules, échelle 1
        painter.end()
        if pm.save(path, "PNG"):
            QMessageBox.information(self, translate("TileMapEd", "Export"),
                                    translate("TileMapEd", "Exported:\n{path}").format(path=path))
        else:
            QMessageBox.critical(self, translate("TileMapEd", "Error"),
                                translate("TileMapEd", "Could not write PNG."))