"""
orvyx/editor/ui/tabs/base.py

Interface commune des 4 sous-éditeurs (SceneEd, TileMapEd, SpritEd, CodEd).

``MainWindow`` ne manipule les onglets qu'à travers ces méthodes : pas de
``hasattr`` ni d'appel spécifique à un éditeur.
"""
from __future__ import annotations

from PySide6.QtWidgets import QMessageBox, QSplitter, QWidget

from orvyx.editor.backend.session import decode_bytes, encode_bytes
from orvyx.editor.i18n import translate


class BaseEditorTab(QWidget):
    """Onglet d'éditeur intégré à la fenêtre principale.

    Le constructeur abonne l'onglet aux signaux globaux de l'application :
    ``theme_changed`` → :meth:`apply_theme`, ``language_changed`` → :meth:`retranslate`.
    Les sous-classes surchargent seulement les méthodes dont elles ont besoin.
    """

    def __init__(self, app, parent: QWidget | None = None):
        super().__init__(parent)
        self.app  = app
        app.signals.theme_changed.connect(self.apply_theme)
        app.signals.language_changed.connect(self.retranslate)

    # ── Réactions aux réglages globaux ────────────────────────────────────

    def apply_theme(self, theme_name: str) -> None:
        """Le thème de l'application a changé (nom qt_themes, ex. ``"nord"``)."""

    def retranslate(self, lang: str) -> None:
        """La langue de l'interface a changé (``"fr"``, ``"en"``…)."""

    # ── Fermeture de l'application ────────────────────────────────────────

    def can_close(self) -> bool:
        """Appelé avant de quitter. Renvoie ``False`` pour annuler la fermeture
        (ex. l'utilisateur annule l'enregistrement d'un fichier modifié)."""
        return True

    def can_leave_project(self) -> bool:
        """Appelé avant de fermer ou de changer de projet. Renvoie ``False``
        pour l'empêcher (document du projet non enregistré…)."""
        return True

    # ── Session (fermer / rouvrir l'éditeur) ──────────────────────────────

    #: Nom de la section de session (``"editors.<session_key>"``).
    session_key: str = ""

    def session_splitters(self) -> list[QSplitter]:
        """Séparateurs dont la position est retenue d'une session à l'autre."""
        return []

    def session_state(self) -> dict:
        """État à retrouver au prochain lancement (JSON). Les sous-classes
        complètent le dictionnaire renvoyé par ``super()``."""
        return {"splitters": [encode_bytes(s.saveState()) for s in self.session_splitters()]}

    def restore_session_state(self, state: dict) -> None:
        """Réapplique :meth:`session_state`. Tolérant : une valeur absente,
        invalide ou un fichier disparu sont ignorés."""
        saved = state.get("splitters")
        if isinstance(saved, list):
            for splitter, data in zip(self.session_splitters(), saved):
                splitter.restoreState(decode_bytes(data))

    # ── Commandes standard (voir orvyx.editor.commands) ───────────────────
    # Ouvrir, enregistrer, annuler, rétablir : les commandes « file.open »,
    # « file.save », « edit.undo », « edit.redo » et « app.save_all » passent
    # par ces méthodes, quel que soit l'endroit d'où elles sont déclenchées.

    def open_document(self) -> None:
        """Ouvre un document dans l'éditeur (dialogue de fichier)."""

    def save_document(self) -> None:
        """Enregistre le document affiché."""

    def has_unsaved_changes(self) -> bool:
        """Au moins un document de l'éditeur a des modifications non enregistrées."""
        return False

    def save_all_documents(self) -> bool:
        """Enregistre tous les documents modifiés de l'éditeur. ``False`` si
        l'utilisateur annule (dialogue « Enregistrer sous » fermé…)."""
        if self.has_unsaved_changes():
            self.save_document()
        return not self.has_unsaved_changes()

    def undo_edit(self) -> None:
        """Annule la dernière modification du document affiché."""

    def redo_edit(self) -> None:
        """Rétablit la dernière modification annulée."""

    # ── Modifications non enregistrées ────────────────────────────────────

    def ask_save_changes(self, name: str) -> str:
        """Demande quoi faire d'un document modifié.

        Renvoie ``"save"``, ``"discard"`` ou ``"cancel"``.
        """
        box = QMessageBox(self)
        box.setIcon(QMessageBox.Icon.Warning)
        box.setWindowTitle(translate("Editor", "Unsaved changes"))
        box.setText(translate("Editor", "“{name}” has unsaved changes.").format(name=name))
        box.setInformativeText(translate("Editor", "Save them before continuing?"))
        save = box.addButton(translate("Editor", "Save"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(translate("Editor", "Discard"), QMessageBox.ButtonRole.DestructiveRole)
        cancel = box.addButton(translate("Editor", "Cancel"), QMessageBox.ButtonRole.RejectRole)
        box.setDefaultButton(save)
        box.exec()
        clicked = box.clickedButton()
        if clicked is save:
            return "save"
        if clicked is cancel or clicked is None:
            return "cancel"
        return "discard"

    def shutdown(self) -> None:
        """Libère les ressources (processus, fichiers) : dernier appel avant de quitter."""
