"""
orvyx/editor/backend/shortcuts.py

``ShortcutRegistry`` : les raccourcis clavier de l'éditeur, modifiables.

Chaque action qui peut avoir un raccourci (commande de la fenêtre, bouton
d'une barre d'outils, entrée de menu d'un onglet) s'y inscrit avec un
identifiant stable (``"SpritEd/zoom.fit"``) et son raccourci par défaut. Le
réglage ``keys.custom`` (``identifiant → raccourci`` ; ``""`` : aucun) garde
ceux que l'utilisateur a changés ; le registre les applique aux actions, dès
l'inscription puis à chaque changement du réglage.

    registry = ShortcutRegistry.instance()
    registry.register(action, "SpritEd/zoom.fit", "Ctrl+0", "SpritEd", "Fit")
    registry.shortcut("SpritEd/zoom.fit")          # "Ctrl+0", ou celui choisi
"""
from __future__ import annotations

from dataclasses import dataclass, field

import shiboken6
from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction, QKeySequence

#: Groupe des commandes de la fenêtre (valables dans tous les éditeurs).
GLOBAL_GROUP = "Orvyx"
#: Réglage qui garde les raccourcis choisis.
SETTING_KEY = "keys.custom"


def portable(sequence: str | QKeySequence) -> str:
    """Écriture stable d'un raccourci (``"Ctrl+Shift+S"``), quel que soit le système."""
    seq = sequence if isinstance(sequence, QKeySequence) else QKeySequence(sequence or "")
    return seq.toString(QKeySequence.SequenceFormat.PortableText)


@dataclass
class ShortcutEntry:
    """Une action à raccourci : identifiant, groupe (éditeur), texte source
    (traduit dans ``tr_context``), raccourci par défaut et actions concernées."""

    id: str
    group: str
    text: str
    tr_context: str
    default: str
    actions: list[QAction] = field(default_factory=list)


class ShortcutRegistry(QObject):
    """Registre unique (:meth:`instance`). Signal ``changed`` : raccourcis appliqués."""

    changed = Signal()
    _instance: "ShortcutRegistry | None" = None

    @classmethod
    def instance(cls) -> "ShortcutRegistry":
        """Le registre de l'application (créé au premier appel)."""
        if cls._instance is None or not shiboken6.isValid(cls._instance):
            cls._instance = cls()
        return cls._instance

    def __init__(self) -> None:
        super().__init__()
        self._entries: dict[str, ShortcutEntry] = {}
        self._custom: dict[str, str] = {}
        self._settings = None

    # ── Réglages ──────────────────────────────────────────────────────────

    def bind(self, settings) -> None:
        """Suit le réglage ``keys.custom`` de ``settings`` (SettingsManager)."""
        if self._settings is not None and shiboken6.isValid(self._settings):
            try:
                self._settings.changed.disconnect(self._on_setting_changed)
            except (RuntimeError, TypeError):
                pass
        self._settings = settings
        settings.changed.connect(self._on_setting_changed)
        self.set_custom(settings.get(SETTING_KEY))

    def _on_setting_changed(self, key: str, value) -> None:
        if key == SETTING_KEY:
            self.set_custom(value)

    def set_custom(self, custom: dict[str, str]) -> None:
        """Raccourcis choisis (``identifiant → raccourci``), appliqués aux actions."""
        self._custom = {k: portable(v) for k, v in (custom or {}).items()}
        for entry in self._entries.values():
            self._apply(entry)
        self.changed.emit()

    @property
    def custom(self) -> dict[str, str]:
        """Raccourcis changés par l'utilisateur."""
        return dict(self._custom)

    # ── Inscription ───────────────────────────────────────────────────────

    def register(self, action: QAction, entry_id: str, default: str | None, group: str,
                 text: str, tr_context: str | None = None) -> None:
        """Inscrit ``action`` sous ``entry_id`` ; elle reçoit son raccourci
        (celui choisi par l'utilisateur, sinon ``default``)."""
        entry = self._entries.get(entry_id)
        if entry is None:
            entry = ShortcutEntry(entry_id, group, text, tr_context or group, portable(default or ""))
            self._entries[entry_id] = entry
        entry.actions = [a for a in entry.actions if shiboken6.isValid(a)]
        if action not in entry.actions:
            entry.actions.append(action)
        if entry_id in self._custom:
            action.setShortcut(QKeySequence(self._custom[entry_id]))

    def _apply(self, entry: ShortcutEntry) -> None:
        entry.actions = [a for a in entry.actions if shiboken6.isValid(a)]
        for action in entry.actions:
            action.setShortcut(QKeySequence(self.shortcut(entry.id)))

    # ── Lecture ───────────────────────────────────────────────────────────

    def entries(self) -> list[ShortcutEntry]:
        """Les actions inscrites : commandes de la fenêtre d'abord, puis par éditeur."""
        return sorted(self._entries.values(),
                      key=lambda e: (e.group != GLOBAL_GROUP, e.group, e.id))

    def entry(self, entry_id: str) -> ShortcutEntry:
        """Entrée ``entry_id`` (``KeyError`` si inconnue)."""
        return self._entries[entry_id]

    def shortcut(self, entry_id: str, custom: dict[str, str] | None = None) -> str:
        """Raccourci de ``entry_id`` : celui de ``custom`` (par défaut, ceux
        choisis), sinon le raccourci par défaut."""
        custom = self._custom if custom is None else custom
        if entry_id in custom:
            return custom[entry_id]
        entry = self._entries.get(entry_id)
        return entry.default if entry else ""

    def conflicts(self, custom: dict[str, str] | None = None) -> dict[str, list[str]]:
        """Raccourcis donnés à plusieurs actions qui peuvent servir en même temps
        (même éditeur, ou commande de la fenêtre), dont l'une au moins a été
        changée : ``raccourci → identifiants``."""
        custom = self._custom if custom is None else custom
        by_key: dict[str, list[ShortcutEntry]] = {}
        for entry in self._entries.values():
            key = self.shortcut(entry.id, custom)
            if key:
                by_key.setdefault(key, []).append(entry)
        out = {}
        for key, entries in by_key.items():
            if not any(e.id in custom for e in entries):
                continue                          # doublons d'origine : voulus
            for e in entries:
                rivals = [o for o in entries if o is not e and
                          (o.group == e.group or GLOBAL_GROUP in (o.group, e.group))]
                if rivals and (e.id in custom or any(o.id in custom for o in rivals)):
                    out[key] = sorted({e.id, *(o.id for o in rivals)})
        return out
