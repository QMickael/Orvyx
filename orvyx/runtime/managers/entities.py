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

**Déplacement à la souris** (« Déplacement à la souris », ``click_to_move``
du ``PlayerController``) : un clic sur la carte y envoie le joueur, en
contournant les murs (la recherche de chemin de l'IA) ; une marque au sol
montre où il va. Une touche de déplacement reprend la main. Ça marche en
orthogonal comme en isométrique.

**Jeu de plateforme** : quand le projet active la gravité et que le joueur a
un corps dynamique, les flèches ne règlent que sa vitesse horizontale ; la
gravité le fait tomber et l'action ``jump`` le fait sauter, à la hauteur
``jump_height`` du ``PlayerController`` (plus ``air_jumps`` sauts en l'air).
Le saut est indulgent : il part encore juste après avoir quitté un bord
(:data:`COYOTE_TIME`) et quand on appuie juste avant d'atterrir
(:data:`JUMP_BUFFER`) ; relâcher la touche pendant la montée l'écourte. Les
clips ``jump`` (montée) et ``fall`` (chute) sont joués en l'air s'ils
existent. Publie ``"entity.jumped"`` (entité) à chaque saut.

**Shoot'em up** : avec « Reste dans l'écran » (``on_screen`` du
``PlayerController``), le joueur est emporté par le défilement automatique
de la caméra (voir :mod:`~orvyx.runtime.managers.camera`) et ne sort pas de
la vue : ses flèches le déplacent dans l'écran. Coincé par un mur et sorti
de la vue de plus de :data:`CRUSH_MARGIN` pixels, il est écrasé : il perd
toute sa vie (``"player.crushed"``).

**Course vue de dessus** : avec « Déplacement » à « Véhicule »
(``steering`` du ``PlayerController``), il se conduit comme une voiture
(voir :mod:`~orvyx.runtime.vehicle`) : haut accélère, bas freine puis
recule, gauche et droite tournent. La rotation de son Transform suit son
cap ; la surface du sol sous lui (``WorldManager.surface_at``) le ralentit
ou le fait glisser.

Posé sur une plateforme mobile, il est emmené avec elle. Bas + saut sur une
plateforme traversable le fait descendre à travers (voir
:mod:`~orvyx.runtime.managers.physics`).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.effects import speed_factor
from orvyx.runtime.managers.health import Box, collider_box
from orvyx.runtime.managers.render import Drawable
from orvyx.runtime.sprites import SPRITE_LAYER_BASE, create_sprite, sync_sprite
from orvyx.runtime.tree import translate
from orvyx.runtime.vehicle import Vehicle

#: Vitesse du joueur sans PlayerController (pixels par seconde).
DEFAULT_SPEED = 64.0
#: Largeur de l'ombre (isométrique), en part de celle de la partie visible de
#: l'image (sa première image, pour une planche animée).
SHADOW_WIDTH = 1.1
#: Couleur de l'ombre.
SHADOW_COLOR = (0, 0, 0, 90)
#: Déplacement à la souris : à cette distance d'un point (pixels du monde), il y est.
ROUTE_ARRIVE = 2.0
#: Sans approcher du prochain point pendant ce temps (secondes) : il renonce.
ROUTE_GIVE_UP = 0.75
#: Marque au sol de la destination : largeur et couleur.
MARK_WIDTH = 16.0
MARK_COLOR = (255, 255, 255, 150)
#: Hauteur de saut par défaut (pixels).
DEFAULT_JUMP_HEIGHT = 72.0
#: Plateforme : on peut encore sauter ce temps après avoir quitté le sol (s).
COYOTE_TIME = 0.1
#: Plateforme : une pression aussi tôt avant d'atterrir saute à l'atterrissage (s).
JUMP_BUFFER = 0.12
#: Plateforme : relâcher le saut pendant la montée garde cette part de la vitesse.
JUMP_CUT = 0.45
#: Shoot'em up : sorti de la vue de plus de ces pixels, le joueur est écrasé.
CRUSH_MARGIN = 4.0
#: Plateforme : juste après un saut, le contact avec le sol est ignoré ce temps (s).
GROUND_LOCK = 0.08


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
        click_to_move: va où l'on clique (voir le module).
        route: points du monde qui restent à suivre jusqu'au clic.
        mark: marque au sol de la destination, ``None`` sans destination.
        jump_height: plateforme : hauteur d'un saut (pixels).
        air_jumps: plateforme : sauts permis en l'air avant d'atterrir.
        grounded: plateforme : posé sur le sol pendant cette image.
        jumps_left: plateforme : sauts en l'air qui restent.
        sides: ne regarde qu'à gauche ou à droite (beat'em up, jeu de
            plateforme) : sa planche n'a que ces directions, ou son Brain
            retourne son image (``turn``) ; voir :func:`sides_only`.
        guard: le joueur peut se mettre en garde (``PlayerController.guard``) ;
            ``guarding`` : il l'est pendant cette image.
        attack_clip: clip du coup en cours (``attack``, ``attack2``… dans une suite).
        on_screen: emporté par le défilement, il reste dans la vue (shoot'em up).
        vehicle: se conduit comme un véhicule (``steering`` « vehicle »), ``None`` sinon.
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
    click_to_move: bool = False
    route: list[tuple[float, float]] = field(default_factory=list)
    mark: object | None = None
    jump_height: float = DEFAULT_JUMP_HEIGHT
    air_jumps: int = 0
    grounded: bool = False
    jumps_left: int = 0
    sides: bool = False
    guard: bool = False
    guarding: bool = False
    attack_clip: str = "attack"
    on_screen: bool = False
    vehicle: Vehicle | None = None
    _coyote: float = 0.0
    _buffer: float = 0.0
    _lock: float = 0.0
    _rising: bool = False
    _best: float = math.inf
    _waiting: float = 0.0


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
        self.engine.events.subscribe("entity.added", self._add)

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
                lift = actor.drawable.lift if actor.drawable is not None else 0.0
                actor.shadow.place(actor.entity.x, actor.entity.y, lift=lift)
                # Sur une estrade, juste sous lui (au-dessus du bloc qui le porte).
                actor.shadow.set_layer(actor.drawable.layer - 1 if lift and actor.drawable
                                       else SPRITE_LAYER_BASE - 1)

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

    def action_clip(self, actor: Actor, fallback: str) -> str:
        """Clip à jouer pour ``actor`` : son coup en cours (``attack``,
        ``attack2``…), étourdi (``hurt``), en garde (``guard``) ; sinon
        ``fallback`` (``walk``, ``idle``). Un clip sans images est sauté."""
        animation = getattr(self.engine, "animation", None)
        health = getattr(self.engine, "health", None)

        def has(clip: str) -> bool:
            return animation is not None and animation.has_clip(actor.entity, clip)

        if actor.attacking > 0.0:
            return actor.attack_clip if has(actor.attack_clip) else "attack"
        if health is not None and health.is_stunned(actor.entity) and has("hurt"):
            return "hurt"
        if actor.guarding and has("guard"):
            return "guard"
        return fallback

    def move(self, actor: Actor, dx: float, dy: float) -> None:
        """Déplace ``actor`` et ses sous-entités de ``(dx, dy)``, sans collision."""
        translate(actor.entity, dx, dy)

    # --- interne ----------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            self._add(entity)

    def _add(self, entity: EntityData) -> None:
        """Personnage de ``entity`` (rien si ce n'en est pas un, ou s'il existe)."""
        if roles.is_actor(entity) and self.find(entity.uid) is None:
            actor = Actor(entity=entity, kind=roles.kind(entity))
            controller = entity.get_component("PlayerController")
            if controller is not None:
                actor.speed = float(controller.props.get("speed", DEFAULT_SPEED))
                actor.iso_axes = bool(controller.props.get("iso_axes", False))
                actor.click_to_move = bool(controller.props.get("click_to_move", False))
                actor.jump_height = max(0.0, float(controller.props.get("jump_height",
                                                                         DEFAULT_JUMP_HEIGHT)))
                actor.air_jumps = max(0, int(controller.props.get("air_jumps", 0)))
                actor.guard = bool(controller.props.get("guard", False))
                actor.on_screen = bool(controller.props.get("on_screen", False))
                if controller.props.get("steering") == "vehicle":
                    actor.vehicle = vehicle_of(entity, controller.props, actor.speed)
            actor.sides = sides_only(entity)
            if actor.sides:
                actor.facing = "right"
            actor.drawable = create_sprite(self.engine, self, entity)
            actor.shadow = self._shadow(actor)
            self.actors.append(actor)

    def _shadow(self, actor: Actor):
        """Ombre au sol d'une entité animée, sur une carte isométrique."""
        world = getattr(self.engine, "world", None)
        render = getattr(self.engine, "render", None)
        if actor.drawable is None or render is None or getattr(world, "projection", None) is None:
            return None
        drawable = actor.drawable
        width = abs(drawable.width)
        resources = getattr(self.engine, "resources", None)
        part = resources.opaque_width(drawable.image, drawable.region) if resources and drawable.image else None
        if part is not None:
            width *= part                                  # la silhouette, pas la case de la planche
        width = max(12.0, width * SHADOW_WIDTH)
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
        self.stop_route(actor)
        self.actors.remove(actor)

    def _platformer(self, actor: Actor) -> bool:
        """Le joueur se pilote-t-il en plateforme (gravité, corps dynamique,
        vue de côté) ?"""
        physics = getattr(self.engine, "physics", None)
        if physics is None or getattr(getattr(self.engine, "world", None), "projection", None):
            return False
        body = physics.body_of(actor.entity)
        return body is not None and body.dynamic and physics.gravity_of(actor.entity) > 0.0

    def _drive_platformer(self, actor: Actor, dt: float) -> None:
        """Plateforme : course, saut indulgent, saut écourté, clips en l'air."""
        physics, inp = self.engine.physics, self.engine.input
        dx = inp.axis()[0]
        speed = actor.speed * speed_factor(self.engine, actor.entity)
        if actor.boost_time > 0.0:
            speed *= actor.boost
            actor.boost_time -= dt
            if actor.boost_time < 1e-6:
                actor.boost_time = 0.0
        dialog = getattr(self.engine, "dialog", None)
        health = getattr(self.engine, "health", None)
        stopped = ((dialog is not None and dialog.active)
                   or (health is not None and (health.is_dead(actor.entity)
                                               or health.is_stunned(actor.entity))))
        actor.guarding = (actor.guard and not stopped and actor.grounded
                          and self.engine.input.is_down("guard"))
        if stopped or actor.guarding:
            dx = 0.0
        entity = actor.entity
        actor._lock = max(0.0, actor._lock - dt)
        actor.grounded = actor._lock == 0.0 and physics.on_ground(entity)
        if actor.grounded:
            actor._coyote, actor.jumps_left = COYOTE_TIME, actor.air_jumps
        else:
            actor._coyote = max(0.0, actor._coyote - dt)
        if not stopped and inp.pressed("jump") and inp.axis()[1] > 0.5 \
                and actor.grounded and physics.drop_through(entity):
            actor.grounded, actor._coyote, actor._lock = False, 0.0, GROUND_LOCK   # il descend
        elif not stopped and inp.pressed("jump"):
            actor._buffer = JUMP_BUFFER
        else:
            actor._buffer = max(0.0, actor._buffer - dt)
        if actor._buffer > 0.0 and (actor._coyote > 0.0 or actor.jumps_left > 0):
            if actor._coyote > 0.0:
                actor._coyote = 0.0
            else:
                actor.jumps_left -= 1
            gravity = physics.gravity_of(entity)
            physics.jump(entity, math.sqrt(2.0 * gravity * actor.jump_height))
            actor._buffer, actor._lock, actor._rising = 0.0, GROUND_LOCK, True
            actor.grounded = False
            self.engine.events.emit("entity.jumped", entity)
        vy = physics.vertical_speed(entity)
        if actor._rising and vy < 0.0 and not inp.is_down("jump"):
            physics.set_vertical_speed(entity, vy * JUMP_CUT)   # touche lâchée : saut court
            actor._rising = False
        elif vy >= 0.0:
            actor._rising = False
        carried_x = 0.0
        if actor.grounded:                               # emmené par sa plateforme
            carried_x, carried_y = physics.ground_velocity(entity)
            if carried_y != 0.0:
                physics.set_vertical_speed(entity, carried_y)
        physics.set_run(entity, dx * speed + carried_x)
        actor.moving = dx != 0.0
        if actor.moving:
            actor.facing = "right" if dx > 0.0 else "left"
        animation = getattr(self.engine, "animation", None)
        actor.attacking = max(0.0, actor.attacking - dt)
        if animation is None:
            return
        clip = self.action_clip(actor, "walk" if actor.moving else "idle")
        if clip in ("walk", "idle") and not actor.grounded:
            air = "jump" if vy < 0.0 else "fall"
            if animation.has_clip(entity, air):
                clip = air
        animation.play(entity, clip, actor.facing,
                       motion=(dx, 0.0) if actor.moving else None)

    def _drive_vehicle(self, actor: Actor, dt: float) -> None:
        """Course vue de dessus : gaz, frein, volant, surface du sol."""
        vehicle, entity = actor.vehicle, actor.entity
        physics = getattr(self.engine, "physics", None)
        real = physics.velocity_of(entity) if physics is not None else None
        if real is not None and physics.body_of(entity).dynamic:
            vehicle.hit(*real)                           # un mur l'a peut-être arrêté
        dialog = getattr(self.engine, "dialog", None)
        health = getattr(self.engine, "health", None)
        stopped = ((dialog is not None and dialog.active)
                   or (health is not None and (health.is_dead(entity)
                                               or health.is_stunned(entity))))
        race = getattr(self.engine, "race", None)
        stopped = stopped or (race is not None and race.holding)   # sur la grille de départ
        steer, throttle = (0.0, 0.0) if stopped else self.engine.input.driving()
        top = vehicle.max_speed
        vehicle.max_speed = top * speed_factor(self.engine, entity)
        if actor.boost_time > 0.0:                       # élan : plus vite un moment
            vehicle.max_speed *= actor.boost
            actor.boost_time = max(0.0, actor.boost_time - dt)
        world = getattr(self.engine, "world", None)
        surface = world.surface_at(entity.x, entity.y) if world is not None else None
        vx, vy = vehicle.step(throttle, steer, dt, surface)
        vehicle.max_speed = top
        if physics is None or not physics.set_velocity(entity, vx, vy):
            if (vx, vy) != (0.0, 0.0):
                self.move(actor, vx * dt, vy * dt)
        transform = entity.get_component("Transform")
        if transform is not None:
            transform.props["rotation"] = round(vehicle.heading, 3)
        actor.moving = abs(vehicle.speed) > 1.0
        animation = getattr(self.engine, "animation", None)
        if animation is not None:
            animation.play(entity, "walk" if actor.moving else "idle", actor.facing)

    def _drive(self, actor: Actor, dt: float) -> None:
        if actor.vehicle is not None:
            self._drive_vehicle(actor, dt)
            return
        if self._platformer(actor):
            self.stop_route(actor)
            self._drive_platformer(actor, dt)
            return
        dx, dy = self.engine.input.axis()
        speed = actor.speed * speed_factor(self.engine, actor.entity)
        if actor.boost_time > 0.0:
            speed *= actor.boost
            actor.boost_time -= dt
            if actor.boost_time < 1e-6:                  # fini (sans reste d'arrondi)
                actor.boost_time = 0.0
        dialog = getattr(self.engine, "dialog", None)
        health = getattr(self.engine, "health", None)
        stopped = ((dialog is not None and dialog.active)              # il écoute
                   or (health is not None and (health.is_dead(actor.entity)    # à terre
                                               or health.is_stunned(actor.entity))))
        actor.guarding = actor.guard and not stopped and self.engine.input.is_down("guard")
        if actor.guarding:
            dx = dy = 0.0
        on_route = False
        if stopped or (dx, dy) != (0.0, 0.0):            # les touches reprennent la main
            self.stop_route(actor)
        elif actor.click_to_move:
            self._on_click(actor)
            dx, dy = self._route_step(actor, speed, dt)
            on_route = True
        if stopped:
            dx = dy = 0.0
        actor.moving = (dx, dy) != (0.0, 0.0)
        projection = getattr(getattr(self.engine, "world", None), "projection", None)
        if projection is not None and actor.moving and not (actor.iso_axes or on_route):
            dx, dy = projection.map_vector(dx, dy)      # la direction voulue à l'écran
        vx, vy = dx * speed, dy * speed
        if actor.on_screen:
            vx, vy = self._keep_on_screen(actor, vx, vy, dt)
        physics = getattr(self.engine, "physics", None)
        if physics is None or not physics.set_velocity(actor.entity, vx, vy):
            if (vx, vy) != (0.0, 0.0):
                self.move(actor, vx * dt, vy * dt)
        if actor.moving:
            actor.facing = facing(dx, dy, actor.facing, actor.sides)
        animation = getattr(self.engine, "animation", None)
        actor.attacking = max(0.0, actor.attacking - dt)
        if animation is not None:
            clip = self.action_clip(actor, "walk" if actor.moving else "idle")
            animation.play(actor.entity, clip, actor.facing,
                           motion=(dx, dy) if actor.moving else None)


    def _keep_on_screen(self, actor: Actor, vx: float, vy: float,
                        dt: float) -> tuple[float, float]:
        """Vitesse de ``actor`` emporté par le défilement de la vue, réduite
        pour qu'il n'en sorte pas (son collider, sinon son image, reste dedans)."""
        camera = getattr(self.engine, "camera", None)
        if camera is None or camera.projection is not None or dt <= 0.0:
            return vx, vy
        svx, svy = camera.scroll_velocity
        vx, vy = vx + svx, vy + svy
        left, top, width, height = camera.view_rect()
        left, top = left + svx * dt, top + svy * dt          # la vue aura avancé
        entity = actor.entity
        box = collider_box(entity)
        if box.x0 == box.x1 and actor.drawable is not None:  # sans collider : son image
            half_w, half_h = abs(actor.drawable.width) / 2, abs(actor.drawable.height) / 2
            box = Box(entity.x - half_w, entity.y - half_h, entity.x + half_w, entity.y + half_h)
        before_x, after_x = entity.x - box.x0, box.x1 - entity.x
        before_y, after_y = entity.y - box.y0, box.y1 - entity.y
        if (entity.x < left - CRUSH_MARGIN or entity.x > left + width + CRUSH_MARGIN
                or entity.y < top - CRUSH_MARGIN or entity.y > top + height + CRUSH_MARGIN):
            self._crush(entity)
        x = entity.x + vx * dt
        y = entity.y + vy * dt
        if width > before_x + after_x:
            x = max(left + before_x, min(left + width - after_x, x))
        if height > before_y + after_y:
            y = max(top + before_y, min(top + height - after_y, y))
        return (x - entity.x) / dt, (y - entity.y) / dt

    def _crush(self, entity: EntityData) -> None:
        """Le joueur, coincé hors de la vue, perd toute sa vie."""
        health = getattr(self.engine, "health", None)
        life = health.health(entity) if health is not None else None
        if life is None or life[0] <= 0 or health.is_invulnerable(entity):
            return
        self.engine.events.emit("player.crushed", entity)
        health.hit(entity, life[0])

    # --- déplacement à la souris -----------------------------------------------

    def go_to(self, actor: Actor, x: float, y: float) -> bool:
        """Envoie ``actor`` au point ``(x, y)`` du monde, en contournant les murs.

        Returns:
            ``False`` si aucun chemin n'y mène (il ne bouge pas).
        """
        from orvyx.runtime import pathfinding
        from orvyx.runtime.managers.ai import GRID_CELL, collider_size

        self.stop_route(actor)
        size = collider_size(actor.entity)
        clearance, (ox, oy) = (size[1], size[2]) if size is not None else ((0.5, 0.5), (0.0, 0.0))
        ai = getattr(self.engine, "ai", None)
        grid = ai.grid(GRID_CELL, clearance) if ai is not None else None
        if grid is None:
            route = [(x, y)]
        else:
            start = (actor.entity.x + ox, actor.entity.y + oy)
            points = pathfinding.find_path(grid, start, (x + ox, y + oy))
            if points is None:
                return False
            route = [(px - ox, py - oy) for px, py in points]
        actor.route = route
        render = getattr(self.engine, "render", None)
        if render is not None:
            gx, gy = route[-1]
            actor.mark = render.add_shadow(self, gx, gy, MARK_WIDTH, MARK_COLOR,
                                           layer=SPRITE_LAYER_BASE - 2)
        return True

    def stop_route(self, actor: Actor) -> None:
        """Oublie la destination de ``actor`` (et sa marque au sol)."""
        actor.route = []
        actor._best, actor._waiting = math.inf, 0.0
        if actor.mark is not None:
            actor.mark.delete()
            actor.mark = None

    def _on_click(self, actor: Actor) -> None:
        """Un clic dans la fenêtre : la destination de ``actor``."""
        inp = self.engine.input
        camera = getattr(self.engine, "camera", None)
        if not inp.clicked or inp.mouse is None or camera is None:
            return
        mx, my = inp.mouse
        self.go_to(actor, *self._clicked_point(camera, mx, self.engine.view_size[1] - my))

    def _clicked_point(self, camera, mx: float, my: float) -> tuple[float, float]:
        """Point du monde sous la souris : sur une carte à estrades, le dessus
        de l'estrade la plus haute qui est là, sinon le sol."""
        world = getattr(self.engine, "world", None)
        if world is not None and world.has_levels:
            for floor, lift in world.floor_lifts():
                point = camera.screen_to_world(mx, my, lift)
                if world.floor_at(*point) == floor:
                    return point
        return camera.screen_to_world(mx, my)

    def _route_step(self, actor: Actor, speed: float, dt: float) -> tuple[float, float]:
        """Direction (espace de la carte) vers le prochain point du chemin,
        raccourcie à l'arrivée pour ne pas le dépasser ; ``(0, 0)`` : arrivé."""
        x, y = actor.entity.x, actor.entity.y
        while actor.route and math.hypot(actor.route[0][0] - x,
                                         actor.route[0][1] - y) <= ROUTE_ARRIVE:
            actor.route.pop(0)
            actor._best, actor._waiting = math.inf, 0.0
        if not actor.route:
            self.stop_route(actor)
            return 0.0, 0.0
        tx, ty = actor.route[0]
        distance = math.hypot(tx - x, ty - y)
        if distance < actor._best - 0.5:                 # il avance
            actor._best, actor._waiting = distance, 0.0
        else:
            actor._waiting += dt
            if actor._waiting > ROUTE_GIVE_UP:           # bloqué (un personnage, une porte…)
                self.stop_route(actor)
                return 0.0, 0.0
        scale = min(1.0, distance / (speed * dt)) if speed * dt > 0 else 1.0
        return (tx - x) / distance * scale, (ty - y) / distance * scale


def vehicle_of(entity: EntityData, props: dict, speed: float) -> Vehicle:
    """Véhicule réglé par ``props`` (un ``PlayerController``), à la vitesse
    maximale ``speed`` ; son cap part de la rotation du Transform."""
    transform = entity.get_component("Transform")
    heading = float(transform.props.get("rotation", 0.0)) if transform is not None else 0.0
    return Vehicle(max_speed=max(0.0, float(speed)),
                   acceleration=max(0.0, float(props.get("acceleration", 160.0))),
                   turn_speed=max(0.0, float(props.get("turn_speed", 180.0))),
                   grip=max(0.0, min(1.0, float(props.get("grip", 0.85)))),
                   heading=heading % 360.0)


def sides_only(entity: EntityData) -> bool:
    """L'entité ne regarde-t-elle qu'à gauche ou à droite ? Oui si la planche
    de son Animation n'a que ces directions, ou si son Brain retourne son
    image quand elle marche vers la gauche (``turn``)."""
    animation = entity.get_component("Animation")
    if animation is not None:
        rows = {d.strip().lower() for d in str(animation.props.get("directions", "")).split(",")
                if d.strip()}
        if rows and rows <= {"left", "right"}:
            return True
    brain = entity.get_component("Brain")
    return brain is not None and bool(brain.props.get("turn", False))


def facing(dx: float, dy: float, current: str, sides: bool = False) -> str:
    """Direction regardée pour un déplacement ``(dx, dy)`` (y vers le bas).

    L'axe dominant l'emporte ; en diagonale parfaite, la direction actuelle
    est gardée si elle fait partie des deux, sinon la verticale. Avec
    ``sides``, seulement ``"left"`` ou ``"right"`` : un déplacement vertical
    garde la direction actuelle.
    """
    if sides:
        if dx > 0:
            return "right"
        if dx < 0:
            return "left"
        return current if current in ("left", "right") else "right"
    horizontal = "right" if dx > 0 else "left"
    vertical = "down" if dy > 0 else "up"
    if abs(dx) > abs(dy):
        return horizontal
    if abs(dy) > abs(dx):
        return vertical
    return current if current in (horizontal, vertical) else vertical

