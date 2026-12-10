"""WorldManager : construit le monde à partir des cartes de TileMapEd.

Chaque entité de la scène qui porte un composant ``TilemapRenderer`` visible
apporte une carte (``.tmj`` ou ``.omap``), posée comme dans ScenEd : coin
haut-gauche sur la position de l'entité, à l'échelle de son Transform, tournée
de sa rotation (degrés, sens horaire) autour de ce coin. Les tuiles retournées
ou tournées dans Tiled (bits hauts du GID) le sont aussi dans le jeu.

Le manager calcule l'emplacement de chaque tuile (:class:`TileDraw`) sans
toucher à OpenGL, puis les confie au RenderManager s'il y en a un.

**Cartes isométriques** (orientation ``isometric`` de Tiled, voir
:mod:`orvyx.core.isometric`) : le monde est l'espace de la carte (une case
fait ``tile_height`` × ``tile_height`` pixels, comme les objets dans Tiled) ;
physique, zones, IA et chemins y restent. Seul l'affichage est projeté :
:attr:`WorldManager.projection` est donnée au rendu et à la caméra. Les
tuiles sont dessinées en losanges ; le premier calque de tuiles est le sol,
les suivants (arbres, murs : des tuiles plus hautes qu'une case) sont **triés
avec les entités** selon leur profondeur. La propriété de calque ``trier``
(ou ``sort``) le règle à la main. Une tuile triée qui passe devant un joueur
et le cache **s'estompe** (:data:`FADE_OPACITY`), puis revient quand il en
sort ; la propriété de calque ``estomper`` (ou ``fade``) à faux l'en empêche.

**Objets tuiles** (voir :mod:`orvyx.core.tile_objects`) : les images de
tuiles posées dans les calques d'objets sont dessinées aussi. En orthogonal,
à la place de leur calque, de haut en bas ; en isométrique, triées avec les
entités selon leur **emprise au sol** : la profondeur du point de l'emprise
le plus proche d'un personnage qu'elles recouvrent dit qui passe devant.
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core.isometric import IsoProjection, is_isometric
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tile_objects import footprint, nearest_point
from orvyx.core.tilemap import (
    ImageLayer, ObjectLayer, TileLayer, TilemapDocument, TilemapObject, property_items, split_gid,
)
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

Rect = tuple[float, float, float, float]

#: Ordre de dessin du premier calque de carte ; chaque calque suivant +1.
WORLD_LAYER_BASE = 0
#: Propriétés d'un calque de tuiles isométrique : trié avec les entités ou non.
SORT_KEYS = ("trier", "sort")
#: Propriétés d'un calque trié : estompé devant le joueur ou non.
FADE_KEYS = ("estomper", "fade")
#: Opacité (part de celle du calque) d'une tuile qui cache un joueur.
FADE_OPACITY = 0.4
#: Vitesse du fondu, en opacité par seconde.
FADE_SPEED = 4.0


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
        projected: ``x`` et ``y`` sont dans le monde (projetés à l'affichage
            en isométrique) ; ``False`` : déjà à l'écran (tuiles isométriques).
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
    projected: bool = True
    #: Tuile triée qui s'estompe quand elle cache un joueur (isométrique).
    fades: bool = False
    #: Objet tuile isométrique : son emprise au sol dans le monde (tri).
    footprint: Rect | None = None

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
        projection: projection de l'écran (carte isométrique), ``None`` sinon.
    """

    entity: EntityData
    path: Path
    document: TilemapDocument
    bounds: Rect
    object_layers: list[ObjectLayer] = field(default_factory=list)
    origin: tuple[float, float] = (0.0, 0.0)
    scale: tuple[float, float] = (1.0, 1.0)
    rotation: float = 0.0
    projection: IsoProjection | None = None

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
        projection: projection de l'affichage si la scène a une carte
            isométrique (la première), ``None`` sinon.
    """

    name = "world"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.maps: list[LoadedMap] = []
        self.draws: list[TileDraw] = []
        self.projection: IsoProjection | None = None
        #: Tuiles qui peuvent s'estomper : (image, opacité du calque).
        self.faders: list[tuple[object, float]] = []
        #: Objets tuiles isométriques : (image, emprise dans le monde, ordre par défaut).
        self.footprints: list[tuple[object, Rect, int]] = []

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
        self.faders.clear()
        self.footprints.clear()
        self.projection = None
        if render is not None:
            render.projection = None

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
            if loaded.projection is not None and self.projection is None:
                self.projection = loaded.projection
            layer = self._build_draws(loaded, layer)
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.projection = self.projection
            for draw in self.draws:
                drawable = render.add_image(
                    self, draw.image, draw.x, draw.y, region=draw.region,
                    size=(draw.width, draw.height), layer=draw.layer, opacity=draw.opacity,
                    anchor="center" if draw.centered else "topleft", projected=draw.projected)
                if draw.centered:
                    drawable.set_style(rotation=draw.rotation)
                    drawable.set_flip(draw.flip_x, draw.flip_y)
                if draw.fades:
                    self.faders.append((drawable, draw.opacity))
                if draw.footprint is not None:
                    self.footprints.append((drawable, draw.footprint, draw.layer))
        self.engine.events.emit("world.loaded", self.bounds)

    # --- tuiles estompées ---------------------------------------------------

    def update(self, dt: float) -> None:
        """Trie les objets tuiles avec les personnages, estompe les tuiles
        triées qui cachent un joueur (isométrique)."""
        if self.footprints:
            self._sort_footprints()
        if not self.faders:
            return
        players = [_rect(actor.drawable) for actor in self._players()]
        step = FADE_SPEED * max(0.0, dt)
        for drawable, base in self.faders:
            hides = any(_overlaps(_rect(drawable), rect) and drawable.layer > layer
                        for rect, layer in players)
            goal = base * FADE_OPACITY if hides else base
            if abs(drawable.opacity - goal) > 1e-6:
                value = (min(goal, drawable.opacity + step) if goal > drawable.opacity
                         else max(goal, drawable.opacity - step))
                drawable.set_style(opacity=value)

    def _sort_footprints(self) -> None:
        """Ordre de chaque objet tuile face au personnage qu'il recouvre à
        l'écran : celui du point de son emprise le plus proche de ses pieds."""
        from orvyx.runtime.sprites import sorted_layer

        entities = getattr(self.engine, "entities", None)
        actors = [(_rect(a.drawable)[0], a.entity) for a in
                  sorted(entities.actors if entities is not None else (),
                         key=lambda a: a.kind != "player")      # le joueur d'abord
                  if a.drawable is not None]
        depth = self.projection.depth
        for drawable, rect, default in self.footprints:
            order = default
            box = _rect(drawable)
            for screen, entity in actors:
                if not _overlaps(box, screen):
                    continue
                px, py = float(entity.x), float(entity.y)
                mine, theirs = depth(*nearest_point(rect, px, py)), depth(px, py)
                order, actor = sorted_layer(mine), sorted_layer(theirs)
                if mine > theirs:
                    order = max(order, actor + 1)
                elif mine < theirs:
                    order = min(order, actor - 1)
                break
            if drawable.layer != order:
                drawable.set_layer(order)

    def _players(self) -> list:
        entities = getattr(self.engine, "entities", None)
        return [a for a in (entities.players if entities is not None else ())
                if a.drawable is not None]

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
        if is_isometric(document.orientation):
            if loaded.rotation:
                log.warning("Carte isométrique tournée (%s) : rotation ignorée", path)
                loaded.rotation = 0.0
            loaded.projection = IsoProjection(float(document.tile_width),
                                              float(document.tile_height))
            w, h = loaded.projection.map_size(document.width, document.height)
        corners = [loaded.to_world(x, y) for x, y in ((0, 0), (w, 0), (w, h), (0, h))]
        x0, y0 = min(c[0] for c in corners), min(c[1] for c in corners)
        x1, y1 = max(c[0] for c in corners), max(c[1] for c in corners)
        loaded.bounds = (x0, y0, x1 - x0, y1 - y0)
        return loaded

    def _build_draws(self, loaded: LoadedMap, layer: int) -> int:
        """Ajoute les images de ``loaded`` à :attr:`draws` ; renvoie le prochain ordre."""
        if loaded.projection is not None:
            return self._build_iso_draws(loaded, layer)
        doc, folder = loaded.document, loaded.path.parent
        tw, th = doc.tile_width, doc.tile_height
        for lay in doc.layers:
            if not lay.visible:
                continue
            if isinstance(lay, ObjectLayer):
                if self._object_draws(loaded, lay, layer):
                    layer += 1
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

    def _build_iso_draws(self, loaded: LoadedMap, layer: int) -> int:
        """Tuiles d'une carte isométrique, en losanges, déjà projetées (voir
        :meth:`_build_draws`). Les calques triés prennent la profondeur du
        centre de leur case, comme les entités celle de leurs pieds."""
        from orvyx.runtime.sprites import sorted_layer

        doc, folder, iso = loaded.document, loaded.path.parent, loaded.projection
        sx, sy = loaded.scale
        ox, oy = iso.to_screen(*loaded.origin)
        first_tiles = True
        for lay in doc.layers:
            if not lay.visible:
                continue
            if isinstance(lay, ObjectLayer):
                self._object_draws(loaded, lay, layer)
                continue
            opacity = max(0.0, min(1.0, float(lay.opacity)))
            offset = (float(lay.offset_x) * sx, float(lay.offset_y) * sy)
            if isinstance(lay, TileLayer):
                sort = _sorted(lay, default=not first_tiles)
                first_tiles = False
                for ty in range(lay.height):
                    for tx in range(lay.width):
                        raw = lay.get(tx, ty)
                        tileset = doc.tileset_for_gid(raw) if raw else None
                        if tileset is None:
                            continue
                        _, flip = split_gid(raw)
                        region = tileset.tile_rect(tileset.gid_to_local(raw))
                        angle, flip_x, flip_y = flip.as_rotation()
                        x, y, w, h = iso.tile_image_rect(tx, ty, region[2], region[3])
                        x, y, w, h = ox + x * sx + offset[0], oy + y * sy + offset[1], w * sx, h * sy
                        order = layer
                        fades = sort and _flag(lay, FADE_KEYS, True)
                        if sort:
                            cx, cy = loaded.to_world((tx + 0.5) * iso.tile_height,
                                                     (ty + 0.5) * iso.tile_height)
                            order = sorted_layer(iso.depth(cx, cy))
                        image = self.engine.resources.resolve(tileset.image, folder)
                        if angle or flip_x or flip_y:
                            self.draws.append(TileDraw(image, region, x + w / 2, y + h / 2, w, h,
                                                       order, opacity, angle, flip_x, flip_y,
                                                       projected=False, fades=fades))
                        else:
                            self.draws.append(TileDraw(image, region, x, y, w, h, order, opacity,
                                                       projected=False, fades=fades))
            elif isinstance(lay, ImageLayer) and lay.image:
                image_path = self.engine.resources.resolve(lay.image, folder)
                image = self.engine.resources.image(image_path)
                if image is None:
                    continue
                self.draws.append(TileDraw(image_path, None, ox + offset[0], oy + offset[1],
                                           image.width * sx, image.height * sy, layer, opacity,
                                           projected=False))
            layer += 1
        return layer

    def _object_draws(self, loaded: LoadedMap, lay: ObjectLayer, layer: int) -> int:
        """Images des objets tuiles du calque ``lay`` ; renvoie leur nombre.

        En orthogonal, elles prennent l'ordre ``layer``, de haut en bas ; en
        isométrique, la profondeur du centre de leur emprise (puis :meth:`update`
        les trie face aux personnages)."""
        from orvyx.runtime.sprites import sorted_layer

        doc, folder, iso = loaded.document, loaded.path.parent, loaded.projection
        opacity = max(0.0, min(1.0, float(lay.opacity)))
        fades = _flag(lay, FADE_KEYS, True)
        count = 0
        for obj in sorted((o for o in lay.objects if o.gid and o.visible), key=lambda o: o.y):
            tileset = doc.tileset_for_gid(obj.gid)
            if tileset is None:
                continue
            _, flip = split_gid(obj.gid)
            region = tileset.tile_rect(tileset.gid_to_local(obj.gid))
            angle, flip_x, flip_y = flip.as_rotation()
            image = self.engine.resources.resolve(tileset.image, folder)
            w, h = float(obj.width) or region[2], float(obj.height) or region[3]
            count += 1
            if iso is None:
                self.draws.append(self._place(loaded, image, region, float(obj.x),
                                              float(obj.y) - h, w, h, layer,
                                              opacity, angle, flip_x, flip_y))
                continue
            sx, sy = loaded.scale
            ax, ay = iso.to_screen(*loaded.to_world(float(obj.x), float(obj.y)))
            w, h = w * sx, h * sy
            fx, fy, fw, fh = footprint(doc, obj)
            (x0, y0), (x1, y1) = loaded.to_world(fx, fy), loaded.to_world(fx + fw, fy + fh)
            rect = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            order = sorted_layer(iso.depth(rect[0] + rect[2] / 2, rect[1] + rect[3] / 2))
            centered = bool(angle or flip_x or flip_y)
            self.draws.append(TileDraw(
                image, region, ax if centered else ax - w / 2, ay - h / 2 if centered else ay - h,
                w, h, order, opacity, angle, flip_x, flip_y, projected=False, fades=fades,
                footprint=rect))
        return count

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


def _rect(drawable) -> tuple[Rect, int]:
    """Rectangle à l'écran d'une image (et son ordre de dessin)."""
    cx, cy = drawable.screen_position()
    w, h = abs(drawable.width), abs(drawable.height)
    if drawable.anchor != "center":
        cx, cy = cx + w / 2, cy + h / 2
    return (cx - w / 2, cy - h / 2, w, h), drawable.layer


def _overlaps(a: tuple[Rect, int], b: Rect) -> bool:
    (ax, ay, aw, ah), _ = a
    bx, by, bw, bh = b
    return ax < bx + bw and bx < ax + aw and ay < by + bh and by < ay + ah


def _sorted(layer: TileLayer, default: bool) -> bool:
    """Calque trié avec les entités ? Sa propriété ``trier`` / ``sort``, sinon ``default``."""
    return _flag(layer, SORT_KEYS, default)


def _flag(layer, keys: tuple[str, ...], default: bool) -> bool:
    """Propriété booléenne ``keys`` du calque, sinon ``default``."""
    for name, value in property_items(layer.properties):
        if str(name).strip().lower() in keys:
            if isinstance(value, str):
                return value.strip().lower() in ("1", "true", "oui", "vrai", "yes")
            return bool(value)
    return default


def _scale(entity: EntityData) -> tuple[float, float]:
    transform = entity.get_component("Transform")
    if transform is None:
        return 1.0, 1.0
    return (float(transform.props.get("scale_x", 1.0)),
            float(transform.props.get("scale_y", 1.0)))


def _rotation(entity: EntityData) -> float:
    transform = entity.get_component("Transform")
    return float(transform.props.get("rotation", 0.0)) % 360 if transform is not None else 0.0
