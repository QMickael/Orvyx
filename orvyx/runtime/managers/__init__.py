"""Managers du moteur, un par domaine (voir ``Orvyx engine.txt``)."""

from orvyx.runtime.managers.ai import AIManager
from orvyx.runtime.managers.actions import ActionRunner
from orvyx.runtime.managers.animation import AnimationManager
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.camera import CameraManager
from orvyx.runtime.managers.checkpoints import CheckpointManager
from orvyx.runtime.managers.clicks import ClickManager
from orvyx.runtime.managers.collision import CollisionManager
from orvyx.runtime.managers.dialog import DialogManager
from orvyx.runtime.managers.economy import EconomyManager
from orvyx.runtime.managers.effects import EffectManager
from orvyx.runtime.managers.entities import EntityManager
from orvyx.runtime.managers.fog import FogManager
from orvyx.runtime.managers.health import HealthManager
from orvyx.runtime.managers.input import InputManager
from orvyx.runtime.managers.inventory import InventoryManager
from orvyx.runtime.managers.language import LanguageManager
from orvyx.runtime.managers.level import LevelManager
from orvyx.runtime.managers.lighting import LightingManager
from orvyx.runtime.managers.logic import LogicManager
from orvyx.runtime.managers.minimap import MinimapManager
from orvyx.runtime.managers.movers import MoverManager
from orvyx.runtime.managers.objects import ObjectManager
from orvyx.runtime.managers.parallax import ParallaxManager
from orvyx.runtime.managers.particles import ParticleManager
from orvyx.runtime.managers.physics import PhysicsManager
from orvyx.runtime.managers.pickups import PickupManager
from orvyx.runtime.managers.preferences import PreferencesManager
from orvyx.runtime.managers.projectiles import ProjectileManager
from orvyx.runtime.managers.puzzles import PuzzleManager
from orvyx.runtime.managers.quests import QuestManager
from orvyx.runtime.managers.render import RenderManager
from orvyx.runtime.managers.resources import ResourceManager
from orvyx.runtime.managers.saves import SaveManager
from orvyx.runtime.managers.score import ScoreManager
from orvyx.runtime.managers.screens import ScreenManager
from orvyx.runtime.managers.scripts import ScriptManager
from orvyx.runtime.managers.sound import SoundManager
from orvyx.runtime.managers.spawns import SpawnManager
from orvyx.runtime.managers.strategy import StrategyManager
from orvyx.runtime.managers.towers import TowerManager
from orvyx.runtime.managers.race import RaceManager
from orvyx.runtime.managers.transition import TransitionManager
from orvyx.runtime.managers.ui import UIManager
from orvyx.runtime.managers.units import UnitManager
from orvyx.runtime.managers.waves import WaveManager
from orvyx.runtime.managers.weather import WeatherManager
from orvyx.runtime.managers.world import WorldManager

#: Managers créés par défaut, dans l'ordre de mise à jour.
#: La langue vient tôt, suivie des réglages du joueur qui peuvent la changer
#: (les autres traduisent leurs textes dès leur mise en place), les écrans
#: juste après les entrées (un menu ouvert met le monde en pause pour cette
#: image même), puis les sauvegardes (« Continuer » reprend dans cette
#: image), les niveaux avant la physique (une nouvelle scène est prête avant
#: le pas), le fondu juste après (au noir, il fait les changements demandés,
#: que les niveaux finissent à l'image suivante), les actions sans script juste après (elles passent par les
#: niveaux, les dialogues, les écrans…), les graphes de nœuds après elles, les dialogues avant les entités (le joueur
#: qui écoute ne bouge pas), les scripts et les plateformes mobiles avant la
#: physique (ce qu'ils déplacent est pris en compte dans le pas), les particules après le monde
#: (les cartes sont chargées quand elles lisent leurs émetteurs), la météo
#: juste après (elle repart de particules vidées par la scène), la vie après
#: les entités, l'IA, les unités d'un jeu de stratégie et leur économie et l'IA des camps adverses (les coups au contact se jugent sur les positions de
#: cette image), les effets juste après (poison, fin d'un ralenti), les projectiles juste après (leurs impacts aussi), les générateurs
#: après les vagues (une copie entre avant les énigmes et les animations), les
#: clics et les tours juste après, l'éclairage après la caméra et les entités
#: (ses lampes suivent leur entité à sa place de cette image), le rendu
#: en dernier : il dessine l'état laissé par les autres.
DEFAULT_MANAGERS: list[type[Manager]] = [
    ResourceManager,
    LanguageManager,
    PreferencesManager,
    InputManager,
    ScreenManager,
    SaveManager,
    LevelManager,
    TransitionManager,
    ActionRunner,
    LogicManager,
    DialogManager,
    ScriptManager,
    MoverManager,
    PhysicsManager,
    CollisionManager,
    WorldManager,
    EntityManager,
    AIManager,
    UnitManager,
    EconomyManager,
    StrategyManager,
    HealthManager,
    EffectManager,
    ProjectileManager,
    CheckpointManager,
    PickupManager,
    WaveManager,
    SpawnManager,
    ClickManager,
    TowerManager,
    RaceManager,
    PuzzleManager,
    InventoryManager,
    QuestManager,
    ScoreManager,
    ObjectManager,
    AnimationManager,
    ParticleManager,
    WeatherManager,
    CameraManager,
    FogManager,
    MinimapManager,
    ParallaxManager,
    LightingManager,
    SoundManager,
    UIManager,
    RenderManager,
]

__all__ = [
    "AIManager", "DEFAULT_MANAGERS", "ActionRunner", "AnimationManager", "CameraManager", "CheckpointManager", "CollisionManager",
    "DialogManager", "EconomyManager", "EffectManager", "EntityManager", "FogManager", "HealthManager", "InputManager", "InventoryManager", "LanguageManager", "LevelManager", "LightingManager", "LogicManager", "MinimapManager", "MoverManager", "TransitionManager",
    "Manager", "ObjectManager", "ParallaxManager", "ParticleManager", "PhysicsManager", "PickupManager", "PreferencesManager", "ProjectileManager", "PuzzleManager", "QuestManager",
    "RenderManager",
    "ResourceManager", "SaveManager", "ScoreManager", "ScreenManager", "ScriptManager", "SoundManager", "SpawnManager", "StrategyManager", "ClickManager", "TowerManager", "RaceManager", "UIManager", "UnitManager",
    "WaveManager", "WeatherManager", "WorldManager",
]
