"""
game_log.py — Lecture de la sortie du jeu lancé, pour la console de ScenEd
(sans Qt).

Le jeu écrit trois sortes de lignes :

* son journal ``logging``, une ligne :data:`~orvyx.runtime.console.MARKER` +
  JSON par message (voir :mod:`orvyx.runtime.console`) : niveau, module,
  message ;
* sa sortie ordinaire (``print``) : niveau « info », source ``stdout`` ;
* sa sortie d'erreur : une trace Python non rattrapée (``Traceback …``
  jusqu'à la ligne de l'exception) devient **un** message d'erreur ; une
  autre ligne, un avertissement.

:func:`find_location` trouve le fichier (et la ligne) qu'un message cite,
pour l'ouvrir d'un double-clic.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.runtime.console import MARKER

#: Niveaux, du plus bas au plus grave.
LEVELS = ("DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL")
#: Niveaux comptés comme erreurs (nombre sur l'onglet du panneau).
ERROR_LEVELS = ("ERROR", "CRITICAL")


@dataclass
class LogEntry:
    """Un message du jeu.

    Attributes:
        level: ``"DEBUG"``, ``"INFO"``, ``"WARNING"``, ``"ERROR"`` ou ``"CRITICAL"``.
        module: module Python qui l'a écrit (``orvyx.runtime.managers.actions``),
            ou ``"stdout"`` / ``"stderr"`` pour la sortie brute.
        message: le texte (avec sa trace Python, sur plusieurs lignes).
        time: heure de réception (secondes, ``time.time()``).
    """

    level: str
    module: str
    message: str
    time: float = field(default_factory=time.time)

    @property
    def is_error(self) -> bool:
        """Est-ce une erreur ?"""
        return self.level in ERROR_LEVELS

    @property
    def severity(self) -> int:
        """Rang du niveau dans :data:`LEVELS`."""
        return LEVELS.index(self.level) if self.level in LEVELS else 1


class LogParser:
    """Transforme les lignes du jeu en :class:`LogEntry` ; regroupe les
    lignes d'une trace Python écrite sur la sortie d'erreur."""

    def __init__(self) -> None:
        self._trace: list[str] | None = None

    def feed(self, stream: str, line: str) -> list[LogEntry]:
        """Une ligne reçue sur ``stream`` (``"stdout"`` ou ``"stderr"``) ;
        renvoie les messages complets."""
        line = line.rstrip("\r\n")
        if line.startswith(MARKER):
            out = self.flush()
            try:
                data = json.loads(line[len(MARKER):])
                level = str(data.get("level", "INFO")).upper()
                out.append(LogEntry(level if level in LEVELS else "INFO",
                                    str(data.get("module", "")), str(data.get("message", ""))))
            except (ValueError, AttributeError):
                out.append(LogEntry("INFO", stream, line[len(MARKER):]))
            return out
        if stream != "stderr":
            return [*self.flush(), LogEntry("INFO", "stdout", line)] if line.strip() else self.flush()
        if self._trace is not None:
            self._trace.append(line)
            if line and not line[0].isspace() and not _CHAIN.match(line):
                return self.flush()                       # ligne de l'exception : fin de la trace
            return []
        if line.startswith("Traceback (most recent call last)"):
            self._trace = [line]
            return []
        return [LogEntry("WARNING", "stderr", line)] if line.strip() else []

    def flush(self) -> list[LogEntry]:
        """Termine une trace en cours (fin de la sortie du jeu)."""
        if self._trace is None:
            return []
        text = "\n".join(self._trace).rstrip()
        self._trace = None
        last = text.rsplit("\n", 1)[-1].strip()
        message = f"{last}\n{text}" if last and not last.startswith("Traceback") else text
        return [LogEntry("ERROR", "stderr", message)]


#: Lignes qui continuent une trace sans être celle de l'exception.
_CHAIN = re.compile(r"^(Traceback \(most recent call last\)|During handling of the above"
                    r"|The above exception was the direct cause|\s*$)")

_TRACE_FRAME = re.compile(r'File "([^"]+)", line (\d+)')
_CITED = re.compile(r"((?:[A-Za-z]:)?[\w./\\~-]*[\w-]\.(?:py|json|tmj|scene|omenu|osprite|omap|"
                    r"yml|yaml|md|txt|csv|po))(?:(?::|, line |\s+line\s+|\s+ligne\s+)(\d+))?")


def find_location(message: str, root: str | Path | None) -> tuple[Path, int] | None:
    """Fichier existant (et ligne, 1 si elle n'est pas dite) que cite ``message``.

    Dans une trace Python, c'est le dernier appel situé dans le projet
    ``root`` (le script fautif, pas le moteur) ; sinon le dernier appel. Sinon,
    le premier chemin cité qui existe (absolu, ou relatif au projet).
    """
    base = Path(root).resolve() if root else None
    frames = [(Path(p), int(n)) for p, n in _TRACE_FRAME.findall(message)]
    frames = [(p, n) for p, n in frames if p.is_file()]
    if frames:
        if base is not None:
            mine = [(p, n) for p, n in frames if _inside(p, base)]
            if mine:
                return mine[-1]
        return frames[-1]
    for m in _CITED.finditer(message):
        path = Path(m.group(1)).expanduser()
        if not path.is_absolute():
            if base is None:
                continue
            path = base / path
        if path.is_file():
            return path, int(m.group(2) or 1)
    return None


def _inside(path: Path, base: Path) -> bool:
    try:
        path.resolve().relative_to(base)
    except (ValueError, OSError):
        return False
    return True
