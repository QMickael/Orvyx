"""
orvyx/editor/ui/tabs/code_editor/commands/format.py

Formatage d'un fichier avec ruff (``python -m ruff format``, interpréteur
courant : pas besoin de ruff dans le PATH). Le fichier reformaté est relu
dans l'éditeur, curseur conservé.
"""
from __future__ import annotations

import logging
import sys
from typing import TYPE_CHECKING

import shiboken6
from PySide6.QtCore import QObject, QProcess

if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.code_editor.widgets.file_tabs import EditorTab

log = logging.getLogger(__name__)


class RuffFormatter(QObject):
    """Un formatage à la fois ; ``stop()`` l'interrompt (fermeture de CodEd)."""

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.process: QProcess | None = None

    def is_running(self) -> bool:
        """Un formatage est-il en cours ?"""
        return (self.process is not None and shiboken6.isValid(self.process)
                and self.process.state() != QProcess.ProcessState.NotRunning)

    def format(self, tab: "EditorTab") -> None:
        """Formate le fichier de ``tab`` (enregistré), puis le recharge."""
        if self.is_running() or not tab.path or tab.path.startswith("__new__"):
            return
        self.process = QProcess(self)
        self.process.finished.connect(lambda *_: self._on_finished(tab))
        self.process.start(sys.executable, ["-m", "ruff", "format", tab.path])

    def stop(self) -> None:
        """Interrompt un formatage en cours (sinon : processus orphelin et
        retour visant un onglet détruit)."""
        if self.is_running():
            self.process.finished.disconnect()
            self.process.kill()
            self.process.waitForFinished(1000)

    def _on_finished(self, tab: "EditorTab") -> None:
        # Onglet (ou CodEd) fermé pendant le formatage : plus rien à recharger
        if not (shiboken6.isValid(self) and shiboken6.isValid(self.process)
                and shiboken6.isValid(tab.editor)):
            return
        if self.process.exitStatus() != QProcess.ExitStatus.NormalExit:
            return
        if self.process.exitCode() != 0:
            err = bytes(self.process.readAllStandardError()).decode()
            log.warning("ruff format a échoué (%s) : %s", tab.path, err)
            return
        try:
            with open(tab.path, "r", encoding="utf-8") as f:
                content = f.read()
            cursor_pos = tab.editor.textCursor().position()
            tab.editor.blockSignals(True)
            tab.editor.setPlainText(content)
            tab.editor.blockSignals(False)
            cursor = tab.editor.textCursor()
            cursor.setPosition(min(cursor_pos, len(content)))
            tab.editor.setTextCursor(cursor)
            tab.editor.document().setModified(False)
        except Exception as e:
            log.warning("Fichier formaté illisible (%s) : %s", tab.path, e)
