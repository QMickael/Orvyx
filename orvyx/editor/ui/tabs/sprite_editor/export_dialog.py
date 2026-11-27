"""Dialogue d'export en planche de sprites : en ligne ou en grille."""

from __future__ import annotations
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QRadioButton, QButtonGroup, QSpinBox,
    QDialogButtonBox, QFrame, QWidget,
)


class SpritesheetExportDialog(QDialog):
    """Dialog de configuration avant export spritesheet."""

    def __init__(self, frame_count: int, parent=None):
        super().__init__(parent)
        self._frame_count = frame_count
        self.setWindowTitle(translate("SpritEd", "Export Spritesheet"))
        self.setModal(True)
        self.setFixedWidth(320)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.LG)

        # --- Layout choice ---
        lay.addWidget(QLabel(translate("SpritEd", "Layout")))

        self._rg = QButtonGroup(self)
        self._rb_horizontal = QRadioButton(translate("SpritEd", "Horizontal (1 row)"))
        self._rb_grid = QRadioButton(translate("SpritEd", "Grid (N × M)"))
        self._rb_horizontal.setChecked(True)
        self._rg.addButton(self._rb_horizontal)
        self._rg.addButton(self._rb_grid)

        lay.addWidget(self._rb_horizontal)
        lay.addWidget(self._rb_grid)

        # --- Colonnes (visible si grid) ---
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        lay.addWidget(sep)

        self._cols_widget = QWidget()
        cols_lay = QHBoxLayout(self._cols_widget)
        cols_lay.setContentsMargins(0, 0, 0, 0)
        cols_lay.addWidget(QLabel(translate("SpritEd", "Columns:")))
        self._cols_spin = QSpinBox()
        self._cols_spin.setRange(1, max(1, self._frame_count))
        import math
        self._cols_spin.setValue(math.ceil(math.sqrt(max(1, self._frame_count))))
        cols_lay.addWidget(self._cols_spin)
        lay.addWidget(self._cols_widget)
        self._cols_widget.setEnabled(False)

        # --- Buttons ---
        self._btn_box = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self._btn_box.accepted.connect(self.accept)
        self._btn_box.rejected.connect(self.reject)
        lay.addWidget(self._btn_box)

        # Signals
        self._rb_grid.toggled.connect(self._cols_widget.setEnabled)

    # ------------------------------------------------------------------
    @property
    def layout_mode(self) -> str:
        """Disposition choisie : ``"horizontal"`` ou ``"grid"``."""
        return "grid" if self._rb_grid.isChecked() else "horizontal"

    @property
    def columns(self) -> int:
        """Nombre de colonnes de la grille."""
        return self._cols_spin.value()