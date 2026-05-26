"""
tools.py — Drawing tools for SpritEd.

Each tool receives the document + context and mutates pixels directly.
Tools signal back via callbacks so the canvas stays decoupled.
"""
from __future__ import annotations

from enum import Enum, auto
from typing import Callable

from PyQt6.QtGui import QColor
from PyQt6.QtCore import QPoint

from .sprite_data import SpriteDocument


# ── Tool IDs ─────────────────────────────────────────────────────────────────

class ToolId(Enum):
    PENCIL     = auto()
    ERASER     = auto()
    FILL       = auto()
    EYEDROPPER = auto()
    LINE       = auto()
    RECT       = auto()


# ── Context ───────────────────────────────────────────────────────────────────

class DrawContext:
    """Everything a tool needs to know about the current state."""
    def __init__(self):
        self.doc:          SpriteDocument | None = None
        self.layer_idx:    int = 0
        self.frame_idx:    int = 0
        self.fg_color:     QColor = QColor(160, 122, 240, 255)
        self.bg_color:     QColor = QColor(26, 26, 46, 255)
        self.on_changed:   Callable[[], None] | None = None   # repaint
        self.on_pick:      Callable[[QColor], None] | None = None  # eyedropper


# ── Bresenham line ────────────────────────────────────────────────────────────

def bresenham(x0: int, y0: int, x1: int, y1: int) -> list[tuple[int, int]]:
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
            err += dy; x0 += sx
        if e2 <= dx:
            err += dx; y0 += sy
    return pts


# ── Base tool ─────────────────────────────────────────────────────────────────

class BaseTool:
    def __init__(self, ctx: DrawContext):
        self.ctx = ctx
        self._undo_pushed = False

    def _push_undo(self):
        if not self._undo_pushed and self.ctx.doc:
            self.ctx.doc.push_undo()
            self._undo_pushed = True

    def on_press(self, x: int, y: int, right: bool = False):
        self._undo_pushed = False

    def on_move(self, x: int, y: int, right: bool = False):
        pass

    def on_release(self, x: int, y: int, right: bool = False):
        self._undo_pushed = False

    def _color(self, right: bool) -> QColor:
        return self.ctx.bg_color if right else self.ctx.fg_color

    def _notify(self):
        if self.ctx.on_changed:
            self.ctx.on_changed()


# ── Pencil ────────────────────────────────────────────────────────────────────

class PencilTool(BaseTool):
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._last: tuple[int, int] | None = None
        self._right = False

    def on_press(self, x: int, y: int, right: bool = False):
        super().on_press(x, y, right)
        self._push_undo()
        self._right = right
        self._last = (x, y)
        self._draw(x, y)
        self._notify()

    def on_move(self, x: int, y: int, right: bool = False):
        if self._last is None or self.ctx.doc is None:
            return
        for px, py in bresenham(*self._last, x, y):
            self._draw(px, py)
        self._last = (x, y)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        self._last = None
        super().on_release(x, y, right)

    def _draw(self, x: int, y: int):
        doc = self.ctx.doc
        if doc and doc.in_bounds(x, y):
            doc.set_pixel(self.ctx.layer_idx, self.ctx.frame_idx,
                          x, y, self._color(self._right))


# ── Eraser ────────────────────────────────────────────────────────────────────

class EraserTool(BaseTool):
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._last: tuple[int, int] | None = None

    def on_press(self, x: int, y: int, right: bool = False):
        super().on_press(x, y, right)
        self._push_undo()
        self._last = (x, y)
        self._erase(x, y)
        self._notify()

    def on_move(self, x: int, y: int, right: bool = False):
        if self._last is None or self.ctx.doc is None:
            return
        for px, py in bresenham(*self._last, x, y):
            self._erase(px, py)
        self._last = (x, y)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        self._last = None
        super().on_release(x, y, right)

    def _erase(self, x: int, y: int):
        doc = self.ctx.doc
        if doc and doc.in_bounds(x, y):
            doc.set_pixel(self.ctx.layer_idx, self.ctx.frame_idx,
                          x, y, QColor(0, 0, 0, 0))


# ── Fill (flood fill) ─────────────────────────────────────────────────────────

class FillTool(BaseTool):
    def on_press(self, x: int, y: int, right: bool = False):
        super().on_press(x, y, right)
        doc = self.ctx.doc
        if doc is None or not doc.in_bounds(x, y):
            return
        self._push_undo()
        target = doc.get_pixel(self.ctx.layer_idx, self.ctx.frame_idx, x, y)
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
            if doc.get_pixel(li, fi, x, y).rgba() != target.rgba():
                continue
            doc.set_pixel(li, fi, x, y, fill)
            stack += [(x+1, y), (x-1, y), (x, y+1), (x, y-1)]


# ── Eyedropper ────────────────────────────────────────────────────────────────

class EyedropperTool(BaseTool):
    def on_press(self, x: int, y: int, right: bool = False):
        doc = self.ctx.doc
        if doc is None or not doc.in_bounds(x, y):
            return
        color = doc.get_pixel(self.ctx.layer_idx, self.ctx.frame_idx, x, y)
        if color.alpha() == 0:
            return
        if self.ctx.on_pick:
            self.ctx.on_pick(color)
        # eyedropper doesn't modify pixels → no undo push


# ── Line tool ─────────────────────────────────────────────────────────────────

class LineTool(BaseTool):
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._start: tuple[int, int] | None = None
        self._preview_pts: list[tuple[int, int]] = []
        self._right = False
        # Snapshot before line so preview doesn't stack undos
        self._snapshot_pushed = False

    def on_press(self, x: int, y: int, right: bool = False):
        super().on_press(x, y, right)
        self._start = (x, y)
        self._right = right

    def on_move(self, x: int, y: int, right: bool = False):
        # preview: repaint only (no pixel mutation yet)
        self._notify()

    def on_release(self, x: int, y: int, right: bool = False):
        doc = self.ctx.doc
        if doc is None or self._start is None:
            return
        self._push_undo()
        color = self._color(self._right)
        for px, py in bresenham(*self._start, x, y):
            if doc.in_bounds(px, py):
                doc.set_pixel(self.ctx.layer_idx, self.ctx.frame_idx,
                              px, py, color)
        self._start = None
        self._notify()
        super().on_release(x, y, right)


# ── Rect tool ─────────────────────────────────────────────────────────────────

class RectTool(BaseTool):
    def __init__(self, ctx: DrawContext):
        super().__init__(ctx)
        self._start: tuple[int, int] | None = None
        self._right = False

    def on_press(self, x: int, y: int, right: bool = False):
        super().on_press(x, y, right)
        self._start = (x, y)
        self._right = right

    def on_release(self, x: int, y: int, right: bool = False):
        doc = self.ctx.doc
        if doc is None or self._start is None:
            return
        self._push_undo()
        x0, y0 = self._start
        x1, y1 = x, y
        if x0 > x1: x0, x1 = x1, x0
        if y0 > y1: y0, y1 = y1, y0
        color = self._color(self._right)
        li, fi = self.ctx.layer_idx, self.ctx.frame_idx
        for px in range(x0, x1 + 1):
            if doc.in_bounds(px, y0): doc.set_pixel(li, fi, px, y0, color)
            if doc.in_bounds(px, y1): doc.set_pixel(li, fi, px, y1, color)
        for py in range(y0, y1 + 1):
            if doc.in_bounds(x0, py): doc.set_pixel(li, fi, x0, py, color)
            if doc.in_bounds(x1, py): doc.set_pixel(li, fi, x1, py, color)
        self._start = None
        self._notify()
        super().on_release(x, y, right)


# ── Registry ──────────────────────────────────────────────────────────────────

def make_tool(tool_id: ToolId, ctx: DrawContext) -> BaseTool:
    return {
        ToolId.PENCIL:     PencilTool,
        ToolId.ERASER:     EraserTool,
        ToolId.FILL:       FillTool,
        ToolId.EYEDROPPER: EyedropperTool,
        ToolId.LINE:       LineTool,
        ToolId.RECT:       RectTool,
    }[tool_id](ctx)