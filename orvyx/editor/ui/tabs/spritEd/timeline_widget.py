"""
timeline_widget.py — Frame timeline strip for SpritEd.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QScrollArea,
    QLabel, QPushButton, QSizePolicy, QFrame,
)
from PyQt6.QtGui import QPainter, QColor, QImage, QPixmap
from PyQt6.QtCore import Qt, pyqtSignal, QSize

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, composite_qimage


THUMB_W = 36
THUMB_H = 36
ITEM_W  = 44
ITEM_H  = 52


class _FrameThumb(QWidget):
    """Single frame thumbnail in the timeline."""

    clicked = pyqtSignal(int)
    duplicate_frame_requested = pyqtSignal(int)

    def __init__(self, idx: int, i18n=None, parent=None):
        super().__init__(parent)
        self._idx    = idx
        self._active = False
        self._i18n = i18n
        self.setFixedSize(ITEM_W, ITEM_H)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAcceptDrops(True)

        lay = QPainter.__class__  # just for typing
        root = QVBoxLayout(self)
        root.setContentsMargins(4, 4, 4, 2)
        root.setSpacing(2)

        self._thumb_lbl = QLabel()
        self._thumb_lbl.setFixedSize(THUMB_W, THUMB_H)
        self._thumb_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._thumb_lbl.setStyleSheet(
            "border: 1px solid #333; border-radius: 2px;"
            "background: repeating-conic-gradient(#222 0% 25%, #1a1a1a 0% 50%) 0 0 / 6px 6px;"
        )

        self._num_lbl = QLabel(str(idx + 1))
        self._num_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._num_lbl.setStyleSheet("font-size: 9px; color: #555;")

        root.addWidget(self._thumb_lbl)
        root.addWidget(self._num_lbl)

        self._set_style()

    def set_active(self, active: bool):
        self._active = active
        self._set_style()
        self._num_lbl.setStyleSheet(
            f"font-size: 9px; color: {'#c8a0f0' if active else '#555'};"
        )

    def set_thumbnail(self, img: QImage):
        pix = QPixmap.fromImage(
            img.scaled(THUMB_W, THUMB_H,
                       Qt.AspectRatioMode.KeepAspectRatio,
                       Qt.TransformationMode.FastTransformation)
        )
        self._thumb_lbl.setPixmap(pix)

    def _set_style(self):
        if self._active:
            self.setStyleSheet(
                "background: #1f1830; border: 1px solid #5a3fa0; border-radius: 4px;"
            )
        else:
            self.setStyleSheet(
                "background: transparent; border: 1px solid transparent; border-radius: 4px;"
            )

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit(self._idx)

    def contextMenuEvent(self, event):
        from PyQt6.QtWidgets import QMenu
        menu = QMenu(self)
        label = self._i18n.t("sprited.duplicate_frame") if self._i18n else "Duplicate"
        dup = menu.addAction(label)
        action = menu.exec(event.globalPos())
        if action == dup:
            self.clicked.emit(self._idx)  # sélectionne d'abord
            # remonte au TimelineWidget via le parent
            p = self.parent()
            while p is not None:
                if hasattr(p, "duplicate_frame_requested"):
                    p.duplicate_frame_requested.emit(self._idx)
                    break
                p = p.parent()

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            from PyQt6.QtCore import QMimeData
            from PyQt6.QtGui import QDrag
            drag = QDrag(self)
            mime = QMimeData()
            mime.setText(str(self._idx))
            drag.setMimeData(mime)
            drag.exec(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event):
        if event.mimeData().hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):
        from_idx = int(event.mimeData().text())
        if from_idx != self._idx:
            p = self.parent()
            while p is not None:
                if hasattr(p, "frame_moved"):
                    p.frame_moved.emit(from_idx, self._idx)
                    break
                p = p.parent()
        event.acceptProposedAction()


class TimelineWidget(QWidget):
    """
    Horizontal strip showing all frames of the document.

    Signals
    -------
    frame_selected(idx)
    add_frame_requested()
    remove_frame_requested()
    duplicate_frame_requested()
    """

    frame_selected       = pyqtSignal(int)
    add_frame_requested  = pyqtSignal()
    remove_frame_requested = pyqtSignal()
    duplicate_frame_requested = pyqtSignal(int)
    frame_moved = pyqtSignal(int, int)  # from_idx, to_idx

    def __init__(self, i18n=None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(ITEM_H + 28)
        self._doc:        SpriteDocument | None = None
        self._active_idx: int = 0
        self._thumbs:     list[_FrameThumb] = []
        self._build_ui()
        self._i18n = i18n

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        # ── Header ────────────────────────────────────────────────────────────
        header = QWidget()
        header.setFixedHeight(24)
        header.setStyleSheet("background: #111114; border-bottom: 1px solid #2a2a30;")
        h_lay = QHBoxLayout(header)
        h_lay.setContentsMargins(8, 0, 6, 0)

        lbl = QLabel("FRAMES")
        lbl.setStyleSheet("font-size: 9px; letter-spacing: 2px; color: #555;")

        add_btn = QPushButton("+")
        add_btn.setFixedSize(18, 18)
        add_btn.setFlat(True)
        add_btn.setStyleSheet("color: #666; font-size: 15px;")
        add_btn.setToolTip("Add frame")
        add_btn.clicked.connect(self.add_frame_requested)

        del_btn = QPushButton("−")
        del_btn.setFixedSize(18, 18)
        del_btn.setFlat(True)
        del_btn.setStyleSheet("color: #666; font-size: 15px;")
        del_btn.setToolTip("Delete frame")
        del_btn.clicked.connect(self.remove_frame_requested)

        h_lay.addWidget(lbl)
        h_lay.addStretch()
        h_lay.addWidget(add_btn)
        h_lay.addWidget(del_btn)
        root.addWidget(header)

        # ── Scrollable strip ──────────────────────────────────────────────────
        self._strip = QWidget()
        self._strip.setStyleSheet("background: #0e0e11;")
        self._strip_lay = QHBoxLayout(self._strip)
        self._strip_lay.setContentsMargins(4, 2, 4, 2)
        self._strip_lay.setSpacing(2)
        self._strip_lay.addStretch()

        scroll = QScrollArea()
        scroll.setWidget(self._strip)
        scroll.setWidgetResizable(True)
        scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        scroll.setFixedHeight(ITEM_H + 6)
        scroll.setStyleSheet("border: none; background: #0e0e11;")
        root.addWidget(scroll)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self._active_idx = 0
        self.refresh()

    def set_active(self, idx: int):
        self._active_idx = idx
        for t in self._thumbs:
            t.set_active(t._idx == idx)

    def refresh(self):
        """Rebuild thumbnails from scratch."""
        for t in self._thumbs:
            self._strip_lay.removeWidget(t)
            t.deleteLater()
        self._thumbs.clear()

        if self._doc is None:
            return

        for i in range(self._doc.frame_count):
            thumb = _FrameThumb(i, i18n=self._i18n)
            thumb.set_active(i == self._active_idx)
            thumb.set_thumbnail(composite_qimage(self._doc, i))
            thumb.clicked.connect(self._on_thumb_clicked)
            self._strip_lay.insertWidget(self._strip_lay.count() - 1, thumb)
            self._thumbs.append(thumb)

    def refresh_thumbnails(self):
        """Refresh only the thumbnail images (no rebuild)."""
        if self._doc is None:
            return
        for thumb in self._thumbs:
            if thumb._idx < self._doc.frame_count:
                thumb.set_thumbnail(composite_qimage(self._doc, thumb._idx))

    def _on_thumb_clicked(self, idx: int):
        self.set_active(idx)
        self.frame_selected.emit(idx)