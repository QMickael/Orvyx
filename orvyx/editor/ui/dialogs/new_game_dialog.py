"""
orvyx/editor/ui/dialogs/new_game_dialog.py

Menu Jeu → Nouveau jeu : le formulaire de création du lanceur de projets
(:class:`ProjectForm`) dans une boîte de dialogue.
"""
from __future__ import annotations

from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.launcher.project_form import ProjectForm


class NewGameDialog(QDialog):
    """Accepté seulement si le formulaire est valide ; :meth:`values` donne
    alors les arguments de ``ProjectManager.create``."""

    def __init__(self, app, parent=None):
        super().__init__(parent)
        self.setWindowTitle(translate("ProjectLauncher", "New project"))
        self.setMinimumWidth(640)

        layout = QVBoxLayout(self)
        layout.setSpacing(Spacing.LG)
        self.form = ProjectForm(app)
        layout.addWidget(self.form)

        self.error_label = QLabel()
        self.error_label.setWordWrap(True)
        self.error_label.setStyleSheet(f"color: {app.theme.get_css('danger')};")
        self.error_label.hide()
        layout.addWidget(self.error_label)
        self.form.changed.connect(self.error_label.hide)

        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok |
                                   QDialogButtonBox.StandardButton.Cancel)
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText(
            translate("ProjectLauncher", "Create and open"))
        buttons.accepted.connect(self._on_create)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def show_error(self, text: str) -> None:
        """Affiche ``text`` sous le formulaire (nom invalide, dossier existant…)."""
        self.error_label.setText(text)
        self.error_label.show()

    def _on_create(self) -> None:
        error = self.form.error()
        if error:
            self.show_error(error)
            self.form.focus_error()
            return
        self.accept()

    def values(self) -> dict:
        """Valeurs saisies, prêtes pour ``ProjectManager.create(**values)``."""
        return self.form.values()
