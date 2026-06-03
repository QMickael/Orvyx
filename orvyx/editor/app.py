from pathlib import Path

from PyQt6.QtWidgets import QApplication, QStyleFactory
from PyQt6.QtCore import QObject, pyqtSignal
from PyQt6.QtGui import QIcon


from orvyx.editor.core.config import load_config
from orvyx.editor.ui.theme import apply_theme
from orvyx.editor.i18n.i18n import I18n

FONT_SIZES = {"normal": 10, "big": 13, "very_big": 16}

base_dir = Path(__file__).resolve().parent   # orvyx/editor/
icon_path = base_dir / "editor" / "assets" / "icons" / "orvyx_256.png"


class _AppSignals(QObject):
    language_changed = pyqtSignal(str)  # émet "en" ou "fr"
    theme_changed = pyqtSignal(str)  # émet "dark" ou "light"
    font_size_changed = pyqtSignal(str)  # émet "normal", "big" ou "very big"


class OrvyxApp:
    def __init__(self, argv):
        self.qt_app = QApplication(argv)
        self.qt_app.setStyle("Fusion")

        icon = QIcon(str(icon_path))
        print("Icon null:", icon.isNull())
        print("Icon path:", icon_path)
        print("Icon exists:", icon_path.exists())
        self.qt_app.setWindowIcon(icon)
        self.qt_app.setApplicationName("orvyx")
        self.qt_app.setDesktopFileName("orvyx")

        self.signals = _AppSignals()

        config = load_config()

        self.current_theme = config["theme"]
        apply_theme(self.qt_app, self.current_theme)

        self.set_ui_font_size(config.get("ui_font_size", "normal"))

        self.i18n = I18n(config["language"])  # instance partagée globalement


    def set_language(self, lang: str):
        self.i18n.set_language(lang)
        self.signals.language_changed.emit(lang)

    def set_theme(self, theme: str):
        self.current_theme = theme
        size_key = load_config().get("ui_font_size", "normal")
        apply_theme(self.qt_app, theme)
        self.signals.theme_changed.emit(theme)

    def set_ui_font_size(self, size_key: str):
        size = FONT_SIZES.get(size_key, 10)
        font = self.qt_app.font()
        font.setPointSize(size)
        self.qt_app.setFont(font)
        apply_theme(self.qt_app, self.current_theme, size_key)
        self.signals.font_size_changed.emit(size_key)

    def exec(self):
        return self.qt_app.exec()
