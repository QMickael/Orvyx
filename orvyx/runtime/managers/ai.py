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
``pace``       va et vient : marche droit devant elle (à droite au départ,
               à gauche si elle regarde à gauche) et fait demi-tour contre
               un mur, une autre entité ou, en plateforme, au bord du vide ;
``return``     retourne à son poste (sa position de départ) et y reste.
=============  =============================================================

``calm`` (``idle``, ``wander``, ``patrol`` ou ``return``) est ce que fait
l'entité quand elle n'a pas le joueur en vue. Elle marche à ``speed``, court
à ``run_speed`` (poursuite, fuite). ``turn`` retourne son image quand elle
va vers la gauche (image dessinée tournée vers la droite, sans animation).

**Combat** : une entité qui poursuit le joueur et qui a un composant
``Attack`` contre lui ne court pas jusqu'au contact : elle se place à côté de
lui (de son côté, à la même hauteur), le regarde et frappe dès qu'il est dans
sa boîte d'attaque, à chaque fin de recharge (voir
:mod:`~orvyx.runtime.managers.health` : armement, suites de coups). Sonnée
par un coup, ou en train de frapper, elle ne bouge pas.

**Recherche de chemin** : quand un mur coupe la ligne droite vers son but
(poursuite, retour au poste, ronde, errance), l'entité cherche un chemin avec
l'algorithme A* (:mod:`orvyx.runtime.pathfinding`) sur une grille tirée des
murs des cartes : cases de ``grid`` pixels (0 : jamais de recherche), une case
étant bloquée quand le collider de l'entité, posé sur son centre, toucherait
un mur. Les grilles sont construites au chargement de la scène, gardées en
cache et refaites quand le monde change. En poursuite, le chemin est
recalculé quand le joueur s'éloigne du but de plus de deux cases. Sans
chemin, l'entité reprend l'évitement simple.

**Évitement** : avant chaque pas, l'entité sonde le chemin dans l'espace
physique (:meth:`~.physics.PhysicsManager.obstacle`) et prend la direction
libre la plus proche de celle qu'elle voulait (c'est ainsi qu'elle contourne
les autres entités) ; bloquée, elle choisit un autre but. Avec un
``RigidBody`` dynamique, c'est sa vitesse qui est réglée (comme le joueur) ;
sinon elle est déplacée directement.

**Jeu de plateforme** : quand la gravité s'applique à son corps (gravité du
projet, corps dynamique, vue de côté), l'entité ne règle que sa vitesse
horizontale et reste au sol : elle vise seulement l'abscisse de son but, sans
recherche de chemin, s'arrête contre un mur et, avec ``ledges`` (oui par
défaut), au bord du vide plutôt que d'y tomber.

Pendant un dialogue avec elle, l'entité s'arrête. ``look`` : immobile, elle
se tourne vers le joueur quand il est à portée de vue.

**États** : un ``Brain`` peut avoir des états (voir :mod:`orvyx.runtime.brain`) ;
chacun a son comportement et ses réglages, des actions à l'entrée et à la
sortie, des transitions sous condition. Les transitions de l'état courant
sont essayées à chaque image, avant de bouger.

**Débogage** : avec l'option ``ai`` (:attr:`Engine.debug
<orvyx.runtime.engine.Engine.debug>`), l'état de chaque entité (ou son mode,
sans états) est écrit au-dessus d'elle, et le chemin qu'elle suit est tracé
en points.

Événements : publie ``"ai.mode"`` (entité, mode) quand une entité change de
mode (``calm``, ``chase``, ``flee``, ``return``), ``"ai.state"`` (entité, nom)
quand elle change d'état.
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass, field
from typing import Any

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import brain as fmt
from orvyx.runtime import pathfinding
from orvyx.runtime.camps import camp_of
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.effects import speed_factor
from orvyx.runtime.managers.entities import facing
from orvyx.runtime.managers.health import attack_box, collider_box, hurts
from orvyx.runtime.managers.physics import KIND_WALL
from orvyx.runtime.tree import translate

#: Comportements, et ceux qu'on peut faire au calme.
BEHAVIOURS = fmt.BEHAVIOURS
CALM_BEHAVIOURS = fmt.CALM_BEHAVIOURS

#: Tests des conditions ajoutés par l'IA (voir :data:`orvyx.runtime.actions.CHECKS`).
CHECKS = ("sees_player", "timer", "event")

#: Distance (pixels) à laquelle un but est atteint, ou le joueur rattrapé.
ARRIVE = 4.0
CATCH = 14.0
#: Directions essayées autour de celle voulue (degrés), dans l'ordre.
DETOURS = (0, 30, -30, 60, -60, 90, -90, 125, -125)
#: Au-delà (secondes sans avancer), l'entité est bloquée : elle change de but.
STUCK_AFTER = 0.8

#: Taille par défaut d'une case de la grille de recherche de chemin (pixels).
GRID_CELL = 8.0
#: Délai minimal entre deux recherches de chemin d'une entité (secondes) ;
#: après un échec, elle attend :data:`ROUTE_RETRY` avant de réessayer.
ROUTE_INTERVAL = 0.3
ROUTE_RETRY = 1.0
#: Marge (pixels) ajoutée au demi-côté du collider pour se tenir loin des murs.
CLEARANCE_MARGIN = 0.5
#: Plateforme : profondeur sondée sous le pied de devant pour voir le vide (pixels).
LEDGE_DEPTH = 8.0
#: Couleur et espacement (pixels) des points du chemin (option de débogage ``ai``).
ROUTE_COLOR = (90, 220, 255, 220)
ROUTE_DOTS = 6.0

log = logging.getLogger(__name__)


@dataclass
class BrainState:
    """Ce que pense une entité.

    Attributes:
        entity: l'entité.
        settings: réglages du composant ``Brain``.
        home: son poste (position de départ).
        state: état courant (dictionnaire de :mod:`orvyx.runtime.brain`),
            ``None`` sans états ; ``state_time`` : secondes passées dedans ;
            ``heard`` : événements publiés depuis l'entrée dans l'état.
        mode: ``"calm"``, ``"chase"``, ``"flee"`` ou ``"return"``.
        target: point visé (``None`` : aucun).
        wait: secondes de pause restantes.
        path: points de la ronde (monde) ; ``step`` : le prochain.
        radius: demi-côté le plus court de son collider (évitement) ;
            ``clearance`` : demi-largeur et demi-hauteur de la boîte qui doit
            tenir dans une case libre pour la recherche de chemin (celles du
            collider, plus :data:`CLEARANCE_MARGIN`).
        heading: sens de marche de ``pace`` (1 : droite, -1 : gauche).
        side: vue de côté (plateforme) pendant cette image.
        route: chemin trouvé par la recherche de chemin (points du monde, pour
            le centre de l'entité), vide quand elle va tout droit ;
            ``route_goal`` : le but pour lequel il a été calculé.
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
    clearance: tuple[float, float] = (5.0, 5.0)
    offset: tuple[float, float] = (0.0, 0.0)
    state: dict | None = None
    state_time: float = 0.0
    heard: set[str] = field(default_factory=set)
    route: list[tuple[float, float]] = field(default_factory=list)
    route_goal: tuple[float, float] | None = None
    heading: float = 0.0
    side: bool = False
    _route_clock: float = 0.0
    _stuck: float = 0.0
    _last: tuple[float, float] = (0.0, 0.0)

    @property
    def state_name(self) -> str | None:
        """Nom de l'état courant (``None`` : pas d'états)."""
        return str(self.state.get("name", "")) if self.state is not None else None

    def get(self, key: str, default: Any) -> Any:
        """Réglage ``key`` de l'état courant, sinon du composant (``default``
        s'il est absent)."""
        if self.state is not None and key in ("behaviour", *fmt.SETTINGS):
            value = self.state.get(key)
            if value not in (None, ""):
                return value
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
        self._listening: set[str] = set()
        self._labels: dict[str, Any] = {}
        self._grids: dict[tuple, pathfinding.Grid] = {}
        self._water_grids: dict[tuple, pathfinding.Grid] = {}
        self._routes_owner = object()
        self._routes_drawn: tuple | None = None

    def setup(self) -> None:
        """Écoute les scènes (après le WorldManager : les cartes sont chargées) ;
        ajoute les tests ``sees_player``, ``timer`` et ``event`` aux conditions."""
        self.engine.events.subscribe("world.loaded", lambda _bounds: self._clear_grids())
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", lambda e: self.brains.pop(e.uid, None))
        self.engine.events.subscribe("entity.added", self._add)
        runner = getattr(self.engine, "actions", None)
        if runner is not None:
            for name in CHECKS:
                runner.register_check(name, getattr(self, f"_check_{name}"))

    def shutdown(self) -> None:
        """Oublie les entités."""
        self.brains.clear()
        self._clear_grids()
        self._clear_labels()

    @property
    def debug(self) -> bool:
        """L'état des IA est-il affiché (option de débogage ``ai``) ?"""
        return "ai" in getattr(self.engine, "debug", ())

    def update(self, dt: float) -> None:
        """Chaque entité change d'état si une transition le dit, décide où
        aller, puis y va."""
        for brain in list(self.brains.values()):
            if fmt.states(brain.settings):
                self._transitions(brain, dt)
            self._think(brain, dt)
        if self.debug:
            self._draw_labels()
            self._draw_routes()

    # --- API --------------------------------------------------------------

    def status(self) -> dict:
        """État des IA pour l'éditeur (voir :meth:`~orvyx.runtime.engine.Engine.status`) :
        ``{"ai": {uid: {"state": état ou "", "mode": mode}}}``."""
        return {"ai": {uid: {"state": b.state_name or "", "mode": b.mode}
                       for uid, b in self.brains.items()}}

    def brain(self, entity: EntityData | str) -> BrainState | None:
        """État de l'entité (ou de l'uid) ``entity``."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self.brains.get(uid)

    def set_state(self, entity: EntityData | str, name: str) -> bool:
        """Fait passer l'entité dans l'état ``name`` (actions de sortie, puis
        d'entrée) ; ``False`` si elle n'a pas cet état."""
        brain = self.brain(entity)
        state = fmt.find(brain.settings, name) if brain is not None else None
        if state is None:
            return False
        self._enter(brain, state)
        return True

    def grid(self, cell: float = GRID_CELL, clearance: tuple[float, float] = (0.5, 0.5),
             blockers: tuple = (), *, water: bool = False) -> pathfinding.Grid | None:
        """Grille de recherche de chemin du monde : cases de ``cell`` pixels,
        bloquées quand une boîte de demi-côtés ``clearance`` posée sur leur
        centre touche un mur (sur une carte à estrades, un mur de l'étage de
        la case), ou un des rectangles ``blockers`` (``x0, y0, x1, y1`` : les
        portes d'un autre camp). Avec ``water`` (un bateau), libres seulement
        quand la boîte est toute dans l'eau. Gardée en cache ; ``None`` sans
        physique ni carte."""
        physics = getattr(self.engine, "physics", None)
        world = getattr(self.engine, "world", None)
        bounds = world.bounds if world is not None else None
        if physics is None or bounds is None:
            return None
        hw, hh = (float(v) for v in clearance)
        extra = tuple((float(b[0]), float(b[1]), float(b[2]), float(b[3])) for b in blockers)
        key = (round(float(cell), 2), round(hw, 1), round(hh, 1), tuple(bounds),
               len(physics.map_collidables), extra, water)
        if water:                                       # l'eau ne change pas : gardée à part
            grid = self._water_grids.get(key)
            if grid is None:
                grid = self._water_grids[key] = pathfinding.Grid.build(
                    bounds, cell, lambda x, y: not physics.water_in_box(x, y, hw, hh), None)
            return grid
        grid = self._grids.get(key)
        if grid is None:
            near = [(x0 - hw, y0 - hh, x1 + hw, y1 + hh) for x0, y0, x1, y1 in physics.wall_bounds()]
            closed = [(x0 - hw, y0 - hh, x1 + hw, y1 + hh) for x0, y0, x1, y1 in extra]

            floor_of = world.floor_at if world.has_levels else None

            def blocked(x: float, y: float) -> bool:       # loin de tout mur : libre, sans requête
                if any(x0 < x < x1 and y0 < y < y1 for x0, y0, x1, y1 in closed):
                    return True
                return any(x0 <= x <= x1 and y0 <= y <= y1 for x0, y0, x1, y1 in near) \
                    and physics.wall_in_box(x, y, hw, hh,
                                            floor_of(x, y) if floor_of is not None else None)

            grid = self._grids[key] = pathfinding.Grid.build(bounds, cell, blocked, floor_of)
        return grid

    def _clear_grids(self) -> None:
        self._grids.clear()
        self._water_grids.clear()

    def forget_grids(self) -> None:
        """Oublie les grilles de recherche de chemin : un obstacle a été ajouté
        ou retiré en jeu (un bâtiment d'un jeu de stratégie)."""
        self._grids.clear()

    def find_path(self, brain: BrainState, goal: tuple[float, float]
                  ) -> list[tuple[float, float]] | None:
        """Chemin (points du monde, pour l'entité) de ``brain`` jusqu'à ``goal``
        en contournant les murs ; ``None`` sans chemin ou sans grille."""
        cell = float(brain.get("grid", GRID_CELL))
        grid = self.grid(cell, brain.clearance) if cell > 0 else None
        if grid is None:
            return None
        ox, oy = brain.offset
        points = pathfinding.find_path(grid, self._center(brain), (goal[0] + ox, goal[1] + oy))
        return None if points is None else [(x - ox, y - oy) for x, y in points]

    def export_brain(self, entity: EntityData) -> dict | None:
        """Ce que pense ``entity``, à sauvegarder : état, temps passé dedans,
        prochain point de ronde (``None`` : pas de ``Brain``)."""
        brain = self.brain(entity)
        if brain is None:
            return None
        return {"state": brain.state_name, "time": round(brain.state_time, 3),
                "step": brain.step}

    def import_brain(self, entity: EntityData, data: dict) -> bool:
        """Remet ``entity`` dans l'état d'une sauvegarde (voir :meth:`export_brain`),
        sans faire les actions d'entrée : la partie reprend là où elle était.

        Returns:
            ``False`` si l'entité n'a pas de ``Brain`` ou plus cet état.
        """
        brain = self.brain(entity)
        if brain is None or not isinstance(data, dict):
            return False
        name = data.get("state")
        if name is not None:
            state = fmt.find(brain.settings, str(name))
            if state is None:
                return False
            brain.state = state
            brain.heard.clear()
            self._set_mode(brain, "calm")
            brain.target, brain.wait, brain._stuck = None, 0.0, 0.0
            self._resolve_places(brain)
            self.engine.events.emit("ai.state", brain.entity, brain.state_name)
        try:
            brain.state_time = max(0.0, float(data.get("time", 0.0)))
        except (TypeError, ValueError):
            brain.state_time = 0.0
        step = data.get("step")
        if isinstance(step, int) and brain.path:
            brain.step = step % len(brain.path)
        brain._last = (entity.x, entity.y)
        return True

    def label(self, brain: BrainState) -> str:
        """Texte de débogage : l'état et, hors du calme, le mode ; sans états,
        ce que fait l'entité (``wander``, ``chase``…)."""
        if brain.state is not None:
            name = brain.state_name
            return name if brain.mode == "calm" else f"{name} ({brain.mode})"
        if brain.mode != "calm":
            return brain.mode
        return brain.calm if brain.behaviour in ("chase", "flee") else brain.behaviour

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

    def _side_view(self, brain: BrainState) -> bool:
        """La gravité s'applique-t-elle au corps de l'entité (vue de côté) ?"""
        physics = getattr(self.engine, "physics", None)
        if physics is None or getattr(getattr(self.engine, "world", None), "projection", None):
            return False
        body = physics.body_of(brain.entity)
        return body is not None and body.dynamic and physics.gravity_of(brain.entity) > 0.0

    def _blocked_ahead(self, brain: BrainState, direction: float, speed: float,
                       ignore: tuple = ()) -> bool:
        """En marchant à l'horizontale dans le sens ``direction`` (±1) : un mur
        ou une entité juste devant, ou (plateforme, ``ledges``) le vide sous le
        pied de devant ?"""
        physics = getattr(self.engine, "physics", None)
        if physics is None:
            return False
        cx, cy = self._center(brain)
        hw = max(1.0, brain.clearance[0] - CLEARANCE_MARGIN)
        hh = max(1.0, brain.clearance[1] - CLEARANCE_MARGIN)
        ahead = max(6.0, speed * 0.15)
        if physics.obstacle((cx + direction * (hw + 1.0), cy),
                            (cx + direction * (hw + ahead), cy), hh * 0.6,
                            ignore=(brain.entity, *ignore)) is not None:
            return True
        if not (brain.side and brain.get("ledges", True) and physics.on_ground(brain.entity)):
            return False
        foot = cx + direction * (hw + 2.0)
        return not physics.wall_in_box(foot, cy + hh + LEDGE_DEPTH / 2, 1.5, LEDGE_DEPTH / 2)

    def _pace(self, brain: BrainState, speed: float, dt: float) -> None:
        """Va et vient : tout droit, demi-tour devant un obstacle ou le vide."""
        if brain.heading == 0.0:
            entities = getattr(self.engine, "entities", None)
            actor = entities.find(brain.entity.uid) if entities is not None else None
            brain.heading = -1.0 if actor is not None and actor.facing == "left" else 1.0
        if self._blocked_ahead(brain, brain.heading, speed):
            brain.heading = -brain.heading
            if self._blocked_ahead(brain, brain.heading, speed):
                self._walk(brain, 0.0, 0.0, dt)                # coincé des deux côtés
                return
        self._walk(brain, brain.heading * speed, 0.0, dt)

    def _think(self, brain: BrainState, dt: float) -> None:
        brain.side = self._side_view(brain)
        dialog = getattr(self.engine, "dialog", None)
        if dialog is not None and dialog.active and dialog.current.entity is brain.entity:
            self._walk(brain, 0.0, 0.0, dt)                   # il écoute
            return
        actor = self._actor(brain)
        if actor is not None:
            actor.attacking = max(0.0, actor.attacking - dt)
        health = getattr(self.engine, "health", None)
        if health is not None and not health.is_dead(brain.entity) and (
                health.is_stunned(brain.entity) or health.is_winding_up(brain.entity)
                or (actor is not None and actor.attacking > 0.0)):
            self._walk(brain, 0.0, 0.0, dt)                   # sonné, ou en train de frapper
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
            if not self._fight(brain, player, dt):
                self._go(brain, (player.x, player.y), float(brain.get("run_speed", 55.0)), dt,
                         stop=CATCH, ignore=(player,))
        elif brain.mode == "flee" and player is not None:
            dx, dy = brain.entity.x - player.x, brain.entity.y - player.y
            length = math.hypot(dx, dy) or 1.0
            far = (brain.entity.x + dx / length * 64, brain.entity.y + dy / length * 64)
            self._go(brain, far, float(brain.get("run_speed", 55.0)), dt, stop=0.0, route=False)
        else:
            self._calm(brain, brain.calm if behaviour in ("chase", "flee") else behaviour, dt)

    def _fight(self, brain: BrainState, player: EntityData, dt: float) -> bool:
        """Poursuite d'une entité qui a une ``Attack`` contre le joueur : elle
        se place à côté de lui, à portée, le regarde et frappe.

        Returns:
            ``False`` si elle n'a pas d'attaque qui blesse le joueur (elle le
            poursuit alors jusqu'au contact).
        """
        entity = brain.entity
        component = entity.get_component("Attack")
        health = getattr(self.engine, "health", None)
        if component is None or health is None \
                or not hurts(str(component.props.get("target", "enemies")), player,
                             camp_of(entity)):
            return False
        props = component.props
        reach = float(props.get("range", 14.0))
        mine, theirs = collider_box(entity), collider_box(player)
        (mx, my), (tx, ty) = mine.center, theirs.center
        actor = self._actor(brain)
        sides = brain.side or (actor is not None and actor.sides)
        toward = ("right" if tx >= mx else "left") if sides \
            else facing(tx - mx, ty - my, actor.facing if actor is not None else "down")
        box = attack_box(entity, toward, reach, float(props.get("width", 16.0)))
        if box.gap(theirs) <= 0.0:                            # à portée : il frappe
            self._walk(brain, 0.0, 0.0, dt)
            self._face(brain, toward, tx - mx)
            health.attack(entity, toward)
            return True
        side = 1.0 if mx >= tx else -1.0                       # il reste de son côté
        gap = (theirs.x1 - theirs.x0) / 2 + (mine.x1 - mine.x0) / 2 + reach * 0.5
        goal = (entity.x + tx + side * gap - mx, entity.y + ty - my)
        if self._go(brain, goal, float(brain.get("run_speed", 55.0)), dt, ignore=(player,)):
            self._face(brain, "right" if tx >= mx else "left", tx - mx)
        return True

    def _face(self, brain: BrainState, direction: str, dx: float) -> None:
        """Tourne l'entité vers ``direction`` (image retournée avec ``turn``)."""
        actor = self._actor(brain)
        if actor is None:
            return
        actor.facing = direction
        if brain.get("turn", False) and actor.drawable is not None and abs(dx) > 1e-6:
            actor.drawable.set_flip(flip_x=dx < 0)

    def _actor(self, brain: BrainState):
        entities = getattr(self.engine, "entities", None)
        return entities.find(brain.entity.uid) if entities is not None else None

    def _calm(self, brain: BrainState, what: str, dt: float) -> None:
        speed = float(brain.get("speed", 30.0))
        if what == "idle":
            self._walk(brain, 0.0, 0.0, dt)
            if brain.get("look", False):
                self._look_at_player(brain)
            return
        if what == "return":
            self._go(brain, brain.home, speed, dt)
            return
        if what == "pace":
            self._pace(brain, speed, dt)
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
            self._drop_route(brain)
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
            self._drop_route(brain)
            self.engine.events.emit("ai.mode", brain.entity, mode)

    # --- états ----------------------------------------------------------------

    def _transitions(self, brain: BrainState, dt: float) -> None:
        """Entre dans l'état de départ, puis suit les transitions vraies : elles
        peuvent s'enchaîner dans la même image (une fois par état au plus)."""
        if brain.state is None:
            first = fmt.find(brain.settings, fmt.start(brain.settings) or "")
            if first is None:
                return
            self._enter(brain, first)
        else:
            brain.state_time += dt
        visited = {brain.state_name}
        while True:
            target = self._next_state(brain)
            if target is None or target.get("name") in visited:
                return
            visited.add(target.get("name"))
            self._enter(brain, target)

    def _next_state(self, brain: BrainState) -> dict | None:
        """État où mène la première transition vraie (``None`` : on reste)."""
        runner = getattr(self.engine, "actions", None)
        for transition in fmt.transitions(brain.state):
            target = fmt.find(brain.settings, str(transition.get("to", "")))
            if target is None:
                continue
            when = transition.get("when")
            if when is None or (runner is not None and runner.test(
                    when, entity=brain.entity, source=self._source(brain))):
                return target
        return None

    def _enter(self, brain: BrainState, state: dict) -> None:
        runner = getattr(self.engine, "actions", None)
        if brain.state is not None and runner is not None and brain.state.get("exit"):
            runner.run(brain.state["exit"], entity=brain.entity, source=self._source(brain))
        brain.state, brain.state_time = state, 0.0
        brain.heard.clear()
        self._set_mode(brain, "calm")
        brain.target, brain.wait, brain._stuck = None, 0.0, 0.0
        self._drop_route(brain)
        self._resolve_places(brain)
        self.engine.events.emit("ai.state", brain.entity, brain.state_name)
        if runner is not None and state.get("enter"):
            runner.run(state["enter"], entity=brain.entity, source=self._source(brain))

    @staticmethod
    def _source(brain: BrainState) -> str:
        where = f", état {brain.state_name}" if brain.state is not None else ""
        return f"IA de {brain.entity.name}{where}"

    def _check_sees_player(self, runner, cond: dict, context) -> bool:
        brain = self.brain(context.entity) if context.entity is not None else None
        if brain is None:
            return False
        distance = cond.get("distance")
        return self.sees_player(brain, None if distance is None else float(distance))

    def _check_timer(self, runner, cond: dict, context) -> bool:
        brain = self.brain(context.entity) if context.entity is not None else None
        return brain is not None and brain.state_time >= float(cond["seconds"])

    def _check_event(self, runner, cond: dict, context) -> bool:
        brain = self.brain(context.entity) if context.entity is not None else None
        return brain is not None and str(cond["event"]) in brain.heard

    def _listen(self, name: str) -> None:
        if name in self._listening:
            return
        self._listening.add(name)
        self.engine.events.subscribe(name, lambda *args, n=name: self._heard(n, args))

    def _heard(self, name: str, args: tuple) -> None:
        """Un événement attendu : noté pour les entités qu'il concerne (toutes,
        s'il ne nomme aucune entité)."""
        about = [a for a in args if isinstance(a, EntityData)]
        for brain in self.brains.values():
            if brain.state is not None and (not about or brain.entity in about):
                brain.heard.add(name)

    # --- débogage -------------------------------------------------------------

    def _draw_labels(self) -> None:
        render = getattr(self.engine, "render", None)
        camera = getattr(self.engine, "camera", None)
        if render is None or camera is None:
            return
        for uid in [u for u in self._labels if u not in self.brains]:
            self._labels.pop(uid).delete()
        for uid, brain in self.brains.items():
            x, y = camera.world_to_screen(brain.entity.x, brain.entity.y - 12) \
                if camera.projection is None else \
                camera.world_to_screen(brain.entity.x, brain.entity.y, lift=24)
            text = self.label(brain)
            widget = self._labels.get(uid)
            if widget is None:
                self._labels[uid] = render.add_text(
                    self, text, round(x), round(y), font_size=8, anchor_x="center",
                    anchor_y="bottom", color=(255, 235, 120, 255), layer=5)
            else:
                widget.set(text=text, x=round(x), y=round(y))

    def _draw_routes(self) -> None:
        """Chemins suivis, en points (option de débogage ``ai``)."""
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        routes = tuple((self._center(b), tuple((x + b.offset[0], y + b.offset[1])
                                               for x, y in b.route))
                       for b in self.brains.values() if b.route)
        if routes == self._routes_drawn:
            return
        self._routes_drawn = routes
        render.remove_owner(self._routes_owner)
        for start, points in routes:
            previous = start
            for point in points:
                length = math.hypot(point[0] - previous[0], point[1] - previous[1])
                for i in range(1, max(1, int(length // ROUTE_DOTS))):
                    t = i * ROUTE_DOTS / length
                    render.add_dot(self._routes_owner, previous[0] + (point[0] - previous[0]) * t,
                                   previous[1] + (point[1] - previous[1]) * t, 1.5, ROUTE_COLOR,
                                   layer=5)
                render.add_dot(self._routes_owner, point[0], point[1], 3.0, ROUTE_COLOR, layer=5)
                previous = point

    def _clear_labels(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
            render.remove_owner(self._routes_owner)
        self._labels.clear()
        self._routes_drawn = None

    # --- déplacement ----------------------------------------------------------

    def _go(self, brain: BrainState, goal: tuple[float, float], speed: float, dt: float, *,
            stop: float = ARRIVE, ignore: tuple = (), route: bool = True) -> bool:
        """Va vers ``goal`` ; ``True`` si on y est (à ``stop`` près). Avec
        ``route``, contourne les murs par la recherche de chemin."""
        entity = brain.entity
        if brain.side:
            return self._go_side(brain, goal, speed, dt, stop=stop, ignore=ignore)
        distance = math.hypot(goal[0] - entity.x, goal[1] - entity.y)
        if distance <= max(stop, ARRIVE):
            self._drop_route(brain)
            self._walk(brain, 0.0, 0.0, dt)
            return True
        aim = self._waypoint(brain, goal, dt) if route else goal
        dx, dy = aim[0] - entity.x, aim[1] - entity.y
        distance = math.hypot(dx, dy)
        if distance < 1e-6:
            self._walk(brain, 0.0, 0.0, dt)
            return False
        direction = self._steer(brain, dx / distance, dy / distance, speed, ignore)
        if direction is None:                                 # tout est bloqué
            brain._stuck += dt
            self._walk(brain, 0.0, 0.0, dt)
            return False
        step = min(speed, distance / dt) if dt > 0 else speed
        self._walk(brain, direction[0] * step, direction[1] * step, dt)
        return False

    def _go_side(self, brain: BrainState, goal: tuple[float, float], speed: float,
                 dt: float, *, stop: float, ignore: tuple) -> bool:
        """Vue de côté : va vers l'abscisse de ``goal``, au sol ; ``True`` si on y est."""
        dx = goal[0] - brain.entity.x
        if abs(dx) <= max(stop, ARRIVE):
            self._walk(brain, 0.0, 0.0, dt)
            return True
        direction = 1.0 if dx > 0 else -1.0
        if self._blocked_ahead(brain, direction, speed, ignore):
            brain._stuck += dt
            self._walk(brain, 0.0, 0.0, dt)
            return False
        step = min(speed, abs(dx) / dt) if dt > 0 else speed
        self._walk(brain, direction * step, 0.0, dt)
        return False

    def _waypoint(self, brain: BrainState, goal: tuple[float, float],
                  dt: float) -> tuple[float, float]:
        """Point vers lequel marcher pour atteindre ``goal`` : ``goal`` lui-même
        quand la voie est libre, sinon le prochain point du chemin."""
        brain._route_clock -= dt
        cell = float(brain.get("grid", GRID_CELL))
        physics = getattr(self.engine, "physics", None)
        if cell <= 0 or physics is None:
            return goal
        moved = brain.route_goal is None or math.hypot(
            goal[0] - brain.route_goal[0], goal[1] - brain.route_goal[1]) > 2 * cell
        if brain._stuck > STUCK_AFTER / 2 and brain.route:
            moved = True                                      # coincé sur le chemin : on le refait
        if brain._route_clock <= 0.0 and (moved or not brain.route):
            brain._route_clock = ROUTE_INTERVAL
            ox, oy = brain.offset
            if physics.obstacle(self._center(brain), (goal[0] + ox, goal[1] + oy),
                                brain.radius * 0.8, kinds=(KIND_WALL,)) is None:
                brain.route, brain.route_goal = [], (goal[0], goal[1])   # tout droit
            else:
                found = self.find_path(brain, goal)
                brain.route = found or []
                brain.route_goal = (goal[0], goal[1])
                if found is None:
                    brain._route_clock = ROUTE_RETRY         # pas de chemin : l'évitement
        x, y = brain.entity.x, brain.entity.y
        reach = max(ARRIVE, cell * 0.5)
        while brain.route and math.hypot(brain.route[0][0] - x, brain.route[0][1] - y) <= reach:
            brain.route.pop(0)
        if not brain.route:
            return goal
        if len(brain.route) == 1:
            return goal                                        # le dernier point : le but
        return brain.route[0]

    @staticmethod
    def _drop_route(brain: BrainState) -> None:
        brain.route, brain.route_goal, brain._route_clock = [], None, 0.0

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
        """Vitesse ``(vx, vy)`` (pixels par seconde, ralentie ou accélérée par
        les effets) ; animation et direction."""
        entity = brain.entity
        factor = speed_factor(self.engine, entity)
        vx, vy = vx * factor, vy * factor
        moving = (vx, vy) != (0.0, 0.0)
        physics = getattr(self.engine, "physics", None)
        if brain.side:
            vy = 0.0                                           # la gravité s'en charge
            driven = physics.set_run(entity, vx)
        else:
            driven = physics is not None and physics.set_velocity(entity, vx, vy)
        if not driven:
            if moving:
                translate(entity, vx * dt, vy * dt)
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        if actor is not None:
            actor.moving = moving
            if moving:
                actor.facing = facing(vx, vy, actor.facing, actor.sides)
            sx = self._screen_dx(vx, vy)
            if brain.get("turn", False) and actor.drawable is not None and abs(sx) > 1e-6:
                actor.drawable.set_flip(flip_x=sx < 0)        # image tournée vers la droite
            animation = getattr(self.engine, "animation", None)
            if animation is not None:
                clip = entities.action_clip(actor, "walk" if moving else "idle")
                animation.play(entity, clip, actor.facing,
                               motion=(vx, vy) if moving else None)
        position = (entity.x, entity.y)
        if moving and math.hypot(position[0] - brain._last[0],
                                 position[1] - brain._last[1]) < 0.05 * max(1.0, dt * 60):
            brain._stuck += dt
        elif moving:
            brain._stuck = 0.0
        brain._last = position

    def _look_at_player(self, brain: BrainState) -> None:
        player = self._player()
        if player is None or not self.sees_player(brain):
            return
        dx, dy = player.x - brain.entity.x, player.y - brain.entity.y
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(brain.entity.uid) if entities is not None else None
        if actor is None or (dx, dy) == (0.0, 0.0):
            return
        actor.facing = facing(dx, dy, actor.facing, actor.sides)
        sx = self._screen_dx(dx, dy)
        if brain.get("turn", False) and actor.drawable is not None and abs(sx) > 1e-6:
            actor.drawable.set_flip(flip_x=sx < 0)
        animation = getattr(self.engine, "animation", None)
        if animation is not None:
            animation.play(brain.entity, "idle", actor.facing, motion=(dx, dy))

    def _screen_dx(self, dx: float, dy: float) -> float:
        """Part horizontale à l'écran d'un déplacement du monde (projeté en isométrique)."""
        projection = getattr(getattr(self.engine, "world", None), "projection", None)
        return projection.screen_vector(dx, dy)[0] if projection is not None else dx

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
        return world.find_object(name) if world is not None else None

    def _path(self, name: str) -> list[tuple[float, float]]:
        """Points d'une ronde (voir :meth:`~.world.WorldManager.path_points`)."""
        world = getattr(self.engine, "world", None)
        return world.path_points(name) if world is not None else []

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.brains.clear()
        self._clear_labels()
        for entity in scene.all_entities():
            self._add(entity)
        for brain in self.brains.values():                    # grilles prêtes avant de jouer
            cell = float(brain.get("grid", GRID_CELL))
            if cell > 0:
                self.grid(cell, brain.clearance)

    def _add(self, entity: EntityData) -> None:
        """Cerveau de ``entity`` (rien sans composant ``Brain``)."""
        component = entity.get_component("Brain")
        if component is None or entity.uid in self.brains:
            return
        brain = BrainState(entity, component.props, (entity.x, entity.y),
                           _last=(entity.x, entity.y))
        size = collider_size(entity)
        if size is not None:
            brain.radius, brain.clearance, brain.offset = size
        self._resolve_places(brain)
        for name in fmt.events(component.props):
            self._listen(name)
        self.brains[entity.uid] = brain

    def _resolve_places(self, brain: BrainState) -> None:
        """Zone d'errance et ronde (celles de l'état courant) ; la ronde reprend
        au point le plus proche."""
        zone = str(brain.get("zone", ""))
        brain.zone = self._map_object(zone) if zone else None
        brain.path = self._path(str(brain.get("path", "")))
        if brain.path:
            x, y = brain.entity.x, brain.entity.y
            brain.step = min(range(len(brain.path)), key=lambda i: math.hypot(
                brain.path[i][0] - x, brain.path[i][1] - y))


def collider_size(entity: EntityData) -> tuple[float, tuple[float, float], tuple[float, float]] | None:
    """``(rayon, dégagement, décalage)`` du collider de ``entity`` pour la
    recherche de chemin (voir :class:`BrainState`) ; ``None`` sans collider."""
    box = entity.get_component("BoxCollider")
    if box is not None:
        w, h = float(box.props.get("width", 16)), float(box.props.get("height", 16))
        return (max(2.0, min(w, h) / 2), (w / 2 + CLEARANCE_MARGIN, h / 2 + CLEARANCE_MARGIN),
                (float(box.props.get("offset_x", 0)), float(box.props.get("offset_y", 0))))
    circle = entity.get_component("CircleCollider")
    if circle is not None:
        radius = max(2.0, float(circle.props.get("radius", 8)))
        return radius, (radius + CLEARANCE_MARGIN,) * 2, (0.0, 0.0)
    return None
