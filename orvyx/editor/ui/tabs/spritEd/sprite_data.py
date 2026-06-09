"""
sprite_data.py — SpritEd data model for Orvyx.

SpriteDocument owns:
  • N frames, each with M layers (QImage per slot)
  • undo/redo stack (snapshot-based, max 64 states)
  • composite helper for rendering
"""
from __future__ import annotations

import copy
from dataclasses import dataclass, field
from typing import Optional

from PyQt6.QtGui import QImage, QColor, QPainter
from PyQt6.QtCore import QRect


# ── Constants ─────────────────────────────────────────────────────────────────

FMT = QImage.Format.Format_ARGB32_Premultiplied
MAX_UNDO   = 64
DEFAULT_W  = 16
DEFAULT_H  = 16


# ── Helpers ───────────────────────────────────────────────────────────────────

def blank_image(w: int, h: int) -> QImage:
    img = QImage(w, h, FMT)
    img.fill(QColor(0, 0, 0, 0))
    return img


def clone_image(img: QImage) -> QImage:
    return img.copy()


# ── LayerData ─────────────────────────────────────────────────────────────────

@dataclass
class LayerData:
    name:    str
    visible: bool  = True
    locked:  bool  = False
    opacity: float = 1.0

    # one QImage per frame index
    images: list[QImage] = field(default_factory=list)

    def clone(self) -> "LayerData":
        c = LayerData(self.name, self.visible, self.locked, self.opacity)
        c.images = [clone_image(img) for img in self.images]
        return c


# ── SpriteDocument ────────────────────────────────────────────────────────────

class SpriteDocument:
    """
    Central data object.  All mutations go through this class so that
    undo/redo snapshots stay consistent.
    """

    def __init__(self, width: int = DEFAULT_W, height: int = DEFAULT_H,
                 frame_count: int = 1):
        self.width       = width
        self.height      = height
        self.frame_rate  = 8        # fps
        self.layers: list[LayerData] = []
        self._frame_count = frame_count

        # undo / redo — each entry is a list[LayerData] deep-clone
        self._undo: list[list[LayerData]] = []
        self._redo: list[list[LayerData]] = []
        self._dirty = False

    # ── Factory ───────────────────────────────────────────────────────────────

    @classmethod
    def blank(cls, width: int = DEFAULT_W, height: int = DEFAULT_H,
              frame_count: int = 1) -> "SpriteDocument":
        doc = cls(width, height, frame_count)
        layer = LayerData("Layer 0")
        layer.images = [blank_image(width, height) for _ in range(frame_count)]
        doc.layers.append(layer)
        return doc

    # ── Frame helpers ─────────────────────────────────────────────────────────

    @property
    def frame_count(self) -> int:
        if not self.layers:
            return self._frame_count
        return len(self.layers[0].images)

    def add_frame(self):
        self._push_undo()
        for layer in self.layers:
            layer.images.append(blank_image(self.width, self.height))

    def duplicate_frame(self, idx: int):
        self._push_undo()
        for layer in self.layers:
            layer.images.insert(idx + 1, clone_image(layer.images[idx]))

    def remove_frame(self, idx: int):
        if self.frame_count <= 1:
            return
        self._push_undo()
        for layer in self.layers:
            del layer.images[idx]

    # ── Layer helpers ─────────────────────────────────────────────────────────

    def add_layer(self, name: str | None = None) -> int:
        self._push_undo()
        n = name or f"Layer {len(self.layers)}"
        layer = LayerData(n)
        layer.images = [blank_image(self.width, self.height)
                        for _ in range(self.frame_count)]
        self.layers.insert(0, layer)
        return 0

    def remove_layer(self, idx: int):
        if len(self.layers) <= 1:
            return
        self._push_undo()
        del self.layers[idx]

    def duplicate_layer(self, idx: int) -> int:
        self._push_undo()
        clone = self.layers[idx].clone()
        clone.name = clone.name + " copy"
        self.layers.insert(idx, clone)
        return idx

    def move_layer_up(self, idx: int):
        if idx <= 0:
            return
        self._push_undo()
        self.layers[idx], self.layers[idx - 1] = (
            self.layers[idx - 1], self.layers[idx])

    def move_layer_down(self, idx: int):
        if idx >= len(self.layers) - 1:
            return
        self._push_undo()
        self.layers[idx], self.layers[idx + 1] = (
            self.layers[idx + 1], self.layers[idx])

    # ── Pixel access ──────────────────────────────────────────────────────────

    def image(self, layer_idx: int, frame_idx: int) -> QImage:
        return self.layers[layer_idx].images[frame_idx]

    def set_pixel(self, layer_idx: int, frame_idx: int,
                  x: int, y: int, color: QColor):
        if 0 <= x < self.width and 0 <= y < self.height:
            self.layers[layer_idx].images[frame_idx].setPixel(x, y, color.rgba())
            self._dirty = True

    def get_pixel(self, layer_idx: int, frame_idx: int,
                  x: int, y: int) -> QColor:
        return QColor(self.layers[layer_idx].images[frame_idx].pixel(x, y))

    def in_bounds(self, x: int, y: int) -> bool:
        return 0 <= x < self.width and 0 <= y < self.height

    # ── Composite ─────────────────────────────────────────────────────────────

    def composite(self, frame_idx: int) -> QImage:
        """Merge all visible layers (bottom → top) into one QImage."""
        result = blank_image(self.width, self.height)
        p = QPainter(result)
        p.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_SourceOver)
        for layer in self.layers:
            if not layer.visible:
                continue
            p.setOpacity(layer.opacity)
            p.drawImage(0, 0, layer.images[frame_idx])
        p.end()
        return result

    # ── Flip ──────────────────────────────────────────────────────────────────

    def flip_horizontal(self, frame_idx: int):
        """Miroir horizontal de tous les layers visibles sur la frame."""
        self._push_undo()
        for layer in self.layers:
            img = layer.images[frame_idx]
            layer.images[frame_idx] = img.mirrored(horizontal=True, vertical=False)

    def flip_vertical(self, frame_idx: int):
        """Miroir vertical de tous les layers visibles sur la frame."""
        self._push_undo()
        for layer in self.layers:
            img = layer.images[frame_idx]
            layer.images[frame_idx] = img.mirrored(horizontal=False, vertical=True)

    # ── Undo / redo ───────────────────────────────────────────────────────────

    def push_undo(self):
        """Call BEFORE mutating pixels (tools call this explicitly)."""
        self._push_undo()

    def _push_undo(self):
        snapshot = [l.clone() for l in self.layers]
        self._undo.append(snapshot)
        if len(self._undo) > MAX_UNDO:
            self._undo.pop(0)
        self._redo.clear()

    def undo(self) -> bool:
        if not self._undo:
            return False
        self._redo.append([l.clone() for l in self.layers])
        self.layers = self._undo.pop()
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self._undo.append([l.clone() for l in self.layers])
        self.layers = self._redo.pop()
        return True

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    # ── Export ────────────────────────────────────────────────────────────────

    def to_spritesheet(self) -> QImage:
        """Horizontal strip: all frames composited side-by-side."""
        sheet = QImage(self.width * self.frame_count, self.height, FMT)
        sheet.fill(QColor(0, 0, 0, 0))
        p = QPainter(sheet)
        for fi in range(self.frame_count):
            p.drawImage(fi * self.width, 0, self.composite(fi))
        p.end()
        return sheet