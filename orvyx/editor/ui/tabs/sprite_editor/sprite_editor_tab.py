"""
sprite_editor_tab.py — Main SpritEd tab for the Orvyx editor.

Architecture (fenêtre interne, pour les panneaux ancrables) :
  ┌──────────────────────────────────────────────────────────┐
  │ Menu bar : Fichier, Édition, Image, Vue                  │
  │ OrvyxToolBar : fichier │ outils │ couleurs, pinceau │ …  │
  ├───────────────────────────────────────┬──────────────────┤
  │            CanvasWidget               │ Calques (dock)   │
  │   (remplit la vue à l'ouverture)      │ Favoris (dock)   │
  ├───────────────────────────────────────┴──────────────────┤
  │ Images de l'animation + vitesse (dock)                   │
  │ OrvyxStatusBar : position, zoom, outil, document         │
  └──────────────────────────────────────────────────────────┘

Apparence : composants communs et rôles du ThemeManager (aucune couleur en
dur) ; textes traduits dans le contexte « SpritEd ».
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image as PilImage
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import (
    QApplication, QColorDialog, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QMainWindow,
    QMenuBar, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.statusbar import OrvyxStatusBar
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.sprite_editor.animations_panel import AnimationsPanel
from orvyx.editor.ui.tabs.sprite_editor.canvas_widget import CanvasWidget
from orvyx.editor.ui.tabs.sprite_editor.layers_widget import LayersPanel
from orvyx.editor.ui.tabs.sprite_editor.import_sheet_dialog import FIGURES, ImportSheetDialog
from orvyx.editor.ui.tabs.sprite_editor.new_sprite_dialog import NewSpriteDialog
from orvyx.editor.ui.tabs.sprite_editor.palette_panel import PalettePanel
from orvyx.editor.ui.tabs.sprite_editor.preview_window import PreviewWindow
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import FMT, SpriteDocument
from orvyx.editor.ui.tabs.sprite_editor.timeline_widget import TimelineWidget
from orvyx.editor.ui.tabs.sprite_editor.tools import DrawContext, ToolId, make_tool

#: Outil → (identifiant d'action, texte source, icône, raccourci)
TOOLS = {
    ToolId.PENCIL:     ("tool.pencil",     QT_TRANSLATE_NOOP("SpritEd", "Pencil"),     "tool.pencil",    "P"),
    ToolId.ERASER:     ("tool.eraser",     QT_TRANSLATE_NOOP("SpritEd", "Eraser"),     "tool.eraser",    "E"),
    ToolId.FILL:       ("tool.fill",       QT_TRANSLATE_NOOP("SpritEd", "Fill"),       "tool.fill",      "F"),
    ToolId.EYEDROPPER: ("tool.eyedropper", QT_TRANSLATE_NOOP("SpritEd", "Eyedropper"), "tool.picker",    "I"),
    ToolId.LINE:       ("tool.line",       QT_TRANSLATE_NOOP("SpritEd", "Line"),       "tool.line",      "L"),
    ToolId.RECT:       ("tool.rect",       QT_TRANSLATE_NOOP("SpritEd", "Rectangle"),  "tool.rectangle", "R"),
    ToolId.CIRCLE:     ("tool.circle",     QT_TRANSLATE_NOOP("SpritEd", "Circle"),     "tool.circle",    "C"),
    ToolId.SELECT:     ("tool.select",     QT_TRANSLATE_NOOP("SpritEd", "Selection"),  "tool.selection", "S"),
}
_TOOL_BY_ACTION = {action_id: tid for tid, (action_id, *_rest) in TOOLS.items()}


class SpriteStatusBar(OrvyxStatusBar):
    """Barre d'état commune, avec les champs de SpritEd."""

    def __init__(self, parent=None):
        super().__init__("SpritEd", parent)
        self.add_field("coords", "—", min_width=70,
                       tooltip=QT_TRANSLATE_NOOP("SpritEd", "Pixel under the cursor"))
        self.add_field("zoom", "", min_width=50, tooltip=QT_TRANSLATE_NOOP("SpritEd", "Zoom"))
        self.add_field("tool", "")
        self.add_field("doc", "", tooltip=QT_TRANSLATE_NOOP("SpritEd", "Sprite"))


# ── SpriteEditorTab ───────────────────────────────────────────────────────────

class SpriteEditorTab(BaseEditorTab):
    """Main SpritEd widget, embeddable as a tab in Orvyx MainWindow."""

    session_key = "sprited"
    tr_context = "SpritEd"

    def __init__(self, app):
        super().__init__(app)
        self._current_path: str | None = None
        self._tile_w: int = 8
        self._tile_h: int = 8
        self._tool_id: ToolId = ToolId.PENCIL

        # ── Draw context ──────────────────────────────────────────────────────
        self._ctx = DrawContext()
        self._ctx.fg_color   = app.theme.get_color("accent")
        self._ctx.bg_color   = app.theme.get_color("window.bg")
        self._ctx.on_changed = self._on_canvas_changed
        self._ctx.on_pick    = self._on_color_picked

        # ── Document ──────────────────────────────────────────────────────────
        self._doc = SpriteDocument.blank(app.settings.get("sprite.new_width"),
                                         app.settings.get("sprite.new_height"), 1)
        self._ctx.doc = self._doc

        self._setup_ui()
        self._apply_settings()
        app.settings.changed.connect(self._apply_settings)
        self._preview_win = PreviewWindow(parent=self)
        self._preview_win.visibility_changed.connect(
            lambda shown: self._toolbar.action("view.preview").setChecked(shown))
        self._set_tool(ToolId.PENCIL)
        self._sync_document()
        self.apply_theme()
        app.project_manager.project_opened.connect(self._on_project_opened)

    # ── Theme ─────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None):
        """Barre d'outils, barre d'état et panneaux suivent le ThemeManager
        d'eux-mêmes ; restent le canevas, les pastilles de couleur et les menus."""
        t = self.app.theme
        self._canvas.apply_theme()
        self._refresh_swatch(self._fg_btn, self._ctx.fg_color)
        self._refresh_swatch(self._bg_btn, self._ctx.bg_color)
        self.menu_bar.setStyleSheet(f"""
            QMenuBar {{ background: {t.get_css("surface")}; color: {t.get_css("text")}; }}
            QMenuBar::item:selected {{ background: {t.get_css("surface.hover")}; }}
        """)
        self._window.setStyleSheet(f"""
            QMainWindow::separator {{ background: {t.get_css("border")}; width: 1px; height: 1px; }}
            QMainWindow::separator:hover {{ background: {t.get_css("accent")}; }}
        """)
        self._preview_win.apply_theme()

    def _refresh_swatch(self, btn: QPushButton, color: QColor):
        border = self.app.theme.get_css("border")
        btn.setStyleSheet(f"background: {color.name()}; border: {Metrics.BORDER}px solid {border};"
                          f" border-radius: 3px;")

    def _apply_color_to_active_tool(self, hex_color: str):
        color = QColor(hex_color)
        if color.isValid():
            self._ctx.fg_color = color
            self._refresh_swatch(self._fg_btn, color)

    # ── Langue ────────────────────────────────────────────────────────────────

    def retranslate(self, lang: str) -> None:
        # Barre d'outils, barre d'état et panneaux se retraduisent seuls
        """Reconstruit les menus et les libellés dans la nouvelle langue."""
        self.menu_bar.clear()
        self._build_menu()
        self._retranslate_widgets()
        self._update_doc_label()
        self._status.set_field("tool", translate("SpritEd", TOOLS[self._tool_id][1]))

    def _retranslate_widgets(self) -> None:
        self._fg_btn.setToolTip(translate("SpritEd", "Foreground color (left click)"))
        self._bg_btn.setToolTip(translate("SpritEd", "Background color (right click)"))
        self._spin_brush.setToolTip(translate("SpritEd", "Brush size in pixels"))

    # ── UI construction ───────────────────────────────────────────────────────

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        self.menu_bar = QMenuBar()
        self.menu_bar.setNativeMenuBar(False)
        root.addWidget(self.menu_bar)

        self._window = QMainWindow()
        self._window.setWindowFlags(Qt.WindowType.Widget)
        self._window.setDockOptions(QMainWindow.DockOption.AnimatedDocks |
                                    QMainWindow.DockOption.AllowTabbedDocks)
        root.addWidget(self._window, 1)

        self._canvas = CanvasWidget()
        self._canvas.coords_changed.connect(self._on_coords)
        self._window.setCentralWidget(self._canvas)

        self._toolbar = self._build_toolbar()
        self._window.addToolBar(Qt.ToolBarArea.TopToolBarArea, self._toolbar)

        self._layers = LayersPanel(self._window)
        self._layers.setMinimumWidth(190)
        self._layers.layer_selected.connect(self._on_layer_selected)
        self._layers.layer_visibility_changed.connect(self._on_layer_vis)
        self._layers.add_layer_requested.connect(self._add_layer)
        self._layers.remove_layer_requested.connect(self._remove_layer)
        self._layers.layer_renamed.connect(self._on_layer_renamed)
        self._layers.layer_opacity_changed.connect(self._on_layer_opacity)
        self._layers.duplicate_layer_requested.connect(self._duplicate_layer)
        self._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self._layers)

        self.palette = PalettePanel(self._window)
        self.palette.color_selected.connect(self._apply_color_to_active_tool)
        self._window.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, self.palette)
        self.favorite_colors = self.palette          # ancien nom

        self._timeline = TimelineWidget(self._window)
        self._timeline.frame_selected.connect(self._on_frame_selected)
        self._timeline.add_frame_requested.connect(self._add_frame)
        self._timeline.remove_frame_requested.connect(self._remove_frame)
        self._timeline.duplicate_frame_requested.connect(self._duplicate_frame)
        self._timeline.frame_moved.connect(self._move_frame)
        self._timeline.fps_changed.connect(self._on_fps_changed)
        self._window.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self._timeline)

        self.animations = AnimationsPanel(
            self._window,
            open_file=lambda title, filt: self.app.file_manager.open_file(self, title, filt, kind="sprite"),
            save_file=lambda title, filt, name: self.app.file_manager.save_file(
                self, title, filt, kind="sprite", name=name))
        self.animations.changed.connect(self._update_undo_btns)
        self._window.tabifyDockWidget(self._timeline, self.animations)
        self._timeline.raise_()
        self._window.resizeDocks([self._layers], [220], Qt.Orientation.Horizontal)
        self._window.resizeDocks([self._layers, self.palette], [400, 110], Qt.Orientation.Vertical)

        self._status = SpriteStatusBar()
        self._window.setStatusBar(self._status)
        self._canvas.zoom_changed.connect(self._on_zoom_changed)
        self._on_zoom_changed(self._canvas.zoom)

        self._build_menu()

    def _build_toolbar(self) -> OrvyxToolBar:
        """Barre d'outils commune ; ses actions servent aussi aux menus."""
        tb = OrvyxToolBar("SpritEd", self._window)
        tb.setObjectName("sprite.toolbar")
        cmd = self.app.commands                  # ouvrir, enregistrer, annuler : commandes

        tb.add_action("file.new", QT_TRANSLATE_NOOP("SpritEd", "New sprite…"), "file.new",
                      self._new_sprite, shortcut="Ctrl+N")
        tb.add_action("file.open", QT_TRANSLATE_NOOP("SpritEd", "Open…"), "file.open",
                      cmd.slot("file.open", self), shortcut="Ctrl+O")
        tb.add_action("file.save", QT_TRANSLATE_NOOP("SpritEd", "Save"), "file.save",
                      cmd.slot("file.save", self), shortcut="Ctrl+S")
        tb.add_separator()

        tools = tb.add_group([(action_id, text, icon, sc)
                              for action_id, text, icon, sc in TOOLS.values()])
        tools.triggered.connect(lambda a: self._set_tool(_TOOL_BY_ACTION[a.data()]))
        tb.add_separator()

        # Couleurs de dessin (gauche / droite) et taille du pinceau
        colors = QWidget()
        lay = QHBoxLayout(colors)
        lay.setContentsMargins(Spacing.XS, 0, Spacing.XS, 0)
        lay.setSpacing(Spacing.XS)
        self._fg_btn = QPushButton()
        self._fg_btn.setFixedSize(Metrics.SWATCH, Metrics.SWATCH)
        self._fg_btn.clicked.connect(self._pick_fg)
        self._bg_btn = QPushButton()
        self._bg_btn.setFixedSize(Metrics.SWATCH, Metrics.SWATCH)
        self._bg_btn.clicked.connect(self._pick_bg)
        lay.addWidget(self._fg_btn)
        lay.addWidget(self._bg_btn)
        tb.addWidget(colors)
        tb.add_action("color.swap", QT_TRANSLATE_NOOP("SpritEd", "Swap colors"), "fa5s.exchange-alt",
                      self._swap_colors, shortcut="X")

        self._spin_brush = QSpinBox()
        self._spin_brush.setRange(1, 32)
        self._spin_brush.setValue(1)
        self._spin_brush.setSuffix(" px")
        self._spin_brush.valueChanged.connect(self._on_brush_changed)
        tb.addWidget(self._spin_brush)
        tb.add_separator()

        tb.add_action("draw.sym_h", QT_TRANSLATE_NOOP("SpritEd", "Horizontal symmetry"), "sym.horizontal",
                      self._on_sym_h, checkable=True)
        tb.add_action("draw.sym_v", QT_TRANSLATE_NOOP("SpritEd", "Vertical symmetry"), "sym.vertical",
                      self._on_sym_v, checkable=True)
        tb.add_action("draw.dither", QT_TRANSLATE_NOOP("SpritEd", "Dithering"), "tool.dither",
                      self._on_dithering, checkable=True)
        tb.add_separator()
        tb.add_action("edit.undo", QT_TRANSLATE_NOOP("SpritEd", "Undo"), "edit.undo",
                      cmd.slot("edit.undo", self), shortcut="Ctrl+Z")
        tb.add_action("edit.redo", QT_TRANSLATE_NOOP("SpritEd", "Redo"), "edit.redo",
                      cmd.slot("edit.redo", self), shortcut="Ctrl+Y")

        tb.add_stretch()
        tb.add_action("view.onion", QT_TRANSLATE_NOOP("SpritEd", "Onion skin"), "view.onion",
                      self._toggle_onion_skin, checkable=True)
        tb.add_action("view.tile_grid", QT_TRANSLATE_NOOP("SpritEd", "Tileset grid…"), "view.tilegrid",
                      self._toggle_tile_grid, checkable=True)
        tb.add_action("view.preview", QT_TRANSLATE_NOOP("SpritEd", "Preview"), "view.preview",
                      self._toggle_preview, checkable=True)
        tb.add_separator()
        # Ni « − » ni « + » : la molette et Ctrl+= / Ctrl+− (menu Vue) suffisent
        tb.add_action("zoom.actual", QT_TRANSLATE_NOOP("SpritEd", "Actual size"), "zoom.actual",
                      self._zoom_actual, shortcut="Ctrl+1")
        tb.add_action("zoom.fit", QT_TRANSLATE_NOOP("SpritEd", "Fit to view"), "zoom.fit",
                      self._zoom_fit, shortcut="Ctrl+0")

        # Raccourcis valables dans tout l'onglet, pas seulement dans la barre
        for action_id in tb.action_ids():
            self.addAction(tb.action(action_id))
        self._retranslate_widgets()
        return tb

    def _build_menu(self):
        self.reset_menu_actions()       # actions de menu : recréées à chaque traduction
        tb, mb = self._toolbar, self.menu_bar

        fm = mb.addMenu(translate("SpritEd", "File"))
        for action_id in ("file.new", "file.open"):
            fm.addAction(tb.action(action_id))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Import sprite sheet…"),
                                          self._import_sheet))
        fm.addAction(tb.action("file.save"))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Save as…"),
                                          self.app.commands.slot("file.save_as", self),
                                          "Ctrl+Shift+S"))
        fm.addSeparator()
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Export GIF…"), self._on_export_gif))
        fm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Export spritesheet…"),
                                       self._on_export_spritesheet))

        em = mb.addMenu(translate("SpritEd", "Edit"))
        em.addAction(tb.action("edit.undo"))
        em.addAction(tb.action("edit.redo"))
        em.addSeparator()
        for text, slot, sc in ((QT_TRANSLATE_NOOP("SpritEd", "Cut"), self._sel_cut, "Ctrl+X"),
                               (QT_TRANSLATE_NOOP("SpritEd", "Copy"), self._sel_copy, "Ctrl+C"),
                               (QT_TRANSLATE_NOOP("SpritEd", "Paste"), self._sel_paste, "Ctrl+V"),
                               (QT_TRANSLATE_NOOP("SpritEd", "Delete selection"), self._sel_delete, "Delete"),
                               (QT_TRANSLATE_NOOP("SpritEd", "Deselect"), self._sel_deselect, "Escape")):
            em.addAction(self.add_menu_action(text, slot, sc))

        im = mb.addMenu(translate("SpritEd", "Image"))
        im.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Flip horizontal"),
                                       self._flip_horizontal, "H"))
        im.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Flip vertical"),
                                       self._flip_vertical, "V"))
        im.addSeparator()
        im.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Make ruins…"),
                                          self._make_ruins))

        vm = mb.addMenu(translate("SpritEd", "View"))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Zoom in"), self._zoom_in, "Ctrl+="))
        vm.addAction(self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Zoom out"), self._zoom_out, "Ctrl+-"))
        vm.addAction(tb.action("zoom.actual"))
        vm.addAction(tb.action("zoom.fit"))
        vm.addSeparator()
        grid = self.add_menu_action(QT_TRANSLATE_NOOP("SpritEd", "Pixel grid"), self._toggle_pixel_grid,
                                 "G", checkable=True)
        grid.setChecked(self._canvas._show_grid)
        self._grid_action = grid
        vm.addAction(grid)
        for action_id in ("view.tile_grid", "view.onion", "view.preview"):
            vm.addAction(tb.action(action_id))
        vm.addSeparator()
        for dock in (self._layers, self.palette, self._timeline, self.animations):
            vm.addAction(dock.toggleViewAction())   # rouvrir un panneau fermé ou détaché

    # ── Document sync ─────────────────────────────────────────────────────────

    def _sync_document(self):
        self._canvas.set_document(self._doc)
        self._canvas.set_frame(0)
        self._layers.set_document(self._doc)
        self._layers.set_frame(0)
        self._timeline.set_document(self._doc)

        self._ctx.doc       = self._doc
        self._ctx.layer_idx = 0
        self._ctx.frame_idx = 0
        self._update_doc_label()
        self._update_undo_btns()

        if self._preview_win.isVisible():
            self._preview_win.set_document(self._doc)

    def _update_doc_label(self):
        name = Path(self._current_path).name if self._current_path else translate("SpritEd", "untitled")
        self._status.set_field("doc", translate("SpritEd", "{name}  {w}×{h}  {frames} frame(s)").format(
            name=name, w=self._doc.width, h=self._doc.height, frames=self._doc.frame_count))

    def _on_zoom_changed(self, zoom: int):
        self._status.set_field("zoom", f"×{zoom}")

    # ── Tool management ───────────────────────────────────────────────────────

    def _set_tool(self, tid: ToolId):
        self._tool_id = tid
        self._ctx.doc = self._doc
        tool = make_tool(tid, self._ctx)
        self._canvas.set_tool(tool)
        self._toolbar.action(TOOLS[tid][0]).setChecked(True)
        self._status.set_field("tool", translate("SpritEd", TOOLS[tid][1]))

    # ── Canvas callback (définition UNIQUE) ───────────────────────────────────

    def _on_canvas_changed(self):
        self._canvas.repaint_canvas()
        self._layers.refresh_thumbnails()
        self._timeline.refresh_thumbnails()
        self._update_undo_btns()
        # Rafraîchit la preview sans toucher au timer ni réinitialiser _fi
        if self._preview_win.isVisible():
            self._preview_win.refresh_frame()

    def _on_coords(self, x: int, y: int):
        if x < 0:
            self._status.set_field("coords", "—")
        else:
            self._status.set_field("coords", f"{x}, {y}")

    # ── Color pickers ─────────────────────────────────────────────────────────

    def _pick_fg(self):
        c = QColorDialog.getColor(self._ctx.fg_color, self, translate("SpritEd", "Foreground color"),
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self._ctx.fg_color = c
            self._refresh_swatch(self._fg_btn, c)

    def _pick_bg(self):
        c = QColorDialog.getColor(self._ctx.bg_color, self, translate("SpritEd", "Background color"),
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self._ctx.bg_color = c
            self._refresh_swatch(self._bg_btn, c)

    def _swap_colors(self):
        """Échange couleur de premier plan et couleur de fond (touche X)."""
        self._ctx.fg_color, self._ctx.bg_color = self._ctx.bg_color, self._ctx.fg_color
        self._refresh_swatch(self._fg_btn, self._ctx.fg_color)
        self._refresh_swatch(self._bg_btn, self._ctx.bg_color)

    def _on_color_picked(self, color: QColor):
        self._ctx.fg_color = color
        self._refresh_swatch(self._fg_btn, color)

    # ── Layer actions ─────────────────────────────────────────────────────────

    def _on_layer_selected(self, idx: int):
        self._ctx.layer_idx = idx

    def _on_layer_vis(self, idx: int):
        if self._doc and idx < len(self._doc.layers):
            self._doc.layers[idx].visible = not self._doc.layers[idx].visible
            self._layers.refresh()
            self._canvas.repaint_canvas()

    def _on_layer_renamed(self, idx: int, name: str):
        if self._doc and idx < len(self._doc.layers):
            self._doc.layers[idx].name = name

    def _on_layer_opacity(self, idx: int, opacity: float):
        if self._doc and idx < len(self._doc.layers):
            self._doc.layers[idx].opacity = opacity
            self._canvas.repaint_canvas()
            if self._preview_win.isVisible():
                self._preview_win.refresh_frame()

    def _add_layer(self):
        if self._doc:
            new_idx = self._doc.add_layer()
            self._layers.refresh()
            self._layers.set_active(new_idx)
            self._ctx.layer_idx = new_idx
            self._canvas.repaint_canvas()

    def _remove_layer(self):
        if self._doc and len(self._doc.layers) > 1:
            self._doc.remove_layer(self._ctx.layer_idx)
            self._ctx.layer_idx = max(0, self._ctx.layer_idx - 1)
            self._layers.refresh()
            self._layers.set_active(self._ctx.layer_idx)
            self._canvas.repaint_canvas()

    def _duplicate_layer(self, idx: int):
        if self._doc:
            new_idx = self._doc.duplicate_layer(idx)
            self._layers.refresh()
            self._layers.set_active(new_idx)
            self._ctx.layer_idx = new_idx
            self._canvas.repaint_canvas()
            self._update_undo_btns()

    def _on_frame_selected(self, idx: int):
        self._ctx.frame_idx = idx
        self._canvas.set_frame(idx)
        self._layers.set_frame(idx)
        if self._preview_win.isVisible():
            self._preview_win.notify_frame_changed(idx)

    def _add_frame(self):
        if self._doc:
            self._doc.add_frame()
            self._timeline.refresh()
            self._update_doc_label()

    def _remove_frame(self):
        if self._doc and self._doc.frame_count > 1:
            fi = self._ctx.frame_idx
            self._doc.remove_frame(fi)
            new_fi = max(0, fi - 1)
            self._ctx.frame_idx = new_fi
            self._canvas.set_frame(new_fi)
            self._layers.set_frame(new_fi)
            self._timeline.refresh()
            self._timeline.set_active(new_fi)
            self._update_doc_label()

    def _duplicate_frame(self, idx: int):
        if self._doc:
            self._doc.duplicate_frame(idx)
            self._timeline.refresh()
            self._update_doc_label()

    def _move_frame(self, from_idx: int, to_idx: int):
        if self._doc is None:
            return
        # déplace les images de chaque layer
        self._doc.push_undo()
        for layer in self._doc.layers:
            img = layer.images.pop(from_idx)
            layer.images.insert(to_idx, img)
        new_fi = to_idx
        self._ctx.frame_idx = new_fi
        self._canvas.set_frame(new_fi)
        self._layers.set_frame(new_fi)
        self._timeline.refresh()
        self._timeline.set_active(new_fi)
        self._update_doc_label()

    # ── Undo / redo ───────────────────────────────────────────────────────────

    def _animations_focused(self) -> bool:
        """Le focus est-il dans le panneau d'animations ? (Annuler s'y applique.)"""
        widget = QApplication.focusWidget()
        while widget is not None:
            if widget is self.animations:
                return True
            widget = widget.parentWidget()
        return False

    def _undo(self):
        if self._animations_focused():
            self.animations.undo()
            self._update_undo_btns()
            return
        if self._doc and self._doc.undo():
            self._layers.refresh()
            self._canvas.repaint_canvas()
        self._update_undo_btns()

    def _redo(self):
        if self._animations_focused():
            self.animations.redo()
            self._update_undo_btns()
            return
        if self._doc and self._doc.redo():
            self._layers.refresh()
            self._canvas.repaint_canvas()
        self._update_undo_btns()

    def _update_undo_btns(self):
        anims = getattr(self, "animations", None)
        if anims is not None and self._animations_focused():
            self._toolbar.action("edit.undo").setEnabled(anims.can_undo)
            self._toolbar.action("edit.redo").setEnabled(anims.can_redo)
            return
        self._toolbar.action("edit.undo").setEnabled(bool(self._doc and self._doc.can_undo))
        self._toolbar.action("edit.redo").setEnabled(bool(self._doc and self._doc.can_redo))

    # ── Zoom ──────────────────────────────────────────────────────────────────

    def _zoom_in(self):
        self._canvas.zoom_in()

    def _zoom_out(self):
        self._canvas.zoom_out()

    def _zoom_actual(self):
        self._canvas.zoom_actual_size()

    def _zoom_fit(self):
        self._canvas.zoom_fit()

    def _toggle_pixel_grid(self, checked: bool):
        self.app.settings.set("sprite.pixel_grid", bool(checked))      # SpritEd suit le réglage

    #: Réglages de SpritEd suivis par l'éditeur.
    SETTINGS = ("sprite.pixel_grid", "sprite.pixel_grid_color", "sprite.checker_size",
                "sprite.checker_light", "sprite.checker_dark", "sprite.open_zoom", "sprite.favorites")

    def _apply_settings(self, key: str = "", _value=None) -> None:
        """Applique les réglages de SpritEd (``key`` : celui qui a changé ; vide : tous)."""
        if key and key not in self.SETTINGS:
            return
        s = self.app.settings
        self._canvas.set_show_grid(s.get("sprite.pixel_grid"))
        action = getattr(self, "_grid_action", None)
        if action is not None:
            action.blockSignals(True)
            action.setChecked(s.get("sprite.pixel_grid"))
            action.blockSignals(False)
        self._canvas.set_grid_color(s.get("sprite.pixel_grid_color"))
        self._canvas.set_checker(s.get("sprite.checker_size"), s.get("sprite.checker_light"),
                                 s.get("sprite.checker_dark"))
        zoom = s.get("sprite.open_zoom")
        self._canvas.open_zoom = None if zoom == "fit" else int(zoom)
        self.palette.set_slot_count(s.get("sprite.favorites"))

    # ── File operations ───────────────────────────────────────────────────────

    def _new_sprite(self):
        if not self.maybe_save():
            return
        dlg = NewSpriteDialog(self, width=self.app.settings.get("sprite.new_width"),
                              height=self.app.settings.get("sprite.new_height"),
                              frames=self._doc.frame_count, bg_color=self._ctx.bg_color)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        self.create_sprite(**dlg.values())

    def create_sprite(self, width: int, height: int, frames: int = 1,
                      fill: QColor | None = None) -> None:
        """Remplace le sprite courant par un nouveau (fond transparent ou ``fill``)."""
        doc = SpriteDocument.blank(width, height, frames)
        if fill is not None:
            rgba = (fill.red(), fill.green(), fill.blue(), fill.alpha())
            doc.layers[0].images = [PilImage.new("RGBA", (width, height), rgba)
                                    for _ in range(frames)]
        doc.mark_saved()
        self._doc          = doc
        self._current_path = None
        self._sync_document()

    # ── Commandes standard (BaseEditorTab ; voir orvyx.editor.commands) ──

    def open_document(self) -> None:
        """Ouvre une image comme sprite (dialogue)."""
        self._open_sprite()

    def document_has_file(self) -> bool:
        """Le sprite a-t-il déjà un fichier ?"""
        return self._current_path is not None

    def save_document(self) -> None:
        """Enregistre le sprite dans son fichier (pas encore de fichier : dialogue)."""
        self._save_sprite(ask=self._current_path is None)

    def save_document_as(self) -> None:
        """Enregistre le sprite sous un autre fichier (dialogue)."""
        self._save_sprite(ask=True)

    def has_unsaved_changes(self) -> bool:
        """Le sprite a-t-il des modifications non enregistrées ?"""
        return self._doc.modified

    def undo_edit(self) -> None:
        """Annule la dernière modification du sprite."""
        self._undo()

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""
        self._redo()

    def _open_sprite(self):
        if not self.maybe_save():
            return
        path = self.app.file_manager.open_file(
            self, translate("SpritEd", "Open sprite"),
            translate("SpritEd", "Images (*.png *.bmp *.jpg *.jpeg)"), kind="sprite")
        if not path:
            return
        if not self._load_image(path):
            QMessageBox.warning(self, translate("SpritEd", "SpritEd"), translate("SpritEd", "Could not load image."))

    def _load_image(self, path: str) -> bool:
        """Charge une image comme sprite à un calque ; ``False`` si illisible."""
        img = QImage(path)
        if img.isNull():
            return False
        img = img.convertToFormat(FMT)
        from .sprite_data import LayerData, qimage_to_pil
        doc = SpriteDocument(img.width(), img.height(), 1)
        layer = LayerData("Layer 0")
        layer.images = [qimage_to_pil(img)]
        doc.layers   = [layer]
        doc.mark_saved()
        self._doc          = doc
        self._current_path = path
        self._sync_document()
        return True

    def _import_sheet(self):
        if not self.maybe_save():
            return
        path = self.app.file_manager.open_file(
            self, translate("SpritEd", "Import sprite sheet"),
            translate("SpritEd", "Images (*.png *.bmp *.jpg *.jpeg)"), kind="sprite")
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, translate("SpritEd", "SpritEd"), translate("SpritEd", "Could not load image."))
            return
        from .sprite_data import qimage_to_pil
        dlg = ImportSheetDialog(img.width(), img.height(), self, image=qimage_to_pil(img))
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        if dlg.mode() == FIGURES:
            cut = dlg.figures()
            if cut is not None:
                self.load_figures(*cut)
            return
        self.load_sheet(path, *dlg.frame_size())

    def load_figures(self, sheet, frame_w: int, frame_h: int, columns: int) -> None:
        """Ouvre une planche régulière faite par la découpe automatique
        (:func:`orvyx.core.sheet_cut.regular_sheet`) : un sprite sans nom
        (la planche d'origine n'est pas réécrite), à enregistrer."""
        doc = SpriteDocument.from_spritesheet(sheet, frame_w, frame_h)
        doc.sheet_columns = columns
        doc._saved = None                              # pas encore enregistré : modifié
        self._doc = doc
        self._current_path = ""
        self._sync_document()

    def load_sheet(self, path: str, frame_w: int, frame_h: int) -> bool:
        """Charge une planche découpée en images de ``frame_w``×``frame_h`` ;
        ``False`` si illisible.

        « Enregistrer » réécrit ensuite toute la planche, même disposition.
        """
        img = QImage(path)
        if img.isNull():
            return False
        from .sprite_data import qimage_to_pil
        try:
            doc = SpriteDocument.from_spritesheet(qimage_to_pil(img), frame_w, frame_h)
        except ValueError:
            return False
        self._doc          = doc
        self._current_path = path
        self._sync_document()
        return True

    # ── Modifications non enregistrées ────────────────────────────────────

    def maybe_save(self) -> bool:
        """Sprite modifié : propose de l'enregistrer. ``False`` = annulé."""
        if not self._doc.modified:
            return True
        name = Path(self._current_path).name if self._current_path \
            else translate("SpritEd", "untitled")
        choice = self.ask_save_changes(name)
        if choice == "cancel":
            return False
        if choice == "save":
            self._save_sprite()
            return not self._doc.modified
        return True

    def can_close(self) -> bool:
        """Voir :meth:`maybe_save` ; les animations modifiées aussi."""
        return self.maybe_save() and self.animations.maybe_save(self.ask_save_changes)

    def can_leave_project(self) -> bool:
        """Sprite et animations modifiés : à enregistrer avant de changer de projet."""
        return self.can_close()

    def _on_project_opened(self, root: str) -> None:
        """Un autre projet s'ouvre : le sprite et les animations d'un autre
        projet sont fermés (un sprite neuf, jamais enregistré, reste)."""
        if self._current_path and not self.in_project(self._current_path, root):
            self.create_sprite(self.app.settings.get("sprite.new_width"),
                               self.app.settings.get("sprite.new_height"))
        anims = self.animations
        if (anims.path and not self.in_project(anims.path, root)) or \
                (anims.path is None and anims.data.sheet and not self.in_project(anims.data.sheet, root)):
            anims.clear()

    # ── Session ───────────────────────────────────────────────────────────

    def session_state(self) -> dict:
        """Image ouverte et disposition des panneaux."""
        state = {**super().session_state(), "image": self._current_path or "",
                 "docks": encode_bytes(self._window.saveState()),
                 "animations": str(self.animations.path or "")}
        if self._doc.sheet_columns is not None:          # planche : la redécouper pareil
            state["frame"] = [self._doc.width, self._doc.height]
        return state

    def restore_session_state(self, state: dict) -> None:
        """Disposition des panneaux, sprite et animations de la session
        précédente (s'ils appartiennent au projet ouvert)."""
        super().restore_session_state(state)
        docks = decode_bytes(state.get("docks"))
        if not docks.isEmpty():
            self._window.restoreState(docks)
        anims = state.get("animations")
        if isinstance(anims, str) and anims and Path(anims).is_file() and self.in_project(anims):
            self.animations.open(anims)
        path = state.get("image")
        if isinstance(path, str) and path and Path(path).is_file() and self.in_project(path):
            frame = state.get("frame")
            sheet = (isinstance(frame, list) and len(frame) == 2
                     and all(isinstance(v, int) and v > 0 for v in frame))
            if not (sheet and self.load_sheet(path, frame[0], frame[1])):
                self._load_image(path)

    def _save_sprite(self, ask: bool = True):
        path = self._current_path
        if ask or not path:
            path = self.app.file_manager.save_file(
                self, translate("SpritEd", "Save sprite"),
                translate("SpritEd", "PNG (*.png);;BMP (*.bmp)"),
                kind="sprite", name=self._current_path or "sprite.png")
        if not path:
            return
        try:
            # Plusieurs images : toute la planche (une seule image perdrait les autres)
            if self._doc.frame_count > 1:
                image = self._doc.to_spritesheet()
                self._doc.sheet_columns = self._doc.sheet_columns or self._doc.frame_count
            else:
                image = self._doc.composite(0)
            image.save(path)
        except Exception:
            QMessageBox.warning(self, "SpritEd", translate("SpritEd", "Could not save image."))
            return
        self._doc.mark_saved()
        self._current_path = path
        self._update_doc_label()

    # ── Selection actions ─────────────────────────────────────────────────────

    def _get_select_tool(self):
        from .tools import SelectTool
        if isinstance(self._canvas._tool, SelectTool):
            return self._canvas._tool
        return None

    def _sel_copy(self):
        t = self._get_select_tool()
        if t:
            t.copy()

    def _sel_cut(self):
        t = self._get_select_tool()
        if t:
            t.cut()
            self._update_undo_btns()

    def _sel_paste(self):
        t = self._get_select_tool()
        if t:
            t.paste()
            self._update_undo_btns()

    def _sel_delete(self):
        t = self._get_select_tool()
        if t:
            t.delete_selection()
            self._update_undo_btns()

    def _sel_deselect(self):
        t = self._get_select_tool()
        if t:
            t.deselect()

    # ── Flip ──────────────────────────────────────────────────────────────────

    def _flip_horizontal(self):
        if self._doc:
            self._doc.flip_horizontal(self._ctx.frame_idx)
            self._layers.refresh_thumbnails()
            self._canvas.repaint_canvas()
            self._update_undo_btns()

    def _flip_vertical(self):
        if self._doc:
            self._doc.flip_vertical(self._ctx.frame_idx)
            self._layers.refresh_thumbnails()
            self._canvas.repaint_canvas()
            self._update_undo_btns()

    # ── Ruines ────────────────────────────────────────────────────────────────

    def _make_ruins(self):
        """Image → Faire des ruines… : la ruine de l'image affichée, dans un
        nouveau sprite."""
        from .ruins_dialog import RuinsDialog
        image = self._doc.composite(self._ctx.frame_idx)
        if image.getbbox() is None:
            return
        dlg = RuinsDialog(image, self)
        if dlg.exec() != QDialog.DialogCode.Accepted or not self.maybe_save():
            return
        self.open_image(dlg.ruin())

    def open_image(self, image) -> None:
        """Ouvre ``image`` (PIL) comme un nouveau sprite d'une image, sans nom,
        à enregistrer."""
        doc = SpriteDocument.from_spritesheet(image.convert("RGBA"), image.width, image.height)
        doc._saved = None                              # pas encore enregistré : modifié
        self._doc = doc
        self._current_path = ""
        self._sync_document()

    # ── Tile grid ─────────────────────────────────────────────────────────────

    def _toggle_tile_grid(self, checked: bool = False):
        if self._toolbar.action("view.tile_grid").isChecked():
            self._open_tile_grid_dialog()
        else:
            self._canvas.set_tile_grid(False, self._tile_w, self._tile_h)

    def _open_tile_grid_dialog(self):
        dlg = QDialog(self)
        dlg.setWindowTitle(translate("SpritEd", "Configure grid"))
        form = QFormLayout(dlg)
        spin_w = QSpinBox()
        spin_w.setRange(1, 512)
        spin_w.setValue(self._tile_w)
        spin_h = QSpinBox()
        spin_h.setRange(1, 512)
        spin_h.setValue(self._tile_h)
        form.addRow(translate("SpritEd", "Tile width (px)"), spin_w)
        form.addRow(translate("SpritEd", "Tile height (px)"), spin_h)
        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                QDialogButtonBox.StandardButton.Cancel)
        btns.accepted.connect(dlg.accept)
        btns.rejected.connect(dlg.reject)
        form.addRow(btns)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self._tile_w = spin_w.value()
            self._tile_h = spin_h.value()
            self._canvas.set_tile_grid(True, self._tile_w, self._tile_h)
        else:
            self._toolbar.action("view.tile_grid").setChecked(False)

    # ── Preview animation ─────────────────────────────────────────────────────

    def _toggle_preview(self, checked: bool = False):
        # L'état du bouton suit la fenêtre (visibility_changed), y compris sa croix
        if self._preview_win.isVisible():
            self._preview_win.hide()
        else:
            self._preview_win.set_document(self._doc)
            self._preview_win.show()

    # ── Preview animation ─────────────────────────────────────────────────────

    def _toggle_onion_skin(self):
        self._canvas.set_onion_skin(self._toolbar.action("view.onion").isChecked())

    # ── Changer FPS ─────────────────────────────────────────────────────
    def _on_fps_changed(self, value: int):
        self._doc.frame_rate = value
        if self._preview_win.isVisible():
            self._preview_win.set_document(self._doc)

    # ── Changer taille brush ─────────────────────────────────────────────────────
    def _on_brush_changed(self, value: int):
        self._ctx.brush_size = value

    # ── H & V Symmetry ─────────────────────────────────────────────────────
    def _on_sym_h(self):
        self._ctx.symmetry_h = self._toolbar.action("draw.sym_h").isChecked()

    def _on_sym_v(self):
        self._ctx.symmetry_v = self._toolbar.action("draw.sym_v").isChecked()


    # ── Dithering ─────────────────────────────────────────────────────
    def _on_dithering(self):
        self._ctx.dithering = self._toolbar.action("draw.dither").isChecked()

    # ── Export gif ─────────────────────────────────────────────────────
    def _on_export_gif(self):
        from PySide6.QtWidgets import QMessageBox
        from .exporter import export_gif

        path = self.app.file_manager.save_file(
            self, translate("SpritEd", "Save animated GIF"), "GIF (*.gif)", kind="export")
        if not path:
            return
        try:
            export_gif(self._doc, path)
            QMessageBox.information(
                self, translate("SpritEd", "Export successful"),
                translate("SpritEd", "GIF saved: {path}").format(path=path)
            )
        except Exception as e:
            QMessageBox.critical(self, translate("SpritEd", "Export error"), str(e))


    def _on_export_spritesheet(self):
        from PySide6.QtWidgets import QMessageBox
        from .exporter import export_spritesheet
        from .export_dialog import SpritesheetExportDialog

        dlg = SpritesheetExportDialog(self._doc.frame_count, parent=self)
        if dlg.exec() != dlg.DialogCode.Accepted:
            return

        path = self.app.file_manager.save_file(
            self, translate("SpritEd", "Save spritesheet"), "PNG (*.png)", kind="export")
        if not path:
            return
        try:
            cols, rows = export_spritesheet(
                self._doc, path,
                layout=dlg.layout_mode,
                columns=dlg.columns,
            )
            QMessageBox.information(
                self, translate("SpritEd", "Export successful"),
                translate("SpritEd", "Spritesheet saved: {path}\n({cols} col × {rows} row)").format(
                    path=path, cols=cols, rows=rows
                )
            )
        except Exception as e:
            QMessageBox.critical(self, translate("SpritEd", "Export error"), str(e))
