"""
check_dialog.py — Fenêtre « Vérifier le projet » : liste les problèmes trouvés
par :func:`orvyx.core.checks.check_project` (scène absente, image manquante,
dialogue inconnu…).

Fenêtre non modale : on corrige dans les éditeurs, puis « Vérifier de
nouveau ». Un double-clic sur un problème demande d'ouvrir son fichier au bon
endroit (signal :attr:`CheckDialog.reveal_requested`).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QAbstractItemView, QDialog, QDialogButtonBox, QHeaderView, QLabel, QPushButton,
    QTreeWidget, QTreeWidgetItem, QVBoxLayout,
)

from orvyx.core.checks import Problem, check_project, count
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager

# Colonnes du tableau.
COL_PROBLEM, COL_FILE, COL_WHERE = range(3)


class CheckDialog(QDialog):
    """Résultats de la vérification du projet.

    Signals:
        reveal_requested(object): un problème (:class:`~orvyx.core.checks.Problem`)
            a été double-cliqué : ouvrir son fichier.
    """

    reveal_requested = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModal(False)
        self.setMinimumSize(760, 400)
        self.resize(1040, 460)
        self._root: Path | None = None
        self.problems: list[Problem] = []

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.MD)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.tree = QTreeWidget()
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setColumnCount(3)
        header = self.tree.header()
        header.setSectionResizeMode(COL_PROBLEM, QHeaderView.ResizeMode.Stretch)
        header.setSectionResizeMode(COL_FILE, QHeaderView.ResizeMode.ResizeToContents)
        header.setSectionResizeMode(COL_WHERE, QHeaderView.ResizeMode.ResizeToContents)
        header.setStretchLastSection(False)
        self.tree.itemActivated.connect(self._on_activated)
        buttons = QDialogButtonBox()
        self.again_button = QPushButton()
        self.again_button.clicked.connect(self.run)
        buttons.addButton(self.again_button, QDialogButtonBox.ButtonRole.ActionRole)
        self.close_button = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self.close_button.clicked.connect(self.hide)
        lay.addWidget(self.status)
        lay.addWidget(self.tree, 1)
        lay.addWidget(buttons)
        ThemeManager.instance().theme_changed.connect(self._on_theme_changed)
        self._retranslate()

    # ── Vérification ──────────────────────────────────────────────────────

    def check(self, root: str | Path) -> list[Problem]:
        """Vérifie le projet ``root`` et affiche la fenêtre."""
        self._root = Path(root)
        problems = self.run()
        self.show()
        self.raise_()
        return problems

    def run(self) -> list[Problem]:
        """Vérifie (de nouveau) le projet et remplit la liste."""
        if self._root is None:
            return []
        try:
            self.problems = check_project(self._root)
        except FileNotFoundError:
            self.problems = []
        self._fill()
        return self.problems

    def _fill(self) -> None:
        theme = ThemeManager.instance()
        self.tree.clear()
        for problem in self.problems:
            item = QTreeWidgetItem([problem.message, problem.file, problem.where])
            role = "danger" if problem.is_error else "warning"
            icon = "check.error" if problem.is_error else "check.warning"
            item.setIcon(COL_PROBLEM, theme.get_icon(icon, role))
            item.setToolTip(COL_PROBLEM, problem.message)
            item.setToolTip(COL_WHERE, problem.where)
            item.setData(COL_PROBLEM, Qt.ItemDataRole.UserRole, problem)
            self.tree.addTopLevelItem(item)
        errors, warnings = count(self.problems)
        if not self.problems:
            text, role = translate("MainWindow", "No problem found."), "success"
        else:
            text = translate("MainWindow", "{errors} error(s), {warnings} warning(s). "
                                           "Double-click a problem to open it.").format(
                errors=errors, warnings=warnings)
            role = "danger" if errors else "warning"
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {theme.get_css(role)};")

    def _on_theme_changed(self, _name: str) -> None:
        self._fill()

    def _on_activated(self, item: QTreeWidgetItem, _column: int) -> None:
        problem = item.data(COL_PROBLEM, Qt.ItemDataRole.UserRole)
        if problem is not None:
            self.reveal_requested.emit(problem)

    # ── Langue ────────────────────────────────────────────────────────────

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("MainWindow", "Check the project"))
        self.again_button.setText(translate("MainWindow", "Check again"))
        self.tree.setHeaderLabels([translate("MainWindow", "Problem"),
                                   translate("MainWindow", "File"),
                                   translate("MainWindow", "Where")])
        if self._root is not None:
            self._fill()

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit la fenêtre au changement de langue."""
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
