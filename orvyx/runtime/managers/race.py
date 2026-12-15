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

Publie ``"race.started"``, ``"race.checkpoint"`` (entité, ordre),
``"race.lap"`` (entité, tour fini, son temps) et ``"race.finished"``
(entité, temps total, place).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager

#: Variables de partie tenues pour le joueur.
LAP_VAR, LAPS_VAR = "tour", "tours"
TIME_VAR, LAP_TIME_VAR, BEST_VAR = "chrono", "chrono_tour", "meilleur_tour"
#: Meilleur tour affiché tant qu'aucun n'est fini.
NO_TIME = "-"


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
        self._finishers = 0

    def setup(self) -> None:
        """Suit les scènes et les entités qui quittent le jeu."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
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

    def start(self) -> bool:
        """Fait partir la course (chronos à zéro, tous au premier tour).

        Returns:
            ``False`` si la scène n'a pas de ligne d'arrivée.
        """
        if not self.active:
            return False
        self._join_players()
        for uid, old in list(self.racers.items()):
            self.racers[uid] = Racer(entity=old.entity, next=self._first(),
                                     inside=self._inside(old.entity))
        self.running, self._finishers = True, 0
        self._publish()
        self.engine.events.emit("race.started")
        return True

    def stop(self) -> None:
        """Arrête la course (les chronos ne bougent plus)."""
        self.running = False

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
        """Chronos, passages franchis, tours et arrivées."""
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

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.gates.clear()
        self.racers.clear()
        self.running, self._finishers, self.settings = False, 0, None
        for entity in scene.all_entities():
            if entity.has_component("RaceGate"):
                order = max(0, int(setting(entity, "RaceGate", "order") or 0))
                self.gates.setdefault(order, []).append(entity)
            if entity.has_component("Race") and self.settings is None:
                self.settings = entity
        self.laps = max(1, int(setting(self.settings, "Race", "laps") or 1))
        if self.active:
            self._publish()
            if setting(self.settings, "Race", "start") != "actions":
                self.start()

    def _on_removed(self, entity: EntityData) -> None:
        self.racers.pop(entity.uid, None)
        for order, gates in list(self.gates.items()):
            gates[:] = [g for g in gates if g.uid != entity.uid]
            if not gates:
                del self.gates[order]
