"""
orvyx/editor/commands/project.py

Actions sur le projet, utilisées par les commandes de la fenêtre : créer,
choisir dans le lanceur, ouvrir un dossier, fermer. Avant de quitter le
projet courant, chaque éditeur peut refuser (document non enregistré).
Aussi : ouvrir un problème de la vérification du projet dans son éditeur.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QMessageBox

from orvyx.editor.i18n import translate


def can_leave_project(window) -> bool:
    """Chaque éditeur peut empêcher de quitter le projet courant (scène non
    enregistrée…). Toujours vrai si aucun projet n'est ouvert."""
    if not window.app.project_manager.is_open:
        return True
    return all(tab.can_leave_project() for tab in window.editor_tabs)


def new_project(window) -> None:
    """Dialogue « Nouveau jeu », puis création et ouverture du projet."""
    from orvyx.editor.ui.dialogs.new_game_dialog import NewGameDialog
    dialog = NewGameDialog(window.app, window)
    if not dialog.exec() or not can_leave_project(window):
        return
    try:
        window.app.project_manager.create(**dialog.values())
    except (OSError, ValueError) as e:
        QMessageBox.critical(
            window, translate("MainWindow", "Error"),
            translate("ProjectLauncher", "Could not create the project:\n{error}").format(error=e))


def open_launcher(window) -> None:
    """Lanceur de projets : choisir un autre projet."""
    from orvyx.editor.ui.launcher import ProjectLauncher
    if can_leave_project(window):
        ProjectLauncher(window.app, window).exec()


def open_project_folder(window) -> None:
    """Ouvre le projet d'un dossier choisi (« Importer un jeu »)."""
    folder = window.app.file_manager.choose_dir(
        window, translate("MainWindow", "Select project folder"), kind="project")
    if folder and can_leave_project(window) and not window.app.project_manager.open(folder):
        QMessageBox.warning(window, translate("MainWindow", "Error"),
                            translate("MainWindow", "No .orvyx file found in this folder."))


def close_project(window) -> None:
    """Ferme le projet ouvert, si chaque éditeur l'accepte."""
    if window.app.project_manager.is_open and can_leave_project(window):
        window.app.project_manager.close()


def check_dialog(window):
    """Fenêtre « Vérifier le projet » de ``window`` (créée à la première
    demande ; son double-clic ouvre le problème, voir :func:`reveal_problem`)."""
    dialog = getattr(window, "check_dialog", None)
    if dialog is None:
        from orvyx.editor.ui.dialogs.check_dialog import CheckDialog
        dialog = window.check_dialog = CheckDialog(window)
        dialog.reveal_requested.connect(lambda problem: reveal_problem(window, problem))
    return dialog


def items_dialog(window):
    """Fenêtre « Objets du jeu » de ``window`` (créée à la première demande)."""
    dialog = getattr(window, "items_dialog", None)
    if dialog is None:
        from orvyx.editor.ui.dialogs.items_dialog import ItemsDialog
        dialog = window.items_dialog = ItemsDialog(window.app, window)
    return dialog


def quests_dialog(window):
    """Fenêtre « Quêtes du jeu » de ``window`` (créée à la première demande)."""
    dialog = getattr(window, "quests_dialog", None)
    if dialog is None:
        from orvyx.editor.ui.dialogs.quests_dialog import QuestsDialog
        dialog = window.quests_dialog = QuestsDialog(window.app, window)
    return dialog


def game_settings_dialog(window):
    """Fenêtre « Paramètres du jeu » de ``window`` (créée à la première demande)."""
    dialog = getattr(window, "game_settings_dialog", None)
    if dialog is None:
        from orvyx.editor.ui.dialogs.game_settings_dialog import GameSettingsDialog
        dialog = window.game_settings_dialog = GameSettingsDialog(window.app, window)
    return dialog


def reveal_problem(window, problem) -> bool:
    """Ouvre le fichier d'un problème de la vérification du projet dans son
    éditeur, au bon endroit (voir :class:`orvyx.core.checks.Problem`)."""
    root = window.app.project_manager.root
    if root is None:
        return False
    path = root / problem.file
    tab = editor_for(window, path)
    if tab is None or not tab.reveal(path, tuple(problem.ref)):
        return False
    window.tab_bar.setCurrentIndex(window.stack.indexOf(tab))
    return True


def reveal_location(window, path: Path, line: int) -> bool:
    """Ouvre ``path`` à la ligne ``line`` : un script dans CodEd ; un autre
    fichier dans son éditeur s'il sait aller à une ligne, sinon dans CodEd."""
    tab = editor_for(window, path)
    if tab is None:
        return False
    if tab is not window.code_editor_tab and not tab.reveal(path, ("line", line)):
        tab = window.code_editor_tab
    if tab is window.code_editor_tab:
        tab.reveal(path, ("line", line))
    window.tab_bar.setCurrentIndex(window.stack.indexOf(tab))
    return True


def editor_for(window, path: Path):
    """Éditeur qui ouvre ``path`` : scène, carte, langue, menu, graphe ; sinon CodEd
    (``None`` : le fichier n'existe pas)."""
    suffix, folder = path.suffix.lower(), path.parent.name
    if suffix == ".scene":
        return window.scene_editor_tab
    if suffix in (".tmj", ".omap") or (suffix == ".json" and folder == "maps"):
        return window.tilemap_editor_tab
    if suffix == ".json" and folder == "lang":
        return window.language_editor_tab
    if suffix == ".json" and folder == "menus":
        return window.screen_editor_tab
    if suffix == ".graph":
        return window.logic_editor_tab
    return window.code_editor_tab if path.is_file() else None
