"""Confirmation des suppressions (réglage ``editor.confirm_delete``).

Les suppressions d'entités et de calques s'annulent (Ctrl+Z) : par défaut,
rien n'est demandé. Avec le réglage, une question les précède.

    if not confirm_delete(self, self.app, name):
        return
"""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QWidget

from orvyx.editor.i18n import translate


def confirm_delete(parent: QWidget, app, what: str) -> bool:
    """Faut-il supprimer ``what`` (nom de ce qui sera supprimé) ? Toujours vrai
    sans le réglage ``editor.confirm_delete`` ; sinon, la réponse de l'utilisateur."""
    settings = getattr(app, "settings", None)
    if settings is None or not settings.get("editor.confirm_delete"):
        return True
    answer = QMessageBox.question(
        parent, translate("Editor", "Delete"),
        translate("Editor", "Delete {what}?").format(what=what),
        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
        QMessageBox.StandardButton.No)
    return answer == QMessageBox.StandardButton.Yes
