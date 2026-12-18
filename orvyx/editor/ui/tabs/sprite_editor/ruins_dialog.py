"""
ruins_dialog.py — Fenêtre « Faire des ruines » de SpritEd.

Demande l'emprise du bâtiment dessiné (pieds, taille, vue) pour en faire la
ruine (:func:`orvyx.core.ruins.ruin`).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDialogButtonBox, QDoubleSpinBox, QFormLayout, QLabel, QSpinBox,
    QVBoxLayout,
)

from orvyx.core import ruins
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing


class RuinsDialog(QDialog):
    """Args:
        image: l'image du bâtiment (PIL), pour deviner son emprise.
    """

    def __init__(self, image, parent=None):
        super().__init__(parent)
        self.setWindowTitle(translate("SpritEd", "Make ruins"))
        self.setModal(True)
        self._image = image
        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.LG)
        info = QLabel(translate(
            "SpritEd", "The ruin of the building drawn in this frame: the bottom of its walls, "
                       "burnt, on scorched ground, with debris. It opens as a new sprite, "
                       "same size: give it to the Health component (Remains image)."))
        info.setWordWrap(True)
        lay.addWidget(info)
        form = QFormLayout()
        form.setSpacing(Spacing.MD)
        self.iso_check = QCheckBox(translate("SpritEd", "Isometric (diamond footprint)"))
        self.iso_check.setChecked(True)
        self.foot_spin = QDoubleSpinBox()
        self.size_spin = QDoubleSpinBox()
        for spin in (self.foot_spin, self.size_spin):
            spin.setRange(0.0, 4096.0)
            spin.setDecimals(1)
            spin.setSuffix(" px")
        self.foot_spin.setToolTip(translate(
            "SpritEd", "Height of the middle of the footprint above the bottom of the image "
                       "(the Sprite's « Feet above the image bottom » setting)."))
        self.seed_spin = QSpinBox()
        self.seed_spin.setRange(0, 9999)
        self.seed_spin.setToolTip(translate("SpritEd", "Another number, other cracks and debris."))
        form.addRow(translate("SpritEd", "Footprint shape"), self.iso_check)
        form.addRow(translate("SpritEd", "Feet"), self.foot_spin)
        form.addRow(translate("SpritEd", "Footprint width"), self.size_spin)
        form.addRow(translate("SpritEd", "Variant"), self.seed_spin)
        lay.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)
        self.iso_check.toggled.connect(self._guess)
        self._guess()

    def _guess(self) -> None:
        foot, size = ruins.guess_footprint(self._image, self.iso_check.isChecked())
        self.foot_spin.setValue(foot)
        self.size_spin.setValue(size * 2 if self.iso_check.isChecked() else size)

    def ruin(self):
        """La ruine (PIL), aux réglages de la fenêtre."""
        iso = self.iso_check.isChecked()
        size = self.size_spin.value() / 2 if iso else self.size_spin.value()
        return ruins.ruin(self._image, self.foot_spin.value(), size, self.seed_spin.value(),
                          isometric=iso)
