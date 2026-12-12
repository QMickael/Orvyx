"""
orvyx/editor/app.py

Application éditeur : crée les managers et les relie.

* ``settings`` (:class:`SettingsManager`) : source de vérité des réglages ;
* ``theme`` (:class:`ThemeManager`) : apparence ;
* ``language`` (:class:`LanguageManager`) : langue de l'interface ;
* ``project_manager`` (:class:`ProjectManager`) : projet ouvert, projets récents ;
* ``file_manager`` (:class:`FileManager`) : dialogues de fichiers communs ;
* ``session`` (:class:`SessionManager`) : état retrouvé au prochain lancement.

Un réglage modifié (dialogue des réglages, ``app.set_theme``…) passe par
``settings`` ; l'application applique le changement au manager concerné, qui
prévient l'interface. ``app.signals`` relaie ces notifications pour le code
existant.
"""
import os
from pathlib import Path

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication

from orvyx.editor.backend.file_manager import FileManager
from orvyx.editor.backend.project_manager import ProjectManager
from orvyx.editor.backend.session import SessionManager
from orvyx.editor.backend.settings import SettingsManager
from orvyx.editor.backend.shortcuts import ShortcutRegistry
from orvyx.editor.i18n.language import LanguageManager
from orvyx.editor.ui.common.theme_manager import ThemeManager

base_dir  = Path(__file__).resolve().parent
icon_path = base_dir / "assets" / "icons" / "orvyx_256.png"


def apply_ui_scale(scale: str) -> None:
    """Échelle de l'interface (réglage ``ui.scale``) : à appliquer avant de
    créer l'application Qt. « auto », ou ``QT_SCALE_FACTOR`` déjà défini dans
    l'environnement : Qt suit le système."""
    if scale and scale != "auto" and "QT_SCALE_FACTOR" not in os.environ:
        os.environ["QT_SCALE_FACTOR"] = scale


class _AppSignals(QObject):
    language_changed  = Signal(str)   # "en" | "fr"
    theme_changed      = Signal(str)  # nom qt_themes : "dracula" | "nord" | ...
    font_size_changed  = Signal(str)  # "normal" | "big" | "very_big"


class OrvyxApp:
    """Application Orvyx : l'application Qt et les services partagés par toute l'interface.

    Attributes:
        qt_app: l'application Qt (``QApplication``).
        signals: relais ``theme_changed``, ``language_changed``, ``font_size_changed``.
        settings: réglages de l'utilisateur (``SettingsManager``).
        theme: thème, polices et icônes (``ThemeManager``).
        language: langue de l'interface (``LanguageManager``).
        project_manager: projet ouvert et projets récents.
        file_manager: dialogues de fichiers (dernier dossier par type).
        session: état de l'éditeur d'un lancement à l'autre.
        commands: commandes de l'éditeur (``CommandManager``).

    Args:
        argv: arguments de la ligne de commande, transmis à Qt.
    """
    def __init__(self, argv):
        if QApplication.instance() is None:
            apply_ui_scale(SettingsManager().get("ui.scale"))   # avant de créer l'application Qt
        self.qt_app = QApplication.instance() or QApplication(argv)
        icon = QIcon(str(icon_path))
        self.qt_app.setWindowIcon(icon)
        self.qt_app.setApplicationName("orvyx")
        self.qt_app.setDesktopFileName("orvyx")
        self.signals = _AppSignals()

        self.settings = SettingsManager()
        s = self.settings
        ShortcutRegistry.instance().bind(s)          # raccourcis choisis (Préférences)

        self.theme = ThemeManager.instance()
        self.theme.set_theme(s.get("ui.theme"))
        self.theme.set_ui_font_size(s.get("ui.font_size"))
        self.theme.set_code_font(s.get("coded.font"), s.get("coded.font_size"))
        self.theme.theme_changed.connect(self.signals.theme_changed)

        self.language = LanguageManager(s.get("ui.language"))
        self.language.language_changed.connect(self.signals.language_changed)

        self.project_manager = ProjectManager(s)
        self.file_manager = FileManager(s, self.project_manager)
        self.session = SessionManager()

        # Commandes (enregistrer, annuler, lancer le jeu…) : menus, barres
        # d'outils et raccourcis passent par elles
        from orvyx.editor.commands import CommandManager, register_builtin
        self.commands = CommandManager(self)
        register_builtin(self.commands)

        s.changed.connect(self._on_setting_changed)

    def _on_setting_changed(self, key: str, value) -> None:
        """Applique un réglage modifié au manager concerné."""
        s = self.settings
        if key == "ui.theme":
            self.theme.set_theme(value)
        elif key == "ui.language":
            self.language.set_language(value)
        elif key == "ui.font_size":
            self.theme.set_ui_font_size(value)
            self.signals.font_size_changed.emit(value)
        elif key in ("coded.font", "coded.font_size"):
            self.theme.set_code_font(s.get("coded.font"), s.get("coded.font_size"))

    # ── Raccourcis (enregistrent le réglage) ──────────────────────────────

    @property
    def current_theme(self) -> str:
        """Nom qt_themes du thème courant (raccourci vers ``self.theme.name``)."""
        return self.theme.name

    def set_theme(self, theme: str):
        """Change de thème (réglage ``ui.theme`` ; toute l'interface suit)."""
        self.settings.set("ui.theme", theme)

    def set_ui_font_size(self, size_key: str):
        """Change la taille du texte de l'interface (``normal``, ``big``, ``very_big``)."""
        self.settings.set("ui.font_size", size_key)

    def set_code_font(self, family: str, size: int):
        """Police de CodEd (appliquée à chaud aux éditeurs ouverts)."""
        self.settings.update({"coded.font": family, "coded.font_size": size})

    def set_language(self, lang: str):
        """Change la langue de l'interface (``"fr"``, ``"en"``…)."""
        self.settings.set("ui.language", lang)

    def reopen_last_project(self) -> bool:
        """Rouvre le projet de la session précédente, s'il existe encore."""
        path = self.session.get("project").get("path")
        if isinstance(path, str) and path and Path(path).is_file():
            return self.project_manager.open(path)
        return False

    # ── Exec ──────────────────────────────────────────────────────────────
    def exec(self):
        """Lance la boucle d'événements Qt.

        Returns:
            Le code de sortie de l'application.
        """
        return self.qt_app.exec()
