from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
import qt_themes
from orvyx.editor.backend.config import load_config
from orvyx.editor.i18n.i18n import I18n

FONT_SIZES = {"normal": 10, "big": 13, "very_big": 16}

base_dir  = Path(__file__).resolve().parent
icon_path = base_dir / "assets" / "icons" / "orvyx_256.png"

# Mapping nom interne → nom qt_themes
# qt_themes n'a pas de thème "auto" ; on retombe sur "dark" dans ce cas.
_THEME_MAP = {
    "dark":  "dracula",       # accent violet/rose proche du violet Orvyx
    "light": "github_light",
    "auto":  "dracula",
}


class _AppSignals(QObject):
    language_changed  = Signal(str)   # "en" | "fr"
    theme_changed      = Signal(str)  # "dark" | "light" | "auto"
    font_size_changed  = Signal(str)  # "normal" | "big" | "very_big"


class OrvyxApp:
    def __init__(self, argv):
        self.qt_app = QApplication(argv)
        icon = QIcon(str(icon_path))
        self.qt_app.setWindowIcon(icon)
        self.qt_app.setApplicationName("orvyx")
        self.qt_app.setDesktopFileName("orvyx")
        self.signals = _AppSignals()

        config = load_config()
        self.current_theme = config.get("theme", "dark")
        self._apply_qt_theme(self.current_theme)
        self.set_ui_font_size(config.get("ui_font_size", "normal"))
        self.i18n = I18n(config["language"])

    # ── Thème ─────────────────────────────────────────────────────────────
    def _apply_qt_theme(self, theme: str):
        qt_theme = _THEME_MAP.get(theme, "dracula")
        qt_themes.set_theme(qt_theme)

    def set_theme(self, theme: str):
        self.current_theme = theme
        self._apply_qt_theme(theme)
        self.signals.theme_changed.emit(theme)

    # ── Police ────────────────────────────────────────────────────────────
    def set_ui_font_size(self, size_key: str):
        size = FONT_SIZES.get(size_key, 10)
        font = self.qt_app.font()
        font.setPointSize(size)
        self.qt_app.setFont(font)
        self.signals.font_size_changed.emit(size_key)

    # ── Langue ────────────────────────────────────────────────────────────
    def set_language(self, lang: str):
        self.i18n.set_language(lang)
        self.signals.language_changed.emit(lang)

    # ── Exec ──────────────────────────────────────────────────────────────
    def exec(self):
        return self.qt_app.exec()