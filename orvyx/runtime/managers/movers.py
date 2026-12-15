"""MoverManager : plateformes mobiles et objets qui font des allers-retours.

Une entité avec un composant ``Mover`` (« Plateforme mobile ») se déplace
seule, à ``speed`` pixels par seconde, de point en point :

- son **chemin** (``path``) est un objet de la carte : sommets d'un polygone
  ou points nommés « nom 1 », « nom 2 »… (comme la ronde
  des IA, voir :meth:`~orvyx.runtime.managers.world.WorldManager.path_points`) ;
  elle part de sa position et va au premier point ;
- sans chemin, elle va de sa position à sa position plus
  ``(distance_x, distance_y)``.

Elle s'arrête ``pause`` secondes à chaque bout. Au bout du chemin, ``loop``
dit si elle revient par le même chemin (``back``), repart du début
(``cycle``), s'arrête (``stop``) ou disparaît du jeu (``remove`` : un
vaisseau ennemi qui passe ; il revient avec la scène). À l'arrivée pour de
bon (``stop``, ``remove``), elle publie ``"mover.end"`` et exécute ses
actions ``on_end`` (tower defense : l'ennemi arrivé fait perdre une vie).
:meth:`MoverManager.progress` dit le chemin parcouru.

**Shoot'em up** : avec ``on_screen`` (« Attend d'être à l'écran »), elle ne
part que quand la vue l'atteint (à :data:`WAKE_MARGIN` pixels près) : les
ennemis posés le long du niveau attendent le défilement.

Avec un collider (corps cinématique), c'est la physique qui la déplace : le
joueur posé dessus est emmené (voir
:meth:`~orvyx.runtime.managers.physics.PhysicsManager.ground_velocity`), et
la poussée est franche contre ce qu'elle heurte. Sans collider, l'entité est
déplacée directement. Ses sous-entités la suivent.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import actions as fmt_actions
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.effects import speed_factor
from orvyx.runtime.tree import translate

#: Fins de chemin possibles.
LOOPS = ("back", "cycle", "stop", "remove")
#: Une entité qui attend la vue part quand elle en est à moins de ces pixels.
WAKE_MARGIN = 8.0
#: À cette distance d'un point (pixels), on y est.
ARRIVE = 0.5


@dataclass
class Mover:
    """Une entité qui se déplace seule.

    Attributes:
        entity: l'entité.
        points: points du monde à visiter, le premier étant le départ.
        speed: vitesse (pixels par seconde).
        pause: arrêt à chaque bout (secondes).
        loop: ``"back"``, ``"cycle"`` ou ``"stop"``.
        index: point visé.
        step: sens de parcours (1 ou -1, pour ``back``).
        wait: pause qui reste (secondes).
        done: arrivée pour de bon (``stop``, ``remove``).
        asleep: attend que la vue l'atteigne (``on_screen``).
        on_end: actions à l'arrivée pour de bon.
        travelled: distance parcourue depuis le départ (pixels).
    """

    entity: EntityData
    points: list[tuple[float, float]] = field(default_factory=list)
    speed: float = 40.0
    pause: float = 0.5
    loop: str = "back"
    index: int = 1
    step: int = 1
    wait: float = 0.0
    done: bool = False
    asleep: bool = False
    on_end: list = field(default_factory=list)
    travelled: float = 0.0


class MoverManager(Manager):
    """Les entités qui ont un composant ``Mover``.

    Événements : écoute ``"world.loaded"`` (lit les chemins des cartes) et
    ``"entity.removed"``.

    Attributes:
        movers: par uid d'entité.
    """

    name = "movers"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.movers: dict[str, Mover] = {}

    def setup(self) -> None:
        """S'abonne au chargement du monde (les cartes donnent les chemins)."""
        events = self.engine.events
        events.subscribe("world.loaded", lambda bounds: self._build())
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.removed", lambda e: self.movers.pop(e.uid, None))
        events.subscribe("entity.added", self._add)

    def shutdown(self) -> None:
        """Oublie les entités."""
        self.movers.clear()

    def update(self, dt: float) -> None:
        """Fait avancer chaque entité vers son prochain point."""
        for mover in list(self.movers.values()):
            if mover.asleep:
                camera = getattr(self.engine, "camera", None)
                if camera is not None and not camera.on_screen(
                        mover.entity.x, mover.entity.y, WAKE_MARGIN):
                    continue
                mover.asleep = False
            was_done = mover.done
            vx, vy = self._velocity(mover, dt)
            mover.travelled += math.hypot(vx, vy) * dt
            if mover.done and not was_done:
                self._arrived(mover)
            if mover.done and mover.loop == "remove":
                self.movers.pop(mover.entity.uid, None)
                self.engine.remove_entity(mover.entity, forever=False)
                continue
            physics = getattr(self.engine, "physics", None)
            if physics is None or not physics.set_kinematic_velocity(mover.entity, vx, vy):
                if (vx, vy) != (0.0, 0.0):
                    translate(mover.entity, vx * dt, vy * dt)

    # --- interne -------------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.movers.clear()
        self._scene = scene
        self._build()

    def _build(self) -> None:
        """Lit les composants ``Mover`` de la scène (après le chargement du monde)."""
        scene = getattr(self, "_scene", None)
        if scene is None:
            return
        self.movers.clear()
        for entity in scene.all_entities():
            self._add(entity)

    def _add(self, entity: EntityData) -> None:
        """Prend en charge le ``Mover`` de ``entity`` (au chargement, ou une
        entité arrivée en cours de jeu)."""
        component = entity.get_component("Mover")
        if component is None or entity.uid in self.movers:
            return
        world = getattr(self.engine, "world", None)
        props = component.props
        start = (entity.x, entity.y)
        path = str(props.get("path", "") or "")
        points = world.path_points(path) if (path and world is not None) else []
        if not points:
            dx = float(props.get("distance_x", 0.0) or 0.0)
            dy = float(props.get("distance_y", 0.0) or 0.0)
            points = [(start[0] + dx, start[1] + dy)] if (dx, dy) != (0.0, 0.0) else []
        loop = str(props.get("loop", "back"))
        self.movers[entity.uid] = Mover(
            entity, [start, *points],
            speed=max(0.0, float(props.get("speed", 40.0))),
            pause=max(0.0, float(props.get("pause", 0.5))),
            loop=loop if loop in LOOPS else "back",
            asleep=bool(props.get("on_screen", False)),
            on_end=list(fmt_actions.as_list(props.get("on_end"))))

    def progress(self, entity: EntityData) -> float:
        """Distance parcourue par ``entity`` sur son chemin (pixels ; 0 sans
        ``Mover``) : la tour vise l'ennemi le plus avancé."""
        mover = self.movers.get(entity.uid)
        return mover.travelled if mover is not None else 0.0

    def _arrived(self, mover: Mover) -> None:
        """Arrivée pour de bon : ``"mover.end"``, puis les actions ``on_end``."""
        self.engine.events.emit("mover.end", mover.entity)
        runner = getattr(self.engine, "actions", None)
        if mover.on_end and runner is not None:
            runner.run(mover.on_end, entity=mover.entity, source=f"fin du chemin de {mover.entity.name}")

    def _velocity(self, mover: Mover, dt: float) -> tuple[float, float]:
        """Vitesse pour cette image ; passe au point suivant à l'arrivée."""
        if mover.done or len(mover.points) < 2 or mover.speed <= 0.0 or dt <= 0.0:
            return 0.0, 0.0
        if mover.wait > 0.0:
            mover.wait -= dt
            return 0.0, 0.0
        x, y = mover.entity.x, mover.entity.y
        tx, ty = mover.points[mover.index]
        dx, dy = tx - x, ty - y
        distance = math.hypot(dx, dy)
        if distance <= ARRIVE:
            self._next(mover)
            return 0.0, 0.0
        health = getattr(self.engine, "health", None)
        if health is not None and health.is_stunned(mover.entity):
            return 0.0, 0.0                             # étourdie : elle attend
        speed = min(mover.speed * speed_factor(self.engine, mover.entity), distance / dt)
        return dx / distance * speed, dy / distance * speed

    @staticmethod
    def _next(mover: Mover) -> None:
        last = len(mover.points) - 1
        at_end = mover.index == (last if mover.step > 0 else 0)
        if at_end or mover.loop == "cycle" and mover.index == 0:
            mover.wait = mover.pause
        if mover.loop == "cycle":
            mover.index = (mover.index + 1) % len(mover.points)
            return
        if at_end:
            if mover.loop in ("stop", "remove"):
                mover.done = True
                return
            mover.step = -mover.step
        mover.index += mover.step
