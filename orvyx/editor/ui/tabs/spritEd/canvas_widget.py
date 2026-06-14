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

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, blank_image, FMT, composite_qimage
from orvyx.editor.ui.tabs.spritEd.tools import BaseTool, DrawContext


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
        self._offset_initialized: bool = False

        # Couleurs par défaut (dark)
        self._canvas_bg     = QColor(22, 22, 27)
        self._canvas_border = QColor(80, 80, 90)
        self._checker_a     = QColor(40, 40, 46)
        self._checker_b     = QColor(30, 30, 36)
        self._grid_color    = QColor(255, 255, 255, 22)

        # Build checker tile once
        self._checker_tile = self._make_checker()

        # Grille configurable (tileset overlay)
        self._tile_grid_enabled: bool = False
        self._tile_w:            int  = 8
        self._tile_h:            int  = 8
        self._tile_grid_color:   QColor = QColor(255, 80, 80, 120)

        self._onion_skin: bool = False


    def apply_theme(self, t: dict):
            self._canvas_bg     = QColor(t["canvas_bg"])
            self._canvas_border = QColor(t["canvas_border"])
            r, g, b             = t["checker_a"]
            self._checker_a     = QColor(r, g, b)
            r, g, b             = t["checker_b"]
            self._checker_b     = QColor(r, g, b)
            self._grid_color    = QColor(*t["grid_color"])
            self._checker_tile  = self._make_checker()   # reconstruit avec nouvelles couleurs
            self.update()


    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self._offset_initialized = False
        self.update()

    def set_frame(self, idx: int):
        self._frame_idx = idx
        self.update()

    def set_tool(self, tool: BaseTool):
        self._tool = tool

    def set_show_grid(self, show: bool):
        self._show_grid = show
        self.update()

    def set_tile_grid(self, enabled: bool, tile_w: int, tile_h: int,
                      color: QColor | None = None):
        self._tile_grid_enabled = enabled
        self._tile_w = max(1, tile_w)
        self._tile_h = max(1, tile_h)
        if color is not None:
            self._tile_grid_color = color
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
        self._center_canvas()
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
        self._center_canvas()
        self.update()

    def repaint_canvas(self):
        self.update()

    def set_onion_skin(self, enabled: bool):
        self._onion_skin = enabled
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
        return QRect(self._ox, self._oy, cw, ch)

    def _center_canvas(self):
        if self._doc is None:
            return
        z = self.zoom
        cw, ch = self._doc.width * z, self._doc.height * z
        self._ox = max(0, (self.width()  - cw) // 2)
        self._oy = max(0, (self.height() - ch) // 2)
        self._offset_initialized = True

    def _to_pixel(self, sx: int, sy: int) -> tuple[int, int]:
        z  = self.zoom
        rx = (sx - self._ox) // z
        ry = (sy - self._oy) // z
        return rx, ry

    # ── Checker tile ──────────────────────────────────────────────────────────

    def _make_checker(self) -> QPixmap:
        cs = CHECKER_SIZE * 2
        img = QImage(cs, cs, FMT)
        for y in range(cs):
            for x in range(cs):
                even = ((x // CHECKER_SIZE) + (y // CHECKER_SIZE)) % 2 == 0
                img.setPixel(x, y,
                             self._checker_a.rgba() if even else self._checker_b.rgba())
        return QPixmap.fromImage(img)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Dark background
        painter.fillRect(self.rect(), self._canvas_bg)       
        if self._doc is None:
            painter.end()
            return

        if not self._offset_initialized:
            self._center_canvas()

        cr = self._canvas_rect()
        z  = self.zoom

        # ── Checkerboard (transparency indicator) ─────────────────────────────
        painter.save()
        painter.setClipRect(cr)
        painter.drawTiledPixmap(cr, self._checker_tile)
        painter.restore()

        # ── Onion skin (frame précédente) ────────────────────────────────────────
        if self._onion_skin and self._frame_idx > 0:
            prev = composite_qimage(self._doc, self._frame_idx - 1)
            scaled_prev = prev.scaled(
                cr.width(), cr.height(),
                Qt.AspectRatioMode.IgnoreAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            painter.setOpacity(0.3)
            painter.drawImage(cr.topLeft(), scaled_prev)
            painter.setOpacity(1.0)

        # ── Sprite composite ──────────────────────────────────────────────────
        composite = composite_qimage(self._doc, self._frame_idx)
        scaled = composite.scaled(
            cr.width(), cr.height(),
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        painter.drawImage(cr.topLeft(), scaled)

        # ── Pixel grid ────────────────────────────────────────────────────────
        if self._show_grid and z >= 3:
            pen = QPen(self._grid_color)  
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
        border_pen = QPen(self._canvas_border)  
        border_pen.setWidth(1)
        painter.setPen(border_pen)
        painter.drawRect(cr.adjusted(0, 0, -1, -1))

        # ── Grille tileset (configurable) ─────────────────────────────────────
        if self._tile_grid_enabled and z >= 1:
            pen = QPen(self._tile_grid_color)
            pen.setWidth(1)
            painter.setPen(pen)
            # verticals — tous les tile_w pixels doc
            col = self._tile_w
            while col < self._doc.width:
                x = cr.x() + col * z
                painter.drawLine(x, cr.y(), x, cr.y() + cr.height())
                col += self._tile_w
            # horizontals — tous les tile_h pixels doc
            row = self._tile_h
            while row < self._doc.height:
                y = cr.y() + row * z
                painter.drawLine(cr.x(), y, cr.x() + cr.width(), y)
                row += self._tile_h

        # ── Preview outil (cercle, ligne…) ──────────────────────────────────
        if self._tool is not None and hasattr(self._tool, "preview_pts"):
            pts = self._tool.preview_pts
            if pts:
                col = self._tool.ctx.fg_color
                pen = QPen(QColor(col.red(), col.green(), col.blue(), 180))
                pen.setWidth(1)
                painter.setPen(pen)
                for px, py in pts:
                    sx = self._ox + px * z
                    sy = self._oy + py * z
                    painter.drawRect(sx, sy, z - 1, z - 1)

        # ── Sélection rectangulaire ──────────────────────────────────────────
        from .tools import SelectTool
        if isinstance(self._tool, SelectTool):
            sel = self._tool.sel_rect
            # Clipboard flottant (pixels soulevés en déplacement)
            if sel and self._tool._clipboard is not None:
                clip = self._tool._clipboard.scaled(
                    sel.width() * z, sel.height() * z,
                    Qt.AspectRatioMode.IgnoreAspectRatio,
                    Qt.TransformationMode.FastTransformation,
                )
                painter.drawImage(
                    self._ox + sel.x() * z,
                    self._oy + sel.y() * z,
                    clip,
                )
            # Marching ants (pointillés animés)
            if sel:
                sx = self._ox + sel.x() * z
                sy = self._oy + sel.y() * z
                sw = sel.width()  * z
                sh = sel.height() * z
                pen = QPen(QColor(255, 255, 255, 200))
                pen.setStyle(Qt.PenStyle.DashLine)
                pen.setWidth(1)
                painter.setPen(pen)
                painter.drawRect(sx, sy, sw, sh)
                pen2 = QPen(QColor(0, 0, 0, 180))
                pen2.setStyle(Qt.PenStyle.DotLine)
                pen2.setWidth(1)
                painter.setPen(pen2)
                painter.drawRect(sx, sy, sw, sh)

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

    def leaveEvent(self, event):
        self.coords_changed.emit(-1, -1)

    def wheelEvent(self, event):
        mx = int(event.position().x())
        my = int(event.position().y())
        self._zoom_at(event.angleDelta().y(), mx, my)
        event.accept()


    def _zoom_at(self, delta: int, mx: int, my: int):
        """Zoom en gardant le pixel sous (mx, my) fixe à l'écran."""
        old_idx  = self._zoom_idx
        old_zoom = self.zoom

        if delta > 0:
            if self._zoom_idx < len(ZOOM_LEVELS) - 1:
                self._zoom_idx += 1
        else:
            if self._zoom_idx > 0:
                self._zoom_idx -= 1

        if self._zoom_idx == old_idx:
            return  # déjà au min/max

        new_zoom = self.zoom
        # Le pixel sous la souris doit rester à la même position écran :
        #   px = (mx - old_ox) / old_zoom
        #   new_ox = mx - px * new_zoom
        self._ox = int(mx - (mx - self._ox) * new_zoom / old_zoom)
        self._oy = int(my - (my - self._oy) * new_zoom / old_zoom)
        self.update()