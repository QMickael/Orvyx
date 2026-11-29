"""Managers du moteur, un par domaine (voir ``Orvyx engine.txt``)."""

from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.camera import CameraManager
from orvyx.runtime.managers.physics import PhysicsManager
from orvyx.runtime.managers.render import RenderManager
from orvyx.runtime.managers.resources import ResourceManager
from orvyx.runtime.managers.world import WorldManager

#: Managers créés par défaut, dans l'ordre de mise à jour.
#: Le rendu vient en dernier : il dessine l'état laissé par les autres.
DEFAULT_MANAGERS: list[type[Manager]] = [
    ResourceManager,
    PhysicsManager,
    WorldManager,
    CameraManager,
    RenderManager,
]

__all__ = [
    "DEFAULT_MANAGERS", "CameraManager", "Manager", "PhysicsManager",
    "RenderManager", "ResourceManager", "WorldManager",
]
