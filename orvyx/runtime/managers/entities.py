"""EntityManager : joueur, PNJ et ennemis de la scène.

Le rôle de chaque entité est lu dans la scène (voir :mod:`orvyx.runtime.roles`).
Le joueur se déplace avec les actions ``move_*`` de l'InputManager, à la
vitesse de son ``PlayerController`` ; ses sous-entités (caméra…) le suivent.
S'il a un corps physique dynamique (``RigidBody``), c'est sa vitesse qui est
réglée et la physique l'arrête contre les murs ; sinon il est déplacé
directement, sans collision. Pendant un dialogue, il ne bouge pas.

Sur une carte isométrique, il va en huit directions **à l'écran** : pousser
à droite le mène à droite de l'écran (en diagonale dans la carte). Avec
« Suivre les axes isométriques » (``iso_axes`` du ``PlayerController``),
droite et gauche suivent l'axe ``x`` de la carte, haut et bas l'axe ``y``
(des diagonales de l'écran).

Toujours en isométrique, chaque entité animée a une **ombre** au sol (une
ellipse sombre sous ses pieds), qui aide à lire où elle se tient.
"""

from __future__ import annotations

from dataclasses import dataclass

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import Drawable
from orvyx.runtime.sprites import SPRITE_LAYER_BASE, create_sprite, sync_sprite
from orvyx.runtime.tree import translate

#: Vitesse du joueur sans PlayerController (pixels par seconde).
DEFAULT_SPEED = 64.0
#: Largeur de l'ombre (isométrique), en part de celle de l'image.
SHADOW_WIDTH = 1.1
#: Couleur de l'ombre.
SHADOW_COLOR = (0, 0, 0, 90)


@dataclass
class Actor:
    """Une entité animée par le moteur.

    Attributes:
        entity: l'entité de la scène (sa position est modifiée en jeu).
        kind: ``"player"``, ``"npc"`` ou ``"enemy"``.
        drawable: son image, ``None`` si elle n'en a pas.
        speed: vitesse en pixels par seconde.
        facing: direction regardée (``"down"``, ``"left"``, ``"right"``, ``"up"``).
        moving: se déplace-t-elle pendant cette image ?
        attacking: temps qui reste au clip ``attack`` (voir
            :meth:`~orvyx.runtime.managers.health.HealthManager.attack`).
        boost: multiplicateur de vitesse en cours (:meth:`EntityManager.boost`).
        boost_time: temps qui lui reste, en secondes.
        iso_axes: en isométrique, suit les axes de la carte plutôt que ceux de l'écran.
        shadow: son ombre au sol (isométrique), ``None`` sinon.
    """

    entity: EntityData
    kind: str
    drawable: Drawable | None = None
    speed: float = DEFAULT_SPEED
    facing: str = "down"
    moving: bool = False
    attacking: float = 0.0
    boost: float = 1.0
    boost_time: float = 0.0
    iso_axes: bool = False
    shadow: object | None = None


class EntityManager(Manager):
    """Entités de la scène courante.

    Événements : écoute ``"scene.loaded"`` (reconstruit les entités).

    Attributes:
        actors: entités, dans l'ordre de la scène.
    """

    name = "entities"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.actors: list[Actor] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)

    def shutdown(self) -> None:
        """Retire les entités."""
        self.clear()

    def clear(self) -> None:
        """Retire les entités et leurs images."""
        animation = getattr(self.engine, "animation", None)
        for actor in self.actors:
            if animation is not None:
                animation.detach(actor.entity)
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self.actors.clear()

    def update(self, dt: float) -> None:
        """Déplace les joueurs, choisit leurs animations, recale les images."""
        for actor in self.actors:
            if actor.kind == "player":
                self._drive(actor, dt)
            if actor.drawable is not None:
                sync_sprite(actor.drawable, actor.entity, self.engine)
            if actor.shadow is not None:
                actor.shadow.place(actor.entity.x, actor.entity.y)

    # --- API --------------------------------------------------------------

    @property
    def players(self) -> list[Actor]:
        """Les entités pilotées par le joueur."""
        return [a for a in self.actors if a.kind == "player"]

    @property
    def player(self) -> Actor | None:
        """Le premier joueur, ``None`` s'il n'y en a pas."""
        players = self.players
        return players[0] if players else None

    def find(self, uid: str) -> Actor | None:
        """Entité d'uid ``uid``."""
        return next((a for a in self.actors if a.entity.uid == uid), None)

    def boost(self, entity: EntityData, factor: float, duration: float) -> bool:
        """Accélère le joueur ``entity`` : sa vitesse est multipliée par ``factor``
        pendant ``duration`` secondes (un nouvel élan remplace le précédent).

        Returns:
            ``False`` si l'entité n'est pas pilotée par le joueur.
        """
        actor = self.find(entity.uid)
        if actor is None or actor.kind != "player":
            return False
        actor.boost, actor.boost_time = max(0.0, float(factor)), max(0.0, float(duration))
        return True

    def move(self, actor: Actor, dx: float, dy: float) -> None:
        """Déplace ``actor`` et ses sous-entités de ``(dx, dy)``, sans collision."""
        translate(actor.entity, dx, dy)

    # --- interne ----------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            if not roles.is_actor(entity):
                continue
            actor = Actor(entity=entity, kind=roles.kind(entity))
            controller = entity.get_component("PlayerController")
            if controller is not None:
                actor.speed = float(controller.props.get("speed", DEFAULT_SPEED))
                actor.iso_axes = bool(controller.props.get("iso_axes", False))
            actor.drawable = create_sprite(self.engine, self, entity)
            actor.shadow = self._shadow(actor)
            self.actors.append(actor)

    def _shadow(self, actor: Actor):
        """Ombre au sol d'une entité animée, sur une carte isométrique."""
        world = getattr(self.engine, "world", None)
        render = getattr(self.engine, "render", None)
        if actor.drawable is None or render is None or getattr(world, "projection", None) is None:
            return None
        width = max(12.0, abs(actor.drawable.width) * SHADOW_WIDTH)
        return render.add_shadow(self, actor.entity.x, actor.entity.y, width,
                                 SHADOW_COLOR, layer=SPRITE_LAYER_BASE - 1)

    def _on_removed(self, entity: EntityData) -> None:
        actor = self.find(entity.uid)
        if actor is None:
            return
        animation = getattr(self.engine, "animation", None)
        if animation is not None:
            animation.detach(entity)
        if actor.drawable is not None:
            actor.drawable.delete()
        if actor.shadow is not None:
            actor.shadow.delete()
        self.actors.remove(actor)

    def _drive(self, actor: Actor, dt: float) -> None:
        dx, dy = self.engine.input.axis()
        dialog = getattr(self.engine, "dialog", None)
        health = getattr(self.engine, "health", None)
        if dialog is not None and dialog.active:       # il écoute : il ne bouge pas
            dx = dy = 0.0
        if health is not None and health.is_dead(actor.entity):    # à terre
            dx = dy = 0.0
        actor.moving = (dx, dy) != (0.0, 0.0)
        projection = getattr(getattr(self.engine, "world", None), "projection", None)
        if projection is not None and actor.moving and not actor.iso_axes:
            dx, dy = projection.map_vector(dx, dy)      # la direction voulue à l'écran
        speed = actor.speed
        if actor.boost_time > 0.0:
            speed *= actor.boost
            actor.boost_time -= dt
            if actor.boost_time < 1e-6:                  # fini (sans reste d'arrondi)
                actor.boost_time = 0.0
        vx, vy = dx * speed, dy * speed
        physics = getattr(self.engine, "physics", None)
        if physics is None or not physics.set_velocity(actor.entity, vx, vy):
            if actor.moving:
                self.move(actor, vx * dt, vy * dt)
        if actor.moving:
            actor.facing = facing(dx, dy, actor.facing)
        animation = getattr(self.engine, "animation", None)
        actor.attacking = max(0.0, actor.attacking - dt)
        if animation is not None:
            clip = "attack" if actor.attacking > 0.0 else "walk" if actor.moving else "idle"
            animation.play(actor.entity, clip, actor.facing,
                           motion=(dx, dy) if actor.moving else None)


def facing(dx: float, dy: float, current: str) -> str:
    """Direction regardée pour un déplacement ``(dx, dy)`` (y vers le bas).

    L'axe dominant l'emporte ; en diagonale parfaite, la direction actuelle
    est gardée si elle fait partie des deux, sinon la verticale.
    """
    horizontal = "right" if dx > 0 else "left"
    vertical = "down" if dy > 0 else "up"
    if abs(dx) > abs(dy):
        return horizontal
    if abs(dy) > abs(dx):
        return vertical
    return current if current in (horizontal, vertical) else vertical

