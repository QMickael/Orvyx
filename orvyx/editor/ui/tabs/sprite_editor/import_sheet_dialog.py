"""
import_sheet_dialog.py — Fenêtre « Importer une planche » de SpritEd.

Demande la taille d'une image d'animation pour découper une planche de
sprites (images côte à côte, sur une ou plusieurs lignes), ou découpe
d'elle-même une planche dont les figures ne sont pas sur une grille (voir
:mod:`orvyx.core.sheet_cut`).
"""
from __future__ import annotations

from PySide6.QtWidgets import (
    QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QPushButton,
    QSpinBox, QVBoxLayout, QWidget,
)

from orvyx.core import sheet_cut
from orvyx.core.sprite import SpriteDocument
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.sprite_editor.new_sprite_dialog import PRESETS


def guess_frame_size(width: int, height: int) -> tuple[int, int]:
    """Taille d'image probable d'une planche de ``width``×``height`` px.

    Une ligne d'images carrées (largeur multiple de la hauteur) ou une colonne,
    sinon la plus grande taille courante qui divise les deux côtés, sinon
    l'image entière.
    """
    if width > height and width % height == 0:
        return height, height
    if height > width and height % width == 0:
        return width, width
    for size in sorted(PRESETS, reverse=True):
        if size < min(width, height) and width % size == 0 and height % size == 0:
            return size, size
    return width, height


#: Façons de découper : grille régulière, figures détachées.
GRID, FIGURES = "grid", "figures"


class ImportSheetDialog(QDialog):
    """Args:
        sheet_width, sheet_height: taille de la planche, en pixels.
        image: la planche (PIL) : permet la découpe automatique des figures.
    """

    def __init__(self, sheet_width: int, sheet_height: int, parent=None, image=None):
        super().__init__(parent)
        self._image = image
        self._cut: tuple | None = None
        self.setWindowTitle(translate("SpritEd", "Import sprite sheet"))
        self.setModal(True)
        self.setMinimumWidth(340)
        self._sheet = (sheet_width, sheet_height)
        t = ThemeManager.instance()

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.LG)
        lay.addWidget(QLabel(translate("SpritEd", "Sheet: {w}×{h} px").format(
            w=sheet_width, h=sheet_height)))

        self.mode_combo = QComboBox()
        self.mode_combo.addItem(translate("SpritEd", "Regular grid"), GRID)
        self.mode_combo.addItem(translate("SpritEd", "Separate figures (automatic)"), FIGURES)
        self.mode_combo.setEnabled(image is not None)
        self.mode_combo.setToolTip(translate(
            "SpritEd", "Separate figures: each group of pixels on the background (transparent, "
                       "or the colors of the sheet's edge) becomes a frame; frames are lined up, "
                       "feet aligned, one row of the sheet per row of figures."))
        mode_form = QFormLayout()
        mode_form.addRow(translate("SpritEd", "Cutting"), self.mode_combo)
        lay.addLayout(mode_form)

        self.figures_box = QWidget()
        figures_form = QFormLayout(self.figures_box)
        figures_form.setContentsMargins(0, 0, 0, 0)
        figures_form.setSpacing(Spacing.MD)
        self.tolerance_spin = QSpinBox()
        self.tolerance_spin.setRange(0, 255)
        self.tolerance_spin.setValue(sheet_cut.TOLERANCE)
        self.tolerance_spin.setToolTip(translate(
            "SpritEd", "How far a color may be from the background and still count as background."))
        self.gap_spin = QSpinBox()
        self.gap_spin.setRange(0, 16)
        self.gap_spin.setValue(sheet_cut.GAP)
        self.gap_spin.setSuffix(" px")
        self.gap_spin.setToolTip(translate(
            "SpritEd", "Pieces closer than this stay in the same figure."))
        figures_form.addRow(translate("SpritEd", "Background tolerance"), self.tolerance_spin)
        figures_form.addRow(translate("SpritEd", "Gap joined"), self.gap_spin)
        lay.addWidget(self.figures_box)

        self.grid_box = QWidget()
        form = QFormLayout(self.grid_box)
        form.setContentsMargins(0, 0, 0, 0)
        form.setSpacing(Spacing.MD)
        fw, fh = guess_frame_size(sheet_width, sheet_height)
        self.width_spin = self._spin(sheet_width, fw)
        self.height_spin = self._spin(sheet_height, fh)
        form.addRow(translate("SpritEd", "Frame width"), self.width_spin)
        form.addRow(translate("SpritEd", "Frame height"), self.height_spin)

        presets = QWidget()
        row = QHBoxLayout(presets)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(Spacing.XS)
        self.preset_buttons: dict[int, QPushButton] = {}
        for size in PRESETS:
            btn = QPushButton(f"{size}×{size}")
            btn.setAutoDefault(False)
            btn.setCheckable(True)
            btn.setEnabled(size <= min(sheet_width, sheet_height))
            btn.clicked.connect(lambda _=False, s=size: self.set_frame_size(s, s))
            row.addWidget(btn)
            self.preset_buttons[size] = btn
        row.addStretch()
        form.addRow(translate("SpritEd", "Common sizes"), presets)
        lay.addWidget(self.grid_box)

        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.summary.setStyleSheet(f"color: {t.get_css('text.secondary')};")
        lay.addWidget(self.summary)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(translate("SpritEd", "Import"))
        self._buttons = buttons
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        lay.addWidget(buttons)

        for spin in (self.width_spin, self.height_spin):
            spin.valueChanged.connect(self._update_summary)
        for spin in (self.tolerance_spin, self.gap_spin):
            spin.valueChanged.connect(self._forget_cut)
        self.mode_combo.currentIndexChanged.connect(self._update_summary)
        self._update_summary()

    @staticmethod
    def _spin(maximum: int, value: int) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(1, max(1, maximum))
        spin.setValue(max(1, min(maximum, value)))
        spin.setSuffix(" px")
        return spin

    def set_frame_size(self, width: int, height: int) -> None:
        """Remplit la largeur et la hauteur d'une image (taille courante en un clic)."""
        self.width_spin.setValue(width)
        self.height_spin.setValue(height)

    def mode(self) -> str:
        """:data:`GRID` ou :data:`FIGURES`."""
        return self.mode_combo.currentData()

    def set_mode(self, mode: str) -> None:
        """Choisit la façon de découper (:data:`GRID` ou :data:`FIGURES`)."""
        self.mode_combo.setCurrentIndex(max(0, self.mode_combo.findData(mode)))

    def _forget_cut(self) -> None:
        self._cut = None
        self._update_summary()

    def figures(self) -> tuple | None:
        """Découpe automatique : ``(planche régulière, largeur, hauteur,
        colonnes)``, ``None`` sans figure."""
        if self._cut is None and self._image is not None:
            tolerance, gap = self.tolerance_spin.value(), self.gap_spin.value()
            rows = sheet_cut.figure_rows(
                sheet_cut.find_figures(self._image, tolerance=tolerance, gap=gap))
            if not rows:
                self._cut = ()
            else:
                sheet, fw, fh = sheet_cut.regular_sheet(self._image, rows, tolerance=tolerance)
                self._cut = (sheet, fw, fh, max(len(r) for r in rows), sum(map(len, rows)),
                             len(rows))
        return self._cut[:4] if self._cut else None

    def _update_summary(self) -> None:
        figures = self.mode() == FIGURES
        self.grid_box.setVisible(not figures)
        self.figures_box.setVisible(figures)
        if figures:
            self.figures()
            ok = bool(self._cut)
            self.summary.setText(translate(
                "SpritEd", "{frames} figure(s) in {rows} row(s): frames of {w}×{h} px").format(
                    frames=self._cut[4], rows=self._cut[5], w=self._cut[1], h=self._cut[2])
                if ok else translate("SpritEd", "No figure found on this background."))
            self._ok_button().setEnabled(ok)
            return
        self._ok_button().setEnabled(True)
        fw, fh = self.frame_size()
        cols, rows = SpriteDocument.sheet_grid(self._sheet, fw, fh)
        text = translate("SpritEd", "{cols} × {rows} = {frames} frame(s)").format(
            cols=cols, rows=rows, frames=cols * rows)
        if self._sheet[0] % fw or self._sheet[1] % fh:
            text += "\n" + translate("SpritEd", "The sheet is not a multiple of this size: "
                                                "the extra pixels are ignored.")
        self.summary.setText(text)
        for size, btn in self.preset_buttons.items():
            btn.setChecked(fw == size and fh == size)

    def frame_size(self) -> tuple[int, int]:
        """Largeur et hauteur d'une image d'animation."""
        return self.width_spin.value(), self.height_spin.value()

    def _ok_button(self):
        return self._buttons.button(QDialogButtonBox.StandardButton.Ok)
