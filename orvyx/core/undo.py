"""
orvyx/core/undo.py
══════════════════
Historique undo/redo commun à tous les documents Orvyx. Pur Python.

Un seul mécanisme, :class:`UndoStack`, qui empile des :class:`UndoCommand`.
Deux façons de l'alimenter :

* **Commandes** (``TilemapDocument``) : chaque opération pousse une commande
  qui sait se défaire et se refaire.
* **Snapshots** (``SpriteDocument``, ``SceneDocument``) : :class:`SnapshotUndo`
  capture l'état complet juste avant une modification ; l'état « après » est
  capturé au moment de l'undo, pour pouvoir le refaire.
"""
from __future__ import annotations

from typing import Callable, Generic, TypeVar

T = TypeVar("T")


class UndoCommand:
    """Commande réversible : un libellé et deux fonctions sans argument."""

    def __init__(self, text: str, undo_fn: Callable[[], None], redo_fn: Callable[[], None]):
        self.text  = text
        self._undo = undo_fn
        self._redo = redo_fn

    def undo(self) -> None:
        self._undo()

    def redo(self) -> None:
        self._redo()


class UndoStack:
    """Pile de commandes avec curseur. Au-delà de ``limit``, les plus anciennes sont oubliées."""

    def __init__(self, limit: int = 100):
        self.limit = limit
        self._stack: list[UndoCommand] = []
        self._index = -1          # dernière commande appliquée

    def push(self, cmd: UndoCommand) -> None:
        """Ajoute une commande **déjà appliquée** ; efface ce qui pouvait être refait."""
        del self._stack[self._index + 1:]
        self._stack.append(cmd)
        if len(self._stack) > self.limit:
            self._stack.pop(0)
        else:
            self._index += 1

    def undo(self) -> str | None:
        """Défait la dernière commande ; renvoie son libellé, ou ``None`` si rien à défaire."""
        if self._index < 0:
            return None
        cmd = self._stack[self._index]
        cmd.undo()
        self._index -= 1
        return cmd.text

    def redo(self) -> str | None:
        """Refait la commande suivante ; renvoie son libellé, ou ``None`` si rien à refaire."""
        if self._index + 1 >= len(self._stack):
            return None
        self._index += 1
        cmd = self._stack[self._index]
        cmd.redo()
        return cmd.text

    @property
    def can_undo(self) -> bool:
        return self._index >= 0

    @property
    def can_redo(self) -> bool:
        return self._index + 1 < len(self._stack)

    @property
    def undo_text(self) -> str:
        return self._stack[self._index].text if self.can_undo else ""

    @property
    def redo_text(self) -> str:
        return self._stack[self._index + 1].text if self.can_redo else ""

    def clear(self) -> None:
        self._stack.clear()
        self._index = -1


class SnapshotUndo(Generic[T]):
    """Undo par snapshots, construit sur :class:`UndoStack`.

    Args:
        capture: renvoie une **copie indépendante** de l'état courant.
        restore: remplace l'état courant par un snapshot (sans le modifier :
            il peut resservir pour un redo).
        limit: nombre maximal d'étapes conservées.

    Usage : appeler :meth:`checkpoint` **avant** chaque modification.
    """

    def __init__(self, capture: Callable[[], T], restore: Callable[[T], None], limit: int = 64):
        self._capture = capture
        self._restore = restore
        self._stack   = UndoStack(limit)

    def checkpoint(self, text: str = "") -> None:
        before = self._capture()
        state: dict[str, T] = {}

        def undo() -> None:
            state["after"] = self._capture()
            self._restore(before)

        def redo() -> None:
            self._restore(state["after"])

        self._stack.push(UndoCommand(text, undo, redo))

    def undo(self) -> bool:
        return self._stack.undo() is not None

    def redo(self) -> bool:
        return self._stack.redo() is not None

    @property
    def can_undo(self) -> bool:
        return self._stack.can_undo

    @property
    def can_redo(self) -> bool:
        return self._stack.can_redo

    def clear(self) -> None:
        self._stack.clear()
