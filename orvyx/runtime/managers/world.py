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
sort (seuls ses pixels opaques comptent : le coin transparent de l'image d'une
maison ne cache personne, voir :class:`AlphaMask`) ; la propriété de calque ``estomper`` (ou ``fade``) à faux l'en empêche.

**Objets tuiles** (voir :mod:`orvyx.core.tile_objects`) : les images de
tuiles posées dans les calques d'objets sont dessinées aussi. En orthogonal,
à la place de leur calque, de haut en bas ; en isométrique, triées avec les
entités selon leur **emprise au sol** : la profondeur du point de l'emprise
le plus proche d'un personnage qu'elles recouvrent dit qui passe devant.

**Cartes décalées** (orientation ``staggered`` de Tiled, voir
:mod:`orvyx.core.staggered`) : chargées comme la carte isométrique qui les
joue (:func:`~orvyx.core.staggered.to_isometric`) ; la caméra reste dans
leur rectangle (:attr:`WorldManager.display_bounds`).

**Hauteur** (voir :mod:`orvyx.core.levels`) : sur une carte qui a des
estrades et des escaliers, le manager suit l'**étage** de chaque entité qui a
un corps (:meth:`WorldManager.floor_of`) : il change quand elle passe sur une
case d'un autre étage où elle peut aller, et la physique ne la laisse aller
que là (ses murs suivent son étage). Son image monte de la hauteur de son
niveau (:meth:`WorldManager.lift_of`) ; les tuiles des estrades et des
escaliers sont triées comme les objets tuiles, et passent derrière un
personnage qui se tient dessus.

**Relief** (voir :mod:`orvyx.core.relief`) : une carte isométrique qui a des
collines donne à la projection la hauteur de son sol (:meth:`LoadedMap.ground`) ;
tout ce qui est projeté (personnages, ombres, brouillard, lumières) monte
avec lui. Les tuiles du sol posées sur une pente sont déformées et éclairées
selon la pente (:class:`~orvyx.core.relief.TileMesh`) ; celles des calques
triés (arbres, murs) montent de la hauteur du centre de leur case.
:meth:`WorldManager.ground_level` donne le niveau du sol (bonus de hauteur
au combat).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core.isometric import (
    IsoProjection, MapGeometry, is_isometric, layer_flag, layer_sorted,
)
from orvyx.core.levels import LevelMap, is_stairs, layer_level
from orvyx.core.relief import Relief, TileMesh
from orvyx.core.solid_tiles import solidity
from orvyx.core.surfaces import ROAD, Surface, surface_cells
from orvyx.core.staggered import StaggerGrid, is_staggered, to_isometric
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tile_objects import footprint, nearest_point
from orvyx.core.tilemap import (
    ImageLayer, ObjectLayer, TileLayer, TilemapDocument, TilemapObject, split_gid,
)
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

Rect = tuple[float, float, float, float]

#: Ordre de dessin du premier calque de carte ; chaque calque suivant +1.
WORLD_LAYER_BASE = 0
#: Propriétés d'un calque trié : estompé devant le joueur ou non.
FADE_KEYS = ("estomper", "fade")
#: Opacité (part de celle du calque) d'une tuile qui cache un joueur.
FADE_OPACITY = 0.4
#: Vitesse du fondu, en opacité par seconde.
FADE_SPEED = 4.0



#: Case de référence des distances de jeu (pixels de l'espace de la carte ;
#: celle du modèle Stratégie vu de dessus) :
#: voir :attr:`WorldManager.distance_scale`.
REFERENCE_CELL = 16.0

class AlphaMask:
    """Pixels opaques d'une région d'image : une tuile ne s'estompe que si
    ce qu'elle cache est sous ses pixels opaques, pas sous ses coins
    transparents."""

    #: Alpha à partir duquel un pixel cache ce qui est derrière lui.
    THRESHOLD = 64

    def __init__(self, data: bytes, width: int, height: int, region=None) -> None:
        self.data, self.width = data, width
        self.region = region or (0, 0, width, height)

    @classmethod
    def of(cls, image, region=None) -> AlphaMask | None:
        """Le masque de ``region`` de ``image`` (``ImageData``) ; ``None`` si illisible."""
        try:
            data = image.get_bytes("RGBA", -image.width * 4)   # lignes de haut en bas
        except Exception:  # noqa: BLE001 — sans masque, le rectangle de l'image compte
            return None
        return cls(data, image.width, image.height, region)

    def opaque(self, u: float, v: float) -> bool:
        """Le point ``(u, v)`` de la région (0 à 1, depuis le coin haut-gauche) est-il opaque ?"""
        rx, ry, rw, rh = self.region
        if not (0.0 <= u < 1.0 and 0.0 <= v < 1.0):
            return False
        x, y = rx + min(rw - 1, int(u * rw)), ry + min(rh - 1, int(v * rh))
        index = (y * self.width + x) * 4 + 3
        return index < len(self.data) and self.data[index] >= self.THRESHOLD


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
    #: Étage de la tuile (sol d'une estrade, escalier) : un personnage qui s'y
    #: tient passe devant (voir :mod:`orvyx.core.levels`).
    floor: int = 0
    #: Tuile du sol sur une pente (relief) : son maillage déformé, à l'écran.
    mesh: TileMesh | None = None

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
        levels: estrades et escaliers de la carte, ``None`` si elle n'en a pas.
        screen_rect: carte décalée : son rectangle à l'écran (pixels du monde
            affiché), ``None`` sinon.
        surfaces: surfaces des cases ``(i, j)`` qui en ont (voir
            :mod:`orvyx.core.surfaces`).
        cell_size: taille d'une case dans l'espace de la carte.
        relief: collines de la carte isométrique, ``None`` si elle est plate.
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
    levels: LevelMap | None = None
    screen_rect: Rect | None = None
    surfaces: dict[tuple[int, int], Surface] = field(default_factory=dict)
    cell_size: tuple[float, float] = (1.0, 1.0)
    relief: Relief | None = None

    def ground(self, x: float, y: float) -> float:
        """Hauteur à l'écran (pixels du monde affiché) du sol au point du monde
        ``(x, y)`` (0 sans relief)."""
        if self.relief is None:
            return 0.0
        return self.relief.height(*self.to_map(x, y)) * self.scale[1]

    def to_world(self, x: float, y: float) -> tuple[float, float]:
        """Point ``(x, y)`` de la carte (pixels de la carte) → point du monde."""
        sx, sy = self.scale
        px, py = x * sx, y * sy
        if self.rotation:
            a = math.radians(self.rotation)
            cos, sin = math.cos(a), math.sin(a)
            px, py = px * cos - py * sin, px * sin + py * cos
        return self.origin[0] + px, self.origin[1] + py

    def to_map(self, x: float, y: float) -> tuple[float, float]:
        """Point du monde → point de la carte (inverse de :meth:`to_world`)."""
        px, py = x - self.origin[0], y - self.origin[1]
        if self.rotation:
            a = math.radians(-self.rotation)
            cos, sin = math.cos(a), math.sin(a)
            px, py = px * cos - py * sin, px * sin + py * cos
        sx, sy = self.scale
        return px / (sx or 1.0), py / (sy or 1.0)

    def contains(self, x: float, y: float) -> bool:
        """Le point du monde ``(x, y)`` est-il sur la carte ?"""
        bx, by, bw, bh = self.bounds
        return bx <= x < bx + bw and by <= y < by + bh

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
        #: Tuiles qui peuvent s'estomper : (image, opacité du calque, étage).
        self.faders: list[tuple[object, float, int]] = []
        #: Masque d'opacité des tuiles estompables (``id`` de leur image → masque, retournée).
        self.fade_masks: dict[int, tuple[AlphaMask, bool, bool]] = {}
        self._masks: dict[tuple, AlphaMask | None] = {}
        #: Objets tuiles isométriques : (image, emprise dans le monde, ordre par défaut, étage).
        self.footprints: list[tuple[object, Rect, int, int]] = []
        #: Étage de chaque entité qui a un corps, par uid (cartes à estrades).
        self.floors: dict[str, int] = {}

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
        self.fade_masks.clear()
        self.footprints.clear()
        self.floors.clear()
        self.projection = None
        if render is not None:
            render.projection = None

    @property
    def distance_scale(self) -> float:
        """Échelle des distances de jeu (recherche de ressources, place des
        bâtiments de l'IA…) : la case de la première carte, en fois
        :data:`REFERENCE_CELL`, jamais moins de 1. Une carte aux cases deux
        fois plus grandes double ces distances."""
        if not self.maps:
            return 1.0
        return max(1.0, max(self.maps[0].cell_size) / REFERENCE_CELL)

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
                if draw.mesh is not None:
                    render.add_mesh(self, draw.image, draw.mesh, region=draw.region,
                                    layer=draw.layer, opacity=draw.opacity,
                                    flip_x=draw.flip_x, flip_y=draw.flip_y)
                    continue
                drawable = render.add_image(
                    self, draw.image, draw.x, draw.y, region=draw.region,
                    size=(draw.width, draw.height), layer=draw.layer, opacity=draw.opacity,
                    anchor="center" if draw.centered else "topleft", projected=draw.projected)
                if draw.centered:
                    drawable.set_style(rotation=draw.rotation)
                    drawable.set_flip(draw.flip_x, draw.flip_y)
                if draw.fades:
                    self.faders.append((drawable, draw.opacity, draw.floor))
                    mask = None if draw.rotation else self._mask(draw.image, draw.region)
                    if mask is not None:
                        self.fade_masks[id(drawable)] = (mask, draw.flip_x, draw.flip_y)
                if draw.footprint is not None:
                    self.footprints.append((drawable, draw.footprint, draw.layer, draw.floor))
        self.engine.events.emit("world.loaded", self.bounds)

    @property
    def display_bounds(self) -> Rect | None:
        """Rectangle affiché qui contient les cartes (pixels du monde affiché :
        projeté en isométrique ; le rectangle d'une carte décalée), ``None``
        sans carte."""
        rects = []
        for loaded in self.maps:
            if loaded.screen_rect is not None:
                rects.append(loaded.screen_rect)
            elif self.projection is not None:
                rects.append(self.projection.screen_bounds(loaded.bounds))
            else:
                rects.append(loaded.bounds)
        if not rects:
            return None
        x0, y0 = min(r[0] for r in rects), min(r[1] for r in rects)
        x1, y1 = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        return x0, y0, x1 - x0, y1 - y0

    # --- hauteur -------------------------------------------------------------

    def ground_level(self, x: float, y: float) -> float:
        """Niveau du relief (fractionnaire : fondu entre les coins) du sol au
        point du monde ``(x, y)`` ; 0 hors des cartes à collines."""
        for loaded in self.maps:
            if loaded.relief is not None and loaded.contains(x, y):
                return loaded.relief.height(*loaded.to_map(x, y)) / loaded.relief.step
        return 0.0

    @property
    def relief_top(self) -> float:
        """Hauteur à l'écran du plus haut sommet des cartes (pixels du monde affiché)."""
        return max((m.relief.top * m.relief.step * m.scale[1] for m in self.maps
                    if m.relief is not None), default=0.0)

    @property
    def has_levels(self) -> bool:
        """Une carte de la scène a-t-elle des estrades ou des escaliers ?"""
        return any(m.levels is not None for m in self.maps)

    def levels_at(self, x: float, y: float) -> tuple[LoadedMap, LevelMap] | None:
        """Carte à estrades sous le point du monde ``(x, y)``, et ses étages."""
        for loaded in self.maps:
            if loaded.levels is not None and loaded.contains(x, y):
                return loaded, loaded.levels
        return None

    def floor_at(self, x: float, y: float) -> int:
        """Étage de la case sous le point du monde ``(x, y)`` (0 hors des estrades)."""
        found = self.levels_at(x, y)
        if found is None:
            return 0
        loaded, levels = found
        return levels.floor_at(*loaded.to_map(x, y))

    def floor_of(self, entity: EntityData) -> int:
        """Étage de ``entity`` : celui où elle est montée, sinon celui de sa case."""
        floor = self.floors.get(entity.uid)
        if floor is None:
            floor = self.floors[entity.uid] = self.floor_at(entity.x, entity.y)
        return floor

    def lift_of(self, entity: EntityData) -> float:
        """Hauteur à l'écran de l'image de ``entity`` (pixels du monde affiché)."""
        found = self.levels_at(entity.x, entity.y)
        if found is None:
            return 0.0
        loaded, levels = found
        return levels.lift(*loaded.to_map(entity.x, entity.y), self.floor_of(entity)) * loaded.scale[1]

    def floor_lifts(self) -> list[tuple[int, float]]:
        """Sols des estrades, du plus haut au plus bas : ``(étage, hauteur à
        l'écran)`` ; le sol 0 en dernier."""
        found = {0: 0.0}
        for loaded in self.maps:
            if loaded.levels is None:
                continue
            for floor in range(2, loaded.levels.top + 1, 2):
                found.setdefault(floor, loaded.levels.height * floor / 2 * loaded.scale[1])
        return sorted(found.items(), reverse=True)

    def _climb(self) -> None:
        """Change l'étage des entités passées sur une case d'un autre étage
        où elles peuvent aller (la physique suit)."""
        physics = getattr(self.engine, "physics", None)
        if physics is None:
            return
        for body in list(physics.bodies.values()):
            entity = body.entity
            current = self.floor_of(entity)
            found = self.levels_at(entity.x, entity.y)
            if found is None:
                continue
            loaded, levels = found
            floor = levels.next_floor(*loaded.to_map(entity.x, entity.y), current)
            if floor != current:
                self.floors[entity.uid] = floor
                physics.set_floor(entity, floor)

    def moved(self, entity: EntityData, old: tuple[float, float]) -> int | None:
        """Une entité a été déplacée hors de la physique (porte, script) depuis
        ``old`` : plus d'une case d'un coup, c'est une téléportation, et elle
        prend l'étage de sa nouvelle case. Rend son nouvel étage, ``None``
        s'il ne change pas."""
        found = self.levels_at(entity.x, entity.y) if self.has_levels else None
        if found is None:
            return None
        loaded, levels = found
        step = max(levels.cell) * max(abs(v) for v in loaded.scale)
        if math.hypot(entity.x - old[0], entity.y - old[1]) <= step:
            return None
        floor = levels.floor_at(*loaded.to_map(entity.x, entity.y))
        if floor == self.floor_of(entity):
            return None
        self.floors[entity.uid] = floor
        return floor

    # --- objets des cartes ----------------------------------------------------

    def surface_at(self, x: float, y: float) -> Surface:
        """Surface du sol au point du monde ``(x, y)`` (la dernière carte de la
        scène qui en a une là l'emporte ; :data:`~orvyx.core.surfaces.ROAD` sinon)."""
        for loaded in reversed(self.maps):
            if not loaded.surfaces or not loaded.contains(x, y):
                continue
            mx, my = loaded.to_map(x, y)
            cw, ch = loaded.cell_size
            found = loaded.surfaces.get((math.floor(mx / cw), math.floor(my / ch)))
            if found is not None:
                return found
        return ROAD

    def find_object(self, name: str) -> tuple[LoadedMap, TilemapObject] | None:
        """``(carte, objet)`` du premier objet nommé ``name``, ``None`` s'il n'y en a pas."""
        for loaded in self.maps:
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    if obj.name == name:
                        return loaded, obj
        return None

    def path_points(self, name: str) -> list[tuple[float, float]]:
        """Points du monde d'un chemin nommé ``name`` (ronde, plateforme mobile) :
        les sommets d'un polygone, sinon les points « nom 1 »,
        « nom 2 »… dans l'ordre, sinon le centre de l'objet ``name`` seul."""
        if not name:
            return []
        found = self.find_object(name)
        if found is not None and found[1].outline():
            loaded, obj = found
            return [loaded.to_world(x, y) for x, y in obj.outline()]
        numbered: list[tuple[int, tuple[float, float]]] = []
        for loaded in self.maps:
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    rest = obj.name[len(name):].strip() if obj.name.startswith(name) else ""
                    if rest.isdigit():
                        numbered.append((int(rest), loaded.object_center(obj)))
        if found is not None and not numbered:
            return [found[0].object_center(found[1])]
        return [point for _n, point in sorted(numbered)]

    # --- tuiles estompées ---------------------------------------------------

    def update(self, dt: float) -> None:
        """Suit l'étage des entités (estrades), trie les objets tuiles avec les
        personnages, estompe les tuiles triées qui cachent un joueur (isométrique)."""
        if self.has_levels:
            self._climb()
        if self.footprints:
            self._sort_footprints()
        if not self.faders:
            return
        players = [(*_rect(actor.drawable), self.floors.get(actor.entity.uid, 0))
                   for actor in self._players()]
        step = FADE_SPEED * max(0.0, dt)
        for drawable, base, floor in self.faders:
            # Le sol d'une estrade ne s'estompe pas devant qui marche dessus.
            hides = any(_overlaps(_rect(drawable), rect) and drawable.layer > layer
                        and not (floor and standing >= floor) and self._covers(drawable, rect)
                        for rect, layer, standing in players)
            goal = base * FADE_OPACITY if hides else base
            if abs(drawable.opacity - goal) > 1e-6:
                value = (min(goal, drawable.opacity + step) if goal > drawable.opacity
                         else max(goal, drawable.opacity - step))
                drawable.set_style(opacity=value)

    def _mask(self, image: Path, region) -> AlphaMask | None:
        key = (str(image), tuple(region) if region else None)
        if key not in self._masks:
            resources = getattr(self.engine, "resources", None)
            data = resources.image(image) if resources is not None else None
            self._masks[key] = AlphaMask.of(data, region) if data is not None else None
        return self._masks[key]

    def _covers(self, drawable, rect: Rect) -> bool:
        """Les pixels opaques de ``drawable`` couvrent-ils une partie du
        rectangle ``rect`` (une grille de 3 × 3 points) ? Sans masque : oui."""
        entry = self.fade_masks.get(id(drawable))
        if entry is None:
            return True
        mask, flip_x, flip_y = entry
        (dx, dy, dw, dh), _ = _rect(drawable)
        if dw <= 0 or dh <= 0:
            return False
        px, py, pw, ph = rect
        for fx in (1 / 6, 0.5, 5 / 6):
            for fy in (1 / 6, 0.5, 5 / 6):
                u, v = (px + fx * pw - dx) / dw, (py + fy * ph - dy) / dh
                if mask.opaque(1.0 - u if flip_x else u, 1.0 - v if flip_y else v):
                    return True
        return False

    def _sort_footprints(self) -> None:
        """Ordre de chaque objet tuile face au personnage qu'il recouvre à
        l'écran : celui du point de son emprise le plus proche de ses pieds."""
        from orvyx.runtime.sprites import sorted_layer

        entities = getattr(self.engine, "entities", None)
        actors = [(_rect(a.drawable)[0], a.entity, self.floors.get(a.entity.uid, 0)) for a in
                  sorted(entities.actors if entities is not None else (),
                         key=lambda a: a.kind != "player")      # le joueur d'abord
                  if a.drawable is not None]
        depth = self.projection.depth
        for drawable, rect, default, floor in self.footprints:
            order = default
            box = _rect(drawable)
            for screen, entity, standing in actors:
                if not _overlaps(box, screen):
                    continue
                px, py = float(entity.x), float(entity.y)
                mine, theirs = depth(*nearest_point(rect, px, py)), depth(px, py)
                order, actor = sorted_layer(mine), sorted_layer(theirs)
                if mine > theirs:
                    order = max(order, actor + 1)
                elif mine < theirs or standing >= floor:     # il est dessus : devant
                    order = min(order, actor - 2)            # (son ombre entre les deux)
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
        stagger = None
        if is_staggered(document.orientation):          # jouée comme sa carte isométrique
            stagger = StaggerGrid.of(document)
            document = to_isometric(document)
        objects = [lay for lay in document.layers if isinstance(lay, ObjectLayer)]
        loaded = LoadedMap(entity, path, document, (entity.x, entity.y, 0.0, 0.0), objects,
                           origin=(float(entity.x), float(entity.y)), scale=_scale(entity),
                           rotation=_rotation(entity))
        w, h = document.pixel_width, document.pixel_height
        if is_isometric(document.orientation):
            if loaded.rotation:
                log.warning("Carte isométrique tournée (%s) : rotation ignorée", path)
                loaded.rotation = 0.0
            relief = Relief.of(document)
            loaded.relief = relief if relief is not None and not relief.flat else None
            loaded.projection = IsoProjection(
                float(document.tile_width), float(document.tile_height),
                ground=loaded.ground if loaded.relief is not None else None)
            w, h = loaded.projection.map_size(document.width, document.height)
            if stagger is not None:
                (_, _, (dx, dy)), (sw, sh) = stagger.iso_layout(), stagger.size
                ox, oy = loaded.projection.flat_screen(*loaded.origin)
                sx, sy = loaded.scale
                loaded.screen_rect = (ox - dx * sx, oy - dy * sy, sw * sx, sh * sy)
        levels = LevelMap(document)
        loaded.levels = levels if levels.active else None
        loaded.cell_size = MapGeometry.of(document).cell_size
        loaded.surfaces = surface_cells(document)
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
        ox, oy = iso.flat_screen(*loaded.origin)
        relief = loaded.relief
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
                sort = layer_sorted(lay, first_tiles)
                first_tiles = False
                level = layer_level(lay)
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
                        fades = sort and layer_flag(lay, FADE_KEYS, True)
                        if sort:
                            cx, cy = loaded.to_world((tx + 0.5) * iso.tile_height,
                                                     (ty + 0.5) * iso.tile_height)
                            order = sorted_layer(iso.depth(cx, cy))
                        cell, floor = None, 0
                        if sort and loaded.levels is not None:
                            cell, floor = self._floor_tile(loaded, tileset, raw, level, tx, ty)
                        image = self.engine.resources.resolve(tileset.image, folder)
                        if relief is not None:
                            mesh, lift = self._relief_tile(loaded, (x, y, w, h), tx, ty, sort,
                                                           angle, offset)
                            if mesh is not None:
                                self.draws.append(TileDraw(image, region, x, y, w, h, order,
                                                           opacity, flip_x=flip_x, flip_y=flip_y,
                                                           projected=False, mesh=mesh))
                                continue
                            y -= lift
                        if angle or flip_x or flip_y:
                            self.draws.append(TileDraw(image, region, x + w / 2, y + h / 2, w, h,
                                                       order, opacity, angle, flip_x, flip_y,
                                                       projected=False, fades=fades,
                                                       footprint=cell, floor=floor))
                        else:
                            self.draws.append(TileDraw(image, region, x, y, w, h, order, opacity,
                                                       projected=False, fades=fades,
                                                       footprint=cell, floor=floor))
            elif isinstance(lay, ImageLayer) and lay.image:
                image_path = self.engine.resources.resolve(lay.image, folder)
                image = self.engine.resources.image(image_path)
                if image is None:
                    continue
                # Comme dans Tiled : (0, 0) est le coin haut-gauche du rectangle
                # qui contient le losange de la carte.
                left = ox - doc.height * iso.tile_width / 2 * sx
                self.draws.append(TileDraw(image_path, None, left + offset[0], oy + offset[1],
                                           image.width * sx, image.height * sy, layer, opacity,
                                           projected=False))
            layer += 1
        return layer

    @staticmethod
    def _relief_tile(loaded: LoadedMap, rect: Rect, tx: int, ty: int, sort: bool,
                     angle: float, offset: tuple[float, float]) -> tuple[TileMesh | None, float]:
        """Une tuile sur une carte à collines : ``(maillage, None)`` pour une
        tuile du sol en pente ou éclairée par une pente voisine (pas tournée),
        sinon ``(None, hauteur dont la monter)`` : le centre de sa case pour
        un calque trié, son coin pour le sol plat."""
        relief, iso = loaded.relief, loaded.projection
        sx, sy = loaded.scale
        if sort or angle or not relief.warps(tx, ty):
            return None, relief.tile_lift(tx, ty, sort) * sy
        ox, oy = iso.flat_screen(*loaded.origin)
        top_x, top_y = iso.cell_top(tx, ty)
        top = (ox + top_x * sx + offset[0], oy + top_y * sy + offset[1])
        half = (iso.tile_width / 2 * sx, iso.tile_height / 2 * sy)
        heights = tuple(h * sy for h in relief.cell_heights(tx, ty))
        return TileMesh(rect, top, half, heights, relief.cell_shades(tx, ty)), 0.0

    @staticmethod
    def _floor_tile(loaded: LoadedMap, tileset, raw: int, level: int, tx: int,
                    ty: int) -> tuple[Rect | None, int]:
        """Emprise (sa case, dans le monde) et étage d'une tuile qui fait un
        sol : un escalier, ou une tuile non solide d'un calque de niveau (le
        dessus d'une estrade ; un arbre posé dessus reste trié par son centre).
        ``(None, 0)`` pour les autres."""
        local = tileset.gid_to_local(raw)
        if is_stairs(tileset, local):
            floor = 2 * level + 1
        elif level and solidity(tileset, local) <= 0.0:
            floor = 2 * level
        else:
            return None, 0
        th = loaded.projection.tile_height
        (x0, y0), (x1, y1) = loaded.to_world(tx * th, ty * th), loaded.to_world((tx + 1) * th,
                                                                             (ty + 1) * th)
        return (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0)), floor

    def _object_draws(self, loaded: LoadedMap, lay: ObjectLayer, layer: int) -> int:
        """Images des objets tuiles du calque ``lay`` ; renvoie leur nombre.

        En orthogonal, elles prennent l'ordre ``layer``, de haut en bas ; en
        isométrique, la profondeur du centre de leur emprise (puis :meth:`update`
        les trie face aux personnages)."""
        from orvyx.runtime.sprites import sorted_layer

        doc, folder, iso = loaded.document, loaded.path.parent, loaded.projection
        opacity = max(0.0, min(1.0, float(lay.opacity)))
        fades = layer_flag(lay, FADE_KEYS, True)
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
            ax, ay = iso.flat_screen(*loaded.to_world(float(obj.x), float(obj.y)))
            w, h = w * sx, h * sy
            fx, fy, fw, fh = footprint(doc, obj)
            (x0, y0), (x1, y1) = loaded.to_world(fx, fy), loaded.to_world(fx + fw, fy + fh)
            rect = (min(x0, x1), min(y0, y1), abs(x1 - x0), abs(y1 - y0))
            ay -= loaded.ground(rect[0] + rect[2] / 2, rect[1] + rect[3] / 2)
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


def _scale(entity: EntityData) -> tuple[float, float]:
    transform = entity.get_component("Transform")
    if transform is None:
        return 1.0, 1.0
    return (float(transform.props.get("scale_x", 1.0)),
            float(transform.props.get("scale_y", 1.0)))


def _rotation(entity: EntityData) -> float:
    transform = entity.get_component("Transform")
    return float(transform.props.get("rotation", 0.0)) % 360 if transform is not None else 0.0
