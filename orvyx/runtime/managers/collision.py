"""CollisionManager : contacts et zones, publiés comme événements du jeu.

Les rappels de pymunk 7 (``Space.on_collision``) arrivent pendant le pas de
physique, où l'espace ne doit pas être modifié. Ils sont donc mis en file et
publiés par :meth:`CollisionManager.update`, juste après la physique :

- ``"trigger.enter"`` (zone, other) : ``other`` entre dans un capteur
  (zone d'une carte, ou collider marqué « capteur ») ;
- ``"trigger.exit"`` (zone, other) : ``other`` en sort ;
- ``"collision.begin"`` (a, b) : deux corps solides se touchent ;
- ``"collision.end"`` (a, b) : ils ne se touchent plus.

Chaque argument est un :class:`~orvyx.runtime.managers.physics.Collidable`.
Une entité à plusieurs colliders n'entre qu'une fois dans une zone.
"""

from __future__ import annotations

import logging
from collections import Counter

from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)


class CollisionManager(Manager):
    """Suivi des contacts entre ce que la physique contient.

    Événements : écoute ``"scene.loaded"`` (oublie les contacts) ; publie
    ``"trigger.enter"``, ``"trigger.exit"``, ``"collision.begin"`` et
    ``"collision.end"``.
    """

    name = "collision"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._pending: list[tuple[str, object, object]] = []
        # (capteur, autre) → nombre de paires de formes en contact.
        self._inside: Counter = Counter()
        self._contacts: Counter = Counter()

    def setup(self) -> None:
        """Branche les rappels sur l'espace de la physique."""
        self.engine.physics.space.on_collision(begin=self._begin, separate=self._separate)
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)

    def update(self, dt: float) -> None:
        """Publie les contacts survenus pendant le pas de physique."""
        pending, self._pending = self._pending, []
        for event, a, b in pending:
            log.debug("%s %r %r", event, a, b)
            self.engine.events.emit(event, a, b)

    def shutdown(self) -> None:
        """Oublie les contacts."""
        self._reset()

    # --- API --------------------------------------------------------------

    def inside(self, zone) -> list:
        """Ce qui se trouve dans le capteur ``zone``."""
        return [other for (z, other), n in self._inside.items() if z is zone and n > 0]

    def zones_of(self, entity: EntityData) -> list:
        """Capteurs dans lesquels se trouve ``entity``."""
        return [z for (z, other), n in self._inside.items()
                if n > 0 and other.entity is entity]

    def is_in_zone(self, entity: EntityData, name: str) -> bool:
        """``entity`` est-elle dans un capteur nommé ``name`` ?"""
        return any(z.name == name for z in self.zones_of(entity))

    # --- rappels pymunk ---------------------------------------------------

    def _pair(self, arbiter):
        physics = self.engine.physics
        a, b = (physics.collidable(s) for s in arbiter.shapes)
        if a is None or b is None or a is b:
            return None
        return a, b

    def _begin(self, arbiter, space, data) -> None:
        pair = self._pair(arbiter)
        if pair is None:
            return
        a, b = pair
        if a.sensor or b.sensor:
            for zone, other in ((a, b), (b, a)):
                if zone.sensor:
                    self._inside[(zone, other)] += 1
                    if self._inside[(zone, other)] == 1:
                        self._pending.append(("trigger.enter", zone, other))
            return
        key = (a, b) if id(a) <= id(b) else (b, a)
        self._contacts[key] += 1
        if self._contacts[key] == 1:
            self._pending.append(("collision.begin", a, b))

    def _separate(self, arbiter, space, data) -> None:
        pair = self._pair(arbiter)
        if pair is None:
            return
        a, b = pair
        if a.sensor or b.sensor:
            for zone, other in ((a, b), (b, a)):
                if zone.sensor and self._inside[(zone, other)] > 0:
                    self._inside[(zone, other)] -= 1
                    if self._inside[(zone, other)] == 0:
                        del self._inside[(zone, other)]
                        self._pending.append(("trigger.exit", zone, other))
            return
        key = (a, b) if id(a) <= id(b) else (b, a)
        if self._contacts[key] > 0:
            self._contacts[key] -= 1
            if self._contacts[key] == 0:
                del self._contacts[key]
                self._pending.append(("collision.end", a, b))

    # --- interne ----------------------------------------------------------

    def _on_scene_loaded(self, scene) -> None:
        self._reset()

    def _on_removed(self, entity: EntityData) -> None:
        """Oublie les contacts d'une entité qui quitte le jeu."""
        for counter in (self._inside, self._contacts):
            for pair in [p for p in counter if any(c.entity is entity for c in p)]:
                del counter[pair]
        self._pending = [e for e in self._pending
                         if not any(c.entity is entity for c in e[1:])]

    def _reset(self) -> None:
        self._pending.clear()
        self._inside.clear()
        self._contacts.clear()
