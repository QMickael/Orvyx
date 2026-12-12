"""
canvas_widget.py — Zoomable pixel-art drawing canvas for SpritEd.

• Renders the composited document frame (all visible layers) scaled to zoom.
• Overlays a pixel grid.
• Routes mouse events to the active drawing tool.
• Checkerboard background for transparency.

Zoom : à l'ouverture, le sprite remplit la vue (plus grand zoom entier qui
tient) et la suit quand elle change de taille, jusqu'à ce que l'utilisateur
zoome lui-même ; « Ajuster » rétablit ce mode. Couleurs : rôles du thème.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtGui import (
    QPainter, QColor, QPen, QImage, QPixmap,
)
from PySide6.QtCore import Qt, QSize, QRect, Signal

from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import SpriteDocument, FMT, composite_qimage
from orvyx.editor.ui.tabs.sprite_editor.tools import BaseTool


# ── Constants ─────────────────────────────────────────────────────────────────

ZOOM_LEVELS = [1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64]
ZOOM_DEFAULT = 5   # index in ZOOM_LEVELS → 8×

CHECKER_SIZE = 4   # checker square size in screen pixels (before zoom has no effect here)


# ── CanvasWidget ──────────────────────────────────────────────────────────────

class CanvasWidget(QWidget):
    """
    Main drawing area.  Owned by SpriteEditorTab.

    Signals
    -------
    coords_changed(x, y)  — pixel under cursor (or -1,-1 when outside)
    """

    coords_changed = Signal(int, int)
    zoom_changed   = Signal(int)          # nouveau facteur de zoom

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
        # Le sprite remplit la vue (et la suit) tant que l'utilisateur ne zoome pas
        self._auto_fit: bool = True
        self._view_size: QSize | None = None

        # Grille configurable (tileset overlay)
        self._tile_grid_enabled: bool = False
        self._tile_w:            int  = 8
        self._tile_h:            int  = 8
        self._tile_grid_color:   QColor | None = None     # None : rôle du thème

        self._onion_skin: bool = False
        #: Zoom d'un sprite ouvert (réglage « Zoom à l'ouverture ») ; ``None`` : remplir la vue.
        self.open_zoom: int | None = None
        # Réglages de l'éditeur (couleur invalide : celle du thème)
        self._checker_size = CHECKER_SIZE
        self._checker_colors = (QColor(), QColor())
        self._grid_override = QColor()
        self.apply_theme()

    def apply_theme(self, theme=None):
        """Relit les couleurs du thème courant (``theme`` : ignoré, compatibilité)."""
        t = ThemeManager.instance()
        self._canvas_bg     = t.get_color("window.bg")
        self._canvas_border = t.get_color("pixel.border")
        light, dark = self._checker_colors
        self._checker_a     = QColor(light) if light.isValid() else t.get_color("pixel.checker.a")
        self._checker_b     = QColor(dark) if dark.isValid() else t.get_color("pixel.checker.b")
        self._grid_color    = (QColor(self._grid_override) if self._grid_override.isValid()
                               else t.get_color("pixel.grid"))
        self._theme_tile_grid = t.get_color("palette.red")
        self._theme_tile_grid.setAlpha(120)
        self._ants_light    = t.get_color("canvas.ants.light")
        self._ants_dark     = t.get_color("canvas.ants.dark")
        self._checker_tile  = self._make_checker()   # reconstruit avec nouvelles couleurs
        self.update()


    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        """Affiche ``doc`` : il remplit la vue, ou au zoom :attr:`open_zoom`."""
        self._doc = doc
        self._offset_initialized = False
        self._auto_fit = self.open_zoom not in ZOOM_LEVELS
        if not self._auto_fit:
            self._set_zoom_idx(ZOOM_LEVELS.index(self.open_zoom))
        self.update()

    def set_checker(self, size: int, light: str = "", dark: str = "") -> None:
        """Damier de transparence : taille d'une case (px écran) et couleurs
        (``""`` : celles du thème)."""
        self._checker_size = max(1, int(size))
        self._checker_colors = (QColor(light) if light else QColor(), QColor(dark) if dark else QColor())
        self.apply_theme()

    def set_grid_color(self, color: str) -> None:
        """Couleur de la grille des pixels (``""`` : celle du thème)."""
        self._grid_override = QColor(color) if color else QColor()
        self.apply_theme()

    def set_frame(self, idx: int):
        """Image de l'animation affichée et dessinée."""
        self._frame_idx = idx
        self.update()

    def set_tool(self, tool: BaseTool):
        """Outil qui reçoit les clics (voir ``tools.py``)."""
        self._tool = tool

    def set_show_grid(self, show: bool):
        """Affiche ou masque la grille des pixels."""
        self._show_grid = show
        self.update()

    def set_tile_grid(self, enabled: bool, tile_w: int, tile_h: int,
                      color: QColor | None = None):
        """Grille de tuiles (planche de sprites) : taille d'une tuile en pixels.

        Args:
            enabled: affichée ou non.
            tile_w: largeur d'une tuile en pixels (1 minimum).
            tile_h: hauteur d'une tuile en pixels (1 minimum).
            color: couleur des traits (``None`` : celle du thème).
        """
        self._tile_grid_enabled = enabled
        self._tile_w = max(1, tile_w)
        self._tile_h = max(1, tile_h)
        if color is not None:
            self._tile_grid_color = color
        self.update()

    @property
    def zoom(self) -> int:
        """Facteur de zoom entier (pixels d'écran par pixel du sprite)."""
        return ZOOM_LEVELS[self._zoom_idx]

    @property
    def auto_fit(self) -> bool:
        """Vrai tant que le sprite suit la taille de la vue (pas de zoom manuel)."""
        return self._auto_fit

    def zoom_in(self):
        """Zoom avant, centré sur le milieu de la vue."""
        self._zoom_at(+1, self.width() // 2, self.height() // 2)

    def zoom_out(self):
        """Zoom arrière, centré sur le milieu de la vue."""
        self._zoom_at(-1, self.width() // 2, self.height() // 2)

    def zoom_actual_size(self):
        """Taille réelle (1 pixel du sprite = 1 pixel de l'écran)."""
        self._set_zoom_idx(0)
        self._auto_fit = False
        self._center_canvas()
        self.update()

    def zoom_reset(self):
        """Compatibilité : zoom par défaut (×8), centré."""
        self._set_zoom_idx(ZOOM_DEFAULT)
        self._auto_fit = False
        self._center_canvas()
        self.update()

    def zoom_fit(self):
        """Plus grand zoom qui tient dans la vue ; le sprite la suit ensuite."""
        self._auto_fit = True
        self._fit()
        self.update()

    def _fit(self):
        if self._doc is None or self.width() <= 0 or self.height() <= 0:
            return
        margin = 16                                   # un peu d'air autour du sprite
        max_zx = (self.width()  - margin) // self._doc.width
        max_zy = (self.height() - margin) // self._doc.height
        target = min(max_zx, max_zy)
        idx = 0
        for i, z in enumerate(ZOOM_LEVELS):
            if z <= target:
                idx = i
        self._set_zoom_idx(idx)
        self._center_canvas()

    def _set_zoom_idx(self, idx: int):
        if idx != self._zoom_idx:
            self._zoom_idx = idx
            self.zoom_changed.emit(self.zoom)

    def repaint_canvas(self):
        """Redessine la vue (après une modification des pixels)."""
        self.update()

    def set_onion_skin(self, enabled: bool):
        """Pelure d'oignon : images voisines affichées en transparence."""
        self._onion_skin = enabled
        self.update()

    # ── Size hint ─────────────────────────────────────────────────────────────

    def sizeHint(self) -> QSize:
        """Qt : taille du sprite au zoom courant, plus une marge."""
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

    def resizeEvent(self, event):
        """Mode « remplir » : réajuste ; sinon garde le même point au centre."""
        super().resizeEvent(event)
        size, old = event.size(), self._view_size
        self._view_size = size
        if self._doc is None:
            return
        if self._auto_fit:
            self._fit()
            return
        if old is None:
            self._center_canvas()
            return
        self._ox += (size.width()  - old.width())  // 2
        self._oy += (size.height() - old.height()) // 2

    def _to_pixel(self, sx: int, sy: int) -> tuple[int, int]:
        z  = self.zoom
        rx = (sx - self._ox) // z
        ry = (sy - self._oy) // z
        return rx, ry

    # ── Checker tile ──────────────────────────────────────────────────────────

    def _make_checker(self) -> QPixmap:
        size = getattr(self, "_checker_size", CHECKER_SIZE)
        cs = size * 2
        img = QImage(cs, cs, FMT)
        for y in range(cs):
            for x in range(cs):
                even = ((x // size) + (y // size)) % 2 == 0
                img.setPixel(x, y,
                             self._checker_a.rgba() if even else self._checker_b.rgba())
        return QPixmap.fromImage(img)

    # ── Paint ─────────────────────────────────────────────────────────────────

    def paintEvent(self, _event):
        """Qt : damier, pelure d'oignon, calques, grilles, aperçu de l'outil, sélection."""
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Dark background
        painter.fillRect(self.rect(), self._canvas_bg)       
        if self._doc is None:
            painter.end()
            return

        if not self._offset_initialized:
            if self._auto_fit:
                self._fit()
            else:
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

        # Ce qui suit (grille de tuiles, aperçus, sélection) reste dans le
        # sprite : un cercle ou une sélection qui déborde est coupé au bord.
        painter.setClipRect(cr)

        # ── Grille tileset (configurable) ─────────────────────────────────────
        if self._tile_grid_enabled and z >= 1:
            pen = QPen(self._tile_grid_color or self._theme_tile_grid)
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
                    if not self._doc.in_bounds(px, py):
                        continue                   # point hors du sprite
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
                pen = QPen(self._ants_light)
                pen.setStyle(Qt.PenStyle.DashLine)
                pen.setWidth(1)
                painter.setPen(pen)
                painter.drawRect(sx, sy, sw, sh)
                pen2 = QPen(self._ants_dark)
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
        """Qt : transmet le clic à l'outil (pixel visé ; clic droit : couleur secondaire)."""
        if self._tool is None or self._doc is None:
            return
        sx, sy = int(event.position().x()), int(event.position().y())
        if not self._in_canvas(sx, sy):
            return
        x, y = self._to_pixel(sx, sy)
        right = event.button() == Qt.MouseButton.RightButton
        self._tool.on_press(x, y, right)

    def mouseMoveEvent(self, event):
        """Qt : coordonnées sous le curseur ; tracé en cours transmis à l'outil."""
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
        """Qt : fin du tracé, transmise à l'outil."""
        if self._tool is None or self._doc is None:
            return
        sx, sy = int(event.position().x()), int(event.position().y())
        x, y = self._to_pixel(sx, sy)
        right = event.button() == Qt.MouseButton.RightButton
        self._tool.on_release(x, y, right)

    def leaveEvent(self, event):
        """Qt : plus de pixel sous le curseur."""
        self.coords_changed.emit(-1, -1)

    def wheelEvent(self, event):
        """Qt : zoom autour du pixel sous le curseur."""
        mx = int(event.position().x())
        my = int(event.position().y())
        self._zoom_at(event.angleDelta().y(), mx, my)
        event.accept()


    def _zoom_at(self, delta: int, mx: int, my: int):
        """Zoom en gardant le pixel sous (mx, my) fixe à l'écran."""
        old_idx  = self._zoom_idx
        old_zoom = self.zoom
        self._auto_fit = False                 # l'utilisateur choisit son zoom

        if delta > 0:
            if self._zoom_idx < len(ZOOM_LEVELS) - 1:
                self._set_zoom_idx(self._zoom_idx + 1)
        else:
            if self._zoom_idx > 0:
                self._set_zoom_idx(self._zoom_idx - 1)

        if self._zoom_idx == old_idx:
            return  # déjà au min/max

        new_zoom = self.zoom
        # Le pixel sous la souris doit rester à la même position écran :
        #   px = (mx - old_ox) / old_zoom
        #   new_ox = mx - px * new_zoom
        self._ox = int(mx - (mx - self._ox) * new_zoom / old_zoom)
        self._oy = int(my - (my - self._oy) * new_zoom / old_zoom)
        self.update()