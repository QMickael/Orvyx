"""
tilemap_canvas.py
═════════════════
Canvas interactif de TileMapEd.

• Rendu multi-couches (TileLayer, ObjectLayer, ImageLayer)
• Zoom centré sur curseur (molette)
• Pan (clic milieu ou Space+drag)
• Outils : Pencil, Eraser, Flood-fill, Select-rect, Eyedropper, Stamp
• Outils d'objets (voir object_tools.py) : sélection, rectangle, ellipse,
  point, polygone
• Grille pixel configurable
• Hover-highlight de la tuile courante
• Signal tile_hovered(x, y), tile_painted(layer_idx, x, y, gid)
• Cartes isométriques : cases, grille, sélection et objets en losanges ; les
  tuiles gardent leur taille, calées sur le bas de leur losange (comme Tiled).
  Les objets restent dans l'espace de la carte (voir
  :class:`orvyx.core.isometric.MapGeometry`).
• Relief des cartes isométriques (voir :mod:`orvyx.core.relief`) : tuiles du
  sol déformées et éclairées sur les pentes, tuiles triées montées, grille et
  survol posés sur le sol. L'outil Relief modèle les coins des cases : clic
  gauche monte, clic droit creuse, Maj aplanit au niveau du premier coin
  touché, Ctrl adoucit ; un coup de pinceau s'annule d'un bloc.
"""
from __future__ import annotations
from orvyx.editor.i18n import translate

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QWidget
from PySide6.QtGui import (
    QPainter, QPainterPath, QColor, QFont, QPen, QPixmap, QPolygonF,
    QMouseEvent, QWheelEvent, QKeyEvent,
)
from PySide6.QtCore import (
    Qt, QRect, QPoint, QPointF, QRectF, Signal,
)

import copy
from dataclasses import replace

from orvyx.core import solid_tiles
from orvyx.core.isometric import MapGeometry, layer_sorted
from orvyx.core.relief import RELIEF_KEY, STEP_KEY, Relief, corner_nearest
from orvyx.core.tilemap import property_items
from orvyx.core.tilemap import split_gid
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.common.relief_tiles import ReliefTiles
from orvyx.editor.ui.common.tile_flip import draw_flipped
from orvyx.editor.ui.tabs.tilemap_editor.object_tools import (
    OBJECT_TOOLS, TOOL_OBJECT_SELECT, ObjectEditor,
)

if TYPE_CHECKING:
    from orvyx.core.tilemap import TilemapDocument

# ── constantes ────────────────────────────────────────────────────────────────
TOOL_PENCIL    = "pencil"
TOOL_ERASER    = "eraser"
TOOL_FILL      = "fill"
TOOL_SELECT    = "select"
TOOL_EYEDROP   = "eyedrop"
TOOL_STAMP     = "stamp"
TOOL_TERRAIN   = "terrain"
TOOL_RELIEF    = "relief"
#: Rayon (en cases) du pinceau de relief : les coins à cette distance du coin visé.
RELIEF_RADIUS = 1

ZOOM_MIN = 0.10
ZOOM_MAX = 16.0
ZOOM_STEP = 0.15          # facteur multiplicatif par cran de molette


# ══════════════════════════════════════════════════════════════════════════════
#  CACHE DE PIXMAPS
# ══════════════════════════════════════════════════════════════════════════════

class PixmapCache:
    """Charge et découpe les images de tileset à la demande."""

    def __init__(self):
        self._sheets: dict[str, QPixmap] = {}   # chemin → QPixmap complet
        self._tiles:  dict[tuple, QPixmap] = {} # (chemin, x, y, w, h) → QPixmap tuile

    def get_sheet(self, path: str) -> QPixmap | None:
        """Image complète d'un jeu de tuiles (chargée une fois ; ``None`` : illisible)."""
        if path not in self._sheets:
            pm = QPixmap(path)
            if pm.isNull():
                return None
            self._sheets[path] = pm
        return self._sheets[path]

    def get_tile(self, path: str, sx: int, sy: int,
                 sw: int, sh: int) -> QPixmap | None:
        """Morceau (sx, sy, sw, sh) de l'image ``path`` (``None`` : image illisible)."""
        key = (path, sx, sy, sw, sh)
        if key not in self._tiles:
            sheet = self.get_sheet(path)
            if sheet is None:
                return None
            self._tiles[key] = sheet.copy(sx, sy, sw, sh)
        return self._tiles[key]

    def invalidate(self, path: str | None = None) -> None:
        """Oublie une image (``path``) ou tout le cache (``None``)."""
        if path is None:
            self._sheets.clear()
            self._tiles.clear()
        else:
            self._sheets.pop(path, None)
            self._tiles = {k: v for k, v in self._tiles.items() if k[0] != path}


# ══════════════════════════════════════════════════════════════════════════════
#  CANVAS
# ══════════════════════════════════════════════════════════════════════════════

class TilemapCanvas(QWidget):
    # Signaux
    """Vue de la carte : rendu des calques, outils de dessin, zoom et défilement.

    Signals:
        tile_hovered(int, int): tuile sous le curseur.
        tile_painted(int, int, int, int): calque, x, y, GID posé.
        tile_picked(int): GID pris à la pipette.
    selection_changed(QRect): sélection rectangulaire (en tuiles).
        zoom_changed(float): nouveau zoom.
        undo_redo_changed: l'historique a changé.
        object_selected(int, int): calque et identifiant de l'objet
            sélectionné ((-1, -1) : aucun).
        object_changed: l'objet sélectionné a bougé (pendant un glisser aussi).
        layer_requested(int): un clic a sélectionné un objet d'un autre calque.
        object_layer_needed: un outil d'objets a servi sur un calque qui n'est
            pas un calque d'objets.
    """
    tile_hovered  = Signal(int, int)          # (tx, ty) tuile sous curseur
    tile_painted  = Signal(int, int, int, int)# (layer_idx, tx, ty, gid)
    selection_changed = Signal(QRect)          # sélection rectangle (tuiles)
    tile_picked   = Signal(int)                # GID récupéré par eyedropper
    undo_redo_changed = Signal()               # après undo/redo
    zoom_changed  = Signal(float)              # nouveau facteur de zoom
    object_selected = Signal(int, int)         # (calque, identifiant) ; (-1, -1) : aucun
    object_changed = Signal()
    layer_requested = Signal(int)
    object_layer_needed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.setAttribute(Qt.WidgetAttribute.WA_OpaquePaintEvent)
        self.setCursor(Qt.CursorShape.CrossCursor)

        self._doc:         "TilemapDocument | None" = None
        self._layer_idx:   int   = 0       # couche active
        #: Opacité des calques autres que l'actif (réglage « Opacité des autres calques »).
        self.other_layers_opacity = 1.0
        #: Facteur de zoom par cran de molette (réglage « Zoom à la molette »).
        self.wheel_factor = 1 + ZOOM_STEP
        self._current_gid: int   = 1       # GID à peindre
        self._tool:        str   = TOOL_PENCIL
        self._stamp:       list[list[int]] = [[1]]  # grille stamp
        self._terrain = None       # (jeu de tuiles, ensemble, terrain) du pinceau de terrain

        # Vue
        self._view_size = None       # dernière taille connue (voir resizeEvent)
        self._needs_center = False
        self._zoom:   float = 1.0
        self._ox:     float = 0.0   # offset pan (pixels canvas)
        self._oy:     float = 0.0

        # État souris
        self._mouse_tx:    int  = -1
        self._mouse_ty:    int  = -1
        self._painting:    bool = False
        self._panning:     bool = False
        self._pan_last:    QPoint = QPoint()
        self._space_held:  bool = False

        # Sélection rect
        self._sel_start:   tuple[int,int] | None = None
        self._sel_rect:    QRect | None          = None
        self._selecting:   bool = False

        # Tampon de peinture (pour ne pas répéter la même tuile en dragging)
        self._painted_cells: set[tuple[int,int]] = set()

        self._cache = PixmapCache()
        self._relief_tiles = ReliefTiles()
        self._geometry: tuple | None = None        # (forme de la carte, géométrie)
        self._painting_geometry: MapGeometry | None = None
        self._images: dict[tuple, str] = {}        # (carte, image du jeu de tuiles) → chemin
        self._relief_cache: tuple | None = None   # (texte, pas, taille, relief)
        #: Rayon du pinceau de relief (cases ; 0 : un seul coin).
        self.relief_radius = RELIEF_RADIUS
        self._relief_stroke: dict | None = None    # coup de pinceau de relief en cours
        self._mouse_map: tuple[float, float] | None = None
        self.snap = True               # magnétisme des objets sur la grille
        self._objects = ObjectEditor(self)
        self._show_grid = True
        self._grid_color = ""          # "" : automatique (encre du thème)
        self.apply_theme()

    # ── document / layer ──────────────────────────────────────────────────

    def set_document(self, doc: "TilemapDocument") -> None:
        """Affiche ``doc`` (la vue se recadre)."""
        self._doc = doc
        self._layer_idx = 0
        self._objects.cancel()
        self._objects.select(None)
        self._zoom = 1.0
        self._center_map()
        # Pas encore de taille réelle (onglet jamais affiché) : recadrer au 1er affichage
        self._needs_center = self._view_size is None
        self.update()
        self.zoom_changed.emit(self._zoom)

    def set_active_layer(self, idx: int) -> None:
        """Calque sur lequel dessinent les outils."""
        self._layer_idx = idx
        self.update()

    def set_other_layers_opacity(self, opacity: float) -> None:
        """Opacité des calques autres que l'actif (1 : tous pareils ; moins :
        le calque actif ressort)."""
        self.other_layers_opacity = max(0.0, min(1.0, float(opacity)))
        self.update()

    def set_tool(self, tool: str) -> None:
        """Outil courant (``pencil``, ``eraser``, ``fill``, ``select``, ``eyedrop``,
        ``stamp``, ou un outil d'objets : voir :data:`.object_tools.OBJECT_TOOLS`)."""
        if tool != self._tool:
            self._objects.cancel()
        self._tool = tool
        cursors = {
            TOOL_PENCIL:  Qt.CursorShape.CrossCursor,
            TOOL_ERASER:  Qt.CursorShape.CrossCursor,
            TOOL_FILL:    Qt.CursorShape.CrossCursor,
            TOOL_SELECT:  Qt.CursorShape.CrossCursor,
            TOOL_EYEDROP: Qt.CursorShape.CrossCursor,
            TOOL_STAMP:   Qt.CursorShape.CrossCursor,
        }
        cursor = Qt.CursorShape.ArrowCursor if tool == TOOL_OBJECT_SELECT else Qt.CursorShape.CrossCursor
        self.setCursor(cursors.get(tool, cursor))
        self.update()

    @property
    def current_gid(self) -> int:
        """Tuile choisie (crayon, remplissage, objet tuile)."""
        return self._current_gid

    def set_gid(self, gid: int) -> None:
        """Tuile posée par le crayon et le remplissage."""
        self._current_gid = gid
        if self._tool == TOOL_STAMP:
            self._stamp = [[gid]]
        self.update()

    def set_terrain(self, tileset, wangset, color: int) -> None:
        """Terrain peint par l'outil Terrain (``wangset`` ``None`` : aucun)."""
        self._terrain = (tileset, wangset, color) if wangset is not None else None

    @property
    def terrain(self):
        """``(jeu de tuiles, ensemble, terrain)`` du pinceau, ou ``None``."""
        return self._terrain

    def set_stamp(self, stamp: list[list[int]]) -> None:
        """Motif (tableau de GID) posé par le tampon."""
        self._stamp = stamp
        self.update()

    def set_show_grid(self, v: bool) -> None:
        """Affiche ou masque la grille."""
        self._show_grid = v
        self.update()

    @property
    def show_grid(self) -> bool:
        """La grille est-elle affichée ?"""
        return self._show_grid

    def set_grid_color(self, color: str) -> None:
        """``"#rrggbb"`` ou ``""`` (automatique : suit le thème, s'estompe en dézoomant)."""
        self._grid_color = color
        self.update()

    # ── centrage initial ──────────────────────────────────────────────────

    @property
    def geometry_of_map(self) -> MapGeometry | None:
        """Géométrie de la carte ouverte (orthogonale ou isométrique), gardée
        tant que la carte garde sa forme (elle sert des milliers de fois par image)."""
        doc = self._doc
        if doc is None:
            return None
        if self._painting_geometry is not None:      # pendant un dessin : figée
            return self._painting_geometry
        key = (id(doc), doc.orientation, doc.width, doc.height, doc.tile_width, doc.tile_height,
               getattr(doc, "stagger_axis", "y"), getattr(doc, "stagger_index", "odd"),
               tuple(ts.tile_height for ts in doc.tilesets))
        if self._geometry is None or self._geometry[0] != key:
            self._geometry = (key, MapGeometry.of(doc))
        return self._geometry[1]

    @property
    def isometric(self) -> bool:
        """La carte ouverte est-elle isométrique (objets dans l'espace de la carte) ?"""
        return self._doc is not None and self.geometry_of_map.isometric

    @property
    def diamonds(self) -> bool:
        """Les cases sont-elles des losanges (carte isométrique ou décalée) ?"""
        return self._doc is not None and self.geometry_of_map.diamonds

    def _center_map(self) -> None:
        if self._doc is None:
            return
        map_w, map_h = self.geometry_of_map.size
        map_w *= self._zoom
        map_h *= self._zoom
        self._ox = (self.width()  - map_w) / 2
        self._oy = (self.height() - map_h) / 2

    def resizeEvent(self, event):
        """Garde le même point au centre de la vue (sans annuler le
        déplacement de l'utilisateur, contrairement à un recentrage)."""
        super().resizeEvent(event)
        # Taille mémorisée ici : event.oldSize() n'est pas fiable (Qt renvoie
        # une taille invalide aux widgets cachés, à chaque grab()).
        size, old = event.size(), self._view_size
        self._view_size = size
        if self._doc is None:
            return
        if old is None or self._needs_center:           # carte pas encore cadrée
            self._needs_center = False
            self._center_map()
            return
        self._ox += (size.width()  - old.width())  / 2
        self._oy += (size.height() - old.height()) / 2

    # ── objets ────────────────────────────────────────────────────────────

    @property
    def document(self) -> "TilemapDocument | None":
        """La carte affichée."""
        return self._doc

    @property
    def active_layer(self) -> int:
        """Indice du calque actif."""
        return self._layer_idx

    @property
    def objects(self) -> ObjectEditor:
        """Outils d'objets (sélection, création…)."""
        return self._objects

    def set_snap(self, on: bool) -> None:
        """Magnétisme des objets sur la grille des tuiles."""
        self.snap = bool(on)

    def select_object(self, layer_idx: int | None, obj_id: int | None = None) -> None:
        """Sélectionne un objet (``None`` : aucun)."""
        self._objects.select(layer_idx, obj_id)
        self.update()

    def request_layer(self, idx: int) -> None:
        """Appelé par les outils d'objets : rend ``idx`` actif."""
        self._layer_idx = idx
        self.layer_requested.emit(idx)

    def on_object_selection_changed(self) -> None:
        """Appelé par les outils d'objets : la sélection a changé."""
        layer_idx, obj_id = self._objects.selected or (-1, -1)
        self.object_selected.emit(layer_idx, obj_id)
        self.update()

    def on_object_changed(self) -> None:
        """Appelé par les outils d'objets : l'objet bouge (pas encore enregistré)."""
        self.object_changed.emit()
        self.update()

    def on_object_committed(self) -> None:
        """Appelé par les outils d'objets : une modification est enregistrée."""
        self.undo_redo_changed.emit()
        self.object_changed.emit()
        self.update()

    def on_object_layer_needed(self) -> None:
        """Appelé par les outils d'objets : il faut un calque d'objets actif."""
        self.object_layer_needed.emit()

    def refresh_objects(self) -> None:
        """Après annuler / rétablir : oublie la sélection d'un objet disparu."""
        self._objects.refresh()
        self.object_changed.emit()
        self.update()

    # ── coordonnées ───────────────────────────────────────────────────────

    def widget_to_map(self, wx: float, wy: float) -> tuple[float, float]:
        """Point du canevas → point de la carte (pixels de la carte ; en
        isométrique, l'espace des objets de Tiled ; sur le relief, le point du
        sol vu là)."""
        dx, dy = (wx - self._ox) / self._zoom, (wy - self._oy) / self._zoom
        if not self.isometric:
            return dx, dy
        geometry, relief = self.geometry_of_map, self.relief()
        if relief is None:
            return geometry.to_map(dx, dy)
        return replace(geometry.projection, ground=relief.height).to_map(dx - geometry.origin_x, dy)

    def map_to_widget(self, mx: float, my: float) -> QPointF:
        """Point de la carte → point du canevas (posé sur le relief)."""
        if self.isometric:
            relief = self.relief()
            lift = relief.height(mx, my) if relief is not None else 0.0
            mx, my = self.geometry_of_map.to_display(mx, my)
            my -= lift
        return QPointF(self._ox + mx * self._zoom, self._oy + my * self._zoom)

    def relief(self) -> Relief | None:
        """Relief de la carte isométrique affichée, ``None`` si elle est plate."""
        if self._doc is None or not self.isometric:
            return None
        props = self._doc.properties
        found = dict(property_items(props))
        key = (id(props), found.get(RELIEF_KEY), found.get(STEP_KEY), self._doc.width,
               self._doc.height, self._doc.tile_height)
        if self._relief_cache is None or self._relief_cache[0] != key:
            relief = Relief.of(self._doc)
            self._relief_cache = (key, relief if relief is not None and not relief.flat else None)
        return self._relief_cache[1]

    def cell_size(self) -> tuple[float, float]:
        """Pas de la grille dans l'espace de la carte (aimant des objets)."""
        if self._doc is None:
            return 1.0, 1.0
        return self.geometry_of_map.cell_size

    def _widget_to_tile(self, wx: float, wy: float) -> tuple[int, int]:
        if self._doc is None:
            return -1, -1
        if self.isometric and self.relief() is not None:
            return self.geometry_of_map.cell_at(*self.widget_to_map(wx, wy))
        if self.diamonds:
            return self.geometry_of_map.cell_at_display((wx - self._ox) / self._zoom,
                                                        (wy - self._oy) / self._zoom)
        tx = int((wx - self._ox) / (self._doc.tile_width  * self._zoom))
        ty = int((wy - self._oy) / (self._doc.tile_height * self._zoom))
        return tx, ty

    def _tile_to_widget(self, tx: int, ty: int) -> QPointF:
        if self._doc is None:
            return QPointF()
        if self.diamonds:                        # sommet du haut du losange
            return self.map_to_widget(*self.geometry_of_map.cell_origin(tx, ty))
        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        return QPointF(self._ox + tx * tw, self._oy + ty * th)

    def _tile_rect_widget(self, tx: int, ty: int) -> QRectF:
        """Rectangle qui contient la case (en isométrique : son losange)."""
        if self._doc is None:
            return QRectF()
        if self.diamonds:
            x, y, w, h = self.geometry_of_map.cell_bounds(tx, ty)
            return QRectF(self._ox + x * self._zoom, self._oy + y * self._zoom,
                          w * self._zoom, h * self._zoom)
        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        return QRectF(self._ox + tx * tw, self._oy + ty * th, tw, th)

    def _tile_dest_widget(self, tx: int, ty: int, width: int, height: int) -> QRectF:
        """Où dessiner une tuile de ``width`` × ``height`` pixels posée sur la
        case : la case (orthogonal), ou l'image à sa taille, calée sur le bas
        du losange (isométrique)."""
        if not self.diamonds:
            return self._tile_rect_widget(tx, ty)
        x, y, w, h = self.geometry_of_map.tile_rect(tx, ty, width, height)
        return QRectF(self._ox + x * self._zoom, self._oy + y * self._zoom,
                      w * self._zoom, h * self._zoom)

    def _cells_polygon(self, tx: float, ty: float, w: float = 1, h: float = 1) -> QPolygonF:
        """Contour (canevas) des cases ``(tx, ty)`` à ``(tx + w, ty + h)`` (posé
        sur le relief, une case seule)."""
        if w == 1 and h == 1 and self.isometric and self.relief() is not None:
            return QPolygonF([self._corner_widget(i, j) for i, j in
                              ((tx, ty), (tx + 1, ty), (tx + 1, ty + 1), (tx, ty + 1))])
        points = self.geometry_of_map.cell_polygon(tx, ty, w, h)
        return QPolygonF([QPointF(self._ox + x * self._zoom, self._oy + y * self._zoom)
                          for x, y in points])

    def _corner_widget(self, i: float, j: float) -> QPointF:
        """Coin ``(i, j)`` de la grille, sur le canevas (monté de son relief)."""
        th = self._doc.tile_height
        return self.map_to_widget(i * th, j * th)

    # ── thème ────────────────────────────────────────────────────────────

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Relit les couleurs du thème courant (``theme_name`` : ignoré, compatibilité)."""
        t = ThemeManager.instance()
        self._bg_color     = t.get_color("canvas.bg")
        self._border_color = t.get_color("border")
        self._no_doc_fg    = t.get_color("text.dim")
        self._accent_color = t.get_color("accent")
        self._checker_a    = t.get_color("pixel.checker.a")
        self._checker_b    = t.get_color("pixel.checker.b")
        self._ink          = t.get_color("canvas.ink")
        self._missing_tile = t.get_color("canvas.missing")
        self._hover_border = self._ink_alpha(120 if t.is_dark else 100)
        self._hover_fill   = self._ink_alpha(18 if t.is_dark else 15)
        if hasattr(self, "_objects"):
            self._objects.apply_theme()
        self.update()

    def _ink_alpha(self, alpha: int) -> QColor:
        c = QColor(self._ink)
        c.setAlpha(alpha)
        return c

    def grid_pen_color(self) -> QColor:
        """Couleur de la grille au zoom courant."""
        if self._grid_color:
            return QColor(self._grid_color)
        # Automatique : plus discrète quand on dézoome (lignes rapprochées)
        return self._ink_alpha(max(8, min(60, int(self._zoom * 12))))

    # ══════════════════════════════════════════════════════════════════════
    #  RENDU
    # ══════════════════════════════════════════════════════════════════════

    def paintEvent(self, event):
        """Qt : fond, calques visibles, grille, sélection et aperçu de l'outil."""
        self._painting_geometry = None
        self._painting_geometry = self.geometry_of_map
        try:
            self._paint(event)
        finally:
            self._painting_geometry = None

    def _paint(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        # Fond
        painter.fillRect(self.rect(), self._bg_color)

        if self._doc is None:
            self._draw_no_doc(painter)
            return

        tw = self._doc.tile_width  * self._zoom
        th = self._doc.tile_height * self._zoom
        size = self.geometry_of_map.size
        map_rect = QRectF(self._ox, self._oy, size[0] * self._zoom, size[1] * self._zoom)

        # Damier de fond (tuiles vides)
        if self.isometric:                       # limité au losange de la carte
            painter.save()
            outline = QPainterPath()
            outline.addPolygon(self._cells_polygon(0, 0, self._doc.width, self._doc.height))
            painter.setClipPath(outline)
            self._draw_checker(painter, map_rect, tw, th)
            painter.restore()
        else:
            self._draw_checker(painter, map_rect, tw, th)

        # Couches
        self._draw_layers(painter, tw, th)
        self._draw_solid_tiles(painter)        # murs des tuiles solides

        # Grille
        if self._show_grid:
            self._draw_grid(painter, map_rect, tw, th)

        # Bordure de la carte
        pen = QPen(self._border_color, 1)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self.isometric:
            painter.drawPolygon(self._cells_polygon(0, 0, self._doc.width, self._doc.height))
        else:
            painter.drawRect(map_rect.adjusted(-1, -1, 1, 1))

        # Highlight tuile courante
        if self._tool != TOOL_OBJECT_SELECT:
            self._draw_hover(painter, tw, th)

        # Sélection
        if self._sel_rect:
            self._draw_selection(painter, tw, th)

        # Aperçu stamp
        if self._tool == TOOL_STAMP and self._mouse_tx >= 0:
            self._draw_stamp_preview(painter, tw, th)

        # Objet sélectionné, poignées, objet en cours de création
        self._objects.paint(painter, self._tool)

    def _draw_layers(self, painter: QPainter, tw: float, th: float) -> None:
        first = True
        for index, layer in enumerate(self._doc.layers):
            if not layer.visible:
                continue
            if hasattr(layer, "data"):           # le premier calque visible : le sol
                sort, first = layer_sorted(layer, first), False
            dim = 1.0 if index == self._layer_idx else self.other_layers_opacity
            painter.setOpacity(layer.opacity * dim)
            if hasattr(layer, "data"):           # TileLayer
                self._draw_tile_layer(painter, layer, tw, th, sort)
            elif hasattr(layer, "objects"):      # ObjectLayer
                self._draw_object_layer(painter, layer, tw, th)
            elif hasattr(layer, "image"):        # ImageLayer
                self._draw_image_layer(painter, layer)
        painter.setOpacity(1.0)

    def _draw_solid_tiles(self, painter: QPainter) -> None:
        """Emprise au sol des tuiles solides (des murs en jeu), en pointillés
        (carte décalée : le losange de la case, réduit à l'emprise)."""
        stagger = self.geometry_of_map.stagger
        if stagger is not None:
            polygons = []
            for i, j, f in solid_tiles.solid_cells(self._doc):
                cx, cy = stagger.center(i, j)
                polygons.append([(cx + (px - cx) * f, cy + (py - cy) * f)
                                 for px, py in stagger.diamond(i, j)])
        else:
            polygons = [((x, y), (x + w, y), (x + w, y + h), (x, y + h))
                        for x, y, w, h in solid_tiles.solid_rects(self._doc)]
        if not polygons:
            return
        color = ThemeManager.instance().get_color("scene.collider")
        painter.save()
        painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
        fill = QColor(color)
        fill.setAlpha(40)
        painter.setBrush(fill)
        for points in polygons:
            painter.drawPolygon(QPolygonF([self.map_to_widget(px, py) for px, py in points]))
        painter.restore()

    def export_size(self) -> tuple[int, int]:
        """Taille de l'image de :meth:`render_map` (en isométrique, avec la
        marge des tuiles hautes de la première rangée)."""
        if self._doc is None:
            return 0, 0
        width, height = self.geometry_of_map.image_size
        return int(width), int(height)

    def render_map(self, painter: QPainter) -> None:
        """Dessine les seules couches de la carte, à l'échelle 1, dans une image
        de :meth:`export_size` : pour l'export PNG (sans fond, damier, grille
        ni survol)."""
        if self._doc is None:
            return
        saved = self._zoom, self._ox, self._oy
        self._zoom, self._ox, self._oy = 1.0, 0.0, self.geometry_of_map.top
        width, height = self.export_size()
        try:
            painter.setClipRect(QRect(0, 0, width, height))
            self._draw_layers(painter, self._doc.tile_width, self._doc.tile_height)
        finally:
            self._zoom, self._ox, self._oy = saved

    def _draw_no_doc(self, painter: QPainter) -> None:
        painter.setPen(self._no_doc_fg)
        font = QFont()
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            translate("TileMapEd", "No map open\nFile → New map"),
        )


    def _draw_checker(self, painter: QPainter, map_rect: QRectF,
                        tw: float, th: float) -> None:
            """Damier sous les tuiles vides, suit le thème ; limité à la carte."""
            cw = max(4.0, tw / 2)
            ch = max(4.0, th / 2)
            cols = int(map_rect.width()  / cw) + 1
            rows = int(map_rect.height() / ch) + 1
            painter.save()
            painter.setClipRect(map_rect, Qt.ClipOperation.IntersectClip if painter.hasClipping() else Qt.ClipOperation.ReplaceClip)
            for row in range(rows):
                for col in range(cols):
                    x = map_rect.x() + col * cw
                    y = map_rect.y() + row * ch
                    painter.fillRect(QRectF(x, y, cw, ch),
                                    self._checker_a if (row + col) % 2 == 0 else self._checker_b)
            painter.restore()

    def _draw_tile_layer(self, painter: QPainter, layer, tw: float, th: float,
                         sort: bool = False) -> None:
        if not self._doc:
            return
        relief = self.relief()
        # Ce qui est hors de la vue n'est pas dessiné ; dans une autre image
        # (export PNG), la zone découpée par le peintre.
        view = (QRectF(self.rect()) if painter.device() is self or not painter.hasClipping()
                else painter.clipBoundingRect())
        for tx, ty in self.geometry_of_map.draw_order():
            if tx < layer.width and ty < layer.height:
                gid = layer.get(tx, ty)
                if gid == 0:
                    continue
                ts = self._doc.tileset_for_gid(gid)
                if ts is None:
                    continue
                local = ts.gid_to_local(gid)
                sx, sy, sw, sh = ts.tile_rect(local)
                pm = self._cache.get_tile(self._tileset_image(ts), sx, sy, sw, sh)
                if pm is None:
                    if self.diamonds:
                        painter.save()
                        painter.setPen(Qt.PenStyle.NoPen)
                        painter.setBrush(self._missing_tile)
                        painter.drawPolygon(self._cells_polygon(tx, ty))
                        painter.restore()
                    else:
                        painter.fillRect(self._tile_rect_widget(tx, ty), self._missing_tile)
                    continue
                dest = self._tile_dest_widget(tx, ty, sw, sh)
                if self.diamonds and (layer.offset_x or layer.offset_y):
                    dest.translate(layer.offset_x * self._zoom, layer.offset_y * self._zoom)
                if relief is not None:
                    if not sort and relief.warps(tx, ty):
                        if self._draw_warped(painter, dest, ts, gid, relief, tx, ty, view):
                            continue
                    dest.translate(0, -relief.tile_lift(tx, ty, sort) * self._zoom)
                if not dest.intersects(view):
                    continue
                draw_flipped(painter, dest, split_gid(gid)[1],
                             lambda rect, pm=pm: painter.drawPixmap(
                                 rect.toRect(),
                                 pm.scaled(rect.toRect().size(),
                                           Qt.AspectRatioMode.IgnoreAspectRatio,
                                           Qt.TransformationMode.FastTransformation)))

    def _draw_warped(self, painter: QPainter, dest: QRectF, ts, gid: int, relief: Relief,
                     tx: int, ty: int, view: QRectF) -> bool:
        """Tuile du sol sur une pente : déformée et éclairée (``False`` : image illisible)."""
        found = self._relief_tiles.tile(self._tileset_image(ts), ts.tile_rect(ts.gid_to_local(gid)),
                                        split_gid(gid)[1], (self._doc.tile_width,
                                                            self._doc.tile_height),
                                        relief.cell_heights(tx, ty), relief.cell_shades(tx, ty))
        if found is None:
            return False
        image, up = found
        target = QRectF(dest.x(), dest.y() - up * self._zoom,
                        image.width() * self._zoom, image.height() * self._zoom)
        if target.intersects(view):
            painter.drawImage(target, image)
        return True

    def _draw_object_layer(self, painter: QPainter, layer, tw: float, th: float) -> None:
        pen = QPen(QColor(layer.color), max(1, self._zoom))
        painter.setPen(pen)
        # Remplissage translucide de la couleur de la couche (donnée de la
        # carte, pas du thème). Qt lit « #rrggbb44 » comme #AARRGGBB : on
        # fixe l'alpha à part.
        fill = QColor(layer.color)
        fill.setAlpha(0x44)
        painter.setBrush(fill)
        for obj in layer.objects:
            if not obj.visible:
                continue
            if obj.gid:
                self.draw_tile_object(painter, obj)
                continue
            if self.isometric:
                self._draw_iso_object(painter, obj, QColor(layer.color), pen)
                continue
            x = self._ox + obj.x * self._zoom
            y = self._oy + obj.y * self._zoom
            w = obj.width  * self._zoom
            h = obj.height * self._zoom
            # Comme Tiled (et le jeu) : l'objet tourne autour de son coin (x, y).
            painter.save()
            if obj.rotation:
                painter.translate(x, y)
                painter.rotate(float(obj.rotation))
                painter.translate(-x, -y)
            if obj.type == "point":
                r = max(3.0, self._zoom * 2)
                painter.drawEllipse(QRectF(x - r, y - r, r*2, r*2))
            elif obj.polygon:
                pts = [QPointF(x + p["x"] * self._zoom,
                               y + p["y"] * self._zoom) for p in obj.polygon]
                painter.drawPolygon(*pts)
            elif obj.type == "ellipse":
                painter.drawEllipse(QRectF(x, y, w, h))
            else:
                painter.drawRect(QRectF(x, y, w, h))
            # Nom
            if obj.name:
                painter.setPen(QColor(layer.color))
                painter.drawText(QPointF(x + 2, y - 2), obj.name)
                painter.setPen(pen)
            painter.restore()

    def tile_object_rect(self, obj) -> QRectF:
        """Rectangle de l'image d'un objet tuile sur le canevas : posée
        au-dessus de son point, centrée dessus en isométrique (comme Tiled)."""
        anchor = self.map_to_widget(float(obj.x), float(obj.y))
        w, h = float(obj.width) * self._zoom, float(obj.height) * self._zoom
        left = anchor.x() - w / 2 if self.isometric else anchor.x()
        return QRectF(left, anchor.y() - h, w, h)

    def draw_tile_object(self, painter: QPainter, obj) -> None:
        """Image d'un objet tuile (un cadre s'il manque l'image)."""
        dest = self.tile_object_rect(obj)
        if not dest.intersects(QRectF(self.rect())) and painter.device() is self:
            return
        ts = self._doc.tileset_for_gid(obj.gid)
        pm = None
        if ts is not None:
            sx, sy, sw, sh = ts.tile_rect(ts.gid_to_local(obj.gid))
            pm = self._cache.get_tile(self._tileset_image(ts), sx, sy, sw, sh)
        if pm is None:
            painter.save()
            painter.setPen(QPen(self._missing_tile, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(dest)
            painter.restore()
            return
        draw_flipped(painter, dest, split_gid(obj.gid)[1],
                     lambda rect, pm=pm: painter.drawPixmap(
                         rect.toRect(),
                         pm.scaled(rect.toRect().size(), Qt.AspectRatioMode.IgnoreAspectRatio,
                                   Qt.TransformationMode.FastTransformation)))

    def _tileset_image(self, ts) -> str:
        """Chemin de l'image d'un jeu de tuiles (relatif à la carte)."""
        key = (self._doc.path, ts.image)
        if key not in self._images:
            img_path = ts.image
            if self._doc.path and not img_path.startswith("/"):
                img_path = str(self._doc.path.parent / img_path)
            self._images[key] = img_path
        return self._images[key]

    def _draw_iso_object(self, painter: QPainter, obj, color: QColor, pen: QPen) -> None:
        """Objet d'une carte isométrique : son contour (espace de la carte) projeté."""
        anchor = self.map_to_widget(float(obj.x), float(obj.y))
        outline = obj.outline()
        if obj.type == "point" or not outline:
            r = max(3.0, self._zoom * 2)
            painter.drawEllipse(QRectF(anchor.x() - r, anchor.y() - r, r * 2, r * 2))
        else:
            painter.drawPolygon(QPolygonF([self.map_to_widget(x, y) for x, y in outline]))
        if obj.name:
            painter.setPen(color)
            painter.drawText(QPointF(anchor.x() + 2, anchor.y() - 2), obj.name)
            painter.setPen(pen)

    def _draw_image_layer(self, painter: QPainter, layer) -> None:
        if not layer.image:
            return
        img_path = layer.image
        if self._doc and self._doc.path and not img_path.startswith("/"):
            img_path = str(self._doc.path.parent / img_path)
        pm = self._cache.get_sheet(img_path)
        if pm is None:
            return
        x = self._ox + layer.offset_x * self._zoom
        y = self._oy + layer.offset_y * self._zoom
        w = pm.width()  * self._zoom
        h = pm.height() * self._zoom
        painter.drawPixmap(QRectF(x, y, w, h).toRect(), pm)

    def _draw_grid(self, painter: QPainter, map_rect: QRectF,
                   tw: float, th: float) -> None:
        pen = QPen(self.grid_pen_color())
        pen.setWidth(0)
        painter.setPen(pen)

        x0 = map_rect.left()
        y0 = map_rect.top()
        x1 = map_rect.right()
        y1 = map_rect.bottom()

        if self._doc and self.geometry_of_map.stagger is not None:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            for tx, ty in self.geometry_of_map.draw_order():
                painter.drawPolygon(self._cells_polygon(tx, ty))
        elif self._doc and self.isometric and self.relief() is not None:
            w, h = self._doc.width, self._doc.height     # lignes posées sur le sol
            corners = [[self._corner_widget(c, r) for c in range(w + 1)] for r in range(h + 1)]
            for col in range(w + 1):
                painter.drawPolyline(QPolygonF([corners[r][col] for r in range(h + 1)]))
            for row in range(h + 1):
                painter.drawPolyline(QPolygonF(corners[row]))
        elif self._doc and self.isometric:
            w, h = self._doc.width, self._doc.height
            for col in range(w + 1):
                painter.drawLine(self._tile_to_widget(col, 0), self._tile_to_widget(col, h))
            for row in range(h + 1):
                painter.drawLine(self._tile_to_widget(0, row), self._tile_to_widget(w, row))
        elif self._doc:
            for col in range(self._doc.width + 1):
                x = x0 + col * tw
                painter.drawLine(QPointF(x, y0), QPointF(x, y1))
            for row in range(self._doc.height + 1):
                y = y0 + row * th
                painter.drawLine(QPointF(x0, y), QPointF(x1, y))

    def _draw_hover(self, painter: QPainter, tw: float, th: float) -> None:
        if self._tool == TOOL_RELIEF:
            self._draw_relief_brush(painter)
            return
        tx, ty = self._mouse_tx, self._mouse_ty
        if tx < 0 or self._doc is None:
            return
        if not (0 <= tx < self._doc.width and 0 <= ty < self._doc.height):
            return
        painter.setPen(QPen(self._hover_border, max(1, self._zoom * 0.5)))
        painter.setBrush(self._hover_fill)
        if self.diamonds:
            painter.drawPolygon(self._cells_polygon(tx, ty))
            return
        rect = self._tile_rect_widget(tx, ty)
        painter.drawRect(rect)

    def _draw_relief_brush(self, painter: QPainter) -> None:
        """Coins que touche le pinceau de relief, et le niveau du coin visé."""
        if self._doc is None or not self.isometric or self._mouse_map is None:
            return
        relief = self.relief() or Relief.of(self._doc, create=True)
        ci, cj = corner_nearest(*self._mouse_map, self._doc.tile_height)
        if not relief.inside(ci, cj):
            return
        theme = ThemeManager.instance()
        dark, light = QColor(theme.get_color("canvas.ants.dark")), theme.get_color("canvas.ants.light")
        dark.setAlpha(170)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(dark, 3))
        fill = QColor(self._accent_color)
        fill.setAlpha(170)
        r = max(3.0, 4 * self._zoom)
        corners = [self._corner_widget(i, j) for i, j in self._relief_corners(ci, cj, relief)]
        for point in corners:                            # un liseré sombre, lisible partout
            painter.drawEllipse(point, r, r)
        painter.setPen(QPen(self._accent_color, 1.5))
        painter.setBrush(fill)
        for point in corners:
            painter.drawEllipse(point, r, r)
        point = self._corner_widget(ci, cj)
        font = QFont()
        font.setPixelSize(13)
        font.setBold(True)
        painter.setFont(font)
        label = QRectF(point.x() + 2 * r, point.y() - 2 * r - 18, 22, 18)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(dark)
        painter.drawRoundedRect(label, 4, 4)
        painter.setPen(light)
        painter.drawText(label, Qt.AlignmentFlag.AlignCenter, str(relief.level(ci, cj)))
        painter.restore()

    def _relief_corners(self, ci: int, cj: int, relief: Relief) -> list[tuple[int, int]]:
        """Coins du pinceau de relief autour du coin ``(ci, cj)``."""
        r = max(0, int(self.relief_radius))
        return [(ci + di, cj + dj) for dj in range(-r, r + 1) for di in range(-r, r + 1)
                if di * di + dj * dj <= r * r + r and relief.inside(ci + di, cj + dj)]

    def _draw_selection(self, painter: QPainter, tw: float, th: float) -> None:
        if not self._sel_rect:
            return
        r = self._sel_rect
        x = self._ox + r.x() * tw
        y = self._oy + r.y() * th
        w = r.width()  * tw
        h = r.height() * th
        pen = QPen(self._accent_color, 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        fill = QColor(self._accent_color)
        fill.setAlpha(25)
        painter.setBrush(fill)
        if self.diamonds:
            painter.drawPolygon(self._cells_polygon(r.x(), r.y(), r.width(), r.height()))
            return
        painter.drawRect(QRectF(x, y, w, h))

    def _draw_stamp_preview(self, painter: QPainter, tw: float, th: float) -> None:
        if not self._doc:
            return
        painter.setOpacity(0.55)
        for row, row_data in enumerate(self._stamp):
            for col, gid in enumerate(row_data):
                if gid == 0:
                    continue
                dtx = self._mouse_tx + col
                dty = self._mouse_ty + row
                if not (0 <= dtx < self._doc.width and 0 <= dty < self._doc.height):
                    continue
                ts = self._doc.tileset_for_gid(gid)
                if ts is None:
                    continue
                local = ts.gid_to_local(gid)
                sx, sy, sw, sh = ts.tile_rect(local)
                img_path = ts.image
                if self._doc.path and not img_path.startswith("/"):
                    img_path = str(self._doc.path.parent / img_path)
                pm = self._cache.get_tile(img_path, sx, sy, sw, sh)
                if pm:
                    dest = self._tile_dest_widget(dtx, dty, sw, sh).toRect()
                    painter.drawPixmap(dest, pm.scaled(
                        dest.size(),
                        Qt.AspectRatioMode.IgnoreAspectRatio,
                        Qt.TransformationMode.FastTransformation))
        painter.setOpacity(1.0)

    # ══════════════════════════════════════════════════════════════════════
    #  SOURIS
    # ══════════════════════════════════════════════════════════════════════

    def mousePressEvent(self, event: QMouseEvent) -> None:
        """Qt : défilement (clic milieu ou Espace + clic), sinon action de l'outil."""
        pos = event.position()

        # Pan : clic milieu OU Space+clic gauche
        if (event.button() == Qt.MouseButton.MiddleButton or
                (self._space_held and event.button() == Qt.MouseButton.LeftButton)):
            self._panning  = True
            self._pan_last = event.pos()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            return

        if event.button() == Qt.MouseButton.LeftButton and self._tool in OBJECT_TOOLS:
            self._objects.press(pos, event.modifiers(), self._tool)
            return

        if self._tool == TOOL_RELIEF and event.button() in (Qt.MouseButton.LeftButton,
                                                             Qt.MouseButton.RightButton):
            self._relief_press(pos, event.button(), event.modifiers())
            return

        if event.button() == Qt.MouseButton.LeftButton:
            tx, ty = self._widget_to_tile(pos.x(), pos.y())
            self._painted_cells.clear()
            self._painting = True
            self._apply_tool(tx, ty)

        elif event.button() == Qt.MouseButton.RightButton:
            # Clic droit → eyedropper rapide
            tx, ty = self._widget_to_tile(pos.x(), pos.y())
            self._eyedrop(tx, ty)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        """Qt : tuile survolée, défilement ou tracé en cours."""
        pos = event.position()

        if self._panning:
            delta = event.pos() - self._pan_last
            self._ox += delta.x()
            self._oy += delta.y()
            self._pan_last = event.pos()
            self.update()
            return

        if self._tool == TOOL_RELIEF and self._doc is not None and self.isometric:
            self._mouse_map = self.widget_to_map(pos.x(), pos.y())
            if self._relief_stroke is not None:
                self._relief_apply()
            self.update()
        tx, ty = self._widget_to_tile(pos.x(), pos.y())
        if tx != self._mouse_tx or ty != self._mouse_ty:
            self._mouse_tx = tx
            self._mouse_ty = ty
            if 0 <= tx < (self._doc.width  if self._doc else 0) and \
               0 <= ty < (self._doc.height if self._doc else 0):
                self.tile_hovered.emit(tx, ty)
            self.update()

        if self._tool in OBJECT_TOOLS:
            self._objects.move(pos, event.modifiers(), self._tool)
            return

        if self._painting and event.buttons() & Qt.MouseButton.LeftButton:
            self._apply_tool(tx, ty)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        """Qt : termine le défilement ou le tracé."""
        if event.button() in (Qt.MouseButton.MiddleButton, Qt.MouseButton.LeftButton):
            if self._panning:
                self._panning = False
                self.setCursor(Qt.CursorShape.CrossCursor)
                return

        if event.button() == Qt.MouseButton.LeftButton and self._tool in OBJECT_TOOLS:
            self._objects.release(event.position(), event.modifiers(), self._tool)
            return

        if self._relief_stroke is not None:
            self._relief_release()
            return

        if event.button() == Qt.MouseButton.LeftButton:
            self._painting = False
            self._painted_cells.clear()

            # Finaliser sélection
            if self._tool == TOOL_SELECT and self._selecting:
                self._selecting = False
                if self._sel_rect:
                    self.selection_changed.emit(self._sel_rect)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """Qt : double-clic (termine un polygone)."""
        if event.button() == Qt.MouseButton.LeftButton and self._tool in OBJECT_TOOLS:
            self._objects.double_click(self._tool)
            return
        super().mouseDoubleClickEvent(event)

    # ── application d'outil ───────────────────────────────────────────────

    def _apply_tool(self, tx: int, ty: int) -> None:
        if self._doc is None:
            return
        if not (0 <= tx < self._doc.width and 0 <= ty < self._doc.height):
            return

        if self._tool == TOOL_PENCIL:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.paint_tile(self._layer_idx, tx, ty, self._current_gid)
                self.tile_painted.emit(self._layer_idx, tx, ty, self._current_gid)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_ERASER:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.erase_tile(self._layer_idx, tx, ty)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_FILL:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.flood_fill(self._layer_idx, tx, ty, self._current_gid)
                self.undo_redo_changed.emit()
                self.update()

        elif self._tool == TOOL_SELECT:
            if not self._selecting:
                self._selecting  = True
                self._sel_start  = (tx, ty)
                self._sel_rect   = QRect(tx, ty, 1, 1)
            else:
                sx, sy = self._sel_start
                x1, y1 = min(sx, tx), min(sy, ty)
                x2, y2 = max(sx, tx), max(sy, ty)
                self._sel_rect = QRect(x1, y1, x2 - x1 + 1, y2 - y1 + 1)
            self.update()

        elif self._tool == TOOL_EYEDROP:
            self._eyedrop(tx, ty)

        elif self._tool == TOOL_TERRAIN:
            if (tx, ty) not in self._painted_cells and self._terrain is not None:
                self._painted_cells.add((tx, ty))
                tileset, wangset, color = self._terrain
                if self._doc.paint_terrain(self._layer_idx, [(tx, ty)], tileset, wangset, color):
                    self.undo_redo_changed.emit()
                    self.update()

        elif self._tool == TOOL_STAMP:
            if (tx, ty) not in self._painted_cells:
                self._painted_cells.add((tx, ty))
                self._doc.paint_stamp(self._layer_idx, tx, ty, self._stamp)
                self.undo_redo_changed.emit()
                self.update()

    # ── outil relief ──────────────────────────────────────────────────────

    def _relief_press(self, pos: QPointF, button, modifiers) -> None:
        """Début d'un coup de pinceau de relief."""
        if self._doc is None or not self.isometric:
            return
        self._mouse_map = self.widget_to_map(pos.x(), pos.y())
        relief = self.relief() or Relief.of(self._doc, create=True)
        ci, cj = corner_nearest(*self._mouse_map, self._doc.tile_height)
        if modifiers & Qt.KeyboardModifier.ShiftModifier:
            mode = "flatten"
        elif modifiers & Qt.KeyboardModifier.ControlModifier:
            mode = "smooth"
        else:
            mode = "lower" if button == Qt.MouseButton.RightButton else "raise"
        self._relief_stroke = {"mode": mode, "before": copy.deepcopy(self._doc.properties),
                               "done": set(), "level": relief.level(ci, cj)}
        self._relief_apply()

    def _relief_apply(self) -> None:
        """Le pinceau passe sur le coin visé : chaque coin n'est touché qu'une
        fois par coup (monter en glissant fait une colline, pas une tour)."""
        stroke, doc = self._relief_stroke, self._doc
        if stroke is None or doc is None or self._mouse_map is None:
            return
        relief = Relief.of(doc, create=True)
        ci, cj = corner_nearest(*self._mouse_map, doc.tile_height)
        corners = [c for c in self._relief_corners(ci, cj, relief) if c not in stroke["done"]]
        if not corners:
            return
        stroke["done"].update(corners)
        mode = stroke["mode"]
        if mode == "flatten":
            relief.flatten(corners, stroke["level"])
        elif mode == "smooth":
            relief.smooth(corners)
        else:
            for i, j in corners:
                relief.raise_corner(i, j, 1 if mode == "raise" else -1)
        relief.write(doc)
        self._relief_cache = None
        self.update()

    def _relief_release(self) -> None:
        """Fin du coup de pinceau : annulable d'un bloc."""
        stroke, self._relief_stroke = self._relief_stroke, None
        if stroke is not None and self._doc is not None:
            self._doc.record_properties(stroke["before"], translate("TileMapEd", "Elevation"))
            self._relief_cache = None
            self.undo_redo_changed.emit()
            self.update()

    def _eyedrop(self, tx: int, ty: int) -> None:
        if self._doc is None:
            return
        layer = self._doc.layer_at(self._layer_idx)
        if not hasattr(layer, "data"):
            return
        gid = layer.get(tx, ty)
        if gid != 0:
            self._current_gid = gid
            self.tile_picked.emit(gid)

    # ══════════════════════════════════════════════════════════════════════
    #  ZOOM / PAN
    # ══════════════════════════════════════════════════════════════════════

    def wheelEvent(self, event: QWheelEvent) -> None:
        """Qt : zoom centré sur le curseur."""
        if self._doc is None:
            return
        delta  = event.angleDelta().y()
        factor = self.wheel_factor if delta > 0 else 1 / self.wheel_factor
        new_zoom = max(ZOOM_MIN, min(ZOOM_MAX, self._zoom * factor))
        if new_zoom == self._zoom:
            return

        # Centrer le zoom sur la position de la souris
        mx = event.position().x()
        my = event.position().y()
        ratio = new_zoom / self._zoom
        self._ox = mx - ratio * (mx - self._ox)
        self._oy = my - ratio * (my - self._oy)
        self._zoom = new_zoom
        self.update()
        self.zoom_changed.emit(self._zoom)

    def zoom_in(self) -> None:
        """Zoom avant d'un cran."""
        self._wheel_step(+1)

    def zoom_out(self) -> None:
        """Zoom arrière d'un cran."""
        self._wheel_step(-1)

    def zoom_reset(self) -> None:
        """Zoom 1:1, carte centrée."""
        self._zoom = 1.0
        self._center_map()
        self.update()
        self.zoom_changed.emit(self._zoom)

    def zoom_fit(self) -> None:
        """Ajuste le zoom pour voir toute la carte."""
        if not self._doc:
            return
        width, height = self.geometry_of_map.size
        zx = self.width()  / max(1.0, width)
        zy = self.height() / max(1.0, height)
        self._zoom = max(ZOOM_MIN, min(ZOOM_MAX, min(zx, zy) * 0.9))
        self._center_map()
        self.update()
        self.zoom_changed.emit(self._zoom)

    def _wheel_step(self, sign: int) -> None:
        cx, cy = self.width() / 2, self.height() / 2
        factor = (1 + ZOOM_STEP) if sign > 0 else (1 - ZOOM_STEP)
        new_zoom = max(ZOOM_MIN, min(ZOOM_MAX, self._zoom * factor))
        ratio = new_zoom / self._zoom
        self._ox = cx - ratio * (cx - self._ox)
        self._oy = cy - ratio * (cy - self._oy)
        self._zoom = new_zoom
        self.update()
        self.zoom_changed.emit(self._zoom)

    # ── clavier ───────────────────────────────────────────────────────────

    def keyPressEvent(self, event: QKeyEvent) -> None:
        """Qt : Espace maintenu = mode défilement ; touches des outils d'objets."""
        if self._tool in OBJECT_TOOLS and self._objects.key(event, self._tool):
            return
        if event.key() == Qt.Key.Key_Space:
            self._space_held = True
            self.setCursor(Qt.CursorShape.OpenHandCursor)
        elif event.key() == Qt.Key.Key_Escape:
            self._sel_rect   = None
            self._sel_start  = None
            self._selecting  = False
            self.update()
        else:
            super().keyPressEvent(event)

    def keyReleaseEvent(self, event: QKeyEvent) -> None:
        """Qt : relâcher Espace quitte le mode défilement."""
        if event.key() == Qt.Key.Key_Space:
            self._space_held = False
            self.setCursor(Qt.CursorShape.CrossCursor)
        else:
            super().keyReleaseEvent(event)

    # ── API publique ──────────────────────────────────────────────────────

    def invalidate_cache(self) -> None:
        """Oublie les images des jeux de tuiles (fichier modifié, jeu ajouté…)."""
        self._cache.invalidate()
        self.update()

    def clear_selection(self) -> None:
        """Supprime la sélection rectangulaire."""
        self._sel_rect  = None
        self._sel_start = None
        self.update()

    @property
    def selection(self) -> QRect | None:
        """Sélection rectangulaire en tuiles (``None`` : aucune)."""
        return self._sel_rect

    @property
    def zoom(self) -> float:
        """Zoom courant (1.0 : taille réelle des tuiles)."""
        return self._zoom