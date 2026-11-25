"""Choix de la langue de l'éditeur : installe les traducteurs Qt correspondants."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QCoreApplication, QLibraryInfo, QLocale, QTranslator

TRANSLATIONS_DIR = Path(__file__).resolve().parent

# Langues proposées dans les réglages. L'anglais est la langue source : pas de fichier.
LANGUAGES = {"en": "English", "fr": "Français"}
SOURCE_LANGUAGE = "en"


class I18n:
    """Langue courante de l'éditeur.

    Installe deux traducteurs dans l'application :
      * ``orvyx_<lang>.qm`` : les textes d'Orvyx ;
      * ``qtbase_<lang>.qm`` (fourni par PySide6) : les textes de Qt lui-même
        (boutons standard Enregistrer / Annuler, menus contextuels…).

    Après :meth:`set_language`, l'application émet ``language_changed`` et chaque
    widget réécrit ses textes avec ``translate()``.
    """

    def __init__(self, lang: str = SOURCE_LANGUAGE):
        self._translators: list[QTranslator] = []
        self.language = SOURCE_LANGUAGE
        self.set_language(lang)

    def set_language(self, lang: str) -> None:
        app = QCoreApplication.instance()
        for tr in self._translators:
            app.removeTranslator(tr)
        self._translators.clear()

        self.language = lang if lang in LANGUAGES else SOURCE_LANGUAGE
        QLocale.setDefault(QLocale(self.language))
        if self.language == SOURCE_LANGUAGE:
            return

        qt_dir = QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)
        for name, folder in ((f"qtbase_{self.language}", qt_dir),
                             (f"orvyx_{self.language}", str(TRANSLATIONS_DIR))):
            tr = QTranslator()
            if tr.load(name, folder):
                app.installTranslator(tr)
                self._translators.append(tr)
