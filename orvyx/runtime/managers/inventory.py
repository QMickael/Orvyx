"""InventoryManager : les objets du joueur.

Les objets sont décrits dans ``items/*.json`` (voir :mod:`orvyx.runtime.items`).
L'inventaire (``{objet: nombre}``) est rangé dans la mémoire de la partie
(``self.game["inventaire"]`` des scripts) : il est donc sauvegardé avec elle
et vidé par une nouvelle partie.

Sans script : actions ``give`` (``{"action": "give", "item": "potion",
"count": 2}``), ``take``, ``use_item`` et condition ``has_item``
(``{"check": "has_item", "item": "cle", "count": 1}``). Le menu Inventaire
(menu ``inventory``, touche I ou Tab, bouton Y, ou depuis la pause) montre
les objets et les fait utiliser.
"""

from __future__ import annotations

import logging

from orvyx.runtime import items as items_format
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Clé de l'inventaire dans la mémoire de la partie.
MEMORY_KEY = "inventaire"


class InventoryManager(Manager):
    """Objets du projet et inventaire du joueur.

    Événements : publie ``"inventory.changed"`` (objet, nombre qu'on en a) et
    ``"inventory.used"`` (objet).

    Attributes:
        items: objets du projet, par identifiant (valeurs par défaut comprises).
    """

    name = "inventory"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.items: dict[str, dict] = {}
        self._memory: dict = {}                     # sans ScriptManager (tests)

    def setup(self) -> None:
        """Lit les objets du projet."""
        self.reload()

    def reload(self) -> None:
        """Relit ``items/*.json``."""
        self.items, errors = items_format.load(self.engine.project.root)
        for name, error in errors.items():
            log.warning("Objet illisible (%s) : %s", name, error)

    # --- inventaire -------------------------------------------------------

    @property
    def contents(self) -> dict[str, int]:
        """L'inventaire : ``{objet: nombre}``, dans l'ordre où on les a eus."""
        return items_format.counts(self._game().get(MEMORY_KEY))

    def count(self, item: str) -> int:
        """Combien on a de ``item``."""
        return self.contents.get(item, 0)

    def has(self, item: str, count: int = 1) -> bool:
        """En a-t-on au moins ``count`` ?"""
        return self.count(item) >= max(1, int(count))

    def give(self, item: str, count: int = 1) -> int:
        """Donne ``count`` ``item`` au joueur (un seul pour un objet qui ne
        s'empile pas) ; rend le nombre ajouté (0 : objet inconnu, ou déjà là)."""
        spec = self.items.get(item)
        if spec is None:
            log.warning("Objet inconnu : %s", item)
            return 0
        contents = self.contents
        have = contents.get(item, 0)
        new = have + max(0, int(count)) if spec["stack"] else min(1, have + max(0, int(count)))
        if new == have:
            return 0
        contents[item] = new
        self._store(contents, item)
        return new - have

    def take(self, item: str, count: int = 1) -> bool:
        """Retire ``count`` ``item`` ; ``False`` (rien n'est retiré) s'il n'y en a pas assez."""
        count = max(1, int(count))
        contents = self.contents
        if contents.get(item, 0) < count:
            return False
        contents[item] -= count
        if contents[item] <= 0:
            del contents[item]
        self._store(contents, item)
        return True

    def can_use(self, item: str) -> bool:
        """L'objet a-t-il des actions quand on l'utilise ?"""
        spec = self.items.get(item)
        return bool(spec and spec.get("use"))

    def use(self, item: str) -> bool:
        """Le joueur utilise ``item`` : ses actions ``use`` (``"self"`` : le
        joueur), puis il est retiré s'il se consomme.

        Returns:
            ``False`` si on ne l'a pas, s'il ne s'utilise pas, ou si ses
            actions ont échoué (il n'est alors pas retiré).
        """
        if not self.has(item) or not self.can_use(item):
            return False
        spec = self.items[item]
        entities = getattr(self.engine, "entities", None)
        player = entities.player if entities is not None else None
        runner = getattr(self.engine, "actions", None)
        ok = runner is None or runner.run(spec["use"], entity=player.entity if player else None,
                                          source=f"objet {item}")
        if not ok:
            return False
        if spec.get("consume", True):
            self.take(item)
        self.engine.events.emit("inventory.used", item)
        return True

    # --- textes -----------------------------------------------------------

    def item_name(self, item: str) -> str:
        """Nom affiché (traduit) de ``item``."""
        spec = self.items.get(item)
        return self._text(spec.get("name") if spec else "") or item

    def description(self, item: str) -> str:
        """Description affichée (traduite) de ``item``."""
        spec = self.items.get(item)
        return self._text(spec.get("description") if spec else "")

    def _text(self, value) -> str:
        text = str(value or "")
        language = getattr(self.engine, "language", None)
        return language.text(text) if text and language is not None else text

    # --- interne ----------------------------------------------------------

    def _game(self) -> dict:
        scripts = getattr(self.engine, "scripts", None)
        return scripts.game if scripts is not None else self._memory

    def _store(self, contents: dict[str, int], item: str) -> None:
        self._game()[MEMORY_KEY] = dict(contents)
        self.engine.events.emit("inventory.changed", item, contents.get(item, 0))
