"""
orvyx/editor/commands/builtin.py

Commandes de base de l'éditeur.

Commandes d'éditeur (agissent sur l'onglet visé, via ``BaseEditorTab``) :
    file.open, file.save, edit.undo, edit.redo

Commandes de fenêtre (menu principal, barre latérale, raccourcis globaux) :
    app.save_all, game.play, game.build, game.export,
    project.launcher, project.new, project.open, project.close, project.settings,
    app.preferences, app.quit, help.about, help.doc, help.tuto
"""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox

from orvyx.editor.commands import project
from orvyx.editor.commands.base import Command, CommandContext
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate


# ══════════════════════════════════════════════════════════════════════════════
#  Commandes d'éditeur
# ══════════════════════════════════════════════════════════════════════════════

class _EditorCommand(Command):
    scope = "editor"

    def is_enabled(self, ctx: CommandContext) -> bool:
        return ctx.editor is not None


class OpenCommand(_EditorCommand):
    id, text = "file.open", QT_TRANSLATE_NOOP("MainWindow", "Open…")

    def run(self, ctx: CommandContext) -> None:
        ctx.editor.open_document()


class SaveCommand(_EditorCommand):
    id, text = "file.save", QT_TRANSLATE_NOOP("MainWindow", "Save")

    def run(self, ctx: CommandContext) -> None:
        ctx.editor.save_document()


class UndoCommand(_EditorCommand):
    id, text = "edit.undo", QT_TRANSLATE_NOOP("MainWindow", "Undo")

    def run(self, ctx: CommandContext) -> None:
        ctx.editor.undo_edit()


class RedoCommand(_EditorCommand):
    id, text = "edit.redo", QT_TRANSLATE_NOOP("MainWindow", "Redo")

    def run(self, ctx: CommandContext) -> None:
        ctx.editor.redo_edit()


# ══════════════════════════════════════════════════════════════════════════════
#  Commandes de fenêtre
# ══════════════════════════════════════════════════════════════════════════════

def _editor_tabs(ctx: CommandContext) -> list:
    return list(ctx.window.editor_tabs) if ctx.window is not None else []


def save_all(ctx: CommandContext) -> bool:
    """Enregistre chaque éditeur puis le projet. ``False`` si l'utilisateur annule."""
    for tab in _editor_tabs(ctx):
        if not tab.save_all_documents():
            return False
    pm = ctx.app.project_manager
    if pm.is_open:
        pm.save()
    return True


class SaveAllCommand(Command):
    id, text = "app.save_all", QT_TRANSLATE_NOOP("MainWindow", "Save all")
    tooltip = QT_TRANSLATE_NOOP("MainWindow", "Save all: every editor and the project")
    icon, shortcut = "file.save_all", "Ctrl+Alt+S"

    def run(self, ctx: CommandContext) -> None:
        save_all(ctx)


class PlayCommand(Command):
    """Lance le jeu, ou l'arrête s'il tourne (même raccourci, même bouton)."""
    id, text = "game.play", QT_TRANSLATE_NOOP("MainWindow", "Run game")
    icon, shortcut = "game.play", "F5"

    @staticmethod
    def _running(ctx: CommandContext) -> bool:
        return ctx.window is not None and ctx.window.play_controller.is_running()

    def is_enabled(self, ctx: CommandContext) -> bool:
        return ctx.window is not None and (ctx.app.project_manager.is_open or self._running(ctx))

    def run(self, ctx: CommandContext) -> None:
        play = ctx.window.play_controller
        if play.is_running():
            play.stop()
        elif not play.play():
            QMessageBox.warning(ctx.window, translate("MainWindow", "Run game"),
                                translate("MainWindow", "Cannot run the game: main.py is missing "
                                                        "from the project."))

    def update(self, action, ctx: CommandContext) -> None:
        from orvyx.editor.ui.common.theme_manager import ThemeManager
        running = self._running(ctx)
        text = translate("MainWindow", "Stop game") if running else translate("MainWindow", "Run game")
        action.setText(text)
        action.setToolTip(f"{text} ({action.shortcut().toString()})")
        action.setIcon(ThemeManager.instance().get_icon("game.stop" if running else "game.play"))


class BuildCommand(Command):
    """Enregistre tout, puis construit un exécutable (``orvyx build``, PyInstaller)."""
    id, text = "game.build", QT_TRANSLATE_NOOP("MainWindow", "Build Game")
    icon = "game.build"

    def is_enabled(self, ctx: CommandContext) -> bool:
        return (ctx.window is not None and ctx.app.project_manager.is_open
                and not ctx.window.build_dialog.is_running())

    def run(self, ctx: CommandContext) -> None:
        if save_all(ctx):                         # construire ce qui est à l'écran
            ctx.window.build_dialog.build(ctx.app.project_manager.root)


class _ComingSoon(Command):
    """Pas encore disponible : grisée, l'infobulle le dit."""
    tooltip = QT_TRANSLATE_NOOP("MainWindow", "Coming soon")

    def is_enabled(self, ctx: CommandContext) -> bool:
        return False

    def run(self, ctx: CommandContext) -> None:  # pragma: no cover (jamais disponible)
        pass


class ExportCommand(_ComingSoon):
    id, text = "game.export", QT_TRANSLATE_NOOP("MainWindow", "Export Game")


class GameSettingsCommand(_ComingSoon):
    id, text = "project.settings", QT_TRANSLATE_NOOP("MainWindow", "Game Settings")


class DocumentationCommand(_ComingSoon):
    id, text = "help.doc", QT_TRANSLATE_NOOP("MainWindow", "Documentation")


class TutorialsCommand(_ComingSoon):
    id, text = "help.tuto", QT_TRANSLATE_NOOP("MainWindow", "Tutorials")


class _WindowCommand(Command):
    """Commande de la fenêtre principale : ``action(window)`` fait le travail."""

    def is_enabled(self, ctx: CommandContext) -> bool:
        return ctx.window is not None

    def run(self, ctx: CommandContext) -> None:
        self.action(ctx.window)

    @staticmethod
    def action(window) -> None:
        raise NotImplementedError


class LauncherCommand(_WindowCommand):
    id, text = "project.launcher", QT_TRANSLATE_NOOP("MainWindow", "Project Launcher…")
    shortcut, action = "Ctrl+Alt+O", staticmethod(project.open_launcher)


class NewProjectCommand(_WindowCommand):
    id, text = "project.new", QT_TRANSLATE_NOOP("MainWindow", "New Game")
    action = staticmethod(project.new_project)


class OpenProjectCommand(_WindowCommand):
    id, text = "project.open", QT_TRANSLATE_NOOP("MainWindow", "Import Game")
    action = staticmethod(project.open_project_folder)


class CloseProjectCommand(_WindowCommand):
    id, text = "project.close", QT_TRANSLATE_NOOP("MainWindow", "Close Game")
    action = staticmethod(project.close_project)

    def is_enabled(self, ctx: CommandContext) -> bool:
        return ctx.window is not None and ctx.app.project_manager.is_open


def _preferences(window) -> None:
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    OrvyxSettingsDialog(window.app, parent=window).exec()


def _about(window) -> None:
    from orvyx.editor.ui.dialogs.about_dialog import AboutDialog
    AboutDialog(window.app, parent=window).exec()


class PreferencesCommand(_WindowCommand):
    id, text = "app.preferences", QT_TRANSLATE_NOOP("MainWindow", "Preferences")
    action = staticmethod(_preferences)


class AboutCommand(_WindowCommand):
    id, text = "help.about", QT_TRANSLATE_NOOP("MainWindow", "About")
    action = staticmethod(_about)


class QuitCommand(_WindowCommand):
    id, text = "app.quit", QT_TRANSLATE_NOOP("MainWindow", "Quit")
    shortcut = "Ctrl+Q"

    @staticmethod
    def action(window) -> None:
        window.close()


BUILTIN_COMMANDS: tuple[type[Command], ...] = (
    OpenCommand, SaveCommand, UndoCommand, RedoCommand,
    SaveAllCommand, PlayCommand, BuildCommand, ExportCommand,
    LauncherCommand, NewProjectCommand, OpenProjectCommand, CloseProjectCommand,
    GameSettingsCommand, PreferencesCommand, AboutCommand, DocumentationCommand,
    TutorialsCommand, QuitCommand,
)


def register_builtin(manager) -> None:
    for cls in BUILTIN_COMMANDS:
        manager.register(cls())
