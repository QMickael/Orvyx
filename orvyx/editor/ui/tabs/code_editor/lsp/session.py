"""
orvyx/editor/ui/tabs/code_editor/lsp/session.py

``LspSession`` : le serveur pyright d'un dossier de travail, vu par CodEd.

Démarre et arrête le client (``LspClient``), lui signale les fichiers Python
ouverts, modifiés (avec un délai, pour ne pas envoyer chaque frappe) et
fermés, et renvoie ses réponses à l'éditeur qui les a demandées
(complétion, survol, diagnostics, aller à la définition).

L'onglet fournit les fichiers ouverts (``EditorTab`` : ``path`` + ``editor``)
et reçoit l'état du serveur par ``state_changed`` et les sauts de
définition par ``definition_found``.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Callable, Iterable

from PySide6.QtCore import QObject, QTimer, Signal

from orvyx.editor.ui.tabs.code_editor.lsp.client import LspClient

if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.code_editor.widgets.code_editor import CodeEditor
    from orvyx.editor.ui.tabs.code_editor.widgets.file_tabs import EditorTab

#: Délai entre la dernière frappe et l'envoi du texte au serveur (ms)
CHANGE_DELAY_MS = 300


def is_python_file(path: str) -> bool:
    """Fichier enregistré (pas « Sans titre ») et Python : suivi par le serveur."""
    return path.endswith(".py") and not path.startswith("__new__")


def hover_text(result) -> str:
    """Texte d'une réponse ``textDocument/hover`` (chaîne, MarkupContent ou liste)."""
    if not isinstance(result, dict):
        return ""
    contents = result.get("contents", "")
    if isinstance(contents, str):
        return contents
    if isinstance(contents, dict):
        return contents.get("value", "")
    if isinstance(contents, list):
        return "\n".join(c.get("value", "") if isinstance(c, dict) else str(c) for c in contents)
    return ""


class LspSession(QObject):
    """Signaux :
        state_changed(state, detail) — ``off``, ``starting``, ``ok`` ou ``error``
        definition_found(path, line, column) — 0-based, fichier existant ou non
    """

    state_changed    = Signal(str, str)
    definition_found = Signal(str, int, int)

    def __init__(self, open_tabs: Callable[[], Iterable["EditorTab"]], parent: QObject | None = None):
        super().__init__(parent)
        self._open_tabs = open_tabs
        self.client: LspClient | None = None
        self.ready = False
        self._pending_change: tuple[str, "CodeEditor"] | None = None
        self._change_timer = QTimer(self)
        self._change_timer.setSingleShot(True)
        self._change_timer.setInterval(CHANGE_DELAY_MS)
        self._change_timer.timeout.connect(self._send_change)

    # ── Démarrage / arrêt ─────────────────────────────────────────────────

    def start(self, root: str) -> None:
        """Démarre (ou redémarre) pyright sur le dossier ``root``."""
        self.stop()
        client = LspClient(root, parent=self)
        client.initialized.connect(self._on_initialized)
        client.diagnostics_ready.connect(self._on_diagnostics)
        client.completion_ready.connect(self._on_completion)
        client.hover_ready.connect(self._on_hover)
        client.definition_ready.connect(self._on_definition)
        client.server_error.connect(lambda msg: self.state_changed.emit("error", msg))
        self.client = client
        self.state_changed.emit("starting", "")
        client.start()                       # échec : signalé par server_error

    def stop(self) -> None:
        """Arrête le serveur ; les éditeurs s'en détachent."""
        if self.client is None:
            return
        for tab in self._open_tabs():
            tab.editor.detach_lsp()
        self.client.stop()
        self.client.deleteLater()
        self.client = None
        self.ready = False
        self._pending_change = None
        self._change_timer.stop()

    @property
    def running(self) -> bool:
        """Un serveur est-il démarré (prêt ou non) ?"""
        return self.client is not None

    # ── Documents ─────────────────────────────────────────────────────────

    def document_opened(self, path: str, editor: "CodeEditor") -> None:
        """Fichier ouvert (ou enregistré sous un vrai nom) : suivi par le serveur."""
        if self.client is not None and self.ready and is_python_file(path):
            self.client.did_open(path, editor.toPlainText())
            editor.set_lsp(self.client, path)

    def document_changed(self, path: str, editor: "CodeEditor") -> None:
        """Texte modifié : envoyé au serveur après :data:`CHANGE_DELAY_MS`."""
        if not is_python_file(path):
            return
        self._pending_change = (path, editor)
        self._change_timer.start()

    def document_closed(self, path: str, editor: "CodeEditor") -> None:
        """Fichier fermé : le serveur cesse de le suivre, l'éditeur s'en détache."""
        if self.client is not None and is_python_file(path):
            self.client.did_close(path)
        editor.detach_lsp()
        if self._pending_change and self._pending_change[1] is editor:
            self._pending_change = None

    def _send_change(self) -> None:
        if self._pending_change and self.client is not None and self.ready:
            path, editor = self._pending_change
            self.client.did_change(path, editor.toPlainText())

    # ── Réponses du serveur ───────────────────────────────────────────────

    def _on_initialized(self) -> None:
        self.ready = True
        self.state_changed.emit("ok", "")
        for tab in self._open_tabs():                # fichiers déjà ouverts
            self.document_opened(tab.path, tab.editor)

    def _on_diagnostics(self, uri: str, diags: list) -> None:
        path = LspClient.uri_to_path(uri)
        for tab in self._open_tabs():
            if tab.path == path:
                tab.editor.apply_diagnostics(diags)
                return

    def _editor_waiting(self, attribute: str, req_id: int) -> "CodeEditor | None":
        """Éditeur dont la requête ``attribute`` (``_pending_hover_id``…) vaut ``req_id``."""
        return next((t.editor for t in self._open_tabs()
                     if getattr(t.editor, attribute) == req_id), None)

    def _on_completion(self, req_id: int, items: list) -> None:
        editor = self._editor_waiting("_pending_completion_id", req_id)
        if editor is not None:
            editor.show_completion_result(items)

    def _on_hover(self, req_id: int, result) -> None:
        editor = self._editor_waiting("_pending_hover_id", req_id)
        if editor is not None:
            editor.show_hover_result(hover_text(result))

    def _on_definition(self, req_id: int, locations: list) -> None:
        if not locations:
            return
        loc = locations[0]
        start = loc.get("range", {}).get("start", {})
        self.definition_found.emit(LspClient.uri_to_path(loc.get("uri", "")),
                                   start.get("line", 0), start.get("character", 0))
