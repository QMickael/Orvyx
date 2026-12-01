"""CameraManager : position, zoom, suivi, tremblement et limites de la vue.

Logique pure : le RenderManager applique :attr:`CameraManager.view_position`
et :attr:`CameraManager.zoom` à la caméra pyglet au moment de dessiner.
Coordonnées du monde, comme dans l'éditeur : y vers le bas.
"""

from __future__ import annotations

import random
from collections.abc import Callable

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager

Point = tuple[float, float]
Rect = tuple[float, float, float, float]

DEFAULT_BACKGROUND = "#000000"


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
    """

    name = "camera"
    pausable = True
    MIN_ZOOM = 0.1
    MAX_ZOOM = 10.0

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.position: Point = (0.0, 0.0)
        self._zoom = 1.0
        self.background = parse_color(DEFAULT_BACKGROUND)
        self.bounds: Rect | None = None
        self._target: Callable[[], Point] | None = None
        self._shake_intensity = 0.0
        self._shake_duration = 0.0
        self._shake_left = 0.0
        self._shake_offset: Point = (0.0, 0.0)
        self.random = random.Random()

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """S'abonne au chargement des scènes et des cartes."""
        self.position = (self.engine.project.width / 2, self.engine.project.height / 2)
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("world.loaded", self._on_world_loaded)

    def update(self, dt: float) -> None:
        """Suit la cible et fait décroître le tremblement."""
        if self._target is not None:
            self.position = tuple(map(float, self._target()))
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
        """Centre la vue sur ``target()`` à chaque image (``None`` : arrête)."""
        self._target = target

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
        if self.bounds is not None:
            vw, vh = self.view_size()
            bx, by, bw, bh = self.bounds
            x = _clamp_axis(x, bx, bw, vw)
            y = _clamp_axis(y, by, bh, vh)
        return x + self._shake_offset[0], y + self._shake_offset[1]

    def screen_to_world(self, sx: float, sy: float) -> Point:
        """Point de la fenêtre (origine en bas à gauche, comme pyglet) vers le monde."""
        width, height = self.engine.view_size
        cx, cy = self.view_position
        return cx + (sx - width / 2) / self._zoom, cy - (sy - height / 2) / self._zoom

    def world_to_screen(self, x: float, y: float) -> Point:
        """Point du monde vers l'écran de l'interface (pixels, origine en haut à
        gauche, y vers le bas : voir :class:`~.render.Widget`)."""
        width, height = self.engine.view_size
        cx, cy = self.view_position
        return width / 2 + (x - cx) * self._zoom, height / 2 + (y - cy) * self._zoom

    # --- événements -------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        # Pas de remise à zéro de bounds : le WorldManager, abonné avant,
        # a peut-être déjà publié celles de la nouvelle scène.
        self.follow(None)
        cameras = [e for e in scene.all_entities() if e.has_component("Camera")]
        main = next((e for e in cameras if _camera_props(e).get("is_main")), None)
        main = main or (cameras[0] if cameras else None)
        if main is None:
            self.position = (scene.width / 2, scene.height / 2)
            self.zoom = 1.0
            self.background = parse_color(scene.bg_color)
            return
        props = _camera_props(main)
        self.position = (main.x, main.y)
        # La caméra suit son entité : sous-entité du joueur, elle le suit.
        self.follow(lambda: (main.x, main.y))
        self.zoom = float(props.get("zoom", 1.0))
        self.background = parse_color(str(props.get("bg_color", "")), scene.bg_color)

    def _on_world_loaded(self, bounds: Rect | None) -> None:
        self.bounds = bounds


def _camera_props(entity: EntityData) -> dict:
    component = entity.get_component("Camera")
    return component.props if component else {}


def _clamp_axis(center: float, start: float, length: float, view: float) -> float:
    """Garde une vue de largeur ``view`` dans ``[start, start + length]``."""
    if view >= length:
        return start + length / 2
    return max(start + view / 2, min(start + length - view / 2, center))
