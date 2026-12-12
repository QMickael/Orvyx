"""Point d'entrée de l'éditeur (commande ``orvyx-editor`` / ``orvyx open``)."""

import sys
from pathlib import Path

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QDialog

from orvyx.editor.app import OrvyxApp
from orvyx.editor.ui.launcher import ProjectLauncher
from orvyx.editor.ui.main_window import MainWindow
from orvyx.editor.ui.update_notice import start_update_check

ICON_PATH = Path(__file__).parent / "assets" / "icons" / "orvyx_256.png"

app = None

def main():
    """Démarre l'éditeur : lanceur de projets (ou dernier projet), puis fenêtre principale."""
    global app
    app = OrvyxApp(sys.argv)
    icon = QIcon(str(ICON_PATH))
    app.qt_app.setWindowIcon(icon)

    # Lanceur de projets d'abord : l'éditeur ne se construit qu'une fois le
    # projet choisi (fermer le lanceur quitte Orvyx, comme Godot).
    # Sans lanceur : on reprend le projet de la session précédente.
    if app.settings.get("ui.show_launcher"):
        if ProjectLauncher(app, startup=True).exec() != QDialog.DialogCode.Accepted:
            return
    else:
        app.reopen_last_project()

    window = MainWindow(app)
    window.setWindowIcon(icon)
    window.show()
    start_update_check(app, window)          # si coché dans les Préférences (non par défaut)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
