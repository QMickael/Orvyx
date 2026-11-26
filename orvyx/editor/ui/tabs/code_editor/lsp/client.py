"""
lsp_client.py — Client LSP JSON-RPC via stdio pour pyright-langserver.

Usage :
    client = LspClient("/chemin/projet")
    client.initialized.connect(lambda: client.did_open(...))
    client.diagnostics_ready.connect(on_diag)
    client.start()
"""
from __future__ import annotations

import json
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QProcess, QProcessEnvironment, Signal

from orvyx.editor.i18n import translate

log = logging.getLogger(__name__)


class LspClient(QObject):
    """
    Gère un processus pyright-langserver en JSON-RPC/stdio.

    Signals
    -------
    initialized          : émis quand le handshake initialize/initialized est fini.
    diagnostics_ready    : (uri: str, diags: list)  — notifications publishDiagnostics.
    completion_ready     : (req_id: int, items: list)
    hover_ready          : (req_id: int, result: dict | None)
    definition_ready     : (req_id: int, locations: list)
    server_error         : (msg: str)
    """

    initialized       = Signal()
    diagnostics_ready = Signal(str, list)
    completion_ready  = Signal(int, list)
    hover_ready       = Signal(int, object)
    definition_ready  = Signal(int, list)
    server_error      = Signal(str)

    def __init__(self, root_path: str, parent: QObject | None = None):
        super().__init__(parent)
        self._root    = root_path
        self._process = QProcess(self)
        self._buf     = b""
        self._req_id  = 0
        self._pending : dict[int, str] = {}   # id → method
        self._ready   = False
        self._doc_versions: dict[str, int] = {}

        self._process.readyReadStandardOutput.connect(self._on_stdout)
        self._process.readyReadStandardError.connect(self._on_stderr)
        self._process.errorOccurred.connect(self._on_process_error)
        self._process.finished.connect(self._on_process_finished)
        self._stderr_tail = b""
        self._stopping = False

        # Évite la requête réseau de pyright-python vérifiant les mises à jour
        env = QProcessEnvironment.systemEnvironment()
        env.insert("PYRIGHT_PYTHON_IGNORE_WARNINGS", "1")
        self._process.setProcessEnvironment(env)

        self._active_requests: set[int] = set()

    # ── Lifecycle ──────────────────────────────────────────────────────────

    def start(self) -> bool:
        """Démarre pyright-langserver et envoie initialize."""
        # Lancé via l'interpréteur courant (python -m) et non via le PATH :
        # fonctionne aussi quand le venv / pipx n'est pas dans le PATH.
        self._process.start(sys.executable, ["-m", "pyright.langserver", "--stdio"])
        if not self._process.waitForStarted(5_000):
            self.server_error.emit(translate(
                "CodEd", "cannot start pyright-langserver (install it: pip install pyright)"))
            return False
        self._send_request("initialize", {
            "processId": None,
            "rootUri": self._to_uri(self._root),
            "capabilities": {
                "textDocument": {
                    "synchronization": {"didSave": False},
                    "completion": {
                        "completionItem": {
                            "snippetSupport": False,
                            "documentationFormat": ["plaintext"],
                        }
                    },
                    "hover": {
                        "contentFormat": ["plaintext", "markdown"]
                    },
                    "definition": {},
                    "publishDiagnostics": {},
                },
                "workspace": {
                    "workspaceFolders": True,
                },
            },
            "workspaceFolders": [
                {"uri": self._to_uri(self._root), "name": Path(self._root).name}
            ],
        })
        return True

    def stop(self):
        """Arrête proprement le serveur."""
        if self._process.state() == QProcess.ProcessState.NotRunning:
            return

        self._stopping = True
        try:
            self._send_request("shutdown", {})
            self._process.waitForBytesWritten(1000)
        except Exception:
            pass

        self._process.terminate()

        if not self._process.waitForFinished(3000):
            self._process.kill()
            self._process.waitForFinished(1000)

        self._ready = False

    # ── Document synchronisation ───────────────────────────────────────────

    def did_open(self, path: str, text: str):
        """Signale au serveur un fichier ouvert (et son texte)."""
        uri = self._to_uri(path)
        self._doc_versions[uri] = 1
        self._send_notification("textDocument/didOpen", {
            "textDocument": {
                "uri":        uri,
                "languageId": "python",
                "version":    1,
                "text":       text,
            }
        })

    def did_change(self, path: str, text: str):
        """Envoie le nouveau texte complet d'un fichier ouvert."""
        uri = self._to_uri(path)
        v = self._doc_versions.get(uri, 0) + 1
        self._doc_versions[uri] = v
        self._send_notification("textDocument/didChange", {
            "textDocument":  {"uri": uri, "version": v},
            "contentChanges": [{"text": text}],
        })

    def did_close(self, path: str):
        """Signale au serveur un fichier fermé."""
        uri = self._to_uri(path)
        self._doc_versions.pop(uri, None)
        self._send_notification("textDocument/didClose", {
            "textDocument": {"uri": uri}
        })

    # ── Requêtes ──────────────────────────────────────────────────────────

    def request_completion(self, path: str, line: int, char: int) -> int:
        """Demande la complétion en (ligne, caractère), 0-based.

        Returns:
            L'identifiant de la requête (réponse : ``completion_ready``).
        """
        return self._send_request("textDocument/completion", {
            "textDocument": {"uri": self._to_uri(path)},
            "position":     {"line": line, "character": char},
            "context":      {"triggerKind": 1},
        })

    def request_hover(self, path: str, line: int, char: int) -> int:
        """Demande l'aide au survol en (ligne, caractère), 0-based.

        Returns:
            L'identifiant de la requête (réponse : ``hover_ready``).
        """
        return self._send_request("textDocument/hover", {
            "textDocument": {"uri": self._to_uri(path)},
            "position":     {"line": line, "character": char},
        })

    def request_definition(self, path: str, line: int, char: int) -> int:
        """Demande la définition du symbole en (ligne, caractère), 0-based.

        Returns:
            L'identifiant de la requête (réponse : ``definition_ready``).
        """
        return self._send_request("textDocument/definition", {
            "textDocument": {"uri": self._to_uri(path)},
            "position":     {"line": line, "character": char},
        })

    def cancel_request(self, req_id: int):
        """Annule une requête en attente (``$/cancelRequest``)."""
        if req_id not in self._active_requests:
            return

        self._send_notification("$/cancelRequest", {
            "id": req_id
        })

        self._active_requests.discard(req_id)
        self._pending.pop(req_id, None)

    # ── Internes ─────────────────────────────────────────────────────────

    @property
    def is_ready(self) -> bool:
        """Le serveur a-t-il fini de s'initialiser ?"""
        return self._ready

    def _next_id(self) -> int:
        self._req_id += 1
        return self._req_id

    def _send_request(self, method: str, params: dict) -> int:
        req_id = self._next_id()
        self._pending[req_id] = method
        self._write({"jsonrpc": "2.0", "id": req_id,
                     "method": method, "params": params})
        self._active_requests.add(req_id)
        return req_id

    def _send_notification(self, method: str, params: dict):
        self._write({"jsonrpc": "2.0", "method": method, "params": params})

    def _write(self, msg: dict):
        body   = json.dumps(msg).encode("utf-8")
        header = f"Content-Length: {len(body)}\r\n\r\n".encode("ascii")
        self._process.write(header + body)

    # ── Lecture stdout ────────────────────────────────────────────────────

    def _on_stdout(self):
        self._buf += bytes(self._process.readAllStandardOutput())
        self._parse_messages()

    def _parse_messages(self):
        while True:
            sep = self._buf.find(b"\r\n\r\n")
            if sep == -1:
                break
            header_bytes = self._buf[:sep]
            length = 0
            for line in header_bytes.decode("ascii", errors="ignore").split("\r\n"):
                k, _, v = line.partition(":")
                if k.strip().lower() == "content-length":
                    try:
                        length = int(v.strip())
                    except ValueError:
                        pass
            body_start = sep + 4
            if len(self._buf) < body_start + length:
                break
            body      = self._buf[body_start:body_start + length]
            self._buf = self._buf[body_start + length:]
            try:
                self._dispatch(json.loads(body.decode("utf-8")))
            except Exception as e:
                log.warning("Message LSP illisible : %s", e)

    def _dispatch(self, msg: dict):
        # Réponse à une requête
        if "id" in msg and "method" not in msg:
            req_id = msg["id"]
            self._active_requests.discard(req_id)
            method = self._pending.pop(req_id, None)
            if msg.get("error"):
                log.warning("Erreur LSP (%s) : %s", method, msg["error"])
                return
            result = msg.get("result")

            if method == "initialize":
                self._send_notification("initialized", {})
                self._ready = True
                self.initialized.emit()

            elif method == "textDocument/completion":
                items: list = []
                if isinstance(result, dict):
                    items = result.get("items", [])
                elif isinstance(result, list):
                    items = result
                self.completion_ready.emit(req_id, items)

            elif method == "textDocument/hover":
                self.hover_ready.emit(req_id, result)

            elif method == "textDocument/definition":
                if isinstance(result, list):
                    locs = result
                elif result:
                    locs = [result]
                else:
                    locs = []
                self.definition_ready.emit(req_id, locs)

        # Notification du serveur
        elif "method" in msg and "id" not in msg:
            method = msg.get("method", "")
            params = msg.get("params", {})
            if method == "textDocument/publishDiagnostics":
                self.diagnostics_ready.emit(
                    params.get("uri", ""),
                    params.get("diagnostics", []),
                )

    def _on_stderr(self):
        # pyright écrit des logs sur stderr : on garde seulement la fin,
        # pour pouvoir l'afficher si le serveur meurt.
        data = bytes(self._process.readAllStandardError())
        self._stderr_tail = (self._stderr_tail + data)[-2000:]

    def _on_process_finished(self, exit_code: int, _status) -> None:
        """Le serveur s'est arrêté : si c'était avant l'initialisation,
        c'est un échec de démarrage (ex. Node.js introuvable)."""
        if self._ready or self._stopping:
            return
        lines = self._stderr_tail.decode("utf-8", "replace").strip().splitlines()
        detail = lines[-1] if lines else translate("CodEd", "exit code {code}").format(code=exit_code)
        self.server_error.emit(translate("CodEd", "pyright stopped: {detail}").format(detail=detail))

    def _on_process_error(self, error):
        if self._stopping:                 # arrêt volontaire (terminate / kill) : pas une erreur
            return
        if error == QProcess.ProcessError.FailedToStart:
            return                         # déjà signalé par start()
        self.server_error.emit(translate("CodEd", "the server stopped unexpectedly ({error})")
                               .format(error=error.name))

    # ── Utilitaires ──────────────────────────────────────────────────────

    @staticmethod
    def _to_uri(path: str) -> str:
        return Path(path).resolve().as_uri()

    @staticmethod
    def uri_to_path(uri: str) -> str:
        """Convertit un file:// URI en chemin local."""
        if uri.startswith("file://"):
            from urllib.parse import unquote
            return unquote(uri[7:])
        return uri