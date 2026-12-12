"""PickupManager : les objets que le joueur ramasse en passant dessus.

Une entité avec un composant ``Pickup`` (« Objet à ramasser » : pièce, clé,
cœur) est ramassée dès que le collider du joueur la touche (à ``reach``
pixels près ; son propre collider, sinon sa position). Alors, dans l'ordre :

- elle donne ``count`` fois l'objet ``item`` de l'inventaire (s'il y en a un) ;
- elle ajoute ``value`` à la variable de partie ``variable`` (``argent``
  pour la monnaie, ``pieces`` pour un compteur de pièces…) ;
- elle soigne le joueur de ``heal`` points ;
- elle fait ses ``actions`` (actions sans script, ``"self"`` : elle) ;
- elle joue son ``sound`` et une gerbe de particules (``effect``) ;
- elle quitte le jeu pour de bon : elle ne revient ni quand on repasse dans
  la scène, ni à la reprise d'une sauvegarde.

Publie ``"pickup.collected"`` (entité ramassée, joueur).
"""

from __future__ import annotations

import logging

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.health import collider_box

log = logging.getLogger(__name__)


class PickupManager(Manager):
    """Les objets à ramasser de la scène.

    Événements : écoute ``"scene.loaded"`` et ``"entity.removed"`` ; publie
    ``"pickup.collected"``.

    Attributes:
        pickups: entités qui ont un ``Pickup``, dans l'ordre de la scène.
    """

    name = "pickups"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.pickups: list[EntityData] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes et aux retraits."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("entity.added", self._on_added)

    def shutdown(self) -> None:
        """Oublie les objets."""
        self.pickups.clear()

    def update(self, dt: float) -> None:
        """Ramasse les objets que le joueur touche."""
        entities = getattr(self.engine, "entities", None)
        player = entities.player if entities is not None else None
        if player is None or not self.pickups:
            return
        health = getattr(self.engine, "health", None)
        if health is not None and health.is_dead(player.entity):
            return
        box = collider_box(player.entity)
        for pickup in list(self.pickups):
            reach = float(pickup.get_component("Pickup").props.get("reach", 4.0))
            if collider_box(pickup).gap(box) <= reach:
                self.collect(pickup, player.entity)

    # --- API --------------------------------------------------------------

    def collect(self, pickup: EntityData, player: EntityData) -> None:
        """Le joueur ``player`` ramasse ``pickup`` (voir le module)."""
        if pickup not in self.pickups:
            return
        self.pickups.remove(pickup)
        props = pickup.get_component("Pickup").props
        engine = self.engine
        item = str(props.get("item", "") or "")
        inventory = getattr(engine, "inventory", None)
        if item and inventory is not None:
            if item in inventory.items:
                inventory.give(item, max(1, int(props.get("count", 1))))
            else:
                log.warning("Objet inconnu pour %s : %s", pickup.name, item)
        actions: list = []
        variable = str(props.get("variable", "") or "")
        if variable:
            actions.append({"action": "add", "var": variable, "value": int(props.get("value", 1))})
        heal = int(props.get("heal", 0) or 0)
        if heal > 0 and getattr(engine, "health", None) is not None:
            engine.health.heal(player, heal)
        extra = props.get("actions") or []
        actions.extend(extra if isinstance(extra, list) else [extra])
        runner = getattr(engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=pickup, source=f"{pickup.name} (Pickup)")
        sound = str(props.get("sound", "") or "")
        if sound and getattr(engine, "sound", None) is not None:
            engine.sound.play(sound)
        effect = str(props.get("effect", "") or "")
        particles = getattr(engine, "particles", None)
        if effect and particles is not None:
            x, y = collider_box(pickup).center
            particles.burst(effect, x, y)
        engine.events.emit("pickup.collected", pickup, player)
        engine.remove_entity(pickup, forever=True)

    # --- interne -------------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.pickups = [e for e in scene.all_entities() if e.has_component("Pickup")]

    def _on_added(self, entity: EntityData) -> None:
        if entity.has_component("Pickup") and entity not in self.pickups:
            self.pickups.append(entity)

    def _on_removed(self, entity: EntityData) -> None:
        if entity in self.pickups:
            self.pickups.remove(entity)
