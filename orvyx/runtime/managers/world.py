"""WorldManager : construit le monde à partir des cartes de TileMapEd.

Chaque entité de la scène qui porte un composant ``TilemapRenderer`` visible
apporte une carte (``.tmj`` ou ``.omap``), posée comme dans ScenEd : coin
haut-gauche sur la position de l'entité, à l'échelle de son Transform.

Le manager calcule l'emplacement de chaque tuile (:class:`TileDraw`) sans
toucher à OpenGL, puis les confie au RenderManager s'il y en a un.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import ImageLayer, ObjectLayer, TileLayer, TilemapDocument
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
    """

    image: Path
    region: tuple[int, int, int, int] | None
    x: float
    y: float
    width: float
    height: float
    layer: int
    opacity: float = 1.0


@dataclass
class LoadedMap:
    """Une carte chargée dans le monde.

    Attributes:
        entity: entité de la scène qui porte la carte.
        path: fichier de la carte.
        document: la carte.
        bounds: ``(x, y, largeur, hauteur)`` dans le monde.
        object_layers: calques d'objets (collisions, événements), pour les
            managers suivants.
    """

    entity: EntityData
    path: Path
    document: TilemapDocument
    bounds: Rect
    object_layers: list[ObjectLayer] = field(default_factory=list)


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
                render.add_image(self, draw.image, draw.x, draw.y,
                                 region=draw.region, size=(draw.width, draw.height),
                                 layer=draw.layer, opacity=draw.opacity)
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
        sx, sy = _scale(entity)
        bounds = (entity.x, entity.y, document.pixel_width * sx, document.pixel_height * sy)
        objects = [lay for lay in document.layers if isinstance(lay, ObjectLayer)]
        return LoadedMap(entity, path, document, bounds, objects)

    def _build_draws(self, loaded: LoadedMap, layer: int) -> int:
        """Ajoute les images de ``loaded`` à :attr:`draws` ; renvoie le prochain ordre."""
        doc, folder = loaded.document, loaded.path.parent
        ox, oy = loaded.bounds[0], loaded.bounds[1]
        sx, sy = _scale(loaded.entity)
        tw, th = doc.tile_width, doc.tile_height
        for lay in doc.layers:
            if not lay.visible or isinstance(lay, ObjectLayer):
                continue
            opacity = max(0.0, min(1.0, float(lay.opacity)))
            if isinstance(lay, TileLayer):
                for ty in range(lay.height):
                    for tx in range(lay.width):
                        gid = lay.get(tx, ty)
                        tileset = doc.tileset_for_gid(gid) if gid else None
                        if tileset is None:
                            continue
                        region = tileset.tile_rect(tileset.gid_to_local(gid))
                        self.draws.append(TileDraw(
                            image=self.engine.resources.resolve(tileset.image, folder),
                            region=region,
                            x=ox + (lay.offset_x + tx * tw) * sx,
                            y=oy + (lay.offset_y + ty * th) * sy,
                            width=region[2] * sx, height=region[3] * sy,
                            layer=layer, opacity=opacity))
            elif isinstance(lay, ImageLayer) and lay.image:
                image_path = self.engine.resources.resolve(lay.image, folder)
                image = self.engine.resources.image(image_path)
                if image is None:
                    continue
                self.draws.append(TileDraw(
                    image=image_path, region=None,
                    x=ox + lay.offset_x * sx, y=oy + lay.offset_y * sy,
                    width=image.width * sx, height=image.height * sy,
                    layer=layer, opacity=opacity))
            layer += 1
        return layer


def _scale(entity: EntityData) -> tuple[float, float]:
    transform = entity.get_component("Transform")
    if transform is None:
        return 1.0, 1.0
    return (float(transform.props.get("scale_x", 1.0)),
            float(transform.props.get("scale_y", 1.0)))
