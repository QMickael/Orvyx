"""CheckpointManager : points de reprise et retour du joueur.

Une zone de carte avec la propriété ``checkpoint`` (vraie) est un **point de
reprise** : quand le joueur y entre, l'endroit où il se tient est retenu pour
la scène courante, dans la mémoire de la partie (il est donc sauvegardé avec
elle et oublié par une nouvelle partie).

Le joueur y revient :

- quand la scène **recommence** après une défaite (``restart`` : « Recommencer »
  du menu de défaite) ;
- quand il touche une zone dangereuse qui le **replace** (propriété ``reprise``
  d'une zone à ``degats``, voir :mod:`~orvyx.runtime.managers.health`) : un trou,
  de la lave ;
- par :meth:`CheckpointManager.respawn` (action ``respawn``).

Sans point de reprise atteint dans la scène, il revient là où il est entré
dans la scène. Publie ``"checkpoint.reached"`` (nom de la zone) et
``"player.respawned"`` (joueur).
"""

from __future__ import annotations

import logging

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Propriétés de zone qui en font un point de reprise.
CHECKPOINT_KEYS = ("checkpoint", "point_de_reprise")
#: Clé des points de reprise dans la mémoire de la partie (scène → (x, y)).
MEMORY_KEY = "reprise"


def truthy(value) -> bool:
    """Valeur de propriété Tiled vraie (``True``, ``"true"``, ``"oui"``, ``1``) ?"""
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "oui", "vrai")
    return bool(value)


class CheckpointManager(Manager):
    """Points de reprise de la partie.

    Événements : écoute ``"scene.loaded"``, ``"trigger.enter"`` et
    ``"game.restart"`` ; publie ``"checkpoint.reached"`` et ``"player.respawned"``.

    Attributes:
        start: là où le joueur est entré dans la scène courante.
    """

    name = "checkpoints"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.start: tuple[float, float] | None = None
        self._memory: dict = {}                     # sans ScriptManager (tests)
        self._after_load = False                    # reprise à faire une fois la scène rechargée

    def setup(self) -> None:
        """S'abonne aux scènes, aux zones et aux reprises."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("trigger.enter", self._on_enter)
        events.subscribe("game.restart", self._on_restart)

    # --- API --------------------------------------------------------------

    @property
    def memory(self) -> dict:
        """Mémoire de la partie (celle des scripts)."""
        scripts = getattr(self.engine, "scripts", None)
        return scripts.game if scripts is not None else self._memory

    @property
    def checkpoint(self) -> tuple[float, float] | None:
        """Point de reprise atteint dans la scène courante (``None`` : aucun)."""
        point = self.memory.get(MEMORY_KEY, {}).get(self._scene_key())
        if isinstance(point, (list, tuple)) and len(point) == 2:
            return float(point[0]), float(point[1])
        return None

    def reach(self, x: float, y: float, name: str = "") -> None:
        """Retient ``(x, y)`` comme point de reprise de la scène courante
        (rien ne change si c'est déjà la zone ``name`` qui le donne)."""
        saved = self.memory.setdefault(MEMORY_KEY, {})
        key = self._scene_key()
        if name and saved.get(f"{key}#zone") == name:
            return                                  # revenu au même drapeau
        saved[key] = [float(x), float(y)]
        if name:
            saved[f"{key}#zone"] = name
        log.info("Point de reprise : %s (%.0f, %.0f)", name, x, y)
        self.engine.events.emit("checkpoint.reached", name)

    def respawn(self, entity: EntityData | None = None) -> bool:
        """Ramène le joueur (ou ``entity``) au point de reprise de la scène,
        sinon là où il y est entré ; sa vitesse est remise à zéro.

        Returns:
            ``False`` s'il n'y a ni joueur ni point où revenir.
        """
        if entity is None:
            entities = getattr(self.engine, "entities", None)
            actor = entities.player if entities is not None else None
            entity = actor.entity if actor is not None else None
        point = self.checkpoint or self.start
        if entity is None or point is None:
            return False
        translate(entity, point[0] - entity.x, point[1] - entity.y)
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            physics.stop(entity)
        camera = getattr(self.engine, "camera", None)
        if camera is not None:
            camera.snap()
        self.engine.events.emit("player.respawned", entity)
        return True

    # --- interne -------------------------------------------------------------

    def _scene_key(self) -> str:
        path = getattr(self.engine, "scene_path", None)
        if path is None:
            return ""
        try:
            return path.relative_to(self.engine.project.root).as_posix()
        except (ValueError, AttributeError, TypeError):
            return str(path)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        player = next((e for e in scene.all_entities() if roles.is_player(e)), None)
        self.start = (player.x, player.y) if player is not None else None
        if self._after_load:
            self._after_load = False
            self.respawn()

    def _on_restart(self) -> None:
        """La scène recommence : au point de reprise, une fois rechargée."""
        level = getattr(self.engine, "level", None)
        if level is not None and getattr(level, "pending", None) is not None:
            self._after_load = True
        else:
            self.respawn()

    def _on_enter(self, zone, other) -> None:
        entity = getattr(other, "entity", None)
        if entity is None or not roles.is_player(entity):
            return
        properties = zone.properties
        if any(truthy(properties.get(k)) for k in CHECKPOINT_KEYS):
            self.reach(entity.x, entity.y, zone.name)
