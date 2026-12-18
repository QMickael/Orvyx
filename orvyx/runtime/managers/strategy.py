"""StrategyManager : l'IA qui mène un camp adverse dans un jeu de stratégie.

Un camp est mené par l'IA quand son composant ``Camp`` a une **difficulté**
(``ai`` : ``easy``, ``normal`` ou ``hard`` ; ``none`` : personne ne le mène).
Elle joue avec les mêmes règles que le joueur (voir
:mod:`~orvyx.runtime.managers.economy`) : ses ouvriers, ses bâtiments et ce
qu'ils forment. À chaque réflexion (plus souvent en difficile), elle :

1. envoie ses ouvriers au repos récolter la ressource dont elle manque le
   plus (au gisement le plus proche de ses dépôts) ;
2. forme des ouvriers jusqu'à en avoir ``workers`` ;
3. construit une maison (un bâtiment qui loge) quand la population approche
   du maximum, un bâtiment qui forme des combattants s'il n'en a pas, une
   ferme (un bâtiment qui est aussi un gisement de nourriture) quand il n'y
   a plus rien à cueillir près de chez elle, et un dépôt près des gisements
   trop loin des siens ;
4. forme des combattants sans arrêt dans ces bâtiments ;
5. **défend** : une de ses unités ou un de ses bâtiments touché par un
   adversaire, ou un adversaire qui s'approche de ses bâtiments
   (:data:`BASE_RADIUS`), ses combattants au repos vont l'attaquer ; quand
   ils sont au moins :data:`THREAT` à menacer sa base, elle rappelle aussi
   son armée partie à l'attaque ;
6. **attaque** : passé ``first_attack`` secondes, dès qu'elle a ``army``
   combattants au repos, ils avancent en attaquant vers le bâtiment adverse
   le plus proche (sinon l'unité) ; chaque attaque rend la suivante un peu
   plus grosse. Une **vague** part aussi quand la dernière attaque date de
   ``wave`` secondes, avec ce qu'elle a (la moitié au moins) ; une attaque
   sur deux vise les ouvriers adverses (un raid) ;
7. bâtit jusqu'à ``producers`` bâtiments militaires de sortes différentes,
   et **recherche** les technologies qu'elle peut largement payer.

La difficulté change aussi la vitesse de récolte de ses ouvriers
(:data:`DIFFICULTIES`).

Événements publiés : ``"strategy.attack"`` (camp, unités envoyées, cible),
``"strategy.defend"`` (camp, adversaire).
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import camps
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.economy import RESOURCES, accepts, costs_of
from orvyx.runtime.managers.units import body_box

#: Difficultés : intervalle de réflexion (s), vitesse de récolte, taille des
#: attaques et délai de la première (multiplicateurs).
DIFFICULTIES: dict[str, dict[str, float]] = {
    "easy":   {"think": 2.0, "gather": 0.7, "army": 1.5, "delay": 1.5, "wave": 300.0,
               "producers": 1, "research": 0},
    "normal": {"think": 1.0, "gather": 1.0, "army": 1.0, "delay": 1.0, "wave": 180.0,
               "producers": 2, "research": 1},
    "hard":   {"think": 0.5, "gather": 1.3, "army": 0.8, "delay": 0.7, "wave": 120.0,
               "producers": 3, "research": 1},
}
LEVELS = ("none", *DIFFICULTIES)
#: Part de chaque ressource dans ce que l'IA veut récolter.
WANTED = {"food": 0.4, "wood": 0.35, "gold": 0.15, "stone": 0.1}
#: Quand il reste au plus cette place de population, elle construit une maison.
HOUSING_MARGIN = 3
#: Un gisement à plus de cette distance (pixels) d'un dépôt : elle en construit un.
DROPOFF_DISTANCE = 180.0
#: Combattants en file d'un bâtiment, au plus.
ARMY_QUEUE = 2
#: Chaque attaque rend la suivante plus grosse d'autant.
ARMY_GROWTH = 2
#: Un adversaire à moins de cette distance (pixels) d'un de ses bâtiments
#: menace sa base ; à partir de THREAT adversaires, elle rappelle son armée.
BASE_RADIUS = 160.0
THREAT = 3
#: Elle recherche une technologie quand ses réserves valent ce multiple du prix.
RESEARCH_MARGIN = 2.0
#: Recherche d'une place pour bâtir : pas (pixels), anneaux essayés, écart gardé.
#: Les distances de ce module sont multipliées par l'échelle du monde
#: (:attr:`~orvyx.runtime.managers.world.WorldManager.distance_scale`).
PLACE_STEP = 16.0
PLACE_RINGS = 14
PLACE_MARGIN = 8.0


@dataclass
class Mind:
    """Ce que pense l'IA d'un camp."""

    camp: int
    level: str
    workers: int
    army: int
    first_attack: float
    clock: float = 0.0
    wait: float = 0.0
    attacks: int = 0
    alarm: EntityData | None = None
    last_attack: float = 0.0


def _int(props: dict, key: str, default: int) -> int:
    try:
        return int(props.get(key, default))
    except (TypeError, ValueError):
        return default


class StrategyManager(Manager):
    """IA des camps adverses (``engine.strategy``).

    Attributes:
        minds: camps menés par l'IA, par numéro.
    """

    name = "strategy"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.minds: dict[int, Mind] = {}

    def setup(self) -> None:
        """Suit les scènes et les coups reçus."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("health.hit", self._on_hit)

    def shutdown(self) -> None:
        """Oublie les camps."""
        self.minds.clear()

    def update(self, dt: float) -> None:
        """Chaque camp réfléchit à son rythme."""
        for mind in list(self.minds.values()):
            mind.clock += dt
            mind.wait -= dt
            if mind.wait > 0.0:
                continue
            mind.wait = DIFFICULTIES[mind.level]["think"]
            if self._alive_camp(mind.camp):
                self.think(mind)

    # --- API --------------------------------------------------------------

    def gather_factor(self, camp: int) -> float:
        """Vitesse de récolte des ouvriers du camp (selon la difficulté de son IA)."""
        mind = self.minds.get(camp)
        return DIFFICULTIES[mind.level]["gather"] if mind is not None else 1.0

    def think(self, mind: Mind) -> None:
        """Une réflexion de l'IA du camp (voir le module)."""
        self._watch(mind)
        self._defend(mind)
        self._gather(mind)
        self._train_workers(mind)
        self._build(mind)
        self._train_army(mind)
        self._research(mind)
        self._attack(mind)

    def export_state(self) -> dict | None:
        """Où en est l'IA de chaque camp (voir :mod:`.saves`) ; ``None`` sans IA."""
        if not self.minds:
            return None
        return {"minds": {str(c): {"clock": m.clock, "attacks": m.attacks,
                                   "last_attack": m.last_attack}
                          for c, m in self.minds.items()}}

    def import_state(self, state: dict) -> None:
        """Reprend l'état sauvegardé par :meth:`export_state`."""
        for camp, saved in state.get("minds", {}).items():
            mind = self.minds.get(int(camp))
            if mind is not None and isinstance(saved, dict):
                mind.clock = float(saved.get("clock", 0.0))
                mind.attacks = max(0, int(saved.get("attacks", 0)))
                mind.last_attack = float(saved.get("last_attack", 0.0))

    # --- interne : économie -----------------------------------------------

    def _gather(self, mind: Mind) -> None:
        economy, units = self.engine.economy, self.engine.units
        idle = [e for e in units.camp_units(mind.camp)
                if e.has_component("Worker") and units.unit(e).task is None
                and units.unit(e).order == "idle" and units.unit(e).target is None]
        for worker in idle:
            for resource in self._needs(mind):
                deposit = self._deposit_for(mind, resource, worker)
                if deposit is not None:
                    economy.gather([worker], deposit)
                    break

    def _needs(self, mind: Mind) -> list[str]:
        """Ressources de la plus manquante à la moins manquante (récolteurs comptés)."""
        units = self.engine.units
        busy = dict.fromkeys(RESOURCES, 0)
        for entity in units.camp_units(mind.camp):
            task = units.unit(entity).task
            resource = getattr(task, "resource", "")
            if resource in busy:
                busy[resource] += 1
        total = max(1, sum(busy.values()) + 1)
        stocks = {r: self.engine.economy.stock(mind.camp, r) for r in RESOURCES}
        richest = max(1, max(stocks.values()))
        return sorted(RESOURCES, key=lambda r: busy[r] / total - WANTED[r]
                      + 0.2 * stocks[r] / richest)

    def _deposit_for(self, mind: Mind, resource: str, worker: EntityData) -> EntityData | None:
        economy = self.engine.economy
        dropoff = economy.nearest_dropoff(mind.camp, worker.x, worker.y, resource)
        x, y = (dropoff.x, dropoff.y) if dropoff is not None else (worker.x, worker.y)
        return economy.nearest_deposit(x, y, resource, camp=mind.camp)

    def _producers(self, mind: Mind, *, workers: bool) -> list[tuple[EntityData, str]]:
        """(bâtiment fini, modèle) qui forment des ouvriers (ou des combattants)."""
        economy = self.engine.economy
        found = []
        for building in self._buildings(mind.camp):
            if economy.under_construction(building):
                continue
            for prefab in economy.offers(building):
                template = economy._template(prefab)
                if template is not None and template.has_component("Unit") \
                        and template.has_component("Worker") == workers:
                    found.append((building, prefab))
        return found

    def _train_workers(self, mind: Mind) -> None:
        economy, units = self.engine.economy, self.engine.units
        have = sum(1 for e in units.camp_units(mind.camp) if e.has_component("Worker"))
        queued = sum(1 for b, _ in self._producers(mind, workers=True)
                     for p in economy.queue(b)
                     if economy._template(p) is not None
                     and economy._template(p).has_component("Worker"))
        if have + queued >= mind.workers:
            return
        for building, prefab in self._producers(mind, workers=True):
            if len(economy.queue(building)) < 2:
                economy.train(building, prefab)
                return

    def _train_army(self, mind: Mind) -> None:
        economy = self.engine.economy
        for building, prefab in self._producers(mind, workers=False):
            if len(economy.queue(building)) < ARMY_QUEUE:
                economy.train(building, prefab)

    def _build(self, mind: Mind) -> None:
        economy = self.engine.economy
        if any(economy.under_construction(b) for b in self._buildings(mind.camp)):
            return                                      # un chantier à la fois
        workers = [e for e in self.engine.units.camp_units(mind.camp)
                   if e.has_component("Worker")]
        if not workers:
            return
        options = economy.buildable(workers[0])
        templates = {p: economy._template(p) for p in options}
        templates = {p: t for p, t in templates.items()          # pas de port : l'IA reste à terre
                     if t is None or t.get_component("Building") is None
                     or not t.get_component("Building").props.get("shore")}
        cap = economy.population_cap(mind.camp)
        maximum = economy.max_population.get(mind.camp, cap + 1)
        if economy.population(mind.camp) + HOUSING_MARGIN >= cap and cap < maximum:
            houses = [p for p, t in templates.items() if t is not None
                      and _int(t.get_component("Building").props, "population", 0) > 0]
            if self._try_build(mind, houses, workers, self._home(mind)):
                return
        producers = self._producers(mind, workers=False)
        kinds = {self._trains(b) for b, _ in producers}
        if len(kinds) < DIFFICULTIES[mind.level]["producers"]:
            barracks = [p for p, t in templates.items() if t is not None
                        and self._trains(t) not in kinds and any((economy._template(u) is not None
                                 and economy._template(u).has_component("Unit")
                                 and not economy._template(u).has_component("Worker"))
                                for u in economy.offers(t))]
            if barracks and not producers:              # le premier : le moins cher
                if self._try_build(mind, barracks, workers, self._home(mind)):
                    return
            elif barracks and self._try_build(mind, barracks[:1], workers, self._home(mind)):
                return
        home = self._home(mind)                         # une ferme, s'il n'y a rien à cueillir
        if economy.nearest_deposit(*home, "food", DROPOFF_DISTANCE * self._scale(), mind.camp) is None:
            farms = [p for p, t in templates.items() if t is not None
                     and t.has_component("Deposit")
                     and str(t.get_component("Deposit").props.get("resource")) == "food"]
            if self._try_build(mind, farms, workers, home):
                return
        for resource in RESOURCES:                      # un dépôt près des gisements lointains
            deposit = self._far_deposit(mind, resource)
            if deposit is None:
                continue
            dropoffs = [p for p, t in templates.items() if t is not None and accepts(t, resource)]
            if self._try_build(mind, dropoffs, workers, (deposit.x, deposit.y)):
                return

    def _trains(self, building: EntityData) -> tuple[str, ...]:
        """Les unités que forme un bâtiment (ou son modèle) : sa sorte."""
        economy = self.engine.economy
        return tuple(sorted(p for p in economy.offers(building)
                            if (t := economy._template(p)) is not None and t.has_component("Unit")))

    def _research(self, mind: Mind) -> None:
        """Recherche une technologie qu'elle peut largement payer."""
        if not DIFFICULTIES[mind.level]["research"]:
            return
        economy = self.engine.economy
        for building in self._buildings(mind.camp):
            if economy.under_construction(building) or economy.queue(building):
                continue
            for prefab in economy.offers(building):
                template = economy._template(prefab)
                if template is None or not template.has_component("Technology"):
                    continue
                costs = costs_of(template)
                if all(economy.stock(mind.camp, r) >= n * RESEARCH_MARGIN
                       for r, n in costs.items()) and economy.train(building, prefab):
                    return

    def _far_deposit(self, mind: Mind, resource: str) -> EntityData | None:
        """Gisement que ses ouvriers récoltent, trop loin de ses dépôts."""
        economy, units = self.engine.economy, self.engine.units
        for entity in units.camp_units(mind.camp):
            task = units.unit(entity).task
            target = getattr(task, "target", None)
            if getattr(task, "resource", "") != resource or target is None:
                continue
            dropoff = economy.nearest_dropoff(mind.camp, target.x, target.y, resource)
            if dropoff is None or math.hypot(dropoff.x - target.x,
                                             dropoff.y - target.y) > DROPOFF_DISTANCE * self._scale():
                return target
        return None

    def _try_build(self, mind: Mind, prefabs: list[str], workers: list[EntityData],
                   near: tuple[float, float]) -> bool:
        """Construit le moins cher des bâtiments ``prefabs`` qu'elle peut payer, près
        de ``near``, avec l'ouvrier le plus proche."""
        economy = self.engine.economy
        affordable = [p for p in prefabs if economy.can_afford(mind.camp,
                                                               costs_of(economy._template(p)))]
        if not affordable:
            return False
        prefab = min(affordable, key=lambda p: sum(costs_of(economy._template(p)).values()))
        place = self.find_place(prefab, near)
        if place is None:
            return False
        builder = min(workers, key=lambda w: math.hypot(w.x - place[0], w.y - place[1]))
        return economy.place(mind.camp, prefab, *place, [builder]) is not None

    def find_place(self, prefab: str, near: tuple[float, float]) -> tuple[float, float] | None:
        """Une place libre pour ``prefab`` autour de ``near`` (anneaux de plus en plus
        larges), avec un écart autour pour laisser passer."""
        economy = self.engine.economy
        template = economy._template(prefab)
        if template is None:
            return None
        scale = self._scale()
        step, margin = PLACE_STEP * scale, PLACE_MARGIN * scale
        size = max(step, max(body_box(template).x1 - body_box(template).x0,
                                   body_box(template).y1 - body_box(template).y0))
        for ring in range(1, PLACE_RINGS + 1):
            radius = ring * step + size / 2
            steps = max(8, ring * 8)
            for i in range(steps):
                angle = i / steps * math.tau
                x, y = economy._snap(prefab, near[0] + math.cos(angle) * radius,
                                     near[1] + math.sin(angle) * radius)
                if economy.can_place(prefab, x, y, margin=margin):
                    return x, y
        return None

    def _scale(self) -> float:
        """Échelle des distances (voir :attr:`WorldManager.distance_scale`)."""
        world = getattr(self.engine, "world", None)
        return world.distance_scale if world is not None else 1.0

    # --- interne : combat -------------------------------------------------

    def _army(self, mind: Mind, *, idle: bool) -> list[EntityData]:
        units = self.engine.units
        found = []
        for entity in units.camp_units(mind.camp):
            unit = units.unit(entity)
            if entity.has_component("Worker") or not units._fights(entity):
                continue
            if idle and (unit.order != "idle" or unit.target is not None):
                continue
            found.append(entity)
        return found

    def _watch(self, mind: Mind) -> None:
        """Des adversaires près de ses bâtiments : l'alarme ; nombreux, elle
        rappelle son armée."""
        intruders = self.intruders(mind.camp)
        if not intruders:
            return
        home = self._home(mind)
        nearest = min(intruders, key=lambda e: math.hypot(e.x - home[0], e.y - home[1]))
        if mind.alarm is None:
            mind.alarm = nearest
        if len(intruders) >= THREAT:
            away = [e for e in self._army(mind, idle=False)
                    if e not in self._army(mind, idle=True)]
            if away:
                self.engine.units.order_move(away, (nearest.x, nearest.y), attack=True)

    def intruders(self, camp: int) -> list[EntityData]:
        """Unités adverses près des bâtiments du camp (sa base menacée)."""
        units = self.engine.units
        buildings = self._buildings(camp)
        if not buildings:
            return []
        reach = BASE_RADIUS * self._scale()
        found = []
        for entity in [u.entity for u in units.units.values()]:
            if not camps.foes(camp, entity) or not units._alive(entity) \
                    or not units._fights(entity):
                continue
            if any(math.hypot(entity.x - b.x, entity.y - b.y) <= reach for b in buildings):
                found.append(entity)
        return found

    def _defend(self, mind: Mind) -> None:
        enemy = mind.alarm
        mind.alarm = None
        if enemy is None or not self.engine.units._alive(enemy):
            return
        army = self._army(mind, idle=True)
        if army:
            self.engine.units.order_move(army, (enemy.x, enemy.y), attack=True)
            self.engine.events.emit("strategy.defend", mind.camp, enemy)

    def _attack(self, mind: Mind) -> None:
        delay = mind.first_attack * DIFFICULTIES[mind.level]["delay"]
        if mind.clock < delay:
            return
        size = max(1, round((mind.army + mind.attacks * ARMY_GROWTH)
                            * DIFFICULTIES[mind.level]["army"]))
        army = self._army(mind, idle=True)
        wave = mind.clock - max(mind.last_attack, delay) >= DIFFICULTIES[mind.level]["wave"]
        if len(army) < size and not (wave and len(army) >= max(2, size // 2)):
            return
        target = self._target(mind, army, raid=mind.attacks % 2 == 1)
        if target is None:
            return
        self.engine.units.order_move(army, (target.x, target.y), attack=True)
        mind.attacks += 1
        mind.last_attack = mind.clock
        self.engine.events.emit("strategy.attack", mind.camp, army, target)

    def _target(self, mind: Mind, army: list[EntityData], *,
                raid: bool = False) -> EntityData | None:
        """Le bâtiment adverse le plus proche de l'armée (sinon l'unité) ;
        pour un ``raid``, l'ouvrier adverse le plus proche d'abord."""
        scene = self.engine.scene
        if scene is None or not army:
            return None
        x = sum(e.x for e in army) / len(army)
        y = sum(e.y for e in army) / len(army)
        best, best_key = None, None
        for entity in scene.all_entities():
            if not camps.foes(mind.camp, entity) or not entity.has_component("Health") \
                    or not self.engine.units._alive(entity):
                continue
            rank = 0 if entity.has_component("Building") else 1
            if raid:
                rank = 0 if entity.has_component("Worker") else rank + 1
            key = (rank, math.hypot(entity.x - x, entity.y - y))
            if best_key is None or key < best_key:
                best, best_key = entity, key
        return best

    # --- interne : événements ---------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.minds.clear()
        for entity in scene.all_entities():
            component = entity.get_component("Camp")
            if component is None:
                continue
            props = component.props
            level = str(props.get("ai", "none"))
            camp = max(1, min(camps.MAX_CAMP, _int(props, "camp", 1)))
            if level not in DIFFICULTIES or camp == camps.PLAYER_CAMP:
                continue
            self.minds[camp] = Mind(camp, level, workers=max(0, _int(props, "workers", 12)),
                                    army=max(1, _int(props, "army", 6)),
                                    first_attack=max(0.0, float(props.get("first_attack", 180.0)
                                                                or 0.0)),
                                    wait=0.5)

    def _on_hit(self, entity, _amount=None, source=None) -> None:
        if not isinstance(entity, EntityData) or source is None:
            return
        mind = self.minds.get(camps.camp_of(entity))
        if mind is not None and camps.foes(mind.camp, source):
            mind.alarm = source

    def _buildings(self, camp: int) -> list[EntityData]:
        scene = self.engine.scene
        return [e for e in scene.all_entities() if camps.camp_of(e) == camp
                and e.has_component("Building") and self.engine.units._alive(e)] \
            if scene is not None else []

    def _home(self, mind: Mind) -> tuple[float, float]:
        """Le cœur de son camp : son premier bâtiment (sinon ses unités)."""
        buildings = self._buildings(mind.camp)
        if buildings:
            return buildings[0].x, buildings[0].y
        members = self.engine.units.camp_units(mind.camp)
        if members:
            return members[0].x, members[0].y
        return 0.0, 0.0

    def _alive_camp(self, camp: int) -> bool:
        return not self.engine.units.is_defeated(camp)
