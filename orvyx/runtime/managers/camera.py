"""CameraManager : position, zoom, suivi, tremblement et limites de la vue.

Logique pure : le RenderManager applique :attr:`CameraManager.view_position`
et :attr:`CameraManager.zoom` à la caméra pyglet au moment de dessiner.
Coordonnées du monde, comme dans l'éditeur : y vers le bas.

**Suivi** : la vue rejoint sa cible avec un amorti (``smoothing`` du
composant ``Camera`` : en secondes, le temps pour faire environ 63 % du
chemin ; 0 : tout de suite). Dans la **zone morte** (``dead_zone_width`` ×
``dead_zone_height`` pixels du monde, au centre de la vue), la cible bouge
sans que la vue la suive. Le but est gardé dans les limites de la carte
avant l'amorti : la vue ne traîne pas au bord. Au chargement d'une scène,
à l'arrivée par une porte et à la reprise d'une partie, la vue se place
d'un coup sur la cible (pendant le fondu, voir :mod:`.transition`).

**Secousses** : :meth:`CameraManager.shake`, l'action ``camera_shake``
(``intensity`` en pixels, ``duration`` en secondes), et une secousse de
``hit_shake`` pixels quand le joueur est touché (0 : aucune). Les limites
de la carte sont respectées, sauf sur un axe où la carte est plus petite
que la vue.

**Défilement automatique** (shoot'em up) : avec ``scroll_x`` / ``scroll_y``
(pixels par seconde) sur la caméra principale, la vue avance seule, sans
suivre personne, jusqu'au bord de la carte ; elle publie alors
``"camera.scroll_end"`` (une fois) et fait les actions ``on_scroll_end`` de
la caméra (le niveau suivant). L'action ``scroll`` change la vitesse
en jeu (0 : la vue s'arrête, pour un boss). :attr:`CameraManager.scroll_velocity`
donne la vitesse réelle de la vue pendant la dernière image : un joueur qui
« reste dans l'écran » (``PlayerController.on_screen``) est emporté avec elle.
:meth:`CameraManager.view_rect` et :meth:`CameraManager.on_screen` disent ce
qui est visible (les tirs automatiques et les ennemis qui attendent la vue
s'en servent).

**Vue libre** (jeu de stratégie) : avec ``free``, la vue ne suit personne ;
les directions (``move_*`` : flèches, stick) la déplacent, ainsi que la souris
posée à moins de :data:`EDGE` pixels d'un bord de la fenêtre, à ``pan_speed``
pixels de l'écran par seconde. La molette zoome et dézoome
(:data:`WHEEL_STEP` par cran) autour du point sous la souris, entre
:data:`WHEEL_RANGE` fois le zoom réglé sur la caméra.
:meth:`CameraManager.center_on` la place sur un point (minicarte, groupe
d'unités rappelé).

**Isométrique** : la caméra travaille dans l'espace **affiché** (projeté, voir
:mod:`orvyx.core.isometric`) : sa cible (une position du monde) est projetée,
ses limites sont le rectangle qui contient le losange de la carte, sa zone
morte est en pixels de l'écran. :meth:`CameraManager.world_to_screen` et
:meth:`CameraManager.screen_to_world` passent par la projection.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager

Point = tuple[float, float]
Rect = tuple[float, float, float, float]

DEFAULT_BACKGROUND = "#000000"

#: Durée d'une secousse quand le joueur est touché (secondes).
HIT_SHAKE_TIME = 0.25
#: Secousse de l'action ``camera_shake`` sans réglages.
DEFAULT_SHAKE = (4.0, 0.3)
#: Vue libre : la souris à moins de ces pixels d'un bord de la fenêtre la fait défiler.
EDGE = 6.0


def parse_color(value: str, default: str = DEFAULT_BACKGROUND) -> tuple[int, int, int]:
    """``"#rrggbb"`` en ``(r, g, b)`` ; ``default`` si la valeur est invalide."""
    for text in (value, default):
        text = (text or "").strip().lstrip("#")
        if len(text) == 6:
            try:
                return int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
            except ValueError:
                pass
    return 0, 0, 0


#: Molette (vue libre) : facteur de zoom par cran.
WHEEL_STEP = 1.15
#: Molette : zoom permis, en fois le zoom réglé sur la caméra (bornes).
WHEEL_RANGE = (0.5, 2.0)


class CameraManager(Manager):
    """Caméra 2D du jeu.

    Au chargement d'une scène, reprend la caméra principale (composant
    ``Camera`` marqué « Main camera », sinon la première) : position, zoom
    et couleur de fond (sinon celle de la scène). La vue suit ensuite cette
    entité ; si elle est une sous-entité du joueur, elle suit le joueur.

    Événements écoutés : ``"scene.loaded"``, ``"world.loaded"`` (limites de la
    carte : la vue n'en sort pas ; publié à chaque scène, ``None`` sans carte).

    Attributes:
        position: centre visé de la vue, en coordonnées du monde.
        zoom: facteur d'agrandissement (3 : un pixel du monde = 3 pixels écran).
        background: couleur de fond ``(r, g, b)``.
        bounds: ``(x, y, largeur, hauteur)`` hors desquels la vue ne va pas,
            ou ``None``.
        smoothing: amorti du suivi, en secondes (0 : la vue colle à la cible).
        dead_zone: ``(largeur, hauteur)`` de la zone morte, en pixels du monde.
        hit_shake: secousse (pixels) quand le joueur est touché, 0 : aucune.
        projection: projection de l'affichage (carte isométrique), ``None`` sinon ;
            :attr:`position` et :attr:`bounds` sont alors dans l'espace affiché.
        scroll: vitesse du défilement automatique ``(x, y)``, en pixels par
            seconde ; ``(0, 0)`` : la vue suit sa cible.
        scroll_velocity: vitesse réelle de la vue pendant la dernière image
            (nulle au bout de la carte, ou sans défilement).
    """

    name = "camera"
    pausable = True
    MIN_ZOOM = 0.1
    MAX_ZOOM = 10.0

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.position: Point = (0.0, 0.0)
        self._zoom = 1.0
        #: Zoom réglé sur la caméra de la scène (la molette zoome autour).
        self.base_zoom = 1.0
        self.background = parse_color(DEFAULT_BACKGROUND)
        self.bounds: Rect | None = None
        self.projection = None
        self._target: Callable[[], Point] | None = None
        self._shake_intensity = 0.0
        self._shake_duration = 0.0
        self._shake_left = 0.0
        self._shake_offset: Point = (0.0, 0.0)
        self.random = random.Random()
        self.smoothing = 0.0
        self.dead_zone: Point = (0.0, 0.0)
        self.hit_shake = 0.0
        self.scroll: Point = (0.0, 0.0)
        self.scroll_velocity: Point = (0.0, 0.0)
        self._scroll_ended = False
        self._main: EntityData | None = None
        #: Vue libre (voir le module) et sa vitesse, en pixels de l'écran par seconde.
        self.free = False
        self.minimap = self.fog = False
        self.pan_speed = 480.0

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """S'abonne au chargement des scènes et des cartes."""
        self.position = (self.engine.project.width / 2, self.engine.project.height / 2)
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("world.loaded", self._on_world_loaded)
        self.engine.events.subscribe("level.changed", lambda *_: self.snap())
        self.engine.events.subscribe("game.loaded", lambda *_: self.snap())
        self.engine.events.subscribe("health.hit", self._on_hit)

    def update(self, dt: float) -> None:
        """Suit la cible (zone morte, limites, amorti), ou défile, et fait
        décroître le tremblement."""
        if self.scrolling:
            self._scroll(dt)
        elif self.free:
            self._wheel()
            self._pan(dt)
        elif self._target is not None:
            goal = self._goal()
            if self.smoothing <= 0 or dt <= 0:
                self.position = goal
            else:
                k = 1.0 - math.exp(-dt / self.smoothing)
                x, y = self.position
                self.position = (x + (goal[0] - x) * k, y + (goal[1] - y) * k)
        if self._shake_left > 0.0:
            self._shake_left = max(0.0, self._shake_left - dt)
            amplitude = self._shake_intensity * self._shake_left / self._shake_duration
            self._shake_offset = (self.random.uniform(-amplitude, amplitude),
                                  self.random.uniform(-amplitude, amplitude))
        else:
            self._shake_offset = (0.0, 0.0)

    # --- API --------------------------------------------------------------

    @property
    def zoom(self) -> float:
        """Facteur d'agrandissement, borné à [:attr:`MIN_ZOOM`, :attr:`MAX_ZOOM`]."""
        return self._zoom

    @zoom.setter
    def zoom(self, value: float) -> None:
        self._zoom = max(self.MIN_ZOOM, min(self.MAX_ZOOM, float(value)))

    def follow(self, target: Callable[[], Point] | None) -> None:
        """Centre la vue sur ``target()`` (un point du monde) à chaque image
        (``None`` : arrête)."""
        self._target = target

    def export_state(self) -> dict | None:
        """Position d'une vue libre (voir :mod:`.saves`) ; ``None`` sinon : la
        vue suit sa cible, elle la retrouve d'elle-même."""
        if not self.free:
            return None
        return {"position": list(self.position)}

    def import_state(self, state: dict) -> None:
        """Remet la vue libre où elle était."""
        position = state.get("position")
        if self.free and position:
            self.position = self._clamped((float(position[0]), float(position[1])))

    def center_on(self, x: float, y: float) -> None:
        """Place la vue sur le point ``(x, y)`` du monde, tout de suite (elle
        cesse de suivre sa cible)."""
        self.follow(None)
        self.position = self._clamped(self.display(float(x), float(y)))

    def pan_direction(self) -> Point:
        """Direction où va la vue libre : les directions du joueur, plus la
        souris posée au bord de la fenêtre (``(0, 0)`` : elle ne bouge pas)."""
        inp = getattr(self.engine, "input", None)
        if inp is None:
            return 0.0, 0.0
        dx, dy = inp.axis()
        if inp.mouse is not None:
            mx, my = inp.mouse
            width, height = self.engine.view_size
            dx += (mx >= width - EDGE) - (mx <= EDGE)
            dy += (my >= height - EDGE) - (my <= EDGE)
        length = math.hypot(dx, dy)
        return (dx / length, dy / length) if length > 1.0 else (dx, dy)

    def display(self, x: float, y: float) -> Point:
        """Point du monde → point affiché (projeté en isométrique)."""
        return self.projection.to_screen(x, y) if self.projection is not None else (x, y)

    def snap(self) -> None:
        """Place la vue sur sa cible tout de suite, sans amorti."""
        if self._target is not None and not self.scrolling:
            target = self.display(*map(float, self._target()))
            self.position = self._clamped(target)

    @property
    def scrolling(self) -> bool:
        """La vue défile-t-elle toute seule (voir :attr:`scroll`) ?"""
        return self.scroll != (0.0, 0.0)

    def set_scroll(self, x: float, y: float = 0.0) -> None:
        """Règle le défilement automatique (pixels par seconde) ; ``(0, 0)``
        l'arrête : la vue reste où elle est (elle ne revient pas à sa cible)."""
        self.scroll = (float(x), float(y))
        self._scroll_ended = False
        if not self.scrolling:
            self.scroll_velocity = (0.0, 0.0)
            self.position = self._clamped(self.position)
            self.follow(None)

    def view_rect(self) -> Rect:
        """Rectangle visible ``(x, y, largeur, hauteur)`` dans le monde, sans
        le tremblement (orthogonal : en isométrique, dans l'espace affiché)."""
        vw, vh = self.view_size()
        x, y = self._clamped(self.position)
        return x - vw / 2, y - vh / 2, vw, vh

    def on_screen(self, x: float, y: float, margin: float = 0.0) -> bool:
        """Le point du monde ``(x, y)`` est-il dans la vue, agrandie de
        ``margin`` pixels de chaque côté ?"""
        left, top, width, height = self.view_rect()
        x, y = self.display(x, y)
        return (left - margin <= x <= left + width + margin
                and top - margin <= y <= top + height + margin)

    def shake(self, intensity: float, duration: float) -> None:
        """Fait trembler la vue.

        Args:
            intensity: décalage maximal au départ, en pixels du monde.
            duration: durée en secondes ; l'amplitude décroît jusqu'à zéro.
        """
        if duration <= 0 or intensity <= 0:
            return
        self._shake_intensity = float(intensity)
        self._shake_duration = self._shake_left = float(duration)

    @property
    def shaking(self) -> bool:
        """Un tremblement est-il en cours ?"""
        return self._shake_left > 0.0

    def view_size(self) -> Point:
        """Taille de la zone visible, en pixels du monde."""
        width, height = self.engine.view_size
        return width / self._zoom, height / self._zoom

    @property
    def view_position(self) -> Point:
        """Centre réellement affiché : :attr:`position` gardée dans
        :attr:`bounds` (centrée si la carte est plus petite que la vue),
        plus le tremblement."""
        x, y = self.position
        sx, sy = self._shake_offset
        if self.bounds is None:
            return x + sx, y + sy
        vw, vh = self.view_size()
        bx, by, bw, bh = self.bounds
        return _clamp_axis(x, bx, bw, vw, sx), _clamp_axis(y, by, bh, vh, sy)

    def screen_to_world(self, sx: float, sy: float, lift: float = 0.0) -> Point:
        """Point de la fenêtre (origine en bas à gauche, comme pyglet) vers le monde.

        Args:
            lift: hauteur du sol visé, en pixels du monde affiché (le dessus
                d'une estrade, voir :mod:`orvyx.core.levels`).
        """
        width, height = self.engine.view_size
        cx, cy = self.view_position
        x, y = cx + (sx - width / 2) / self._zoom, cy - (sy - height / 2) / self._zoom + lift
        return self.projection.to_map(x, y) if self.projection is not None else (x, y)

    def world_to_screen(self, x: float, y: float, lift: float = 0.0) -> Point:
        """Point du monde vers l'écran de l'interface (pixels, origine en haut à
        gauche, y vers le bas : voir :class:`~.render.Widget`).

        Args:
            lift: pixels du monde affiché au-dessus du point (le haut d'une
                image posée sur ses pieds, en isométrique).
        """
        width, height = self.engine.view_size
        cx, cy = self.view_position
        x, y = self.display(x, y)
        return width / 2 + (x - cx) * self._zoom, height / 2 + (y - lift - cy) * self._zoom

    # --- suivi ------------------------------------------------------------

    def _scroll(self, dt: float) -> None:
        """Avance la vue de :attr:`scroll`, sans sortir des limites ; publie
        ``"camera.scroll_end"`` quand elle ne peut plus avancer."""
        if dt <= 0.0:
            return
        old = self._clamped(self.position)
        new = self._clamped((old[0] + self.scroll[0] * dt, old[1] + self.scroll[1] * dt))
        self.position = new
        self.scroll_velocity = ((new[0] - old[0]) / dt, (new[1] - old[1]) / dt)
        stuck = abs(new[0] - old[0]) < 1e-6 and abs(new[1] - old[1]) < 1e-6
        if stuck and not self._scroll_ended:
            self._scroll_ended = True
            self.engine.events.emit("camera.scroll_end")
            actions = _camera_props(self._main).get("on_scroll_end") if self._main else None
            runner = getattr(self.engine, "actions", None)
            if actions and runner is not None:
                runner.run(actions, entity=self._main, source="fin du défilement")

    def _wheel(self) -> None:
        """Vue libre : la molette zoome ; le point sous la souris ne bouge pas."""
        inp = getattr(self.engine, "input", None)
        notches = float(getattr(inp, "wheel", 0.0) or 0.0) if inp is not None else 0.0
        if not notches:
            return
        lo, hi = (self.base_zoom * k for k in WHEEL_RANGE)
        zoom = max(lo, min(hi, self._zoom * WHEEL_STEP ** notches))
        if abs(zoom - self._zoom) < 1e-9:
            return
        width, height = self.engine.view_size
        mx, my = inp.mouse if inp.mouse is not None else (width / 2, height / 2)
        cx, cy = self._clamped(self.position)
        px, py = cx + (mx - width / 2) / self._zoom, cy + (my - height / 2) / self._zoom
        self.zoom = zoom
        self.position = self._clamped((px - (mx - width / 2) / self._zoom,
                                       py - (my - height / 2) / self._zoom))

    def _pan(self, dt: float) -> None:
        """Vue libre : avance dans :meth:`pan_direction`, sans sortir des limites."""
        dx, dy = self.pan_direction()
        if (dx, dy) == (0.0, 0.0) or dt <= 0.0:
            return
        step = self.pan_speed / self._zoom * dt
        x, y = self._clamped(self.position)
        self.position = self._clamped((x + dx * step, y + dy * step))

    def _clamped(self, point: Point) -> Point:
        """``point`` gardé dans les limites de la carte (centre de la vue)."""
        if self.bounds is None:
            return point
        vw, vh = self.view_size()
        bx, by, bw, bh = self.bounds
        return _clamp_axis(point[0], bx, bw, vw), _clamp_axis(point[1], by, bh, vh)

    def _goal(self) -> Point:
        """Où la vue doit aller : la cible, moins la zone morte, dans les limites."""
        tx, ty = self.display(*map(float, self._target()))
        x, y = self._clamped(self.position)
        half_w, half_h = self.dead_zone[0] / 2, self.dead_zone[1] / 2
        gx = tx - half_w if tx > x + half_w else tx + half_w if tx < x - half_w else x
        gy = ty - half_h if ty > y + half_h else ty + half_h if ty < y - half_h else y
        return self._clamped((gx, gy))

    # --- événements -------------------------------------------------------

    def _on_hit(self, entity, _amount=None, _source=None) -> None:
        if self.hit_shake > 0 and isinstance(entity, EntityData) and roles.is_player(entity):
            self.shake(self.hit_shake, HIT_SHAKE_TIME)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        # Pas de remise à zéro de bounds : le WorldManager, abonné avant,
        # a peut-être déjà publié celles de la nouvelle scène.
        self.follow(None)
        self._shake_left, self._shake_offset = 0.0, (0.0, 0.0)
        self.scroll, self.scroll_velocity, self._scroll_ended = (0.0, 0.0), (0.0, 0.0), False
        self._main = None
        self.free = False
        self.minimap = self.fog = False
        cameras = [e for e in scene.all_entities() if e.has_component("Camera")]
        main = next((e for e in cameras if _camera_props(e).get("is_main")), None)
        main = main or (cameras[0] if cameras else None)
        if main is None:
            self.position = (scene.width / 2, scene.height / 2)
            if self.projection is not None and self.bounds is not None:
                bx, by, bw, bh = self.bounds            # le milieu de la carte
                self.position = (bx + bw / 2, by + bh / 2)
            self.zoom = self.base_zoom = 1.0
            self.background = parse_color(scene.bg_color)
            self.smoothing, self.dead_zone, self.hit_shake = 0.0, (0.0, 0.0), 0.0
            return
        self._main = main
        props = _camera_props(main)
        self.smoothing = max(0.0, _number(props, "smoothing"))
        self.dead_zone = (max(0.0, _number(props, "dead_zone_width")),
                          max(0.0, _number(props, "dead_zone_height")))
        self.hit_shake = max(0.0, _number(props, "hit_shake"))
        self.position = self.display(main.x, main.y)
        # La caméra suit son entité : sous-entité du joueur, elle le suit.
        self.follow(lambda: (main.x, main.y))
        self.zoom = float(props.get("zoom", 1.0))
        self.base_zoom = self.zoom
        self.background = parse_color(str(props.get("bg_color", "")), scene.bg_color)
        self.scroll = (_number(props, "scroll_x"), _number(props, "scroll_y"))
        self.free = bool(props.get("free", False))
        self.pan_speed = max(0.0, _number(props, "pan_speed"))
        self.minimap = bool(props.get("minimap", False))
        self.fog = bool(props.get("fog", False))
        if self.free:
            self.follow(None)                   # elle part de là et ne suit personne

    def _on_world_loaded(self, bounds: Rect | None) -> None:
        world = getattr(self.engine, "world", None)
        self.projection = getattr(world, "projection", None)
        if self.projection is not None and bounds is not None:
            bounds = world.display_bounds or self.projection.screen_bounds(bounds)
        top = 0.0
        if bounds is not None and world is not None and world.has_levels:
            top = world.floor_lifts()[0][1]              # la plus haute estrade dépasse en haut
        if bounds is not None and world is not None:
            top = max(top, getattr(world, "relief_top", 0.0))   # une colline aussi
        if top:
            bx, by, bw, bh = bounds
            bounds = (bx, by - top, bw, bh + top)
        self.bounds = bounds


def _camera_props(entity: EntityData) -> dict:
    component = entity.get_component("Camera")
    return component.props if component else {}


def _number(props: dict, key: str) -> float:
    """Réglage numérique du composant ``Camera`` (sa valeur par défaut s'il
    est absent ou invalide : les anciennes scènes ne l'ont pas)."""
    try:
        return float(props.get(key, ComponentData.make("Camera").props[key]))
    except (TypeError, ValueError):
        return float(ComponentData.make("Camera").props[key])


def _clamp_axis(center: float, start: float, length: float, view: float,
                offset: float = 0.0) -> float:
    """Garde une vue de largeur ``view`` dans ``[start, start + length]``,
    décalée de ``offset`` (secousse) : sur un axe où la carte est plus petite
    que la vue, la vue est centrée et la secousse reste visible."""
    if view >= length:
        return start + length / 2 + offset
    return max(start + view / 2, min(start + length - view / 2, center + offset))
