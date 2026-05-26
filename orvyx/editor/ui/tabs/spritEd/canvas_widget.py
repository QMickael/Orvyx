"""
canvas_widget.py — Zoomable pixel-art drawing canvas for SpritEd.

• Renders the composited document frame (all visible layers) scaled to zoom.
• Overlays a pixel grid.
• Routes mouse events to the active drawing tool.
• Checkerboard background for transparency.
"""
from __future__ import annotations

from PyQt6.QtWidgets import QWidget, QSizePolicy
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QImage, QTransform, QBrush, QPixmap,
)
from PyQt6.QtCore import Qt, QSize, QRect, pyqtSignal

from .sprite_data import SpriteDocument, blank_image, FMT
from .tools import BaseTool, DrawContext


# ── Constants ─────────────────────────────────────────────────────────────────

ZOOM_LEVELS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32]
ZOOM_DEFAULT = 4   # index in ZOOM_LEVELS → 8×

CHECKER_A = QColor(40,  40,  46)
CHECKER_B = QColor(30,  30,  36)
CHECKER_SIZE = 4   # checker square size in screen pixels (before zoom has no effect here)

GRID_COLOR = QColor(255, 255, 255, 22)


# ── CanvasWidget ──────────────────────────────────────────────────────────────

class CanvasWidget(QWidget):
    """
    Main drawing area.  Owned by SpriteEditorTab.

    Signals
    -------
    coords_changed(x, y)  — pixel under cursor (or -1,-1 when outside)
    """

    coords_changed = pyqtSignal(int, int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMouseTracking(True)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)

        self._doc:        SpriteDocument | None = None
        self._frame_idx:  int = 0
        self._zoom_idx:   int = ZOOM_DEFAULT
        self._show_grid:  bool = True
        self._tool:       BaseTool | None = None

        # Offset so the canvas is centred inside the widget
        self._ox: int = 0
        self._oy: int = 0

        # Build checker tile once
        self._checker_tile = self._make_checker()

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self.update()

    def set_frame(self, idx: int):
        self._frame_idx = idx
        self.update()

    def set_tool(self, tool: BaseTool):
        self._tool = tool

    def set_show_grid(self, show: bool):
        self._show_grid = show
        self.update()

    @property
    def zoom(self) -> int:
        return ZOOM_LEVELS[self._zoom_idx]

    def zoom_in(self):
        if self._zoom_idx < len(ZOOM_LEVELS) - 1:
            self._zoom_idx += 1
            self.update()

    def zoom_out(self):
        if self._zoom_idx > 0:
            self._zoom_idx -= 1
            self.update()

    def zoom_reset(self):
        self._zoom_idx = ZOOM_DEFAULT
        self.update()

    def zoom_fit(self):
        """Choose the largest zoom that still fits inside the widget."""
        if self._doc is None:
            return
        max_zx = self.width()  // self._doc.width
        max_zy = self.height() // self._doc.height
        target = min(max_zx, max_zy)
        # pick the closest zoom level ≤ target
        idx = 0
        for i, z in enumerate(ZOOM_LEVELS):
            if z <= target:
                idx = i
        self._zoom_idx = idx
        self.update()

    def repaint_canvas(self):
        self.update()

    # ── Size hint ─────────────────────────────────────────────────────────────

    def sizeHint(self) -> QSize:
        if self._doc is None:
            return QSize(512, 512)
        z = self.zoom
        return QSize(self._doc.width * z + 64, self._doc.height * z + 64)

    # ── Coordinate helpers ────────────────────────────────────────────────────

    def _canvas_rect(self) -> QRect:
        if self._doc is None:
            return QRect()
        z = self.zoom
        cw, ch = self._doc.width * z, self._doc.height * z
        ox = max(0, (self.width()  - cw) // 2)
        oy = max(0, (self.height() - ch) // 2)
        self._ox, self._oy = ox, oy
        return QRect(ox, oy, cw, ch)

    def _to_pixel(self, sx: int, sy: int) -> tuple[int, int]:
        z  = self.zoom
        rx = (sx - self._ox) // z
        ry = (sy - self._oy) // z
        return rx, ry

    # ── Checker tile ──────────────────────────────────────────────────────────

    @staticmethod
    def _make_checker() -> QPixmap:
        cs = CHECKER_SIZE * 2
        img = QImage(cs, cs, FMT)
        for y in range(cs):
            for x in range(cs):
                even = ((x // CHECKER_SIZE) + (y // CHECKER_SIZE)) % 2 == 0
                img.setPixel(x, y,
                             CHECKER_A.rgba() if even else CHECKER_B.rgba())
        return QPixmap.fromImage(img)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Dark background
        painter.fillRect(self.rect(), QColor(22, 22, 27))

        if self._doc is None:
            painter.end()
            return

        cr = self._canvas_rect()
        z  = self.zoom

        # ── Checkerboard (transparency indicator) ─────────────────────────────
        painter.save()
        painter.setClipRect(cr)
        painter.drawTiledPixmap(cr, self._checker_tile)
        painter.restore()

        # ── Sprite composite ──────────────────────────────────────────────────
        composite = self._doc.composite(self._frame_idx)
        scaled = composite.scaled(
            cr.width(), cr.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        painter.drawImage(cr.topLeft(), scaled)

        # ── Pixel grid ────────────────────────────────────────────────────────
        if self._show_grid and z >= 3:
            pen = QPen(GRID_COLOR)
            pen.setWidth(1)
            painter.setPen(pen)
            # verticals
            for col in range(self._doc.width + 1):
                x = cr.x() + col * z
                painter.drawLine(x, cr.y(), x, cr.y() + cr.height())
            # horizontals
            for row in range(self._doc.height + 1):
                y = cr.y() + row * z
                painter.drawLine(cr.x(), y, cr.x() + cr.width(), y)

        # ── Canvas border ─────────────────────────────────────────────────────
        border_pen = QPen(QColor(80, 80, 90))
        border_pen.setWidth(1)
        painter.setPen(border_pen)
        painter.drawRect(cr.adjusted(0, 0, -1, -1))

        painter.end()

    # ── Mouse events ──────────────────────────────────────────────────────────

    def _in_canvas(self, sx: int, sy: int) -> bool:
        cr = self._canvas_rect()
        return cr.contains(sx, sy)

    def mousePressEvent(self, event):
        if self._tool is None or self._doc is None:
            return
        sx, sy = int(event.position().x()), int(event.position().y())
        if not self._in_canvas(sx, sy):
            return
        x, y = self._to_pixel(sx, sy)
        right = event.button() == Qt.MouseButton.RightButton
        self._tool.on_press(x, y, right)

    def mouseMoveEvent(self, event):
        sx, sy = int(event.position().x()), int(event.position().y())
        x, y = self._to_pixel(sx, sy)

        if self._doc and self._doc.in_bounds(x, y):
            self.coords_changed.emit(x, y)
        else:
            self.coords_changed.emit(-1, -1)

        if self._tool is None or self._doc is None:
            return
        if not (event.buttons() & (Qt.MouseButton.LeftButton |
                                    Qt.MouseButton.RightButton)):
            return
        right = bool(event.buttons() & Qt.MouseButton.RightButton)
        self._tool.on_move(x, y, right)

    def mouseReleaseEvent(self, event):
        if self._tool is None or self._doc is None:
            return
        sx, sy = int(event.position().x()), int(event.position().y())
        x, y = self._to_pixel(sx, sy)
        right = event.button() == Qt.MouseButton.RightButton
        self._tool.on_release(x, y, right)

    def wheelEvent(self, event):
        if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if event.angleDelta().y() > 0:
                self.zoom_in()
            else:
                self.zoom_out()
            event.accept()
        else:
            super().wheelEvent(event)

    def leaveEvent(self, event):
        self.coords_changed.emit(-1, -1)