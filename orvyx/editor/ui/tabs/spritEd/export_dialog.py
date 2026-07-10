# orvyx/editor/sprited/export_dialog.py
from __future__ import annotations
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel,
    QRadioButton, QButtonGroup, QSpinBox,
    QDialogButtonBox, QFrame, QWidget,
)
from PySide6.QtCore import Qt


class SpritesheetExportDialog(QDialog):
    """Dialog de configuration avant export spritesheet."""

    def __init__(self, frame_count: int, i18n, parent=None):
        super().__init__(parent)
        self._i18n = i18n
        self._frame_count = frame_count
        self.setWindowTitle(i18n("sprited.export.spritesheet_title"))
        self.setModal(True)
        self.setFixedWidth(320)
        self._build_ui()

    # ------------------------------------------------------------------
    def _build_ui(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(12)

        # --- Layout choice ---
        lay.addWidget(QLabel(self._i18n("sprited.export.layout_label")))

        self._rg = QButtonGroup(self)
        self._rb_horizontal = QRadioButton(self._i18n("sprited.export.layout_horizontal"))
        self._rb_grid = QRadioButton(self._i18n("sprited.export.layout_grid"))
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
        cols_lay.addWidget(QLabel(self._i18n("sprited.export.columns_label")))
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
        return "grid" if self._rb_grid.isChecked() else "horizontal"

    @property
    def columns(self) -> int:
        return self._cols_spin.value()