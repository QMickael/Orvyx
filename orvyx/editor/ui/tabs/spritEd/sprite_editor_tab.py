"""
sprite_editor_tab.py — Main SpritEd tab for the Orvyx editor.

Wires together:
  • CanvasWidget   (pixel drawing area)
  • LayersPanel    (layer list)
  • DrawContext    (shared state passed to tools)
  • Toolbar        (tool buttons, color swatches, zoom, new/open/save)
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QFileDialog, QMessageBox,
    QSpinBox, QSplitter, QFrame, QSizePolicy,
    QToolButton,
)
from PyQt6.QtGui import QColor, QImage, QPainter, QKeySequence, QShortcut
from PyQt6.QtCore import Qt, QSize

from orvyx.editor.i18n.i18n import I18n

from .sprite_data import SpriteDocument, FMT
from .canvas_widget import CanvasWidget
from .layers_widget import LayersPanel
from .tools import DrawContext, ToolId, make_tool


# ── Helpers ───────────────────────────────────────────────────────────────────

def _color_btn(color: QColor, size: int = 22) -> QPushButton:
    btn = QPushButton()
    btn.setFixedSize(size, size)
    btn.setStyleSheet(
        f"background:{color.name()}; border:1px solid #555; border-radius:3px;"
    )
    return btn


# ── SpriteEditorTab ───────────────────────────────────────────────────────────

class SpriteEditorTab(QWidget):
    """Main SpritEd widget, embeddable as a tab in Orvyx MainWindow."""

    def __init__(self, i18n: I18n):
        super().__init__()
        self._i18n        = i18n
        self._current_path: str | None = None

        # ── Draw context (shared with tools) ──────────────────────────────────
        self._ctx = DrawContext()
        self._ctx.fg_color   = QColor(160, 122, 240, 255)
        self._ctx.bg_color   = QColor(26,  26,  46,  255)
        self._ctx.on_changed = self._on_canvas_changed
        self._ctx.on_pick    = self._on_color_picked

        # ── Document ──────────────────────────────────────────────────────────
        self._doc = SpriteDocument.blank(16, 16, 1)
        self._ctx.doc = self._doc

        self._setup_ui()
        self._set_tool(ToolId.PENCIL)
        self._sync_document()

    # ── i18n ──────────────────────────────────────────────────────────────────

    def _t(self, key: str, **kw) -> str:
        s = self._i18n.t(key)
        return s.format(**kw) if kw else s

    # ── UI construction ───────────────────────────────────────────────────────

    def _setup_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        root.addWidget(self._build_toolbar())
        root.addWidget(self._build_separator())

        # ── Main area: canvas + layers ────────────────────────────────────────
        self._canvas = CanvasWidget()
        self._canvas.coords_changed.connect(self._on_coords)

        self._layers = LayersPanel()
        self._layers.layer_selected.connect(self._on_layer_selected)
        self._layers.layer_visibility_changed.connect(self._on_layer_vis)
        self._layers.add_layer_requested.connect(self._add_layer)
        self._layers.remove_layer_requested.connect(self._remove_layer)

        splitter = QSplitter(Qt.Orientation.Horizontal)
        splitter.addWidget(self._canvas)
        splitter.addWidget(self._layers)
        splitter.setStretchFactor(0, 1)
        splitter.setStretchFactor(1, 0)
        splitter.setSizes([700, 168])

        root.addWidget(splitter, 1)
        root.addWidget(self._build_separator())
        root.addWidget(self._build_statusbar())

        # ── Keyboard shortcuts ────────────────────────────────────────────────
        self._setup_shortcuts()

    def _build_toolbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(38)
        bar.setStyleSheet("background:#111114; border-bottom:1px solid #2a2a30;")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(6, 3, 6, 3)
        lay.setSpacing(4)

        # File buttons
        self._btn_new   = self._tbtn("✦", "New sprite  (Ctrl+N)")
        self._btn_open  = self._tbtn("📂", "Open PNG…  (Ctrl+O)")
        self._btn_save  = self._tbtn("💾", "Save PNG…  (Ctrl+S)")
        self._btn_new.clicked.connect(self._new_sprite)
        self._btn_open.clicked.connect(self._open_sprite)
        self._btn_save.clicked.connect(self._save_sprite)
        lay.addWidget(self._btn_new)
        lay.addWidget(self._btn_open)
        lay.addWidget(self._btn_save)
        lay.addWidget(self._vsep())

        # Tool buttons  {ToolId: (icon, tooltip)}
        tool_defs = [
            (ToolId.PENCIL,     "✏️",  "Pencil  (P)"),
            (ToolId.ERASER,     "⌫",   "Eraser  (E)"),
            (ToolId.FILL,       "🪣",  "Fill  (F)"),
            (ToolId.EYEDROPPER, "🔍",  "Eyedropper  (I)"),
            (ToolId.LINE,       "╱",   "Line  (L)"),
            (ToolId.RECT,       "▭",   "Rectangle  (R)"),
        ]
        self._tool_btns: dict[ToolId, QToolButton] = {}
        for tid, icon, tip in tool_defs:
            btn = QToolButton()
            btn.setText(icon)
            btn.setToolTip(tip)
            btn.setFixedSize(28, 28)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _, t=tid: self._set_tool(t))
            self._tool_btns[tid] = btn
            lay.addWidget(btn)
        lay.addWidget(self._vsep())

        # Color swatches
        lay.addWidget(QLabel("FG:"))
        self._fg_btn = _color_btn(self._ctx.fg_color)
        self._fg_btn.setToolTip("Foreground color")
        self._fg_btn.clicked.connect(self._pick_fg)
        lay.addWidget(self._fg_btn)

        lay.addWidget(QLabel("BG:"))
        self._bg_btn = _color_btn(self._ctx.bg_color)
        self._bg_btn.setToolTip("Background color (right-click)")
        self._bg_btn.clicked.connect(self._pick_bg)
        lay.addWidget(self._bg_btn)

        lay.addWidget(self._vsep())

        # Document size spinboxes (new sprite creation)
        lay.addWidget(QLabel("W:"))
        self._spin_w = QSpinBox()
        self._spin_w.setRange(1, 1024)
        self._spin_w.setValue(16)
        self._spin_w.setFixedWidth(54)
        self._spin_w.setToolTip("Canvas width")
        lay.addWidget(self._spin_w)

        lay.addWidget(QLabel("H:"))
        self._spin_h = QSpinBox()
        self._spin_h.setRange(1, 1024)
        self._spin_h.setValue(16)
        self._spin_h.setFixedWidth(54)
        self._spin_h.setToolTip("Canvas height")
        lay.addWidget(self._spin_h)

        lay.addWidget(self._vsep())

        # Zoom controls
        self._btn_zoom_out = self._tbtn("−", "Zoom out  (Ctrl+−)")
        self._btn_zoom_in  = self._tbtn("+", "Zoom in  (Ctrl+=)")
        self._btn_zoom_rst = self._tbtn("1:1", "Reset zoom")
        self._btn_zoom_fit = self._tbtn("⊡", "Fit to view")
        self._btn_zoom_out.clicked.connect(self._zoom_out)
        self._btn_zoom_in.clicked.connect(self._zoom_in)
        self._btn_zoom_rst.clicked.connect(self._zoom_reset)
        self._btn_zoom_fit.clicked.connect(self._zoom_fit)
        for b in (self._btn_zoom_out, self._btn_zoom_in,
                  self._btn_zoom_rst, self._btn_zoom_fit):
            lay.addWidget(b)

        lay.addStretch()
        return bar

    def _build_statusbar(self) -> QWidget:
        bar = QWidget()
        bar.setFixedHeight(22)
        bar.setStyleSheet("background:#111114;")
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(8, 0, 8, 0)
        self._lbl_coords = QLabel("—")
        self._lbl_coords.setStyleSheet("color:#555; font-size:10px;")
        self._lbl_doc    = QLabel("")
        self._lbl_doc.setStyleSheet("color:#555; font-size:10px;")
        lay.addWidget(self._lbl_coords)
        lay.addStretch()
        lay.addWidget(self._lbl_doc)
        return bar

    def _build_separator(self) -> QFrame:
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setFixedHeight(1)
        sep.setStyleSheet("background:#2a2a30;")
        return sep

    @staticmethod
    def _tbtn(text: str, tip: str = "") -> QToolButton:
        btn = QToolButton()
        btn.setText(text)
        btn.setToolTip(tip)
        btn.setFixedSize(28, 28)
        return btn

    @staticmethod
    def _vsep() -> QFrame:
        f = QFrame()
        f.setFrameShape(QFrame.Shape.VLine)
        f.setFixedWidth(1)
        f.setStyleSheet("background:#2a2a30;")
        return f

    def _setup_shortcuts(self):
        pairs = [
            ("Ctrl+N", self._new_sprite),
            ("Ctrl+O", self._open_sprite),
            ("Ctrl+S", self._save_sprite),
            ("Ctrl+Z", self._undo),
            ("Ctrl+Y", self._redo),
            ("P",      lambda: self._set_tool(ToolId.PENCIL)),
            ("E",      lambda: self._set_tool(ToolId.ERASER)),
            ("F",      lambda: self._set_tool(ToolId.FILL)),
            ("I",      lambda: self._set_tool(ToolId.EYEDROPPER)),
            ("L",      lambda: self._set_tool(ToolId.LINE)),
            ("R",      lambda: self._set_tool(ToolId.RECT)),
        ]
        for key, slot in pairs:
            sc = QShortcut(QKeySequence(key), self)
            sc.activated.connect(slot)

    # ── Document sync ─────────────────────────────────────────────────────────

    def _sync_document(self):
        self._canvas.set_document(self._doc)
        self._canvas.set_frame(0)
        self._layers.set_document(self._doc)
        self._layers.set_frame(0)
        self._ctx.doc        = self._doc
        self._ctx.layer_idx  = 0
        self._ctx.frame_idx  = 0
        self._update_doc_label()

    def _update_doc_label(self):
        name = self._current_path.split("/")[-1] if self._current_path else "untitled"
        self._lbl_doc.setText(
            f"{name}  {self._doc.width}×{self._doc.height}  "
            f"{self._doc.frame_count} frame(s)"
        )

    # ── Tool management ───────────────────────────────────────────────────────

    def _set_tool(self, tid: ToolId):
        self._ctx.doc = self._doc
        tool = make_tool(tid, self._ctx)
        self._canvas.set_tool(tool)
        for t, btn in self._tool_btns.items():
            btn.setChecked(t == tid)

    # ── Canvas callbacks ──────────────────────────────────────────────────────

    def _on_canvas_changed(self):
        self._canvas.repaint_canvas()
        self._layers.refresh_thumbnails()

    def _on_coords(self, x: int, y: int):
        if x < 0:
            self._lbl_coords.setText("—")
        else:
            self._lbl_coords.setText(f"({x}, {y})")

    # ── Color pickers ─────────────────────────────────────────────────────────

    def _pick_fg(self):
        from PyQt6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(self._ctx.fg_color, self, "Foreground color",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self._ctx.fg_color = c
            self._fg_btn.setStyleSheet(
                f"background:{c.name()}; border:1px solid #555; border-radius:3px;"
            )

    def _pick_bg(self):
        from PyQt6.QtWidgets import QColorDialog
        c = QColorDialog.getColor(self._ctx.bg_color, self, "Background color",
                                  QColorDialog.ColorDialogOption.ShowAlphaChannel)
        if c.isValid():
            self._ctx.bg_color = c
            self._bg_btn.setStyleSheet(
                f"background:{c.name()}; border:1px solid #555; border-radius:3px;"
            )

    def _on_color_picked(self, color: QColor):
        self._ctx.fg_color = color
        self._fg_btn.setStyleSheet(
            f"background:{color.name()}; border:1px solid #555; border-radius:3px;"
        )

    # ── Layer actions ─────────────────────────────────────────────────────────

    def _on_layer_selected(self, idx: int):
        self._ctx.layer_idx = idx

    def _on_layer_vis(self, idx: int):
        if self._doc and idx < len(self._doc.layers):
            layer = self._doc.layers[idx]
            layer.visible = not layer.visible
            self._layers.refresh()
            self._canvas.repaint_canvas()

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

    # ── Undo / redo ───────────────────────────────────────────────────────────

    def _undo(self):
        if self._doc and self._doc.undo():
            self._layers.refresh()
            self._canvas.repaint_canvas()

    def _redo(self):
        if self._doc and self._doc.redo():
            self._layers.refresh()
            self._canvas.repaint_canvas()

    # ── Zoom ──────────────────────────────────────────────────────────────────

    def _zoom_in(self):
        self._canvas.zoom_in()

    def _zoom_out(self):
        self._canvas.zoom_out()

    def _zoom_reset(self):
        self._canvas.zoom_reset()

    def _zoom_fit(self):
        self._canvas.zoom_fit()

    # ── File operations ───────────────────────────────────────────────────────

    def _new_sprite(self):
        w = self._spin_w.value()
        h = self._spin_h.value()
        self._doc          = SpriteDocument.blank(w, h, 1)
        self._current_path = None
        self._sync_document()

    def _open_sprite(self):
        path, _ = QFileDialog.getOpenFileName(
            self, "Open sprite", "",
            "Images (*.png *.bmp *.jpg *.jpeg)"
        )
        if not path:
            return
        img = QImage(path)
        if img.isNull():
            QMessageBox.warning(self, "SpritEd", "Could not load image.")
            return
        img = img.convertToFormat(FMT)
        doc = SpriteDocument(img.width(), img.height(), 1)
        from .sprite_data import LayerData
        layer = LayerData("Layer 0")
        layer.images = [img]
        doc.layers   = [layer]
        self._doc          = doc
        self._current_path = path
        self._spin_w.setValue(img.width())
        self._spin_h.setValue(img.height())
        self._sync_document()

    def _save_sprite(self):
        path, _ = QFileDialog.getSaveFileName(
            self, "Save sprite", self._current_path or "sprite.png",
            "PNG (*.png);;BMP (*.bmp)"
        )
        if not path:
            return
        composite = self._doc.composite(self._ctx.frame_idx)
        if not composite.save(path):
            QMessageBox.warning(self, "SpritEd", "Could not save image.")
            return
        self._current_path = path
        self._update_doc_label()