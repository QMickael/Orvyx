"""WorldManager : construit le monde à partir des cartes de TileMapEd.

Chaque entité de la scène qui porte un composant ``TilemapRenderer`` visible
apporte une carte (``.tmj`` ou ``.omap``), posée comme dans ScenEd : coin
haut-gauche sur la position de l'entité, à l'échelle de son Transform, tournée
de sa rotation (degrés, sens horaire) autour de ce coin. Les tuiles retournées
ou tournées dans Tiled (bits hauts du GID) le sont aussi dans le jeu.

Le manager calcule l'emplacement de chaque tuile (:class:`TileDraw`) sans
toucher à OpenGL, puis les confie au RenderManager s'il y en a un.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import (
    ImageLayer, ObjectLayer, TileLayer, TilemapDocument, TilemapObject, split_gid,
)
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

Rect = tuple[float, float, float, float]

#: Ordre de dessin du premier calque de carte ; chaque calque suivant +1.
WORLD_LAYER_BASE = 0


@dataclass
class TileDraw:
    """Une image à dessiner : une tuile, ou l'image d'un calque image.

    Attributes:
        image: fichier de l'image source (jeu de tuiles ou image).
        region: ``(x, y, largeur, hauteur)`` dans l'image, origine en haut
            à gauche ; ``None`` pour l'image entière.
        x: bord gauche dans le monde.
        y: bord haut dans le monde (y vers le bas).
        width: largeur dans le monde (échelle comprise).
        height: hauteur dans le monde (échelle comprise).
        layer: ordre de dessin.
        opacity: opacité du calque, de 0 à 1.
        rotation: degrés, sens horaire, autour du centre (carte tournée,
            tuile tournée dans Tiled). Si ``rotation``, ``flip_x`` ou
            ``flip_y`` est donné, ``x`` et ``y`` sont le **centre** de l'image.
        flip_x: image retournée de gauche à droite (avant la rotation).
        flip_y: image retournée de haut en bas (avant la rotation).
    """

    image: Path
    region: tuple[int, int, int, int] | None
    x: float
    y: float
    width: float
    height: float
    layer: int
    opacity: float = 1.0
    rotation: float = 0.0
    flip_x: bool = False
    flip_y: bool = False

    @property
    def centered(self) -> bool:
        """``x``, ``y`` sont-ils le centre de l'image (et non son coin haut-gauche) ?"""
        return bool(self.rotation or self.flip_x or self.flip_y)


@dataclass
class LoadedMap:
    """Une carte chargée dans le monde.

    Attributes:
        entity: entité de la scène qui porte la carte.
        path: fichier de la carte.
        document: la carte.
        bounds: ``(x, y, largeur, hauteur)`` dans le monde : le rectangle qui
            contient la carte (tournée ou non).
        object_layers: calques d'objets (collisions, événements), pour les
            managers suivants.
        origin: coin haut-gauche de la carte dans le monde (position de l'entité).
        scale: échelle ``(x, y)`` du Transform.
        rotation: degrés, sens horaire, autour de :attr:`origin`.
    """

    entity: EntityData
    path: Path
    document: TilemapDocument
    bounds: Rect
    object_layers: list[ObjectLayer] = field(default_factory=list)
    origin: tuple[float, float] = (0.0, 0.0)
    scale: tuple[float, float] = (1.0, 1.0)
    rotation: float = 0.0

    def to_world(self, x: float, y: float) -> tuple[float, float]:
        """Point ``(x, y)`` de la carte (pixels de la carte) → point du monde."""
        sx, sy = self.scale
        px, py = x * sx, y * sy
        if self.rotation:
            a = math.radians(self.rotation)
            cos, sin = math.cos(a), math.sin(a)
            px, py = px * cos - py * sin, px * sin + py * cos
        return self.origin[0] + px, self.origin[1] + py

    def object_center(self, obj: TilemapObject) -> tuple[float, float]:
        """Centre de ``obj`` dans le monde (un point : sa position). Comme
        Tiled, l'objet tourne autour de son coin ``(x, y)``."""
        dx, dy = float(obj.width) / 2, float(obj.height) / 2
        if obj.rotation:
            a = math.radians(float(obj.rotation))
            dx, dy = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
        return self.to_world(float(obj.x) + dx, float(obj.y) + dy)


class WorldManager(Manager):
    """Cartes de la scène courante.

    Événements :

    - écoute ``"scene.loaded"`` : reconstruit le monde ;
    - publie ``"world.loaded"`` (bounds) : rectangle couvrant toutes les
      cartes, ``None`` s'il n'y en a pas.

    Attributes:
        maps: cartes chargées, dans l'ordre de la scène.
        draws: images à dessiner, dans l'ordre de dessin.
    """

    name = "world"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.maps: list[LoadedMap] = []
        self.draws: list[TileDraw] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)

    def shutdown(self) -> None:
        """Vide le monde."""
        self.clear()

    def clear(self) -> None:
        """Retire les cartes et leurs images du rendu."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self.maps.clear()
        self.draws.clear()

    @property
    def bounds(self) -> Rect | None:
        """Rectangle couvrant toutes les cartes, ``None`` sans carte."""
        if not self.maps:
            return None
        x0 = min(m.bounds[0] for m in self.maps)
        y0 = min(m.bounds[1] for m in self.maps)
        x1 = max(m.bounds[0] + m.bounds[2] for m in self.maps)
        y1 = max(m.bounds[1] + m.bounds[3] for m in self.maps)
        return x0, y0, x1 - x0, y1 - y0

    # --- construction -----------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        layer = WORLD_LAYER_BASE
        for entity in scene.all_entities():
            loaded = self._load_map(entity)
            if loaded is None:
                continue
            self.maps.append(loaded)
            layer = self._build_draws(loaded, layer)
        render = getattr(self.engine, "render", None)
        if render is not None:
            for draw in self.draws:
                drawable = render.add_image(
                    self, draw.image, draw.x, draw.y, region=draw.region,
                    size=(draw.width, draw.height), layer=draw.layer, opacity=draw.opacity,
                    anchor="center" if draw.centered else "topleft")
                if draw.centered:
                    drawable.set_style(rotation=draw.rotation)
                    drawable.set_flip(draw.flip_x, draw.flip_y)
        self.engine.events.emit("world.loaded", self.bounds)

    def _load_map(self, entity: EntityData) -> LoadedMap | None:
        component = entity.get_component("TilemapRenderer")
        if component is None or not entity.visible or not component.props.get("visible", True):
            return None
        asset = str(component.props.get("asset", "") or "")
        if not asset:
            return None
        path = self.engine.resources.resolve(asset)
        try:
            document = TilemapDocument.load_file(path)
        except Exception as e:  # noqa: BLE001 — une carte abîmée ne doit pas arrêter le jeu
            log.warning("Carte illisible (%s) : %s", path, e)
            return None
        objects = [lay for lay in document.layers if isinstance(lay, ObjectLayer)]
        loaded = LoadedMap(entity, path, document, (entity.x, entity.y, 0.0, 0.0), objects,
                           origin=(float(entity.x), float(entity.y)), scale=_scale(entity),
                           rotation=_rotation(entity))
        w, h = document.pixel_width, document.pixel_height
        corners = [loaded.to_world(x, y) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]
        x0, y0 = min(c[0] for c in corners), min(c[1] for c in corners)
        x1, y1 = max(c[0] for c in corners), max(c[1] for c in corners)
        loaded.bounds = (x0, y0, x1 - x0, y1 - y0)
        return loaded

    def _build_draws(self, loaded: LoadedMap, layer: int) -> int:
        """Ajoute les images de ``loaded`` à :attr:`draws` ; renvoie le prochain ordre."""
        doc, folder = loaded.document, loaded.path.parent
        tw, th = doc.tile_width, doc.tile_height
        for lay in doc.layers:
            if not lay.visible or isinstance(lay, ObjectLayer):
                continue
            opacity = max(0.0, min(1.0, float(lay.opacity)))
            if isinstance(lay, TileLayer):
                for ty in range(lay.height):
                    for tx in range(lay.width):
                        raw = lay.get(tx, ty)
                        tileset = doc.tileset_for_gid(raw) if raw else None
                        if tileset is None:
                            continue
                        _, flip = split_gid(raw)
                        region = tileset.tile_rect(tileset.gid_to_local(raw))
                        angle, flip_x, flip_y = flip.as_rotation()
                        self.draws.append(self._place(
                            loaded, self.engine.resources.resolve(tileset.image, folder), region,
                            lay.offset_x + tx * tw, lay.offset_y + ty * th, region[2], region[3],
                            layer, opacity, angle, flip_x, flip_y))
            elif isinstance(lay, ImageLayer) and lay.image:
                image_path = self.engine.resources.resolve(lay.image, folder)
                image = self.engine.resources.image(image_path)
                if image is None:
                    continue
                self.draws.append(self._place(loaded, image_path, None, lay.offset_x,
                                              lay.offset_y, image.width, image.height,
                                              layer, opacity))
            layer += 1
        return layer

    @staticmethod
    def _place(loaded: LoadedMap, image: Path, region, x: float, y: float, w: float, h: float,
               layer: int, opacity: float, angle: float = 0.0, flip_x: bool = False,
               flip_y: bool = False) -> TileDraw:
        """Image de ``w`` × ``h`` pixels de carte, coin haut-gauche en ``(x, y)`` de la carte."""
        sx, sy = loaded.scale
        if not (loaded.rotation or angle or flip_x or flip_y):
            ox, oy = loaded.origin
            return TileDraw(image, region, ox + x * sx, oy + y * sy, w * sx, h * sy,
                            layer, opacity)
        cx, cy = loaded.to_world(x + w / 2, y + h / 2)
        # Un quart de tour échange les axes : l'échelle de la carte aussi.
        width, height = (w * sy, h * sx) if angle % 180 else (w * sx, h * sy)
        return TileDraw(image, region, cx, cy, width, height, layer, opacity,
                        rotation=(loaded.rotation + angle) % 360, flip_x=flip_x, flip_y=flip_y)


def _scale(entity: EntityData) -> tuple[float, float]:
    transform = entity.get_component("Transform")
    if transform is None:
        return 1.0, 1.0
    return (float(transform.props.get("scale_x", 1.0)),
            float(transform.props.get("scale_y", 1.0)))


def _rotation(entity: EntityData) -> float:
    transform = entity.get_component("Transform")
    return float(transform.props.get("rotation", 0.0)) % 360 if transform is not None else 0.0
