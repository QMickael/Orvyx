from pathlib import Path
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QIcon
from orvyx.editor.backend.config import load_config
from orvyx.editor.i18n.i18n import I18n
from orvyx.editor.ui.common.theme_manager import ThemeManager

base_dir  = Path(__file__).resolve().parent
icon_path = base_dir / "assets" / "icons" / "orvyx_256.png"

class _AppSignals(QObject):
    language_changed  = Signal(str)   # "en" | "fr"
    theme_changed      = Signal(str)  # nom qt_themes : "dracula" | "nord" | ...
    font_size_changed  = Signal(str)  # "normal" | "big" | "very_big"


class OrvyxApp:
    def __init__(self, argv):
        self.qt_app = QApplication.instance() or QApplication(argv)
        icon = QIcon(str(icon_path))
        self.qt_app.setWindowIcon(icon)
        self.qt_app.setApplicationName("orvyx")
        self.qt_app.setDesktopFileName("orvyx")
        self.signals = _AppSignals()

        config = load_config()
        # Apparence : ThemeManager est la source de vérité ; ses signaux sont
        # relayés par app.signals, que les éditeurs écoutent déjà.
        self.theme = ThemeManager.instance()
        self.theme.set_theme(config.get("theme", "dracula"))
        self.theme.set_code_font(config.get("codEd_font", "Monospace"),
                                 config.get("codEd_font_size", 11))
        self.theme.theme_changed.connect(self.signals.theme_changed)
        self.set_ui_font_size(config.get("ui_font_size", "normal"))
        self.i18n = I18n(config["language"])

    # ── Thème ─────────────────────────────────────────────────────────────
    @property
    def current_theme(self) -> str:
        """Nom qt_themes du thème courant (raccourci vers ``self.theme.name``)."""
        return self.theme.name

    def set_theme(self, theme: str):
        self.theme.set_theme(theme)   # émet theme_changed (relayé par app.signals)

    # ── Police ────────────────────────────────────────────────────────────
    def set_code_font(self, family: str, size: int):
        """Police de CodEd (appliquée à chaud aux éditeurs ouverts)."""
        self.theme.set_code_font(family, size)

    def set_ui_font_size(self, size_key: str):
        self.theme.set_ui_font_size(size_key)
        self.signals.font_size_changed.emit(size_key)

    # ── Langue ────────────────────────────────────────────────────────────
    def set_language(self, lang: str):
        self.i18n.set_language(lang)
        self.signals.language_changed.emit(lang)

    # ── Exec ──────────────────────────────────────────────────────────────
    def exec(self):
        return self.qt_app.exec()