"""AIManager : comportements prêts des PNJ et des ennemis (composant ``Brain``).

Chaque entité qui a un composant ``Brain`` agit seule, sans script :

=============  =============================================================
``idle``       reste immobile ;
``wander``     erre : va vers un point au hasard de sa zone (objet de carte
               ``zone``, sinon un cercle de ``radius`` autour de son poste),
               s'arrête ``pause`` secondes, recommence ;
``patrol``     fait la ronde d'un chemin (``path`` : un polygone de la carte,
               ou des points nommés « Ronde 1 », « Ronde 2 »…), avec une
               pause à chaque point ;
``chase``      poursuit le joueur quand il le voit (à moins de ``sight``
               pixels, sans mur entre eux), abandonne au-delà de
               ``give_up`` pixels ; sinon, fait ce que dit ``calm`` ;
``flee``       fuit le joueur qu'il voit, jusqu'à ``give_up`` pixels ;
               sinon, ``calm`` ;
``return``     retourne à son poste (sa position de départ) et y reste.
=============  =============================================================

``calm`` (``idle``, ``wander``, ``patrol`` ou ``return``) est ce que fait
l'entité quand elle n'a pas le joueur en vue. Elle marche à ``speed``, court
à ``run_speed`` (poursuite, fuite). ``turn`` retourne son image quand elle
va vers la gauche (image dessinée tournée vers la droite, sans animation).

Les murs sont évités : avant chaque pas, l'entité sonde le chemin dans
l'espace physique (:meth:`~.physics.PhysicsManager.obstacle`) et prend la
direction libre la plus proche de celle qu'elle voulait ; bloquée, elle
choisit un autre but. Avec un ``RigidBody`` dynamique, c'est sa vitesse
qui est réglée (comme le joueur) ; sinon elle est déplacée directement.

Pendant un dialogue avec elle, l'entité s'arrête.

Événements : publie ``"ai.mode"`` (entité, mode) quand une entité change de
mode (``calm``, ``chase``, ``flee``, ``return``).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Any

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.entities import facing
from orvyx.runtime.tree import translate

#: Comportements, et ceux qu'on peut faire au calme.
BEHAVIOURS = ("idle", "wander", "patrol", "chase", "flee", "return")
CALM_BEHAVIOURS = ("idle", "wander", "patrol", "return")

#: Distance (pixels) à laquelle un but est atteint, ou le joueur rattrapé.
ARRIVE = 4.0
CATCH = 14.0
#: Directions essayées autour de celle voulue (degrés), dans l'ordre.
DETOURS = (0, 30, -30, 60, -60, 90, -90, 125, -125)
#: Au-delà (secondes sans avancer), l'entité est bloquée : elle change de but.
STUCK_AFTER = 0.8


@dataclass
class BrainState:
    """Ce que pense une entité.

    Attributes:
        entity: l'entité.
        settings: réglages du composant ``Brain``.
        home: son poste (position de départ).
        mode: ``"calm"``, ``"chase"``, ``"flee"`` ou ``"return"``.
        target: point visé (``None`` : aucun).
        wait: secondes de pause restantes.
        path: points de la ronde (monde) ; ``step`` : le prochain.
    """

    entity: EntityData
    settings: dict
    home: tuple[float, float]
    mode: str = "calm"
    target: tuple[float, float] | None = None
    wait: float = 0.0
    path: list[tuple[float, float]] = field(default_factory=list)
    step: int = 0
    zone: Any = None
    radius: float = 4.0
    offset: tuple[float, float] = (0.0, 0.0)
    _stuck: float = 0.0
    _last: tuple[float, float] = (0.0, 0.0)

    def get(self, key: str, default: Any) -> Any:
        """Réglage ``key`` du composant (``default`` s'il est absent)."""
        value = self.settings.get(key)
        return default if value in (None, "") else value

    @property
    def behaviour(self) -> str:
        """Comportement principal."""
        value = str(self.get("behaviour", "wander"))
        return value if value in BEHAVIOURS else "wander"

    @property
    def calm(self) -> str:
        """Comportement au calme."""
        value = str(self.get("calm", "wander"))
        return value if value in CALM_BEHAVIOURS else "wander"


class AIManager(Manager):
    """Les entités qui ont un ``Brain``.

    Attributes:
        brains: état de chaque entité, par uid.
        rng: tirages (errance) ; graine fixe pour des tests reproductibles.
    """

    name = "ai"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.brains: dict[str, BrainState] = {}
        self.rng = random.Random()

    def setup(self) -> None:
        """Écoute les scènes (après le WorldManager : les cartes sont chargées)."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)

    def shutdown(self) -> None:
        """Oublie les entités."""
        self.brains.clear()

    def update(self, dt: float) -> None:
        """Chaque entité décide où aller, puis y va."""
        for brain in list(self.brains.values()):
            self._think(brain, dt)

    # --- API --------------------------------------------------------------

    def brain(self, entity: EntityData | str) -> BrainState | None:
        """État de l'entité (ou de l'uid) ``entity``."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self.brains.get(uid)

    def sees_player(self, brain: BrainState, distance: float | None = None) -> bool:
        """Le joueur est-il à moins de ``distance`` (défaut : la portée de vue),
        sans mur entre eux ?"""
        player = self._player()
        if player is None:
            return False
        reach = float(brain.get("sight", 80.0)) if distance is None else distance
        if self._distance(brain.entity, player) > reach:
            return False
        physics = getattr(self.engine, "physics", None)
        return physics is None or physics.line_of_sight(self._center(brain),
                                                        (player.x, player.y))

    # --- décision -----------------------------------------------------------

    def _think(self, brain: BrainState, dt: float) -> None:
        dialog = getattr(self.engine, "dialog", None)
        if dialog is not None and dialog.active and dialog.current.entity is brain.entity:
            self._walk(brain, 0.0, 0.0, dt)                   # il écoute
            return
        player = self._player()
        behaviour = brain.behaviour
        if behaviour in ("chase", "flee"):
            give_up = float(brain.get("give_up", 140.0))
            active = "chase" if behaviour == "chase" else "flee"
            if brain.mode == active:
                if player is None or self._distance(brain.entity, player) > give_up:
                    self._set_mode(brain, "calm")             # abandonne
            elif self.sees_player(brain):
                self._set_mode(brain, active)
        elif behaviour == "return":
            if brain.mode != "return":
                self._set_mode(brain, "return")
        if brain.mode == "chase" and player is not None:
            self._go(brain, (player.x, player.y), float(brain.get("run_speed", 55.0)), dt,
                     stop=CATCH, ignore=(player,))
        elif brain.mode == "flee" and player is not None:
            dx, dy = brain.entity.x - player.x, brain.entity.y - player.y
            length = math.hypot(dx, dy) or 1.0
            far = (brain.entity.x + dx / length * 64, brain.entity.y + dy / length * 64)
            self._go(brain, far, float(brain.get("run_speed", 55.0)), dt, stop=0.0)
        else:
            self._calm(brain, brain.calm if behaviour in ("chase", "flee") else behaviour, dt)

    def _calm(self, brain: BrainState, what: str, dt: float) -> None:
        speed = float(brain.get("speed", 30.0))
        if what == "idle":
            self._walk(brain, 0.0, 0.0, dt)
            return
        if what == "return":
            self._go(brain, brain.home, speed, dt)
            return
        if brain.wait > 0:                                    # pause
            brain.wait -= dt
            self._walk(brain, 0.0, 0.0, dt)
            return
        if brain.target is None:
            brain.target = self._next_target(brain, what)
            if brain.target is None:
                self._walk(brain, 0.0, 0.0, dt)
                return
        arrived = self._go(brain, brain.target, speed, dt)
        if arrived or brain._stuck > STUCK_AFTER:
            pause = float(brain.get("pause", 1.5))
            brain.wait = pause * (self.rng.uniform(0.5, 1.5) if what == "wander" else 1.0)
            brain.target = None
            brain._stuck = 0.0
            if what == "patrol" and brain.path:
                brain.step = (brain.step + 1) % len(brain.path)

    def _next_target(self, brain: BrainState, what: str) -> tuple[float, float] | None:
        if what == "patrol":
            return brain.path[brain.step % len(brain.path)] if brain.path else None
        if brain.zone is not None:
            loaded, obj = brain.zone
            outline = obj.outline()
            if outline:
                xs, ys = [p[0] for p in outline], [p[1] for p in outline]
                for _ in range(20):
                    mx = self.rng.uniform(min(xs), max(xs))
                    my = self.rng.uniform(min(ys), max(ys))
                    if obj.contains(mx, my):
                        return loaded.to_world(mx, my)
        radius = float(brain.get("radius", 48.0))
        angle = self.rng.uniform(0, math.tau)
        distance = radius * math.sqrt(self.rng.random())
        return (brain.home[0] + math.cos(angle) * distance,
                brain.home[1] + math.sin(angle) * distance)

    def _set_mode(self, brain: BrainState, mode: str) -> None:
        if brain.mode != mode:
            brain.mode = mode
            brain.target, brain.wait, brain._stuck = None, 0.0, 0.0
            self.engine.events.emit("ai.mode", brain.entity, mode)

    # --- déplacement ----------------------------------------------------------

    def _go(self, brain: BrainState, goal: tuple[float, float], speed: float, dt: float, *,
            stop: float = ARRIVE, ignore: tuple = ()) -> bool:
        """Va vers ``goal`` ; ``True`` si on y est (à ``stop`` près)."""
        entity = brain.entity
        dx, dy = goal[0] - entity.x, goal[1] - entity.y
        distance = math.hypot(dx, dy)
        if distance <= max(stop, ARRIVE):
            self._walk(brain, 0.0, 0.0, dt)
            return True
        direction = self._steer(brain, dx / distance, dy / distance, speed, ignore)
        if direction is None:                                 # tout est bloqué
            brain._stuck += dt
            self._walk(brain, 0.0, 0.0, dt)
            return False
        step = min(speed, distance / dt) if dt > 0 else speed
        self._walk(brain, direction[0] * step, direction[1] * step, dt)
        return False

    def _steer(self, brain: BrainState, ux: float, uy: float, speed: float,
               ignore: tuple) -> tuple[float, float] | None:
        """Direction libre la plus proche de ``(ux, uy)`` (``None`` : aucune)."""
        physics = getattr(self.engine, "physics", None)
        if physics is None:
            return ux, uy
        cx, cy = self._center(brain)
        ahead = max(10.0, speed * 0.3)
        for degrees in DETOURS:
            a = math.radians(degrees)
            vx = ux * math.cos(a) - uy * math.sin(a)
            vy = ux * math.sin(a) + uy * math.cos(a)
            start = (cx + vx * (brain.radius + 1), cy + vy * (brain.radius + 1))
            end = (cx + vx * (brain.radius + ahead), cy + vy * (brain.radius + ahead))
            if physics.obstacle(start, end, brain.radius * 0.8,
                                ignore=(brain.entity, *ignore)) is None:
                return vx, vy
        return None

    def _walk(self, brain: BrainState, vx: float, vy: float, dt: float) -> None:
        """Vitesse ``(vx, vy)`` (pixels par seconde) ; animation et direction."""
        entity = brain.entity
        moving = (vx, vy) != (0.0, 0.0)
        physics = getattr(self.engine, "physics", None)
        if physics is None or not physics.set_velocity(entity, vx, vy):
            if moving:
                translate(entity, vx * dt, vy * dt)
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        if actor is not None:
            actor.moving = moving
            if moving:
                actor.facing = facing(vx, vy, actor.facing)
            if brain.get("turn", False) and actor.drawable is not None and abs(vx) > 1e-6:
                actor.drawable.set_flip(flip_x=vx < 0)        # image tournée vers la droite
            animation = getattr(self.engine, "animation", None)
            if animation is not None:
                animation.play(entity, "walk" if moving else "idle", actor.facing)
        position = (entity.x, entity.y)
        if moving and math.hypot(position[0] - brain._last[0],
                                 position[1] - brain._last[1]) < 0.05 * max(1.0, dt * 60):
            brain._stuck += dt
        elif moving:
            brain._stuck = 0.0
        brain._last = position

    # --- outils ---------------------------------------------------------------

    def _player(self) -> EntityData | None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        return actor.entity if actor is not None else None

    @staticmethod
    def _distance(a: EntityData, b: EntityData) -> float:
        return math.hypot(a.x - b.x, a.y - b.y)

    @staticmethod
    def _center(brain: BrainState) -> tuple[float, float]:
        return brain.entity.x + brain.offset[0], brain.entity.y + brain.offset[1]

    def _map_object(self, name: str):
        world = getattr(self.engine, "world", None)
        for loaded in world.maps if world is not None else ():
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    if obj.name == name:
                        return loaded, obj
        return None

    def _path(self, name: str) -> list[tuple[float, float]]:
        """Points d'une ronde : sommets d'un polygone, ou points « nom 1 », « nom 2 »…"""
        if not name:
            return []
        found = self._map_object(name)
        if found is not None and found[1].outline():
            loaded, obj = found
            return [loaded.to_world(x, y) for x, y in obj.outline()]
        numbered: list[tuple[int, tuple[float, float]]] = []
        world = getattr(self.engine, "world", None)
        for loaded in world.maps if world is not None else ():
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    rest = obj.name[len(name):].strip() if obj.name.startswith(name) else ""
                    if rest.isdigit():
                        numbered.append((int(rest), loaded.object_center(obj)))
        if found is not None and not numbered:
            return [found[0].object_center(found[1])]
        return [point for _n, point in sorted(numbered)]

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.brains.clear()
        for entity in scene.all_entities():
            component = entity.get_component("Brain")
            if component is None:
                continue
            brain = BrainState(entity, component.props, (entity.x, entity.y),
                               _last=(entity.x, entity.y))
            box = entity.get_component("BoxCollider")
            circle = entity.get_component("CircleCollider")
            if box is not None:
                w, h = float(box.props.get("width", 16)), float(box.props.get("height", 16))
                brain.radius = max(2.0, min(w, h) / 2)
                brain.offset = (float(box.props.get("offset_x", 0)),
                                float(box.props.get("offset_y", 0)))
            elif circle is not None:
                brain.radius = max(2.0, float(circle.props.get("radius", 8)))
            zone = str(component.props.get("zone") or "")
            brain.zone = self._map_object(zone) if zone else None
            brain.path = self._path(str(component.props.get("path") or ""))
            self.brains[entity.uid] = brain
