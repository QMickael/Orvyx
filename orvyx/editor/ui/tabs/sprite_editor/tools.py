"""
tools.py — Drawing tools for SpritEd.

Each tool receives the document + context and mutates pixels directly.
Tools signal back via callbacks so the canvas stays decoupled.
"""
from __future__ import annotations

from enum import Enum, auto
from typing import Callable

from PySide6.QtGui import QColor, QImage
from PySide6.QtCore import QRect, Qt

from orvyx.editor.ui.tabs.sprite_editor.sprite_data import (
    SpriteDocument, layer_qimage, layer_set_qimage,
)


# ── Pixels : QColor côté outils, tuple RGBA côté modèle (orvyx.core.sprite) ──

def set_px(doc: SpriteDocument, layer_idx: int, frame_idx: int,
           x: int, y: int, color: QColor) -> None:
    """Pose un pixel ``color`` (QColor converti en RGBA pour le modèle)."""
    doc.set_pixel(layer_idx, frame_idx, x, y,
                  (color.red(), color.green(), color.blue(), color.alpha()))


def get_px(doc: SpriteDocument, layer_idx: int, frame_idx: int, x: int, y: int) -> QColor:
    """Couleur d'un pixel du modèle, en ``QColor``."""
    return QColor(*doc.get_pixel(layer_idx, frame_idx, x, y))


# ── Tool IDs ─────────────────────────────────────────────────────────────────

class ToolId(Enum):
    """Identifiants des outils de dessin."""
    PENCIL     = auto()
    ERASER     = auto()
    FILL       = auto()
    EYEDROPPER = auto()
    LINE       = auto()
    RECT       = auto()
    CIRCLE     = auto()
    SELECT     = auto()

# ── Context ───────────────────────────────────────────────────────────────────

class DrawContext:
    """Everything a tool needs to know about the current state."""
    def __init__(self):
        self.doc:          SpriteDocument | None = None
        self.layer_idx:    int = 0
        self.frame_idx:    int = 0
        # Couleurs de dessin : l'onglet les initialise depuis le thème
        self.fg_color:     QColor = QColor(Qt.GlobalColor.black)
        self.bg_color:     QColor = QColor(Qt.GlobalColor.white)
        self.on_changed:   Callable[[], None] | None = None   # repaint
        self.on_pick:      Callable[[QColor], None] | None = None  # eyedropper
        self.brush_size: int = 1
        self.symmetry_h: bool = False
        self.symmetry_v: bool = False
        self.dithering: bool = False


# ── Bresenham line ────────────────────────────────────────────────────────────

def bresenham(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
    """Pixels de la ligne de (x0, y0) à (x1, y1), extrémités comprises (Bresenham)."""
    pts = []
    dx, dy = abs(x1 - x0), -abs(y1 - y0)
    sx, sy = (1 if x0 < x1 else -1), (1 if y0 < y1 else -1)
    err = dx + dy
    while True:
        pts.append((x0, y0))
        if x0 == x1 and y0 == y1:
            break
        e2 = 2 * err
        if e2 >= dy:
            err += dy
            x0 += sx
        if e2 <= dx:
            err += dx
            y0 += sy
    return pts


# ── Base tool ─────────────────────────────────────────────────────────────────

class BaseTool:
    """Outil de dessin : reçoit les clics du canevas en coordonnées de pixel.

    Args:
        ctx: le contexte de dessin partagé (document, calque, couleurs…).
    """
    def __init__(self, ctx: DrawContext):
        self.ctx = ctx
        self._undo_pushed = False

    def _push_undo(self):
        if not self._undo_pushed and self.ctx.doc:
            self.ctx.doc.push_undo()
            self._undo_pushed = True

    def on_press(self, x: int, y: int, right: bool = False):
        """Bouton pressé sur le pixel (x, y) ; ``right`` : clic droit."""
        self._undo_pushed = False

    def on_move(self, x: int, y: int, right: bool = False):
        """Souris déplacée bouton enfoncé, jusqu'au pixel (x, y)."""
        pass

    def on_release(self, x: int, y: int, right: bool = False):
        """Bouton relâché sur le pixel (x, y)."""
        self._undo_pushed = False

    def _color(self, right: bool) -> QColor:
        return self.ctx.bg_color if right else self.ctx.fg_color

    def _notify(self):
        if self.ctx.on_changed:
            self.ctx.on_changed()

    def _paint_brush(self, x: int, y: int, color: QColor):
        doc = self.ctx.doc
        if doc is None:
            return
        s = self.ctx.brush_size
        offset = s // 2
        pts = [(x, y)]
        if self.ctx.symmetry_h:
            pts += [(doc.width - 1 - x, y)]
        if self.ctx.symmetry_v:
            pts += [(x, doc.height - 1 - y)]
        if self.ctx.symmetry_h and self.ctx.symmetry_v:
            pts += [(doc.width - 1 - x, doc.height - 1 - y)]
        for cx, cy in pts:
            for dy in range(s):
                for dx in range(s):
                    px, py = cx - offset + dx, cy - offset + dy
                    if not doc.in_bounds(px, py):
                        continue
                    set_px(doc, self.ctx.layer_idx, self.ctx.frame_idx, px, py, color)


# ── Pencil ────────────────────────────────────────────────────────────────────

class PencilTool(BaseTool):
    """Crayon : pose la couleur (gauche) ou la couleur secondaire (droite)."""
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._last: tuple[int, int] | None = None
        self._right = False

    def on_press(self, x: int, y: int, right: bool = False):
        """Pose un point (point d'annulation)."""
        super().on_press(x, y, right)
        self._push_undo()
        self._right = right
        self._last = (x, y)
        self._draw(x, y)
        self._notify()

    def on_move(self, x: int, y: int, right: bool = False):
        """Trace une ligne continue depuis le dernier point."""
        if self._last is None or self.ctx.doc is None:
            return
        for px, py in bresenham(*self._last, x, y):
            if self.ctx.dithering and (px + py) % 2 == 0:
                continue
            self._draw(px, py)
        self._last = (x, y)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        """Fin du trait."""
        self._last = None
        super().on_release(x, y, right)

    def _draw(self, x: int, y: int):
        if self.ctx.dithering and (x + y) % 2 == 0:
            return
        self._paint_brush(x, y, self._color(self._right))
        doc = self.ctx.doc
        if doc and doc.in_bounds(x, y):
            set_px(doc, self.ctx.layer_idx, self.ctx.frame_idx,
                          x, y, self._color(self._right))


# ── Eraser ────────────────────────────────────────────────────────────────────

class EraserTool(BaseTool):
    """Gomme : rend les pixels transparents."""
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._last: tuple[int, int] | None = None

    def on_press(self, x: int, y: int, right: bool = False):
        """Efface un point (point d'annulation)."""
        super().on_press(x, y, right)
        self._push_undo()
        self._last = (x, y)
        self._erase(x, y)
        self._notify()

    def on_move(self, x: int, y: int, right: bool = False):
        """Efface en continu depuis le dernier point."""
        if self._last is None or self.ctx.doc is None:
            return
        for px, py in bresenham(*self._last, x, y):
            self._erase(px, py)
        self._last = (x, y)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        """Fin du trait."""
        self._last = None
        super().on_release(x, y, right)

    def _erase(self, x: int, y: int):
        self._paint_brush(x, y, QColor(Qt.GlobalColor.transparent))
        doc = self.ctx.doc
        if doc and doc.in_bounds(x, y):
            set_px(doc, self.ctx.layer_idx, self.ctx.frame_idx,
                          x, y, QColor(Qt.GlobalColor.transparent))


# ── Fill (flood fill) ─────────────────────────────────────────────────────────

class FillTool(BaseTool):
    """Pot de peinture : remplit la zone de même couleur contiguë au pixel cliqué."""
    def on_press(self, x: int, y: int, right: bool = False):
        """Remplit la zone (point d'annulation)."""
        super().on_press(x, y, right)
        doc = self.ctx.doc
        if doc is None or not doc.in_bounds(x, y):
            return
        self._push_undo()
        target = get_px(doc, self.ctx.layer_idx, self.ctx.frame_idx, x, y)
        fill   = self._color(right)
        if target.rgba() == fill.rgba():
            return
        self._flood(doc, x, y, target, fill)
        self._notify()

    def _flood(self, doc: SpriteDocument, sx: int, sy: int,
               target: QColor, fill: QColor):
        stack   = [(sx, sy)]
        visited = set()
        li, fi  = self.ctx.layer_idx, self.ctx.frame_idx
        while stack:
            x, y = stack.pop()
            if not doc.in_bounds(x, y):
                continue
            key = (x, y)
            if key in visited:
                continue
            visited.add(key)
            if get_px(doc, li, fi, x, y).rgba() != target.rgba():
                continue
            set_px(doc, li, fi, x, y, fill)
            stack += [(x+1, y), (x-1, y), (x, y+1), (x, y-1)]


# ── Eyedropper ────────────────────────────────────────────────────────────────

class EyedropperTool(BaseTool):
    """Pipette : la couleur du pixel cliqué devient la couleur de dessin."""
    def on_press(self, x: int, y: int, right: bool = False):
        """Prend la couleur (pixel transparent : ignoré)."""
        doc = self.ctx.doc
        if doc is None or not doc.in_bounds(x, y):
            return
        color = get_px(doc, self.ctx.layer_idx, self.ctx.frame_idx, x, y)
        if color.alpha() == 0:
            return
        if self.ctx.on_pick:
            self.ctx.on_pick(color)
        # eyedropper doesn't modify pixels → no undo push


# ── Line tool ─────────────────────────────────────────────────────────────────

class LineTool(BaseTool):
    """Ligne droite, du pixel pressé au pixel relâché."""
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._start: tuple[int, int] | None = None
        self._preview_pts: list[tuple[int, int]] = []
        self._right = False
        # Snapshot before line so preview doesn't stack undos
        self._snapshot_pushed = False

    def on_press(self, x: int, y: int, right: bool = False):
        """Point de départ de la ligne."""
        super().on_press(x, y, right)
        self._start = (x, y)
        self._right = right

    def on_move(self, x: int, y: int, right: bool = False):
        # preview: repaint only (no pixel mutation yet)
        """Redessine l'aperçu (aucun pixel modifié)."""
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        """Trace la ligne (point d'annulation)."""
        doc = self.ctx.doc
        if doc is None or self._start is None:
            return
        self._push_undo()
        color = self._color(self._right)
        for px, py in bresenham(*self._start, x, y):
            if doc.in_bounds(px, py):
                set_px(doc, self.ctx.layer_idx, self.ctx.frame_idx,
                              px, py, color)
        self._start = None
        self._notify()
        super().on_release(x, y, right)


# ── Rect tool ─────────────────────────────────────────────────────────────────

class RectTool(BaseTool):
    """Rectangle (contour), du pixel pressé au pixel relâché."""
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._start: tuple[int, int] | None = None
        self._right = False

    def on_press(self, x: int, y: int, right: bool = False):
        """Coin de départ."""
        super().on_press(x, y, right)
        self._start = (x, y)
        self._right = right

    def on_release(self, x: int, y: int, right: bool = False):
        """Trace le contour (point d'annulation)."""
        doc = self.ctx.doc
        if doc is None or self._start is None:
            return
        self._push_undo()
        x0, y0 = self._start
        x1, y1 = x, y
        if x0 > x1:
            x0, x1 = x1, x0
        if y0 > y1:
            y0, y1 = y1, y0
        color = self._color(self._right)
        li, fi = self.ctx.layer_idx, self.ctx.frame_idx
        for px in range(x0, x1 + 1):
            if doc.in_bounds(px, y0):
                set_px(doc, li, fi, px, y0, color)
            if doc.in_bounds(px, y1):
                set_px(doc, li, fi, px, y1, color)
        for py in range(y0, y1 + 1):
            if doc.in_bounds(x0, py):
                set_px(doc, li, fi, x0, py, color)
            if doc.in_bounds(x1, py):
                set_px(doc, li, fi, x1, py, color)
        self._start = None
        self._notify()
        super().on_release(x, y, right)

# ── Circle tool ─────────────────────────────────────────────────────────────────

class CircleTool(BaseTool):
    """Cercle : centre au pixel pressé, rayon jusqu'au pixel relâché."""
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._start: tuple[int, int] | None = None
        self._right = False
        self.preview_pts: list[tuple[int, int]] = []  # ← lu par le canvas

    def on_press(self, x: int, y: int, right: bool = False):
        """Centre du cercle."""
        super().on_press(x, y, right)
        self._start = (x, y)
        self._right = right

    def on_move(self, x: int, y: int, right: bool = False):
        """Met à jour l'aperçu (``preview_pts``)."""
        if self._start is None:
            return
        r = round(((x - self._start[0]) ** 2 + (y - self._start[1]) ** 2) ** 0.5)
        self.preview_pts = self._bresenham_circle(*self._start, r)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        """Trace le cercle (point d'annulation)."""
        doc = self.ctx.doc
        if doc is None or self._start is None:
            return
        self._push_undo()
        r = round(((x - self._start[0]) ** 2 + (y - self._start[1]) ** 2) ** 0.5)
        color  = self._color(self._right)
        li, fi = self.ctx.layer_idx, self.ctx.frame_idx
        for px, py in self._bresenham_circle(*self._start, r):
            if doc.in_bounds(px, py):
                set_px(doc, li, fi, px, py, color)
        self._start    = None
        self.preview_pts = []
        self._notify()
        super().on_release(x, y, right)

    @staticmethod
    def _bresenham_circle(cx: int, cy: int, r: int) -> list[tuple[int, int]]:
        if r <= 0:
            return [(cx, cy)]
        pts = []
        x, y = 0, r
        d = 3 - 2 * r
        while x <= y:
            for dx, dy in [
                ( x,  y), (-x,  y), ( x, -y), (-x, -y),
                ( y,  x), (-y,  x), ( y, -x), (-y, -x),
            ]:
                pts.append((cx + dx, cy + dy))
            d += (4 * x + 6) if d <= 0 else (4 * (x - y) + 10)
            if d > 3 - 2 * x:
                y -= 1
            x += 1
        return pts


# ── Select tool ───────────────────────────────────────────────────────────────

class SelectTool(BaseTool):
    """
    Sélection rectangulaire.
    - Press+drag : dessine le rectangle de sélection
    - Press dans la sélection : entre en mode déplacement
    - Ctrl+C / Ctrl+V / Delete gérés par SpriteEditorTab via les méthodes publiques
    """
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        # Rectangle de sélection en coordonnées pixel doc
        self.sel_rect: QRect | None = None
        # Contenu copié (QImage découpé du layer)
        self._clipboard: QImage | None = None
        # Contenu original sous la sélection flottante
        self._orig_under: QImage | None = None
        # Position de départ pour le drag
        self._drag_start: tuple[int, int] | None = None
        # Mode courant
        self._mode: str = "idle"   # "idle" | "drawing" | "moving"
        # Offset souris→coin sel lors du move
        self._move_offset: tuple[int, int] = (0, 0)

    # ── Helpers internes ──────────────────────────────────────────────────────

    def _current_image(self) -> QImage | None:
        """Copie QImage du calque courant (le modèle stocke des images PIL)."""
        doc = self.ctx.doc
        if doc is None:
            return None
        return layer_qimage(doc.layers[self.ctx.layer_idx], self.ctx.frame_idx)

    def _store_image(self, img: QImage) -> None:
        """Réécrit ``img`` dans le calque courant."""
        layer_set_qimage(self.ctx.doc.layers[self.ctx.layer_idx], self.ctx.frame_idx, img)

    def _commit_float(self):
        """Colle le contenu flottant à sa position courante et vide le clipboard."""
        if self._clipboard is None or self.sel_rect is None:
            return
        img = self._current_image()
        if img is None:
            return
        from PySide6.QtGui import QPainter
        p = QPainter(img)
        p.drawImage(self.sel_rect.topLeft(), self._clipboard)
        p.end()
        self._store_image(img)
        self._clipboard  = None
        self._orig_under = None

    def _lift_selection(self):
        """Découpe la zone sélectionnée du layer → clipboard, efface les pixels source."""
        if self.sel_rect is None:
            return
        img = self._current_image()
        if img is None:
            return
        r = self.sel_rect.intersected(
            QRect(0, 0, self.ctx.doc.width, self.ctx.doc.height))
        self._orig_under = img.copy(r)
        self._clipboard  = img.copy(r)
        # Efface la zone source
        from PySide6.QtGui import QPainter
        p = QPainter(img)
        p.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_Clear)
        p.eraseRect(r)
        p.end()
        self._store_image(img)

    # ── Events ────────────────────────────────────────────────────────────────

    def on_press(self, x: int, y: int, right: bool = False):
        """Dans la sélection : commence à la déplacer ; ailleurs : nouvelle sélection."""
        super().on_press(x, y, right)
        doc = self.ctx.doc
        if doc is None:
            return

        if self.sel_rect and self.sel_rect.contains(x, y):
            # Clic dans la sélection existante → démarrer un déplacement
            if self._clipboard is None:
                # Première fois : on soulève les pixels
                self._push_undo()
                self._lift_selection()
            self._mode = "moving"
            self._move_offset = (x - self.sel_rect.x(), y - self.sel_rect.y())
        else:
            # Clic hors sélection → commit éventuel + nouvelle sélection
            if self._clipboard is not None:
                self._commit_float()
                self._notify()
            self._push_undo()
            self._drag_start = (x, y)
            self.sel_rect    = QRect(x, y, 0, 0)
            self._mode       = "drawing"
            self._notify()

    def on_move(self, x: int, y: int, right: bool = False):
        """Agrandit la sélection, ou la déplace."""
        if self._mode == "drawing" and self._drag_start:
            x0, y0 = self._drag_start
            self.sel_rect = QRect(
                min(x0, x), min(y0, y),
                abs(x - x0) + 1, abs(y - y0) + 1
            )
            self._notify()

        elif self._mode == "moving" and self.sel_rect:
            ox, oy = self._move_offset
            self.sel_rect.moveTo(x - ox, y - oy)
            self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        """Fin du tracé ou du déplacement (un simple clic désélectionne)."""
        if self._mode == "drawing":
            # Normalise le rect final
            if self.sel_rect and (self.sel_rect.width() <= 1 and
                                   self.sel_rect.height() <= 1):
                self.sel_rect = None   # clic simple = désélectionner
        self._mode = "idle"
        super().on_release(x, y, right)
        self._notify()

    # ── Actions publiques (appelées par SpriteEditorTab) ─────────────────────

    def copy(self):
        """Ctrl+C : copie sans effacer."""
        if self.sel_rect is None:
            return
        img = self._current_image()
        if img is None:
            return
        r = self.sel_rect.intersected(
            QRect(0, 0, self.ctx.doc.width, self.ctx.doc.height))
        self._clipboard  = img.copy(r)
        self._orig_under = None   # copie → pas de floating yet

    def cut(self):
        """Ctrl+X : copie + efface."""
        if self.sel_rect is None:
            return
        self._push_undo()
        self._lift_selection()
        self._notify()

    def paste(self):
        """Ctrl+V : colle le clipboard à la position de la sélection (ou 0,0)."""
        if self._clipboard is None:
            return
        if self.sel_rect is None:
            self.sel_rect = QRect(0, 0,
                                  self._clipboard.width(),
                                  self._clipboard.height())
        self._push_undo()
        self._commit_float()
        self._notify()

    def delete_selection(self):
        """Delete : efface les pixels sélectionnés."""
        if self.sel_rect is None:
            return
        self._push_undo()
        img = self._current_image()
        if img is None:
            return
        from PySide6.QtGui import QPainter
        p = QPainter(img)
        p.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_Clear)
        p.eraseRect(self.sel_rect.intersected(
            QRect(0, 0, self.ctx.doc.width, self.ctx.doc.height)))
        p.end()
        self._store_image(img)
        self.sel_rect   = None
        self._clipboard = None
        self._notify()

    def deselect(self):
        """Echap : commit + désélectionne."""
        if self._clipboard is not None:
            self._commit_float()
        self.sel_rect   = None
        self._clipboard = None
        self._notify()

    # ── Preview (lu par CanvasWidget) ─────────────────────────────────────────

    @property
    def preview_pts(self) -> list[tuple[int, int]]:
        """Aucun aperçu par points : le canevas dessine la sélection lui-même."""
        return []   # le canvas gère le rendu SELECT différemment

# ── Registry ──────────────────────────────────────────────────────────────────

def make_tool(tool_id: ToolId, ctx: DrawContext) -> BaseTool:
    """Crée l'outil ``tool_id`` sur le contexte ``ctx``."""
    return {
        ToolId.PENCIL:     PencilTool,
        ToolId.ERASER:     EraserTool,
        ToolId.FILL:       FillTool,
        ToolId.EYEDROPPER: EyedropperTool,
        ToolId.LINE:       LineTool,
        ToolId.RECT:       RectTool,
        ToolId.CIRCLE:     CircleTool,
        ToolId.SELECT:     SelectTool,
    }[tool_id](ctx)