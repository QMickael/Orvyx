"""
orvyx/editor/backend/session.py
═══════════════════════════════
État de l'éditeur d'une session à l'autre (``app.session``) : fenêtre,
onglet actif, projet ouvert, et ce que chaque éditeur choisit de retenir
(fichiers ouverts, curseurs, séparateurs…).

    session = app.session
    session.get("window")                  # {} si rien n'a été enregistré
    session.set("editors.coded", {...})
    session.save()

Contrairement aux réglages (``SettingsManager``), rien n'est validé : c'est un
instantané, que chacun relit avec prudence (un fichier a pu disparaître, un
format a pu changer). Un fichier illisible donne une session vide.

Fichier : ``session.json`` dans le dossier de configuration (voir ``paths``).
L'ancienne session de CodEd (``coded_session.json``) est reprise une fois,
tant que la nouvelle session ne contient rien pour CodEd.
"""
from __future__ import annotations

import base64
import copy
import json
import logging
from pathlib import Path
from typing import Any

from PySide6.QtCore import QByteArray

from orvyx.core.fileio import atomic_write_json
from orvyx.editor.backend import paths

log = logging.getLogger(__name__)

FORMAT_VERSION = 1


def encode_bytes(data: QByteArray | bytes) -> str:
    """``QByteArray`` (``saveState()``, ``saveGeometry()``…) → texte JSON."""
    return base64.b64encode(bytes(data)).decode("ascii")


def decode_bytes(text: Any) -> QByteArray:
    """Inverse de :func:`encode_bytes` ; texte invalide → ``QByteArray`` vide."""
    if not isinstance(text, str):
        return QByteArray()
    try:
        return QByteArray(base64.b64decode(text.encode("ascii"), validate=True))
    except (ValueError, UnicodeEncodeError):
        return QByteArray()


class SessionManager:
    """Args:
        path: fichier JSON ; par défaut ``paths.SESSION_FILE``.
        legacy_coded: ancienne session de CodEd ; par défaut
            ``paths.CODED_SESSION_FILE``.
    """

    def __init__(self, path: Path | str | None = None, legacy_coded: Path | str | None = None):
        self.path = Path(path) if path is not None else paths.SESSION_FILE
        self._legacy_coded = Path(legacy_coded) if legacy_coded is not None \
            else paths.CODED_SESSION_FILE
        self._data: dict[str, Any] = {}
        self.load()

    # ── Sections ──────────────────────────────────────────────────────────

    def get(self, section: str) -> dict:
        """Copie de la section (``{}`` si absente ou mal formée)."""
        value = self._data.get(section)
        return copy.deepcopy(value) if isinstance(value, dict) else {}

    def set(self, section: str, data: dict) -> None:
        """Remplace une section (en mémoire ; :meth:`save` pour écrire)."""
        self._data[section] = copy.deepcopy(data)

    def sections(self) -> list[str]:
        """Sections présentes dans la session (``"window"``, ``"editors.coded"``…)."""
        return list(self._data)

    def clear(self) -> None:
        """Oublie toute la session (en mémoire ; voir :meth:`save`)."""
        self._data = {}

    # ── Fichier ───────────────────────────────────────────────────────────

    def load(self) -> None:
        """Relit le fichier de session ; fichier absent ou illisible : session vide."""
        self._data = {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            raw = {}
        except (OSError, ValueError) as e:
            log.warning("Session illisible (%s) : session vide", e)
            raw = {}
        if isinstance(raw, dict):
            raw.pop("version", None)
            self._data = raw
        if "editors.coded" not in self._data:
            self._import_legacy_coded()

    def save(self) -> None:
        """Écrit la session sur le disque (écriture atomique).

        Raises:
            OSError: écriture impossible.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(self.path, {"version": FORMAT_VERSION, **self._data})

    def _import_legacy_coded(self) -> None:
        try:
            old = json.loads(self._legacy_coded.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return
        if isinstance(old, dict):
            root = old.get("root", "")
            # L'ancienne session retenait le dossier personnel par défaut
            # (voir CodeEditorTab._folder_opened) : on l'oublie.
            if isinstance(root, str) and root and Path(root).expanduser() == Path.home():
                root = ""
            self._data["editors.coded"] = {
                "root":   root,
                "files":  [{"path": p} for p in old.get("paths", []) if isinstance(p, str)],
                "active": old.get("active", 0),
            }
