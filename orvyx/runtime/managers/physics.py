"""PhysicsManager : l'espace pymunk 7, ses corps et son pas de temps fixe.

L'espace utilise les coordonnées du monde (y vers le bas, comme l'éditeur) :
la gravité, quand le projet l'active, pointe donc vers les y croissants.

Corps créés à partir de la scène :

- une entité avec un ``RigidBody`` non statique a un corps **dynamique**,
  sans rotation (vue de dessus comme plateforme) ; sa position est recopiée
  dans l'entité après chaque pas, et ses sous-entités la suivent ;
- une autre entité avec un ``BoxCollider`` ou un ``CircleCollider`` a un
  corps **cinématique** : immobile pour la physique, il suit l'entité si un
  script la déplace ;
- les colliders sont centrés sur l'entité, décalés de leur offset, sans
  l'échelle du Transform (comme ScenEd les dessine).

Chaque carte du monde apporte ses calques d'objets (voir :func:`is_collision_layer`) :

- les objets d'un calque de collisions deviennent des **murs** ;
- les tuiles solides des calques de tuiles aussi (leur emprise au sol, voir
  :mod:`orvyx.core.solid_tiles`) ;
- les zones des autres calques deviennent des **zones** (capteurs), que le
  CollisionManager transforme en événements ; les points sont ignorés ;
- le bord du monde (rectangle couvrant les cartes) est un mur ;
- sur une carte à estrades (voir :mod:`orvyx.core.levels`), chaque **étage**
  a ses murs : les cases où l'on ne va pas depuis lui. Ils ont leur catégorie
  de filtre pymunk (:func:`floor_bit`) ; une entité ne heurte que ceux de son
  étage (:meth:`PhysicsManager.set_floor`, que le WorldManager appelle quand
  elle monte ou descend).

Pour piloter un corps dynamique, :meth:`PhysicsManager.set_velocity` fixe sa
vitesse *pendant* le pas, avant la résolution des contacts : imposée avant le
pas, elle ferait entrer le corps dans les murs. :meth:`PhysicsManager.knock`
le repousse un court instant (recul d'un coup), par-dessus cette vitesse.

**Jeu de plateforme** (gravité activée) : :meth:`PhysicsManager.set_run`
n'impose que la vitesse horizontale, la gravité fait le reste ;
:meth:`PhysicsManager.jump` lance le corps vers le haut ;
:meth:`PhysicsManager.on_ground` dit s'il est posé sur quelque chose (un
contact dont la normale pointe vers le bas). La chute est bornée à
:data:`MAX_FALL_SPEED`.

**Plateformes traversables** : un mur de carte dont la propriété
``traversable`` (ou ``one_way``) est vraie ne bloque que ce qui arrive
par-dessus : on le traverse en sautant par-dessous ou de côté, on s'y pose en
retombant. :meth:`PhysicsManager.drop_through` laisse un corps qui s'y tient
passer à travers, vers le bas.

**Corps cinématiques mobiles** : :meth:`PhysicsManager.set_kinematic_velocity`
fait avancer le corps d'une entité sans masse (plateforme mobile, voir
:mod:`~orvyx.runtime.managers.movers`) ; sa position est recopiée dans
l'entité. :meth:`PhysicsManager.ground_velocity` donne la vitesse de ce sur
quoi un corps est posé, pour qu'il suive sa plateforme.

Chaque forme renvoie à un :class:`Collidable` (:meth:`PhysicsManager.collidable`).
"""

from __future__ import annotations

import logging
import math
from collections.abc import Callable
from dataclasses import dataclass, field

import pymunk
from pymunk.autogeometry import convex_decomposition

from orvyx.core import solid_tiles
from orvyx.core.levels import MAX_FLOOR
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import ObjectLayer, TilemapObject
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Gravité appliquée quand le projet l'active (pixels / s², y vers le bas).
DEFAULT_GRAVITY = (0.0, 900.0)
#: Vitesse de chute maximale d'un corps piloté en plateforme (pixels / s).
MAX_FALL_SPEED = 900.0
#: Un contact compte comme un sol si sa normale est au moins aussi verticale
#: (cosinus de la pente la plus raide sur laquelle on tient : ~45°).
GROUND_NORMAL = 0.7
#: Type de collision pymunk des murs traversables.
ONE_WAY_TYPE = 1
#: Propriétés d'objet de carte qui rendent un mur traversable.
ONE_WAY_KEYS = ("traversable", "one_way")
#: Durée pendant laquelle un corps passe à travers les plateformes traversables (s).
DROP_TIME = 0.25


def _truthy(value) -> bool:
    """Valeur de propriété Tiled vraie (``True``, ``"true"``, ``"oui"``, ``1``) ?"""
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "oui", "vrai")
    return bool(value)

#: Noms (casse ignorée) des calques d'objets qui bloquent.
COLLISION_LAYER_NAMES = frozenset({"collision", "collisions", "colliders", "murs", "walls"})

#: Frottement des murs (multiplié par celui du corps qui les touche).
WALL_FRICTION = 1.0

#: Durée d'un recul (:meth:`PhysicsManager.knock`), en secondes.
KNOCK_TIME = 0.15

#: Épaisseur des murs posés autour du monde.
EDGE_THICKNESS = 32.0

#: Nom du mur qui entoure le monde.
EDGE_NAME = "Bord du monde"
#: Nom des murs des tuiles solides (calque et objet, dans les messages).
SOLID_TILE_NAME = "Tuile solide"

#: Nom des murs d'un étage (bord d'une estrade).
LEVEL_WALL_NAME = "Niveau"
#: Premier bit de catégorie des murs d'étage (les bits plus bas restent libres).
FLOOR_SHIFT = 8
#: Bits de tous les étages.
ALL_FLOORS = ((1 << (MAX_FLOOR + 1)) - 1) << FLOOR_SHIFT


def floor_bit(floor: int) -> int:
    """Catégorie de filtre des murs de l'étage ``floor``."""
    return 1 << (FLOOR_SHIFT + max(0, min(MAX_FLOOR, int(floor))))


def floor_filter(floor: int | None) -> pymunk.ShapeFilter:
    """Filtre d'une forme à l'étage ``floor`` : elle heurte les murs de cet
    étage et pas ceux des autres (``None`` : d'aucun étage)."""
    mask = pymunk.ShapeFilter.ALL_MASKS() & ~ALL_FLOORS
    if floor is not None:
        mask |= floor_bit(floor)
    return pymunk.ShapeFilter(mask=mask)


KIND_ENTITY = "entity"
KIND_WALL = "wall"
KIND_ZONE = "zone"


def is_collision_layer(layer: ObjectLayer) -> bool:
    """Le calque d'objets bloque-t-il ? Oui s'il s'appelle « Collisions »
    (ou collision, colliders, murs, walls) ou porte la propriété ``collision``."""
    if layer.name.strip().lower() in COLLISION_LAYER_NAMES:
        return True
    return bool(map_properties(layer.properties).get("collision", False))


def map_properties(raw) -> dict:
    """Propriétés Tiled (liste de ``{name, type, value}``) ou dict, en dict."""
    if isinstance(raw, dict):
        return dict(raw)
    if isinstance(raw, list):
        return {p.get("name", ""): p.get("value") for p in raw if isinstance(p, dict)}
    return {}


@dataclass(eq=False)
class Collidable:
    """Ce qu'une forme représente dans le jeu.

    Attributes:
        kind: ``"entity"``, ``"wall"`` (mur de carte) ou ``"zone"`` (zone de carte).
        name: nom de l'entité ou de l'objet de carte.
        entity: l'entité de la scène, ``None`` pour un objet de carte.
        map_object: l'objet de carte, ``None`` pour une entité.
        layer: nom du calque de l'objet de carte (``""`` pour une entité).
        sensor: capteur (détecte sans bloquer) ?
        one_way: mur traversable (ne bloque que par-dessus) ?
    """

    kind: str
    name: str
    entity: EntityData | None = None
    map_object: TilemapObject | None = None
    layer: str = ""
    sensor: bool = False
    one_way: bool = False

    @property
    def properties(self) -> dict:
        """Propriétés de l'objet de carte (vide pour une entité)."""
        return map_properties(self.map_object.properties) if self.map_object else {}

    @property
    def tags(self) -> list[str]:
        """Tags de l'entité (vide pour un objet de carte)."""
        return list(self.entity.tags) if self.entity else []

    def __repr__(self) -> str:
        return f"Collidable({self.kind}, {self.name!r})"


@dataclass
class PhysicsBody:
    """Corps d'une entité.

    Attributes:
        entity: l'entité.
        body: le corps pymunk.
        shapes: ses formes (colliders).
        collidable: ce que ses formes représentent.
        last: position recopiée en dernier dans l'entité ; si l'entité n'y
            est plus, un script l'a déplacée et le corps la rejoint.
        target: vitesse imposée à chaque pas (:meth:`PhysicsManager.set_velocity`),
            ``None`` pour laisser faire la physique ; ``(vx, None)`` n'impose
            que la vitesse horizontale (:meth:`PhysicsManager.set_run`).
        gravity_scale: part de la gravité subie.
        push: vitesse d'un recul en cours (voir :meth:`PhysicsManager.knock`).
        push_time: temps qui reste au recul (secondes).
        drop_time: temps pendant lequel il passe à travers les plateformes
            traversables (secondes, :meth:`PhysicsManager.drop_through`).
    """

    entity: EntityData
    body: pymunk.Body
    collidable: Collidable
    shapes: list[pymunk.Shape] = field(default_factory=list)
    last: tuple[float, float] = (0.0, 0.0)
    target: tuple[float, float | None] | None = None
    gravity_scale: float = 1.0
    push: tuple[float, float] = (0.0, 0.0)
    push_time: float = 0.0
    drop_time: float = 0.0

    def _velocity(self, body, gravity, damping, dt) -> None:
        """Rappel pymunk : intègre la vitesse, puis impose le recul en cours,
        sinon :attr:`target`."""
        scale = self.gravity_scale
        self.drop_time = max(0.0, self.drop_time - dt)
        pymunk.Body.update_velocity(body, (gravity[0] * scale, gravity[1] * scale), damping, dt)
        if self.push_time > 0.0:
            self.push_time -= dt
            body.velocity = self.push
            if self.push_time <= 0.0 and self.target is None:
                body.velocity = (0.0, 0.0)          # le recul fini, il s'arrête
        elif self.target is not None:
            vx, vy = self.target
            if vy is None:                               # plateforme : la gravité garde vy
                vy = min(body.velocity.y, MAX_FALL_SPEED)
            body.velocity = (vx, vy)

    @property
    def dynamic(self) -> bool:
        """Le corps est-il mû par la physique ?"""
        return self.body.body_type == pymunk.Body.DYNAMIC


class PhysicsManager(Manager):
    """Calcul physique : espace pymunk, avancé par pas fixes.

    Le pas vaut ``1 / fps`` du projet. Le temps réel écoulé est accumulé et
    consommé par pas entiers, pour que la simulation ne dépende pas de la
    cadence d'affichage ; au plus :attr:`MAX_STEPS` pas par image, pour ne
    pas s'emballer après un gel de la fenêtre.

    Événements : écoute ``"scene.loaded"`` (corps des entités) et
    ``"world.loaded"`` (murs et zones des cartes).

    Attributes:
        bodies: corps des entités, par uid.
        map_collidables: murs et zones des cartes.
    """

    name = "physics"
    pausable = True
    MAX_STEPS = 5
    #: Tolérance d'arrondi : 0,03 - 0,02 + 0,01 vaut 0,0199… et sauterait un pas.
    _EPSILON = 1e-9

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.bodies: dict[str, PhysicsBody] = {}
        self.map_collidables: list[Collidable] = []
        #: Cases d'eau des cartes (tuiles ``eau``) : ``(gauche, haut, droite, bas)``.
        self.water: list[tuple[float, float, float, float]] = []
        self._shapes: dict[pymunk.Shape, Collidable] = {}

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Crée l'espace, avec la gravité si le projet l'active."""
        project = self.engine.project
        self.step = 1.0 / project.fps
        self._accumulator = 0.0
        self.space = pymunk.Space()
        self.space.gravity = DEFAULT_GRAVITY if project.gravity_enabled else (0.0, 0.0)
        self.space.on_collision(ONE_WAY_TYPE, None, begin=self._one_way_begin,
                                pre_solve=self._one_way_pre_solve)
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("world.loaded", self._on_world_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)
        self.engine.events.subscribe("entity.added", self._on_added)

    def update(self, dt: float) -> None:
        """Suit les entités déplacées, consomme ``dt`` par pas fixes de
        :attr:`step` secondes, puis recopie les corps dynamiques dans les entités."""
        self._follow_entities()
        self._accumulator += dt
        steps = 0
        while self._accumulator >= self.step - self._EPSILON and steps < self.MAX_STEPS:
            self.space.step(self.step)
            self._accumulator -= self.step
            steps += 1
        if steps == self.MAX_STEPS or self._accumulator < 0.0:
            self._accumulator = 0.0
        if steps:
            self._write_back()

    def shutdown(self) -> None:
        """Vide l'espace."""
        self.clear()

    def clear(self) -> None:
        """Retire tous les corps et toutes les formes.

        Le registre est vidé d'abord : les fins de contact que pymunk signale
        pendant le retrait ne renvoient plus à rien et sont ignorées.
        """
        self.bodies.clear()
        self.map_collidables.clear()
        self.water.clear()
        self._shapes.clear()
        self.space.remove(*self.space.shapes, *self.space.constraints, *self.space.bodies)

    # --- API --------------------------------------------------------------

    def collidable(self, shape: pymunk.Shape) -> Collidable | None:
        """Ce que représente ``shape``, ``None`` si elle n'est plus dans le jeu."""
        return self._shapes.get(shape)

    def body_of(self, entity: EntityData | str) -> PhysicsBody | None:
        """Corps de ``entity`` (ou de l'uid donné), ``None`` s'il n'en a pas."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self.bodies.get(uid)

    def set_velocity(self, entity: EntityData, vx: float | None, vy: float = 0.0) -> bool:
        """Impose la vitesse ``(vx, vy)`` (pixels par seconde) au corps de ``entity``,
        à chaque pas jusqu'au prochain appel ; ``vx=None`` rend le corps à la physique.

        Returns:
            ``False`` si l'entité n'a pas de corps dynamique (rien n'est fait).
        """
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        body.target = None if vx is None else (float(vx), float(vy))
        return True

    def stop(self, entity: EntityData) -> bool:
        """Arrête net le corps de ``entity`` (vitesse et recul annulés) et le
        place sur l'entité (après une téléportation).

        Returns:
            ``False`` si l'entité n'a pas de corps.
        """
        body = self.body_of(entity)
        if body is None:
            return False
        body.body.velocity = (0.0, 0.0)
        body.push, body.push_time = (0.0, 0.0), 0.0
        body.body.position = (entity.x, entity.y)
        body.last = (entity.x, entity.y)
        if not body.dynamic:
            self.space.reindex_shapes_for_body(body.body)
        return True

    def set_run(self, entity: EntityData, vx: float) -> bool:
        """Impose la vitesse horizontale ``vx`` (pixels par seconde) au corps de
        ``entity`` à chaque pas ; la verticale reste à la gravité et aux sauts.

        Returns:
            ``False`` si l'entité n'a pas de corps dynamique (rien n'est fait).
        """
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        body.target = (float(vx), None)
        return True

    def jump(self, entity: EntityData, speed: float) -> bool:
        """Lance ``entity`` vers le haut à ``speed`` pixels par seconde (sa
        vitesse verticale est remplacée).

        Returns:
            ``False`` si l'entité n'a pas de corps dynamique (rien n'est fait).
        """
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        body.body.velocity = (body.body.velocity.x, -abs(float(speed)))
        return True

    def velocity_of(self, entity: EntityData) -> tuple[float, float] | None:
        """Vitesse réelle du corps de ``entity`` (après les chocs), ``None`` sans corps."""
        body = self.body_of(entity)
        if body is None:
            return None
        return float(body.body.velocity.x), float(body.body.velocity.y)

    def vertical_speed(self, entity: EntityData) -> float:
        """Vitesse verticale du corps de ``entity`` (positive : il tombe ; 0 sans corps)."""
        body = self.body_of(entity)
        return float(body.body.velocity.y) if body is not None else 0.0

    def set_vertical_speed(self, entity: EntityData, vy: float) -> bool:
        """Remplace la vitesse verticale du corps de ``entity`` (saut écourté…)."""
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        body.body.velocity = (body.body.velocity.x, float(vy))
        return True

    def gravity_of(self, entity: EntityData) -> float:
        """Gravité verticale subie par ``entity`` (pixels / s², 0 sans gravité ni corps)."""
        body = self.body_of(entity)
        if body is None:
            return 0.0
        return float(self.space.gravity[1]) * body.gravity_scale

    def supports(self, entity: EntityData) -> list[pymunk.Shape]:
        """Formes sur lesquelles ``entity`` est posée (contacts du dernier pas,
        normale vers le bas, capteurs et contacts ignorés exclus)."""
        body = self.body_of(entity)
        if body is None:
            return []
        found: list[pymunk.Shape] = []

        def visit(arbiter) -> None:
            a, b = arbiter.shapes
            if a.sensor or b.sensor or not arbiter.process_collision:
                return
            mine = a.body is body.body
            normal = arbiter.normal                    # de la première forme vers l'autre
            ny = normal.y if mine else -normal.y
            if ny >= GROUND_NORMAL:
                found.append(b if mine else a)

        body.body.each_arbiter(visit)
        return found

    def on_ground(self, entity: EntityData) -> bool:
        """``entity`` est-elle posée sur un mur ou un autre corps (contact du
        dernier pas, normale vers le bas, capteurs exclus) ?"""
        return bool(self.supports(entity))

    def ground_velocity(self, entity: EntityData) -> tuple[float, float]:
        """Vitesse de ce sur quoi ``entity`` est posée (une plateforme mobile),
        ``(0, 0)`` sur un sol immobile ou en l'air."""
        for shape in self.supports(entity):
            if shape.body.body_type == pymunk.Body.KINEMATIC:
                vx, vy = shape.body.velocity
                if (vx, vy) != (0.0, 0.0):
                    return float(vx), float(vy)
        return 0.0, 0.0

    def drop_through(self, entity: EntityData) -> bool:
        """Si ``entity`` se tient sur une plateforme traversable, la laisse
        passer à travers vers le bas (pendant :data:`DROP_TIME`).

        Returns:
            ``False`` si elle n'est pas sur une plateforme traversable.
        """
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        if not any(s.collision_type == ONE_WAY_TYPE for s in self.supports(entity)):
            return False
        body.drop_time = DROP_TIME
        return True

    def set_kinematic_velocity(self, entity: EntityData, vx: float, vy: float) -> bool:
        """Fait avancer le corps sans masse de ``entity`` à ``(vx, vy)`` pixels par
        seconde ; la physique le déplace et recopie sa position dans l'entité.

        Returns:
            ``False`` si l'entité n'a pas de corps cinématique.
        """
        body = self.body_of(entity)
        if body is None or body.dynamic:
            return False
        body.body.velocity = (float(vx), float(vy))
        return True

    # --- murs traversables (rappels pymunk) ------------------------------------

    def _one_way_begin(self, arbiter, space, data) -> None:
        """Un mur traversable ne bloque que ce qui arrive par-dessus en descendant."""
        platform, other = arbiter.shapes
        if other.sensor:
            return
        # Normale de la plateforme vers l'autre forme : vers le haut si elle est dessus.
        if arbiter.normal.y > -GROUND_NORMAL or other.body.velocity.y < -1.0:
            arbiter.process_collision = False
        self._one_way_pre_solve(arbiter, space, data)

    def _one_way_pre_solve(self, arbiter, space, data) -> None:
        """Un corps qui descend à travers (:meth:`drop_through`) passe."""
        collidable = self._shapes.get(arbiter.shapes[1])
        if collidable is None or collidable.entity is None:
            return
        body = self.bodies.get(collidable.entity.uid)
        if body is not None and body.drop_time > 0.0:
            arbiter.process_collision = False

    def knock(self, entity: EntityData, vx: float, vy: float,
              duration: float = KNOCK_TIME) -> bool:
        """Repousse ``entity`` à la vitesse ``(vx, vy)`` pendant ``duration``
        secondes, par-dessus la vitesse imposée (le joueur ne peut pas résister) ;
        les murs l'arrêtent comme d'habitude.

        Returns:
            ``False`` si l'entité n'a pas de corps dynamique (rien n'est fait).
        """
        body = self.body_of(entity)
        if body is None or not body.dynamic:
            return False
        body.push = (float(vx), float(vy))
        body.push_time = max(0.0, float(duration))
        return True

    def obstacle(self, start: tuple[float, float], end: tuple[float, float],
                 radius: float = 0.0, *, ignore: tuple = (),
                 kinds: tuple[str, ...] = (KIND_WALL, KIND_ENTITY),
                 floor: int | None = None) -> Collidable | None:
        """Premier obstacle sur le segment ``start`` → ``end`` (épaissi de
        ``radius``) : un mur ou une entité qui bloque, sauf les entités de
        ``ignore`` ; ``None`` si la voie est libre. Les capteurs ne comptent pas,
        ni les murs d'étage, sauf ceux de ``floor``."""
        hits = self.space.segment_query(tuple(start), tuple(end), radius, floor_filter(floor))
        for info in sorted(hits, key=lambda i: i.alpha):
            collidable = self._shapes.get(info.shape)
            if collidable is None or info.shape.sensor or collidable.kind not in kinds:
                continue
            if collidable.entity is not None and any(collidable.entity is e for e in ignore):
                continue
            return collidable
        return None

    def line_of_sight(self, start: tuple[float, float], end: tuple[float, float],
                      floor: int | None = None) -> bool:
        """Aucun mur entre ``start`` et ``end`` (ni mur de l'étage ``floor``) ?"""
        return self.obstacle(start, end, kinds=(KIND_WALL,), floor=floor) is None

    def wall_bounds(self) -> list[tuple[float, float, float, float]]:
        """Rectangles englobants ``(gauche, haut, droite, bas)`` des murs (ceux
        des étages compris)."""
        return [(info.left, info.bottom, info.right, info.top)
                for shape, collidable in self._shapes.items()
                if collidable.kind == KIND_WALL and not shape.sensor
                for info in (shape.cache_bb(),)]

    def in_water(self, x: float, y: float) -> bool:
        """Le point ``(x, y)`` est-il sur une case d'eau ?"""
        return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in self.water)

    def water_in_box(self, x: float, y: float, half_width: float, half_height: float) -> bool:
        """Le rectangle centré sur ``(x, y)`` est-il tout dans l'eau (ses coins
        et son centre) ? Un bateau y passe."""
        return all(self.in_water(px, py) for px, py in (
            (x, y), (x - half_width, y - half_height), (x + half_width, y - half_height),
            (x - half_width, y + half_height), (x + half_width, y + half_height)))

    def wall_in_box(self, x: float, y: float, half_width: float, half_height: float,
                    floor: int | None = None) -> bool:
        """Un mur touche-t-il le rectangle centré sur ``(x, y)``, de demi-côtés
        ``half_width`` et ``half_height`` ? Les murs d'étage ne comptent que
        pour ``floor``."""
        body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        body.position = (x, y)
        box = pymunk.Poly.create_box(body, (2 * max(0.01, half_width), 2 * max(0.01, half_height)))
        box.filter = floor_filter(floor)
        for info in self.space.shape_query(box):
            collidable = self._shapes.get(info.shape)
            if collidable is not None and collidable.kind == KIND_WALL and not info.shape.sensor:
                return True
        return False

    def solid_in_box(self, x: float, y: float, half_width: float, half_height: float,
                     ignore: tuple = ()) -> bool:
        """Un mur ou un corps (pas un capteur, pas une entité de ``ignore``)
        touche-t-il le rectangle centré sur ``(x, y)`` ? (Peut-on y pousser un bloc ?)"""
        body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        body.position = (x, y)
        box = pymunk.Poly.create_box(body, (2 * max(0.01, half_width), 2 * max(0.01, half_height)))
        for info in self.space.shape_query(box):
            collidable = self._shapes.get(info.shape)
            if collidable is None or info.shape.sensor or collidable.kind == KIND_ZONE:
                continue
            if collidable.entity is not None and any(collidable.entity is e for e in ignore):
                continue
            return True
        return False

    def collidables_at(self, x: float, y: float) -> list[Collidable]:
        """Ce qui se trouve au point ``(x, y)`` du monde."""
        found = []
        for info in self.space.point_query((x, y), 0.0, pymunk.ShapeFilter()):
            collidable = self._shapes.get(info.shape)
            if collidable is not None and collidable not in found:
                found.append(collidable)
        return found

    def set_floor(self, entity: EntityData, floor: int) -> bool:
        """Met l'entité à l'étage ``floor`` : elle ne heurte plus que les murs
        de cet étage. ``False`` si elle n'a pas de corps."""
        body = self.body_of(entity)
        if body is None:
            return False
        for shape in body.shapes:
            shape.filter = floor_filter(floor)
        return True

    # --- entités ----------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            body = self._entity_body(entity)
            if body is not None:
                self.bodies[entity.uid] = body

    def _on_added(self, entity: EntityData) -> None:
        if entity.uid not in self.bodies:
            body = self._entity_body(entity)
            if body is not None:
                self.bodies[entity.uid] = body

    def _on_removed(self, entity: EntityData) -> None:
        """Retire le corps d'une entité qui quitte le jeu (le registre d'abord :
        les fins de contact signalées pendant le retrait sont ignorées)."""
        body = self.bodies.pop(entity.uid, None)
        if body is None:
            return
        for shape in body.shapes:
            self._shapes.pop(shape, None)
        self.space.remove(body.body, *body.shapes)

    def _entity_body(self, entity: EntityData) -> PhysicsBody | None:
        rigid = entity.get_component("RigidBody")
        box = entity.get_component("BoxCollider")
        circle = entity.get_component("CircleCollider")
        if rigid is None and box is None and circle is None:
            return None
        props = rigid.props if rigid is not None else {}
        if rigid is not None and not props.get("is_static", False):
            mass = max(0.001, float(props.get("mass", 1.0)))
            body = pymunk.Body(mass, math.inf)          # pas de rotation
        else:
            body = pymunk.Body(body_type=pymunk.Body.KINEMATIC)
        body.position = (entity.x, entity.y)
        collidable = Collidable(KIND_ENTITY, entity.name, entity=entity)
        physics_body = PhysicsBody(entity, body, collidable, last=(entity.x, entity.y),
                                   gravity_scale=float(props.get("gravity_scale", 1.0)))
        if physics_body.dynamic:
            body.velocity_func = physics_body._velocity
        friction = float(props.get("friction", 0.0))
        elasticity = float(props.get("restitution", 0.0))
        if box is not None:
            w, h = float(box.props.get("width", 32.0)), float(box.props.get("height", 32.0))
            ox, oy = float(box.props.get("offset_x", 0.0)), float(box.props.get("offset_y", 0.0))
            shape = pymunk.Poly(body, [(ox - w / 2, oy - h / 2), (ox + w / 2, oy - h / 2),
                                       (ox + w / 2, oy + h / 2), (ox - w / 2, oy + h / 2)])
            physics_body.shapes.append(self._configure(shape, box.props, friction, elasticity))
        if circle is not None:
            shape = pymunk.Circle(body, float(circle.props.get("radius", 16.0)),
                                  (float(circle.props.get("offset_x", 0.0)),
                                   float(circle.props.get("offset_y", 0.0))))
            physics_body.shapes.append(self._configure(shape, circle.props, friction, elasticity))
        # Un capteur ne bloque rien : l'entité n'est un capteur que si tous ses colliders le sont.
        collidable.sensor = bool(physics_body.shapes) and all(s.sensor for s in physics_body.shapes)
        world = getattr(self.engine, "world", None)
        floor = world.floor_of(entity) if world is not None and world.has_levels else 0
        for shape in physics_body.shapes:
            shape.filter = floor_filter(floor)
        self.space.add(body, *physics_body.shapes)
        for shape in physics_body.shapes:
            self._shapes[shape] = collidable
        return physics_body

    @staticmethod
    def _configure(shape: pymunk.Shape, props: dict, friction: float,
                   elasticity: float) -> pymunk.Shape:
        shape.sensor = bool(props.get("is_sensor", False))
        shape.friction = friction
        shape.elasticity = elasticity
        return shape

    def _follow_entities(self) -> None:
        """Les entités déplacées hors de la physique (script, téléportation)
        emmènent leur corps (et changent d'étage si elles sont téléportées)."""
        world = getattr(self.engine, "world", None)
        for physics_body in self.bodies.values():
            entity = physics_body.entity
            if (entity.x, entity.y) != physics_body.last:
                floor = world.moved(entity, physics_body.last) if world is not None else None
                if floor is not None:                   # téléportée sur une estrade, ou en bas
                    self.set_floor(entity, floor)
                physics_body.body.position = (entity.x, entity.y)
                physics_body.last = (entity.x, entity.y)
                if not physics_body.dynamic:
                    self.space.reindex_shapes_for_body(physics_body.body)

    def _write_back(self) -> None:
        """Recopie la position des corps dynamiques et des corps cinématiques
        en mouvement dans leurs entités."""
        for physics_body in self.bodies.values():
            if not physics_body.dynamic and physics_body.body.velocity == (0.0, 0.0):
                continue
            x, y = physics_body.body.position
            lx, ly = physics_body.last
            if (x, y) != (lx, ly):
                translate(physics_body.entity, x - lx, y - ly, skip=self._has_dynamic_body)
                physics_body.last = (physics_body.entity.x, physics_body.entity.y)

    def _has_dynamic_body(self, entity: EntityData) -> bool:
        body = self.bodies.get(entity.uid)
        return body is not None and body.dynamic

    # --- cartes -----------------------------------------------------------

    def _on_world_loaded(self, bounds) -> None:
        world = getattr(self.engine, "world", None)
        if world is None:
            return
        for loaded in world.maps:
            for layer in loaded.object_layers:
                walls = is_collision_layer(layer)
                for obj in layer.objects:
                    self._add_map_object(obj, layer.name, walls, loaded.to_world)
            for x, y, w, h in solid_tiles.water_rects(loaded.document):
                corners = [loaded.to_world(px, py) for px, py in ((x, y), (x + w, y + h))]
                (x0, y0), (x1, y1) = corners
                self.water.append((min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)))
            for n, (x, y, w, h) in enumerate(solid_tiles.solid_rects(loaded.document), 1):
                wall = TilemapObject(-n, SOLID_TILE_NAME, "rect", x, y, w, h)
                self._add_map_object(wall, SOLID_TILE_NAME, True, loaded.to_world)
            if loaded.levels is not None:
                self._add_floor_walls(loaded)
        if bounds is not None:
            self._add_edges(bounds)
        if world.has_levels:                           # les corps déjà là prennent leur étage
            for body in self.bodies.values():
                self.set_floor(body.entity, world.floor_of(body.entity))

    def _add_floor_walls(self, loaded) -> None:
        """Murs de chaque étage de la carte ``loaded`` (voir :mod:`orvyx.core.levels`)."""
        for floor in range(loaded.levels.top + 2):
            for n, (x, y, w, h) in enumerate(loaded.levels.blocked_rects(floor), 1):
                wall = TilemapObject(-n, LEVEL_WALL_NAME, "rect", x, y, w, h)
                for shape in self._add_map_object(wall, LEVEL_WALL_NAME, True, loaded.to_world):
                    shape.filter = pymunk.ShapeFilter(categories=floor_bit(floor))

    def _add_edges(self, bounds) -> None:
        """Murs autour du rectangle ``bounds``, à l'extérieur."""
        x, y, w, h = bounds
        t = EDGE_THICKNESS
        collidable = Collidable(KIND_WALL, EDGE_NAME)
        shapes = []
        for left, top, right, bottom in ((x - t, y - t, x + w + t, y), (x - t, y + h, x + w + t, y + h + t),
                                         (x - t, y, x, y + h), (x + w, y, x + w + t, y + h)):
            shape = pymunk.Poly(self.space.static_body,
                                [(left, top), (right, top), (right, bottom), (left, bottom)])
            shape.friction = WALL_FRICTION
            shapes.append(shape)
            self._shapes[shape] = collidable
        self.space.add(*shapes)
        self.map_collidables.append(collidable)

    def add_barrier(self, x: float, y: float, width: float, height: float,
                    name: str = "Barrier") -> list[pymunk.Shape]:
        """Mur invisible ``(x, y, width, height)`` (monde), ajouté en jeu (une
        arène qui retient le joueur) ; rend ses formes, pour :meth:`remove_barrier`."""
        shape = pymunk.Poly(self.space.static_body, [(x, y), (x + width, y),
                                                     (x + width, y + height), (x, y + height)])
        shape.friction = WALL_FRICTION
        self._shapes[shape] = Collidable(KIND_WALL, name)
        self.space.add(shape)
        return [shape]

    def remove_barrier(self, shapes: list[pymunk.Shape]) -> None:
        """Retire un mur ajouté par :meth:`add_barrier` (rien s'il n'y est plus)."""
        for shape in shapes:
            if self._shapes.pop(shape, None) is not None and shape in self.space.shapes:
                self.space.remove(shape)

    def _add_map_object(self, obj: TilemapObject, layer: str, wall: bool,
                        to_world: Callable[[float, float], tuple[float, float]]
                        ) -> list[pymunk.Shape]:
        """Mur ou zone pour ``obj`` ; ``to_world`` place un point de la carte
        dans le monde (échelle et rotation de la carte). Rend ses formes."""
        outline = _outline(obj)
        if outline is None:
            return []
        points = [to_world(px, py) for px, py in outline]
        kind = KIND_WALL if wall else KIND_ZONE
        collidable = Collidable(kind, obj.name, map_object=obj, layer=layer, sensor=not wall)
        if wall:
            props = collidable.properties
            collidable.one_way = any(_truthy(props.get(k)) for k in ONE_WAY_KEYS)
        shapes = _static_shapes(self.space.static_body, points)
        for shape in shapes:
            shape.sensor = not wall
            shape.friction = WALL_FRICTION
            if collidable.one_way:
                shape.collision_type = ONE_WAY_TYPE
            self._shapes[shape] = collidable
        if shapes:
            self.space.add(*shapes)
            self.map_collidables.append(collidable)
        return shapes


def _outline(obj: TilemapObject) -> list[tuple[float, float]] | None:
    """Contour de ``obj`` dans le repère de la carte, ``None`` pour un point
    ou un objet sans surface. Tiled fait tourner l'objet autour de (x, y)."""
    return obj.outline()


def _static_shapes(body: pymunk.Body, points: list[tuple[float, float]]) -> list[pymunk.Shape]:
    """Formes couvrant le polygone ``points`` : un seul polygone s'il est
    convexe, sinon une décomposition en morceaux convexes."""
    if _is_convex(points):
        return [pymunk.Poly(body, points)]
    try:
        hulls = convex_decomposition(points + [points[0]], 0.5)
    except Exception as e:  # noqa: BLE001 — repli : le contour seul
        log.info("Polygone non décomposé (%s), contour seul.", e)
        hulls = []
    if hulls:
        return [pymunk.Poly(body, hull) for hull in hulls if len(hull) >= 3]
    return [pymunk.Segment(body, a, b, 0.5) for a, b in zip(points, points[1:] + points[:1])]


def _is_convex(points: list[tuple[float, float]]) -> bool:
    sign = 0
    n = len(points)
    for i in range(n):
        (x0, y0), (x1, y1), (x2, y2) = points[i], points[(i + 1) % n], points[(i + 2) % n]
        cross = (x1 - x0) * (y2 - y1) - (y1 - y0) * (x2 - x1)
        if abs(cross) < 1e-9:
            continue
        if sign == 0:
            sign = 1 if cross > 0 else -1
        elif (cross > 0) != (sign > 0):
            return False
    return True

