"""
orvyx/editor/ui/common/fonts.py
═══════════════════════════════
Point d'entrée unique des polices de l'éditeur, désignées par rôle :

=============  ===============================================
``ui``         texte d'interface (taille réglée par l'utilisateur)
``ui.small``   libellés secondaires, en-têtes de panneau
``ui.bold``    texte d'interface en gras
``title``      titres de dialogue
``code``       éditeur de code (police et taille des réglages CodEd)
=============  ===============================================

    fonts = ThemeManager.instance().fonts
    widget.setFont(fonts.get("code"))
    fonts.changed.connect(lambda: widget.setFont(fonts.get("code")))
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

#: Taille de la police d'interface (pt) selon le réglage « Taille du texte ».
UI_FONT_SIZES: dict[str, int] = {"normal": 10, "big": 13, "very_big": 16}

FONT_ROLES = ("ui", "ui.small", "ui.bold", "title", "code")

DEFAULT_CODE_FAMILY = "Monospace"
DEFAULT_CODE_SIZE = 11


class FontProvider(QObject):
    """Polices par rôle. Émet :attr:`changed` quand un réglage change."""

    changed = Signal()

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self._ui_size = UI_FONT_SIZES["normal"]
        self._code_family = DEFAULT_CODE_FAMILY
        self._code_size = DEFAULT_CODE_SIZE

    @property
    def ui_size(self) -> int:
        """Taille (pt) du texte de l'interface."""
        return self._ui_size

    def get(self, role: str = "ui") -> QFont:
        """Police d'un rôle (une copie : la modifier ne change rien ailleurs)."""
        if role == "code":
            f = QFont(self._code_family, self._code_size)
            f.setStyleHint(QFont.StyleHint.TypeWriter)
            f.setFixedPitch(True)
            return f
        if role not in FONT_ROLES:
            raise KeyError(f"rôle de police inconnu : {role!r} (voir FONT_ROLES)")
        f = QFont(QApplication.font()) if QApplication.instance() else QFont()
        f.setPointSize(self._ui_size)
        if role == "ui.small":
            f.setPointSize(max(7, self._ui_size - 2))
        elif role == "ui.bold":
            f.setBold(True)
        elif role == "title":
            f.setPointSize(self._ui_size + 3)
            f.setBold(True)
        return f

    def set_ui_size(self, size_key: str) -> int:
        """Règle la police d'interface (``"normal"``, ``"big"``, ``"very_big"``)
        et l'applique à toute l'application. Renvoie la taille en points."""
        self._ui_size = UI_FONT_SIZES.get(size_key, UI_FONT_SIZES["normal"])
        app = QApplication.instance()
        if app is not None:
            font = app.font()
            font.setPointSize(self._ui_size)
            app.setFont(font)
        self.changed.emit()
        return self._ui_size

    def set_code_font(self, family: str | None, size: int | None) -> None:
        """Police de l'éditeur de code (réglages CodEd). ``None`` : valeur par défaut."""
        self._code_family = family or DEFAULT_CODE_FAMILY
        self._code_size = int(size) if size else DEFAULT_CODE_SIZE
        self.changed.emit()
