"""LevelManager : passage d'une scène (d'une carte) à l'autre.

Une zone de carte (calque « Événements ») dont la propriété ``cible`` (ou
``target``, ``scene``) nomme un fichier de scène y envoie le joueur quand il
y entre. La propriété ``arrivee`` (ou ``arrivée``, ``spawn``) nomme le point
de la nouvelle carte où il apparaît (un objet de carte de ce nom : un point,
ou le centre d'une zone) ; sans elle, il garde la place qu'il a dans la
nouvelle scène.

Le changement a lieu au début de l'image suivante, jamais pendant le pas de
physique ou la publication d'un événement. La santé (composant ``Health``)
du joueur le suit d'une scène à l'autre.
"""

from __future__ import annotations

import logging

from orvyx.core.scene import ComponentData, EntityData
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

TARGET_KEYS = ("cible", "target", "scene")
SPAWN_KEYS = ("arrivee", "arrivée", "spawn")

#: Composants du joueur gardés d'une scène à l'autre.
CARRIED_COMPONENTS = ("Health",)

#: Après une arrivée, les zones sont ignorées ce temps-là (secondes) :
#: arriver sur une porte ne renvoie pas aussitôt en arrière.
ARRIVAL_GRACE = 0.3


def _first(props: dict, keys: tuple[str, ...]) -> str:
    for k in keys:
        value = props.get(k)
        if value:
            return str(value)
    return ""


class LevelManager(Manager):
    """Changements de scène.

    Événements : écoute ``"trigger.enter"`` (portes) ; publie
    ``"level.changed"`` (scene, spawn) après un changement réussi.

    Attributes:
        pending: changement demandé, ``(cible, arrivée)``, fait à la prochaine image.
    """

    name = "level"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.pending: tuple[int | str, str, bool] | None = None
        self._grace = 0.0

    def setup(self) -> None:
        """Écoute les zones."""
        self.engine.events.subscribe("trigger.enter", self._on_trigger)

    def update(self, dt: float) -> None:
        """Fait le changement demandé."""
        self._grace = max(0.0, self._grace - dt)
        if self.pending is not None:
            target, spawn, carry = self.pending
            self.pending = None
            self.change(target, spawn, carry=carry)

    # --- API --------------------------------------------------------------

    def goto(self, target: int | str, spawn: str = "", *, carry: bool = True) -> None:
        """Demande d'aller à la scène ``target`` (rang ou fichier), au point ``spawn``.

        Args:
            carry: le joueur garde sa santé (``False`` : nouvelle partie).
        """
        self.pending = (target, spawn, carry)

    def change(self, target: int | str, spawn: str = "", *, carry: bool = True) -> bool:
        """Change de scène tout de suite (à éviter pendant un pas de physique :
        préférer :meth:`goto`).

        Returns:
            ``False`` si la scène est introuvable ou illisible (on reste où l'on est).
        """
        carried = self._carried() if carry else []
        try:
            scene = self.engine.load_scene(target)
        except Exception as e:  # noqa: BLE001 — une porte cassée ne doit pas arrêter le jeu
            log.warning("Changement de scène impossible (%s) : %s", target, e)
            return False
        player = self._player()
        if player is not None:
            for component in carried:
                existing = player.get_component(component.type_id)
                if existing is None:
                    player.components.append(component)
                else:
                    existing.props.update(component.props)
        if spawn and not self.place_player(spawn):
            log.warning("Point d'arrivée introuvable : %s", spawn)
        self._grace = ARRIVAL_GRACE
        self.engine.events.emit("level.changed", scene, spawn)
        return True

    def spawn_point(self, name: str) -> tuple[float, float] | None:
        """Position dans le monde de l'objet de carte ``name`` (point, ou centre d'une zone)."""
        world = getattr(self.engine, "world", None)
        if world is None:
            return None
        for loaded in world.maps:
            ox, oy = loaded.bounds[0], loaded.bounds[1]
            transform = loaded.entity.get_component("Transform")
            props = transform.props if transform is not None else {}
            sx, sy = float(props.get("scale_x", 1.0)), float(props.get("scale_y", 1.0))
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    if obj.name == name:
                        return (ox + (obj.x + obj.width / 2) * sx,
                                oy + (obj.y + obj.height / 2) * sy)
        return None

    def place_player(self, name: str) -> bool:
        """Place le joueur (et ses sous-entités) au point ``name``."""
        point = self.spawn_point(name)
        player = self._player()
        if point is None or player is None:
            return False
        translate(player, point[0] - player.x, point[1] - player.y)
        return True

    # --- interne ----------------------------------------------------------

    def _player(self) -> EntityData | None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        return actor.entity if actor is not None else None

    def _carried(self) -> list:
        player = self._player()
        if player is None:
            return []
        return [ComponentData.from_dict(c.to_dict()) for c in player.components
                if c.type_id in CARRIED_COMPONENTS]

    def _on_trigger(self, zone, other) -> None:
        if self._grace > 0 or other.entity is None or not roles.is_player(other.entity):
            return
        target = _first(zone.properties, TARGET_KEYS)
        if target:
            self.goto(target, _first(zone.properties, SPAWN_KEYS))
