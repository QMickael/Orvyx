"""
new_sprite_dialog.py — Fenêtre « Nouveau sprite » de SpritEd.

Taille (avec tailles courantes en un clic), nombre d'images de l'animation,
fond transparent ou rempli avec la couleur de fond.
"""
from __future__ import annotations

from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QButtonGroup, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QPushButton, QRadioButton, QSpinBox, QVBoxLayout, QWidget,
)

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Tailles courantes (carrées) proposées en un clic
PRESETS = (8, 16, 32, 64, 128)
MAX_SIZE = 1024
MAX_FRAMES = 64


class NewSpriteDialog(QDialog):
    """Args:
        width, height, frames: valeurs proposées (celles du sprite courant).
        bg_color: couleur de fond, pour l'option « remplir ».
    """

    def __init__(self, parent=None, *, width: int = 16, height: int = 16, frames: int = 1,
                 bg_color: QColor | None = None):
        super().__init__(parent)
        self.setWindowTitle(translate("SpritEd", "New sprite"))
        self.setModal(True)
        self.setMinimumWidth(340)
        self._bg_color = QColor(bg_color) if bg_color is not None else QColor()
        t = ThemeManager.instance()

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.LG)

        # ── Taille ────────────────────────────────────────────────────────
        form = QFormLayout()
        form.setSpacing(Spacing.MD)
        self.width_spin = self._spin(1, MAX_SIZE, width, " px")
        self.height_spin = self._spin(1, MAX_SIZE, height, " px")
        form.addRow(translate("SpritEd", "Width"), self.width_spin)
        form.addRow(translate("SpritEd", "Height"), self.height_spin)

        presets = QWidget()
        row = QHBoxLayout(presets)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(Spacing.XS)
        self.preset_buttons: dict[int, QPushButton] = {}
        for size in PRESETS:
            btn = QPushButton(f"{size}×{size}")
            btn.setAutoDefault(False)
            btn.setCheckable(True)
            btn.clicked.connect(lambda _=False, s=size: self.set_size(s, s))
            row.addWidget(btn)
            self.preset_buttons[size] = btn
        row.addStretch()
        form.addRow(translate("SpritEd", "Common sizes"), presets)

        self.frames_spin = self._spin(1, MAX_FRAMES, frames)
        self.frames_spin.setToolTip(translate("SpritEd", "Number of animation frames"))
        form.addRow(translate("SpritEd", "Frames"), self.frames_spin)
        lay.addLayout(form)

        # ── Fond ──────────────────────────────────────────────────────────
        lay.addWidget(QLabel(translate("SpritEd", "Background")))
        self.transparent_radio = QRadioButton(translate("SpritEd", "Transparent"))
        self.fill_radio = QRadioButton(translate("SpritEd", "Background color"))
        self.transparent_radio.setChecked(True)
        group = QButtonGroup(self)
        group.addButton(self.transparent_radio)
        group.addButton(self.fill_radio)
        fill_row = QHBoxLayout()
        fill_row.addWidget(self.fill_radio)
        swatch = QLabel()
        swatch.setFixedSize(Metrics.ICON_MD, Metrics.ICON_MD)
        if self._bg_color.isValid():
            swatch.setStyleSheet(f"background: {self._bg_color.name()};"
                                 f" border: {Metrics.BORDER}px solid {t.get_css('border')};"
                                 f" border-radius: 3px;")
        else:
            self.fill_radio.setEnabled(False)
        fill_row.addWidget(swatch)
        fill_row.addStretch()
        lay.addWidget(self.transparent_radio)
        lay.addLayout(fill_row)

        self.summary = QLabel()
        self.summary.setStyleSheet(f"color: {t.get_css('text.secondary')};")
        lay.addWidget(self.summary)
        for spin in (self.width_spin, self.height_spin, self.frames_spin):
            spin.valueChanged.connect(self._update_summary)
        self._update_summary()

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(translate("SpritEd", "Create"))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

    @staticmethod
    def _spin(lo: int, hi: int, value: int, suffix: str = "") -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(lo, hi)
        spin.setValue(max(lo, min(hi, value)))
        spin.setSuffix(suffix)
        return spin

    def set_size(self, width: int, height: int) -> None:
        """Remplit la largeur et la hauteur (taille courante en un clic)."""
        self.width_spin.setValue(width)
        self.height_spin.setValue(height)

    def _update_summary(self) -> None:
        self.summary.setText(translate("SpritEd", "{w}×{h} px, {frames} frame(s)").format(
            w=self.width_spin.value(), h=self.height_spin.value(), frames=self.frames_spin.value()))
        for size, btn in self.preset_buttons.items():
            btn.setChecked(self.width_spin.value() == size and self.height_spin.value() == size)

    def values(self) -> dict:
        """``{"width", "height", "frames", "fill"}`` ; ``fill`` : QColor ou ``None`` (transparent)."""
        return {
            "width":  self.width_spin.value(),
            "height": self.height_spin.value(),
            "frames": self.frames_spin.value(),
            "fill":   QColor(self._bg_color) if self.fill_radio.isChecked() else None,
        }
