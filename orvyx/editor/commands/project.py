"""
orvyx/editor/commands/project.py

Actions sur le projet, utilisées par les commandes de la fenêtre : créer,
choisir dans le lanceur, ouvrir un dossier, fermer. Avant de quitter le
projet courant, chaque éditeur peut refuser (document non enregistré).
"""
from __future__ import annotations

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
