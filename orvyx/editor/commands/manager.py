"""
orvyx/editor/commands/manager.py

``CommandManager`` : registre des commandes et fabrique de leurs ``QAction``.

    app.commands.run("app.save_all")                     # exécuter
    app.commands.run("file.save", editor=tab)            # commande d'éditeur
    button.clicked.connect(app.commands.slot("file.save", tab))
    menu.addAction(app.commands.action("game.play"))     # action de fenêtre

Une action de fenêtre est unique par commande (menu, bouton et raccourci
partagent la même ``QAction``) : texte traduit, icône du thème, raccourci
dans l'infobulle ; :meth:`refresh` met à jour sa disponibilité.
"""
from __future__ import annotations

import logging
from typing import Callable

import shiboken6

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QAction, QKeySequence

from orvyx.editor.commands.base import Command, CommandContext
from orvyx.editor.backend.shortcuts import GLOBAL_GROUP, ShortcutRegistry
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.theme_manager import ThemeManager

log = logging.getLogger(__name__)


class CommandManager(QObject):
    """Signal ``executed(command_id)`` après chaque exécution."""

    executed = Signal(str)

    def __init__(self, app, parent: QObject | None = None):
        super().__init__(parent)
        self.app = app
        self.window = None                       # MainWindow, posée par elle
        self._commands: dict[str, Command] = {}
        self._actions: dict[str, QAction] = {}
        ThemeManager.instance().theme_changed.connect(lambda _n: self._restyle())
        app.signals.language_changed.connect(lambda _l: self._restyle())
        ShortcutRegistry.instance().changed.connect(self._restyle)      # infobulles

    # ── Registre ──────────────────────────────────────────────────────────

    def register(self, command: Command) -> Command:
        """Ajoute une commande au registre.

        Returns:
            La commande, pour enchaîner.

        Raises:
            ValueError: commande sans identifiant ou identifiant déjà pris.
        """
        if not command.id:
            raise ValueError("commande sans identifiant")
        if command.id in self._commands:
            raise ValueError(f"commande déjà enregistrée : {command.id!r}")
        self._commands[command.id] = command
        return command

    def command(self, command_id: str) -> Command:
        """Commande ``command_id`` (``KeyError`` si inconnue)."""
        return self._commands[command_id]

    def ids(self) -> list[str]:
        """Identifiants de toutes les commandes enregistrées."""
        return list(self._commands)

    # ── Exécution ─────────────────────────────────────────────────────────

    def context(self, editor=None) -> CommandContext:
        """Contexte d'exécution : l'onglet donné, sinon celui qui est affiché."""
        window = self.window
        if window is not None and not shiboken6.isValid(window):
            window = self.window = None          # fenêtre détruite (tests…)
        if editor is None and window is not None:
            editor = window.current_editor()
        return CommandContext(self.app, window, editor)

    def is_enabled(self, command_id: str, editor=None) -> bool:
        """La commande ``command_id`` est-elle disponible (pour ``editor`` ou l'onglet affiché) ?"""
        return self.command(command_id).is_enabled(self.context(editor))

    def run(self, command_id: str, editor=None) -> bool:
        """Exécute la commande ; ``False`` si elle n'est pas disponible."""
        command = self.command(command_id)
        ctx = self.context(editor)
        if not command.is_enabled(ctx):
            return False
        command.run(ctx)
        self.executed.emit(command_id)
        self.refresh()
        return True

    def slot(self, command_id: str, editor=None) -> Callable[..., None]:
        """Fonction à connecter à un signal (``triggered``, ``clicked``…)."""
        self.command(command_id)                 # erreur tout de suite si inconnue
        return lambda *_args: self.run(command_id, editor)

    # ── Actions de fenêtre ────────────────────────────────────────────────

    def action(self, command_id: str) -> QAction:
        """``QAction`` partagée de la commande (créée au premier appel).

        Son raccourci vaut dans toute la fenêtre qui l'a ajoutée
        (``window.addAction``).
        """
        action = self._actions.get(command_id)
        if action is None:
            command = self.command(command_id)
            action = QAction(self)
            action.setObjectName(command_id)
            action.setData(command_id)
            if command.shortcut:
                action.setShortcut(QKeySequence(command.shortcut))
            action.setShortcutContext(Qt.ShortcutContext.WindowShortcut)
            if command.text:                     # raccourci modifiable (Préférences)
                ShortcutRegistry.instance().register(action, f"{GLOBAL_GROUP}/{command_id}",
                                                     command.shortcut, GLOBAL_GROUP, command.text,
                                                     command.tr_context)
            action.triggered.connect(self.slot(command_id))
            self._actions[command_id] = action
            self._style(command, action)
            self._update(command, action)
        return action

    def actions(self) -> dict[str, QAction]:
        """Actions de fenêtre déjà créées."""
        return dict(self._actions)

    def refresh(self) -> None:
        """Remet disponibilité et apparence des actions à l'état courant
        (projet ouvert ou fermé, jeu lancé, onglet affiché…)."""
        for command_id, action in self._actions.items():
            self._update(self._commands[command_id], action)

    # ── Apparence ─────────────────────────────────────────────────────────

    def _update(self, command: Command, action: QAction) -> None:
        ctx = self.context()
        action.setEnabled(command.is_enabled(ctx))
        command.update(action, ctx)

    def _style(self, command: Command, action: QAction) -> None:
        """Texte traduit, infobulle (avec le raccourci) et icône du thème."""
        text = translate(command.tr_context, command.text)
        action.setText(text)
        tip = translate(command.tr_context, command.tooltip) if command.tooltip else text
        shortcut = action.shortcut().toString(QKeySequence.SequenceFormat.NativeText)
        action.setToolTip(f"{tip} ({shortcut})" if shortcut else tip)
        if command.icon:
            action.setIcon(ThemeManager.instance().get_icon(command.icon))

    def _restyle(self) -> None:
        for command_id, action in self._actions.items():
            command = self._commands[command_id]
            self._style(command, action)
            command.update(action, self.context())
