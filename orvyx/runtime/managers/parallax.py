"""ParallaxManager : fonds (et premiers plans) en parallaxe.

Une entité avec un composant ``Parallax`` est un calque d'image qui défile
moins vite (ou plus vite) que le monde quand la caméra bouge : un ciel fixe,
des montagnes lentes, des collines plus rapides. Le calcul du placement est
dans :mod:`orvyx.core.parallax` (partagé avec l'aperçu de ScenEd).

Réglages du composant :

=====================  =========================================================
``asset``              image du calque
``factor_x/factor_y``  part du déplacement de la caméra suivie : 0 (le calque
                       reste fixe à l'écran : un ciel), 0,5 (deux fois plus
                       lent que le monde), 1 (comme le monde), plus de 1 (un
                       premier plan qui passe plus vite)
``repeat_x/repeat_y``  l'image se répète pour couvrir toute la vue, sans fente
``offset_x/offset_y``  décalage ajouté à la position de l'entité
``speed_x/speed_y``    défilement continu, en pixels par seconde (des nuages)
``depth``              ordre des calques : plus grand, plus loin derrière
``front``              devant la scène (feuillage au premier plan)
``opacity``            de 0 à 1
=====================  =========================================================

Les calques de fond sont dessinés derrière la carte, ceux de devant
par-dessus les sprites (mais sous les particules « au premier plan » et
l'interface).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core import parallax as calc
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import ANCHOR_TOPLEFT, Drawable

log = logging.getLogger(__name__)

#: Ordre de dessin des calques de fond : derrière la carte (calques 0 et plus).
BACK_LAYER_BASE = -1000
#: Ordre de dessin des calques de devant : par-dessus les sprites, sous les
#: particules « au premier plan ».
FRONT_LAYER_BASE = 900_000


@dataclass
class ParallaxLayer:
    """Un calque en cours.

    Attributes:
        entity: l'entité qui le porte.
        image: fichier de l'image.
        width: largeur d'une copie de l'image, dans le monde.
        height: hauteur d'une copie.
        drift: décalage accumulé par le défilement continu ``(x, y)``.
        tiles: copies de l'image dessinées.
    """

    entity: EntityData
    image: Path
    width: float
    height: float
    drift: list[float] = field(default_factory=lambda: [0.0, 0.0])
    tiles: list[Drawable] = field(default_factory=list)

    @property
    def props(self) -> dict:
        """Réglages du composant, lus sans erreur (voir :func:`calc.layer_props`)."""
        return calc.layer_props(self.entity.get_component("Parallax").props)

    @property
    def order(self) -> int:
        """Ordre de dessin : derrière la carte, ou devant la scène."""
        props = self.props
        return (FRONT_LAYER_BASE if props["front"] else BACK_LAYER_BASE) - props["depth"]


class ParallaxManager(Manager):
    """Calques en parallaxe de la scène, placés à chaque image d'après la caméra.

    Attributes:
        layers: calques de la scène courante, du plus loin au plus près.
    """

    name = "parallax"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.layers: list[ParallaxLayer] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes et au retrait des entités."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)

    def shutdown(self) -> None:
        """Retire les calques."""
        self.clear()

    def clear(self) -> None:
        """Retire tous les calques du rendu."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self.layers.clear()

    def update(self, dt: float) -> None:
        """Fait avancer le défilement continu et replace les calques."""
        paused = getattr(self.engine, "paused", False)
        for layer in self.layers:
            if not paused:
                self._drift(layer, dt)
            self._place(layer)

    # --- chargement -------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        for entity in scene.all_entities():
            comp = entity.get_component("Parallax")
            if comp is None or not comp.props.get("asset"):
                continue
            image = self.engine.resources.resolve(comp.props["asset"])
            w, h = render.image_size(image)
            if w <= 0 or h <= 0:
                log.warning("Parallaxe « %s » : image illisible (%s)", entity.name, comp.props["asset"])
                continue
            sx, sy = _scale(entity)
            self.layers.append(ParallaxLayer(entity, image, w * sx, h * sy))
        self.layers.sort(key=lambda layer: -layer.props["depth"])   # du plus loin au plus près
        for layer in self.layers:
            self._place(layer)

    def _on_removed(self, entity: EntityData) -> None:
        for layer in [lay for lay in self.layers if lay.entity is entity]:
            for tile in layer.tiles:
                tile.delete()
            self.layers.remove(layer)

    # --- placement --------------------------------------------------------

    def _drift(self, layer: ParallaxLayer, dt: float) -> None:
        props = layer.props
        for axis, speed, size in ((0, props["speed_x"], layer.width), (1, props["speed_y"], layer.height)):
            layer.drift[axis] += speed * dt
            if size > 0:
                layer.drift[axis] = math.fmod(layer.drift[axis], size)   # reste petit

    def _view(self) -> tuple[tuple[float, float], tuple[float, float], tuple[float, float], float]:
        """``(centre, taille, coin du niveau, zoom)`` de la vue, dans le monde."""
        camera = getattr(self.engine, "camera", None)
        if camera is None:
            w, h = self.engine.view_size
            return (w / 2, h / 2), (w, h), (0.0, 0.0), 1.0
        bounds = camera.bounds
        level = (bounds[0], bounds[1]) if bounds else (0.0, 0.0)
        return camera.view_position, camera.view_size(), level, camera.zoom

    def origin(self, layer: ParallaxLayer) -> tuple[float, float]:
        """Coin haut-gauche d'une copie de l'image, dans le monde, pour la vue courante."""
        props = layer.props
        center, size, level, _ = self._view()
        anchor = (layer.entity.x + props["offset_x"] + layer.drift[0],
                  layer.entity.y + props["offset_y"] + layer.drift[1])
        return calc.layer_origin(anchor, (props["factor_x"], props["factor_y"]), center, size, level)

    def _place(self, layer: ParallaxLayer) -> None:
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        props = layer.props
        (cx, cy), (vw, vh), _, zoom = self._view()
        wanted = calc.tiles(self.origin(layer), (layer.width, layer.height),
                            (cx - vw / 2, cy - vh / 2, vw, vh),
                            (props["repeat_x"], props["repeat_y"]), zoom)
        order = layer.order
        while len(layer.tiles) < len(wanted):
            layer.tiles.append(render.add_image(self, layer.image, 0, 0, size=(layer.width, layer.height),
                                                anchor=ANCHOR_TOPLEFT, layer=order))
        while len(layer.tiles) > len(wanted):
            layer.tiles.pop().delete()
        for tile, (x, y, w, h) in zip(layer.tiles, wanted):
            tile.set_image(layer.image, None, (w, h))
            tile.move(x, y)
            tile.set_layer(order)
            if tile.opacity != props["opacity"]:
                tile.set_style(opacity=props["opacity"])


def _scale(entity: EntityData) -> tuple[float, float]:
    transform = entity.get_component("Transform")
    if transform is None:
        return 1.0, 1.0
    try:
        return (abs(float(transform.props.get("scale_x", 1.0))) or 1.0,
                abs(float(transform.props.get("scale_y", 1.0))) or 1.0)
    except (TypeError, ValueError):
        return 1.0, 1.0
