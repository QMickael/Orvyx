"""
orvyx/editor/i18n/language.py
═════════════════════════════
Langue de l'interface : installe les traducteurs Qt correspondants.

    language = app.language
    language.set_language("fr")          # retraduit toute l'interface
    language.language_changed.connect(...)

Installer un ``QTranslator`` envoie l'événement ``LanguageChange`` à chaque
widget : les composants du Design System se retraduisent seuls ; les autres
écoutent :attr:`LanguageManager.language_changed` (relayé par
``app.signals.language_changed``).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QObject, QTranslator, Signal

TRANSLATIONS_DIR = Path(__file__).resolve().parent

#: Langues proposées dans les réglages. L'anglais est la langue source : pas de fichier.
LANGUAGES = {"en": "English", "fr": "Français", "de": "Deutsch", "es": "Español", "it": "Italiano"}
SOURCE_LANGUAGE = "en"

#: Traducteurs installés dans l'application. Global : les traducteurs Qt le
#: sont aussi, et une seule langue est active à la fois (le dernier
#: LanguageManager à choisir l'emporte, sans laisser ceux d'un autre).
_installed: list[QTranslator] = []


class LanguageManager(QObject):
    """Langue courante de l'éditeur.

    Installe deux traducteurs dans l'application :
      * ``orvyx_<lang>.qm`` : les textes d'Orvyx ;
      * ``qtbase_<lang>.qm`` (fourni par PySide6) : les textes de Qt lui-même
        (boutons standard Enregistrer / Annuler, menus contextuels…).

    Une langue inconnue retombe sur l'anglais.
    """

    language_changed = Signal(str)

    def __init__(self, lang: str = SOURCE_LANGUAGE, parent: QObject | None = None):
        super().__init__(parent)
        self._language = SOURCE_LANGUAGE
        self._install(lang)

    @property
    def language(self) -> str:
        """Code de la langue active (``"fr"``, ``"en"``…)."""
        return self._language

    @staticmethod
    def available() -> dict[str, str]:
        """``{code: nom affiché}`` des langues proposées."""
        return dict(LANGUAGES)

    def set_language(self, lang: str) -> str:
        """Change la langue, émet :attr:`language_changed`. Renvoie le code retenu."""
        self._install(lang)
        self.language_changed.emit(self._language)
        return self._language

    def _install(self, lang: str) -> None:
        app = QCoreApplication.instance()
        for tr in _installed:
            app.removeTranslator(tr)
        _installed.clear()

        self._language = lang if lang in LANGUAGES else SOURCE_LANGUAGE
        QLocale.setDefault(QLocale(self._language))
        if self._language == SOURCE_LANGUAGE:
            return

        qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        for name, folder in ((f"qtbase_{self._language}", qt_dir),
                             (f"orvyx_{self._language}", str(TRANSLATIONS_DIR))):
            tr = QTranslator()
            if tr.load(name, folder):
                app.installTranslator(tr)
                _installed.append(tr)
