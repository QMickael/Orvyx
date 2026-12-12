"""
orvyx/editor/commands/builtin.py

Commandes de base de l'éditeur.

Commandes d'éditeur (agissent sur l'onglet visé, via ``BaseEditorTab``) :
    file.open, file.save, file.save_as, edit.undo, edit.redo

Commandes de fenêtre (menu principal, barre latérale, raccourcis globaux) :
    app.save_all, game.play, game.play_scene, game.check, game.items, game.quests, game.build, game.export,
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
    """Ouvre un document dans l'éditeur visé (dialogue de fichier)."""
    id, text = "file.open", QT_TRANSLATE_NOOP("MainWindow", "Open…")

    def run(self, ctx: CommandContext) -> None:
        """Appelle ``open_document`` de l'éditeur."""
        ctx.editor.open_document()


class SaveCommand(_EditorCommand):
    """Enregistre le document affiché de l'éditeur visé."""
    id, text = "file.save", QT_TRANSLATE_NOOP("MainWindow", "Save")

    def run(self, ctx: CommandContext) -> None:
        """Appelle ``save_document`` de l'éditeur."""
        ctx.editor.save_document()


class SaveAsCommand(_EditorCommand):
    """Enregistre le document affiché sous un autre nom (dialogue)."""
    id, text = "file.save_as", QT_TRANSLATE_NOOP("MainWindow", "Save as…")

    def run(self, ctx: CommandContext) -> None:
        """Appelle ``save_document_as`` de l'éditeur."""
        ctx.editor.save_document_as()


class UndoCommand(_EditorCommand):
    """Annule la dernière modification dans l'éditeur visé."""
    id, text = "edit.undo", QT_TRANSLATE_NOOP("MainWindow", "Undo")

    def run(self, ctx: CommandContext) -> None:
        """Appelle ``undo_edit`` de l'éditeur."""
        ctx.editor.undo_edit()


class RedoCommand(_EditorCommand):
    """Rétablit la dernière modification annulée dans l'éditeur visé."""
    id, text = "edit.redo", QT_TRANSLATE_NOOP("MainWindow", "Redo")

    def run(self, ctx: CommandContext) -> None:
        """Appelle ``redo_edit`` de l'éditeur."""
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
    """Enregistre chaque éditeur puis le projet (bouton disquette, Ctrl+Alt+S)."""
    id, text = "app.save_all", QT_TRANSLATE_NOOP("MainWindow", "Save all")
    tooltip = QT_TRANSLATE_NOOP("MainWindow", "Save all: every editor and the project")
    icon, shortcut = "file.save_all", "Ctrl+Alt+S"

    def run(self, ctx: CommandContext) -> None:
        """Voir :func:`save_all`."""
        save_all(ctx)


def prepare_run(ctx: CommandContext) -> bool:
    """Avant de lancer le jeu, selon les réglages « Lancer le jeu » :
    enregistre (tout, sur demande, ou rien), puis vérifie le projet ; en cas
    d'erreur, montre les problèmes au lieu de lancer. ``False`` : ne pas lancer."""
    settings = ctx.app.settings
    mode = settings.get("run.save_before")
    if mode == "always" and not save_all(ctx):
        return False
    if mode == "ask" and any(tab.has_unsaved_changes() for tab in _editor_tabs(ctx)):
        box = QMessageBox(ctx.window)
        box.setIcon(QMessageBox.Icon.Question)
        box.setWindowTitle(translate("MainWindow", "Run game"))
        box.setText(translate("MainWindow", "Some documents have unsaved changes: the game "
                                            "will not see them."))
        save = box.addButton(translate("MainWindow", "Save and run"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(translate("MainWindow", "Run without saving"), QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(translate("MainWindow", "Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        if box.clickedButton() in (cancel, None) or (box.clickedButton() is save and not save_all(ctx)):
            return False
    if settings.get("run.check_first"):
        from orvyx.core.checks import check_project
        root = ctx.app.project_manager.root
        if any(p.is_error for p in check_project(root)):
            project.check_dialog(ctx.window).check(root)
            return False
    ctx.window.play_controller.window_scale = settings.get("run.window_scale")
    return True


def after_run(ctx: CommandContext) -> None:
    """Le jeu est lancé : montre la console si le réglage le demande."""
    if ctx.app.settings.get("run.open_console"):
        ctx.window.scene_editor_tab.show_console()


class PlayCommand(Command):
    """Lance le jeu, ou l'arrête s'il tourne (même raccourci, même bouton)."""
    id, text = "game.play", QT_TRANSLATE_NOOP("MainWindow", "Run game")
    icon, shortcut = "game.play", "F5"

    @staticmethod
    def _running(ctx: CommandContext) -> bool:
        return ctx.window is not None and ctx.window.play_controller.is_running()

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert, ou pour arrêter un jeu lancé."""
        return ctx.window is not None and (ctx.app.project_manager.is_open or self._running(ctx))

    def run(self, ctx: CommandContext) -> None:
        """Lance le jeu, ou l'arrête s'il tourne ; prévient si ``main.py`` manque."""
        play = ctx.window.play_controller
        if play.is_running():
            play.stop()
        elif not prepare_run(ctx):
            return
        elif not play.play():
            QMessageBox.warning(ctx.window, translate("MainWindow", "Run game"),
                                translate("MainWindow", "Cannot run the game: main.py is missing "
                                                        "from the project."))
        else:
            after_run(ctx)

    def update(self, action, ctx: CommandContext) -> None:
        """Texte et icône selon l'état : « Lancer le jeu » ou « Arrêter le jeu »."""
        from orvyx.editor.ui.common.theme_manager import ThemeManager
        running = self._running(ctx)
        text = translate("MainWindow", "Stop game") if running else translate("MainWindow", "Run game")
        action.setText(text)
        action.setToolTip(f"{text} ({action.shortcut().toString()})")
        action.setIcon(ThemeManager.instance().get_icon("game.stop" if running else "game.play"))


class PlaySceneCommand(Command):
    """Lance le jeu depuis la scène ouverte dans ScenEd (sans menu titre).

    La scène est d'abord enregistrée si elle a été modifiée : le jeu lit le
    fichier.
    """
    id, text = "game.play_scene", QT_TRANSLATE_NOOP("MainWindow", "Run from this scene")
    icon, shortcut = "game.play", "Shift+F5"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open

    def run(self, ctx: CommandContext) -> None:
        """Enregistre la scène de ScenEd si besoin, puis lance le jeu sur elle ;
        dans ScreenEd, montre le menu ouvert dans le jeu."""
        editor = ctx.window.current_editor()
        if hasattr(editor, "preview_in_game"):              # ScreenEd : aperçu du menu
            editor.preview_in_game()
            return
        title = translate("MainWindow", "Run from this scene")
        scenes = ctx.window.scene_editor_tab
        path = scenes.scene_path
        if path is None:
            QMessageBox.information(ctx.window, title, translate(
                "MainWindow", "Open or save a scene in ScenEd first."))
            return
        if scenes.has_unsaved_changes():
            scenes.save_document()
            if scenes.has_unsaved_changes():
                return
        if not prepare_run(ctx):
            return
        root = ctx.app.project_manager.root
        try:
            scene = path.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            QMessageBox.warning(ctx.window, title, translate(
                "MainWindow", "This scene is not in the project folder."))
            return
        if not ctx.window.play_controller.play(scene):
            QMessageBox.warning(ctx.window, title,
                                translate("MainWindow", "Cannot run the game: main.py is missing "
                                                        "from the project."))
        else:
            after_run(ctx)


class CheckProjectCommand(Command):
    """Enregistre tout, puis vérifie les références du projet (scènes, images,
    dialogues…) et montre les problèmes (voir :mod:`orvyx.core.checks`)."""
    id, text = "game.check", QT_TRANSLATE_NOOP("MainWindow", "Check the project")
    icon = "game.check"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open

    def run(self, ctx: CommandContext) -> None:
        """Enregistre tout (la vérification lit les fichiers), puis vérifie."""
        if save_all(ctx):
            project.check_dialog(ctx.window).check(ctx.app.project_manager.root)


class ItemsCommand(Command):
    """Ouvre la fenêtre des objets du jeu (``items/*.json``)."""
    id, text = "game.items", QT_TRANSLATE_NOOP("MainWindow", "Game Items…")
    icon = "game.items"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open

    def run(self, ctx: CommandContext) -> None:
        """Montre les objets du projet ouvert."""
        project.items_dialog(ctx.window).open(ctx.app.project_manager.root)


class QuestsCommand(Command):
    """Ouvre la fenêtre des quêtes du jeu (``quests/*.json``)."""
    id, text = "game.quests", QT_TRANSLATE_NOOP("MainWindow", "Game Quests…")
    icon = "game.quests"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open

    def run(self, ctx: CommandContext) -> None:
        """Montre les quêtes du projet ouvert."""
        project.quests_dialog(ctx.window).open(ctx.app.project_manager.root)


class BuildCommand(Command):
    """Enregistre tout, puis construit un exécutable (``orvyx build``, PyInstaller)."""
    id, text = "game.build", QT_TRANSLATE_NOOP("MainWindow", "Build Game")
    icon = "game.build"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert, si aucune construction n'est en cours."""
        return (ctx.window is not None and ctx.app.project_manager.is_open
                and not ctx.window.build_dialog.is_running())

    def run(self, ctx: CommandContext) -> None:
        """Enregistre tout (abandon si l'utilisateur annule), puis lance la construction."""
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
    """Exporter le jeu : pas encore disponible."""
    id, text = "game.export", QT_TRANSLATE_NOOP("MainWindow", "Export Game")


class GameSettingsCommand(Command):
    """Ouvre les paramètres du jeu (commandes du manifeste)."""
    id, text = "project.settings", QT_TRANSLATE_NOOP("MainWindow", "Game Settings")
    icon = "project.settings"

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open

    def run(self, ctx: CommandContext) -> None:
        """Montre les paramètres du projet ouvert."""
        project.game_settings_dialog(ctx.window).open()


class DocumentationCommand(_ComingSoon):
    """Documentation : pas encore disponible."""
    id, text = "help.doc", QT_TRANSLATE_NOOP("MainWindow", "Documentation")


class TutorialsCommand(_ComingSoon):
    """Tutoriels : pas encore disponible."""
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
    """Ouvre le lanceur de projets (Ctrl+Alt+O)."""
    id, text = "project.launcher", QT_TRANSLATE_NOOP("MainWindow", "Project Launcher…")
    shortcut, action = "Ctrl+Alt+O", staticmethod(project.open_launcher)


class NewProjectCommand(_WindowCommand):
    """Crée un projet (dialogue « Nouveau jeu »)."""
    id, text = "project.new", QT_TRANSLATE_NOOP("MainWindow", "New Game")
    action = staticmethod(project.new_project)


class OpenProjectCommand(_WindowCommand):
    """Ouvre le projet d'un dossier choisi (« Importer un jeu »)."""
    id, text = "project.open", QT_TRANSLATE_NOOP("MainWindow", "Import Game")
    action = staticmethod(project.open_project_folder)


class CloseProjectCommand(_WindowCommand):
    """Ferme le projet ouvert (chaque éditeur peut refuser)."""
    id, text = "project.close", QT_TRANSLATE_NOOP("MainWindow", "Close Game")
    action = staticmethod(project.close_project)

    def is_enabled(self, ctx: CommandContext) -> bool:
        """Disponible seulement avec un projet ouvert."""
        return ctx.window is not None and ctx.app.project_manager.is_open


def _preferences(window) -> None:
    from orvyx.editor.ui.dialogs.settings_dialog import OrvyxSettingsDialog
    OrvyxSettingsDialog(window.app, parent=window).exec()


def _about(window) -> None:
    from orvyx.editor.ui.dialogs.about_dialog import AboutDialog
    AboutDialog(window.app, parent=window).exec()


class PreferencesCommand(_WindowCommand):
    """Ouvre la fenêtre des préférences."""
    id, text = "app.preferences", QT_TRANSLATE_NOOP("MainWindow", "Preferences")
    action = staticmethod(_preferences)


class AboutCommand(_WindowCommand):
    """Ouvre la fenêtre « À propos »."""
    id, text = "help.about", QT_TRANSLATE_NOOP("MainWindow", "About")
    action = staticmethod(_about)


class QuitCommand(_WindowCommand):
    """Quitte l'éditeur (Ctrl+Q) ; les éditeurs peuvent annuler."""
    id, text = "app.quit", QT_TRANSLATE_NOOP("MainWindow", "Quit")
    shortcut = "Ctrl+Q"

    @staticmethod
    def action(window) -> None:
        """Ferme la fenêtre principale."""
        window.close()


BUILTIN_COMMANDS: tuple[type[Command], ...] = (
    OpenCommand, SaveCommand, SaveAsCommand, UndoCommand, RedoCommand,
    SaveAllCommand, PlayCommand, PlaySceneCommand, CheckProjectCommand, ItemsCommand, QuestsCommand,
    BuildCommand, ExportCommand,
    LauncherCommand, NewProjectCommand, OpenProjectCommand, CloseProjectCommand,
    GameSettingsCommand, PreferencesCommand, AboutCommand, DocumentationCommand,
    TutorialsCommand, QuitCommand,
)


def register_builtin(manager) -> None:
    """Enregistre toutes les commandes de base dans ``manager``."""
    for cls in BUILTIN_COMMANDS:
        manager.register(cls())
