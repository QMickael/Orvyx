"""
palette_panel.py — Couleurs favorites de SpritEd, en panneau ancrable.

Clic gauche sur une case : la couleur devient la couleur de dessin.
Clic droit : choisir la couleur de la case (enregistrée dans le fichier des
favoris, voir ``favorite_colors``). Une case vide est en pointillés.
"""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QGridLayout, QPushButton, QWidget

from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.tabs.sprite_editor.favorite_colors import load_favorites, save_favorites

COLUMNS = 5


class ColorSlotButton(QPushButton):
    """Case de couleur : clic gauche = choisir, clic droit = modifier."""

    left_clicked  = Signal(int)
    right_clicked = Signal(int)

    def __init__(self, idx: int, parent=None):
        super().__init__(parent)
        self._idx = idx
        self.setFixedSize(Metrics.SWATCH, Metrics.SWATCH)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def mousePressEvent(self, event):
        """Qt : clic gauche → ``left_clicked``, clic droit → ``right_clicked``."""
        if event.button() == Qt.MouseButton.RightButton:
            self.right_clicked.emit(self._idx)
        else:
            self.left_clicked.emit(self._idx)


class PalettePanel(OrvyxDockWidget):
    """Panneau des couleurs favorites. Signal ``color_selected("#RRGGBB")``."""

    color_selected = Signal(str)
    MAX_COLORS = 10

    def __init__(self, parent=None):
        self._btns: list[ColorSlotButton] = []
        self._colors: list[str | None] = []
        super().__init__("sprite.palette", QT_TRANSLATE_NOOP("SpritEd", "Favorite colors"), parent,
                         tr_context="SpritEd", floatable=True, movable=True)
        self._build_slots()

    def _build_slots(self) -> None:
        """(Re)crée les :attr:`MAX_COLORS` cases (couleurs relues du fichier)."""
        self._colors = self._load()
        self._btns = []
        content = QWidget()
        content.setObjectName("sprite_palette_content")
        grid = QGridLayout(content)
        grid.setContentsMargins(Spacing.MD, Spacing.MD, Spacing.MD, Spacing.MD)
        grid.setSpacing(Spacing.SM)
        for idx in range(self.MAX_COLORS):
            btn = ColorSlotButton(idx)
            btn.left_clicked.connect(self._on_select)
            btn.right_clicked.connect(self._on_change)
            grid.addWidget(btn, idx // COLUMNS, idx % COLUMNS)
            self._btns.append(btn)
        grid.setColumnStretch(COLUMNS, 1)
        rows = -(-self.MAX_COLORS // COLUMNS)
        grid.setRowStretch(rows, 1)
        content.setMinimumHeight(rows * Metrics.SWATCH + (rows - 1) * Spacing.SM + 2 * Spacing.MD)
        old = self.widget()
        self.setWidget(content)
        if old is not None:
            old.deleteLater()
        self._apply_theme()

    def set_slot_count(self, count: int) -> None:
        """Nombre de cases (réglage « Couleurs favorites ») ; les couleurs au-delà
        restent dans le fichier et reviennent si les cases reviennent."""
        if count != self.MAX_COLORS:
            self.MAX_COLORS = int(count)
            self._build_slots()

    def _load(self) -> list[str | None]:
        colors = load_favorites()
        return (colors + [None] * self.MAX_COLORS)[:self.MAX_COLORS]

    @property
    def colors(self) -> list[str | None]:
        """Couleurs des cases (``None`` : case vide)."""
        return list(self._colors)

    # ── Thème / langue ────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if not self._btns:                   # appelé par le constructeur parent
            return
        t = self.theme
        self.widget().setStyleSheet(
            f"QWidget#sprite_palette_content {{ background: {t.get_css('window.bg')}; }}")
        border = t.get_css("border")
        for i, btn in enumerate(self._btns):
            color = self._colors[i]
            if color:
                btn.setStyleSheet(f"background: {color}; border: {Metrics.BORDER}px solid {border};"
                                  f" border-radius: 3px;")
                btn.setToolTip(color)
            else:
                btn.setStyleSheet(f"background: transparent; border: {Metrics.BORDER}px dashed "
                                  f"{t.get_css('text.dim')}; border-radius: 3px;")
                btn.setToolTip(translate("SpritEd", "Right-click to add a color"))

    def _retranslate(self) -> None:
        super()._retranslate()
        self._apply_theme()                  # infobulles des cases vides

    # ── Actions ───────────────────────────────────────────────────────────

    def _on_select(self, idx: int):
        color = self._colors[idx]
        if color:
            self.color_selected.emit(color)
        else:
            self._on_change(idx)             # case vide : on la remplit

    def _on_change(self, idx: int):
        initial = QColor(self._colors[idx]) if self._colors[idx] else self.theme.get_color("text")
        color = QColorDialog.getColor(initial, self, translate("SpritEd", "Favorite color"))
        if color.isValid():
            self.set_color(idx, color.name().upper())

    def set_color(self, idx: int, color: str) -> None:
        """Range ``color`` dans la case ``idx`` et enregistre les favoris."""
        self._colors[idx] = color
        kept = load_favorites()[len([c for c in self._colors if c]):]     # au-delà des cases
        save_favorites([c for c in self._colors if c] + kept)
        self._apply_theme()
