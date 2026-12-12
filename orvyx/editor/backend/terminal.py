"""
terminal.py — Le terminal de CodEd, sans widget : écran émulé et pseudo-terminal.

* :class:`TerminalScreen` : écran xterm de ``pyte`` (couleurs ANSI, 256
  couleurs et couleurs vraies, curseur), avec un historique des lignes qui
  sortent par le haut et l'écran alternatif des programmes plein écran
  (``less``, ``git log``, ``vim``) : en sortant, l'écran d'avant revient.
* :class:`PtySession` : un shell dans un pseudo-terminal (POSIX), lu par la
  boucle Qt (``QSocketNotifier``, aucun fil) ; sa taille suit celle de
  l'écran (le programme reçoit ``SIGWINCH`` et se redessine).
* :func:`project_environment` : l'environnement du shell, avec
  l'environnement virtuel du projet activé s'il en a un.

``pyte`` vient avec l'extra ``terminal`` (``pip install "orvyx[terminal]"``) ; s'il manque, :func:`missing_reason`
dit quoi installer au lieu de planter. Sous Windows (pas de pseudo-terminal
POSIX), le terminal n'est pas encore disponible.
"""
from __future__ import annotations

import copy
import os
import shutil
import signal
import struct
from collections import deque
from pathlib import Path

from PySide6.QtCore import QObject, QSocketNotifier, Signal

try:
    import pyte
except ImportError:  # pragma: no cover — dépendance déclarée, message clair sinon
    pyte = None

#: Lignes gardées dans l'historique.
HISTORY = 5000
#: Modes privés (DEC) utiles à la vue, décalés comme dans ``pyte.modes``.
APP_CURSOR_KEYS = 1 << 5
BRACKETED_PASTE = 2004 << 5
_ALT_SCREEN_MODES = (47, 1047, 1049)
#: Dossiers d'environnement virtuel cherchés à la racine du projet.
VENV_DIRS = (".venv", "venv", "env")


def missing_reason() -> str:
    """Pourquoi le terminal n'est pas disponible (``""`` : il l'est)."""
    if os.name != "posix":
        return "platform"
    if pyte is None:
        return "pyte"
    return ""


# ══════════════════════════════════════════════════════════════════════════════
#  Écran
# ══════════════════════════════════════════════════════════════════════════════

_Screen = pyte.Screen if pyte is not None else object


class TerminalScreen(_Screen):
    """Écran xterm avec historique et écran alternatif.

    Attributes:
        history: lignes sorties par le haut (les plus anciennes d'abord) ;
            chaque ligne est un ``dict`` colonne → ``pyte.screens.Char``.
        alternate: l'écran alternatif est-il affiché (programme plein écran) ?
    """

    def __init__(self, columns: int, lines: int, history: int = HISTORY) -> None:
        self.history: deque[dict] = deque(maxlen=history)
        self.alternate = False
        self._saved_main: tuple[dict, object] | None = None
        super().__init__(columns, lines)

    def line(self, y: int) -> dict:
        """Ligne ``y`` de l'écran (colonne → caractère)."""
        return self.buffer[y]

    # --- historique --------------------------------------------------------

    def index(self) -> None:
        """Descend d'une ligne ; la ligne qui sort par le haut va dans l'historique."""
        top, bottom = self.margins or pyte.screens.Margins(0, self.lines - 1)
        if self.cursor.y == bottom and top == 0 and not self.alternate:
            self.history.append(dict(self.buffer[0]))
        super().index()

    def erase_in_display(self, how: int = 0, *args, **kwargs) -> None:
        """Efface l'écran ; ``clear`` (mode 3) vide aussi l'historique."""
        if how == 3:
            self.history.clear()
        super().erase_in_display(how, *args, **kwargs)

    def resize(self, lines: int | None = None, columns: int | None = None) -> None:
        """Change de taille. Moins de lignes : celles du haut partent dans
        l'historique, et le curseur reste sur sa ligne de texte."""
        lines, columns = lines or self.lines, columns or self.columns
        if lines < self.lines and not self.alternate:
            drop = max(0, self.cursor.y - lines + 1)       # au-dessus du curseur seulement
            for y in range(drop):
                self.history.append(dict(self.buffer[y]))
            if drop:
                for y in range(self.lines - drop):
                    self.buffer[y] = self.buffer[y + drop]
                for y in range(self.lines - drop, self.lines):
                    self.buffer.pop(y, None)
                self.cursor.y -= drop
            for y in range(lines, self.lines):            # le reste, sous le curseur, est vide
                self.buffer.pop(y, None)
            self.dirty.update(range(lines))
            self.lines = lines
        super().resize(lines, columns)
        self.cursor.y = min(self.cursor.y, self.lines - 1)
        self.cursor.x = min(self.cursor.x, self.columns - 1)

    # --- écran alternatif ----------------------------------------------------

    def set_mode(self, *modes: int, **kwargs) -> None:
        """Modes ; ``?1049h`` (et ``?47h``, ``?1047h``) : écran alternatif."""
        if kwargs.get("private") and any(m in _ALT_SCREEN_MODES for m in modes) and not self.alternate:
            self._saved_main = ({y: dict(line) for y, line in self.buffer.items()},
                                copy.copy(self.cursor))
            self.alternate = True
            self.erase_in_display(2)
        super().set_mode(*modes, **kwargs)

    def reset_mode(self, *modes: int, **kwargs) -> None:
        """Modes ; ``?1049l`` : retour à l'écran d'avant."""
        if kwargs.get("private") and any(m in _ALT_SCREEN_MODES for m in modes) and self.alternate:
            saved, cursor = self._saved_main or ({}, self.cursor)
            self.alternate = False
            self.buffer.clear()
            for y, line in saved.items():
                if y < self.lines:
                    self.buffer[y].update({x: c for x, c in line.items() if x < self.columns})
            self.cursor = cursor
            self.cursor.y = min(self.cursor.y, self.lines - 1)
            self.cursor.x = min(self.cursor.x, self.columns - 1)
            self._saved_main = None
            self.dirty.update(range(self.lines))
        super().reset_mode(*modes, **kwargs)


def text_of(line: dict, columns: int) -> str:
    """Texte d'une ligne (sans les espaces de fin)."""
    return "".join(line[x].data if x in line else " " for x in range(columns)).rstrip()


# ══════════════════════════════════════════════════════════════════════════════
#  Pseudo-terminal
# ══════════════════════════════════════════════════════════════════════════════

def find_venv(root: str | Path | None) -> Path | None:
    """Environnement virtuel du projet ``root`` (``.venv``, ``venv``, ``env``)."""
    if not root:
        return None
    for name in VENV_DIRS:
        folder = Path(root) / name
        if (folder / "bin" / "python").exists() or (folder / "Scripts" / "python.exe").exists():
            return folder
    return None


def project_environment(root: str | Path | None, base: dict | None = None) -> dict:
    """Environnement du shell : xterm 256 couleurs, et l'environnement
    virtuel du projet activé (``VIRTUAL_ENV``, ``PATH``) s'il existe."""
    env = dict(os.environ if base is None else base)
    env.update(TERM="xterm-256color", COLORTERM="truecolor", TERM_PROGRAM="Orvyx")
    for key in ("QT_QPA_PLATFORM", "PYTHONHOME", "ORVYX_CONSOLE"):
        env.pop(key, None)
    venv = find_venv(root)
    if venv is not None:
        bindir = venv / ("Scripts" if os.name == "nt" else "bin")
        env["VIRTUAL_ENV"] = str(venv)
        env["PATH"] = str(bindir) + os.pathsep + env.get("PATH", "")
    return env


def default_shell() -> list[str]:
    """Le shell de l'utilisateur (``$SHELL``), sinon bash ou sh."""
    shell = os.environ.get("SHELL") or shutil.which("bash") or "/bin/sh"
    return [shell]


class PtySession(QObject):
    """Un programme dans un pseudo-terminal.

    Signals:
        output(bytes): le programme a écrit.
        finished(int): il s'est terminé (code de sortie).
    """

    output = Signal(bytes)
    finished = Signal(int)

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.pid: int | None = None
        self.fd: int | None = None
        self.exit_code: int | None = None
        self._notifier: QSocketNotifier | None = None

    @property
    def running(self) -> bool:
        """Le programme tourne-t-il ?"""
        return self.fd is not None

    def start(self, argv: list[str], cwd: str | Path | None, env: dict,
              rows: int = 24, columns: int = 80) -> None:
        """Lance ``argv`` dans ``cwd`` avec ``env``, sur un terminal de cette taille."""
        import pty
        import warnings
        # Tout est prêt avant le fork : l'enfant n'exécute presque rien en Python
        # (chdir, execve), ce qui évite les verrous tenus par les autres fils.
        program = shutil.which(argv[0], path=env.get("PATH")) or argv[0]
        folder = os.fsencode(str(cwd)) if cwd else None
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)   # « multi-threaded » : voir plus haut
            pid, fd = pty.fork()
        if pid == 0:                                      # enfant : devient le programme
            try:
                if folder:
                    os.chdir(folder)
                os.execve(program, argv, env)
            finally:
                os._exit(127)
        self.pid, self.fd = pid, fd
        os.set_blocking(fd, False)
        self.resize(rows, columns)
        self._notifier = QSocketNotifier(fd, QSocketNotifier.Type.Read, self)
        self._notifier.activated.connect(self._read)

    def write(self, data: bytes) -> None:
        """Envoie ``data`` au programme (touches, texte collé)."""
        if self.fd is None:
            return
        view = memoryview(data)
        while view:
            try:
                n = os.write(self.fd, view)
            except BlockingIOError:
                import select
                select.select([], [self.fd], [], 0.5)
                continue
            except OSError:
                return
            view = view[n:]

    def resize(self, rows: int, columns: int) -> None:
        """Taille du terminal : le programme reçoit ``SIGWINCH``."""
        if self.fd is None:
            return
        import fcntl
        import termios
        try:
            fcntl.ioctl(self.fd, termios.TIOCSWINSZ, struct.pack("HHHH", rows, columns, 0, 0))
        except OSError:
            pass

    def _read(self) -> None:
        chunks = []
        while self.fd is not None:
            try:
                data = os.read(self.fd, 65536)
            except BlockingIOError:
                break
            except OSError:                               # EIO : le programme est fini
                data = b""
            if not data:
                if chunks:
                    self.output.emit(b"".join(chunks))
                    chunks = []
                self._close()
                return
            chunks.append(data)
            if sum(map(len, chunks)) > 1 << 20:          # par morceaux d'un Mo au plus
                break
        if chunks:
            self.output.emit(b"".join(chunks))

    def _close(self) -> None:
        if self._notifier is not None:
            self._notifier.setEnabled(False)
            self._notifier.deleteLater()
            self._notifier = None
        if self.fd is not None:
            try:
                os.close(self.fd)
            except OSError:
                pass
            self.fd = None
        code = 0
        if self.pid is not None:
            try:
                _, status = os.waitpid(self.pid, 0)
                code = os.waitstatus_to_exitcode(status)
            except ChildProcessError:
                pass
            self.pid = None
        self.exit_code = code
        self.finished.emit(code)

    def terminate(self) -> None:
        """Arrête le programme (SIGHUP, comme à la fermeture d'un terminal)."""
        if self.pid is not None:
            try:
                os.killpg(os.getpgid(self.pid), signal.SIGHUP)
            except (ProcessLookupError, PermissionError, OSError):
                pass
        if self.fd is not None:
            self._close()

