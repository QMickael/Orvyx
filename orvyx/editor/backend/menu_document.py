"""
menu_document.py — le menu ouvert dans ScreenEd (pur Python, sans Qt).

Un menu est un fichier ``menus/<nom>.json`` du projet (format :
:mod:`orvyx.runtime.menus`). Ouvrir un menu du moteur (``title``, ``pause``,
``options``, ``defeat``) que le projet ne remplace pas encore part de sa version par
défaut ; l'enregistrer crée le fichier du projet, qui la remplace.

Chaque modification passe par une méthode qui pose un point d'annulation.
"""
from __future__ import annotations

import copy
import json
import re
from pathlib import Path
from typing import Any

from orvyx.core.undo import SnapshotUndo
from orvyx.runtime import menus

#: Dossier des menus, dans le projet.
MENUS_FOLDER = "menus"

#: Nom de menu accepté (nom du fichier, sans ``.json``).
NAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")

#: Élément ajouté depuis la palette, par type.
NEW_ELEMENTS: dict[str, dict] = {
    "text": {"type": "text", "text": "Text"},
    "image": {"type": "image", "image": "", "width": 128},
    "button": {"type": "button", "text": "Button", "action": {"action": "close_menu"}},
    "slider": {"type": "slider", "text": "options.music", "value": "music_volume"},
    "checkbox": {"type": "checkbox", "text": "options.fullscreen", "value": "fullscreen"},
    "choice": {"type": "choice", "text": "options.language", "value": "language"},
    "bar": {"type": "bar", "entity": "player", "anchor": "top", "y": 16},
}


def menu_names(root: str | Path) -> list[str]:
    """Menus du projet et du moteur, ceux du moteur d'abord."""
    folder = Path(root) / MENUS_FOLDER
    own = sorted(p.stem for p in folder.glob("*.json")) if folder.is_dir() else []
    return [*menus.DEFAULT_MENUS, *(n for n in own if n not in menus.DEFAULT_MENUS)]


class MenuDocument:
    """Un menu en cours d'édition.

    Attributes:
        root: racine du projet.
        name: nom du menu (``credits`` : ``menus/credits.json``).
        data: le menu (format :mod:`orvyx.runtime.menus`).
    """

    def __init__(self, root: str | Path, name: str, data: dict) -> None:
        self.root = Path(root)
        self.name = name
        self.data = data
        self.data.setdefault("elements", [])
        self._saved = copy.deepcopy(data)
        self._history = SnapshotUndo(lambda: copy.deepcopy(self.data), self._restore)

    # ── Ouverture et enregistrement ───────────────────────────────────────

    @classmethod
    def open(cls, root: str | Path, name: str) -> MenuDocument:
        """Le menu ``name`` du projet (sinon celui du moteur, sinon un menu vide).

        Raises:
            ValueError: nom invalide, ou fichier illisible.
        """
        if not NAME_PATTERN.match(name):
            raise ValueError(f"nom de menu invalide : {name!r}")
        path = Path(root) / MENUS_FOLDER / f"{name}.json"
        if path.is_file():
            doc = cls(root, name, menus.read(path.read_text(encoding="utf-8")))
        else:
            doc = cls(root, name, menus.default_menu(name) or {"elements": []})
        return doc

    @property
    def path(self) -> Path:
        """Fichier du menu dans le projet."""
        return self.root / MENUS_FOLDER / f"{self.name}.json"

    @property
    def is_default(self) -> bool:
        """Menu du moteur que le projet ne remplace pas (encore) ?"""
        return self.name in menus.DEFAULT_MENUS and not self.path.is_file()

    @property
    def modified(self) -> bool:
        """Modifié depuis l'ouverture ou le dernier enregistrement ?"""
        return self.data != self._saved

    def save(self) -> Path:
        """Écrit ``menus/<nom>.json``."""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n",
                             encoding="utf-8")
        self._saved = copy.deepcopy(self.data)
        return self.path

    def problems(self) -> list[str]:
        """Erreurs du menu (voir :func:`orvyx.runtime.menus.validate`)."""
        from orvyx.runtime import actions
        return menus.validate(self.data, check_actions=actions.validate,
                              check_condition=actions.validate_condition)

    # ── Éléments ──────────────────────────────────────────────────────────

    @property
    def elements(self) -> list[dict]:
        """Les éléments, dans l'ordre de la colonne."""
        return self.data["elements"]

    def add_element(self, kind: str, index: int | None = None, **props: Any) -> int:
        """Ajoute un élément de type ``kind`` (après ``index``, sinon à la fin) ;
        rend sa position."""
        if kind not in NEW_ELEMENTS:
            raise ValueError(f"type d'élément inconnu : {kind}")
        self._history.checkpoint("Add element")
        element = {**copy.deepcopy(NEW_ELEMENTS[kind]), **props}
        at = len(self.elements) if index is None else max(0, min(index + 1, len(self.elements)))
        self.elements.insert(at, element)
        return at

    def remove_element(self, index: int) -> None:
        """Retire l'élément ``index``."""
        if 0 <= index < len(self.elements):
            self._history.checkpoint("Remove element")
            del self.elements[index]

    def duplicate_element(self, index: int) -> int:
        """Copie l'élément ``index`` juste après lui ; rend la position de la copie."""
        self._history.checkpoint("Duplicate element")
        copy_ = copy.deepcopy(self.elements[index])
        copy_.pop("id", None)
        self.elements.insert(index + 1, copy_)
        return index + 1

    def move_element(self, index: int, delta: int) -> int:
        """Déplace l'élément dans la liste (la colonne) ; rend sa nouvelle position."""
        target = index + delta
        if not (0 <= index < len(self.elements) and 0 <= target < len(self.elements)):
            return index
        self._history.checkpoint("Move element")
        items = self.elements
        items[index], items[target] = items[target], items[index]
        return target

    def set_element(self, index: int, key: str, value: Any, *, merge: bool = False) -> None:
        """Change un réglage de l'élément ``index`` (``None`` : le retire).

        Args:
            merge: ne pose pas de nouveau point d'annulation si le précédent
                portait sur le même réglage (glisser un élément à la souris).
        """
        element = self.elements[index]
        if element.get(key) == value or (value is None and key not in element):
            return
        self._checkpoint(("element", index, key) if merge else None)
        if value is None:
            element.pop(key, None)
        else:
            element[key] = copy.deepcopy(value)

    def set_position(self, index: int, anchor: str, x: float, y: float, *,
                     merge: bool = False) -> None:
        """Place l'élément ``index`` : ancrage et décalage (en pixels entiers)."""
        element = self.elements[index]
        new = {"anchor": anchor, "x": round(x), "y": round(y)}
        if all(element.get(k) == v for k, v in new.items()):
            return
        self._checkpoint(("position", index) if merge else None)
        element.update(new)

    def set_menu(self, key: str, value: Any, *, keep_none: bool = False) -> None:
        """Change un réglage du menu (fond, colonne, style…) ; ``None`` le retire
        (``keep_none`` : l'écrit, comme ``"opaque": null``)."""
        if key in self.data and self.data[key] == value or (
                value is None and not keep_none and key not in self.data):
            return
        self._checkpoint(None)
        if value is None and not keep_none:
            self.data.pop(key, None)
        else:
            self.data[key] = copy.deepcopy(value)

    # ── Ordre de navigation ───────────────────────────────────────────────

    def navigation(self) -> list[int]:
        """Éléments qu'on peut choisir, dans l'ordre de navigation (comme le jeu)."""
        focusable = [(i, e) for i, e in enumerate(self.elements)
                     if e.get("type") in menus.FOCUSABLE]
        focusable.sort(key=lambda pair: (pair[1].get("order", pair[0]), pair[0]))
        return [i for i, _ in focusable]

    def set_navigation(self, order: list[int]) -> None:
        """Ordre de navigation : ``order`` liste les éléments à choisir, dans l'ordre.

        Si c'est celui de la liste, les réglages ``order`` sont retirés.
        """
        if order == self.navigation():
            return
        self._checkpoint(None)
        natural = sorted(order) == order
        for rank, index in enumerate(order, 1):
            if natural:
                self.elements[index].pop("order", None)
            else:
                self.elements[index]["order"] = rank

    def move_in_navigation(self, index: int, delta: int) -> None:
        """Avance (``delta`` = -1) ou recule l'élément ``index`` dans la navigation."""
        order = self.navigation()
        if index not in order:
            return
        i = order.index(index)
        j = max(0, min(len(order) - 1, i + delta))
        if j != i:
            order.insert(j, order.pop(i))
            self.set_navigation(order)

    # ── Annulation ────────────────────────────────────────────────────────

    def _checkpoint(self, merge_key) -> None:
        if merge_key is not None and merge_key == getattr(self, "_last_merge", None):
            return
        self._history.checkpoint("Edit menu")
        self._last_merge = merge_key

    def end_merge(self) -> None:
        """La prochaine modification aura son propre point d'annulation."""
        self._last_merge = None

    def undo(self) -> bool:
        """Annule la dernière modification."""
        self._last_merge = None
        return self._history.undo()

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée."""
        self._last_merge = None
        return self._history.redo()

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self._history.can_undo

    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._history.can_redo

    def _restore(self, data: dict) -> None:
        self.data = copy.deepcopy(data)
