"""WaveManager : arènes et vagues d'ennemis (beat'em up).

Une zone de carte avec la propriété ``arene`` (ou ``arena``, vraie) est une
**arène**. Les entités qui ont un composant ``Wave`` dont le réglage
``arena`` porte son nom n'entrent pas dans le jeu au chargement de la scène :
elles attendent leur **vague** (``wave`` : 1, 2, 3…).

Quand le joueur entre dans l'arène (et, si elle est plus large que la vue,
quand la vue y tient tout entière, à :data:`ARENA_SNAP` pixels près : la
caméra ne saute pas), elle se ferme :

- la caméra ne sort plus de l'arène (de gauche à droite) ;
- des murs invisibles retiennent tout le monde entre ses bords ;
- la première vague entre : chaque entité arrive ``delay`` secondes après
  le début de sa vague, à sa place (``enter`` : ``here``), ou au bord gauche
  ou droit de la vue, à sa hauteur (``left``, ``right``).

Quand toutes les entités d'une vague sont vaincues (retirées du jeu, ou
mortes), la suivante entre ; après la dernière, l'arène s'ouvre : la
caméra et les murs sont rendus, les actions de la propriété ``fin`` (ou
``on_clear``, en JSON) s'exécutent.

Les ennemis vaincus pour de bon ne reviennent pas (voir
:meth:`~orvyx.runtime.engine.Engine.remove_entity`) : une arène dont toutes
les entités ont été vaincues ne se ferme plus.

Publie ``"arena.started"`` (nom), ``"wave.started"`` (nom, numéro),
``"wave.spawned"`` (entité) et ``"arena.cleared"`` (nom).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.checkpoints import truthy
from orvyx.runtime.managers.health import collider_box
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Propriétés de zone qui en font une arène, et actions quand elle s'ouvre.
ARENA_KEYS = ("arene", "arena")
CLEAR_KEYS = ("fin", "on_clear")
#: Où une entité de vague arrive.
ENTRANCES = ("here", "left", "right")
#: La vue entre dans l'arène quand la caméra n'a plus que ces pixels à rattraper.
ARENA_SNAP = 4.0
#: Épaisseur des murs invisibles de l'arène (pixels).
BARRIER_THICKNESS = 32.0
#: Hauteur des murs quand le monde n'a pas de limites.
BARRIER_HEIGHT = 100000.0


@dataclass
class Arena:
    """Une arène de la scène.

    Attributes:
        name: nom de la zone.
        rect: ``(x, y, largeur, hauteur)`` dans le monde.
        properties: propriétés de la zone.
        waves: entités en attente, par numéro de vague.
        wave: vague en cours (0 : pas commencée).
        timers: ``[temps restant, entité]`` de la vague en cours, pas encore entrées.
        alive: entités de la vague en cours entrées dans le jeu.
        done: déjà ouverte (ou rien à combattre).
    """

    name: str
    rect: tuple[float, float, float, float]
    properties: dict
    waves: dict[int, list[EntityData]] = field(default_factory=dict)
    wave: int = 0
    timers: list[list] = field(default_factory=list)
    alive: list[EntityData] = field(default_factory=list)
    done: bool = False

    def contains(self, x: float, y: float) -> bool:
        """Le point ``(x, y)`` du monde est-il dans l'arène ?"""
        ax, ay, aw, ah = self.rect
        return ax <= x <= ax + aw and ay <= y <= ay + ah


class WaveManager(Manager):
    """Arènes et vagues de la scène courante.

    Attributes:
        arenas: arènes, par nom.
        active: l'arène fermée en ce moment (``None`` : aucune).
    """

    name = "waves"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.arenas: dict[str, Arena] = {}
        self.active: Arena | None = None
        self._held: dict[str, dict[int, list[tuple[float, str, EntityData]]]] = {}
        self._barriers: list = []
        self._bounds = None

    def setup(self) -> None:
        """Retient les entités de vague avant les autres managers, puis lit les
        arènes des cartes (le WorldManager les a chargées)."""
        events = self.engine.events
        events.subscribe("scene.loading", self._hold_back)
        events.subscribe("scene.loaded", self._on_scene_loaded)

    def shutdown(self) -> None:
        """Oublie les arènes."""
        self.arenas.clear()
        self.active = None
        self._held.clear()
        self._barriers = []

    def update(self, dt: float) -> None:
        """Ferme l'arène où entre le joueur, fait entrer les vagues, l'ouvre à la fin."""
        if self.active is None:
            player = self._player()
            if player is None:
                return
            x, y = collider_box(player).center
            for arena in self.arenas.values():
                if not arena.done and arena.contains(x, y) and self._view_inside(arena):
                    self.start(arena.name)
                    break
            return
        arena = self.active
        for timer in list(arena.timers):
            timer[0] -= dt
            if timer[0] <= 0.0:
                arena.timers.remove(timer)
                self._spawn(arena, timer[1], timer[2])
        if arena.timers:
            return
        if all(self._defeated(e) for e in arena.alive):
            following = sorted(n for n in arena.waves if n > arena.wave)
            if following:
                self._start_wave(arena, following[0])
            else:
                self.clear()

    # --- API --------------------------------------------------------------

    def start(self, name: str) -> bool:
        """Ferme l'arène ``name`` et fait entrer sa première vague.

        Returns:
            ``False`` si elle n'existe pas, est déjà ouverte, ou si une autre
            arène est fermée.
        """
        arena = self.arenas.get(name)
        if arena is None or arena.done or self.active is not None:
            return False
        self.active = arena
        self._lock(arena)
        log.info("Arène %s", name)
        self.engine.events.emit("arena.started", name)
        self._start_wave(arena, min(arena.waves))
        return True

    def clear(self) -> None:
        """Ouvre l'arène fermée : caméra et murs rendus, actions ``fin``."""
        arena = self.active
        if arena is None:
            return
        self.active = None
        arena.done = True
        self._unlock()
        log.info("Arène %s finie", arena.name)
        self.engine.events.emit("arena.cleared", arena.name)
        actions = next((arena.properties[k] for k in CLEAR_KEYS if arena.properties.get(k)), None)
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, source=f"fin de l'arène {arena.name}")

    # --- interne -------------------------------------------------------------

    def _hold_back(self, scene: SceneDocument) -> None:
        """Sort de la scène les entités de vague (avant que les managers les voient)."""
        self.arenas.clear()
        self.active = None
        self._barriers = []
        self._bounds = None
        self._held = {}
        for entity in list(scene.all_entities()):
            component = entity.get_component("Wave")
            if component is None or scene.find_entity(entity.uid) is None:
                continue
            props = component.props
            arena = str(props.get("arena") or "")
            if not arena:
                continue
            wave = max(1, int(props.get("wave", 1)))
            enter = str(props.get("enter", "here"))
            delay = max(0.0, float(props.get("delay", 0.0)))
            scene.remove_entity(entity.uid, undo=False)
            self._held.setdefault(arena, {}).setdefault(wave, []).append(
                (delay, enter if enter in ENTRANCES else "here", entity))

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        world = getattr(self.engine, "world", None)
        if world is None:
            return
        for loaded in world.maps:
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    properties = map_properties(obj.properties)
                    if not any(truthy(properties.get(k)) for k in ARENA_KEYS):
                        continue
                    (x0, y0), (x1, y1) = loaded.to_world(obj.x, obj.y), \
                        loaded.to_world(obj.x + obj.width, obj.y + obj.height)
                    arena = Arena(obj.name, (min(x0, x1), min(y0, y1), abs(x1 - x0),
                                             abs(y1 - y0)), properties)
                    held = self._held.get(obj.name, {})
                    arena.waves = {n: [e for _d, _w, e in held[n]] for n in held}
                    arena.done = not arena.waves
                    self.arenas[obj.name] = arena
        for name in self._held:
            if name not in self.arenas:
                log.warning("Composant Wave : arène introuvable : %s", name)

    def _start_wave(self, arena: Arena, number: int) -> None:
        arena.wave = number
        arena.alive = []
        held = self._held.get(arena.name, {}).get(number, [])
        arena.timers = [[delay, enter, entity] for delay, enter, entity in held]
        self.engine.events.emit("wave.started", arena.name, number)
        for timer in [t for t in arena.timers if t[0] <= 0.0]:
            arena.timers.remove(timer)
            self._spawn(arena, timer[1], timer[2])

    def _spawn(self, arena: Arena, enter: str, entity: EntityData) -> None:
        if enter in ("left", "right"):
            camera = getattr(self.engine, "camera", None)
            box = collider_box(entity)
            half = (box.x1 - box.x0) / 2
            if camera is not None:
                cx, _cy = camera.view_position
                vw, _vh = camera.view_size()
                left, right = cx - vw / 2, cx + vw / 2
            else:
                left, right = arena.rect[0], arena.rect[0] + arena.rect[2]
            x = left + half + 1 if enter == "left" else right - half - 1
            translate(entity, x - box.center[0], 0.0)
        self.engine.add_entity(entity)
        arena.alive.append(entity)
        self.engine.events.emit("wave.spawned", entity)

    def _defeated(self, entity: EntityData) -> bool:
        scene = self.engine.scene
        if scene is None or scene.find_entity(entity.uid) is None:
            return True
        health = getattr(self.engine, "health", None)
        return health is not None and health.is_dead(entity)

    def _view_inside(self, arena: Arena) -> bool:
        """La vue tient-elle dans l'arène, de gauche à droite (sinon : vrai) ?"""
        camera = getattr(self.engine, "camera", None)
        if camera is None:
            return True
        cx, _cy = camera.view_position
        vw, _vh = camera.view_size()
        ax, _ay, aw, _ah = arena.rect
        if aw < vw:
            return True
        shift = max(0.0, ax - (cx - vw / 2)) + max(0.0, cx + vw / 2 - (ax + aw))
        return shift <= ARENA_SNAP

    def _lock(self, arena: Arena) -> None:
        ax, ay, aw, ah = arena.rect
        camera = getattr(self.engine, "camera", None)
        if camera is not None:
            self._bounds = camera.bounds
            if camera.bounds is not None:
                _bx, by, _bw, bh = camera.bounds
                camera.bounds = (ax, by, aw, bh)
            else:
                camera.bounds = (ax, ay - BARRIER_HEIGHT / 2, aw, ah + BARRIER_HEIGHT)
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            top, height = ay - BARRIER_HEIGHT / 2, ah + BARRIER_HEIGHT
            t = BARRIER_THICKNESS
            self._barriers = (physics.add_barrier(ax - t, top, t, height, "Arena")
                              + physics.add_barrier(ax + aw, top, t, height, "Arena"))

    def _unlock(self) -> None:
        camera = getattr(self.engine, "camera", None)
        if camera is not None:
            camera.bounds = self._bounds
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            physics.remove_barrier(self._barriers)
        self._barriers = []

    def _player(self) -> EntityData | None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        if actor is not None:
            return actor.entity
        scene = self.engine.scene
        return next((e for e in scene.all_entities() if roles.is_player(e)), None) \
            if scene is not None else None
