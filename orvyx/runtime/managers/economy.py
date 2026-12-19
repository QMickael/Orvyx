"""EconomyManager : ressources, récolte, bâtiments et production d'un jeu de stratégie.

**Ressources** (:data:`RESOURCES`) : nourriture, bois, or et pierre. Chaque
camp a ses réserves ; celles du joueur (camp 1) sont les variables de partie
:data:`VARS` (``nourriture``, ``bois``, ``or``, ``pierre``), avec
``population`` et ``population_max``, à afficher au HUD. Les réserves de
départ d'un camp et sa population maximale sont dans un composant ``Camp``
(posé sur n'importe quelle entité de la scène).

- **Gisement** (``Deposit``) : un arbre, une mine, un buisson… : sa
  ressource et sa quantité (0 : inépuisable). Vide, il quitte le jeu.
- **Ouvrier** (``Worker``, avec une ``Unit``) : un clic droit sur un
  gisement l'envoie récolter : il en prend ``gather_rate`` par seconde
  jusqu'à en porter ``capacity``, va le déposer au plus proche des bâtiments
  de son camp qui la reçoivent, et revient. Un gisement vidé, il passe au
  plus proche de la même ressource (à :data:`SEARCH_RADIUS` pixels, fois
  l'échelle du monde : voir ``WorldManager.distance_scale``). Il
  construit les bâtiments ``build_1`` à ``build_6`` (modèles d'entités).
- **Bâtiment** (``Building``) : son camp, son prix (``cost_food``…), son
  temps de construction (``time``), la population qu'il loge
  (``population``), les ressources qu'il reçoit (``drop_food``…), et les
  unités qu'il forme (``unit_1`` à ``unit_4``, des modèles d'entités qui
  ont une ``Unit`` avec leur prix, leur temps de formation et leur
  population). Les bâtiments bloquent le passage des unités.

**Construire** : quand des ouvriers du joueur sont choisis, le panneau du bas
propose leurs bâtiments ; un clic en prend un, qui suit la souris (rouge :
pas la place, ou pas de quoi payer) ; un clic gauche le pose et le paie (Maj :
en poser un autre), un clic droit renonce. Le chantier monte à mesure que
des ouvriers y travaillent (un clic droit dessus en envoie d'autres) ; fini,
il publie ``"building.completed"``. Un ouvrier qui finit un bâtiment qui
reçoit des ressources se met à récolter le gisement de ces ressources le
plus proche.

**Former** : un bâtiment fini du joueur choisi montre ses unités et leur
prix au panneau ; un clic en ajoute une à sa file (au plus
:data:`QUEUE_SIZE`, payée tout de suite ; un clic sur la file la retire et la
rembourse). Elle sort quand son temps est écoulé, si la population le
permet, puis va au point de ralliement du bâtiment (clic droit avec le
bâtiment choisi).

Événements publiés : ``"economy.changed"`` (camp), ``"economy.delivered"``
(camp, ressource, quantité), ``"building.placed"`` (chantier),
``"building.completed"`` (bâtiment), ``"unit.trained"`` (unité, bâtiment),
``"economy.refused"`` (camp, raison : ``"resources"``, ``"population"``,
``"place"``, ``"queue"``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.technology import effects_of
from orvyx.runtime import camps
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.health import Box
from orvyx.runtime.managers.units import Unit, body_box, is_naval, nearest_point, size_of

Point = tuple[float, float]

#: Ressources, dans l'ordre d'affichage.
RESOURCES = ("food", "wood", "gold", "stone")
#: Variables de partie des réserves du joueur.
VARS = {"food": "nourriture", "wood": "bois", "gold": "or", "stone": "pierre"}
POPULATION_VAR, POPULATION_MAX_VAR = "population", "population_max"
#: Population maximale d'un camp sans composant ``Camp``.
DEFAULT_MAX_POPULATION = 200
#: Réglages des bâtiments et ouvriers qui donnent ce qu'ils forment ou construisent.
UNIT_KEYS = ("unit_1", "unit_2", "unit_3", "unit_4")
BUILD_KEYS = tuple(f"build_{i}" for i in range(1, 13))
#: Morceaux d'un mur posé en ligne d'un seul geste, au plus (en plus du premier).
LINE_MAX = 40
#: Un ouvrier qui finit un morceau de mur passe au chantier le plus proche à
#: moins de ce nombre de cases de la grille de pose.
NEXT_SITE = 12
#: Statistiques comptées pour chaque camp : unités formées, perdues, tuées ;
#: bâtiments construits, perdus, détruits ; ressources récoltées ;
#: technologies.
STATS = ("trained", "lost", "killed", "built", "buildings_lost", "razed", "gathered",
         "researched")
#: Variables du jeu où le joueur trouve ses statistiques en fin de partie
#: (``stat_trained``…, et ``stat_foe_trained``… pour ses adversaires réunis).
STAT_PREFIX, FOE_STAT_PREFIX = "stat_", "stat_foe_"
#: Entre deux alertes « vous êtes attaqué » (secondes) ; une attaque plus
#: loin que ALERT_DISTANCE (pixels) de la précédente alerte tout de suite.
ALERT_GAP = 12.0
ALERT_DISTANCE = 320.0
#: Haut des notifications d'un jeu de stratégie (sous la barre des ressources).
NOTES_TOP = 46.0
#: Un bâtiment qui brûle (réglage « burns ») : sous cette part de sa vie, il
#: flambe ; sa ruine fume tant de secondes ; on vérifie toutes les… (s).
BURN_AT = 0.5
RUIN_SMOKE = 20.0
FIRE_CHECK = 0.5
#: Hauteur (pixels à l'écran) des flammes au-dessus du pied d'un bâtiment, en
#: part de sa taille.
FIRE_HEIGHT = 0.6
#: Réglages des flammes et de la fumée d'un bâtiment (plus grosses que
#: l'effet de base).
FIRE_LOOK = {"size_start": 6.0, "size_end": 2.0, "life": 0.9}
SMOKE_LOOK = {"size_start": 5.0, "size_end": 16.0, "life": 3.5}
#: Touches des boutons du panneau (bâtir, former, rechercher), dans l'ordre :
#: celles que les déplacements de la vue (ZQSD, WASD) et les actions du
#: moteur laissent libres.
HOTKEYS = ("E", "R", "T", "Y", "U", "F", "G", "B", "N", "M", "K", "O")
#: Unités en file d'un bâtiment, au plus.
QUEUE_SIZE = 5
#: Écart de niveaux de relief (voir :mod:`orvyx.core.relief`) le plus grand
#: sous l'emprise d'un bâtiment : au-delà, la pente est trop forte pour bâtir.
SLOPE_LIMIT = 0.5
#: Un ouvrier travaille à cette distance (pixels) d'un gisement ou d'un bâtiment.
WORK_REACH = 6.0
#: Distance (pixels) où un ouvrier cherche un autre gisement de la même ressource.
SEARCH_RADIUS = 240.0
#: Durée (secondes) d'un geste de travail (clip ``attack``).
WORK_SWING = 0.6
#: Part de la vie d'un chantier tout juste posé.
SITE_HEALTH = 0.1
#: Opacité d'un chantier, et du bâtiment qui suit la souris.
SITE_OPACITY = 0.55
GHOST_OPACITY = 0.6
#: Couleurs du bâtiment qui suit la souris : posable, pas posable.
GHOST_OK = (255, 255, 255)
GHOST_BAD = (255, 90, 90)
#: Grille où se posent les bâtiments (pixels du monde).
PLACE_GRID = 16.0
#: Panneau du bas : hauteur, côté d'un bouton, marges (pixels de l'écran).
PANEL_HEIGHT = 64.0
BUTTON = 44.0
GAP = 6.0
PANEL_COLOR = (20, 24, 30, 200)
BUTTON_COLOR = (60, 66, 78, 255)
BUTTON_HOVER = (95, 105, 125, 255)
BUTTON_OFF = (45, 40, 40, 255)
TEXT_COLOR = (235, 235, 235, 255)
WARN_COLOR = (255, 140, 120, 255)
PROGRESS_COLOR = (120, 220, 120, 255)
#: Lettre de la touche d'un bouton.
HOTKEY_COLOR = (255, 230, 150, 230)
#: Temps d'affichage d'un message du panneau (secondes).
MESSAGE_TIME = 2.0
UI_LAYER = 8


@dataclass
class Task:
    """Travail d'un ouvrier.

    Attributes:
        kind: ``"gather"`` (récolter) ou ``"build"`` (construire).
        target: le gisement ou le chantier.
        resource: ressource récoltée.
        carried: quantité portée (récolte).
        phase: ``"go"`` (vers le gisement), ``"work"``, ``"return"`` (vers le dépôt).
        dropoff: bâtiment où il dépose.
    """

    kind: str
    target: EntityData | None
    resource: str = ""
    carried: float = 0.0
    phase: str = "go"
    dropoff: EntityData | None = None
    _swing: float = 0.0


@dataclass
class Site:
    """Un bâtiment en construction : avancement de 0 à 1."""

    entity: EntityData
    progress: float = 0.0


@dataclass
class Production:
    """File de formation d'un bâtiment."""

    queue: list[str] = field(default_factory=list)
    progress: float = 0.0
    rally: Point | None = None
    waiting: bool = False


def _props(entity: EntityData | None, name: str) -> dict:
    component = entity.get_component(name) if entity is not None else None
    return component.props if component is not None else {}


def in_water(deposit: EntityData) -> bool:
    """Le gisement ``deposit`` est-il dans l'eau (des poissons : les bateaux
    seuls le récoltent) ?"""
    return bool(_props(deposit, "Deposit").get("water", False))


def on_shore(building: EntityData) -> bool:
    """Le bâtiment ``building`` est-il posé sur la rive (un port) ?"""
    return bool(_props(building, "Building").get("shore", False))


def _hotkey_index() -> dict[int, int]:
    from pyglet.window import key
    return {getattr(key, name): i for i, name in enumerate(HOTKEYS)}


_HOTKEY_INDEX = _hotkey_index()


def _int(props: dict, key: str, default: int = 0) -> int:
    try:
        return int(props.get(key, default) or 0)
    except (TypeError, ValueError):
        return default


def costs_of(entity: EntityData | None) -> dict[str, int]:
    """Prix d'un bâtiment, d'une unité ou d'une technologie (``cost_food``…)."""
    for name in ("Building", "Unit", "Technology"):
        props = _props(entity, name)
        if props:
            return {r: max(0, _int(props, f"cost_{r}")) for r in RESOURCES}
    return dict.fromkeys(RESOURCES, 0)


def accepts(building: EntityData, resource: str) -> bool:
    """Le bâtiment reçoit-il ``resource`` (``drop_<ressource>``) ?"""
    return bool(_props(building, "Building").get(f"drop_{resource}", False))


class EconomyManager(Manager):
    """Ressources, récolte, construction et formation (``engine.economy``).

    Attributes:
        stocks: réserves de chaque camp : camp → ressource → quantité.
        sites: chantiers en cours, par uid.
        productions: files de formation des bâtiments, par uid.
        placing: modèle du bâtiment qui suit la souris (``None`` : aucun).
    """

    name = "economy"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.stocks: dict[int, dict[str, int]] = {}
        self.max_population: dict[int, int] = {}
        self.sites: dict[str, Site] = {}
        self.productions: dict[str, Production] = {}
        #: Technologies finies, par camp (modèles).
        self.researched: dict[int, set[str]] = {}
        #: Statistiques de la partie, par camp (voir :data:`STATS`).
        self.stats: dict[int, dict[str, int]] = {}
        #: Dernière alerte du joueur : ``(temps, x, y)``.
        self._last_alert: tuple[float, float, float] | None = None
        #: Flammes des bâtiments endommagés (uid → émetteurs), fumées des
        #: ruines (``[émetteur, temps restant]``).
        self._fires: dict[str, list] = {}
        self._smokes: list[list] = []
        self._fire_wait = 0.0
        #: Temps de jeu de la partie (secondes).
        self.clock = 0.0
        self.placing: str | None = None
        self.active = False
        self._ghost = None
        self._ghost_ok = False
        self._panel: list = []
        self._buttons: list[tuple[Box, dict]] = []
        self._message = ""
        self._message_time = 0.0
        self._barriers: dict[str, list] = {}
        #: Portes : rectangle et camp (bloquent les autres camps seulement).
        self.gates: dict[str, tuple[Box, int]] = {}
        #: Pose en ligne (murs) : premier point, tant que le bouton est tenu.
        self._line_start: Point | None = None
        self._line_ghosts: list = []

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Suit les scènes, les entités, les clics droits des unités."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.added", self._on_added)
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("units.right_click", self._on_right_click)
        events.subscribe("units.selected", lambda *_: self.cancel_placing())
        events.subscribe("unit.trained", lambda unit, _b=None: self._count(unit, "trained"))
        events.subscribe("building.completed", lambda site: self._count(site, "built"))
        events.subscribe("economy.delivered",
                         lambda camp, _r=None, amount=0: self._count_camp(camp, "gathered", amount))
        events.subscribe("economy.researched", lambda camp, _p=None: self._count_camp(camp, "researched"))
        events.subscribe("health.dead", self._on_dead)
        events.subscribe("health.hit", self._on_hit)
        events.subscribe("game.victory", self.publish_stats)
        events.subscribe("game.defeat", self.publish_stats)

    def shutdown(self) -> None:
        """Retire ce qui est dessiné."""
        self._clear()

    def update(self, dt: float) -> None:
        """Forme les unités, suit la souris (bâtiment à poser, panneau)."""
        if not self.active:
            return
        self.clock += dt
        for uid, production in list(self.productions.items()):
            self._produce(uid, production, dt)
        self._update_fires(dt)
        self._message_time = max(0.0, self._message_time - dt)
        self._read_input()
        self._draw()

    # --- réserves ---------------------------------------------------------

    def stock(self, camp: int, resource: str) -> int:
        """Réserve de ``resource`` du camp ``camp``."""
        return self.stocks.get(camp, {}).get(resource, 0)

    def can_afford(self, camp: int, costs: dict[str, int]) -> bool:
        """Le camp a-t-il de quoi payer ``costs`` ?"""
        return all(self.stock(camp, r) >= n for r, n in costs.items())

    def add(self, camp: int, resource: str, amount: int) -> None:
        """Ajoute ``amount`` (négatif : retire) à la réserve, jamais sous 0."""
        if resource not in RESOURCES or not camp:
            return
        stocks = self.stocks.setdefault(camp, dict.fromkeys(RESOURCES, 0))
        stocks[resource] = max(0, stocks[resource] + int(amount))
        self._publish(camp)

    def pay(self, camp: int, costs: dict[str, int]) -> bool:
        """Paie ``costs`` ; ``False`` (rien n'est payé) s'il n'y a pas de quoi."""
        if not self.can_afford(camp, costs):
            return False
        stocks = self.stocks.setdefault(camp, dict.fromkeys(RESOURCES, 0))
        for resource, amount in costs.items():
            stocks[resource] -= amount
        self._publish(camp)
        return True

    def refund(self, camp: int, costs: dict[str, int]) -> None:
        """Rend ``costs`` au camp."""
        stocks = self.stocks.setdefault(camp, dict.fromkeys(RESOURCES, 0))
        for resource, amount in costs.items():
            stocks[resource] += amount
        self._publish(camp)

    def population(self, camp: int) -> int:
        """Population du camp : celle de ses unités, et de celles en formation qui
        vont sortir."""
        units = getattr(self.engine, "units", None)
        total = 0
        for entity in units.camp_units(camp) if units is not None else ():
            total += max(0, _int(_props(entity, "Unit"), "population", 1))
        return total

    def population_cap(self, camp: int) -> int:
        """Population que le camp peut loger : celle de ses bâtiments finis,
        au plus son maximum (composant ``Camp``)."""
        scene = self.engine.scene
        room = 0
        for entity in scene.all_entities() if scene is not None else ():
            if camps.camp_of(entity) == camp and entity.has_component("Building") \
                    and entity.uid not in self.sites and self._alive(entity):
                room += max(0, _int(_props(entity, "Building"), "population"))
        return min(room, self.max_population.get(camp, DEFAULT_MAX_POPULATION))

    # --- récolte ----------------------------------------------------------

    def gather(self, workers: list[EntityData], deposit: EntityData) -> list[EntityData]:
        """Envoie les ouvriers ``workers`` récolter ``deposit`` ; rend ceux qui y vont."""
        resource = str(_props(deposit, "Deposit").get("resource", "wood"))
        sent = []
        for entity in workers:
            unit = self._worker(entity)
            if unit is None or resource not in RESOURCES \
                    or not self.usable(deposit, camps.camp_of(entity)) \
                    or in_water(deposit) != is_naval(entity):   # les bateaux pêchent, seuls
                continue
            self._assign(unit, Task("gather", deposit, resource))
            sent.append(entity)
        return sent

    def build(self, workers: list[EntityData], site: EntityData) -> list[EntityData]:
        """Envoie les ouvriers ``workers`` construire (ou finir) ``site``."""
        if site.uid not in self.sites:
            return []
        sent = []
        for entity in workers:
            unit = self._worker(entity)
            if unit is not None:
                self._assign(unit, Task("build", site))
                sent.append(entity)
        return sent

    def usable(self, deposit: EntityData, camp: int | None = None) -> bool:
        """Le gisement ``deposit`` peut-il être récolté (par le camp ``camp``) ?
        Un gisement qui est aussi un bâtiment (une ferme) ne l'est que fini, et
        par son camp."""
        if not deposit.has_component("Deposit") or not self._alive(deposit):
            return False
        owner = camps.camp_of(deposit)
        if not owner:
            return True
        return deposit.uid not in self.sites and (camp is None or owner == camp)

    def nearest_deposit(self, x: float, y: float, resource: str,
                        reach: float = math.inf, camp: int | None = None,
                        water: bool = False) -> EntityData | None:
        """Le gisement de ``resource`` le plus proche de ``(x, y)``, à ``reach`` au
        plus, que le camp ``camp`` peut récolter (voir :meth:`usable`) : sur la
        terre, ou dans l'eau avec ``water`` (pour un bateau)."""
        scene = self.engine.scene
        best, best_d = None, reach
        for entity in scene.all_entities() if scene is not None else ():
            if not self.usable(entity, camp) or in_water(entity) != water \
                    or str(_props(entity, "Deposit").get("resource")) != resource:
                continue
            nx, ny = nearest_point(body_box(entity), x, y)
            d = math.hypot(nx - x, ny - y)
            if d <= best_d:
                best, best_d = entity, d
        return best

    def deposits_around(self, x: float, y: float, resource: str, reach: float,
                        camp: int | None = None, water: bool = False) -> list[EntityData]:
        """Les gisements de ``resource`` à ``reach`` au plus de ``(x, y)``, du plus
        proche au plus loin (mêmes règles que :meth:`nearest_deposit`)."""
        scene = self.engine.scene
        found = []
        for entity in scene.all_entities() if scene is not None else ():
            if not self.usable(entity, camp) or in_water(entity) != water \
                    or str(_props(entity, "Deposit").get("resource")) != resource:
                continue
            nx, ny = nearest_point(body_box(entity), x, y)
            d = math.hypot(nx - x, ny - y)
            if d <= reach:
                found.append((d, entity))
        return [entity for _, entity in sorted(found, key=lambda f: f[0])]

    def nearest_dropoff(self, camp: int, x: float, y: float,
                        resource: str, shore: bool = False) -> EntityData | None:
        """Le bâtiment fini du camp qui reçoit ``resource`` le plus proche (sur
        la rive seulement avec ``shore`` : pour un bateau)."""
        scene = self.engine.scene
        best, best_d = None, math.inf
        for entity in scene.all_entities() if scene is not None else ():
            if camps.camp_of(entity) != camp or entity.uid in self.sites \
                    or not accepts(entity, resource) or not self._alive(entity) \
                    or (shore and not on_shore(entity)):
                continue
            nx, ny = nearest_point(body_box(entity), x, y)
            d = math.hypot(nx - x, ny - y)
            if d < best_d:
                best, best_d = entity, d
        return best

    def work(self, unit: Unit, dt: float) -> bool:
        """Fait avancer le travail de l'ouvrier ``unit`` (appelé par les unités).

        Returns:
            ``False`` quand il n'a plus rien à faire (il se repose).
        """
        task = unit.task
        if not isinstance(task, Task):
            return False
        if task.kind == "build":
            return self._work_build(unit, task, dt)
        return self._work_gather(unit, task, dt)

    # --- construction ------------------------------------------------------

    def can_place(self, prefab: str, x: float, y: float, *, margin: float = 0.0) -> bool:
        """Le bâtiment ``prefab`` tient-il en ``(x, y)`` (ni mur, ni bâtiment, ni
        gisement, dans la carte ; sur une carte à collines, pas sur une pente
        de plus de :data:`SLOPE_LIMIT` niveau), avec ``margin`` pixels libres autour ?"""
        template = self._template(prefab)
        if template is None:
            return False
        box = footprint = self._box_at(template, x, y)
        if margin > 0.0:
            box = Box(box.x0 - margin, box.y0 - margin, box.x1 + margin, box.y1 + margin)
        world = getattr(self.engine, "world", None)
        bounds = getattr(world, "bounds", None)
        if bounds is not None:
            bx, by, bw, bh = bounds
            if box.x0 < bx or box.y0 < by or box.x1 > bx + bw or box.y1 > by + bh:
                return False
        if world is not None and getattr(world, "relief_top", 0.0) \
                and not self._level_ground(world, footprint):
            return False
        physics = getattr(self.engine, "physics", None)
        cx, cy = box.center
        hw, hh = (box.x1 - box.x0) / 2, (box.y1 - box.y0) / 2
        if physics is not None and on_shore(template):    # (l'emprise même, sans l'écart)
            if not self._on_shore(physics, footprint):
                return False
        elif physics is not None and physics.wall_in_box(cx, cy, hw - 0.5, hh - 0.5):
            return False
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            if (entity.has_component("Building") or entity.has_component("Deposit")) \
                    and self._alive(entity) and body_box(entity).gap(box) <= 0.0 \
                    and _overlap(body_box(entity), box):
                return False
        return True

    @staticmethod
    def _level_ground(world, box: Box) -> bool:
        """Le sol sous ``box`` est-il assez plat pour bâtir (voir :data:`SLOPE_LIMIT`) ?"""
        cx, cy = box.center
        levels = [world.ground_level(px, py) for px, py in (
            (box.x0, box.y0), (box.x1, box.y0), (box.x1, box.y1), (box.x0, box.y1), (cx, cy))]
        return max(levels) - min(levels) <= SLOPE_LIMIT

    @staticmethod
    def _on_shore(physics, box: Box) -> bool:
        """Un port tient-il dans ``box`` : sa moitié arrière sur la terre ferme
        (sans mur), l'avant dans l'eau ? L'avant est le côté où l'eau est."""
        cx, cy = box.center
        hw, hh = (box.x1 - box.x0) / 2, (box.y1 - box.y0) / 2
        for dx, dy in ((0, 1), (1, 0), (0, -1), (-1, 0)):
            front = (cx + dx * hw * 0.75, cy + dy * hh * 0.75)    # le quai, dans l'eau
            back = (cx - dx * hw / 2, cy - dy * hh / 2)          # le bâtiment, à terre
            if not physics.water_in_box(*front, hw * 0.2 if dx else hw * 0.6,
                                        hh * 0.2 if dy else hh * 0.6):
                continue
            bw, bh = (hw / 2, hh) if dx else (hw, hh / 2)
            if not any(physics.in_water(px, py) for px, py in (
                    back, (back[0] - bw + 1, back[1] - bh + 1), (back[0] + bw - 1, back[1] + bh - 1),
                    (back[0] - bw + 1, back[1] + bh - 1), (back[0] + bw - 1, back[1] - bh + 1))) \
                    and not physics.wall_in_box(*back, bw - 0.5, bh - 0.5):
                return True
        return False

    def place(self, camp: int, prefab: str, x: float, y: float,
              workers: list[EntityData] = ()) -> EntityData | None:
        """Pose le chantier du bâtiment ``prefab`` en ``(x, y)``, le paie, et y
        envoie ``workers``.

        Returns:
            Le chantier, ou ``None`` (``"economy.refused"`` : pas la place, ou
            pas de quoi payer).
        """
        template = self._template(prefab)
        if template is None or not self.can_place(prefab, x, y):
            return self._refuse(camp, "place")
        costs = costs_of(template)
        if not self.pay(camp, costs):
            return self._refuse(camp, "resources")
        spawns = getattr(self.engine, "spawns", None)
        site = spawns.spawn(prefab, x, y) if spawns is not None else None
        if site is None:
            self.refund(camp, costs)
            return self._refuse(camp, "place")
        site.get_component("Building").props["camp"] = camp
        self.upgrade(site)
        self._start_site(site)
        self.engine.events.emit("building.placed", site)
        self.build(list(workers), site)
        return site

    def complete(self, site: EntityData) -> None:
        """Finit le chantier ``site`` tout de suite."""
        if self.sites.pop(site.uid, None) is None:
            return
        health = getattr(self.engine, "health", None)
        if health is not None:
            health.heal(site)
        drawable = self._drawable(site)
        if drawable is not None:
            drawable.set_style(opacity=1.0)
        self.productions.setdefault(site.uid, Production())
        self._publish(camps.camp_of(site))
        self.engine.events.emit("building.completed", site)

    def under_construction(self, entity: EntityData) -> bool:
        """``entity`` est-il un chantier ?"""
        return entity.uid in self.sites

    def progress(self, entity: EntityData) -> float:
        """Avancement du chantier (1 : fini, ou pas un chantier)."""
        site = self.sites.get(entity.uid)
        return site.progress if site is not None else 1.0

    def start_placing(self, prefab: str) -> bool:
        """Le bâtiment ``prefab`` suit la souris, à poser (joueur)."""
        if self._template(prefab) is None:
            return False
        self.cancel_placing()
        self.placing = prefab
        return True

    def cancel_placing(self) -> None:
        """Renonce au bâtiment qui suit la souris."""
        self.placing = None
        self._line_start = None
        if self._ghost is not None:
            self._ghost.delete()
            self._ghost = None
        while self._line_ghosts:
            self._line_ghosts.pop().delete()

    # --- sauvegarde --------------------------------------------------------

    def export_state(self) -> dict | None:
        """État à sauvegarder (voir :mod:`.saves`) : réserves, population
        maximale, chantiers, files de formation, gisements entamés, travail
        des ouvriers. ``None`` sans économie."""
        if not self.active:
            return None
        scene = self.engine.scene
        units = getattr(self.engine, "units", None)
        tasks = {}
        for unit in (units.units.values() if units is not None else ()):
            task = unit.task
            if isinstance(task, Task) and task.target is not None:
                tasks[unit.entity.uid] = {
                    "kind": task.kind, "target": task.target.uid, "resource": task.resource,
                    "carried": task.carried, "phase": task.phase,
                    "dropoff": task.dropoff.uid if task.dropoff is not None else None}
        return {
            "stocks": {str(c): dict(stock) for c, stock in self.stocks.items()},
            "max_population": {str(c): n for c, n in self.max_population.items()},
            "researched": {str(c): sorted(done) for c, done in self.researched.items()},
            "stats": {str(c): dict(st) for c, st in self.stats.items()},
            "clock": self.clock,
            "sites": {uid: site.progress for uid, site in self.sites.items()},
            "productions": {uid: {"queue": list(p.queue), "progress": p.progress,
                                  "rally": list(p.rally) if p.rally is not None else None}
                            for uid, p in self.productions.items()},
            "deposits": {e.uid: _int(_props(e, "Deposit"), "amount")
                         for e in (scene.all_entities() if scene is not None else ())
                         if e.has_component("Deposit")},
            "tasks": tasks,
        }

    def import_state(self, state: dict) -> None:
        """Reprend l'état sauvegardé par :meth:`export_state` (la scène et ses
        entités sont en place)."""
        find = self._find
        for camp, stock in state.get("stocks", {}).items():
            self.stocks[int(camp)] = {r: max(0, int(stock.get(r, 0))) for r in RESOURCES}
        for camp, n in state.get("max_population", {}).items():
            self.max_population[int(camp)] = max(0, int(n))
        for camp, done in state.get("researched", {}).items():    # effets déjà dans les entités
            self.researched[int(camp)] = {str(p) for p in done}
        for camp, saved in state.get("stats", {}).items():
            self.stats[int(camp)] = {k: int(saved.get(k, 0)) for k in STATS}
        self.clock = float(state.get("clock", 0.0))
        for uid, amount in state.get("deposits", {}).items():
            deposit = find(uid)
            if deposit is not None:
                _props(deposit, "Deposit")["amount"] = int(amount)
        for uid, progress in state.get("sites", {}).items():
            site = find(uid)
            if site is None:
                continue
            self.sites[uid] = Site(site, float(progress))
            drawable = self._drawable(site)
            if drawable is not None:
                drawable.set_style(opacity=SITE_OPACITY)
        for uid, saved in state.get("productions", {}).items():
            if find(uid) is None or not isinstance(saved, dict):
                continue
            rally = saved.get("rally")
            self.productions[uid] = Production(
                queue=[str(p) for p in saved.get("queue", [])][:QUEUE_SIZE],
                progress=float(saved.get("progress", 0.0)),
                rally=(float(rally[0]), float(rally[1])) if rally else None)
        units = getattr(self.engine, "units", None)
        for uid, saved in state.get("tasks", {}).items():
            worker, target = find(uid), find(str(saved.get("target")))
            unit = units.unit(worker) if units is not None and worker is not None else None
            if unit is None or target is None or saved.get("kind") not in ("gather", "build"):
                continue
            dropoff = find(str(saved.get("dropoff"))) if saved.get("dropoff") else None
            unit.task = Task(str(saved["kind"]), target, str(saved.get("resource", "")),
                             float(saved.get("carried", 0.0)), str(saved.get("phase", "go")),
                             dropoff)
        for camp in set(self.stocks) | {camps.PLAYER_CAMP}:
            self._publish(camp)

    # --- formation ---------------------------------------------------------

    def stat(self, camp: int, name: str) -> int:
        """Statistique ``name`` du camp ``camp`` (voir :data:`STATS`)."""
        return self.stats.get(camp, {}).get(name, 0)

    def publish_stats(self) -> None:
        """Met les statistiques dans les variables du jeu (``stat_trained``,
        ``stat_foe_trained``…, ``stat_time`` : « mm:ss ») : le menu de fin
        de partie les montre."""
        game = self.engine.scripts.game if getattr(self.engine, "scripts", None) else None
        if game is None:
            return
        foes = [c for c in self.stats if c != camps.PLAYER_CAMP]
        for name in STATS:
            game[STAT_PREFIX + name] = self.stat(camps.PLAYER_CAMP, name)
            game[FOE_STAT_PREFIX + name] = sum(self.stat(c, name) for c in foes)
        minutes, seconds = divmod(int(self.clock), 60)
        game[STAT_PREFIX + "time"] = f"{minutes}:{seconds:02d}"

    def _count_camp(self, camp: int, name: str, amount: int = 1) -> None:
        if camp:
            stats = self.stats.setdefault(int(camp), dict.fromkeys(STATS, 0))
            stats[name] = stats.get(name, 0) + int(amount)

    def _count(self, entity: EntityData, name: str) -> None:
        self._count_camp(camps.camp_of(entity), name)

    def _on_hit(self, entity, _amount=None, source=None) -> None:
        """Une unité ou un bâtiment du joueur touché par un adversaire :
        l'alerte (son du Camp, message, signal sur la minicarte), pas trop
        souvent (``"camp.attacked"``)."""
        if not self.active or not isinstance(entity, EntityData) or source is None \
                or camps.camp_of(entity) != camps.PLAYER_CAMP \
                or not camps.camp_of(source) or camps.camp_of(source) == camps.PLAYER_CAMP:
            return
        last = self._last_alert
        if last is not None and self.clock - last[0] < ALERT_GAP \
                and math.hypot(entity.x - last[1], entity.y - last[2]) < ALERT_DISTANCE * self._scale():
            return
        self._last_alert = (self.clock, entity.x, entity.y)
        scene = self.engine.scene
        alert = next((str(_props(e, "Camp").get("alert") or "")
                      for e in (scene.all_entities() if scene is not None else ())
                      if e.has_component("Camp")
                      and _int(_props(e, "Camp"), "camp", 1) == camps.PLAYER_CAMP), "")
        audio = getattr(self.engine, "sound", None)
        if alert and audio is not None:
            audio.play(alert)
        ui = getattr(self.engine, "ui", None)
        if ui is not None and hasattr(ui, "notify"):
            if getattr(ui, "notes_top", 0) is None:          # sous la barre des ressources
                ui.notes_top = NOTES_TOP
            ui.notify(self._text("rts.under_attack"), 3.0)
        minimap = getattr(self.engine, "minimap", None)
        if minimap is not None and getattr(minimap, "active", False):
            minimap.ping(entity.x, entity.y)
        self.engine.events.emit("camp.attacked", camps.PLAYER_CAMP, entity, source)

    def _fx_point(self, entity: EntityData, part: float) -> tuple[float, float]:
        """Point d'émission au-dessus du pied de ``entity`` (``part`` de sa taille)."""
        box = body_box(entity)
        x, y = box.center
        z = (box.x1 - box.x0) * part
        render = getattr(self.engine, "render", None)
        if render is not None and getattr(render, "projection", None) is not None:
            return x - z, y - z                               # isométrique : monter à l'écran
        return x, y - z

    def _update_fires(self, dt: float) -> None:
        """Flammes sur les bâtiments très endommagés, fumée des ruines."""
        particles = getattr(self.engine, "particles", None)
        if particles is None:
            return
        for smoke in self._smokes:
            smoke[1] -= dt
            if smoke[1] <= 0.0:
                particles.stop(smoke[0])
        self._smokes = [s for s in self._smokes if s[1] > 0.0]
        self._fire_wait -= dt
        if self._fire_wait > 0.0:
            return
        self._fire_wait = FIRE_CHECK
        health = getattr(self.engine, "health", None)
        scene = self.engine.scene
        if health is None or scene is None:
            return
        burning = set()
        for entity in scene.all_entities():
            if not _props(entity, "Building").get("burns") or entity.uid in self.sites:
                continue
            life = health.health(entity)
            if life is None or life[0] <= 0 or life[0] / life[1] >= BURN_AT:
                continue
            burning.add(entity.uid)
            if entity.uid not in self._fires:
                x, y = self._fx_point(entity, FIRE_HEIGHT)
                box = body_box(entity)
                size, front = box.x1 - box.x0, (box.x1, box.y1)  # devant le bâtiment
                emitters = [particles.emit("fire", x, y, width=size * 0.55, height=size * 0.25,
                                           rate=90, front=front, settings=FIRE_LOOK),
                            particles.emit("smoke", *self._fx_point(entity, FIRE_HEIGHT * 1.2),
                                           width=size * 0.2, rate=10, front=front,
                                           settings=SMOKE_LOOK)]
                self._fires[entity.uid] = [e for e in emitters if e is not None]
        for uid in [u for u in self._fires if u not in burning]:
            for emitter in self._fires.pop(uid):
                particles.stop(emitter)

    def _on_dead(self, entity: EntityData, source: EntityData | None = None) -> None:
        if _props(entity, "Building").get("burns"):           # la ruine fume
            particles = getattr(self.engine, "particles", None)
            for emitter in self._fires.pop(entity.uid, []):
                if particles is not None:
                    particles.stop(emitter)
            if particles is not None:
                box = body_box(entity)
                size = box.x1 - box.x0
                smoke = particles.emit("smoke", *self._fx_point(entity, 0.15), width=size * 0.5,
                                       height=size * 0.3, rate=8, front=(box.x1, box.y1),
                                       settings=SMOKE_LOOK)
                if smoke is not None:
                    self._smokes.append([smoke, RUIN_SMOKE])
        camp = camps.camp_of(entity)
        if not camp:
            return
        building = entity.has_component("Building")
        if not building and not entity.has_component("Unit"):
            return
        self._count_camp(camp, "buildings_lost" if building else "lost")
        killer = camps.camp_of(source) if source is not None else 0
        if killer and killer != camp:
            self._count_camp(killer, "razed" if building else "killed")

    def offers(self, building: EntityData) -> list[str]:
        """Unités que forme ``building``, et technologies qu'il peut encore
        rechercher (modèles)."""
        props = _props(building, "Building")
        done = self.researched.get(camps.camp_of(building), set())
        return [str(props[k]) for k in UNIT_KEYS if props.get(k) and str(props[k]) not in done]

    def is_technology(self, prefab: str) -> bool:
        """Le modèle ``prefab`` est-il une technologie (pas une unité) ?"""
        template = self._template(prefab)
        return template is not None and template.has_component("Technology")

    def has_researched(self, camp: int, prefab: str) -> bool:
        """Le camp ``camp`` a-t-il fini la technologie ``prefab`` ?"""
        return prefab in self.researched.get(camp, set())

    def _researching(self, camp: int, prefab: str) -> bool:
        return any(prefab in p.queue for uid, p in self.productions.items()
                   if (b := self._find(uid)) is not None and camps.camp_of(b) == camp)

    def research(self, camp: int, prefab: str) -> bool:
        """Finit la technologie ``prefab`` pour ``camp`` tout de suite : ses
        effets changent les entités du camp (``"economy.researched"``).

        Returns:
            ``False`` : pas une technologie, ou déjà faite.
        """
        template = self._template(prefab)
        if template is None or not template.has_component("Technology") \
                or self.has_researched(camp, prefab):
            return False
        self.researched.setdefault(camp, set()).add(prefab)
        scene = self.engine.scene
        for entity in list(scene.all_entities() if scene is not None else ()):
            if camps.camp_of(entity) == camp and (
                    entity.has_component("Unit") or entity.has_component("Building")):
                self._apply(template, entity)
        self._publish(camp)
        self.engine.events.emit("economy.researched", camp, prefab)
        return True

    def upgrade(self, entity: EntityData) -> None:
        """Donne à ``entity`` (qui vient d'entrer en jeu) les effets des
        technologies déjà finies par son camp."""
        for prefab in sorted(self.researched.get(camps.camp_of(entity), ())):
            template = self._template(prefab)
            if template is not None:
                self._apply(template, entity)

    def _apply(self, template: EntityData, entity: EntityData) -> None:
        only = str(_props(template, "Technology").get("only", "") or "").strip()
        if only and not entity.has_component(only):
            return
        for name, key, add in effects_of(template):
            component = entity.get_component(name)
            if component is None:
                continue
            props = component.props
            old = props.get(key, next((f["default"] for f in ComponentData.REGISTRY.get(name, [])
                                       if f["key"] == key), None))
            if isinstance(old, bool) or not isinstance(old, (int, float)):
                continue
            new = old + add
            props[key] = round(new) if isinstance(old, int) else new
            if name == "Health" and key == "maximum":       # la vie suit le maximum
                current = props.get("current", old)
                if isinstance(current, (int, float)):
                    props["current"] = max(1, round(current + add))

    def buildable(self, worker: EntityData) -> list[str]:
        """Bâtiments que construit l'ouvrier ``worker`` (modèles)."""
        props = _props(worker, "Worker")
        return [str(props[k]) for k in BUILD_KEYS if props.get(k)]

    def train(self, building: EntityData, prefab: str) -> bool:
        """Ajoute l'unité ``prefab`` à la file de ``building``, payée tout de suite.

        Returns:
            ``False`` (``"economy.refused"``) : bâtiment en chantier, file
            pleine, unité inconnue, pas de quoi payer.
        """
        camp = camps.camp_of(building)
        production = self.productions.get(building.uid)
        template = self._template(prefab)
        if production is None or template is None or building.uid in self.sites:
            return bool(self._refuse(camp, "place"))
        if len(production.queue) >= QUEUE_SIZE:
            return bool(self._refuse(camp, "queue"))
        if template.has_component("Technology") and (
                self.has_researched(camp, prefab) or self._researching(camp, prefab)):
            return bool(self._refuse(camp, "queue"))
        if not self.pay(camp, costs_of(template)):
            return bool(self._refuse(camp, "resources"))
        production.queue.append(prefab)
        return True

    def cancel(self, building: EntityData, index: int = -1) -> bool:
        """Retire l'unité ``index`` de la file (la dernière par défaut) et la rembourse."""
        production = self.productions.get(building.uid)
        if production is None or not production.queue:
            return False
        try:
            prefab = production.queue.pop(index)
        except IndexError:
            return False
        if index in (0, -len(production.queue) - 1):
            production.progress = 0.0
        self.refund(camps.camp_of(building), costs_of(self._template(prefab)))
        return True

    def queue(self, building: EntityData) -> list[str]:
        """File de formation de ``building``."""
        production = self.productions.get(building.uid)
        return list(production.queue) if production is not None else []

    def set_rally(self, building: EntityData, point: Point | None) -> None:
        """Point de ralliement des unités formées par ``building``."""
        production = self.productions.get(building.uid)
        if production is not None:
            production.rally = point

    # --- interne : travail des ouvriers --------------------------------------

    def _worker(self, entity: EntityData) -> Unit | None:
        units = getattr(self.engine, "units", None)
        unit = units.unit(entity) if units is not None else None
        return unit if unit is not None and entity.has_component("Worker") else None

    def _assign(self, unit: Unit, task: Task) -> None:
        units = self.engine.units
        units.stop([unit.entity])
        old = unit.task
        if isinstance(old, Task) and old.kind == "gather" and task.kind == "gather" \
                and old.resource == task.resource:
            task.carried = old.carried                # il garde ce qu'il porte
        unit.task = task

    def _near(self, unit: Unit, target: EntityData) -> bool:
        return body_box(unit.entity).gap(body_box(target)) <= WORK_REACH

    def _approach(self, unit: Unit, target: EntityData, dt: float) -> bool:
        """Va vers ``target`` ; ``True`` une fois à portée de travail."""
        if self._near(unit, target):
            self.engine.units.halt(unit, dt)
            return True
        entity = unit.entity
        mine = body_box(entity)
        mx, my = mine.center
        nx, ny = nearest_point(body_box(target), mx, my)
        goal = (entity.x + nx - mx, entity.y + ny - my)
        if self.engine.units.walk_to(unit, goal, dt):
            # Arrivé au plus près (le chemin s'arrête à la case libre voisine).
            return body_box(entity).gap(body_box(target)) <= WORK_REACH * 3
        return False

    def _swing(self, unit: Unit, task: Task, dt: float) -> None:
        """Geste de travail : le clip ``attack`` de temps en temps, tourné vers la cible."""
        task._swing -= dt
        if task._swing > 0.0:
            return
        task._swing = WORK_SWING
        actor = self.engine.units._actor(unit.entity)
        if actor is not None and task.target is not None:
            from orvyx.runtime.managers.entities import facing

            dx, dy = task.target.x - unit.entity.x, task.target.y - unit.entity.y
            actor.facing = facing(dx, dy, actor.facing, actor.sides)
            actor.attacking = 0.25
        audio = getattr(self.engine, "sound", None)
        if audio is not None and task.target is not None:   # hache, pioche… ou marteau
            sound = (_props(unit.entity, "Worker").get("build_sound") if task.kind == "build"
                     else _props(task.target, "Deposit").get("sound"))
            if sound:
                audio.play_at(str(sound), unit.entity.x, unit.entity.y)
        effect = _props(unit.entity, "Worker").get("build_effect") if task.kind == "build" else ""
        particles = getattr(self.engine, "particles", None)
        if effect and particles is not None and task.target is not None:   # poussière du chantier
            box = body_box(task.target)
            particles.burst(str(effect), (box.x0 + box.x1) / 2, box.y1, 8,
                            width=(box.x1 - box.x0) * 0.6)

    def _work_gather(self, unit: Unit, task: Task, dt: float) -> bool:
        entity = unit.entity
        camp = camps.camp_of(entity)
        props = _props(entity, "Worker")
        capacity = max(1, _int(props, "capacity", 10))
        naval = is_naval(entity)
        if task.phase in ("go", "work") and (task.target is None or not self._alive(task.target)):
            task.target = self.nearest_deposit(entity.x, entity.y, task.resource, SEARCH_RADIUS * self._scale(),
                                               camp, naval)
            task.phase = "go"
            if task.target is None:
                if task.carried >= 1.0:
                    task.phase = "return"
                else:
                    return False                      # plus rien à récolter près d'ici
        if task.phase == "return":
            if task.dropoff is None or not self._alive(task.dropoff):
                task.dropoff = self.nearest_dropoff(camp, entity.x, entity.y, task.resource, naval)
                if task.dropoff is None:
                    self.engine.units.halt(unit, dt)
                    return True                       # il attend un dépôt, chargé
            if not self._approach(unit, task.dropoff, dt):
                return True
            amount = int(task.carried)
            if amount:
                self.add(camp, task.resource, amount)
                self.engine.events.emit("economy.delivered", camp, task.resource, amount)
            task.carried, task.dropoff = 0.0, None
            task.phase = "go"
            if task.target is None or not self._alive(task.target):
                task.target = self.nearest_deposit(entity.x, entity.y, task.resource,
                                                   SEARCH_RADIUS * self._scale(), camp, naval)
                if task.target is None:
                    return False
            return True
        if task.phase == "go":
            if self._approach(unit, task.target, dt):
                task.phase = "work"
            return True
        # Récolte.
        if not self._near(unit, task.target):
            task.phase = "go"
            return True
        self.engine.units.halt(unit, dt)
        self._swing(unit, task, dt)
        rate = max(0.0, float(props.get("gather_rate", 1.0) or 0.0))
        strategy = getattr(self.engine, "strategy", None)
        if strategy is not None:                       # selon la difficulté de l'IA
            rate *= strategy.gather_factor(camps.camp_of(unit.entity))
        before = int(task.carried)
        task.carried = min(float(capacity), task.carried + rate * dt)
        taken = int(task.carried) - before
        if taken:
            self._take(task.target, taken)
        if task.carried >= capacity:
            task.phase = "return"
        return True

    def _take(self, deposit: EntityData, amount: int) -> None:
        """Retire ``amount`` du gisement ; vide, il quitte le jeu."""
        props = _props(deposit, "Deposit")
        left = _int(props, "amount")
        if left <= 0:                               # inépuisable
            return
        left = max(0, left - amount)
        props["amount"] = left
        if left == 0:
            props["amount"] = -1                    # vidé (0 voudrait dire inépuisable)
            self.engine.remove_entity(deposit)

    def _work_build(self, unit: Unit, task: Task, dt: float) -> bool:
        site = task.target
        if site is None or site.uid not in self.sites or not self._alive(site):
            return self._after_build(unit, site)
        if not self._approach(unit, site, dt):
            return True
        self.engine.units.halt(unit, dt)
        self._swing(unit, task, dt)
        building = _props(site, "Building")
        duration = max(0.1, float(building.get("time", 10.0) or 0.1))
        rate = max(0.0, float(_props(unit.entity, "Worker").get("build_rate", 1.0) or 0.0))
        record = self.sites[site.uid]
        record.progress = min(1.0, record.progress + rate * dt / duration)
        health = getattr(self.engine, "health", None)
        life = health.health(site) if health is not None else None
        if life is not None:
            wanted = max(1, math.ceil(life[1] * max(SITE_HEALTH, record.progress)))
            if wanted > life[0]:
                health.heal(site, wanted - life[0])
        if record.progress >= 1.0:
            self.complete(site)
            return self._after_build(unit, site)
        return True

    def _after_build(self, unit: Unit, site: EntityData | None) -> bool:
        """Bâtiment fini : un dépôt fait récolter son gisement le plus proche ;
        un chantier voisin de son camp (le morceau suivant d'un mur) se
        construit ensuite."""
        following = self._next_site(unit.entity, site)
        if following is not None:
            unit.task = Task("build", following)
            return True
        if site is None or not self._alive(site) or site.uid in self.sites:
            return False
        if self.usable(site, camps.camp_of(unit.entity)):       # une ferme : on la cultive
            unit.task = Task("gather", site, str(_props(site, "Deposit").get("resource")))
            return True
        for resource in RESOURCES:
            if accepts(site, resource):
                deposit = self.nearest_deposit(site.x, site.y, resource, SEARCH_RADIUS * self._scale(),
                                               camps.camp_of(unit.entity))
                if deposit is not None:
                    unit.task = Task("gather", deposit, resource)
                    return True
        return False

    def _next_site(self, worker: EntityData, done: EntityData | None) -> EntityData | None:
        """Chantier de son camp le plus proche de ``worker``, à moins de
        :data:`NEXT_SITE` cases, quand ``done`` était un morceau de mur."""
        if done is None or not _props(done, "Building").get("line"):
            return None
        camp = camps.camp_of(worker)
        reach = NEXT_SITE * PLACE_GRID * self._scale()
        best, best_d = None, reach
        for record in self.sites.values():
            other = record.entity
            if other is done or camps.camp_of(other) != camp or not self._alive(other):
                continue
            d = math.hypot(other.x - worker.x, other.y - worker.y)
            if d <= best_d:
                best, best_d = other, d
        return best

    # --- interne : chantiers et production --------------------------------

    def _start_site(self, site: EntityData) -> None:
        self.sites[site.uid] = Site(site)
        health = getattr(self.engine, "health", None)
        component = site.get_component("Health")
        if component is not None and health is not None:
            life = health.health(site)
            component.props["current"] = max(1, math.ceil(life[1] * SITE_HEALTH))
        drawable = self._drawable(site)
        if drawable is not None:
            drawable.set_style(opacity=SITE_OPACITY)

    def _produce(self, uid: str, production: Production, dt: float) -> None:
        building = self._find(uid)
        if building is None:
            self.productions.pop(uid, None)
            return
        if not production.queue:
            production.progress = 0.0
            return
        prefab = production.queue[0]
        template = self._template(prefab)
        if template is None:
            production.queue.pop(0)
            return
        camp = camps.camp_of(building)
        technology = template.has_component("Technology")
        if production.progress <= 0.0 and not technology:
            need = max(0, _int(_props(template, "Unit"), "population", 1))
            if self.population(camp) + need > self.population_cap(camp):
                if not production.waiting:
                    production.waiting = True
                    self._refuse(camp, "population")
                    if camp == camps.PLAYER_CAMP:
                        self._say("rts.population_full")
                return                                 # en attente d'une maison
            production.waiting = False
        duration = max(0.1, float(_props(template, "Technology" if technology else "Unit")
                                  .get("time", 10.0) or 0.1))
        production.progress += dt / duration
        if production.progress < 1.0:
            return
        production.queue.pop(0)
        production.progress = 0.0
        if technology:
            self.research(camp, prefab)
        else:
            self._release(building, prefab, production)

    def _release(self, building: EntityData, prefab: str, production: Production) -> None:
        """Fait sortir une unité formée devant ``building``."""
        box = body_box(building)
        template = self._template(prefab)
        half = size_of(template) / 2 if template is not None else 8.0
        x, y = (box.x0 + box.x1) / 2, box.y1 + half + 2.0
        physics = getattr(self.engine, "physics", None)
        if template is not None and _props(template, "Unit").get("naval") and physics is not None:
            cx, cy = box.center                            # un bateau : du côté de l'eau
            sides = ((cx, box.y1 + half + 2.0), (box.x1 + half + 2.0, cy),
                     (cx, box.y0 - half - 2.0), (box.x0 - half - 2.0, cy))
            x, y = next((p for p in sides if physics.in_water(*p)), (x, y))
        units = self.engine.units
        grid = units._grid(template) if template is not None else None
        if grid is not None:
            x, y = units._free_point(grid, (x, y))
        unit = self.engine.spawns.spawn(prefab, x, y)
        if unit is None:
            return
        props = _props(unit, "Unit")
        if props:
            props["camp"] = camps.camp_of(building)
        self.upgrade(unit)
        self._publish(camps.camp_of(building))
        self.engine.events.emit("unit.trained", unit, building)
        if production.rally is not None:
            deposit = self._deposit_at(*production.rally, camps.camp_of(building))
            if deposit is not None and unit.has_component("Worker"):
                self.gather([unit], deposit)
            else:
                units.order_move([unit], production.rally)

    # --- interne : souris et panneau --------------------------------------

    def wants_mouse(self, mouse: Point | None) -> bool:
        """La souris sert-elle au panneau ou au bâtiment à poser (les unités
        n'en font rien) ?"""
        if not self.active:
            return False
        if self.placing is not None:
            return True
        if mouse is None or not self._panel_shown():
            return False
        return mouse[1] >= self.engine.view_size[1] - PANEL_HEIGHT

    def _read_input(self) -> None:
        inp = getattr(self.engine, "input", None)
        if inp is None:
            return
        if self.placing is not None:
            self._place_with_mouse(inp)
            return
        if inp.clicked and inp.mouse is not None:
            for box, button in self.layout()[1]:
                if box.x0 <= inp.mouse[0] <= box.x1 and box.y0 <= inp.mouse[1] <= box.y1:
                    self._press(button)
                    return
        if inp.typed and not inp.ctrl and self._panel_shown():
            buttons = [b for _, b in self.layout()[1] if b["kind"] != "queue"]
            for symbol in inp.typed:
                index = _HOTKEY_INDEX.get(symbol)
                if index is not None and index < len(buttons):
                    self._press(buttons[index])
                    return

    def _press(self, button: dict) -> None:
        kind = button.get("kind")
        if kind == "build":
            if self.can_afford(camps.PLAYER_CAMP, costs_of(self._template(button["prefab"]))):
                self.start_placing(button["prefab"])
            else:
                self._say("rts.no_resources")
        elif kind == "train":
            building = button["building"]
            if not self.train(building, button["prefab"]):
                production = self.productions.get(building.uid)
                full = production is not None and len(production.queue) >= QUEUE_SIZE
                self._say("rts.queue_full" if full else "rts.no_resources")
        elif kind == "queue":
            self.cancel(button["building"], button["index"])

    def line_points(self, prefab: str, start: Point, end: Point) -> list[Point]:
        """Places d'un mur posé en ligne de ``start`` à ``end`` (déjà sur la
        grille) : bout à bout, le long de l'axe où l'écart est le plus grand."""
        template = self._template(prefab)
        if template is None:
            return [start]
        box = self._box_at(template, 0.0, 0.0)
        dx, dy = end[0] - start[0], end[1] - start[1]
        horizontal = abs(dx) >= abs(dy)
        step = max(1.0, (box.x1 - box.x0) if horizontal else (box.y1 - box.y0))
        count = int(round(abs(dx if horizontal else dy) / step))
        sign = 1.0 if (dx if horizontal else dy) >= 0 else -1.0
        return [(start[0] + sign * step * i, start[1]) if horizontal
                else (start[0], start[1] + sign * step * i) for i in range(min(count, LINE_MAX) + 1)]

    def _place_line(self, inp, x: float, y: float, template: EntityData) -> None:
        """Pose en ligne (un mur) : enfoncer, tirer, relâcher."""
        if inp.clicked:
            self._line_start = (x, y)
        points = self.line_points(self.placing, self._line_start, (x, y)) \
            if self._line_start is not None else [(x, y)]
        costs = costs_of(template)
        stock = dict(self.stocks.get(camps.PLAYER_CAMP, {}))
        marks = []
        for px, py in points:
            ok = self.can_place(self.placing, px, py) and all(
                stock.get(r, 0) >= n for r, n in costs.items())
            if ok:
                for r, n in costs.items():
                    stock[r] = stock.get(r, 0) - n
            marks.append((px, py, ok))
        self._show_line(template, marks)
        if self._line_start is None or not inp.mouse_released:
            return
        self._line_start = None
        workers = [e for e in self.engine.units.selected_units if e.has_component("Worker")]
        sites = [self.place(camps.PLAYER_CAMP, self.placing, px, py, workers if i == 0 else ())
                 for i, (px, py, ok) in enumerate(m for m in marks if m[2])]
        if not sites:
            self._say("rts.no_room")
        if not inp.shift:
            self.cancel_placing()

    def _show_line(self, template: EntityData, marks: list[tuple[float, float, bool]]) -> None:
        """Les fantômes d'un mur en ligne (le premier est :attr:`_ghost`)."""
        if not marks:
            return
        self._show_ghost(template, *marks[0])
        render = getattr(self.engine, "render", None)
        sprite = _props(template, "Sprite")
        while len(self._line_ghosts) > len(marks) - 1:
            self._line_ghosts.pop().delete()
        if render is None or not sprite.get("asset"):
            return
        for i, (x, y, ok) in enumerate(marks[1:]):
            if i >= len(self._line_ghosts):
                ghost = render.add_image(self, self.engine.resources.resolve(str(sprite["asset"])),
                                         x, y, anchor="center", layer=10_000_000,
                                         opacity=GHOST_OPACITY)
                try:
                    ghost.set_foot(float(sprite.get("foot", 0.0) or 0.0))
                except (TypeError, ValueError):
                    pass
                self._line_ghosts.append(ghost)
            ghost = self._line_ghosts[i]
            ghost.move(x, y)
            ghost.set_style(color=GHOST_OK if ok else GHOST_BAD)

    def _place_with_mouse(self, inp) -> None:
        if inp.right_clicked:
            self.cancel_placing()
            return
        if inp.mouse is None:
            return
        camera = self.engine.camera
        x, y = camera.screen_to_world(inp.mouse[0], self.engine.view_size[1] - inp.mouse[1])
        x, y = self._snap(self.placing, x, y)
        template = self._template(self.placing)
        if _props(template, "Building").get("line"):
            self._place_line(inp, x, y, template)
            return
        ok = self.can_place(self.placing, x, y) and self.can_afford(camps.PLAYER_CAMP,
                                                                     costs_of(template))
        self._show_ghost(template, x, y, ok)
        if not inp.clicked:
            return
        if not ok:
            self._say("rts.no_resources" if self.can_place(self.placing, x, y)
                      else "rts.no_room")
            return
        workers = [e for e in self.engine.units.selected_units if e.has_component("Worker")]
        prefab = self.placing
        self.place(camps.PLAYER_CAMP, prefab, x, y, workers)
        if not inp.shift:
            self.cancel_placing()

    def _snap(self, prefab: str, x: float, y: float) -> Point:
        """Position posée sur la grille : le bord du bâtiment sur une ligne."""
        template = self._template(prefab)
        box = self._box_at(template, 0.0, 0.0) if template is not None else Box(0, 0, 0, 0)
        left = round((x + box.x0) / PLACE_GRID) * PLACE_GRID
        top = round((y + box.y0) / PLACE_GRID) * PLACE_GRID
        return left - box.x0, top - box.y0

    def _show_ghost(self, template: EntityData, x: float, y: float, ok: bool) -> None:
        render = getattr(self.engine, "render", None)
        sprite = _props(template, "Sprite")
        if render is None or not sprite.get("asset"):
            return
        if self._ghost is None:
            resources = self.engine.resources
            self._ghost = render.add_image(self, resources.resolve(str(sprite["asset"])), x, y,
                                           anchor="center", layer=10_000_000,
                                           opacity=GHOST_OPACITY)
            self._ghost_ok = not ok
            try:
                self._ghost.set_foot(float(sprite.get("foot", 0.0) or 0.0))
            except (TypeError, ValueError):
                pass
        self._ghost.move(x, y)
        if ok != self._ghost_ok:
            self._ghost_ok = ok
            self._ghost.set_style(color=GHOST_OK if ok else GHOST_BAD)

    def _panel_shown(self) -> bool:
        units = getattr(self.engine, "units", None)
        return units is not None and any(camps.camp_of(e) == camps.PLAYER_CAMP
                                         for e in units.selection)

    def _say(self, key: str, **values) -> None:
        self._message = self._text(key, **values)
        self._message_time = MESSAGE_TIME

    def _text(self, key: str, **values) -> str:
        language = getattr(self.engine, "language", None)
        if language is not None:
            return language.text(key, **values)
        from orvyx.runtime.texts import builtin_text

        return builtin_text(key, **values)

    def cost_text(self, costs: dict[str, int]) -> str:
        """« 50 bois, 20 or » (sans prix : « gratuit »)."""
        parts = [f"{n} {self._text(f'rts.{r}')}" for r, n in costs.items() if n]
        return ", ".join(parts) if parts else self._text("rts.free")

    def _lines(self) -> tuple[str, list[dict]]:
        """Titre du panneau et ses boutons."""
        units = self.engine.units
        selection = [e for e in units.selection if camps.camp_of(e) == camps.PLAYER_CAMP]
        if not selection:
            return "", []
        first = selection[0]
        title = first.name if len(selection) == 1 else f"{first.name}  ×{len(selection)}"
        buttons: list[dict] = []
        if first.uid in self.sites:
            title += "  —  " + self._text("rts.building",
                                         percent=round(self.progress(first) * 100))
            return title, buttons
        workers = [e for e in selection if e.has_component("Worker")]
        if workers:
            for prefab in self.buildable(workers[0]):
                buttons.append({"kind": "build", "prefab": prefab})
        elif first.has_component("Building"):
            for prefab in self.offers(first):
                buttons.append({"kind": "train", "prefab": prefab, "building": first})
            for index, _prefab in enumerate(self.queue(first)):
                buttons.append({"kind": "queue", "prefab": _prefab, "building": first,
                                "index": index})
        return title, buttons

    def layout(self) -> tuple[str, list[tuple[Box, dict]]]:
        """Titre du panneau et ses boutons, avec leur place à l'écran (vide :
        pas de panneau)."""
        if not self._panel_shown():
            return "", []
        top = self.engine.view_size[1] - PANEL_HEIGHT
        title, buttons = self._lines()
        placed = []
        x = GAP * 2
        for i, button in enumerate(buttons):
            placed.append((Box(x, top + 18, x + BUTTON - 8, top + 18 + BUTTON - 8), button))
            x += BUTTON - 8 + GAP
            if button["kind"] != "queue" and i + 1 < len(buttons) \
                    and buttons[i + 1]["kind"] == "queue":
                x += GAP * 3                            # la file, un peu à part
        return title, placed

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        for widget in self._panel:
            widget.delete()
        self._panel = []
        title, self._buttons = self.layout()
        if render is None or not render.active or not self._panel_shown():
            return
        width, height = self.engine.view_size
        top = height - PANEL_HEIGHT
        add = self._panel.append
        add(render.add_rect(self, 0, top, width, PANEL_HEIGHT, PANEL_COLOR, layer=UI_LAYER))
        add(render.add_text(self, title, GAP * 2, top + GAP, font_size=10, color=TEXT_COLOR,
                            layer=UI_LAYER + 2))
        inp = self.engine.input
        hover_text = ""
        for box, button in self._buttons:
            hovered = inp.mouse is not None and box.x0 <= inp.mouse[0] <= box.x1 \
                and box.y0 <= inp.mouse[1] <= box.y1
            template = self._template(button["prefab"])
            costs = costs_of(template)
            affordable = self.can_afford(camps.PLAYER_CAMP, costs) or button["kind"] == "queue"
            color = BUTTON_HOVER if hovered else BUTTON_COLOR if affordable else BUTTON_OFF
            add(render.add_rect(self, box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0, color,
                                layer=UI_LAYER + 1))
            asset = _props(template, "Sprite").get("asset")
            if asset:
                add(render.add_ui_image(self, self.engine.resources.resolve(str(asset)),
                                        box.x0 + 4, box.y0 + 4, box.x1 - box.x0 - 8,
                                        box.y1 - box.y0 - 8, layer=UI_LAYER + 2))
            if button["kind"] == "queue" and button["index"] == 0:
                production = self.productions.get(button["building"].uid)
                done = production.progress if production is not None else 0.0
                add(render.add_rect(self, box.x0, box.y1 - 3, (box.x1 - box.x0) * done, 3,
                                    PROGRESS_COLOR, layer=UI_LAYER + 3))
            if button["kind"] != "queue":                 # sa touche, dans le coin
                index = sum(1 for _, b in self._buttons[:self._buttons.index((box, button))]
                            if b["kind"] != "queue")
                if index < len(HOTKEYS):
                    add(render.add_text(self, HOTKEYS[index], box.x1 - 3, box.y0 + 2, font_size=7,
                                        color=HOTKEY_COLOR, anchor_x="right",
                                        layer=UI_LAYER + 3))
            if hovered and template is not None:
                hover_text = (self._text("rts.cancel", name=template.name)
                              if button["kind"] == "queue"
                              else f"{template.name}  —  {self.cost_text(costs)}")
        text, color = hover_text, TEXT_COLOR
        if self._message_time > 0.0:
            text, color = self._message, WARN_COLOR
        if text:
            add(render.add_text(self, text, width - GAP * 2, top + GAP, font_size=10,
                                color=color, anchor_x="right", layer=UI_LAYER + 2))

    def _scale(self) -> float:
        """Échelle des distances (voir :attr:`WorldManager.distance_scale`)."""
        world = getattr(self.engine, "world", None)
        return world.distance_scale if world is not None else 1.0

    # --- interne : clics droits des unités -------------------------------------

    def _deposit_at(self, x: float, y: float, camp: int | None = None) -> EntityData | None:
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            if self.usable(entity, camp):
                box = body_box(entity)
                if box.x0 <= x <= box.x1 and box.y0 <= y <= box.y1:
                    return entity
        return None

    def _on_right_click(self, units: list[EntityData], point: Point, handled: list) -> None:
        if not self.active:
            return
        unit_manager = self.engine.units
        workers = [e for e in units if e.has_component("Worker")]
        others = [e for e in units if not e.has_component("Worker")]
        mouse = getattr(unit_manager, "click_mouse", None)
        if mouse is not None:                         # la silhouette cliquée (isométrique)
            deposit = unit_manager.pick(mouse, lambda e: self.usable(e, camps.PLAYER_CAMP))
            site = unit_manager.entity_under_mouse(mouse, camp=camps.PLAYER_CAMP)
        else:
            deposit = self._deposit_at(*point, camps.PLAYER_CAMP)
            site = unit_manager.entity_at(*point, camp=camps.PLAYER_CAMP)
        if workers and deposit is not None:
            self.gather(workers, deposit)
        elif workers and site is not None and site.uid in self.sites:
            self.build(workers, site)
        elif workers and site is not None and any(
                isinstance(t, Task) and t.carried >= 1.0 and accepts(site, t.resource)
                for t in (unit_manager.unit(w).task for w in workers)):
            for w in workers:                         # déposer ce qu'ils portent
                task = unit_manager.unit(w).task
                if isinstance(task, Task) and accepts(site, task.resource):
                    task.phase, task.dropoff = "return", site
        elif not units:
            buildings = [e for e in unit_manager.selection if e.uid in self.productions]
            for building in buildings:
                self.set_rally(building, point)
            if buildings:
                unit_manager._mark(point)
                handled.append(True)
            return
        else:
            return
        if others:
            unit_manager.order_move(others, point)
        unit_manager._mark(point)
        handled.append(True)

    # --- interne : entités ------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._clear()
        entities = scene.all_entities()
        self.active = any(e.has_component(n) for e in entities
                          for n in ("Camp", "Building", "Worker", "Deposit"))
        for entity in entities:
            props = _props(entity, "Camp")
            if props:
                camp = max(1, min(camps.MAX_CAMP, _int(props, "camp", 1)))
                self.stocks[camp] = {r: max(0, _int(props, r)) for r in RESOURCES}
                self.max_population[camp] = max(0, _int(props, "max_population",
                                                        DEFAULT_MAX_POPULATION))
        for entity in entities:
            self._on_added(entity)
        if self.active:
            for camp in set(self.stocks) | {camps.PLAYER_CAMP}:
                self._publish(camp)

    def _on_added(self, entity: EntityData) -> None:
        if entity.has_component("Building"):
            if not self.active:
                self.active = True
                self._publish(camps.PLAYER_CAMP)
            self.productions.setdefault(entity.uid, Production())
            self._block(entity)

    def _on_removed(self, entity: EntityData) -> None:
        self.sites.pop(entity.uid, None)
        self.productions.pop(entity.uid, None)
        shapes = self._barriers.pop(entity.uid, None)
        physics = getattr(self.engine, "physics", None)
        if shapes and physics is not None:
            physics.remove_barrier(shapes)
            self._forget_grids()
        if self.gates.pop(entity.uid, None) is not None:
            self._forget_grids()
        if entity.has_component("Unit") or entity.has_component("Building"):
            self._publish(camps.camp_of(entity))

    def _block(self, building: EntityData) -> None:
        """Le bâtiment bloque le passage des unités (un mur pour la recherche de
        chemin) ; une porte, celui des autres camps seulement (voir
        :meth:`blockers_for`)."""
        if _props(building, "Building").get("gate"):
            self.gates[building.uid] = (body_box(building), camps.camp_of(building))
            self._forget_grids()
            return
        physics = getattr(self.engine, "physics", None)
        if physics is None or building.uid in self._barriers:
            return
        box = body_box(building)
        self._barriers[building.uid] = physics.add_barrier(
            box.x0, box.y0, box.x1 - box.x0, box.y1 - box.y0, name=building.name)
        self._forget_grids()

    def blockers_for(self, camp: int) -> tuple[Box, ...]:
        """Rectangles que les unités du camp ``camp`` ne traversent pas en plus
        des murs : les portes des autres camps."""
        return tuple(sorted((box for box, owner in self.gates.values() if owner != camp),
                            key=lambda b: (b.x0, b.y0)))

    def building_in(self, box: Box, camp: int) -> EntityData | None:
        """Bâtiment (vivant) qui arrête une unité du camp ``camp`` dans ``box`` :
        tout bâtiment, sauf les portes de son camp."""
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            props = _props(entity, "Building")
            if not entity.has_component("Building") or not self._alive(entity):
                continue
            if props.get("gate") and camps.camp_of(entity) == camp:
                continue
            if _overlap(body_box(entity), box):
                return entity
        return None

    def _forget_grids(self) -> None:
        ai = getattr(self.engine, "ai", None)
        if ai is not None:
            ai.forget_grids()

    def _publish(self, camp: int) -> None:
        if camp != camps.PLAYER_CAMP or not self.active:
            self.engine.events.emit("economy.changed", camp)
            return
        game = self.engine.scripts.game if getattr(self.engine, "scripts", None) else None
        if game is not None:
            for resource, var in VARS.items():
                game[var] = self.stock(camp, resource)
            game[POPULATION_VAR] = self.population(camp)
            game[POPULATION_MAX_VAR] = self.population_cap(camp)
        self.engine.events.emit("economy.changed", camp)

    def _refuse(self, camp: int, reason: str) -> None:
        self.engine.events.emit("economy.refused", camp, reason)
        return None

    def _clear(self) -> None:
        self.cancel_placing()
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._panel, self._buttons, self._ghost = [], [], None
        self.stocks.clear()
        self.max_population.clear()
        self.sites.clear()
        self.productions.clear()
        self.researched.clear()
        self.stats.clear()
        self.clock = 0.0
        self._last_alert = None
        self._fires.clear()
        self._smokes.clear()
        self._barriers.clear()
        self.active = False

    def _template(self, prefab: str | None) -> EntityData | None:
        spawns = getattr(self.engine, "spawns", None)
        return spawns.template(prefab) if spawns is not None and prefab else None

    @staticmethod
    def _box_at(template: EntityData, x: float, y: float) -> Box:
        box = body_box(template)
        return Box(box.x0 - template.x + x, box.y0 - template.y + y,
                   box.x1 - template.x + x, box.y1 - template.y + y)

    def _drawable(self, entity: EntityData):
        for name in ("objects", "entities"):
            manager = getattr(self.engine, name, None)
            found = manager.find(entity.uid) if manager is not None else None
            if found is not None and found.drawable is not None:
                return found.drawable
        return None

    def _alive(self, entity: EntityData) -> bool:
        return self.engine.units._alive(entity)

    def _find(self, uid: str) -> EntityData | None:
        return self.engine.units._find(uid)


def _overlap(a: Box, b: Box) -> bool:
    """Les deux rectangles se recouvrent-ils (plus qu'un bord commun) ?"""
    return a.x0 < b.x1 and b.x0 < a.x1 and a.y0 < b.y1 and b.y0 < a.y1
