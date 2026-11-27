"""
preview_window.py — Floating animation preview window for SpritEd.
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QSizePolicy,
)
from PySide6.QtGui import QPainter, QImage
from PySide6.QtCore import QEvent, Qt, QTimer, Signal, Slot

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.sprite_editor.sprite_data import SpriteDocument, composite_qimage


# ── Checker canvas ────────────────────────────────────────────────────────────

class _PreviewCanvas(QLabel):
    """
    Affiche un QImage étiré pour remplir le widget, sur fond damier.
    Pas de zoom fixe — l'image occupe tout l'espace disponible.
    """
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
        t = ThemeManager.instance()
        checker = (t.get_color("pixel.checker.a"), t.get_color("pixel.checker.b"))

        # Damier sur tout le widget
        for row in range(h // c + 1):
            for col in range(w // c + 1):
                p.fillRect(col * c, row * c, c, c, checker[(row + col) % 2])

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

    Signal ``visibility_changed(bool)`` : fenêtre montrée / cachée (y compris
    par sa croix), pour garder le bouton « Aperçu » à jour.
    """

    visibility_changed = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(
            parent,
            Qt.WindowType.Tool | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setWindowTitle(translate("SpritEd", "Preview"))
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
        root.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        root.setSpacing(Spacing.SM)

        self._canvas = _PreviewCanvas()
        root.addWidget(self._canvas, 1)

        bar = QHBoxLayout()
        bar.setSpacing(Spacing.SM)
        bar.addStretch()
        self._lbl_info = QLabel("—")
        bar.addWidget(self._lbl_info)
        root.addLayout(bar)
        self.apply_theme()
        ThemeManager.instance().theme_changed.connect(self.apply_theme)

    def apply_theme(self, *_):
        """Recolore le damier et le fond selon le thème."""
        t = ThemeManager.instance()
        self._lbl_info.setStyleSheet(f"font-size: 10px; color: {t.get_css('text.secondary')};")
        self._canvas.update()

    def changeEvent(self, event):
        """Qt : retraduit le titre au changement de langue."""
        if event.type() == QEvent.Type.LanguageChange:
            self.setWindowTitle(translate("SpritEd", "Preview"))
            self._draw()
        super().changeEvent(event)

    # ── Public API ────────────────────────────────────────────────────────────

    def set_document(self, doc: SpriteDocument):
        """Sprite animé dans l'aperçu."""
        self._doc = doc
        self._fi  = 0
        self._restart_timer()
        self._draw()

    def refresh_frame(self):
        """Redessine sans toucher au timer ni à _fi."""
        self._draw()

    def notify_frame_changed(self, frame_idx: int):
        """Affiche l'image ``frame_idx`` (choisie dans la ligne de temps)."""
        self._fi = frame_idx
        self._draw()

    # ── Playback ──────────────────────────────────────────────────────────────

    def _restart_timer(self):
        self._timer.stop()
        if self._doc and self._doc.frame_count > 1:
            fps = max(1, self._doc.frame_rate)
            self._timer.start(1000 // fps)

    @Slot()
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
        self._lbl_info.setText(translate("SpritEd", "{frame}/{count}  {fps} fps  {w}×{h}").format(
            frame=fi + 1, count=self._doc.frame_count, fps=self._doc.frame_rate,
            w=self._doc.width, h=self._doc.height))

    # ── Lifecycle ─────────────────────────────────────────────────────────────

    def closeEvent(self, event):
        """Qt : arrête l'animation."""
        self._timer.stop()
        super().closeEvent(event)

    def showEvent(self, event):
        """Qt : lance l'animation et prévient (``visibility_changed``)."""
        super().showEvent(event)
        if self._doc:
            self._restart_timer()
            self._draw()
        self.visibility_changed.emit(True)

    def hideEvent(self, event):
        """Qt : arrête l'animation et prévient (``visibility_changed``)."""
        self._timer.stop()
        super().hideEvent(event)
        self.visibility_changed.emit(False)