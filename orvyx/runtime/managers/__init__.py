"""Managers du moteur, un par domaine (voir ``Orvyx engine.txt``)."""

from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.physics import PhysicsManager

#: Managers créés par défaut, dans l'ordre de mise à jour.
DEFAULT_MANAGERS: list[type[Manager]] = [
    PhysicsManager,
]

__all__ = ["DEFAULT_MANAGERS", "Manager", "PhysicsManager"]
