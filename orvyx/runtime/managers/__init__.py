"""Managers du moteur, un par domaine (voir ``Orvyx engine.txt``)."""

from orvyx.runtime.managers.animation import AnimationManager
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.camera import CameraManager
from orvyx.runtime.managers.collision import CollisionManager
from orvyx.runtime.managers.dialog import DialogManager
from orvyx.runtime.managers.entities import EntityManager
from orvyx.runtime.managers.input import InputManager
from orvyx.runtime.managers.language import LanguageManager
from orvyx.runtime.managers.level import LevelManager
from orvyx.runtime.managers.objects import ObjectManager
from orvyx.runtime.managers.physics import PhysicsManager
from orvyx.runtime.managers.render import RenderManager
from orvyx.runtime.managers.resources import ResourceManager
from orvyx.runtime.managers.screens import ScreenManager
from orvyx.runtime.managers.sound import SoundManager
from orvyx.runtime.managers.ui import UIManager
from orvyx.runtime.managers.world import WorldManager

#: Managers créés par défaut, dans l'ordre de mise à jour.
#: La langue vient tôt (les autres traduisent leurs textes dès leur mise en
#: place), les écrans juste après les entrées (un menu ouvert met le monde en
#: pause pour cette image même), les niveaux avant la physique (une nouvelle
#: scène est prête avant le pas), les dialogues avant les entités (le joueur
#: qui écoute ne bouge pas), le rendu en dernier : il dessine l'état laissé
#: par les autres.
DEFAULT_MANAGERS: list[type[Manager]] = [
    ResourceManager,
    LanguageManager,
    InputManager,
    ScreenManager,
    LevelManager,
    DialogManager,
    PhysicsManager,
    CollisionManager,
    WorldManager,
    EntityManager,
    ObjectManager,
    AnimationManager,
    CameraManager,
    SoundManager,
    UIManager,
    RenderManager,
]

__all__ = [
    "DEFAULT_MANAGERS", "AnimationManager", "CameraManager", "CollisionManager",
    "DialogManager", "EntityManager", "InputManager", "LanguageManager", "LevelManager",
    "Manager", "ObjectManager", "PhysicsManager", "RenderManager", "ResourceManager",
    "ScreenManager", "SoundManager", "UIManager", "WorldManager",
]
