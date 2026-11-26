"""
sprite_editor_tab.py — Main SpritEd tab for the Orvyx editor.
"""
from __future__ import annotations
from pathlib import Path

from orvyx.editor.i18n import translate, QT_TRANSLATE_NOOP

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QMessageBox,
    QSpinBox, QSplitter, QFrame, QToolButton, QButtonGroup, QColorDialog
)
from PySide6.QtGui import QColor, QImage, QKeySequence, QShortcut
from PySide6.QtCore import Qt, Signal

from orvyx.editor.ui.theme import get_sprited_theme, get_chrome_colors, get_editor_theme

from orvyx.editor.ui.tabs.base import BaseEditorTab
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import SpriteDocument, FMT
from orvyx.editor.ui.tabs.sprite_editor.canvas_widget import CanvasWidget
from orvyx.editor.ui.tabs.sprite_editor.layers_widget import LayersPanel
from orvyx.editor.ui.tabs.sprite_editor.tools import DrawContext, ToolId, make_tool
from orvyx.editor.ui.tabs.sprite_editor.favorite_colors import load_favorites, save_favorites
from orvyx.editor.ui.tabs.sprite_editor.preview_window import PreviewWindow
from orvyx.editor.ui.tabs.sprite_editor.timeline_widget import TimelineWidget

# ── Helpers ───────────────────────────────────────────────────────────────────

def _color_btn(color: QColor, size: int = 22) -> QPushButton:
    btn = QPushButton()
    btn.setFixedSize(size, size)
    btn.setStyleSheet(
        f"background:{color.name()}; border:1px solid #555; border-radius:3px;"
    )
    return btn


# ── SpriteEditorTab ───────────────────────────────────────────────────────────

class SpriteEditorTab(BaseEditorTab):
    """Main SpritEd widget, embeddable as a tab in Orvyx MainWindow."""

    session_key = "sprited"

    def __init__(self, app):
        super().__init__(app)
        self._separators = []
        self._theme_name = app.current_theme
        self._theme      = get_sprited_theme(app.current_theme)


        self._current_path: str | None = None
        self._tile_w: int = 8
        self._tile_h: int = 8

        # ── Draw context ──────────────────────────────────────────────────────
        self._ctx = DrawContext()
        self._ctx.fg_color   = QColor(160, 122, 240, 255)
        self._ctx.bg_color   = QColor(26,  26,  46,  255)
        self._ctx.on_changed = self._on_canvas_changed
        self._ctx.on_pick    = self._on_color_picked

        # ── Document ──────────────────────────────────────────────────────────
        self._doc = SpriteDocument.blank(16, 16, 1)
        self._ctx.doc = self._doc

        self._setup_ui()
        self._preview_win = PreviewWindow(parent=self)
        self._set_tool(ToolId.PENCIL)
        self._sync_document()

        # ── Favorite colors ───────────────────────────────────────────────────
        self.favorite_colors = FavoriteColorsWidget()
        self.favorite_colors.color_selected.connect(self._apply_color_to_active_tool)
        self._right_layout.addWidget(self.favorite_colors, 0)

    # ── Theme ─────────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str):
        self._theme_name = theme_name
        self._theme      = get_sprited_theme(theme_name)
        c  = get_chrome_colors(theme_name)
        et = get_editor_theme(theme_name)

        self._toolbar.setStyleSheet(
            f"background:{c['bg']}; border-bottom:1px solid {c['border']};"
        )
        self._apply_toolbar_theme()

        self._statusbar.setStyleSheet(f"background:{c['bg']};")
        for sep in self._separators:
            sep.setStyleSheet(f"background:{c['border']};")
        for lbl in (self._lbl_coords, self._lbl_doc):
            lbl.setStyleSheet(f"color:{c['fg']}; font-size:10px;")

        self._refresh_swatch(self._fg_btn, self._ctx.fg_color)
        self._refresh_swatch(self._bg_btn, self._ctx.bg_color)
        self._canvas.apply_theme(self._theme)
        for widget in self.findChildren(QWidget):
            widget.style().unpolish(widget)
            widget.style().polish(widget)
        self.style().unpolish(self)
        self.style().polish(self)

    def _refresh_swatch(self, btn: QPushButton, color: QColor):
        t = self._theme
        btn.setStyleSheet(
            f"background:{color.name()}; border:1px solid {t['swatch_border']}; border-radius:3px;"
        )

    def _apply_toolbar_theme(self):
        c  = get_chrome_colors(self._theme_name)
        et = get_editor_theme(self._theme_name)

        base = (
            f"QToolButton {{ background: transparent; color: {c['fg']};"
            f"border: none; border-radius: 3px; font-size: 13px; }}"
            f"QToolButton:hover {{ background: {c['border']}; }}"
            f"QToolButton:pressed {{ background: {c['btn_bg']}; }}"
        )
        tool_style = base + (
            f"QToolButton:checked {{ background: {c['btn_bg']}; }}"
        )
        for btn in (self._btn_new, self._btn_open, self._btn_save,
                    self._btn_undo, self._btn_redo,
                    self._btn_flip_h, self._btn_flip_v,
                    self._btn_zoom_out, self._btn_zoom_in,
                    self._btn_zoom_rst, self._btn_zoom_fit,
                    self._btn_preview, self._btn_onion,
                    self._btn_sym_h, self._btn_sym_v,
                    self._btn_dither):
            btn.setStyleSheet(base)
        for btn in self._tool_btns.values():
            btn.setStyleSheet(tool_style)
        self._btn_tile_grid.setStyleSheet(tool_style)

        label_style = f"color: {c['fg']}; background: transparent; font-size: 11px;"
        for lbl in self._toolbar.findChildren(QLabel):
            lbl.setStyleSheet(label_style)

        spin_style = (
            f"QSpinBox {{ background: {et['editor']['bg']}; color: {et['editor']['fg']};"
            f"border: 1px solid {c['border']}; border-radius: 3px; padding: 0 2px; }}"
        )
        for spin in (self._spin_w, self._spin_h, self._spin_fps, self._spin_brush):
            spin.setStyleSheet(spin_style)

    def _apply_color_to_active_tool(self, hex_color: str):
        color = QColor(hex_color)
        if color.isValid():
            self._ctx.fg_color = color
            self._refresh_swatch(self._fg_btn, color)

    # ── i18n ──────────────────────────────────────────────────────────────────

    def _t(self, source: str, **kw) -> str:
        s = translate("SpritEd", source)
        return s.format(**kw) if kw else s

    # ── UI construction ───────────────────────────────────────────────────────

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_toolbar())
        root.addWidget(self._build_separator())

        self._canvas = CanvasWidget()
        self._canvas.coords_changed.connect(self._on_coords)

        self._layers = LayersPanel()
        self._layers.apply_theme(self._theme_name)
        self._layers.layer_selected.connect(self._on_layer_selected)
        self._layers.layer_visibility_changed.connect(self._on_layer_vis)
        self._layers.add_layer_requested.connect(self._add_layer)
        self._layers.remove_layer_requested.connect(self._remove_layer)
        self._layers.layer_renamed.connect(self._on_layer_renamed)
        self._layers.layer_opacity_changed.connect(self._on_layer_opacity)
        self._layers.duplicate_layer_requested.connect(self._duplicate_layer)

        right_panel = QWidget()
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(0, 0, 0, 0)
        right_layout.setSpacing(0)
        right_layout.addWidget(self._layers, 1)

        self._right_panel  = right_panel
        self._right_layout = right_layout

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._canvas)
        splitter.addWidget(right_panel)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([700, 168])
        self._splitter = splitter

        root.addWidget(splitter, 1)
        root.addWidget(self._build_separator())
        self._timeline = TimelineWidget()
        self._timeline.apply_theme(self._theme_name)
        self._timeline.frame_selected.connect(self._on_frame_selected)
        self._timeline.add_frame_requested.connect(self._add_frame)
        self._timeline.remove_frame_requested.connect(self._remove_frame)
        self._timeline.duplicate_frame_requested.connect(self._duplicate_frame)
        self._timeline.frame_moved.connect(self._move_frame)
        root.addWidget(self._timeline)
        root.addWidget(self._build_separator())
        self._root_layout = root
        root.addWidget(self._build_statusbar())

        self._setup_shortcuts()
        self._separators = []

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        self._toolbar = bar
        bar.setFixedHeight(38)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.setSpacing(4)

        self._btn_new  = self._tbtn("✦", translate("SpritEd", "New sprite  (Ctrl+N)"))
        self._btn_open = self._tbtn("📂", translate("SpritEd", "Open PNG…  (Ctrl+O)"))
        self._btn_save = self._tbtn("💾", translate("SpritEd", "Save PNG…  (Ctrl+S)"))
        self._btn_new.clicked.connect(self._new_sprite)
        self._btn_open.clicked.connect(self._open_sprite)
        self._btn_save.clicked.connect(self._save_sprite)
        lay.addWidget(self._btn_new)
        lay.addWidget(self._btn_open)
        lay.addWidget(self._btn_save)
        lay.addWidget(self._vsep())

        tool_defs = [
            (ToolId.PENCIL,     "✏️",  QT_TRANSLATE_NOOP("SpritEd", "Pencil  (P)")),
            (ToolId.ERASER,     "⌫",   QT_TRANSLATE_NOOP("SpritEd", "Eraser  (E)")),
            (ToolId.FILL,       "🪣",  QT_TRANSLATE_NOOP("SpritEd", "Fill  (F)")),
            (ToolId.EYEDROPPER, "🔍",  QT_TRANSLATE_NOOP("SpritEd", "Eyedropper  (I)")),
            (ToolId.LINE,       "╱",   QT_TRANSLATE_NOOP("SpritEd", "Line  (L)")),
            (ToolId.RECT,       "▭",   QT_TRANSLATE_NOOP("SpritEd", "Rectangle  (R)")),
            (ToolId.CIRCLE,     "○",   QT_TRANSLATE_NOOP("SpritEd", "Circle  (C)")),
            (ToolId.SELECT,     "⬚",   QT_TRANSLATE_NOOP("SpritEd", "Selection (S)")),
        ]
        self._tool_btns: dict[ToolId, QToolButton] = {}
        for tid, icon, tip in tool_defs:
            btn = QToolButton()
            btn.setText(icon)
            btn.setToolTip(self._t(tip))
            btn.setFixedSize(28, 28)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, t=tid: self._set_tool(t))
            self._tool_btns[tid] = btn
            lay.addWidget(btn)
        lay.addWidget(self._vsep())

        lay.addWidget(QLabel(translate("SpritEd", "FG:")))
        self._fg_btn = _color_btn(self._ctx.fg_color)
        self._fg_btn.setToolTip(translate("SpritEd", "Foreground color"))
        self._fg_btn.clicked.connect(self._pick_fg)
        lay.addWidget(self._fg_btn)

        lay.addWidget(QLabel(translate("SpritEd", "BG:")))
        self._bg_btn = _color_btn(self._ctx.bg_color)
        self._bg_btn.setToolTip(translate("SpritEd", "Background color (right-click)"))
        self._bg_btn.clicked.connect(self._pick_bg)
        lay.addWidget(self._bg_btn)
        lay.addWidget(self._vsep())

        lay.addWidget(QLabel(translate("SpritEd", "W:")))
        self._spin_w = QSpinBox()
        self._spin_w.setRange(1, 1024)
        self._spin_w.setValue(16)
        self._spin_w.setFixedWidth(54)
        self._spin_w.setToolTip(translate("SpritEd", "Canvas width"))
        lay.addWidget(self._spin_w)

        lay.addWidget(QLabel(translate("SpritEd", "H:")))
        self._spin_h = QSpinBox()
        self._spin_h.setRange(1, 1024)
        self._spin_h.setValue(16)
        self._spin_h.setFixedWidth(54)
        self._spin_h.setToolTip(translate("SpritEd", "Canvas height"))
        lay.addWidget(self._spin_h)
        lay.addWidget(self._vsep())

        self._btn_undo = self._tbtn("↩", translate("SpritEd", "Undo"))
        self._btn_redo = self._tbtn("↪", translate("SpritEd", "Redo"))
        self._btn_undo.setEnabled(False)
        self._btn_redo.setEnabled(False)
        self._btn_undo.clicked.connect(self._undo)
        self._btn_redo.clicked.connect(self._redo)
        lay.addWidget(self._btn_undo)
        lay.addWidget(self._btn_redo)
        lay.addWidget(self._vsep())

        self._btn_zoom_out = self._tbtn("−",   translate("SpritEd", "Zoom out  (Ctrl+−)"))
        self._btn_zoom_in  = self._tbtn("+",   translate("SpritEd", "Zoom in  (Ctrl+=)"))
        self._btn_zoom_rst = self._tbtn("1:1", translate("SpritEd", "Reset zoom"))
        self._btn_zoom_fit = self._tbtn("⊡",  translate("SpritEd", "Fit to view"))
        self._btn_zoom_out.clicked.connect(self._zoom_out)
        self._btn_zoom_in.clicked.connect(self._zoom_in)
        self._btn_zoom_rst.clicked.connect(self._zoom_reset)
        self._btn_zoom_fit.clicked.connect(self._zoom_fit)
        for b in (self._btn_zoom_out, self._btn_zoom_in,
                  self._btn_zoom_rst, self._btn_zoom_fit):
            lay.addWidget(b)

        lay.addWidget(self._vsep())
        lay.addWidget(QLabel(translate("SpritEd", "FPS")))
        self._spin_fps = QSpinBox()
        self._spin_fps.setRange(1, 60)
        self._spin_fps.setValue(self._doc.frame_rate)
        self._spin_fps.setFixedWidth(48)
        self._spin_fps.setToolTip(translate("SpritEd", "Animation frame rate"))
        self._spin_fps.valueChanged.connect(self._on_fps_changed)
        lay.addWidget(self._spin_fps)

        lay.addWidget(self._vsep())
        lay.addWidget(QLabel(translate("SpritEd", "Brush")))
        self._spin_brush = QSpinBox()
        self._spin_brush.setRange(1, 32)
        self._spin_brush.setValue(1)
        self._spin_brush.setFixedWidth(44)
        self._spin_brush.setToolTip(translate("SpritEd", "Brush size in pixels"))
        self._spin_brush.valueChanged.connect(self._on_brush_changed)
        lay.addWidget(self._spin_brush)

        lay.addWidget(self._vsep())
        self._btn_sym_h = self._tbtn("⇆", translate("SpritEd", "Horizontal symmetry"))
        self._btn_sym_h.setCheckable(True)
        self._btn_sym_h.clicked.connect(self._on_sym_h)
        self._btn_sym_v = self._tbtn("⇅", translate("SpritEd", "Vertical symmetry"))
        self._btn_sym_v.setCheckable(True)
        self._btn_sym_v.clicked.connect(self._on_sym_v)
        lay.addWidget(self._btn_sym_h)
        lay.addWidget(self._btn_sym_v)

        self._btn_dither = self._tbtn("⠿", translate("SpritEd", "Dithering"))
        self._btn_dither.setCheckable(True)
        self._btn_dither.clicked.connect(self._on_dithering)
        lay.addWidget(self._btn_dither)

        self._btn_preview = self._tbtn("▶", translate("SpritEd", "Preview"))
        self._btn_preview.setCheckable(True)
        self._btn_preview.clicked.connect(self._toggle_preview)
        lay.addWidget(self._btn_preview)

        self._btn_onion = self._tbtn("⊙", translate("SpritEd", "Onion skin"))
        self._btn_onion.setCheckable(True)
        self._btn_onion.clicked.connect(self._toggle_onion_skin)
        lay.addWidget(self._btn_onion)

        self._btn_flip_h = self._tbtn("↔", translate("SpritEd", "Flip horizontal (H)"))
        self._btn_flip_v = self._tbtn("↕", translate("SpritEd", "Flip vertical (V)"))
        self._btn_flip_h.clicked.connect(self._flip_horizontal)
        self._btn_flip_v.clicked.connect(self._flip_vertical)
        lay.addWidget(self._btn_flip_h)
        lay.addWidget(self._btn_flip_v)

        self._btn_tile_grid = self._tbtn("⊞", translate("SpritEd", "Tileset grid"))
        self._btn_tile_grid.setCheckable(True)
        self._btn_tile_grid.setChecked(False)
        self._btn_tile_grid.clicked.connect(self._toggle_tile_grid)
        lay.addWidget(self._btn_tile_grid)

        lay.addWidget(self._vsep())

        self._btn_export_gif = self._tbtn("⬇GIF", translate("SpritEd", "Export GIF"))
        self._btn_export_gif.clicked.connect(self._on_export_gif)
        self._btn_export_sheet = self._tbtn("⬇PNG", translate("SpritEd", "Export Spritesheet", "sprited.toolbar.export_sheet"))
        self._btn_export_sheet.clicked.connect(self._on_export_spritesheet)
        lay.addWidget(self._btn_export_gif)
        lay.addWidget(self._btn_export_sheet)

        lay.addStretch()

        self._tool_group = QButtonGroup(self)
        self._tool_group.setExclusive(True)
        for tid, btn in self._tool_btns.items():
            self._tool_group.addButton(btn)

        self._apply_toolbar_theme()
        return bar

    def _build_statusbar(self) -> QWidget:
        bar = QWidget()
        self._statusbar = bar
        bar.setFixedHeight(22)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 0, 8, 0)
        self._lbl_coords = QLabel("—")
        self._lbl_doc    = QLabel("")
        lay.addWidget(self._lbl_coords)
        lay.addStretch()
        lay.addWidget(self._lbl_doc)
        return bar

    def _build_separator(self) -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background:{self._theme['sep_color']};")
        self._separators.append(sep)
        return sep

    @staticmethod
    def _tbtn(text: str, tip: str = "") -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setToolTip(tip)
        btn.setFixedSize(28, 28)
        return btn

    def _vsep(self) -> QFrame:
        c = get_chrome_colors(self._theme_name)
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFixedWidth(1)
        f.setStyleSheet(f"background: {c['border']};")
        self._separators.append(f)
        return f

    def _setup_shortcuts(self):
        pairs = [
            ("S",      lambda: self._set_tool(ToolId.SELECT)),
            ("Escape", self._sel_deselect),
            ("Ctrl+C", self._sel_copy),
            ("Ctrl+X", self._sel_cut),
            ("Ctrl+V", self._sel_paste),
            ("Delete", self._sel_delete),
            ("Ctrl+N", self._new_sprite),
            ("Ctrl+O", self._open_sprite),
            ("Ctrl+Z", self._undo),
            ("Ctrl+Y", self._redo),
            ("P",      lambda: self._set_tool(ToolId.PENCIL)),
            ("E",      lambda: self._set_tool(ToolId.ERASER)),
            ("F",      lambda: self._set_tool(ToolId.FILL)),
            ("I",      lambda: self._set_tool(ToolId.EYEDROPPER)),
            ("L",      lambda: self._set_tool(ToolId.LINE)),
            ("R",      lambda: self._set_tool(ToolId.RECT)),
            ("C",      lambda: self._set_tool(ToolId.CIRCLE)),
            ("H",      self._flip_horizontal),
            ("V",      self._flip_vertical),
        ]
        for key, slot in pairs:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(slot)
        self._save_shortcut = QShortcut(QKeySequence("Ctrl+S"), self)
        self._save_shortcut.setContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self._save_shortcut.activated.connect(self._save_sprite)

    # ── Document sync ─────────────────────────────────────────────────────────

    def _sync_document(self):
        self._canvas.set_document(self._doc)
        self._canvas.set_frame(0)
        self._layers.set_document(self._doc)
        self._layers.set_frame(0)
        self._timeline.set_document(self._doc)

        if hasattr(self, "_spin_fps"):
            self._spin_fps.setValue(self._doc.frame_rate)

        self._ctx.doc       = self._doc
        self._ctx.layer_idx = 0
        self._ctx.frame_idx = 0
        self._update_doc_label()

        if hasattr(self, "_preview_win") and self._preview_win.isVisible():
            self._preview_win.set_document(self._doc)


    def _update_doc_label(self):
        name = self._current_path.split("/")[-1] if self._current_path else translate("SpritEd", "untitled")
        self._lbl_doc.setText(
            translate("SpritEd", "{name}  {w}×{h}  {frames} frame(s)").format(name=name, w=self._doc.width,
                    h=self._doc.height, frames=self._doc.frame_count)
        )

    # ── Tool management ───────────────────────────────────────────────────────

    def _set_tool(self, tid: ToolId):
        self._ctx.doc = self._doc
        tool = make_tool(tid, self._ctx)
        self._canvas.set_tool(tool)
        self._tool_btns[tid].setChecked(True)

    # ── Canvas callback (définition UNIQUE) ───────────────────────────────────

    def _on_canvas_changed(self):
        self._canvas.repaint_canvas()
        self._layers.refresh_thumbnails()
        self._timeline.refresh_thumbnails()
        self._update_undo_btns()
        # Rafraîchit la preview sans toucher au timer ni réinitialiser _fi
        if hasattr(self, "_preview_win") and self._preview_win.isVisible():
            self._preview_win.refresh_frame()

    def _on_coords(self, x: int, y: int):
        if x < 0:
            self._lbl_coords.setText("—")
        else:
            self._lbl_coords.setText(f"({x}, {y})")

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
            if hasattr(self, "_preview_win") and self._preview_win.isVisible():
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
        if hasattr(self, "_preview_win") and self._preview_win.isVisible():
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

    def _undo(self):
        if self._doc and self._doc.undo():
            self._layers.refresh()
            self._canvas.repaint_canvas()
        self._update_undo_btns()

    def _redo(self):
        if self._doc and self._doc.redo():
            self._layers.refresh()
            self._canvas.repaint_canvas()
        self._update_undo_btns()

    def _update_undo_btns(self):
        if hasattr(self, "_btn_undo"):
            self._btn_undo.setEnabled(self._doc.can_undo if self._doc else False)
            self._btn_redo.setEnabled(self._doc.can_redo if self._doc else False)

    # ── Zoom ──────────────────────────────────────────────────────────────────

    def _zoom_in(self):   self._canvas.zoom_in()
    def _zoom_out(self):  self._canvas.zoom_out()
    def _zoom_reset(self): self._canvas.zoom_reset()
    def _zoom_fit(self):  self._canvas.zoom_fit()

    # ── File operations ───────────────────────────────────────────────────────

    def _new_sprite(self):
        if not self.maybe_save():
            return
        self._doc          = SpriteDocument.blank(self._spin_w.value(), self._spin_h.value(), 1)
        self._current_path = None
        self._sync_document()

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
        self._spin_w.setValue(img.width())
        self._spin_h.setValue(img.height())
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
        return self.maybe_save()

    # ── Session ───────────────────────────────────────────────────────────

    def session_splitters(self):
        return [self._splitter]

    def session_state(self) -> dict:
        return {**super().session_state(), "image": self._current_path or ""}

    def restore_session_state(self, state: dict) -> None:
        super().restore_session_state(state)
        path = state.get("image")
        if isinstance(path, str) and path and Path(path).is_file():
            self._load_image(path)

    def _save_sprite(self):
        path = self.app.file_manager.save_file(
            self, translate("SpritEd", "Save sprite"),
            translate("SpritEd", "PNG (*.png);;BMP (*.bmp)"),
            kind="sprite", name=self._current_path or "sprite.png")
        if not path:
            return
        try:
            self._doc.composite(self._ctx.frame_idx).save(path)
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
        if t: t.copy()

    def _sel_cut(self):
        t = self._get_select_tool()
        if t: t.cut(); self._update_undo_btns()

    def _sel_paste(self):
        t = self._get_select_tool()
        if t: t.paste(); self._update_undo_btns()

    def _sel_delete(self):
        t = self._get_select_tool()
        if t: t.delete_selection(); self._update_undo_btns()

    def _sel_deselect(self):
        t = self._get_select_tool()
        if t: t.deselect()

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

    # ── Tile grid ─────────────────────────────────────────────────────────────

    def _toggle_tile_grid(self):
        if self._btn_tile_grid.isChecked():
            self._open_tile_grid_dialog()
        else:
            self._canvas.set_tile_grid(False, self._tile_w, self._tile_h)

    def _open_tile_grid_dialog(self):
        from PySide6.QtWidgets import QDialog, QFormLayout, QDialogButtonBox
        dlg = QDialog(self)
        dlg.setWindowTitle(translate("SpritEd", "Configure grid"))
        form = QFormLayout(dlg)
        spin_w = QSpinBox(); spin_w.setRange(1, 512); spin_w.setValue(self._tile_w)
        spin_h = QSpinBox(); spin_h.setRange(1, 512); spin_h.setValue(self._tile_h)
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
            self._btn_tile_grid.setChecked(False)

    # ── Preview animation ─────────────────────────────────────────────────────

    def _toggle_preview(self):
        if self._preview_win.isVisible():
            self._preview_win.hide()
            self._btn_preview.setChecked(False)
        else:
            self._preview_win.set_document(self._doc)
            self._preview_win.show()
            self._btn_preview.setChecked(True)

    # ── Preview animation ─────────────────────────────────────────────────────

    def _toggle_onion_skin(self):
        self._canvas.set_onion_skin(self._btn_onion.isChecked())

    # ── Changer FPS ─────────────────────────────────────────────────────
    def _on_fps_changed(self, value: int):
        self._doc.frame_rate = value
        if hasattr(self, "_preview_win") and self._preview_win.isVisible():
            self._preview_win.set_document(self._doc)

    # ── Changer taille brush ─────────────────────────────────────────────────────
    def _on_brush_changed(self, value: int):
        self._ctx.brush_size = value

    # ── H & V Symmetry ─────────────────────────────────────────────────────
    def _on_sym_h(self):
        self._ctx.symmetry_h = self._btn_sym_h.isChecked()

    def _on_sym_v(self):
        self._ctx.symmetry_v = self._btn_sym_v.isChecked()


    # ── Dithering ─────────────────────────────────────────────────────
    def _on_dithering(self):
        self._ctx.dithering = self._btn_dither.isChecked()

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


# ── _ColorSlotButton ──────────────────────────────────────────────────────────

class _ColorSlotButton(QPushButton):
    left_clicked  = Signal(int)
    right_clicked = Signal(int)

    def __init__(self, idx: int, parent=None):
        super().__init__(parent)
        self._idx = idx

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit(self._idx)
        else:
            self.left_clicked.emit(self._idx)


# ── FavoriteColorsWidget ──────────────────────────────────────────────────────

class FavoriteColorsWidget(QWidget):
    color_selected = Signal(str)
    MAX_COLORS = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self._colors: list[str | None] = self._load()
        self._build_ui()


    def _load(self) -> list[str | None]:
        colors = load_favorites()
        return (colors + [None] * self.MAX_COLORS)[:self.MAX_COLORS]

    def _build_ui(self):
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(4)
        label = QLabel(translate("SpritEd", "Favorite colors"))
        label.setStyleSheet("font-size:10px;")
        layout.addWidget(label)
        self._btns: list[_ColorSlotButton] = []
        for row in range(2):
            row_layout = QHBoxLayout()
            row_layout.setSpacing(4)
            for col in range(5):
                idx = row * 5 + col
                btn = _ColorSlotButton(idx)
                btn.setFixedSize(22, 22)
                btn.left_clicked.connect(self._on_select)
                btn.right_clicked.connect(self._on_change)
                self._btns.append(btn)
                row_layout.addWidget(btn)
            row_layout.addStretch()
            layout.addLayout(row_layout)
        self._refresh_btns()

    def _refresh_btns(self):
        for i, btn in enumerate(self._btns):
            color = self._colors[i]
            if color:
                btn.setStyleSheet(f"background:{color}; border:1px solid #555; border-radius:3px;")
                btn.setToolTip(color)
            else:
                btn.setStyleSheet("background:#2a2a30; border:1px solid #444; border-radius:3px;")
                btn.setToolTip(translate("SpritEd", "Add color to favorites"))

    def _on_select(self, idx: int):
        color = self._colors[idx]
        if color:
            self.color_selected.emit(color)

    def _on_change(self, idx: int):
        initial = QColor(self._colors[idx]) if self._colors[idx] else QColor("#ffffff")
        color = QColorDialog.getColor(initial, self)
        if color.isValid():
            self._colors[idx] = color.name().upper()
            save_favorites([c for c in self._colors if c])
            self._refresh_btns()