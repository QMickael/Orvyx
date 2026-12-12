"""Sauvegarde automatique de l'éditeur (réglages ``project.autosave`` et
``project.autosave_min``).

Toutes les *N* minutes, si un projet est ouvert, chaque éditeur enregistre
ses documents modifiés qui ont déjà un fichier
(:meth:`~orvyx.editor.ui.tabs.base.BaseEditorTab.autosave`) : jamais de
dialogue, un document « Sans titre » attend qu'on l'enregistre soi-même.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Signal

#: Réglages qui changent le minuteur.
KEYS = ("project.autosave", "project.autosave_min")


class Autosaver(QObject):
    """Minuteur de sauvegarde automatique d'une fenêtre.

    Args:
        window: la fenêtre principale (``app``, ``editor_tabs``).

    Signal ``saved()`` : émis après chaque sauvegarde automatique.
    """

    saved = Signal()

    def __init__(self, window) -> None:
        super().__init__(window)
        self.window = window
        self.settings = window.app.settings
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.save_now)
        self.settings.changed.connect(self._on_setting_changed)
        self.apply()

    def apply(self) -> None:
        """(Re)lance ou arrête le minuteur selon les réglages."""
        if self.settings.get("project.autosave"):
            self.timer.start(int(self.settings.get("project.autosave_min")) * 60_000)
        else:
            self.timer.stop()

    def _on_setting_changed(self, key: str, _value) -> None:
        if key in KEYS:
            self.apply()

    def save_now(self) -> None:
        """Enregistre ce qui peut l'être sans dialogue (projet ouvert seulement)."""
        if not self.window.app.project_manager.is_open:
            return
        for tab in self.window.editor_tabs:
            tab.autosave()
        self.saved.emit()
