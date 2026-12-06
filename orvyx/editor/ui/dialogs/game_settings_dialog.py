"""
game_settings_dialog.py — Fenêtre « Paramètres du jeu » (menu Jeu).

Réglages du manifeste du projet ouvert, rangés en onglets. Pour l'instant :
**Commandes** (section ``input``, voir :class:`~.controls_editor.ControlsEditor`).
Chaque changement est enregistré tout de suite dans le manifeste.
"""
from __future__ import annotations

from PySide6.QtCore import QEvent
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QTabWidget, QVBoxLayout,
)

from orvyx.core import controls as controls_format
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.dialogs.controls_editor import ControlsEditor


class GameSettingsDialog(QDialog):
    """Paramètres du jeu du projet ouvert (non modale)."""

    def __init__(self, app, parent=None) -> None:
        super().__init__(parent)
        self.app = app
        self.setModal(False)
        self.setMinimumSize(720, 560)
        self.tabs = QTabWidget()
        self.controls = ControlsEditor()
        self.controls.changed.connect(self._on_controls_changed)
        self.tabs.addTab(self.controls, "")
        self.status = QLabel()
        buttons = QDialogButtonBox()
        buttons.addButton(QDialogButtonBox.StandardButton.Close).clicked.connect(self.hide)
        foot = QHBoxLayout()
        foot.addWidget(self.status, 1)
        foot.addWidget(buttons)
        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.MD)
        lay.addWidget(self.tabs, 1)
        lay.addLayout(foot)
        self._retranslate()

    def open(self) -> None:
        """Montre les réglages du projet ouvert."""
        self.status.clear()
        self.controls.set_section(self.app.project_manager.data.get(controls_format.SECTION))
        self.show()
        self.raise_()

    def _on_controls_changed(self, section: dict) -> None:
        manager = self.app.project_manager
        if not manager.is_open:
            return
        if section:
            manager.data[controls_format.SECTION] = section
        else:
            manager.data.pop(controls_format.SECTION, None)
        manager.save()
        self.status.setText(translate("MainWindow", "Saved: {file}").format(
            file=manager.orvyx_file.name if manager.orvyx_file else ""))

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("MainWindow", "Game settings"))
        self.tabs.setTabText(0, translate("MainWindow", "Controls"))

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit la fenêtre au changement de langue."""
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
