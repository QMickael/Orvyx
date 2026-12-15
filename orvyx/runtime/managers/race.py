"""RaceManager : tours de piste, passages dans l'ordre et chronomètre.

Une course se fait avec des **passages** : des entités qui portent un
composant ``RaceGate``, un rectangle (``width`` × ``height``) centré sur
l'entité et tourné avec son Transform. Celui d'ordre 0 est la **ligne de
départ et d'arrivée** ; les autres (1, 2, 3…) se franchissent dans
l'ordre (des trous dans la suite ne gênent pas : 1, 2, 5). Un tour compte quand un coureur repasse la ligne après avoir
franchi tous les passages, dans l'ordre : couper la piste, ou la faire à
l'envers, ne compte pas. Franchir, c'est **entrer** dans le rectangle : un
coureur qui part sur la ligne doit d'abord en sortir.

Les réglages sont sur un composant ``Race`` de la scène (un seul) : nombre
de tours (``laps``), départ avec la scène (``auto``) ou avec l'action
``race`` (``actions``), actions à chaque tour (``on_lap``) et à l'arrivée
(``on_finish``) du joueur. Sans ``Race``, il y a 3 tours et la course part
avec la scène.

Les **coureurs** sont les joueurs (et les entités ajoutées par
:meth:`RaceManager.join`, les adversaires). Pour le joueur, les variables
de partie suivantes sont tenues à jour (pour le HUD) :

- ``tour`` et ``tours`` : son tour en cours et leur nombre ;
- ``chrono`` : le temps de sa course (``1:05.32``) ; ``chrono_tour`` :
  celui de son tour en cours ; ``meilleur_tour`` : son meilleur tour
  (``-`` sans tour fini).

- ``place`` et ``coureurs`` : sa place et le nombre de coureurs ;
- ``depart`` : le compte à rebours (``3``, ``2``, ``1``, puis « Partez ! »
  une seconde), vide le reste du temps.

**Compte à rebours** (``countdown`` du ``Race``, 3 secondes par défaut ; 0 :
aucun) : au départ, les coureurs attendent sur la grille, sans pouvoir
bouger, puis la course part.

**Adversaires** : une entité avec un composant ``RaceDriver`` court seule.
Elle se conduit comme le véhicule du joueur (voir
:mod:`~orvyx.runtime.vehicle`, mêmes réglages et mêmes surfaces) et vise le
centre du prochain passage à franchir : ajoutez des passages pour lui faire
suivre la piste dans les virages. Elle ralentit quand le virage est serré
(``caution``), et recule pour se dégager si elle reste bloquée. Arrivée,
elle lève le pied.

Publie ``"race.countdown"`` (secondes qui restent), ``"race.started"``,
``"race.checkpoint"`` (entité, ordre),
``"race.lap"`` (entité, tour fini, son temps) et ``"race.finished"``
(entité, temps total, place).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.tree import translate
from orvyx.runtime.vehicle import Vehicle

#: Variables de partie tenues pour le joueur.
LAP_VAR, LAPS_VAR = "tour", "tours"
TIME_VAR, LAP_TIME_VAR, BEST_VAR = "chrono", "chrono_tour", "meilleur_tour"
PLACE_VAR, RACERS_VAR, COUNTDOWN_VAR = "place", "coureurs", "depart"
#: Meilleur tour affiché tant qu'aucun n'est fini.
NO_TIME = "-"
#: Texte du moteur affiché au départ, et combien de temps (secondes).
GO_TEXT, GO_TIME = "race.go", 1.0
#: Pilote : écart d'angle (degrés) qui met le volant à fond.
FULL_STEER = 25.0
#: Pilote : bloqué (presque à l'arrêt en accélérant) ce temps, il recule ce temps.
STUCK_TIME, REVERSE_TIME = 0.8, 0.7
STUCK_SPEED = 8.0


def format_time(seconds: float) -> str:
    """``65.326`` → ``"1:05.32"`` (minutes, secondes, centièmes)."""
    hundredths = max(0, int(math.floor(float(seconds) * 100 + 1e-6)))
    minutes, rest = divmod(hundredths, 6000)
    return f"{minutes}:{rest // 100:02d}.{rest % 100:02d}"


def setting(entity: EntityData | None, component: str, key: str):
    """Réglage ``key`` du composant ``component`` de ``entity`` (valeur par
    défaut s'il manque ou sans entité)."""
    comp = entity.get_component(component) if entity is not None else None
    if comp is not None and key in comp.props:
        return comp.props[key]
    return next((f["default"] for f in ComponentData.REGISTRY.get(component, [])
                 if f["key"] == key), None)


def gate_contains(entity: EntityData, x: float, y: float) -> bool:
    """Le point du monde ``(x, y)`` est-il dans le passage ``entity`` ?"""
    width = float(setting(entity, "RaceGate", "width") or 0.0)
    height = float(setting(entity, "RaceGate", "height") or 0.0)
    dx, dy = x - entity.x, y - entity.y
    transform = entity.get_component("Transform")
    rotation = float(transform.props.get("rotation", 0.0)) if transform is not None else 0.0
    if rotation:
        a = math.radians(-rotation)
        dx, dy = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
    return abs(dx) <= width / 2 and abs(dy) <= height / 2


@dataclass
class Racer:
    """Un coureur.

    Attributes:
        entity: son entité.
        lap: son tour en cours (1 au départ).
        next: ordre du prochain passage à franchir (0 : la ligne).
        passed: passages franchis depuis le départ (pour le classement).
        time: temps de sa course (secondes), arrêté à l'arrivée.
        lap_time: temps de son tour en cours.
        laps: temps de ses tours finis.
        finished: il a passé l'arrivée ; ``place`` : sa place.
        inside: passages où il se trouve (il doit en sortir pour les refranchir).
    """

    entity: EntityData
    lap: int = 1
    next: int = 0
    passed: int = 0
    time: float = 0.0
    lap_time: float = 0.0
    laps: list[float] = field(default_factory=list)
    finished: bool = False
    place: int = 0
    inside: set[str] = field(default_factory=set)

    @property
    def best(self) -> float | None:
        """Son meilleur tour, ``None`` s'il n'en a fini aucun."""
        return min(self.laps) if self.laps else None


@dataclass
class Driver:
    """Un adversaire : son véhicule et de quoi se dégager.

    Attributes:
        entity: son entité.
        vehicle: sa conduite.
        caution: de 0 à 1 : combien il lève le pied dans les virages serrés.
        stuck: temps passé bloqué ; ``reverse`` : temps de marche arrière qui reste.
    """

    entity: EntityData
    vehicle: Vehicle
    caution: float = 0.6
    stuck: float = 0.0
    reverse: float = 0.0


class RaceManager(Manager):
    """Course de la scène (``engine.race``).

    Attributes:
        gates: passages de la scène, par ordre (plusieurs par ordre possibles).
        racers: coureurs, par uid.
        running: la course est partie (et pas arrêtée).
        laps: nombre de tours.
    """

    name = "race"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.gates: dict[int, list[EntityData]] = {}
        self.racers: dict[str, Racer] = {}
        self.running = False
        self.laps = 3
        self.settings: EntityData | None = None
        self.drivers: dict[str, Driver] = {}
        #: Secondes du compte à rebours qui restent (0 : pas de compte en cours).
        self.countdown = 0.0
        self._finishers = 0
        self._go_time = 0.0
        self._shown = 0

    def setup(self) -> None:
        """Suit les scènes et les entités qui entrent ou quittent le jeu."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.added", self._add_driver)
        self.engine.events.subscribe("entity.removed", self._on_removed)

    # --- API --------------------------------------------------------------

    @property
    def active(self) -> bool:
        """La scène a-t-elle une course (une ligne d'arrivée) ?"""
        return 0 in self.gates

    @property
    def checkpoints(self) -> list[int]:
        """Ordres des passages à franchir avant la ligne, dans l'ordre."""
        return sorted(order for order in self.gates if order)

    def join(self, entity: EntityData) -> Racer:
        """Fait de ``entity`` un coureur (s'il ne l'est pas déjà) ; le rend."""
        racer = self.racers.get(entity.uid)
        if racer is None:
            racer = Racer(entity=entity, next=self._first())
            racer.inside = self._inside(entity)
            self.racers[entity.uid] = racer
        return racer

    def racer(self, entity: EntityData | str) -> Racer | None:
        """Le coureur ``entity`` (ou d'uid donné), ``None`` s'il ne court pas."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self.racers.get(uid)

    @property
    def holding(self) -> bool:
        """Les coureurs attendent-ils la fin du compte à rebours ?"""
        return self.countdown > 0.0

    def start(self, countdown: bool = True) -> bool:
        """Remet les coureurs au premier tour, chronos à zéro, et fait partir
        la course : après le compte à rebours du ``Race`` (sauf
        ``countdown=False``), sinon tout de suite.

        Returns:
            ``False`` si la scène n'a pas de ligne d'arrivée.
        """
        if not self.active:
            return False
        self._join_players()
        for uid, old in list(self.racers.items()):
            self.racers[uid] = Racer(entity=old.entity, next=self._first(),
                                     inside=self._inside(old.entity))
        self.running, self._finishers = False, 0
        seconds = max(0, int(setting(self.settings, "Race", "countdown") or 0)) if countdown else 0
        self.countdown, self._shown = float(seconds), 0
        if seconds:
            self._tick_countdown(0.0)
        else:
            self._go()
        self._publish()
        return True

    def stop(self) -> None:
        """Arrête la course (les chronos ne bougent plus)."""
        self.running, self.countdown = False, 0.0

    def standings(self) -> list[Racer]:
        """Coureurs du premier au dernier : arrivés d'abord (dans l'ordre
        d'arrivée), puis selon les passages franchis et la distance au
        prochain passage."""
        def key(racer: Racer):
            if racer.finished:
                return (0, racer.place, 0.0)
            return (1, -racer.passed, self._distance_to_next(racer))
        return sorted(self.racers.values(), key=key)

    def place_of(self, entity: EntityData) -> int:
        """Place de ``entity`` dans la course (1 : en tête ; 0 s'il ne court pas)."""
        for i, racer in enumerate(self.standings(), 1):
            if racer.entity.uid == entity.uid:
                return i
        return 0

    def finished(self, entity: EntityData | None = None) -> bool:
        """Le joueur (ou ``entity``) a-t-il passé l'arrivée ?"""
        if entity is None:
            player = self._player()
            entity = player.entity if player is not None else None
        racer = self.racer(entity) if entity is not None else None
        return racer is not None and racer.finished

    # --- boucle -----------------------------------------------------------

    def update(self, dt: float) -> None:
        """Compte à rebours, adversaires, chronos, passages, tours et arrivées."""
        if self.countdown > 0.0:
            self._tick_countdown(dt)
        elif self._go_time > 0.0:
            self._go_time -= dt
            if self._go_time <= 0.0:
                self._set_var(COUNTDOWN_VAR, "")
        for driver in list(self.drivers.values()):
            self._steer(driver, dt)
        if not self.running:
            return
        self._join_players()
        for racer in list(self.racers.values()):
            if racer.finished:
                continue
            racer.time += dt
            racer.lap_time += dt
            entity = racer.entity
            now = self._inside(entity)
            for order in sorted(self.gates):
                entered = [g for g in self.gates[order] if g.uid in now and g.uid not in racer.inside]
                if entered and order == racer.next:
                    self._pass(racer, order)
            racer.inside = now
        self._publish()

    # --- interne ----------------------------------------------------------

    def _tick_countdown(self, dt: float) -> None:
        self.countdown = max(0.0, self.countdown - dt)
        if self.countdown <= 0.0:
            self._go()
            return
        shown = max(1, math.ceil(self.countdown - 1e-9))
        if shown != self._shown:
            self._shown = shown
            self._set_var(COUNTDOWN_VAR, str(shown))
            self.engine.events.emit("race.countdown", shown)

    def _go(self) -> None:
        """Le départ est donné."""
        self.countdown, self.running = 0.0, True
        language = getattr(self.engine, "language", None)
        self._set_var(COUNTDOWN_VAR, language.text(GO_TEXT) if language is not None else "")
        self._go_time = GO_TIME
        self.engine.events.emit("race.started")

    def _set_var(self, name: str, value) -> None:
        scripts = getattr(self.engine, "scripts", None)
        if scripts is not None:
            scripts.game[name] = value

    def _add_driver(self, entity: EntityData) -> None:
        """Fait courir ``entity`` si elle a un ``RaceDriver``."""
        if not entity.has_component("RaceDriver") or entity.uid in self.drivers:
            return
        props = entity.get_component("RaceDriver").props
        transform = entity.get_component("Transform")
        heading = float(transform.props.get("rotation", 0.0)) if transform is not None else 0.0

        def get(key: str) -> float:
            return float(setting(entity, "RaceDriver", key) if key not in props else props[key])

        self.drivers[entity.uid] = Driver(
            entity, Vehicle(max_speed=max(0.0, get("speed")),
                            acceleration=max(0.0, get("acceleration")),
                            turn_speed=max(0.0, get("turn_speed")),
                            grip=max(0.0, min(1.0, get("grip"))), heading=heading % 360.0),
            caution=max(0.0, min(1.0, get("caution"))))
        if self.active:
            self.join(entity)

    def _target(self, racer: Racer) -> tuple[float, float] | None:
        gates = self.gates.get(racer.next) or []
        if not gates:
            return None
        gate = min(gates, key=lambda g: math.hypot(g.x - racer.entity.x, g.y - racer.entity.y))
        return gate.x, gate.y

    def _steer(self, driver: Driver, dt: float) -> None:
        """Un pas de conduite d'un adversaire."""
        entity, vehicle = driver.entity, driver.vehicle
        physics = getattr(self.engine, "physics", None)
        body = physics.body_of(entity) if physics is not None else None
        if body is not None and body.dynamic:
            vehicle.hit(*physics.velocity_of(entity))     # un mur, un autre coureur
        racer = self.racer(entity)
        throttle = steer = 0.0
        target = self._target(racer) if racer is not None else None
        if self.running and racer is not None and not racer.finished and target is not None:
            wanted = math.degrees(math.atan2(target[1] - entity.y, target[0] - entity.x))
            gap = (wanted - vehicle.heading + 180.0) % 360.0 - 180.0
            steer = max(-1.0, min(1.0, gap / FULL_STEER))
            turn = min(1.0, max(0.0, (abs(gap) - 30.0) / 90.0))   # 0 en ligne droite, 1 à 120°
            throttle = 1.0 - driver.caution * turn * 1.3
            if driver.reverse > 0.0:                     # il se dégage
                driver.reverse -= dt
                throttle, steer = -1.0, -steer
            elif throttle > 0.0 and abs(vehicle.speed) < STUCK_SPEED:
                driver.stuck += dt
                if driver.stuck > STUCK_TIME:
                    driver.stuck, driver.reverse = 0.0, REVERSE_TIME
            else:
                driver.stuck = 0.0
        world = getattr(self.engine, "world", None)
        surface = world.surface_at(entity.x, entity.y) if world is not None else None
        vx, vy = vehicle.step(throttle, steer, dt, surface)
        if physics is None or not physics.set_velocity(entity, vx, vy):
            if (vx, vy) != (0.0, 0.0):
                translate(entity, vx * dt, vy * dt)
        transform = entity.get_component("Transform")
        if transform is not None:
            transform.props["rotation"] = round(vehicle.heading, 3)

    def _first(self) -> int:
        """Premier passage à franchir après la ligne."""
        orders = self.checkpoints
        return orders[0] if orders else 0

    def _pass(self, racer: Racer, order: int) -> None:
        events = self.engine.events
        racer.passed += 1
        if order != 0:
            later = [o for o in self.checkpoints if o > order]
            racer.next = later[0] if later else 0
            events.emit("race.checkpoint", racer.entity, order)
            return
        lap_time = racer.lap_time
        racer.laps.append(lap_time)
        racer.lap_time = 0.0
        racer.next = self._first()
        player = self._is_player(racer.entity)
        events.emit("race.lap", racer.entity, racer.lap, lap_time)
        if racer.lap >= self.laps:
            self._finishers += 1
            racer.finished, racer.place = True, self._finishers
            events.emit("race.finished", racer.entity, racer.time, racer.place)
            if player:
                self._publish()
                self._run("on_finish", racer.entity)
            return
        racer.lap += 1
        if player:
            self._run("on_lap", racer.entity)

    def _run(self, key: str, entity: EntityData) -> None:
        actions = setting(self.settings, "Race", key)
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=entity, source=f"course ({key})")

    def _inside(self, entity: EntityData) -> set[str]:
        return {g.uid for gates in self.gates.values() for g in gates
                if gate_contains(g, entity.x, entity.y)}

    def _distance_to_next(self, racer: Racer) -> float:
        gates = self.gates.get(racer.next) or []
        return min((math.hypot(g.x - racer.entity.x, g.y - racer.entity.y) for g in gates),
                   default=0.0)

    def _player(self):
        entities = getattr(self.engine, "entities", None)
        return entities.player if entities is not None else None

    def _is_player(self, entity: EntityData) -> bool:
        player = self._player()
        return player is not None and player.entity.uid == entity.uid

    def _join_players(self) -> None:
        entities = getattr(self.engine, "entities", None)
        for actor in (entities.players if entities is not None else ()):
            self.join(actor.entity)

    def _publish(self) -> None:
        """Variables de partie du joueur."""
        scripts = getattr(self.engine, "scripts", None)
        player = self._player()
        racer = self.racer(player.entity) if player is not None else None
        if scripts is None:
            return
        game = scripts.game
        game[LAPS_VAR] = self.laps
        game[LAP_VAR] = min(racer.lap, self.laps) if racer is not None else 1
        game[TIME_VAR] = format_time(racer.time if racer is not None else 0.0)
        game[LAP_TIME_VAR] = format_time(racer.lap_time if racer is not None else 0.0)
        best = racer.best if racer is not None else None
        game[BEST_VAR] = format_time(best) if best is not None else NO_TIME
        game[PLACE_VAR] = self.place_of(racer.entity) if racer is not None else 0
        game[RACERS_VAR] = len(self.racers)
        game.setdefault(COUNTDOWN_VAR, "")

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.gates.clear()
        self.racers.clear()
        self.drivers.clear()
        self.running, self._finishers, self.settings = False, 0, None
        self.countdown, self._go_time = 0.0, 0.0
        scripts = getattr(self.engine, "scripts", None)
        if scripts is not None and COUNTDOWN_VAR in scripts.game:   # course d'avant
            scripts.game[COUNTDOWN_VAR] = ""
        for entity in scene.all_entities():
            if entity.has_component("RaceGate"):
                order = max(0, int(setting(entity, "RaceGate", "order") or 0))
                self.gates.setdefault(order, []).append(entity)
            if entity.has_component("Race") and self.settings is None:
                self.settings = entity
        self.laps = max(1, int(setting(self.settings, "Race", "laps") or 1))
        for entity in scene.all_entities():
            self._add_driver(entity)
        if self.active:
            self._publish()
            if setting(self.settings, "Race", "start") != "actions":
                self.start()

    def _on_removed(self, entity: EntityData) -> None:
        self.racers.pop(entity.uid, None)
        self.drivers.pop(entity.uid, None)
        for order, gates in list(self.gates.items()):
            gates[:] = [g for g in gates if g.uid != entity.uid]
            if not gates:
                del self.gates[order]
