"""
terminal_panel.py — Panneau « Terminal » du bas de CodEd : plusieurs
terminaux en onglets, ouverts dans le dossier du projet avec son
environnement virtuel activé (voir :class:`TerminalView`).

Le premier terminal s'ouvre quand le panneau s'affiche ; un onglet se ferme
quand son shell se termine (``exit``). Sans ``pyte``, ou hors d'un système
POSIX, le panneau dit pourquoi le terminal manque.
"""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QLabel, QStackedWidget, QTabBar, QTabWidget, QToolButton

from orvyx.editor.backend.terminal import missing_reason
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Metrics
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Messages quand le terminal n'est pas disponible (voir :func:`missing_reason`).
MISSING = {
    "pyte": QT_TRANSLATE_NOOP(
        "CodEd", "The terminal needs the “pyte” package, which is missing.\n"
                 "Install it in Orvyx's environment:  pip install \"orvyx[terminal]\""),
    "platform": QT_TRANSLATE_NOOP(
        "CodEd", "The terminal is not available on this system yet (it needs a POSIX "
                 "pseudo-terminal: Linux or macOS)."),
}


class TerminalPanel(OrvyxDockWidget):
    """Terminaux de CodEd.

    Args:
        root_provider: dossier où ouvrir les terminaux (le projet), ``None`` :
            le dossier personnel.
    """

    def __init__(self, root_provider: Callable[[], object], parent=None) -> None:
        self._root_provider = root_provider
        self._count = 0
        #: Programme lancé par un nouveau terminal (``None`` : le shell habituel).
        self.shell: list[str] | None = None
        #: Taille du texte des terminaux (pt ; 0 : celle du code).
        self.font_size = 0
        super().__init__("coded.terminal", QT_TRANSLATE_NOOP("CodEd", "Terminal"), parent,
                         tr_context="CodEd", closable=True, floatable=True, movable=True)
        self.add_title_action("terminal.new", QT_TRANSLATE_NOOP("CodEd", "New terminal"),
                              "list.add", self.new_terminal)
        self._pages = QStackedWidget()
        self.tabs = QTabWidget()
        self.tabs.setDocumentMode(True)
        self.tabs.currentChanged.connect(lambda _i: self.current() and self.current().setFocus())
        self._message = QLabel()
        self._message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._message.setWordWrap(True)
        self._message.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        self._pages.addWidget(self.tabs)
        self._pages.addWidget(self._message)
        self.setWidget(self._pages)
        self.reason = missing_reason()
        if self.reason:
            self._pages.setCurrentWidget(self._message)
            self.title_action("terminal.new").setEnabled(False)
        self.visibilityChanged.connect(self._on_visible)
        self._retranslate()

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if hasattr(self, "tabs"):
            icon = self.theme.get_icon("nav.close", "text.dim")
            for i in range(self.tabs.count()):
                button = self.tabs.tabBar().tabButton(i, QTabBar.ButtonPosition.RightSide)
                if button is not None:
                    button.setIcon(icon)

    def _retranslate(self) -> None:
        super()._retranslate()
        if getattr(self, "reason", ""):
            self._message.setText(translate("CodEd", MISSING[self.reason]))

    # --- terminaux ------------------------------------------------------------

    def views(self) -> list:
        """Les terminaux ouverts."""
        return [self.tabs.widget(i) for i in range(self.tabs.count())]

    def current(self):
        """Le terminal affiché (``None`` : aucun)."""
        return self.tabs.currentWidget()

    def _on_visible(self, visible: bool) -> None:
        if visible and not self.reason and self.tabs.count() == 0:
            self.new_terminal()

    def folder(self) -> Path:
        """Dossier où s'ouvrent les terminaux : le projet, sinon le dossier personnel."""
        root = self._root_provider() if self._root_provider else None
        return Path(root) if root and Path(root).is_dir() else Path.home()

    def set_font_size(self, size: int) -> None:
        """Taille du texte des terminaux, ouverts comme à venir."""
        self.font_size = size
        for i in range(self.tabs.count()):
            self.tabs.widget(i).set_font_size(size)

    def new_terminal(self, argv: list[str] | None = None):
        """Ouvre un terminal de plus (``argv`` : un autre programme que le shell)."""
        if self.reason:
            return None
        from orvyx.editor.ui.tabs.code_editor.widgets.terminal_view import TerminalView
        view = TerminalView(self.folder(), argv or self.shell, self.tabs, font_size=self.font_size)
        self._count += 1
        name = Path(view._argv[0]).name or "sh"
        label = f"{name} {self._count}" if self._count > 1 else name
        index = self.tabs.addTab(view, label)
        self.tabs.setTabToolTip(index, str(view.cwd))
        view.title_changed.connect(lambda title, v=view, base=label: self._retitle(v, title or base))
        view.finished.connect(lambda _code, v=view: self._on_finished(v))
        close = QToolButton(self.tabs)
        close.setAutoRaise(True)
        close.setIconSize(QSize(Metrics.ICON_SM, Metrics.ICON_SM))
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.setIcon(ThemeManager.instance().get_icon("nav.close", "text.dim"))
        close.setToolTip(translate("CodEd", "Close the terminal"))
        close.clicked.connect(lambda _c=False, v=view: self.close_terminal(self.tabs.indexOf(v)))
        self.tabs.tabBar().setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
        self.tabs.setCurrentIndex(index)
        view.start()
        view.setFocus()
        return view

    def _retitle(self, view, title: str) -> None:
        index = self.tabs.indexOf(view)
        if index >= 0:
            self.tabs.setTabText(index, title[:40])

    def _on_finished(self, view) -> None:
        index = self.tabs.indexOf(view)
        if index >= 0:
            self.tabs.removeTab(index)
            view.deleteLater()
        if self.tabs.count() == 0:
            self.hide()

    def close_terminal(self, index: int) -> None:
        """Ferme le terminal ``index`` (son shell est arrêté)."""
        view = self.tabs.widget(index)
        if view is not None:
            view.finished.disconnect()
            view.close_session()
            self.tabs.removeTab(index)
            view.deleteLater()
        if self.tabs.count() == 0:
            self.hide()

    def shutdown(self) -> None:
        """Arrête tous les shells (fermeture de l'éditeur)."""
        for view in self.views():
            try:
                view.finished.disconnect()
            except (RuntimeError, TypeError):
                pass
            view.close_session()

