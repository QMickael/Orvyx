"""
orvyx/editor/ui/tabs/base.py

Interface commune des 4 sous-éditeurs (SceneEd, TileMapEd, SpritEd, CodEd).

``MainWindow`` ne manipule les onglets qu'à travers ces méthodes : pas de
``hasattr`` ni d'appel spécifique à un éditeur.
"""
from __future__ import annotations

from PySide6.QtWidgets import QWidget


class BaseEditorTab(QWidget):
    """Onglet d'éditeur intégré à la fenêtre principale.

    Le constructeur abonne l'onglet aux signaux globaux de l'application :
    ``theme_changed`` → :meth:`apply_theme`, ``language_changed`` → :meth:`retranslate`.
    Les sous-classes surchargent seulement les méthodes dont elles ont besoin.
    """

    def __init__(self, app, parent: QWidget | None = None):
        super().__init__(parent)
        self.app  = app
        self.i18n = app.i18n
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

    def save_session(self) -> None:
        """Mémorise l'état à restaurer au prochain lancement (fichiers ouverts…)."""

    def shutdown(self) -> None:
        """Libère les ressources (processus, fichiers) : dernier appel avant de quitter."""
