"""
preview_window.py — Floating animation preview window for SpritEd.
"""
from __future__ import annotations

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSizePolicy,
)
from PyQt6.QtGui import QPainter, QColor, QImage
from PyQt6.QtCore import Qt, QTimer, pyqtSlot

from orvyx.editor.ui.tabs.spritEd.sprite_data import SpriteDocument, composite_qimage


# ── Checker canvas ────────────────────────────────────────────────────────────

class _PreviewCanvas(QLabel):
    """
    Affiche un QImage étiré pour remplir le widget, sur fond damier.
    Pas de zoom fixe — l'image occupe tout l'espace disponible.
    """
    CHECKER_A = QColor(40, 40, 46)
    CHECKER_B = QColor(30, 30, 36)
    CELL      = 8

    def __init__(self, parent=None):
        super().__init__(parent)
        self._img: QImage | None = None
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumSize(64, 64)

    def set_image(self, img: QImage | None):
        self._img = img
        self.update()

    def paintEvent(self, _event):
        p = QPainter(self)
        w, h = self.width(), self.height()
        c = self.CELL

        # Damier sur tout le widget
        for row in range(h // c + 1):
            for col in range(w // c + 1):
                color = self.CHECKER_A if (row + col) % 2 == 0 else self.CHECKER_B
                p.fillRect(col * c, row * c, c, c, color)

        if self._img and not self._img.isNull():
            iw, ih = self._img.width(), self._img.height()

            # Garde le ratio, remplit au maximum
            scale = min(w / iw, h / ih)
            dw = int(iw * scale)
            dh = int(ih * scale)
            x  = (w - dw) // 2
            y  = (h - dh) // 2

            scaled = self._img.scaled(
                dw, dh,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            p.drawImage(x, y, scaled)

        p.end()


# ── PreviewWindow ─────────────────────────────────────────────────────────────

class PreviewWindow(QDialog):
    """
    Fenêtre flottante qui joue un SpriteDocument en boucle.

    API publique
    ------------
    set_document(doc)           — attache un doc, repart de frame 0
    refresh_frame()             — redessine la frame courante (dessin en cours)
    notify_frame_changed(fi)    — saute à une frame précise (clic timeline)
    """

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setWindowTitle("Preview")
        self.resize(280, 320)
        self.setMinimumSize(150, 180)
        self.setSizeGripEnabled(True)

        self._doc:  SpriteDocument | None = None
        self._fi:   int = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)

        self._build_ui()

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 6, 6, 6)
        root.setSpacing(4)

        self._canvas = _PreviewCanvas()
        root.addWidget(self._canvas, 1)

        bar = QHBoxLayout()
        bar.setSpacing(4)
        bar.addStretch()
        self._lbl_info = QLabel("—")
        self._lbl_info.setStyleSheet("font-size: 10px; color: #888;")
        bar.addWidget(self._lbl_info)
        root.addLayout(bar)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        self._doc = doc
        self._fi  = 0
        self._restart_timer()
        self._draw()

    def refresh_frame(self):
        """Redessine sans toucher au timer ni à _fi."""
        self._draw()

    def notify_frame_changed(self, frame_idx: int):
        self._fi = frame_idx
        self._draw()

    # ── Playback ──────────────────────────────────────────────────────────────

    def _restart_timer(self):
        self._timer.stop()
        if self._doc and self._doc.frame_count > 1:
            fps = max(1, self._doc.frame_rate)
            self._timer.start(1000 // fps)

    @pyqtSlot()
    def _step(self):
        if self._doc is None:
            return
        self._fi = (self._fi + 1) % self._doc.frame_count
        self._draw()

    # ── Rendering ─────────────────────────────────────────────────────────────

    def _draw(self):
        if self._doc is None:
            self._canvas.set_image(None)
            self._lbl_info.setText("—")
            return

        fi = min(self._fi, self._doc.frame_count - 1)
        self._canvas.set_image(composite_qimage(self._doc, fi))
        self._lbl_info.setText(
            f"f{fi + 1}/{self._doc.frame_count}  "
            f"{self._doc.frame_rate} fps  "
            f"{self._doc.width}×{self._doc.height}"
        )

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def closeEvent(self, event):
        self._timer.stop()
        super().closeEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        if self._doc:
            self._restart_timer()
            self._draw()

    def hideEvent(self, event):
        self._timer.stop()
        super().hideEvent(event)