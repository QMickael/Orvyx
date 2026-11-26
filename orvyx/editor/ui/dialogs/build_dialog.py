"""
build_dialog.py — Fenêtre « Construire le jeu » : lance ``orvyx build`` (PyInstaller)
en arrière-plan sur le projet ouvert et affiche sa sortie en direct.

L'éditeur reste utilisable pendant la construction (fenêtre non modale) ;
« Arrêter » interrompt PyInstaller.
"""
from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QProcess, QProcessEnvironment, Signal
from PySide6.QtGui import QTextCursor
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QPlainTextEdit, QPushButton, QVBoxLayout

from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.metrics import Metrics, Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager


class BuildDialog(QDialog):
    """Signaux ``started()`` et ``finished(ok)`` (pour mettre à jour les commandes)."""

    started  = Signal()
    finished = Signal(bool)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setModal(False)
        self.setMinimumSize(640, 380)
        self._root: Path | None = None
        self._process = QProcess(self)
        self._process.setProcessChannelMode(QProcess.ProcessChannelMode.MergedChannels)
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYTHONUNBUFFERED", "1")          # sortie affichée au fil de l'eau
        self._process.setProcessEnvironment(env)
        self._process.readyReadStandardOutput.connect(self._on_output)
        self._process.finished.connect(self._on_finished)
        self._process.errorOccurred.connect(self._on_error)

        lay = QVBoxLayout(self)
        lay.setSpacing(Spacing.MD)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        self.log.setObjectName("build_log")
        self.log.setFont(ThemeManager.instance().get_font("code"))
        buttons = QDialogButtonBox()
        self.stop_button = QPushButton()
        self.stop_button.clicked.connect(self.stop)
        self.close_button = buttons.addButton(QDialogButtonBox.StandardButton.Close)
        self.close_button.clicked.connect(self.hide)
        buttons.addButton(self.stop_button, QDialogButtonBox.ButtonRole.ActionRole)
        lay.addWidget(self.status)
        lay.addWidget(self.log, 1)
        lay.addWidget(buttons)
        self._apply_theme()
        ThemeManager.instance().theme_changed.connect(lambda _n: self._apply_theme())
        self._retranslate()

    # ── Construction ──────────────────────────────────────────────────────

    def is_running(self) -> bool:
        """Une construction est-elle en cours ?"""
        return self._process.state() != QProcess.ProcessState.NotRunning

    def build(self, root: str | Path) -> None:
        """Lance la construction du projet ``root`` et affiche la fenêtre."""
        if self.is_running():
            self.show()
            self.raise_()
            return
        self._root = Path(root)
        self.log.clear()
        self._set_status(translate("MainWindow", "Building “{name}”…").format(name=self._root.name))
        self.stop_button.setEnabled(True)
        self.show()
        self.raise_()
        self._process.setWorkingDirectory(str(self._root))
        self._process.start(sys.executable, ["-m", "orvyx.cli.main", "build", str(self._root)])
        self.started.emit()

    def stop(self) -> None:
        """Interrompt la construction en cours (PyInstaller est arrêté)."""
        if self.is_running():
            self._process.kill()
            self._process.waitForFinished(3000)

    # ── Sortie ────────────────────────────────────────────────────────────

    def _on_output(self) -> None:
        text = bytes(self._process.readAllStandardOutput()).decode("utf-8", "replace")
        self.log.moveCursor(QTextCursor.MoveOperation.End)
        self.log.insertPlainText(text)
        self.log.moveCursor(QTextCursor.MoveOperation.End)

    def _on_finished(self, exit_code: int, status) -> None:
        ok = status == QProcess.ExitStatus.NormalExit and exit_code == 0
        if ok:
            dist = self._root / "dist" if self._root else ""
            self._set_status(translate("MainWindow", "Build finished: {path}").format(path=dist), "success")
        elif status != QProcess.ExitStatus.NormalExit:
            self._set_status(translate("MainWindow", "Build stopped."), "warning")
        else:
            self._set_status(translate("MainWindow", "Build failed (see the messages below)."), "danger")
        self.stop_button.setEnabled(False)
        self.finished.emit(ok)

    def _on_error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._set_status(translate("MainWindow", "Could not start the build."), "danger")
            self.stop_button.setEnabled(False)
            self.finished.emit(False)

    def _set_status(self, text: str, role: str = "text") -> None:
        self._status_role = role
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {ThemeManager.instance().get_css(role)};")

    # ── Thème / langue ────────────────────────────────────────────────────

    def _apply_theme(self) -> None:
        t = ThemeManager.instance()
        self.log.setStyleSheet(f"""
            QPlainTextEdit#build_log {{
                background: {t.get_css("window.bg")}; color: {t.get_css("text")};
                border: {Metrics.BORDER}px solid {t.get_css("border")}; border-radius: {Metrics.RADIUS}px;
            }}
        """)
        if self.status.text():
            self._set_status(self.status.text(), getattr(self, "_status_role", "text"))

    def _retranslate(self) -> None:
        self.setWindowTitle(translate("MainWindow", "Build the game"))
        self.stop_button.setText(translate("MainWindow", "Stop"))

    def changeEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : retraduit la fenêtre au changement de langue."""
        from PySide6.QtCore import QEvent
        if event.type() == QEvent.Type.LanguageChange:
            self._retranslate()
        super().changeEvent(event)
