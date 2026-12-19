"""UnitManager : les unités d'un jeu de stratégie en temps réel.

Une **unité** est une entité avec un composant ``Unit`` (« Unité ») : son
camp (voir :mod:`orvyx.runtime.camps` ; 1 : le joueur), sa vitesse
(``speed``), sa vue (``sight`` : elle attaque d'elle-même un adversaire qui
y entre) et sa taille pour la sélection (``size``, sans collider).

**Sélection** (camp du joueur) : un clic gauche sur une unité la choisit ; un
rectangle tiré à la souris choisit toutes celles qu'il couvre ; Maj ajoute
à la sélection (ou retire l'unité cliquée) ; un clic sur le sol vide la
sélection. Une ellipse de la couleur du camp marque chaque unité choisie, et
une barre de vie apparaît au-dessus des unités choisies ou blessées.
**Groupes** : Ctrl + un chiffre (1 à 9) retient la sélection, le chiffre
la rappelle ; deux fois de suite, la vue va dessus.

**Ordres** (clic droit, pour la sélection) :

- sur le sol : **aller** là ; les unités se rangent en carré autour du point,
  en contournant les murs (recherche de chemin, cases de :data:`UNIT_GRID`
  pixels) ; elles n'attaquent pas en chemin, puis gardent leur nouveau poste ;
- sur un adversaire (unité ou bâtiment d'un autre camp, qui a une
  ``Health``) : l'**attaquer** jusqu'à ce qu'il tombe ;
- :meth:`UnitManager.order_move` avec ``attack=True`` (l'IA adverse, l'action
  ``send_units``) : avancer en attaquant ce qu'on croise.

**Combat** : une unité avec un ``Attack`` (cible « les autres camps ») va au
contact et frappe ; avec un ``Shooter``, elle s'arrête à sa portée
(``range``) et tire sur sa cible à chaque fin de recharge (``cooldown``).
Une unité au repos attaque l'adversaire le plus proche qui entre dans sa vue,
le poursuit jusqu'à :data:`CHASE_LIMIT` fois sa vue de son poste, puis y
revient. Les unités se poussent pour ne pas s'empiler.

**Fin de partie** : quand un camp présent au début n'a plus ni unité ni
bâtiment vivant, il est vaincu (``"camp.defeated"``). Le camp du joueur
vaincu : menu ``defeat`` ; tous ses adversaires vaincus : menu ``victory``
(s'il existe), un instant après (:data:`END_DELAY`).

Événements publiés : ``"units.selected"`` (liste des entités choisies),
``"units.ordered"`` (ordre, entités), ``"camp.defeated"`` (camp),
``"game.victory"``, ``"game.defeat"``.
"""

from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from pyglet.window import key

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import camps, pathfinding
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.effects import speed_factor
from orvyx.runtime.managers.entities import facing
from orvyx.runtime.managers.health import Box, attack_box, collider_box
from orvyx.runtime.sprites import SPRITE_LAYER_BASE, image_height, sprite_foot, transform
from orvyx.runtime.tree import translate

Point = tuple[float, float]

#: Ordres d'une unité.
ORDERS = ("idle", "move", "attack", "attack_move")
#: Rayons (cases de la grille des chemins) où chercher une place libre pour un
#: ordre donné sur un mur, du plus près au plus loin.
FREE_RADII = (3, 8, 16, 32)
#: Côté d'une case de la recherche de chemin des unités (pixels).
UNIT_GRID = 16.0
#: Recherches de chemin au plus par image (les autres attendent, en allant tout droit).
PATHS_PER_FRAME = 4
#: Une unité au repos cherche un adversaire à cet intervalle (secondes).
SCAN_INTERVAL = 0.25
#: Poursuite d'une unité au repos : abandonnée à cette part de sa vue de son poste.
CHASE_LIMIT = 1.5
#: À cette distance (pixels) de son but, une unité y est.
ARRIVE = 3.0
#: Sans approcher de son but pendant ce temps (secondes), elle renonce (ou cherche
#: un autre chemin quand elle poursuit une cible).
GIVE_UP = 1.0
#: Un rectangle de sélection commence au-delà de ces pixels de l'écran.
DRAG_MIN = 4.0
#: Deux rappels d'un groupe en moins de ce temps (secondes) : la vue va dessus.
DOUBLE_TAP = 0.4
#: Taille d'une unité sans collider ni réglage ``size`` (pixels).
DEFAULT_SIZE = 16.0
#: Écart laissé entre deux unités rangées (pixels).
SPACING = 4.0
#: Force avec laquelle des unités qui se chevauchent s'écartent (part par seconde).
PUSH = 6.0
#: Temps entre la chute d'un camp et le menu de fin (secondes).
END_DELAY = 1.5
#: Couleurs : rectangle de sélection, barres de vie, marque d'un ordre.
FRAME_COLOR = (120, 255, 120, 255)
FRAME_FILL = (120, 255, 120, 40)
BAR_BACK = (20, 20, 20, 200)
BAR_GOOD, BAR_MID, BAR_LOW = (90, 220, 90, 255), (240, 200, 60, 255), (230, 70, 60, 255)
ORDER_MARK = (255, 255, 255, 150)
#: Marque d'un ordre d'avancer en attaquant (Ctrl + clic droit).
ATTACK_MARK = (255, 90, 70, 170)
#: Barre de formation (au-dessus d'un bâtiment qui forme ou recherche).
BAR_WORK = (90, 170, 255, 255)
ORDER_MARK_TIME = 0.5
#: Touches des groupes (1 à 9, rangée du haut).
GROUP_KEYS = {getattr(key, f"_{n}"): n for n in range(1, 10)}
#: Calque de l'interface des unités (barres, rectangle).
UI_LAYER = 5


@dataclass
class Unit:
    """Ce que fait une unité.

    Attributes:
        entity: l'unité.
        order: :data:`ORDERS`.
        goal: point visé (aller, avancer en attaquant).
        target: adversaire attaqué (``None`` : aucun).
        auto: la cible a été choisie par l'unité elle-même (au repos, en avançant).
        post: son poste : là où elle se tient au repos.
        route: chemin vers ``route_goal`` (points du monde), vide : tout droit.
        waiting: elle attend son tour de recherche de chemin.
        blocked: aucun chemin n'y mène : elle va tout droit, et s'arrête contre
            un bâtiment (l'attaque s'il est adverse et qu'elle se bat).
        reload: temps avant de pouvoir tirer à nouveau (``Shooter``).
        scan: temps avant de chercher un adversaire.
        task: travail en cours (ouvrier : voir :mod:`.economy`), ``None`` sans.
        patient: allié soigné (``Healer``), ``None`` : aucun.
    """

    entity: EntityData
    order: str = "idle"
    goal: Point | None = None
    target: EntityData | None = None
    auto: bool = False
    post: Point = (0.0, 0.0)
    route: list[Point] = field(default_factory=list)
    route_goal: Point | None = None
    waiting: bool = False
    blocked: bool = False
    reload: float = 0.0
    scan: float = 0.0
    task: object | None = None
    patient: EntityData | None = None
    _best: float = math.inf
    _stalled: float = 0.0


def unit_props(entity: EntityData) -> dict:
    """Réglages du composant ``Unit`` de ``entity`` (vide sans)."""
    component = entity.get_component("Unit")
    return component.props if component is not None else {}


def _number(props: dict, name: str, default: float) -> float:
    try:
        return float(props.get(name, default))
    except (TypeError, ValueError):
        return default


def is_naval(entity: EntityData) -> bool:
    """L'unité ``entity`` navigue-t-elle (un bateau : sur l'eau seulement) ?"""
    return bool(unit_props(entity).get("naval", False))


def size_of(entity: EntityData) -> float:
    """Taille d'une unité ou d'un bâtiment (côté, en pixels) : son collider,
    sinon son réglage ``size``."""
    box = collider_box(entity)
    if box.x1 > box.x0:
        return max(box.x1 - box.x0, box.y1 - box.y0)
    for name in camps.CAMP_COMPONENTS:
        component = entity.get_component(name)
        if component is not None:
            return max(1.0, _number(component.props, "size", DEFAULT_SIZE))
    return DEFAULT_SIZE


def body_box(entity: EntityData) -> Box:
    """Rectangle d'une unité ou d'un bâtiment : son collider, sinon un carré de
    :func:`size_of` centré sur elle."""
    box = collider_box(entity)
    if box.x1 > box.x0:
        return box
    half = size_of(entity) / 2
    return Box(entity.x - half, entity.y - half, entity.x + half, entity.y + half)


def nearest_point(box: Box, x: float, y: float) -> Point:
    """Point de ``box`` le plus proche de ``(x, y)``."""
    return min(max(x, box.x0), box.x1), min(max(y, box.y0), box.y1)


def formation(point: Point, count: int, spacing: float,
              heading: Point | None = None) -> list[Point]:
    """``count`` places en carré centré sur ``point``, espacées de ``spacing``.

    Avec ``heading`` (la direction de la marche), les rangs font face à cette
    direction : la première place est au premier rang, au milieu ; les
    suivantes remplissent ce rang, puis ceux de derrière.
    """
    if count <= 0:
        return []
    columns = math.ceil(math.sqrt(count))
    rows = math.ceil(count / columns)
    hx, hy = heading if heading is not None and math.hypot(*heading) > 1e-6 else (0.0, -1.0)
    length = math.hypot(hx, hy)
    hx, hy = hx / length, hy / length                       # devant
    sx, sy = -hy, hx                                         # sur le côté
    places = []
    for i in range(count):
        row, column = divmod(i, columns)
        in_row = min(columns, count - row * columns)       # dernier rang : centré
        side = column - (in_row - 1) / 2
        back = row - (rows - 1) / 2
        if heading is None:
            places.append((point[0] + side * spacing, point[1] + back * spacing))
        else:
            places.append((point[0] + (side * sx - back * hx) * spacing,
                           point[1] + (side * sy - back * hy) * spacing))
    return places


def rank_of(entity: EntityData) -> int:
    """Rang d'une unité dans une formation : 0 au contact (attaque de près),
    1 les tireurs, 2 les autres (soigneurs, ouvriers, engins)."""
    if entity.has_component("Attack"):
        return 0
    if entity.has_component("Shooter") and not entity.has_component("Worker"):
        return 1
    return 2


class UnitManager(Manager):
    """Unités d'un jeu de stratégie (``engine.units``).

    Attributes:
        units: unités de la scène, par uid.
        selection: entités choisies par le joueur (unités, bâtiments), dans l'ordre.
        groups: groupes retenus (Ctrl + chiffre) : chiffre → uids.
    """

    name = "units"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.units: dict[str, Unit] = {}
        self.selection: list[EntityData] = []
        #: Souris du clic droit en cours de traitement (``units.right_click`` : la
        #: silhouette cliquée), ``None`` hors de ce moment.
        self.click_mouse: Point | None = None
        self.groups: dict[int, list[str]] = {}
        self._queue: deque[str] = deque()
        self._press: Point | None = None
        self._dragging = False
        self._frame: list = []
        self._rings: dict[str, object] = {}
        self._bars: dict[str, tuple] = {}
        self._work_bars: dict[str, tuple] = {}
        self._marks: list[list] = []
        self._last_group: tuple[int, float] = (0, -1.0)
        self._clock = 0.0
        self._start_camps: set[int] = set()
        self._defeated: set[int] = set()
        self._dirty = False
        self._ending: tuple[str, float] | None = None
        self._ended = False

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Suit les scènes, les entités qui entrent, sortent ou tombent."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.added", self._add)
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("health.dead", lambda entity, *_: self._on_dead(entity))

    def shutdown(self) -> None:
        """Oublie les unités et retire ce qui est dessiné."""
        self._clear()

    def update(self, dt: float) -> None:
        """Lit la souris (sélection, ordres), fait agir les unités, les écarte,
        dessine sélection et barres, juge la fin de partie."""
        self._clock += dt
        economy = getattr(self.engine, "economy", None)
        has_buildings = economy is not None and economy.active
        if self.units or self.selection or has_buildings:
            if has_buildings or self._has_player_camp():
                self._read_input()
            self._find_paths()
            for unit in list(self.units.values()):
                self._think(unit, dt)
            self._separate(dt)
        self._draw(dt)
        self._judge(dt)

    # --- sauvegarde --------------------------------------------------------

    def export_state(self) -> dict | None:
        """Ordres des unités, à sauvegarder (voir :mod:`.saves`) ; ``None`` sans unité.
        Le travail des ouvriers est sauvegardé par l'économie."""
        if not self.units:
            return None
        orders = {}
        for uid, unit in self.units.items():
            orders[uid] = {"order": unit.order,
                           "goal": list(unit.goal) if unit.goal is not None else None,
                           "target": unit.target.uid if unit.target is not None else None,
                           "auto": unit.auto, "post": list(unit.post)}
        return {"orders": orders}

    def import_state(self, state: dict) -> None:
        """Reprend les ordres sauvegardés par :meth:`export_state`."""
        for uid, saved in state.get("orders", {}).items():
            unit = self.units.get(uid)
            order = saved.get("order") if isinstance(saved, dict) else None
            if unit is None or order not in ORDERS:
                continue
            goal, target = saved.get("goal"), saved.get("target")
            self._command(unit, order, goal=(float(goal[0]), float(goal[1])) if goal else None,
                          target=self._find(str(target)) if target else None)
            unit.auto = bool(saved.get("auto", False))
            post = saved.get("post")
            if post:
                unit.post = (float(post[0]), float(post[1]))

    # --- sélection --------------------------------------------------------

    def select(self, entities: list[EntityData], add: bool = False) -> None:
        """Choisit ``entities`` (celles du camp du joueur), en plus de la
        sélection si ``add``."""
        chosen = list(self.selection) if add else []
        for entity in entities:
            if camps.camp_of(entity) == camps.PLAYER_CAMP and self._alive(entity) \
                    and all(e is not entity for e in chosen):
                chosen.append(entity)
        self._set_selection(chosen)

    def deselect(self, entity: EntityData) -> None:
        """Retire ``entity`` de la sélection."""
        self._set_selection([e for e in self.selection if e is not entity])

    def clear_selection(self) -> None:
        """Ne choisit plus rien."""
        self._set_selection([])

    @property
    def selected_units(self) -> list[EntityData]:
        """Les unités de la sélection (sans les bâtiments)."""
        return [e for e in self.selection if e.uid in self.units]

    def entity_at(self, x: float, y: float, *, camp: int | None = None,
                  foe_of: int | None = None) -> EntityData | None:
        """Unité ou bâtiment sous le point ``(x, y)`` du monde (le plus proche de
        son centre) : du camp ``camp``, ou d'un autre camp que ``foe_of``."""
        best, best_d = None, math.inf
        scene = self.engine.scene
        for entity in scene.all_entities() if scene is not None else ():
            other = camps.camp_of(entity)
            if not other or (camp is not None and other != camp) \
                    or (foe_of is not None and other == foe_of) or not self._alive(entity):
                continue
            box = body_box(entity)
            if box.x0 <= x <= box.x1 and box.y0 <= y <= box.y1:
                cx, cy = box.center
                d = math.hypot(cx - x, cy - y)
                if d < best_d:
                    best, best_d = entity, d
        return best

    def drawn_box(self, entity: EntityData) -> tuple[float, float, float, float] | None:
        """Rectangle à l'écran (pixels de l'interface, y vers le bas) de la
        partie visible de l'image de ``entity`` : ``(x0, y0, x1, y1)``. En
        isométrique seulement (une unité y est dessinée debout au-dessus de
        son emprise au sol) ; ``None`` sinon, ou sans image affichée."""
        camera = getattr(self.engine, "camera", None)
        if camera is None or camera.projection is None:
            return None
        drawable = None
        for name in ("entities", "objects"):
            manager = getattr(self.engine, name, None)
            found = manager.find(entity.uid) if manager is not None else None
            drawable = getattr(found, "drawable", None)
            if drawable is not None:
                break
        if drawable is None or not drawable.visible:
            return None
        resources = getattr(self.engine, "resources", None)
        part = resources.opaque_box(drawable.image, drawable.region) \
            if resources is not None and drawable.image else None
        u0, v0, u1, v1 = part or (0.0, 0.0, 1.0, 1.0)
        if drawable.flip_x:
            u0, u1 = 1.0 - u1, 1.0 - u0
        zoom = camera.zoom
        w, h = abs(drawable.width) * zoom, abs(drawable.height) * zoom
        fx, fy = camera.world_to_screen(entity.x, entity.y, lift=drawable.lift)
        left, bottom = fx - w / 2, fy + drawable.foot * zoom      # les pieds : au-dessus du bas
        top = bottom - h
        return left + u0 * w, top + v0 * h, left + u1 * w, top + v1 * h

    def pick(self, mouse: Point, accept) -> EntityData | None:
        """Entité acceptée par ``accept`` sous la souris ``mouse`` (pixels de
        l'interface). En isométrique : celle dont la silhouette dessinée est
        sous la souris (la plus en avant si plusieurs se recouvrent), sinon
        celle dont l'emprise au sol l'est (le plus proche de son centre)."""
        scene = self.engine.scene
        if scene is None:
            return None
        best, best_depth = None, -math.inf
        candidates = [e for e in scene.all_entities() if accept(e)]
        for entity in candidates:
            box = self.drawn_box(entity)
            if box is not None and box[0] <= mouse[0] <= box[2] and box[1] <= mouse[1] <= box[3]:
                camera = self.engine.camera
                depth = camera.world_to_screen(entity.x, entity.y)[1]      # plus bas : devant
                if depth > best_depth:
                    best, best_depth = entity, depth
        if best is not None:
            return best
        point = self._world_point(mouse)
        if point is None:
            return None
        best_d = math.inf
        for entity in candidates:
            box = body_box(entity)
            if box.x0 <= point[0] <= box.x1 and box.y0 <= point[1] <= box.y1:
                d = math.hypot(box.center[0] - point[0], box.center[1] - point[1])
                if d < best_d:
                    best, best_d = entity, d
        return best

    def entity_under_mouse(self, mouse: Point, *, camp: int | None = None,
                           foe_of: int | None = None) -> EntityData | None:
        """Comme :meth:`entity_at`, mais sous la souris : voir :meth:`pick`."""
        def accept(entity: EntityData) -> bool:
            other = camps.camp_of(entity)
            return bool(other) and (camp is None or other == camp) \
                and (foe_of is None or other != foe_of) and self._alive(entity)
        return self.pick(mouse, accept)

    # --- ordres -----------------------------------------------------------

    def order_move(self, entities: list[EntityData], point: Point, *,
                   attack: bool = False) -> None:
        """Envoie les unités ``entities`` au point ``point``, en formation
        (:func:`formation`) face à la marche : au premier rang celles qui
        frappent de près, puis les tireurs, puis les autres ; avec
        ``attack``, elles attaquent ce qu'elles croisent."""
        units = [self.units[e.uid] for e in entities if e.uid in self.units]
        if not units:
            return
        spacing = max(size_of(u.entity) for u in units) + SPACING
        cx = sum(u.entity.x for u in units) / len(units)
        cy = sum(u.entity.y for u in units) / len(units)
        heading = (point[0] - cx, point[1] - cy) if len(units) > 1 else None
        places = formation(point, len(units), spacing, heading)
        # Les places dans l'ordre des rangs ; dans un rang, à l'unité la plus proche.
        ordered = sorted(units, key=lambda u: rank_of(u.entity))
        start = 0
        for rank in sorted({rank_of(u.entity) for u in units}):
            members = [u for u in ordered if rank_of(u.entity) == rank]
            free = places[start:start + len(members)]
            start += len(members)
            for unit in sorted(members, key=lambda u: -math.hypot(u.entity.x - point[0],
                                                                  u.entity.y - point[1])):
                place = min(free, key=lambda p: math.hypot(p[0] - unit.entity.x,
                                                           p[1] - unit.entity.y))
                free.remove(place)
                grid = self._grid(unit.entity)
                if grid is not None:
                    place = self._free_point(grid, place)
                self._command(unit, "attack_move" if attack else "move", goal=place)
        self.engine.events.emit("units.ordered", "attack_move" if attack else "move",
                                [u.entity for u in units])

    def order_attack(self, entities: list[EntityData], target: EntityData) -> None:
        """Fait attaquer ``target`` par les unités ``entities``."""
        units = [self.units[e.uid] for e in entities if e.uid in self.units]
        for unit in units:
            if unit.entity is not target:
                self._command(unit, "attack", target=target)
        if units:
            self.engine.events.emit("units.ordered", "attack", [u.entity for u in units])

    def stop(self, entities: list[EntityData]) -> None:
        """Arrête les unités ``entities`` là où elles sont."""
        for entity in entities:
            unit = self.units.get(entity.uid)
            if unit is not None:
                self._command(unit, "idle")

    def unit(self, entity: EntityData) -> Unit | None:
        """L'état de l'unité ``entity`` (``None`` : ce n'en est pas une)."""
        return self.units.get(entity.uid)

    def camp_units(self, camp: int) -> list[EntityData]:
        """Les unités vivantes du camp ``camp``."""
        return [u.entity for u in self.units.values()
                if camps.camp_of(u.entity) == camp and self._alive(u.entity)]

    def camp_alive(self, camp: int) -> bool:
        """Le camp ``camp`` a-t-il encore une unité ou un bâtiment vivant ?"""
        scene = self.engine.scene
        return scene is not None and any(
            camps.camp_of(e) == camp and e.has_component("Health") and self._alive(e)
            for e in scene.all_entities())

    def is_defeated(self, camp: int) -> bool:
        """Le camp ``camp`` est-il vaincu (présent au début, plus rien de vivant) ?"""
        return camp in self._defeated

    # --- interne : la souris ----------------------------------------------

    def _has_player_camp(self) -> bool:
        return any(camps.camp_of(u.entity) == camps.PLAYER_CAMP for u in self.units.values()) \
            or any(camps.camp_of(e) == camps.PLAYER_CAMP for e in self.selection)

    def _world_point(self, mouse: Point) -> Point | None:
        camera = getattr(self.engine, "camera", None)
        if camera is None:
            return None
        return camera.screen_to_world(mouse[0], self.engine.view_size[1] - mouse[1])

    def _read_input(self) -> None:
        inp = getattr(self.engine, "input", None)
        if inp is None:
            return
        self._read_groups(inp)
        if self._ui_captures(inp.mouse):
            if inp.clicked:
                self._press, self._dragging = None, False
            if inp.clicked or inp.right_clicked:
                return
        if inp.clicked and inp.mouse is not None:
            self._press = inp.mouse
            self._dragging = False
        if self._press is not None and inp.mouse is not None and inp.mouse_down:
            if math.hypot(inp.mouse[0] - self._press[0], inp.mouse[1] - self._press[1]) > DRAG_MIN:
                self._dragging = True
        if inp.mouse_released and self._press is not None:
            if self._dragging and inp.mouse is not None:
                self._select_rect(self._press, inp.mouse, inp.shift)
            else:
                self._click(self._press, inp.shift)
            self._press, self._dragging = None, False
        if inp.right_clicked and inp.mouse is not None and self.selection:
            point = self._world_point(inp.mouse)
            if point is not None:
                self._right_click(point, inp.mouse)

    def _ui_captures(self, mouse: Point | None) -> bool:
        """La souris sert-elle à l'interface (panneau de commandes, bâtiment à
        poser, minicarte) plutôt qu'aux unités ?"""
        for name in ("economy", "minimap"):
            manager = getattr(self.engine, name, None)
            test = getattr(manager, "wants_mouse", None) or getattr(manager, "contains", None)
            if test is not None and test(mouse):
                return True
        return False

    def _click(self, mouse: Point, add: bool) -> None:
        """Clic gauche (sans glisser) : choisit l'unité ou le bâtiment cliqué."""
        point = self._world_point(mouse)
        if point is None:
            return
        entity = self.entity_under_mouse(mouse, camp=camps.PLAYER_CAMP)
        if entity is not None:
            if add and any(e is entity for e in self.selection):
                self.deselect(entity)
            else:
                self.select([entity], add=add)
            return
        clicks = getattr(self.engine, "clicks", None)
        if clicks is not None and clicks.entity_at(*point) is not None:
            return                               # un objet cliquable : il s'en occupe
        if not add:
            self.clear_selection()

    def _select_rect(self, a: Point, b: Point, add: bool) -> None:
        """Rectangle de sélection (pixels de l'écran) : les unités du joueur dedans."""
        camera = getattr(self.engine, "camera", None)
        if camera is None:
            return
        x0, x1 = sorted((a[0], b[0]))
        y0, y1 = sorted((a[1], b[1]))
        inside = []
        for unit in self.units.values():
            entity = unit.entity
            if camps.camp_of(entity) != camps.PLAYER_CAMP:
                continue
            drawn = self.drawn_box(entity)              # isométrique : le milieu du corps
            sx, sy = ((drawn[0] + drawn[2]) / 2, (drawn[1] + drawn[3]) / 2) if drawn is not None \
                else camera.world_to_screen(*body_box(entity).center)
            if x0 <= sx <= x1 and y0 <= sy <= y1:
                inside.append(entity)
        if inside or not add:
            self.select(inside, add=add)

    def _right_click(self, point: Point, mouse: Point | None = None) -> None:
        """Ordre du clic droit : attaquer l'adversaire cliqué, sinon aller là
        (l'économie peut s'en charger avant : récolter, construire, rallier)."""
        units = self.selected_units
        target = self.entity_under_mouse(mouse, foe_of=camps.PLAYER_CAMP) if mouse is not None \
            else self.entity_at(*point, foe_of=camps.PLAYER_CAMP)
        if units and target is not None and target.has_component("Health"):
            self.order_attack(units, target)
            return
        healers = [e for e in units if e.has_component("Healer")]
        if healers:
            ally = self.entity_under_mouse(mouse, camp=camps.PLAYER_CAMP) if mouse is not None \
                else self.entity_at(*point, camp=camps.PLAYER_CAMP)
            if ally is not None and self.wounded(healers[0], ally):
                self.order_heal(healers, ally)
                return
        inp = getattr(self.engine, "input", None)
        if units and inp is not None and inp.ctrl:     # avancer en attaquant
            self.order_move(units, point, attack=True)
            self._mark(point, ATTACK_MARK)
            return
        handled: list = []
        self.click_mouse = mouse
        try:
            self.engine.events.emit("units.right_click", units, point, handled)
        finally:
            self.click_mouse = None
        if handled or not units:                 # récolte, chantier, ralliement…
            return
        self.order_move(units, point)
        self._mark(point)

    def _read_groups(self, inp) -> None:
        for symbol in inp.typed:
            number = GROUP_KEYS.get(symbol)
            if number is None:
                continue
            if inp.ctrl:
                self.groups[number] = [e.uid for e in self.selection]
                continue
            uids = self.groups.get(number, [])
            members = [e for e in (self._find(uid) for uid in uids) if e is not None]
            if not members:
                continue
            self.select(members)
            last, when = self._last_group
            if last == number and self._clock - when <= DOUBLE_TAP:
                camera = getattr(self.engine, "camera", None)
                if camera is not None:
                    xs = [e.x for e in members]
                    ys = [e.y for e in members]
                    camera.center_on(sum(xs) / len(xs), sum(ys) / len(ys))
            self._last_group = (number, self._clock)

    # --- interne : les unités ---------------------------------------------

    def _command(self, unit: Unit, order: str, *, goal: Point | None = None,
                 target: EntityData | None = None) -> None:
        unit.order, unit.goal, unit.target, unit.auto = order, goal, target, False
        unit.task, unit.patient = None, None
        unit.route, unit.route_goal, unit.waiting = [], None, False
        unit._best, unit._stalled = math.inf, 0.0
        if order == "idle":
            unit.post = (unit.entity.x, unit.entity.y)

    def _think(self, unit: Unit, dt: float) -> None:
        entity = unit.entity
        health = getattr(self.engine, "health", None)
        if health is not None and health.is_dead(entity):
            return
        unit.reload = max(0.0, unit.reload - dt)
        actor = self._actor(entity)
        if actor is not None:
            actor.attacking = max(0.0, actor.attacking - dt)
        if health is not None and (health.is_stunned(entity) or health.is_winding_up(entity)):
            self._walk(unit, 0.0, 0.0, dt)
            return
        if unit.target is not None and not self._alive(unit.target):
            unit.target = None
        if unit.order == "attack" and unit.target is None:
            self._command(unit, "idle")             # sa cible est tombée
        if entity.has_component("Healer") and self._care(unit, dt):
            return
        if unit.order in ("idle", "attack_move") and unit.task is None:
            self._look_for_foes(unit, dt)
        if unit.target is not None:
            sight = _number(unit_props(entity), "sight", 96.0)
            if unit.auto and unit.order == "idle" and math.hypot(
                    unit.target.x - unit.post[0], unit.target.y - unit.post[1]) > sight * CHASE_LIMIT:
                post = unit.post                  # trop loin de son poste : il y revient
                self._command(unit, "move", goal=post)
            else:
                self._engage(unit, dt)
                return
        if unit.task is not None:
            economy = getattr(self.engine, "economy", None)
            if economy is not None and economy.work(unit, dt):
                return
            unit.task = None
        if unit.order in ("move", "attack_move") and unit.goal is not None:
            if self._go(unit, unit.goal, dt):
                self._command(unit, "idle")
                self._walk(unit, 0.0, 0.0, dt)
            return
        self._walk(unit, 0.0, 0.0, dt)

    def order_heal(self, entities: list[EntityData], patient: EntityData) -> None:
        """Fait soigner ``patient`` par les soigneurs parmi ``entities``."""
        healers = [self.units[e.uid] for e in entities
                   if e.uid in self.units and e.has_component("Healer")]
        for unit in healers:
            self._command(unit, "idle")
            unit.patient, unit.auto = patient, False
        if healers:
            self.engine.events.emit("units.ordered", "heal", [u.entity for u in healers])

    def wounded(self, entity: EntityData, other: EntityData) -> bool:
        """``other`` est-il un allié que le soigneur ``entity`` peut soigner
        (de son camp, vivant, blessé ; un bâtiment s'il répare) ?"""
        if other is entity or camps.camp_of(other) != camps.camp_of(entity) \
                or not self._alive(other):
            return False
        if other.has_component("Building"):
            healer = entity.get_component("Healer")
            if not (healer is not None and healer.props.get("buildings")):
                return False
            economy = getattr(self.engine, "economy", None)
            if economy is not None and economy.under_construction(other):
                return False                          # un chantier se construit
        elif not other.has_component("Unit"):
            return False
        health = getattr(self.engine, "health", None)
        life = health.health(other) if health is not None else None
        return life is not None and life[0] < life[1]

    def _care(self, unit: Unit, dt: float) -> bool:
        """Le soigneur soigne son patient, ou en cherche un au repos ;
        ``True`` s'il s'en occupe."""
        entity = unit.entity
        if unit.patient is not None and not self.wounded(entity, unit.patient):
            unit.patient = None
            if not unit.auto:
                self._command(unit, "idle")
        if unit.patient is None:
            if unit.order != "idle" or unit.task is not None:
                return False
            unit.scan -= dt
            if unit.scan > 0.0:
                return False
            unit.scan = SCAN_INTERVAL
            sight = _number(unit_props(entity), "sight", 96.0)
            x, y = body_box(entity).center
            best, best_d = None, sight
            for other in self.engine.scene.all_entities():
                if self.wounded(entity, other):
                    d = math.hypot(other.x - x, other.y - y)
                    if d <= best_d:
                        best, best_d = other, d
            if best is None:
                return False
            unit.patient, unit.auto = best, True
        props = entity.get_component("Healer").props
        reach = max(1.0, _number(props, "range", 40.0))
        mine, theirs = body_box(entity), body_box(unit.patient)
        mx, my = mine.center
        nx, ny = nearest_point(theirs, mx, my)
        if math.hypot(nx - mx, ny - my) > reach:
            if unit.auto and math.hypot(nx - unit.post[0], ny - unit.post[1]) \
                    > _number(unit_props(entity), "sight", 96.0) * CHASE_LIMIT:
                unit.patient = None               # trop loin de son poste
                return False
            self._go(unit, (entity.x + nx - mx, entity.y + ny - my), dt, stop=reach * 0.8,
                     chasing=True)
            return True
        self._walk(unit, 0.0, 0.0, dt)
        if unit.reload <= 0.0:
            health = self.engine.health
            health.heal(unit.patient, max(1, int(_number(props, "amount", 2))))
            audio = getattr(self.engine, "sound", None)
            if audio is not None and props.get("sound"):
                audio.play_at(str(props["sound"]), unit.patient.x, unit.patient.y)
            unit.reload = max(0.05, _number(props, "cooldown", 1.0))
            effect = str(props.get("effect") or "")
            particles = getattr(self.engine, "particles", None)
            if effect and particles is not None:
                px, py = body_box(unit.patient).center
                particles.burst(effect, px, py)
            actor = self._actor(entity)
            if actor is not None:
                actor.attacking = 0.25
        return True

    def _look_for_foes(self, unit: Unit, dt: float) -> None:
        if unit.target is not None or unit.entity.has_component("Worker"):
            return                                # un ouvrier ne cherche pas la bagarre
        unit.scan -= dt
        if unit.scan > 0.0:
            return
        unit.scan = SCAN_INTERVAL
        if not self._fights(unit.entity):
            return
        foe = self.nearest_foe(unit.entity, _number(unit_props(unit.entity), "sight", 96.0))
        if foe is not None:
            unit.target, unit.auto = foe, True
            unit.route, unit.route_goal = [], None

    def _fights(self, entity: EntityData) -> bool:
        """L'entité peut-elle blesser un autre camp (``Attack`` ou ``Shooter``
        dont la cible est « les autres camps » ou « tous ») ?"""
        for name in ("Attack", "Shooter"):
            component = entity.get_component(name)
            if component is not None and str(component.props.get("target", "")) in ("foes", "all"):
                return True
        return False

    def nearest_foe(self, entity: EntityData, reach: float) -> EntityData | None:
        """L'adversaire vivant (avec une ``Health``) le plus proche de ``entity``,
        à moins de ``reach`` pixels (de son rectangle) ; ``None`` : aucun."""
        camp = camps.camp_of(entity)
        scene = self.engine.scene
        if scene is None:
            return None
        x, y = body_box(entity).center
        best, best_d = None, math.inf
        for other in scene.all_entities():
            if not camps.foes(camp, other) or not other.has_component("Health") \
                    or not self._alive(other):
                continue
            nx, ny = nearest_point(body_box(other), x, y)
            d = math.hypot(nx - x, ny - y)
            if d <= reach and d < best_d:
                best, best_d = other, d
        return best

    def reach_of(self, entity: EntityData) -> tuple[float, bool]:
        """``(portée, à distance)`` de l'unité : celle de son ``Shooter``, sinon
        de son ``Attack``."""
        shooter = entity.get_component("Shooter")
        if shooter is not None:
            return max(1.0, _number(shooter.props, "range", 80.0) or 80.0), True
        attack = entity.get_component("Attack")
        if attack is not None:
            return _number(attack.props, "range", 14.0), False
        return 0.0, False

    def _engage(self, unit: Unit, dt: float) -> None:
        """Approche de la cible jusqu'à portée, puis frappe ou tire."""
        entity, target = unit.entity, unit.target
        reach, ranged = self.reach_of(entity)
        if reach <= 0.0 and entity.get_component("Attack") is None:
            self._command(unit, "idle")            # il n'a pas de quoi attaquer
            self._walk(unit, 0.0, 0.0, dt)
            return
        mine, theirs = body_box(entity), body_box(target)
        mx, my = mine.center
        nx, ny = nearest_point(theirs, mx, my)
        actor = self._actor(entity)
        current = actor.facing if actor is not None else "down"
        toward = facing(nx - mx, ny - my, current) if (nx, ny) != (mx, my) else current
        if ranged:
            ready = math.hypot(nx - mx, ny - my) <= reach
        else:
            attack = entity.get_component("Attack")
            width = _number(attack.props, "width", 16.0) if attack is not None else 16.0
            ready = attack_box(entity, toward, reach, width).gap(theirs) <= 0.0
        if ready:
            self._walk(unit, 0.0, 0.0, dt)
            if actor is not None:
                actor.facing = toward
            self._strike(unit, toward, ranged)
            return
        goal = (entity.x + nx - mx, entity.y + ny - my)
        self._go(unit, goal, dt, stop=0.5, chasing=True)

    def _strike(self, unit: Unit, toward: str, ranged: bool) -> None:
        entity = unit.entity
        if ranged:
            shooter = entity.get_component("Shooter")
            projectiles = getattr(self.engine, "projectiles", None)
            if str(shooter.props.get("fire", "auto")) == "auto" or projectiles is None:
                return                              # il tire tout seul
            if unit.reload <= 0.0:
                projectiles.fire(entity, at=unit.target)
                unit.reload = max(0.05, _number(shooter.props, "cooldown", 1.0))
                actor = self._actor(entity)
                if actor is not None:
                    actor.attacking = 0.25
            return
        health = getattr(self.engine, "health", None)
        if health is not None:
            health.attack(entity, toward)

    def walk_to(self, unit: Unit, goal: Point, dt: float, *, stop: float = ARRIVE) -> bool:
        """Un pas de ``unit`` vers ``goal`` (en contournant les murs) ; ``True``
        une fois arrivée, ou bloquée."""
        return self._go(unit, goal, dt, stop=stop)

    def halt(self, unit: Unit, dt: float) -> None:
        """``unit`` reste où elle est pendant cette image."""
        self._walk(unit, 0.0, 0.0, dt)

    def _go(self, unit: Unit, goal: Point, dt: float, *, stop: float = ARRIVE,
            chasing: bool = False) -> bool:
        """Un pas vers ``goal``, par un chemin qui contourne les murs.

        Returns:
            ``True`` arrivée (ou bloquée sans espoir, hors poursuite).
        """
        entity = unit.entity
        x, y = entity.x, entity.y
        distance = math.hypot(goal[0] - x, goal[1] - y)
        if distance <= stop:
            self._walk(unit, 0.0, 0.0, dt)
            return True
        if unit.route_goal is None or math.hypot(goal[0] - unit.route_goal[0],
                                                 goal[1] - unit.route_goal[1]) > UNIT_GRID * 1.5:
            unit.route_goal, unit.route, unit.blocked = goal, [], False
            unit._best, unit._stalled = math.inf, 0.0
            if self._grid(entity) is not None and not unit.waiting:
                unit.waiting = True
                self._queue.append(entity.uid)
        while unit.route and math.hypot(unit.route[0][0] - x, unit.route[0][1] - y) <= ARRIVE:
            unit.route.pop(0)
            unit._best, unit._stalled = math.inf, 0.0      # un nouveau point à atteindre
        tx, ty = unit.route[0] if unit.route else goal
        step = math.hypot(tx - x, ty - y)
        if step < unit._best - 0.5:                        # il approche du prochain point
            unit._best, unit._stalled = step, 0.0
        else:
            unit._stalled += dt
            if unit._stalled > GIVE_UP:
                unit._best, unit._stalled = math.inf, 0.0
                if not chasing:
                    self._walk(unit, 0.0, 0.0, dt)
                    return True                    # bloquée : elle reste là
                unit.route_goal = None             # poursuite : un autre chemin
        speed = _number(unit_props(entity), "speed", 40.0) * speed_factor(self.engine, entity)
        if step < 1e-6 or speed <= 0.0:
            self._walk(unit, 0.0, 0.0, dt)
            return False
        scale = min(1.0, step / (speed * dt)) if dt > 0 else 1.0
        vx, vy = (tx - x) / step * speed * scale, (ty - y) / step * speed * scale
        if unit.blocked and not unit.route and self._stopped_by_building(unit, vx * dt, vy * dt):
            self._walk(unit, 0.0, 0.0, dt)
            return False
        if is_naval(entity) and not self._afloat(entity, vx * dt, vy * dt):
            self._walk(unit, 0.0, 0.0, dt)                # un bateau ne monte pas sur la rive
            return False
        self._walk(unit, vx, vy, dt)
        return False

    def _afloat(self, entity: EntityData, dx: float, dy: float) -> bool:
        """Le centre de ``entity`` reste-t-il dans l'eau après ce pas ?"""
        physics = getattr(self.engine, "physics", None)
        if physics is None or not physics.water:
            return True
        x, y = body_box(entity).center
        return physics.in_water(x + dx, y + dy) or not physics.in_water(x, y)

    def _stopped_by_building(self, unit: Unit, dx: float, dy: float) -> bool:
        """Sans chemin (un rempart fermé), l'unité va tout droit : un bâtiment
        qu'elle toucherait en faisant ce pas l'arrête. Adverse, elle l'attaque
        si elle se bat (pas un ouvrier) et qu'on ne lui a pas seulement dit
        d'aller quelque part."""
        economy = getattr(self.engine, "economy", None)
        if economy is None:
            return False
        entity = unit.entity
        box = body_box(entity)
        moved = Box(box.x0 + dx, box.y0 + dy, box.x1 + dx, box.y1 + dy)
        camp = camps.camp_of(entity)
        building = economy.building_in(moved, camp)
        if building is None or building is unit.target:
            return False
        if economy.building_in(box, camp) is building:
            return False                           # déjà dedans (posée là) : elle en sort
        if camps.camp_of(building) != camp and unit.order != "move" and self._fights(entity) \
                and not entity.has_component("Worker"):
            unit.target, unit.auto = building, True
        return True

    def _walk(self, unit: Unit, vx: float, vy: float, dt: float) -> None:
        """Vitesse ``(vx, vy)`` en pixels par seconde ; animation et direction."""
        entity = unit.entity
        moving = (vx, vy) != (0.0, 0.0)
        physics = getattr(self.engine, "physics", None)
        body = physics.body_of(entity) if physics is not None else None
        if body is not None and body.dynamic:
            physics.set_velocity(entity, vx, vy)
        elif moving:
            translate(entity, vx * dt, vy * dt)
        actor = self._actor(entity)
        if actor is None:
            return
        actor.moving = moving
        if moving:
            actor.facing = facing(vx, vy, actor.facing, actor.sides)
        animation = getattr(self.engine, "animation", None)
        entities = getattr(self.engine, "entities", None)
        if animation is not None and entities is not None:
            clip = entities.action_clip(actor, "walk" if moving else "idle")
            animation.play(entity, clip, actor.facing, motion=(vx, vy) if moving else None)

    def _grid(self, entity: EntityData):
        ai = getattr(self.engine, "ai", None)
        if ai is None:
            return None
        if is_naval(entity):
            return ai.grid(UNIT_GRID, self._clearance(entity), water=True)
        economy = getattr(self.engine, "economy", None)
        gates = economy.blockers_for(camps.camp_of(entity)) if economy is not None else ()
        return ai.grid(UNIT_GRID, self._clearance(entity),
                       tuple((b.x0, b.y0, b.x1, b.y1) for b in gates))

    @staticmethod
    def _clearance(entity: EntityData) -> tuple[float, float]:
        """Demi-côtés de la boîte qui doit passer (un peu moins que l'unité :
        elles se faufilent)."""
        half = min(size_of(entity) / 2, UNIT_GRID / 2) * 0.6
        return half, half

    @staticmethod
    def _free_point(grid, point: Point) -> Point:
        """Le point libre le plus proche de ``point`` : lui-même, sinon le centre
        de la case libre la plus proche, cherchée de plus en plus loin (un clic
        au milieu d'un plateau ou d'un lac envoie au bord le plus proche)."""
        cell = grid.cell_of(point)
        if grid.free(cell):
            return point
        for radius in FREE_RADII:
            free = grid.nearest_free(cell, radius)
            if free is not None:
                return grid.center(free)
        return point

    def _find_paths(self) -> None:
        """Fait quelques recherches de chemin en attente (pas toutes d'un coup)."""
        done = 0
        while self._queue and done < PATHS_PER_FRAME:
            unit = self.units.get(self._queue.popleft())
            if unit is None or not unit.waiting:
                continue
            unit.waiting = False
            goal = unit.route_goal
            grid = self._grid(unit.entity)
            if goal is None or grid is None:
                continue
            points = pathfinding.find_path(grid, (unit.entity.x, unit.entity.y), goal)
            unit.route = list(points) if points else []
            unit.blocked = points is None
            done += 1

    def _separate(self, dt: float) -> None:
        """Écarte les unités qui se chevauchent (sans corps physique dynamique)."""
        physics = getattr(self.engine, "physics", None)
        cells: dict[tuple[int, int], list[tuple[EntityData, float]]] = {}
        movable = []
        for unit in self.units.values():
            entity = unit.entity
            body = physics.body_of(entity) if physics is not None else None
            if body is not None and body.dynamic or not self._alive(entity):
                continue
            radius = size_of(entity) / 2
            cell = (math.floor(entity.x / 32.0), math.floor(entity.y / 32.0))
            cells.setdefault(cell, []).append((entity, radius))
            movable.append((entity, radius, cell))
        pushes: dict[str, list[float]] = {}
        for entity, radius, (cx, cy) in movable:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for other, other_radius in cells.get((cx + dx, cy + dy), ()):
                        if other is entity:
                            continue
                        ox, oy = entity.x - other.x, entity.y - other.y
                        distance = math.hypot(ox, oy)
                        overlap = radius + other_radius - distance
                        if overlap <= 0.0:
                            continue
                        if distance < 1e-6:                 # l'une sur l'autre : un côté au hasard
                            ox, oy, distance = (1.0, 0.0, 1.0) if entity.uid < other.uid \
                                else (-1.0, 0.0, 1.0)
                        push = pushes.setdefault(entity.uid, [0.0, 0.0])
                        push[0] += ox / distance * overlap
                        push[1] += oy / distance * overlap
        if not pushes:
            return
        rate = min(1.0, PUSH * dt) * 0.5
        for entity, _radius, _cell in movable:
            push = pushes.get(entity.uid)
            if push is None:
                continue
            px, py = push[0] * rate, push[1] * rate
            grid = self._grid(entity)
            if grid is not None and not grid.free(grid.cell_of((entity.x + px, entity.y + py))):
                continue                                   # pas dans un mur
            translate(entity, px, py)

    # --- interne : dessin -------------------------------------------------

    def _set_selection(self, entities: list[EntityData]) -> None:
        if [e.uid for e in entities] == [e.uid for e in self.selection]:
            return
        self.selection = entities
        for uid in list(self._rings):
            if all(e.uid != uid for e in entities):
                self._rings.pop(uid).delete()
        render = getattr(self.engine, "render", None)
        if render is not None:
            for entity in entities:
                if entity.uid not in self._rings:
                    r, g, b = camps.color(camps.camp_of(entity))
                    self._rings[entity.uid] = render.add_shadow(
                        self, *self._ring_point(entity), size_of(entity) * 1.3, (r, g, b, 150),
                        layer=SPRITE_LAYER_BASE - 2)
        self.engine.events.emit("units.selected", list(entities))

    def _ring_point(self, entity: EntityData) -> Point:
        """Centre de l'anneau de sélection : les pieds en isométrique (comme
        l'ombre), le bas du corps vu de dessus."""
        camera = getattr(self.engine, "camera", None)
        if camera is not None and camera.projection is not None:
            return entity.x, entity.y
        box = body_box(entity)
        return (box.x0 + box.x1) / 2, box.y1

    def _mark(self, point: Point, color=ORDER_MARK) -> None:
        render = getattr(self.engine, "render", None)
        if render is not None:
            mark = render.add_shadow(self, point[0], point[1], 10.0, color,
                                     layer=SPRITE_LAYER_BASE - 2)
            self._marks.append([mark, ORDER_MARK_TIME])

    def _draw(self, dt: float) -> None:
        render = getattr(self.engine, "render", None)
        camera = getattr(self.engine, "camera", None)
        if render is None or camera is None:
            return
        for entity in self.selection:
            ring = self._rings.get(entity.uid)
            if ring is not None:
                ring.place(*self._ring_point(entity))
        for mark in list(self._marks):
            mark[1] -= dt
            if mark[1] <= 0.0:
                mark[0].delete()
                self._marks.remove(mark)
        self._draw_bars(render, camera)
        self._draw_frame(render)

    def _draw_bars(self, render, camera) -> None:
        """Barres de vie des unités et bâtiments choisis ou blessés, à l'écran."""
        health = getattr(self.engine, "health", None)
        scene = self.engine.scene
        shown: set[str] = set()
        shown_work: set[str] = set()
        chosen = {e.uid for e in self.selection}
        fog = getattr(self.engine, "fog", None)
        if health is not None and scene is not None:
            for entity in scene.all_entities():
                if not camps.camp_of(entity) or (fog is not None and not fog.shown(entity)):
                    continue                     # (pas de barre dans le brouillard)
                life = health.health(entity)
                work = self._work_done(entity)
                if life is None or life[0] <= 0 or (life[0] >= life[1] and entity.uid not in chosen
                                                    and work is None):
                    continue
                box = body_box(entity)
                if not camera.on_screen(entity.x, entity.y, 16.0):
                    continue
                if camera.projection is not None:        # isométrique : au-dessus de l'image
                    left, top, width = self._iso_bar(camera, entity, box)
                else:
                    left, top = camera.world_to_screen(box.x0, box.y0)
                    right, _ = camera.world_to_screen(box.x1, box.y0)
                    width = max(8.0, right - left)
                bars = self._bars.get(entity.uid)
                if bars is None:
                    bars = self._bars[entity.uid] = (
                        render.add_rect(self, 0, 0, 1, 1, BAR_BACK, layer=UI_LAYER),
                        render.add_rect(self, 0, 0, 1, 1, BAR_GOOD, layer=UI_LAYER + 1))
                part = life[0] / life[1]
                color = BAR_GOOD if part > 0.6 else BAR_MID if part > 0.3 else BAR_LOW
                bars[0].set(x=left, y=top - 6, width=width, height=4, visible=True)
                bars[1].set(x=left + 1, y=top - 5, width=max(1.0, (width - 2) * part),
                            height=2, color=color, visible=True)
                shown.add(entity.uid)
                if work is not None:                     # ce qu'il forme : une barre bleue
                    done, count = work
                    extra = self._work_bars.get(entity.uid)
                    if extra is None:
                        extra = self._work_bars[entity.uid] = (
                            render.add_rect(self, 0, 0, 1, 1, BAR_BACK, layer=UI_LAYER),
                            render.add_rect(self, 0, 0, 1, 1, BAR_WORK, layer=UI_LAYER + 1),
                            render.add_text(self, "", 0, 0, font_size=8,
                                            color=(220, 235, 255, 255), layer=UI_LAYER + 1))
                    extra[0].set(x=left, y=top - 11, width=width, height=4, visible=True)
                    extra[1].set(x=left + 1, y=top - 10, width=max(1.0, (width - 2) * done),
                                 height=2, visible=True)
                    extra[2].set(text=f"{count}" if count > 1 else "", x=left + width + 3,
                                 y=top - 14, visible=True)
                    shown_work.add(entity.uid)
        for uid, bars in self._bars.items():
            if uid not in shown:
                for bar in bars:
                    bar.set(visible=False)
        for uid, bars in self._work_bars.items():
            if uid not in shown_work:
                for bar in bars:
                    bar.set(visible=False)

    def _work_done(self, entity: EntityData) -> tuple[float, int] | None:
        """Un bâtiment du joueur qui forme ou recherche : ``(avancement, en
        file)`` ; ``None`` sinon."""
        if camps.camp_of(entity) != camps.PLAYER_CAMP or not entity.has_component("Building"):
            return None
        economy = getattr(self.engine, "economy", None)
        production = economy.productions.get(entity.uid) if economy is not None else None
        if production is None or not production.queue:
            return None
        return min(1.0, production.progress), len(production.queue)

    def _iso_bar(self, camera, entity: EntityData, box) -> tuple[float, float, float]:
        """Barre de vie en isométrique : ``(gauche, haut, largeur)`` à l'écran,
        centrée au-dessus de l'image (posée sur ses pieds), de la largeur de
        l'emprise au sol (60 %)."""
        left, _ = camera.world_to_screen(box.x0, box.y1)     # sommets gauche et droit
        right, _ = camera.world_to_screen(box.x1, box.y0)    # du losange de l'emprise
        width = max(12.0, (right - left) * 0.6)
        height = image_height(self.engine, entity)
        lift = (height - sprite_foot(entity) * abs(transform(entity)[1])
                if height is not None else 2 * size_of(entity))
        x, top = camera.world_to_screen(entity.x, entity.y, lift=lift)
        return x - width / 2, top - 2, width

    def _draw_frame(self, render) -> None:
        """Rectangle de sélection en cours de tracé."""
        inp = getattr(self.engine, "input", None)
        if not self._dragging or inp is None or inp.mouse is None or self._press is None:
            for widget in self._frame:
                widget.set(visible=False)
            return
        if not self._frame:
            self._frame = [render.add_rect(self, 0, 0, 1, 1, FRAME_FILL, layer=UI_LAYER)] + [
                render.add_rect(self, 0, 0, 1, 1, FRAME_COLOR, layer=UI_LAYER + 1)
                for _ in range(4)]
        x0, x1 = sorted((self._press[0], inp.mouse[0]))
        y0, y1 = sorted((self._press[1], inp.mouse[1]))
        w, h = max(1.0, x1 - x0), max(1.0, y1 - y0)
        fill, top, bottom, left, right = self._frame
        fill.set(x=x0, y=y0, width=w, height=h, visible=True)
        top.set(x=x0, y=y0, width=w, height=1, visible=True)
        bottom.set(x=x0, y=y1 - 1, width=w, height=1, visible=True)
        left.set(x=x0, y=y0, width=1, height=h, visible=True)
        right.set(x=x1 - 1, y=y0, width=1, height=h, visible=True)

    # --- interne : la fin de partie -----------------------------------------

    def _judge(self, dt: float) -> None:
        """Camps vaincus, puis victoire ou défaite (un instant après)."""
        if self._dirty:
            self._dirty = False
            for camp in sorted(self._start_camps - self._defeated):
                if not self.camp_alive(camp):
                    self._defeated.add(camp)
                    self.engine.events.emit("camp.defeated", camp)
            if not self._ended and self._ending is None and len(self._start_camps) > 1:
                if camps.PLAYER_CAMP in self._defeated:
                    self._ending = ("defeat", END_DELAY)
                elif camps.PLAYER_CAMP in self._start_camps \
                        and self._start_camps - {camps.PLAYER_CAMP} <= self._defeated:
                    self._ending = ("victory", END_DELAY)
        if self._ending is None:
            return
        name, left = self._ending
        left -= dt
        if left > 0.0:
            self._ending = (name, left)
            return
        self._ending, self._ended = None, True
        self.engine.events.emit(f"game.{name}")
        screens = getattr(self.engine, "screens", None)
        if screens is None or screens.names != ["game"]:
            return
        try:
            screens.open_menu(name)
        except KeyError:
            pass                                    # pas de menu de victoire : l'événement suffit

    # --- interne : les entités --------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._clear()
        for entity in scene.all_entities():
            self._add(entity)
        self._start_camps = {camps.camp_of(e) for e in scene.all_entities()
                             if camps.camp_of(e) and e.has_component("Health")}

    def _add(self, entity: EntityData) -> None:
        if entity.has_component("Unit") and entity.uid not in self.units:
            self.units[entity.uid] = Unit(entity, post=(entity.x, entity.y))
        camp = camps.camp_of(entity)
        if camp and entity.has_component("Health") and not self._ended:
            self._start_camps.add(camp)             # un camp qui arrive en cours de partie
            self._defeated.discard(camp)

    def _on_removed(self, entity: EntityData) -> None:
        self.units.pop(entity.uid, None)
        if any(e is entity for e in self.selection):
            self.deselect(entity)
        bars = self._bars.pop(entity.uid, None)
        for bar in bars or ():
            bar.delete()
        for unit in self.units.values():
            if unit.target is entity:
                unit.target = None
        self._dirty = True

    def _on_dead(self, entity: EntityData) -> None:
        if any(e is entity for e in self.selection):
            self.deselect(entity)
        self._dirty = True

    def _clear(self) -> None:
        self.units.clear()
        self.selection = []
        self.groups.clear()
        self._queue.clear()
        self._press, self._dragging = None, False
        for ring in self._rings.values():
            ring.delete()
        self._rings.clear()
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._frame = []
        self._bars.clear()
        self._work_bars.clear()
        self._marks.clear()
        self._start_camps, self._defeated = set(), set()
        self._dirty, self._ending, self._ended = False, None, False

    def _alive(self, entity: EntityData) -> bool:
        scene = self.engine.scene
        if scene is None or scene.find_entity(entity.uid) is not entity:
            return False
        health = getattr(self.engine, "health", None)
        return health is None or not health.is_dead(entity)

    def _actor(self, entity: EntityData):
        entities = getattr(self.engine, "entities", None)
        return entities.find(entity.uid) if entities is not None else None

    def _find(self, uid: str) -> EntityData | None:
        scene = self.engine.scene
        entity = scene.find_entity(uid) if scene is not None else None
        return entity if entity is not None and self._alive(entity) else None

    # --- action ``send_units`` --------------------------------------------

    def send_units(self, point_name: str, camp: int = 2) -> bool:
        """Les unités de combat du camp ``camp`` avancent en attaquant vers le
        point de carte ``point_name`` ; ``False`` si ce point n'existe pas."""
        level = getattr(self.engine, "level", None)
        point = level.spawn_point(str(point_name)) if level is not None else None
        if point is None:
            return False
        army = [e for e in self.camp_units(camp) if self._fights(e)]
        self.order_move(army, point, attack=True)
        return True
