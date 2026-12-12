"""
play_controller.py — Lance le jeu du projet ouvert (``python main.py``) et
l'arrête. Prévient quand le jeu démarre ou s'arrête, y compris tout seul
(fenêtre du jeu fermée) : ``running_changed(bool)``.

Le jeu lancé écrit son état (scène, état de chaque IA, nœuds des graphes
qui viennent de s'exécuter) dans un fichier temporaire (variable
``ORVYX_STATUS_FILE``, voir :meth:`orvyx.runtime.engine.Engine.status`) ; le
contrôleur le relit et prévient quand il change : ``status_changed(dict)``
(``{}`` : le jeu ne tourne plus). ScenEd s'en sert pour surligner l'état
courant d'une IA, LogicEd pour allumer les nœuds.

Le contrôleur lit aussi la sortie du jeu (``stdout``, ``stderr`` et son
journal ``logging``, voir :mod:`orvyx.runtime.console`) : :attr:`log` garde
les messages, même une fois le jeu fermé ; ``log_added(list)`` annonce les
nouveaux, ``log_cleared()`` l'effacement. Rien n'est envoyé au jeu.
"""
import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal

from orvyx.editor.backend.game_log import LogEntry, LogParser

#: Intervalle de vérification du processus, de l'état et de la sortie du jeu (ms)
POLL_MS = 150
#: Messages gardés au plus (les plus anciens s'en vont).
MAX_LOG = 5000


class PlayController(QObject):
    """Lance et arrête le jeu du projet ouvert.

    Un minuteur vérifie l'état du processus et émet ``running_changed`` quand
    il change (le jeu peut s'arrêter seul).

    Args:
        project_manager (ProjectManager): le gestionnaire de projet de
            l'application.
        parent: parent Qt.
    """
    running_changed = Signal(bool)
    status_changed = Signal(dict)
    log_added = Signal(list)
    log_cleared = Signal()

    def __init__(self, project_manager, parent: QObject | None = None):
        super().__init__(parent)
        self._pm = project_manager
        self._process: subprocess.Popen | None = None
        self._was_running = False
        #: Options de débogage du jeu lancé (``"ai"`` : état des IA), variable ``ORVYX_DEBUG``.
        self.debug: set[str] = set()
        #: Fichier où le jeu lancé écrit son état (un par éditeur ouvert).
        self.status_file = Path(tempfile.gettempdir()) / f"orvyx-status-{os.getpid()}.json"
        #: Dernier état lu (``{}`` : le jeu ne tourne pas).
        self.status: dict = {}
        self._status_stamp: int | None = None
        #: Messages du jeu (voir :class:`~orvyx.editor.backend.game_log.LogEntry`).
        self.log: list[LogEntry] = []
        #: Effacer le journal à chaque lancement.
        self.clear_on_play = True
        #: Agrandissement de la fenêtre du jeu (variable ``ORVYX_WINDOW_SCALE``).
        self.window_scale = 1
        self._lines: queue.Queue = queue.Queue()
        self._parser = LogParser()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._poll)
        self._timer.start(POLL_MS)

    def _poll(self) -> None:
        """Lit la sortie du jeu ; émet ``running_changed`` quand l'état du jeu change."""
        self.read_output()
        running = self.is_running()
        if running:
            self._read_status()
        if running != self._was_running:
            self._was_running = running
            if not running:
                self._clear_status()
                self.read_output(final=True)
            self.running_changed.emit(running)

    def _read_status(self) -> None:
        """Relit l'état écrit par le jeu s'il a changé."""
        try:
            stamp = self.status_file.stat().st_mtime_ns
        except OSError:
            return
        if stamp == self._status_stamp:
            return
        self._status_stamp = stamp
        try:
            status = json.loads(self.status_file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(status, dict) and status != self.status:
            self.status = status
            self.status_changed.emit(status)

    def _clear_status(self) -> None:
        self._status_stamp = None
        self.status_file.unlink(missing_ok=True)
        if self.status:
            self.status = {}
            self.status_changed.emit({})

    # --- Sortie du jeu -------------------------------------------------------

    def read_output(self, final: bool = False) -> list[LogEntry]:
        """Range dans :attr:`log` les lignes reçues du jeu ; ``final`` : le jeu
        est fini (une trace commencée est close). Renvoie les nouveaux messages."""
        entries: list[LogEntry] = []
        while True:
            try:
                stream, line = self._lines.get_nowait()
            except queue.Empty:
                break
            entries.extend(self._parser.feed(stream, line))
        if final:
            entries.extend(self._parser.flush())
        if entries:
            self.log.extend(entries)
            del self.log[:-MAX_LOG]
            self.log_added.emit(entries)
        return entries

    def clear_log(self) -> None:
        """Efface le journal."""
        self.read_output()
        self.log.clear()
        self.log_cleared.emit()

    def _listen(self, stream, name: str) -> None:
        """Fil de lecture d'une sortie du jeu (jusqu'à sa fermeture). Il ne
        tient que la file des lignes : s'il gardait le contrôleur, celui-ci
        pourrait être détruit dans ce fil, ce que Qt ne permet pas."""
        lines = self._lines

        def run():
            try:
                for line in iter(stream.readline, ""):
                    lines.put((name, line))
            except (OSError, ValueError):
                pass
            finally:
                stream.close()
        threading.Thread(target=run, name=f"orvyx-game-{name}", daemon=True).start()

    def set_debug(self, option: str, on: bool) -> None:
        """Active ou coupe une option de débogage pour les prochains lancements."""
        if on:
            self.debug.add(option)
        else:
            self.debug.discard(option)

    def is_running(self) -> bool:
        """Le jeu lancé par ce contrôleur tourne-t-il encore ?"""
        return self._process is not None and self._process.poll() is None

    def play(self, scene: str | None = None, menu: str | None = None) -> bool:
        """Lance ``python main.py`` dans le dossier du projet (relance s'il tournait).

        Args:
            scene: scène de départ, relative au projet (``scenes/maison.scene``) ;
                passée au jeu par la variable ``ORVYX_START_SCENE``.
                ``None`` : le jeu part de son début.
            menu: menu ouvert au démarrage (aperçu de ScreenEd), passé par la
                variable ``ORVYX_START_MENU``.

        Returns:
            ``False`` si aucun projet n'est ouvert ou si ``main.py`` manque.
        """
        if not self._pm.is_open:
            return False

        if self.is_running():
            self.stop()

        root = self._pm.root
        main_py = root / "main.py"

        if not main_py.exists():
            return False

        from orvyx.runtime.console import CONSOLE_ENV
        from orvyx.runtime.engine import (
            DEBUG_ENV, START_MENU_ENV, START_SCENE_ENV, STATUS_ENV, WINDOW_SCALE_ENV,
        )
        self._clear_status()
        self.read_output(final=True)                      # restes de la partie précédente
        if self.clear_on_play:
            self.clear_log()
        env = dict(os.environ)
        env[STATUS_ENV] = str(self.status_file)
        env[CONSOLE_ENV] = "1"
        env["PYTHONUNBUFFERED"] = "1"                     # les print arrivent tout de suite
        env["PYTHONIOENCODING"] = "utf-8"
        env.pop(START_SCENE_ENV, None)
        env.pop(START_MENU_ENV, None)
        env.pop(DEBUG_ENV, None)
        env[WINDOW_SCALE_ENV] = str(int(self.window_scale))
        if self.debug:
            env[DEBUG_ENV] = ",".join(sorted(self.debug))
        if scene:
            env[START_SCENE_ENV] = scene
        if menu:
            env[START_MENU_ENV] = menu
        self._process = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=str(root),
            env=env,
            stdin=subprocess.DEVNULL,                     # rien n'est envoyé au jeu
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        for name in ("stdout", "stderr"):
            stream = getattr(self._process, name, None)
            if stream is not None:
                self._listen(stream, name)
        return True

    def stop(self) -> None:
        """Arrête le jeu (terminaison, puis arrêt forcé au bout de 3 s)."""
        if self._process is not None and self._process.poll() is None:
            self._process.terminate()
            try:
                self._process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self._process.kill()
        self._process = None
        self._clear_status()