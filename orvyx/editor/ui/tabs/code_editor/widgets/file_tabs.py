"""
Fichiers ouverts dans CodEd : ``EditorTab`` (un fichier = un éditeur) et la
barre d'onglets défilante (``TabBar``, ``TabButton``).
"""
from __future__ import annotations

import logging


from orvyx.editor.i18n import translate


from PySide6.QtWidgets import (
    QWidget, QHBoxLayout, QToolButton, QScrollArea, QLabel, QSizePolicy
)
from PySide6.QtGui import (
    QWheelEvent,
)
from PySide6.QtCore import (
    Qt, QSize, Signal
)
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor

log = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════════════════════════
#  ONGLET ÉDITEUR
# ══════════════════════════════════════════════════════════════════════════════

class EditorTab:
    """Un fichier ouvert : chemin, éditeur, encodage, langage.

    Args:
        app: l'application (réglages, thème).
        path: chemin du fichier (``__new__…`` : « Sans titre »).
        content: texte initial.
    """
    _LANG = {
        ".py": "Python",    ".js": "JavaScript", ".ts": "TypeScript",
        ".html": "HTML",    ".css": "CSS",        ".json": "JSON",
        ".md": "Markdown",  ".txt": "Text",       ".sh": "Shell",
        ".c": "C",          ".cpp": "C++",        ".h": "C/C++ Header",
        ".rs": "Rust",      ".go": "Go",          ".java": "Java",
        ".lua": "Lua",      ".xml": "XML",        ".yaml": "YAML",
        ".yml": "YAML",     ".toml": "TOML",      ".csv": "CSV",
    }

    is_image = False

    def __init__(self, app, path: str, content: str):
        self.app = app
        self.path     : str  = path
        self.modified : bool = False
        self.encoding : str  = "UTF-8"

        self.editor = CodeEditor(self.app)
        self.editor._apply_stylesheet()
        self.editor.setPlainText(content)
        self.editor.document().setModified(False)

        self.set_path_language(path)

    @classmethod
    def language_of(cls, path: str) -> str:
        """Langage d'un fichier d'après son extension (« Text » sinon)."""
        ext = ("." + path.rsplit(".", 1)[-1].lower()) if "." in path else ""
        return cls._LANG.get(ext, "Text")

    def set_path_language(self, path: str) -> None:
        """Langage affiché et réglage de l'éditeur (coloration, indentation)
        d'après le fichier ``path``."""
        lang = self.language_of(path)
        self.language: str = translate("CodEd", "Text") if lang == "Text" else lang
        self.editor.set_language(None if lang == "Text" else lang)

    @property
    def widget(self):
        """Le widget affiché dans la pile (l'éditeur de texte)."""
        return self.editor

    @property
    def title(self) -> str:
        """Nom affiché dans l'onglet (nom du fichier, ou « Sans titre »)."""
        return self.path.split("/")[-1] if self.path else translate("CodEd", "Untitled")


# ══════════════════════════════════════════════════════════════════════════════
#  BOUTON D'ONGLET
# ══════════════════════════════════════════════════════════════════════════════

class TabButton(QWidget):
    """Onglet de fichier : point « modifié », titre, bouton fermer."""

    clicked         = Signal()
    close_requested = Signal()

    def __init__(self, title: str, parent=None):
        super().__init__(parent)
        self.setObjectName("tab_btn")
        self.setFixedHeight(Metrics.TOOLBAR_HEIGHT)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        lo = QHBoxLayout(self)
        lo.setContentsMargins(Spacing.MD, 0, Spacing.XS, 0)
        lo.setSpacing(Spacing.XS)

        self._dot = QLabel("●")
        self._dot.setObjectName("tab_dot")
        self._dot.setFixedWidth(Metrics.ICON_SM)
        self._dot.hide()

        self._label = QLabel(title)
        self._label.setObjectName("tab_label")
        self._label.setMinimumWidth(60)
        self._label.setMaximumWidth(180)

        self._close_btn = QToolButton()
        self._close_btn.setObjectName("tab_close")
        self._close_btn.setAutoRaise(True)
        self._close_btn.setFixedSize(Metrics.BUTTON_XS, Metrics.BUTTON_XS)
        self._close_btn.setIconSize(QSize(Metrics.ICON_XS, Metrics.ICON_XS))
        self._close_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self._close_btn.setToolTip(translate("CodEd", "Close tab") + "  Ctrl+W")
        self._close_btn.clicked.connect(self.close_requested.emit)

        lo.addWidget(self._dot)
        lo.addWidget(self._label)
        lo.addWidget(self._close_btn)

        self._is_active = False
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Recolore l'onglet selon le thème."""
        t = ThemeManager.instance()
        self._close_btn.setIcon(t.get_icon("nav.close", "text.dim"))
        self.setStyleSheet(f"""
            QWidget#tab_btn {{
                background: {t.get_css("surface")};
                border-top: 2px solid transparent;
                border-right: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QWidget#tab_btn:hover {{ background: {t.get_css("surface.hover")}; }}
            QWidget#tab_btn[active="true"] {{
                background: {t.get_css("window.bg")};
                border-top: 2px solid {t.get_css("accent")};
            }}
            QLabel {{ background: transparent; }}
            QLabel#tab_dot {{ color: {t.get_css("text.modified")}; font-size: 10px; }}
            QLabel#tab_label {{ color: {t.get_css("text.secondary")}; }}
            QWidget#tab_btn[active="true"] QLabel#tab_label {{ color: {t.get_css("text")}; font-weight: 600; }}
            QToolButton#tab_close {{ border: none; border-radius: 3px; }}
            QToolButton#tab_close:hover {{ background: {t.get_css("surface.selected")}; }}
        """)

    def set_title(self, t: str):
        """Change le titre (largeur ajustée, entre 100 et 240 px)."""
        self._label.setText(t)
        w = self._label.fontMetrics().horizontalAdvance(t) + 60
        self.setFixedWidth(max(100, min(w, 240)))

    def set_modified(self, v: bool):
        """Affiche le point « modifié » ou non."""
        self._dot.setVisible(v)

    def set_active(self, v: bool):
        """Met l'onglet en avant (fichier affiché) ou non."""
        self._is_active = v
        self.setProperty("active", "true" if v else "false")
        for w in (self, self._label):
            w.style().unpolish(w)
            w.style().polish(w)

    def mousePressEvent(self, e):
        """Qt : clic : affiche le fichier ; clic molette : ferme l'onglet."""
        if e.button() == Qt.MouseButton.MiddleButton:   # clic molette : fermer
            self.close_requested.emit()
            return
        self.clicked.emit()
        super().mousePressEvent(e)


# ══════════════════════════════════════════════════════════════════════════════
#  BARRE D'ONGLETS SCROLLABLE
# ══════════════════════════════════════════════════════════════════════════════

class TabBar(QScrollArea):
    """Barre d'onglets des fichiers ouverts, défilante.

    Signals:
        tab_selected(int): onglet cliqué.
        tab_closed(int): fermeture demandée (croix ou clic molette).
    """
    tab_selected = Signal(int)
    tab_closed   = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("code_tab_bar")
        self.setFixedHeight(Metrics.TOOLBAR_HEIGHT + 2 * Metrics.BORDER)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setFrameShape(self.Shape.NoFrame)
        self._container = QWidget()
        self._container.setObjectName("code_tab_bar_strip")
        self._lo = QHBoxLayout(self._container)
        self._lo.setContentsMargins(0, 0, 0, 0)
        self._lo.setSpacing(0)
        self._lo.addStretch()
        self.setWidget(self._container)
        self._btns: list[TabButton] = []
        self.apply_theme()

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Recolore la barre et ses onglets."""
        t = ThemeManager.instance()
        self.setStyleSheet(f"""
            QScrollArea#code_tab_bar {{
                background: {t.get_css("surface")};
                border-bottom: {Metrics.BORDER}px solid {t.get_css("border")};
            }}
            QWidget#code_tab_bar_strip {{ background: {t.get_css("surface")}; }}
        """)
        for btn in self._btns:
            btn.apply_theme()

    def add_tab(self, title: str) -> int:
        """Ajoute un onglet ``title`` à la fin.

        Returns:
            Son index.
        """
        btn = TabButton(title)
        btn.set_title(title)
        idx = len(self._btns)
        btn.clicked.connect(lambda b=btn: self._click(self._btns.index(b)))
        btn.close_requested.connect(lambda b=btn: self.tab_closed.emit(self._btns.index(b)))
        self._btns.append(btn)
        self._lo.insertWidget(self._lo.count() - 1, btn)
        return idx

    def remove_tab(self, idx: int):
        """Retire l'onglet ``idx`` (masqué tout de suite)."""
        if 0 <= idx < len(self._btns):
            btn = self._btns.pop(idx)
            self._lo.removeWidget(btn)
            btn.hide()                       # sinon visible jusqu'à sa destruction différée
            btn.deleteLater()

    def set_active(self, idx: int):
        """Met en avant l'onglet ``idx`` et le fait défiler jusqu'à la vue."""
        for i, b in enumerate(self._btns):
            b.set_active(i == idx)
        if 0 <= idx < len(self._btns):
            self.ensureWidgetVisible(self._btns[idx])

    def set_modified(self, idx: int, v: bool):
        """Point « modifié » de l'onglet ``idx``."""
        if 0 <= idx < len(self._btns):
            self._btns[idx].set_modified(v)

    def update_title(self, idx: int, t: str):
        """Nouveau titre de l'onglet ``idx``."""
        if 0 <= idx < len(self._btns):
            self._btns[idx].set_title(t)

    def count(self) -> int:
        """Nombre d'onglets."""
        return len(self._btns)

    def _click(self, idx: int):
        self.set_active(idx)
        self.tab_selected.emit(idx)

    def wheelEvent(self, e: QWheelEvent):
        """Qt : la molette fait défiler les onglets horizontalement."""
        self.horizontalScrollBar().setValue(
            self.horizontalScrollBar().value() - e.angleDelta().y() // 2)
        e.accept()
