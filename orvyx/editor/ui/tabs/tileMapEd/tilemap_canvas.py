"""
tilemap_canvas.py
═════════════════
Canvas interactif de TileMapEd.

• Rendu multi-couches (TileLayer, ObjectLayer, ImageLayer)
• Zoom centré sur curseur (molette)
• Pan (clic milieu ou Space+drag)
• Outils : Pencil, Eraser, Flood-fill, Select-rect, Eyedropper, Stamp
• Grille pixel configurable
• Hover-highlight de la tuile courante
• Signal tile_hovered(x, y), tile_painted(layer_idx, x, y, gid)
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QWidget, QApplication
from PySide6.QtGui import (
    QPainter, QColor, QFont, QPen, QBrush, QPixmap,
    QMouseEvent, QWheelEvent, QKeyEvent, QCursor,
)
from PySide6.QtCore import (
    Qt, QRect, QPoint, QPointF, QRectF, Signal, QSize,
)

if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.tileMapEd.tilemap_document import TilemapDocument, TileLayer, TilesetRef

# ── constantes ────────────────────────────────────────────────────────────────
TOOL_PENCIL    = "pencil"
TOOL_ERASER    = "eraser"
TOOL_FILL      = "fill"
TOOL_SELECT    = "select"
TOOL_EYEDROP   = "eyedrop"
TOOL_STAMP     = "stamp"

ZOOM_MIN = 0.10
ZOOM_MAX = 16.0
ZOOM_STEP = 0.15          # facteur multiplicatif par cran de molette


# ══════════════════════════════════════════════════════════════════════════════
#  CACHE DE PIXMAPS
# ══════════════════════════════════════════════════════════════════════════════

class PixmapCache:
    """Charge et découpe les images de tileset à la demande."""

    def __init__(self):
        self._sheets: dict[str, QPixmap] = {}   # chemin → QPixmap complet
        self._tiles:  dict[tuple, QPixmap] = {} # (chemin, x, y, w, h) → QPixmap tuile

    def get_sheet(self, path: str) -> QPixmap | None:
        if path not in self._sheets:
            pm = QPixmap(path)
            if pm.isNull():
                return None
            self._sheets[path] = pm
        return self._sheets[path]

    def get_tile(self, path: str, sx: int, sy: int,
                 sw: int, sh: int) -> QPixmap | None:
        key = (path, sx, sy, sw, sh)
        if key not in self._tiles:
            sheet = self.get_sheet(path)
            if sheet is None:
                return None
            self._tiles[key] = sheet.copy(sx, sy, sw, sh)
        return self._tiles[key]

    def invalidate(self, path: str | None = None) -> None:
        if path is None:
            self._sheets.clear()
            self._tiles.clear()
        else:
            self._sheets.pop(path, None)
            self._tiles = {k: v for k, v in self._tiles.items() if k[0] != path}


# ══════════════════════════════════════════════════════════════════════════════
#  CANVAS
# ══════════════════════════════════════════════════════════════════════════════

class TilemapCanvas(QWidget):
    # Signaux
    tile_hovered  = Signal(int, int)          # (tx, ty) tuile sous curseur
    tile_painted  = Signal(int, int, int, int)# (layer_idx, tx, ty, gid)
    selection_changed = Signal(QRect)          # sélection rectangle (tuiles)
    tile_picked   = Signal(int)                # GID récupéré par eyedropper
    undo_redo_changed = Signal()               # après undo/redo

    def __init__(self, i18n, parent=None):
        super().__init__(parent)
        self.i18n = i18n
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self._doc:         "TilemapDocument | None" = None
        self._layer_idx:   int   = 0       # couche active
        self._current_gid: int   = 1       # GID à peindre
        self._tool:        str   = TOOL_PENCIL
        self._stamp:       list[list[int]] = [[1]]  # grille stamp

        # Vue
        self._zoom:   float = 1.0
        self._ox:     float = 0.0   # offset pan (pixels canvas)
        self._oy:     float = 0.0

        # État souris
        self._mouse_tx:    int  = -1
        self._mouse_ty:    int  = -1
        self._painting:    bool = False
        self._panning:     bool = False
        self._pan_last:    QPoint = QPoint()
        self._space_held:  bool = False

        # Sélection rect
        self._sel_start:   tuple[int,int] | None = None
        self._sel_rect:    QRect | None          = None
        self._selecting:   bool = False

        # Tampon de peinture (pour ne pas répéter la même tuile en dragging)
        self._painted_cells: set[tuple[int,int]] = set()

        self._cache = PixmapCache()
        self._show_grid = True
        self._bg_color  = QColor("#16161b")
        self._checker_a      = QColor(40, 40, 46)
        self._checker_b      = QColor(30, 30, 36)
        self._border_color   = QColor("#50505a")
        self._hover_border   = QColor(255, 255, 255, 120)
        self._hover_fill     = QColor(255, 255, 255, 18)
        self._missing_tile   = QColor("#ff00ff")
        self._no_doc_fg      = QColor("#555565")
        self._accent_color   = QColor("#61afef")

    # ── document / layer ──────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        self._doc = doc
        self._layer_idx = 0
        self._zoom = 1.0
        self._center_map()
        self.update()

    def set_active_layer(self, idx: int) -> None:
        self._layer_idx = idx
        self.update()

    def set_tool(self, tool: str) -> None:
        self._tool = tool
        cursors = {
            TOOL_PENCIL:  Qt.CursorShape.CrossCursor,
            TOOL_ERASER:  Qt.CursorShape.CrossCursor,
            TOOL_FILL:    Qt.CursorShape.CrossCursor,
            TOOL_SELECT:  Qt.CursorShape.CrossCursor,
            TOOL_EYEDROP: Qt.CursorShape.CrossCursor,
            TOOL_STAMP:   Qt.CursorShape.CrossCursor,
        }
        self.setCursor(cursors.get(tool, Qt.CursorShape.CrossCursor))
        self.update()

    def set_gid(self, gid: int) -> None:
        self._current_gid = gid
        if self._tool == TOOL_STAMP:
            self._stamp = [[gid]]
        self.update()

    def set_stamp(self, stamp: list[list[int]]) -> None:
        self._stamp = stamp
        self.update()

    def set_show_grid(self, v: bool) -> None:
        self._show_grid = v
        self.update()

    # ── centrage initial ──────────────────────────────────────────────────

    def _center_map(self) -> None:
        if self._doc is None:
            return
        map_w = self._doc.pixel_width  * self._zoom
        map_h = self._doc.pixel_height * self._zoom
        self._ox = (self.width()  - map_w) / 2
        self._oy = (self.height() - map_h) / 2

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._doc is not None:
            self._center_map()

    # ── coordonnées ───────────────────────────────────────────────────────

    def _widget_to_tile(self, wx: float, wy: float) -> tuple[int, int]:
        if self._doc is None:
            return -1, -1
        tx = int((wx - self._ox) / (self._doc.tile_width  * self._zoom))
        ty = int((wy - self._oy) / (self._doc.tile_height * self._zoom))
        return tx, ty

    def _tile_to_widget(self, tx: int, ty: int) -> QPointF:
        if self._doc is None:
            return QPointF()
        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        return QPointF(self._ox + tx * tw, self._oy + ty * th)

    def _tile_rect_widget(self, tx: int, ty: int) -> QRectF:
        if self._doc is None:
            return QRectF()
        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        return QRectF(self._ox + tx * tw, self._oy + ty * th, tw, th)

    # ── thème ────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str) -> None:
        from orvyx.editor.ui.theme import get_editor_theme
        et = get_editor_theme(theme_name)
        app_t = et["app"]
        editor_t = et["editor"]

        self._bg_color     = QColor(editor_t.get("bg", "#16161b"))
        self._border_color = QColor(app_t["border"])
        self._no_doc_fg    = QColor(app_t["fg_dim"])
        self._accent_color = QColor(app_t["accent"])

        is_dark = theme_name == "dark"
        if is_dark:
            self._checker_a = QColor(40, 40, 46)
            self._checker_b = QColor(30, 30, 36)
            self._hover_border = QColor(255, 255, 255, 120)
            self._hover_fill   = QColor(255, 255, 255, 18)
        else:
            self._checker_a = QColor(225, 225, 230)
            self._checker_b = QColor(205, 205, 212)
            self._hover_border = QColor(0, 0, 0, 100)
            self._hover_fill   = QColor(0, 0, 0, 15)

        self.update()

    # ══════════════════════════════════════════════════════════════════════
    #  RENDU
    # ══════════════════════════════════════════════════════════════════════

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Fond
        painter.fillRect(self.rect(), self._bg_color)

        if self._doc is None:
            self._draw_no_doc(painter)
            return

        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        map_rect = QRectF(self._ox, self._oy,
                          self._doc.width  * tw,
                          self._doc.height * th)

        # Damier de fond (tuiles vides)
        self._draw_checker(painter, map_rect, tw, th)

        # Couches
        for i, layer in enumerate(self._doc.layers):
            if not layer.visible:
                continue
            painter.setOpacity(layer.opacity)
            if hasattr(layer, "data"):           # TileLayer
                self._draw_tile_layer(painter, layer, tw, th)
            elif hasattr(layer, "objects"):      # ObjectLayer
                self._draw_object_layer(painter, layer, tw, th)
            elif hasattr(layer, "image"):        # ImageLayer
                self._draw_image_layer(painter, layer)

        painter.setOpacity(1.0)

        # Grille
        if self._show_grid:
            self._draw_grid(painter, map_rect, tw, th)

        # Bordure de la carte
        pen = QPen(self._border_color, 1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(map_rect.adjusted(-1, -1, 1, 1))

        # Highlight tuile courante
        self._draw_hover(painter, tw, th)

        # Sélection
        if self._sel_rect:
            self._draw_selection(painter, tw, th)

        # Aperçu stamp
        if self._tool == TOOL_STAMP and self._mouse_tx >= 0:
            self._draw_stamp_preview(painter, tw, th)

    def _draw_no_doc(self, painter: QPainter) -> None:
        painter.setPen(self._no_doc_fg)
        font = QFont()
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            self.i18n.t("tilemapEd.canvas.noMap"),
        )


    def _draw_checker(self, painter: QPainter, map_rect: QRectF,
                        tw: float, th: float) -> None:
            """Damier sous les tuiles vides, suit le thème."""
            cw = max(4.0, tw / 2)
            ch = max(4.0, th / 2)
            cols = int(map_rect.width()  / cw) + 2
            rows = int(map_rect.height() / ch) + 2
            for row in range(rows):
                for col in range(cols):
                    x = map_rect.x() + col * cw
                    y = map_rect.y() + row * ch
                    painter.fillRect(QRectF(x, y, cw, ch),
                                    self._checker_a if (row + col) % 2 == 0 else self._checker_b)

    def _draw_tile_layer(self, painter: QPainter, layer, tw: float, th: float) -> None:
        if not self._doc:
            return
        clip = painter.clipBoundingRect() if not painter.clipBoundingRect().isEmpty() \
               else QRectF(self.rect())

        for ty in range(layer.height):
            for tx in range(layer.width):
                gid = layer.get(tx, ty)
                if gid == 0:
                    continue
                ts = self._doc.tileset_for_gid(gid)
                if ts is None:
                    continue
                local = ts.gid_to_local(gid)
                sx, sy, sw, sh = ts.tile_rect(local)

                # Résoudre le chemin absolu
                img_path = ts.image
                if self._doc.path and not img_path.startswith("/"):
                    img_path = str(self._doc.path.parent / img_path)

                pm = self._cache.get_tile(img_path, sx, sy, sw, sh)
                if pm is None:
                    painter.fillRect(self._tile_rect_widget(tx, ty), self._missing_tile)
                    continue
                dest = self._tile_rect_widget(tx, ty)
                if not dest.intersects(QRectF(self.rect())):
                    continue
                painter.drawPixmap(dest.toRect(),
                                   pm.scaled(dest.toRect().size(),
                                             Qt.AspectRatioMode.IgnoreAspectRatio,
                                             Qt.TransformationMode.FastTransformation))

    def _draw_object_layer(self, painter: QPainter, layer, tw: float, th: float) -> None:
        pen = QPen(QColor(layer.color), max(1, self._zoom))
        painter.setPen(pen)
        painter.setBrush(QColor(layer.color + "44"))
        for obj in layer.objects:
            if not obj.visible:
                continue
            x = self._ox + obj.x * self._zoom
            y = self._oy + obj.y * self._zoom
            w = obj.width  * self._zoom
            h = obj.height * self._zoom
            if obj.type == "point":
                r = max(3.0, self._zoom * 2)
                painter.drawEllipse(QRectF(x - r, y - r, r*2, r*2))
            elif obj.polygon:
                pts = [QPointF(x + p["x"] * self._zoom,
                               y + p["y"] * self._zoom) for p in obj.polygon]
                painter.drawPolygon(*pts)
            else:
                painter.drawRect(QRectF(x, y, w, h))
            # Nom
            if obj.name:
                painter.setPen(QColor(layer.color))
                painter.drawText(QPointF(x + 2, y - 2), obj.name)
                painter.setPen(pen)

    def _draw_image_layer(self, painter: QPainter, layer) -> None:
        if not layer.image:
            return
        img_path = layer.image
        if self._doc and self._doc.path and not img_path.startswith("/"):
            img_path = str(self._doc.path.parent / img_path)
        pm = self._cache.get_sheet(img_path)
        if pm is None:
            return
        x = self._ox + layer.offset_x * self._zoom
        y = self._oy + layer.offset_y * self._zoom
        w = pm.width()  * self._zoom
        h = pm.height() * self._zoom
        painter.drawPixmap(QRectF(x, y, w, h).toRect(), pm)

    def _draw_grid(self, painter: QPainter, map_rect: QRectF,
                   tw: float, th: float) -> None:
        alpha = max(8, min(60, int(self._zoom * 12)))
        pen = QPen(QColor(255, 255, 255, alpha))
        pen.setWidth(0)
        painter.setPen(pen)

        x0 = map_rect.left()
        y0 = map_rect.top()
        x1 = map_rect.right()
        y1 = map_rect.bottom()

        if self._doc:
            for col in range(self._doc.width + 1):
                x = x0 + col * tw
                painter.drawLine(QPointF(x, y0), QPointF(x, y1))
            for row in range(self._doc.height + 1):
                y = y0 + row * th
                painter.drawLine(QPointF(x0, y), QPointF(x1, y))

    def _draw_hover(self, painter: QPainter, tw: float, th: float) -> None:
        tx, ty = self._mouse_tx, self._mouse_ty
        if tx < 0 or self._doc is None:
            return
        if not (0 <= tx < self._doc.width and 0 <= ty < self._doc.height):
            return
        rect = self._tile_rect_widget(tx, ty)
        painter.setPen(QPen(self._hover_border, max(1, self._zoom * 0.5)))
        painter.setBrush(self._hover_fill)
        painter.drawRect(rect)

    def _draw_selection(self, painter: QPainter, tw: float, th: float) -> None:
        if not self._sel_rect:
            return
        r = self._sel_rect
        x = self._ox + r.x() * tw
        y = self._oy + r.y() * th
        w = r.width()  * tw
        h = r.height() * th
        pen = QPen(self._accent_color, 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        fill = QColor(self._accent_color)
        fill.setAlpha(25)
        painter.setBrush(fill)
        painter.drawRect(QRectF(x, y, w, h))

    def _draw_stamp_preview(self, painter: QPainter, tw: float, th: float) -> None:
        if not self._doc:
            return
        painter.setOpacity(0.55)
        for row, row_data in enumerate(self._stamp):
            for col, gid in enumerate(row_data):
                if gid == 0:
                    continue
                dtx = self._mouse_tx + col
                dty = self._mouse_ty + row
                if not (0 <= dtx < self._doc.width and 0 <= dty < self._doc.height):
                    continue
                ts = self._doc.tileset_for_gid(gid)
                if ts is None:
                    continue
                local = ts.gid_to_local(gid)
                sx, sy, sw, sh = ts.tile_rect(local)
                img_path = ts.image
                if self._doc.path and not img_path.startswith("/"):
                    img_path = str(self._doc.path.parent / img_path)
                pm = self._cache.get_tile(img_path, sx, sy, sw, sh)
                if pm:
                    dest = self._tile_rect_widget(dtx, dty).toRect()
                    painter.drawPixmap(dest, pm.scaled(
                        dest.size(),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation))
        painter.setOpacity(1.0)

    # ══════════════════════════════════════════════════════════════════════
    #  SOURIS
    # ══════════════════════════════════════════════════════════════════════

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()

        # Pan : clic milieu OU Space+clic gauche
        if (event.button() == Qt.MouseButton.MiddleButton or
                (self._space_held and event.button() == Qt.MouseButton.LeftButton)):
            self._panning  = True
            self._pan_last = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton:
            tx, ty = self._widget_to_tile(pos.x(), pos.y())
            self._painted_cells.clear()
            self._painting = True
            self._apply_tool(tx, ty)

        elif event.button() == Qt.MouseButton.RightButton:
            # Clic droit → eyedropper rapide
            tx, ty = self._widget_to_tile(pos.x(), pos.y())
            self._eyedrop(tx, ty)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position()

        if self._panning:
            delta = event.pos() - self._pan_last
            self._ox += delta.x()
            self._oy += delta.y()
            self._pan_last = event.pos()
            self.update()
            return

        tx, ty = self._widget_to_tile(pos.x(), pos.y())
        if tx != self._mouse_tx or ty != self._mouse_ty:
            self._mouse_tx = tx
            self._mouse_ty = ty
            if 0 <= tx < (self._doc.width  if self._doc else 0) and \
               0 <= ty < (self._doc.height if self._doc else 0):
                self.tile_hovered.emit(tx, ty)
            self.update()

        if self._painting and event.buttons() & Qt.MouseButton.LeftButton:
            self._apply_tool(tx, ty)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            if self._panning:
                self._panning = False
                self.setCursor(Qt.CursorShape.CrossCursor)
                return

        if event.button() == Qt.MouseButton.LeftButton:
            self._painting = False
            self._painted_cells.clear()

            # Finaliser sélection
            if self._tool == TOOL_SELECT and self._selecting:
                self._selecting = False
                if self._sel_rect:
                    self.selection_changed.emit(self._sel_rect)

    # ── application d'outil ───────────────────────────────────────────────

    def _apply_tool(self, tx: int, ty: int) -> None:
        if self._doc is None:
            return
        if not (0 <= tx < self._doc.width and 0 <= ty < self._doc.height):
            return

        if self._tool == TOOL_PENCIL:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.paint_tile(self._layer_idx, tx, ty, self._current_gid)
                self.tile_painted.emit(self._layer_idx, tx, ty, self._current_gid)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_ERASER:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.erase_tile(self._layer_idx, tx, ty)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_FILL:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.flood_fill(self._layer_idx, tx, ty, self._current_gid)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_SELECT:
            if not self._selecting:
                self._selecting  = True
                self._sel_start  = (tx, ty)
                self._sel_rect   = QRect(tx, ty, 1, 1)
            else:
                sx, sy = self._sel_start
                x1, y1 = min(sx, tx), min(sy, ty)
                x2, y2 = max(sx, tx), max(sy, ty)
                self._sel_rect = QRect(x1, y1, x2 - x1 + 1, y2 - y1 + 1)
            self.update()

        elif self._tool == TOOL_EYEDROP:
            self._eyedrop(tx, ty)

        elif self._tool == TOOL_STAMP:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.paint_stamp(self._layer_idx, tx, ty, self._stamp)
                self.undo_redo_changed.emit()
                self.update()

    def _eyedrop(self, tx: int, ty: int) -> None:
        if self._doc is None:
            return
        layer = self._doc.layer_at(self._layer_idx)
        if not hasattr(layer, "data"):
            return
        gid = layer.get(tx, ty)
        if gid != 0:
            self._current_gid = gid
            self.tile_picked.emit(gid)

    # ══════════════════════════════════════════════════════════════════════
    #  ZOOM / PAN
    # ══════════════════════════════════════════════════════════════════════

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._doc is None:
            return
        delta  = event.angleDelta().y()
        factor = (1 + ZOOM_STEP) if delta > 0 else (1 - ZOOM_STEP)
        new_zoom = max(ZOOM_MIN, min(ZOOM_MAX, self._zoom * factor))
        if new_zoom == self._zoom:
            return

        # Centrer le zoom sur la position de la souris
        mx = event.position().x()
        my = event.position().y()
        ratio = new_zoom / self._zoom
        self._ox = mx - ratio * (mx - self._ox)
        self._oy = my - ratio * (my - self._oy)
        self._zoom = new_zoom
        self.update()

    def zoom_in(self)  -> None: self._wheel_step(+1)
    def zoom_out(self) -> None: self._wheel_step(-1)
    def zoom_fit(self) -> None:
        if not self._doc:
            return
        zx = self.width()  / self._doc.pixel_width
        zy = self.height() / self._doc.pixel_height
        self._zoom = max(ZOOM_MIN, min(ZOOM_MAX, min(zx, zy) * 0.9))
        self._center_map()
        self.update()

    def _wheel_step(self, sign: int) -> None:
        cx, cy = self.width() / 2, self.height() / 2
        factor = (1 + ZOOM_STEP) if sign > 0 else (1 - ZOOM_STEP)
        new_zoom = max(ZOOM_MIN, min(ZOOM_MAX, self._zoom * factor))
        ratio = new_zoom / self._zoom
        self._ox = cx - ratio * (cx - self._ox)
        self._oy = cy - ratio * (cy - self._oy)
        self._zoom = new_zoom
        self.update()

    # ── clavier ───────────────────────────────────────────────────────────

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif event.key() == Qt.Key.Key_Z and \
                event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._doc:
                self._doc.undo()
                self.undo_redo_changed.emit()
                self.update()
        elif event.key() == Qt.Key.Key_Y and \
                event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            if self._doc:
                self._doc.redo()
                self.undo_redo_changed.emit()
                self.update()
        elif event.key() == Qt.Key.Key_Escape:
            self._sel_rect   = None
            self._sel_start  = None
            self._selecting  = False
            self.update()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Space:
            self._space_held = False
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            super().keyReleaseEvent(event)

    # ── API publique ──────────────────────────────────────────────────────

    def invalidate_cache(self) -> None:
        self._cache.invalidate()
        self.update()

    def clear_selection(self) -> None:
        self._sel_rect  = None
        self._sel_start = None
        self.update()

    @property
    def selection(self) -> QRect | None:
        return self._sel_rect

    @property
    def zoom(self) -> float:
        return self._zoom