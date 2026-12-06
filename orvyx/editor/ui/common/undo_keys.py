"""
undo_keys.py — Ctrl+Z et Ctrl+Y vont à l'éditeur, quel que soit le panneau
qui a le focus.

Un champ de saisie (texte, nombre) garde normalement Ctrl+Z pour lui : il
défait la dernière frappe dans le champ, pas la dernière modification du
document. :class:`UndoKeys` intercepte ces raccourcis quand le focus est dans
l'onglet de l'éditeur ou l'un de ses panneaux (même détaché) et appelle
l'annulation du document : une seule pile pour tout l'éditeur.
"""
from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QApplication, QWidget

#: Raccourcis d'annulation et de rétablissement.
UNDO_KEYS = (QKeySequence("Ctrl+Z"),)
REDO_KEYS = (QKeySequence("Ctrl+Y"), QKeySequence("Ctrl+Shift+Z"))


def _within(widget: QWidget | None, owner: QWidget) -> bool:
    """``widget`` est-il ``owner`` ou l'un de ses descendants (fenêtres
    détachées comprises) ?"""
    while widget is not None:
        if widget is owner:
            return True
        widget = widget.parentWidget()
    return False


class UndoKeys(QObject):
    """Envoie Ctrl+Z / Ctrl+Y à ``undo`` / ``redo`` quand le focus est dans ``owner``.

    Détruit avec ``owner`` (son parent) : le filtre est alors retiré de
    l'application.

    Args:
        owner: l'onglet de l'éditeur.
        undo: annule la dernière modification du document.
        redo: la rétablit.
    """

    def __init__(self, owner: QWidget, undo: Callable[[], None], redo: Callable[[], None]) -> None:
        super().__init__(owner)
        self._owner = owner
        self._undo = undo
        self._redo = redo
        QApplication.instance().installEventFilter(self)

    def _action(self, event) -> Callable[[], None] | None:
        sequence = QKeySequence(event.keyCombination())
        if sequence in UNDO_KEYS:
            return self._undo
        if sequence in REDO_KEYS:
            return self._redo
        return None

    def eventFilter(self, watched, event) -> bool:  # noqa: N802 (API Qt)
        """Prend Ctrl+Z / Ctrl+Y avant le champ qui a le focus, si celui-ci
        est dans l'onglet visible."""
        kind = event.type()
        if kind not in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            return False
        if not isinstance(watched, QWidget) or watched is not QApplication.focusWidget():
            return False
        if not _within(watched, self._owner) or not self._owner.isVisible():
            return False
        action = self._action(event)
        if action is None:
            return False
        if kind == QEvent.Type.ShortcutOverride:
            event.accept()                  # pas de raccourci : la touche arrive en KeyPress
            return True
        action()
        return True
