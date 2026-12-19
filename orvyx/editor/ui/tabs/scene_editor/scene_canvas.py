"""
orvyx/editor/ui/tabs/scene_editor/scene_canvas.py

Canvas de SceneEd — rendu 2D de la scène avec QPainter.

Fonctionnalités :
  - Rendu des entités (cartes, sprites, colliders, caméras)
  - Grille réglable avec snap
  - Sélection par clic / rectangle de sélection
  - Déplacement d'entité au drag
  - Pan (molette ou outil pan)
  - Zoom molette / ctrl+molette
  - Gizmo de transform (bounding box + poignées)
  - Coordonnées monde ↔ écran

Couleurs : rôles du ThemeManager. Ce qui est dessiné sur la scène (grille,
entités, libellés) est éclairci ou assombri selon la couleur de fond propre à
la scène, qui ne suit pas le thème de l'éditeur.
"""

from __future__ import annotations
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate

import math
from dataclasses import replace
from pathlib import Path
from typing import TYPE_CHECKING

from PySide6.QtWidgets import QWidget, QSizePolicy
from PySide6.QtGui import (
    QPainter, QPen, QBrush, QColor, QFont, QFontMetricsF, QImage, QPolygonF,
    QTransform,
)
from PySide6.QtCore import (
    Qt, QPointF, QRectF, QSizeF,
    Signal,
)

from orvyx.core.scene import (
    SceneDocument, EntityData,
)
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.scene_editor.ai_overlay import AIOverlay
from orvyx.editor.ui.tabs.scene_editor.shooter_overlay import ShooterOverlay
from orvyx.editor.ui.tabs.scene_editor.entity_labels import (
    BADGE_R, badge_icon, place_labels, spread_badges,
)
from orvyx.core import parallax as calc_parallax
from orvyx.core.isometric import IsoProjection
from orvyx.editor.ui.tabs.scene_editor.sprite_images import SpriteImageCache
from orvyx.editor.ui.tabs.scene_editor.tilemap_images import TilemapImageCache

if TYPE_CHECKING:
    pass


# ── Constantes ────────────────────────────────────────────────────────────────

GRID_BASE      = 32          # taille de grille par défaut (px monde)
HANDLE_SIZE    = 8           # taille des poignées de gizmo
ENTITY_RADIUS  = 10          # rayon placeholder entité sans sprite
CAMERA_W       = 80          # largeur placeholder caméra
CAMERA_H       = 56
SELECT_ALPHA   = 40          # alpha du rectangle de sélection
LABEL_PX       = 11          # taille du texte des étiquettes
LABEL_PAD      = 2           # marge autour du texte d'une étiquette
LABEL_MARGIN   = 200         # au-delà du bord de la vue, plus d'étiquette à placer
BADGE_ICON_PX  = 13          # taille de l'icône d'un badge

TOOL_SELECT = "select"
TOOL_MOVE   = "move"
TOOL_PAN    = "pan"
TOOL_ZOOM   = "zoom"


# ══════════════════════════════════════════════════════════════════════════════
#  SceneCanvasWidget
# ══════════════════════════════════════════════════════════════════════════════

class SceneCanvasWidget(QWidget):
    """
    Vue 2D de la scène.

    Signaux vers SceneEditorTab :
        entity_selected(uid | None)
        entity_moved(uid, x, y)
        coords_changed(x, y)          — coordonnées monde sous le curseur
    """

    selection_changed = Signal(list)   # list[str]
    entity_moved    = Signal(str, float, float)
    coords_changed  = Signal(float, float)
    zoom_changed    = Signal(float)
    asset_dropped   = Signal(str, float, float)   # fichier image/sprite déposé, position monde

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.ArrowCursor)
        self.setAcceptDrops(True)                  # images glissées depuis le panneau Projet

        self._drag_undo_pushed  = False

        # ── Document ──────────────────────────────────────────────────────────
        self._doc: SceneDocument | None = None
        self._selected_uid: str | None  = None

        # ── Caméra / viewport ─────────────────────────────────────────────────
        self._offset   = QPointF(0.0, 0.0)   # translation monde→écran
        self._zoom     = 1.0
        self._min_zoom = 0.05
        self._max_zoom = 16.0

        # ── Options affichage ─────────────────────────────────────────────────
        self._show_grid      = True
        self._snap_to_grid   = False
        self._grid_size      = GRID_BASE
        self._grid_color     = QColor()        # invalide : automatique (selon le fond)
        self._background     = QColor()        # invalide : couleur du thème
        #: Facteur de zoom par cran de molette (réglage « Zoom à la molette »).
        self.wheel_factor    = 1.15
        self._show_colliders = True
        self._show_cameras   = True
        self._show_all_labels = True     # sinon : survol et sélection seulement
        self._hover_uid: str | None = None

        # ── Badges des entités sans image (uid → rectangle de la vue) ────────
        self._badges: dict[str, QRectF] = {}

        # ── Vue : recadrage automatique tant que l'utilisateur ne zoome pas ──
        self._auto_fit  = True
        self._view_size = (0, 0)       # dernière taille connue (grab() renvoie des resize)

        # ── Images des sprites (chemins relatifs à la racine du projet) ─────
        self._asset_root: Path | None = None
        self._sprite_images = SpriteImageCache()
        self._iso_rects: dict[str, QRectF] | None = None      # le temps d'un dessin
        self._tilemap_images = TilemapImageCache()
        self._iso: IsoProjection | None = None     # scène isométrique (voir projection)
        self._iso_cell = 0.0
        self._ai_overlay = AIOverlay()
        self._shooter_overlay = ShooterOverlay()
        #: État choisi dans le panneau « États de l'IA » (dessin de l'IA de la sélection).
        self.ai_state_provider = None

        # ── État souris ───────────────────────────────────────────────────────
        self._tool              = TOOL_SELECT
        self._mouse_down        = False
        self._mouse_btn         = Qt.MouseButton.NoButton
        self._drag_start_screen = QPointF()
        self._drag_start_world  = QPointF()
        self._is_dragging_entity= False
        self._is_panning        = False
        self._pan_start_offset  = QPointF()
        self._rubber_start      = QPointF()   # coin de départ du lasso
        self._is_rubber_band    = False
        self._rubber_rect       = QRectF()

        # ── Sélection multiple ───────────────────────────────────────────────
        self._selected_uids: set[str] = set()
        self._drag_origin_by_uid: dict[str, QPointF] = {}
        self._rubber_additive   = False

        # ── Transform interactif (resize / rotate) ───────────────────────────
        self._active_handle: str | None = None
        self._is_transforming           = False
        self._transform_start_size      = (0.0, 0.0)
        self._transform_undo_pushed     = False
        self._drag_undo_pushed          = False

        self.apply_theme()

    # ──────────────────────────────────────────────────────────────────────────
    #  API publique
    # ──────────────────────────────────────────────────────────────────────────

    def set_document(self, doc: SceneDocument | None) -> None:
        """Affiche ``doc``. Une autre scène est recadrée ; la même (après une
        modification, une annulation…) garde le zoom et le défilement."""
        if doc is not self._doc:
            self._doc = doc
            self._auto_fit = True
            self._fit_scene()
        self.update()

    @property
    def zoom(self) -> float:
        """Zoom courant (1.0 : un pixel monde par pixel écran)."""
        return self._zoom

    @property
    def auto_fit(self) -> bool:
        """La scène est-elle recadrée automatiquement (tant que l'utilisateur ne zoome pas) ?"""
        return self._auto_fit

    def set_asset_root(self, root: str | Path | None) -> None:
        """Racine du projet : les chemins relatifs des sprites en partent."""
        self._asset_root = Path(root) if root else None
        self._sprite_images.clear()
        self._tilemap_images.clear()
        self.update()

    def set_selection(self, uids: list[str]) -> None:
        """Entités sélectionnées (la dernière reçoit les poignées de transformation)."""
        self._selected_uids = set(uids)
        self._selected_uid  = uids[-1] if uids else None
        self.update()

    def set_selected(self, uid: str | None) -> None:
        """Compat : sélection mono-entité."""
        self.set_selection([uid] if uid else [])

    def set_tool(self, tool: str) -> None:
        """Outil de la vue : ``select``, ``move``, ``pan`` ou ``zoom`` (curseur assorti)."""
        self._tool = tool
        cursors = {
            TOOL_SELECT: Qt.CursorShape.ArrowCursor,
            TOOL_MOVE:   Qt.CursorShape.SizeAllCursor,
            TOOL_PAN:    Qt.CursorShape.OpenHandCursor,
            TOOL_ZOOM:   Qt.CursorShape.CrossCursor,
        }
        self.setCursor(cursors.get(tool, Qt.CursorShape.ArrowCursor))

    def set_grid(self, enabled: bool, size: int = GRID_BASE) -> None:
        """Affiche ou masque la grille ; ``size`` : pas de la grille (px monde, 4 minimum)."""
        self._show_grid = enabled
        self._grid_size = max(4, size)
        self.update()

    def set_grid_size(self, size: int) -> None:
        """Pas de la grille et de l'aimant (px monde, 4 minimum)."""
        self._grid_size = max(4, int(size))
        self.update()

    def set_grid_color(self, color: str) -> None:
        """Couleur de la grille (``""`` : automatique, lisible sur le fond de la scène)."""
        self._grid_color = QColor(color) if color else QColor()
        self.update()

    def set_background(self, color: str) -> None:
        """Couleur autour de la scène (``""`` : celle du thème)."""
        self._background = QColor(color) if color else QColor()
        self.update()

    def set_snap(self, enabled: bool) -> None:
        """Active l'aimantation des déplacements et redimensionnements à la grille."""
        self._snap_to_grid = enabled

    def set_show_colliders(self, enabled: bool) -> None:
        """Affiche ou masque les colliders."""
        self._show_colliders = enabled
        self.update()

    def set_show_cameras(self, enabled: bool) -> None:
        """Affiche ou masque les caméras (cadre de leur champ)."""
        self._show_cameras = enabled
        self.update()

    def set_show_all_labels(self, enabled: bool) -> None:
        """Nom de toutes les entités, ou seulement de l'entité survolée et de
        la sélection."""
        self._show_all_labels = enabled
        self.update()

    def zoom_fit(self) -> None:
        """Recadre la scène dans la vue et repasse en recadrage automatique."""
        self._auto_fit = True
        self._fit_scene()
        self.update()

    def zoom_reset(self) -> None:
        """Zoom 1:1, scène centrée."""
        self._auto_fit = False
        self._set_zoom(1.0)
        self._center_scene()
        self.update()

    def zoom_in(self) -> None:
        """Zoom avant (×1,25) autour du centre de la vue."""
        self._apply_zoom(self._zoom * 1.25,
                         QPointF(self.width() / 2, self.height() / 2))

    def zoom_out(self) -> None:
        """Zoom arrière (×0,8) autour du centre de la vue."""
        self._apply_zoom(self._zoom * 0.8,
                         QPointF(self.width() / 2, self.height() / 2))

    def apply_theme(self, theme_name: str | None = None) -> None:
        """Relit les couleurs du thème courant (``theme_name`` : ignoré, compatibilité)."""
        t = ThemeManager.instance()
        self._bg_color           = t.get_color("window.bg")       # autour de la scène
        self._default_scene_bg   = t.get_color("canvas.bg")
        self._scene_border_color = t.get_color("canvas.border")
        self._no_scene_color     = t.get_color("text.dim")
        self._entity_base        = t.get_color("scene.entity")
        self._sel_base           = t.get_color("scene.selection")
        self._collider_base      = t.get_color("scene.collider")
        self._camera_base        = t.get_color("scene.camera")
        self._ink_light          = t.get_color("canvas.ants.light")
        self._ink_dark           = t.get_color("canvas.ants.dark")
        self._handle_border      = t.get_color("canvas.ants.light")
        self.update()

    # ── Couleurs lisibles sur le fond de la scène ─────────────────────────────

    def _scene_bg(self) -> QColor:
        bg = QColor(self._doc.bg_color) if self._doc is not None else QColor()
        return bg if bg.isValid() else QColor(self._default_scene_bg)

    def _scene_is_dark(self) -> bool:
        return self._scene_bg().lightnessF() < 0.5

    def _on_scene(self, color: QColor) -> QColor:
        """``color`` éclaircie sur un fond de scène sombre, assombrie sur un clair."""
        c = QColor(color)
        if self._scene_is_dark():
            return c.lighter(150) if c.lightnessF() < 0.55 else c
        return c.darker(160) if c.lightnessF() > 0.45 else c

    def _grid_pens(self) -> tuple[QColor, QColor]:
        """Couleurs des lignes de la grille : ordinaire et accentuée (une sur quatre)."""
        if self._grid_color.isValid():
            line, accent = QColor(self._grid_color), QColor(self._grid_color)
            line.setAlpha(70)
            accent.setAlpha(150)
            return line, accent
        return self._grid_ink(22), self._grid_ink(48)

    def _grid_ink(self, alpha: int) -> QColor:
        c = QColor(self._ink_light if self._scene_is_dark() else self._ink_dark)
        c.setAlpha(alpha)
        return c

    @property
    def _entity_color(self) -> QColor:
        return self._on_scene(self._entity_base)

    @property
    def _sel_color(self) -> QColor:
        return self._on_scene(self._sel_base)

    @property
    def _gizmo_color(self) -> QColor:
        return self._sel_color

    @property
    def _collider_color(self) -> QColor:
        return self._on_scene(self._collider_base)

    @property
    def _camera_color(self) -> QColor:
        return self._on_scene(self._camera_base)

    @property
    def _label_color(self) -> QColor:
        return self._grid_ink(190)             # blanc ou noir selon le fond de la scène

    # ──────────────────────────────────────────────────────────────────────────
    #  Coordonnées monde ↔ écran
    # ──────────────────────────────────────────────────────────────────────────

    @property
    def projection(self) -> IsoProjection | None:
        """Projection de l'affichage si la scène a une carte isométrique
        (la première carte visible), ``None`` sinon. Le monde reste l'espace
        de la carte : les positions des entités y sont, seul le dessin est projeté."""
        return self._iso

    def _refresh_projection(self) -> None:
        """Relit l'orientation de la première carte de la scène."""
        self._iso, self._iso_cell = None, 0.0
        if self._doc is None:
            return
        for entity in self._doc.all_entities():
            tm = entity.get_component("TilemapRenderer")
            if tm is None or not entity.visible or not tm.props.get("visible", True):
                continue
            info = self._tilemap_images.geometry(str(tm.props.get("asset", "") or ""),
                                                 self._asset_root)
            if info is None:
                continue
            geometry = info[0]
            if geometry.isometric:
                self._iso, self._iso_cell = geometry.projection, geometry.cell_size[0]
                relief = self._tilemap_images.relief(str(tm.props.get("asset", "") or ""),
                                                     self._asset_root)
                if relief is not None:            # les entités posées sur les collines
                    self._iso = replace(self._iso, ground=_ground(entity, relief))
            return

    def _display(self, wx: float, wy: float) -> tuple[float, float]:
        """Point du monde → point affiché (projeté si la scène est isométrique)."""
        return self._iso.to_screen(wx, wy) if self._iso is not None else (wx, wy)

    def display_to_screen(self, dx: float, dy: float) -> QPointF:
        """Point affiché → point de la vue (zoom et défilement)."""
        return QPointF(dx * self._zoom + self._offset.x(), dy * self._zoom + self._offset.y())

    def world_to_screen(self, wx: float, wy: float) -> QPointF:
        """Point monde → point de la vue (pixels)."""
        return self.display_to_screen(*self._display(wx, wy))

    def screen_to_world(self, sx: float, sy: float) -> QPointF:
        """Point de la vue (pixels) → point monde."""
        dx, dy = (sx - self._offset.x()) / self._zoom, (sy - self._offset.y()) / self._zoom
        if self._iso is not None:
            dx, dy = self._iso.to_map(dx, dy)
        return QPointF(dx, dy)

    def _snap(self, x: float, y: float) -> tuple[float, float]:
        if not self._snap_to_grid:
            return x, y
        if self._iso is not None:              # au centre des cases de la carte
            c = self._iso_cell
            return math.floor(x / c) * c + c / 2, math.floor(y / c) * c + c / 2
        g = self._grid_size
        return round(x / g) * g, round(y / g) * g

    def _iso_bounds(self) -> QRectF | None:
        """Rectangle affiché des cartes (scène isométrique), ``None`` sinon."""
        if self._iso is None or self._doc is None:
            return None
        rects = [self._map_display_rect(e) for e in self._doc.all_entities()]
        rects = [r for r in rects if r is not None]
        if not rects:
            return None
        bounds = rects[0]
        for r in rects[1:]:
            bounds = bounds.united(r)
        return bounds

    # ──────────────────────────────────────────────────────────────────────────
    #  Positionnement vue
    # ──────────────────────────────────────────────────────────────────────────

    def _fit_scene(self) -> None:
        if self._doc is None or self.width() == 0 or self.height() == 0:
            return
        self._refresh_projection()
        sw, sh = self.width(), self.height()
        dw, dh = self._doc.width, self._doc.height
        bounds = self._iso_bounds()
        if bounds is not None:                 # isométrique : la carte entière
            dw, dh = bounds.width(), bounds.height()
        padding = 40
        zoom_x = (sw - padding * 2) / max(dw, 1)
        zoom_y = (sh - padding * 2) / max(dh, 1)
        self._set_zoom(max(self._min_zoom, min(zoom_x, zoom_y)))
        self._center_scene()

    def _set_zoom(self, zoom: float) -> None:
        if zoom != self._zoom:
            self._zoom = zoom
            self.zoom_changed.emit(zoom)

    def _center_scene(self) -> None:
        if self._doc is None:
            return
        dw, dh = self._doc.width, self._doc.height
        sw, sh = self.width(), self.height()
        bounds = self._iso_bounds()
        if bounds is not None:
            self._offset = QPointF((sw - bounds.width() * self._zoom) / 2 - bounds.x() * self._zoom,
                                   (sh - bounds.height() * self._zoom) / 2 - bounds.y() * self._zoom)
            return
        self._offset = QPointF(
            (sw - dw * self._zoom) / 2,
            (sh - dh * self._zoom) / 2,
        )

    def _apply_zoom(self, new_zoom: float, pivot: QPointF) -> None:
        self._auto_fit = False                     # l'utilisateur choisit son zoom
        new_zoom = max(self._min_zoom, min(self._max_zoom, new_zoom))
        ratio = new_zoom / self._zoom
        self._offset = QPointF(
            pivot.x() - ratio * (pivot.x() - self._offset.x()),
            pivot.y() - ratio * (pivot.y() - self._offset.y()),
        )
        self._set_zoom(new_zoom)
        self.update()

    # ──────────────────────────────────────────────────────────────────────────
    #  Entités — bounding box
    # ──────────────────────────────────────────────────────────────────────────

    def _entity_world_rect(self, entity: EntityData) -> QRectF:
        """Bounding box monde de l'entité (utilisée pour la sélection)."""
        w, h = ENTITY_RADIUS * 2, ENTITY_RADIUS * 2

        tilemap = self._tilemap_image(entity)
        if tilemap is not None:                # carte : coin haut-gauche à la position
            mw, mh = self._sprite_size(entity, tilemap)
            return QRectF(entity.x, entity.y, mw, mh)

        sprite = entity.get_component("Sprite")
        if sprite:
            # BoxCollider s'il y en a un (ses poignées le redimensionnent),
            # sinon la taille de l'image, sinon 32×32
            bc = entity.get_component("BoxCollider")
            img = self._sprite_image(entity)
            if bc:
                w = float(bc.props.get("width",  32))
                h = float(bc.props.get("height", 32))
            elif img is not None:
                w, h = self._sprite_size(entity, img)
            else:
                w, h = 32.0, 32.0

        cam = entity.get_component("Camera")
        if cam:
            w, h = float(CAMERA_W), float(CAMERA_H)

        return QRectF(entity.x - w / 2, entity.y - h / 2, w, h)

    # ── Badges (entités sans image) ───────────────────────────────────────────

    def _has_badge(self, entity: EntityData) -> bool:
        """L'entité est-elle montrée par un badge ? (Pas d'image ni de carte ;
        une caméra a son badge dans le coin de son cadre, si les caméras se voient.)"""
        if entity.has_component("Camera"):
            return self._show_cameras
        if entity.has_component("Sprite") or self._tilemap_image(entity) is not None:
            return False
        return True

    def _camera_frame(self, entity: EntityData) -> QRectF:
        """Cadre de la vue d'une caméra, dans la vue de ScenEd."""
        comp = entity.get_component("Camera")
        z = float(comp.props.get("zoom", 1.0) or 1.0) if comp else 1.0
        if self._doc:
            fw, fh = self._doc.width * self._zoom / z, self._doc.height * self._zoom / z
        else:
            fw, fh = CAMERA_W * self._zoom, CAMERA_H * self._zoom
        center = self.world_to_screen(entity.x, entity.y)
        bounds = self._iso_camera_bounds()
        if bounds is not None:                 # comme en jeu : gardé dans la carte
            dx, dy = self._display(entity.x, entity.y)
            vw, vh = fw / self._zoom, fh / self._zoom
            center = self.display_to_screen(_clamp_axis(dx, bounds.x(), bounds.width(), vw),
                                            _clamp_axis(dy, bounds.y(), bounds.height(), vh))
        return QRectF(center.x() - fw / 2, center.y() - fh / 2, fw, fh)

    def _iso_camera_bounds(self) -> QRectF | None:
        """Limites de la caméra en jeu (scène isométrique) : le rectangle
        affiché qui contient le losange des cartes, sans les tuiles qui
        dépassent en haut ; ``None`` hors isométrique."""
        if self._iso is None or self._doc is None:
            return None
        bounds = None
        for entity in self._doc.all_entities():
            tm = entity.get_component("TilemapRenderer")
            if tm is None or self._tilemap_image(entity) is None:
                continue
            info = self._tilemap_images.geometry(str(tm.props.get("asset", "") or ""),
                                                 self._asset_root)
            if info is None or not info[0].isometric:
                continue
            mw, mh = info[0].map_size
            rect = QRectF(*self._iso.screen_bounds((entity.x, entity.y, mw, mh)))
            bounds = rect if bounds is None else bounds.united(rect)
        return bounds

    def _update_badges(self) -> dict[str, QRectF]:
        """Recalcule la place des badges (vue courante) : ceux d'un même point
        se rangent côte à côte."""
        anchors = []
        if self._doc is not None:
            for entity in self._doc.all_entities():
                if not entity.visible or not self._has_badge(entity):
                    continue
                if entity.has_component("Camera"):       # coin du cadre : le joueur reste visible
                    frame = self._camera_frame(entity)
                    point = frame.topLeft() + QPointF(BADGE_R + 4, BADGE_R + 4)
                else:
                    point = self.world_to_screen(entity.x, entity.y)
                anchors.append((entity.uid, point))
        self._badges = spread_badges(anchors)
        return self._badges

    def _entity_screen_rect(self, entity: EntityData) -> QRectF:
        if entity.uid in self._badges and self._has_badge(entity):
            return QRectF(self._badges[entity.uid])
        if self._iso is not None:
            cache = self._iso_rects
            if cache is None:
                return self._iso_entity_rect(entity)
            if entity.uid not in cache:
                cache[entity.uid] = self._iso_entity_rect(entity)
            return QRectF(cache[entity.uid])
        r = self._entity_world_rect(entity)
        tl = self.world_to_screen(r.left(),  r.top())
        br = self.world_to_screen(r.right(), r.bottom())
        return QRectF(tl, br)

    def _iso_entity_rect(self, entity: EntityData) -> QRectF:
        """Rectangle à l'écran d'une entité d'une scène isométrique : la carte
        entière, ou l'image posée sur ses pieds (sa position)."""
        rect = self._map_display_rect(entity)
        if rect is not None:
            tl = self.display_to_screen(rect.x(), rect.y())
            return QRectF(tl.x(), tl.y(), rect.width() * self._zoom, rect.height() * self._zoom)
        feet = self.world_to_screen(entity.x, entity.y)
        img = self._sprite_image(entity) if entity.has_component("Sprite") else None
        if img is not None:
            w, h = (abs(v) * self._zoom for v in self._sprite_size(entity, img))
        elif entity.has_component("Sprite"):
            w = h = 32 * self._zoom
        else:
            r = ENTITY_RADIUS * self._zoom
            return QRectF(feet.x() - r, feet.y() - r, 2 * r, 2 * r)
        bottom = feet.y() + self._foot(entity, img) * self._zoom
        return QRectF(feet.x() - w / 2, bottom - h, w, h)

    def _map_display_rect(self, entity: EntityData) -> QRectF | None:
        """Rectangle affiché de la carte que porte ``entity`` (scène isométrique)."""
        tm = entity.get_component("TilemapRenderer")
        img = self._tilemap_image(entity) if tm is not None else None
        info = self._tilemap_images.geometry(str(tm.props.get("asset", "") or ""),
                                             self._asset_root) if img is not None else None
        if info is None or self._iso is None:
            return None
        geometry, top = info
        w, h = self._sprite_size(entity, img)
        t = entity.get_component("Transform")
        sx = float(t.props.get("scale_x", 1.0)) if t else 1.0
        sy = float(t.props.get("scale_y", 1.0)) if t else 1.0
        ox, oy = self._iso.flat_screen(entity.x, entity.y)
        if geometry.isometric:
            ox, oy = ox - geometry.origin_x * sx, oy - top * sy
        return QRectF(ox, oy, w, h)

    def _entity_at_screen(self, pos: QPointF) -> EntityData | None:
        """Retourne l'entité la plus proche du point écran (top-level en dernier = prioritaire)."""
        if self._doc is None:
            return None
        badges = self._update_badges()
        entities = [e for e in self._doc.all_entities() if not e.locked and e.visible]
        for entity in reversed(entities):                    # badges d'abord (petits, au-dessus)
            if entity.uid in badges and badges[entity.uid].contains(pos):
                return entity
        hit = None
        for entity in entities:
            if entity.uid in badges or entity.has_component("Camera"):
                continue                                     # caméra : par son badge seulement
            if self._entity_screen_rect(entity).contains(pos):
                hit = entity
        return hit

    def _entity_resizable(self, entity: EntityData) -> bool:
        if self._has_badge(entity):
            return False
        return entity.has_component("BoxCollider") or entity.has_component("CircleCollider")

    def _to_entity_local(self, entity: EntityData, pos: QPointF) -> QPointF:
        """Convertit un point écran dans le repère non-tourné de l'entité."""
        t = entity.get_component("Transform")
        rotation = float(t.props.get("rotation", 0.0)) if t else 0.0
        if not rotation:
            return pos
        center = self.world_to_screen(entity.x, entity.y)
        transform = QTransform()
        transform.translate(center.x(), center.y())
        transform.rotate(-rotation)
        transform.translate(-center.x(), -center.y())
        return transform.map(pos)

    def _handle_rects(self, entity: EntityData) -> dict[str, QRectF]:
        rect = self._entity_screen_rect(entity)
        hs = HANDLE_SIZE
        handles: dict[str, QRectF] = {}

        if self._entity_resizable(entity):
            pts = {
                "tl": rect.topLeft(),  "tr": rect.topRight(),
                "bl": rect.bottomLeft(), "br": rect.bottomRight(),
                "t": QPointF(rect.center().x(), rect.top()),
                "b": QPointF(rect.center().x(), rect.bottom()),
                "l": QPointF(rect.left(),  rect.center().y()),
                "r": QPointF(rect.right(), rect.center().y()),
            }
            for k, p in pts.items():
                handles[k] = QRectF(p.x() - hs / 2, p.y() - hs / 2, hs, hs)

        rotate_pt = QPointF(rect.center().x(), rect.top() - 20)
        handles["rotate"] = QRectF(rotate_pt.x() - hs / 2, rotate_pt.y() - hs / 2, hs, hs)
        return handles

    def _handle_at_screen(self, pos: QPointF) -> str | None:
        if len(self._selected_uids) != 1 or self._doc is None:
            return None
        entity = self._doc.find_entity(next(iter(self._selected_uids)))
        if not entity:
            return None
        local_pos = self._to_entity_local(entity, pos)
        for name, rect in self._handle_rects(entity).items():
            if rect.contains(local_pos):
                return name
        return None

    def _update_transform(self, pos: QPointF) -> None:
        if not self._doc or not self._selected_uid:
            return
        entity = self._doc.find_entity(self._selected_uid)
        if not entity:
            return

        if not self._transform_undo_pushed:
            text = (QT_TRANSLATE_NOOP("SceneEd", "Rotate {name}") if self._active_handle == "rotate"
                    else QT_TRANSLATE_NOOP("SceneEd", "Resize {name}"))
            self._doc.push_undo(translate("SceneEd", text).format(name=entity.name))
            self._transform_undo_pushed = True

        if self._active_handle == "rotate":
            center = self.world_to_screen(entity.x, entity.y)
            dx = pos.x() - center.x()
            dy = pos.y() - center.y()
            angle = math.degrees(math.atan2(dy, dx)) + 90.0
            t = entity.get_component("Transform")
            if t:
                t.props["rotation"] = round(angle, 1)
            self.update()
            return

        # Resize : calcul dans le repère local (non tourné) de l'entité
        local_pos   = self._to_entity_local(entity, pos)
        local_world = self.screen_to_world(local_pos.x(), local_pos.y())
        dx = local_world.x() - entity.x
        dy = local_world.y() - entity.y

        bc = entity.get_component("BoxCollider")
        cc = entity.get_component("CircleCollider")

        if bc:
            w0, h0 = self._transform_start_size
            new_w, new_h = w0, h0
            if "l" in self._active_handle or "r" in self._active_handle:
                new_w = max(2.0, abs(dx) * 2)
            if "t" in self._active_handle or "b" in self._active_handle:
                new_h = max(2.0, abs(dy) * 2)
            if self._snap_to_grid:
                new_w = max(self._grid_size, round(new_w / self._grid_size) * self._grid_size)
                new_h = max(self._grid_size, round(new_h / self._grid_size) * self._grid_size)
            bc.props["width"]  = new_w
            bc.props["height"] = new_h
        elif cc:
            new_r = max(1.0, math.hypot(dx, dy))
            if self._snap_to_grid:
                new_r = max(self._grid_size / 2, round(new_r / self._grid_size) * self._grid_size)
            cc.props["radius"] = new_r

        self.update()

    # ──────────────────────────────────────────────────────────────────────────
    #  Événements souris
    # ──────────────────────────────────────────────────────────────────────────

    def mousePressEvent(self, event) -> None:
            """Qt : selon l'outil, commence un défilement, un zoom, une transformation
            (poignée), un déplacement d'entité ou un rectangle de sélection.
            """
            pos = QPointF(event.position())
            self._mouse_down = True
            self._mouse_btn  = event.button()
            self._drag_start_screen = pos

            if (event.button() == Qt.MouseButton.MiddleButton
                    or self._tool == TOOL_PAN):
                self._is_panning    = True
                self._pan_start_offset = QPointF(self._offset)
                self.setCursor(Qt.CursorShape.ClosedHandCursor)
                return

            if event.button() != Qt.MouseButton.LeftButton:
                return

            if self._tool == TOOL_ZOOM:
                factor = 1.25 if not (event.modifiers() & Qt.KeyboardModifier.AltModifier) else 0.8
                self._apply_zoom(self._zoom * factor, pos)
                return

            if self._tool in (TOOL_SELECT, TOOL_MOVE):
                # 1) Poignée de transform (resize / rotate) sur la sélection unique
                handle = self._handle_at_screen(pos)
                if handle and self._doc and self._selected_uid:
                    entity = self._doc.find_entity(self._selected_uid)
                    if entity:
                        self._active_handle         = handle
                        self._is_transforming       = True
                        self._transform_undo_pushed = False
                        bc = entity.get_component("BoxCollider")
                        cc = entity.get_component("CircleCollider")
                        if bc:
                            self._transform_start_size = (
                                float(bc.props.get("width", 32)),
                                float(bc.props.get("height", 32)),
                            )
                        elif cc:
                            r = float(cc.props.get("radius", 16))
                            self._transform_start_size = (r * 2, r * 2)
                    return

                # 2) Clic sur une entité
                entity = self._entity_at_screen(pos)
                ctrl = bool(event.modifiers() & Qt.KeyboardModifier.ControlModifier)

                if entity:
                    uids = set(self._selected_uids)
                    if ctrl:
                        if entity.uid in uids:
                            uids.discard(entity.uid)
                        else:
                            uids.add(entity.uid)
                    elif entity.uid not in uids:
                        uids = {entity.uid}
                    # sinon : clic simple sur une entité déjà multi-sélectionnée → garde le groupe

                    self._selected_uids = uids
                    self._selected_uid  = entity.uid if entity.uid in uids else next(iter(uids), None)

                    if entity.uid in uids and self._doc:
                        self._is_dragging_entity = True
                        self._drag_undo_pushed   = False
                        self._drag_origin_by_uid = {
                            u: QPointF(e.x, e.y)
                            for u in uids
                            if (e := self._doc.find_entity(u)) is not None
                        }

                    self.selection_changed.emit(list(self._selected_uids))
                else:
                    if self._tool == TOOL_SELECT:
                        self._is_rubber_band  = True
                        self._rubber_additive = ctrl
                        self._rubber_start    = pos
                        self._rubber_rect     = QRectF(pos, QSizeF(0, 0))
                    else:
                        self._selected_uids = set()
                        self._selected_uid  = None
                        self.selection_changed.emit([])
                self.update()

    def mouseMoveEvent(self, event) -> None:
        """Qt : coordonnées sous le curseur, puis défilement, transformation,
        déplacement ou rectangle de sélection en cours.
        """
        pos = QPointF(event.position())
        world = self.screen_to_world(pos.x(), pos.y())
        self.coords_changed.emit(world.x(), world.y())
        if event.buttons() == Qt.MouseButton.NoButton:   # survol : son nom s'affiche
            hovered = self._entity_at_screen(pos)
            uid = hovered.uid if hovered is not None else None
            if uid != self._hover_uid:
                self._hover_uid = uid
                self.update()

        if self._is_panning:
            delta = pos - self._drag_start_screen
            self._offset = self._pan_start_offset + delta
            self._auto_fit = False
            self.update()
            return

        if self._is_transforming:
            self._update_transform(pos)
            return

        if self._is_dragging_entity and self._drag_origin_by_uid and self._doc:
            if not self._drag_undo_pushed:
                moved = [self._doc.find_entity(u) for u in self._drag_origin_by_uid]
                names = [e.name for e in moved if e is not None]
                label = (translate("SceneEd", "Move {name}").format(name=names[0]) if len(names) == 1
                         else translate("SceneEd", "Move {count} entities").format(count=len(names)))
                self._doc.push_undo(label)
                self._drag_undo_pushed = True
            start = self.screen_to_world(self._drag_start_screen.x(), self._drag_start_screen.y())
            here = self.screen_to_world(pos.x(), pos.y())
            dx, dy = here.x() - start.x(), here.y() - start.y()
            for uid, origin in self._drag_origin_by_uid.items():
                entity = self._doc.find_entity(uid)
                if entity:
                    nx, ny = self._snap(origin.x() + dx, origin.y() + dy)
                    entity.x = nx
                    entity.y = ny
            self.update()
            return

        if self._is_rubber_band:
            self._rubber_rect = QRectF(self._rubber_start, pos).normalized()
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        """Qt : termine l'opération en cours (sélection du rectangle ; un simple
        clic dans le vide désélectionne).
        """
        if self._is_panning:
            self._is_panning = False
            cursor = (Qt.CursorShape.OpenHandCursor
                      if self._tool == TOOL_PAN
                      else Qt.CursorShape.ArrowCursor)
            self.setCursor(cursor)

        if self._is_transforming:
            self._is_transforming       = False
            self._active_handle         = None
            self._transform_undo_pushed = False
            if self._selected_uid and self._doc:
                entity = self._doc.find_entity(self._selected_uid)
                if entity:
                    self.entity_moved.emit(self._selected_uid, entity.x, entity.y)

        if self._is_dragging_entity:
            if self._doc:
                for uid in self._drag_origin_by_uid:
                    entity = self._doc.find_entity(uid)
                    if entity:
                        self.entity_moved.emit(uid, entity.x, entity.y)
            self._is_dragging_entity = False
            self._drag_undo_pushed   = False
            self._drag_origin_by_uid = {}

        if self._is_rubber_band:
            self._is_rubber_band = False
            if self._doc and self._rubber_rect.width() > 3 and self._rubber_rect.height() > 3:
                hits = {
                    e.uid for e in self._doc.all_entities()
                    if not e.locked and self._rubber_rect.intersects(self._entity_screen_rect(e))
                }
                if self._rubber_additive:
                    self._selected_uids = set(self._selected_uids) | hits
                else:
                    self._selected_uids = hits
                self._selected_uid = next(iter(self._selected_uids), None)
                self.selection_changed.emit(list(self._selected_uids))
            elif not self._rubber_additive and self._selected_uids:
                self._selected_uids = set()            # simple clic dans le vide : désélectionne
                self._selected_uid = None
                self.selection_changed.emit([])
            self._rubber_rect = QRectF()
            self.update()

        self._mouse_down = False

    def wheelEvent(self, event) -> None:
        """Qt : zoom sous le curseur."""
        delta  = event.angleDelta().y()
        factor = self.wheel_factor if delta > 0 else (1 / self.wheel_factor)
        self._apply_zoom(self._zoom * factor,
                         QPointF(event.position()))

    # ── Glisser-déposer d'images (panneau Projet, gestionnaire de fichiers) ──

    @staticmethod
    def _dropped_assets(event) -> list[str]:
        from orvyx.editor.ui.common.file_icons import is_scene_asset
        mime = event.mimeData()
        if not mime.hasUrls():
            return []
        return [u.toLocalFile() for u in mime.urls()
                if u.isLocalFile() and is_scene_asset(u.toLocalFile())]

    def dragEnterEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : accepte les images, sprites et modèles d'entités glissés
        (panneau Projet, fichiers)."""
        if self._doc is not None and self._dropped_assets(event):
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : voir :meth:`dragEnterEvent`."""
        self.dragEnterEvent(event)

    def dropEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : émet ``asset_dropped`` pour chaque fichier déposé, à la position
        (aimantée) du dépôt.
        """
        paths = self._dropped_assets(event)
        if self._doc is None or not paths:
            event.ignore()
            return
        world = self.screen_to_world(event.position().x(), event.position().y())
        x, y = self._snap(world.x(), world.y())
        for i, path in enumerate(paths):           # plusieurs fichiers : en léger décalage
            self.asset_dropped.emit(path, x + i * 16, y + i * 16)
        event.acceptProposedAction()

    def leaveEvent(self, event) -> None:
        """Qt : le curseur quitte la vue (coordonnées effacées)."""
        self.coords_changed.emit(-1.0, -1.0)
        if self._hover_uid is not None:
            self._hover_uid = None
            self.update()

    # ──────────────────────────────────────────────────────────────────────────
    #  Resize
    # ──────────────────────────────────────────────────────────────────────────

    def resizeEvent(self, event) -> None:
        """Qt : recadre en mode automatique, sinon garde le même point au centre."""
        super().resizeEvent(event)
        new = (self.width(), self.height())
        old, self._view_size = self._view_size, new
        if new == old:
            return                                 # grab() : pas un vrai changement
        if self._auto_fit or old == (0, 0):
            self._fit_scene()
        else:                                      # garde le même point au centre
            self._offset += QPointF((new[0] - old[0]) / 2, (new[1] - old[1]) / 2)

    # ──────────────────────────────────────────────────────────────────────────
    #  Rendu principal
    # ──────────────────────────────────────────────────────────────────────────

    def showEvent(self, event) -> None:
        """De retour à l'écran : un sprite a pu être modifié entre-temps."""
        self._sprite_images.recheck()
        super().showEvent(event)

    def paintEvent(self, event) -> None:
        """Qt : fond, scène, grille, entités, sélection et rectangle de sélection.
        Le rectangle de chaque entité isométrique est calculé une fois par dessin."""
        self._iso_rects = {}
        try:
            self._paint()
        finally:
            self._iso_rects = None

    def _paint(self) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        # Autour de la scène
        painter.fillRect(self.rect(), self._background if self._background.isValid() else self._bg_color)

        if self._doc is None:
            self._draw_no_scene(painter)
            painter.end()
            return

        self._refresh_projection()
        # Fond de scène
        scene_rect = QRectF(
            self._offset.x(), self._offset.y(),
            self._doc.width  * self._zoom,
            self._doc.height * self._zoom,
        )
        if self._iso is not None:              # isométrique : pas de cadre, le monde est la carte
            painter.fillRect(self.rect(), self._scene_bg())
        else:
            painter.fillRect(scene_rect, self._scene_bg())

            # Bordure de scène
            pen = QPen(self._scene_border_color, 1)
            painter.setPen(pen)
            painter.drawRect(scene_rect)

        # Grille
        if self._show_grid:
            if self._iso is not None:
                self._draw_iso_grid(painter)
            else:
                self._draw_grid(painter, scene_rect)

        # Entités, badges des entités sans image, puis noms
        self._update_badges()
        self._draw_entities(painter)
        self._draw_badges(painter)
        self._draw_labels(painter)

        # IA et tirs de l'entité sélectionnée : portées, zone, ronde, distances
        if len(self._selected_uids) == 1:
            entity = self._doc.find_entity(next(iter(self._selected_uids)))
            if entity is not None and entity.has_component("Brain"):
                state = self.ai_state_provider() if self.ai_state_provider else ""
                self._ai_overlay.draw(painter, self, self._doc, entity, self._asset_root, state)
            # Tirs : directions, salve, portée
            if entity is not None and entity.has_component("Shooter"):
                self._shooter_overlay.draw(painter, self, entity)

        # Gizmo sélection
        if self._doc:
            if len(self._selected_uids) == 1:
                entity = self._doc.find_entity(next(iter(self._selected_uids)))
                if entity:
                    self._draw_gizmo(painter, entity, with_handles=True)
            elif len(self._selected_uids) > 1:
                for uid in self._selected_uids:
                    entity = self._doc.find_entity(uid)
                    if entity:
                        self._draw_gizmo(painter, entity, with_handles=False)

        # Rubber band
        if self._is_rubber_band and not self._rubber_rect.isEmpty():
            self._draw_rubber_band(painter)

        painter.end()

    # ──────────────────────────────────────────────────────────────────────────
    #  Dessin — grille
    # ──────────────────────────────────────────────────────────────────────────

    def _draw_grid(self, painter: QPainter, scene_rect: QRectF) -> None:
        gs   = self._grid_size * self._zoom
        if gs < 4:
            return

        accent_every = 4   # une ligne accentuée toutes les N cases
        line, accent = self._grid_pens()

        x0 = scene_rect.left()
        y0 = scene_rect.top()
        x1 = scene_rect.right()
        y1 = scene_rect.bottom()

        # Verticales
        col = 0
        x = x0
        while x <= x1:
            is_accent = (col % accent_every == 0)
            c = accent if is_accent else line
            painter.setPen(QPen(c, 1))
            painter.drawLine(QPointF(x, y0), QPointF(x, y1))
            x += gs
            col += 1

        # Horizontals
        row = 0
        y = y0
        while y <= y1:
            is_accent = (row % accent_every == 0)
            c = accent if is_accent else line
            painter.setPen(QPen(c, 1))
            painter.drawLine(QPointF(x0, y), QPointF(x1, y))
            y += gs
            row += 1

    def _draw_iso_grid(self, painter: QPainter) -> None:
        """Grille d'une scène isométrique : les cases de la carte, en losanges."""
        c = self._iso_cell
        if c * self._zoom < 4:
            return
        corners = [self.screen_to_world(x, y) for x, y in
                   ((0, 0), (self.width(), 0), (self.width(), self.height()), (0, self.height()))]
        xs, ys = [p.x() for p in corners], [p.y() for p in corners]
        i0, i1 = math.floor(min(xs) / c), math.ceil(max(xs) / c)
        j0, j1 = math.floor(min(ys) / c), math.ceil(max(ys) / c)
        line, accent = self._grid_pens()
        for i in range(i0, i1 + 1):
            painter.setPen(QPen(accent if i % 4 == 0 else line, 1))
            painter.drawLine(self.world_to_screen(i * c, j0 * c), self.world_to_screen(i * c, j1 * c))
        for j in range(j0, j1 + 1):
            painter.setPen(QPen(accent if j % 4 == 0 else line, 1))
            painter.drawLine(self.world_to_screen(i0 * c, j * c), self.world_to_screen(i1 * c, j * c))

    # ──────────────────────────────────────────────────────────────────────────
    #  Dessin — entités
    # ──────────────────────────────────────────────────────────────────────────

    def _draw_entities(self, painter: QPainter) -> None:
        if self._doc is None:
            return
        entities = [e for e in self._doc.all_entities() if e.visible]
        # Les fonds en parallaxe d'abord, puis les cartes : le fond des autres entités
        layers = [(calc_parallax.layer_props(e.get_component("Parallax").props), e)
                  for e in entities if e.has_component("Parallax")]
        layers.sort(key=lambda pe: -pe[0]["depth"])                   # du plus loin au plus près
        fronts = [e for p, e in layers if p["front"]]
        for props, entity in layers:
            if not props["front"]:
                self._draw_parallax(painter, entity)
        for entity in entities:
            img = self._tilemap_image(entity)
            if img is not None:
                self._draw_tilemap_image(painter, entity, img)
        if self._iso is not None:               # isométrique : de l'arrière vers l'avant
            entities = sorted(entities, key=lambda e: self._iso.depth(e.x, e.y))
        view = QRectF(self.rect())
        for entity in entities:
            if not self._off_screen(entity, view):
                self._draw_entity(painter, entity)
        for entity in fronts:
            self._draw_parallax(painter, entity)

    def _off_screen(self, entity: EntityData, view: QRectF) -> bool:
        """L'image de ``entity`` est-elle loin de la vue (rien à dessiner) ?
        Marge d'une demi-diagonale (rotation, colliders) ; une caméra ou une
        entité sans Sprite est toujours dessinée (cadre, badge)."""
        if not entity.has_component("Sprite") or entity.has_component("Camera"):
            return False
        rect = self._entity_screen_rect(entity)
        if rect.isEmpty():
            return False
        m = max(rect.width(), rect.height()) / 2 + 32
        return not rect.adjusted(-m, -m, m, m).intersects(view)

    def parallax_tiles(self, entity: EntityData) -> list[QRectF]:
        """Copies de l'image d'un calque en parallaxe dans la scène, en
        coordonnées du monde : comme en jeu quand la vue est centrée sur la
        scène, puis le calque glisse quand on déplace la vue."""
        comp = entity.get_component("Parallax")
        props = calc_parallax.layer_props(comp.props) if comp else None
        img = self._sprite_images.image(props["asset"], self._asset_root) if props else None
        if img is None or self._doc is None:
            return []
        w, h = self._sprite_size(entity, img)
        w, h = abs(w), abs(h)
        center = self.screen_to_world(self.width() / 2, self.height() / 2)
        size = (float(self._doc.width), float(self._doc.height))
        origin = calc_parallax.layer_origin(
            (entity.x + props["offset_x"], entity.y + props["offset_y"]),
            (props["factor_x"], props["factor_y"]), (center.x(), center.y()), size)
        rects = calc_parallax.tiles(origin, (w, h), (0.0, 0.0, *size),
                                    (props["repeat_x"], props["repeat_y"]), self._zoom)
        return [QRectF(*r) for r in rects]

    def _draw_parallax(self, painter: QPainter, entity: EntityData) -> None:
        rects = self.parallax_tiles(entity)
        if not rects:
            return
        props = calc_parallax.layer_props(entity.get_component("Parallax").props)
        img = self._sprite_images.image(props["asset"], self._asset_root)
        painter.save()
        top_left = self.world_to_screen(0, 0)
        painter.setClipRect(QRectF(top_left.x(), top_left.y(),
                                   self._doc.width * self._zoom, self._doc.height * self._zoom))
        painter.setOpacity(props["opacity"] * (180 if entity.locked else 255) / 255)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)   # pixel art net
        for r in rects:
            p = self.world_to_screen(r.x(), r.y())
            painter.drawImage(QRectF(p.x(), p.y(), r.width() * self._zoom, r.height() * self._zoom), img)
        painter.restore()

    def _draw_entity(self, painter: QPainter, entity: EntityData) -> None:
        sx, sy = self.world_to_screen(entity.x, entity.y).x(), \
                 self.world_to_screen(entity.x, entity.y).y()

        is_selected = entity.uid in self._selected_uids
        is_locked   = entity.locked
        alpha       = 180 if is_locked else 255

        has_cam    = entity.has_component("Camera")
        has_sprite = entity.has_component("Sprite")
        has_bc     = entity.has_component("BoxCollider")
        has_cc     = entity.has_component("CircleCollider")

        t = entity.get_component("Transform")
        rotation = float(t.props.get("rotation", 0.0)) if t else 0.0

        painter.save()
        if rotation and not has_cam:   # caméra : frustum non tourné visuellement
            painter.translate(sx, sy)
            painter.rotate(rotation)
            painter.translate(-sx, -sy)

        # ── Image du sprite ───────────────────────────────────────────────────
        img = self._sprite_image(entity) if has_sprite else None
        if img is not None:
            self._draw_sprite_image(painter, entity, img, sx, sy, alpha)

        # ── Caméra ────────────────────────────────────────────────────────────
        if has_cam and self._show_cameras:
            self._draw_camera_placeholder(painter, entity, sx, sy, is_selected, alpha)

        # ── Sprite sans image (aucun fichier, introuvable, masqué) ────────────
        elif has_sprite and img is None:
            self._draw_sprite_placeholder(painter, entity, sx, sy, is_selected, alpha)


        # ── Colliders ─────────────────────────────────────────────────────────
        if self._show_colliders:
            if has_bc:
                self._draw_box_collider(painter, entity, is_selected)
            if has_cc:
                self._draw_circle_collider(painter, entity, is_selected)

        # ── Passage de course ─────────────────────────────────────────────────
        if entity.has_component("RaceGate"):
            self._draw_race_gate(painter, entity, is_selected)

        painter.restore()

        if entity.has_component("RaceGate"):
            self._draw_race_gate_number(painter, entity, rotation, is_selected)

    def _draw_race_gate_number(self, painter: QPainter, entity: EntityData, rotation: float,
                               selected: bool) -> None:
        """Le numéro d'un passage, droit, au-dessus de son emprise (le badge
        de l'entité en occupe le centre)."""
        props = entity.get_component("RaceGate").props
        order = int(props.get("order", 1) or 0)
        if not order:
            return
        w, h = float(props.get("width", 16.0)), float(props.get("height", 64.0))
        a = math.radians(rotation)
        half_y = abs(w / 2 * math.sin(a)) + abs(h / 2 * math.cos(a))
        top = self.world_to_screen(entity.x, entity.y - half_y)
        font = QFont()
        font.setPixelSize(12)
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(self._sel_color if selected
                              else ThemeManager.instance().get_color("warning")))
        painter.drawText(QRectF(top.x() - 30, top.y() - 16, 60, 15),
                         Qt.AlignmentFlag.AlignCenter, str(order))

    def _draw_race_gate(self, painter: QPainter, entity: EntityData, selected: bool) -> None:
        """Le rectangle d'un passage de course (le painter est déjà tourné
        avec l'entité) : un damier pour la ligne d'arrivée, un cadre et son
        numéro pour les autres."""
        props = entity.get_component("RaceGate").props
        w, h = float(props.get("width", 16.0)), float(props.get("height", 64.0))
        order = int(props.get("order", 1) or 0)
        rect = QRectF(self.world_to_screen(entity.x - w / 2, entity.y - h / 2),
                      self.world_to_screen(entity.x + w / 2, entity.y + h / 2)).normalized()
        color = QColor(self._sel_color if selected else ThemeManager.instance().get_color("warning"))
        if order == 0:
            cells_x = max(1, round(w / 8))
            cells_y = max(1, round(h / 8))
            cw, ch = rect.width() / cells_x, rect.height() / cells_y
            theme = ThemeManager.instance()
            dark, light = QColor(theme.get_color("window.bg")), QColor(theme.get_color("text"))
            dark.setAlpha(160)
            light.setAlpha(160)
            for i in range(cells_x):
                for j in range(cells_y):
                    painter.fillRect(QRectF(rect.x() + i * cw, rect.y() + j * ch, cw, ch),
                                     dark if (i + j) % 2 else light)
        else:
            fill = QColor(color)
            fill.setAlpha(40)
            painter.fillRect(rect, fill)
        painter.setPen(QPen(color, 2.0 if selected else 1.5,
                            Qt.PenStyle.SolidLine if order == 0 else Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)


    def _draw_badges(self, painter: QPainter) -> None:
        """Un rond avec l'icône du type de chaque entité sans image."""
        theme = ThemeManager.instance()
        fill = QColor(self._scene_bg())
        fill.setAlpha(230)
        for uid, rect in self._badges.items():
            entity = self._doc.find_entity(uid)
            if entity is None:
                continue
            selected = uid in self._selected_uids
            color = QColor(self._sel_color if selected else self._entity_color)
            if entity.locked:
                color.setAlpha(150)
            painter.setPen(QPen(color, 2.0 if selected else 1.5))
            painter.setBrush(QBrush(fill))
            painter.drawEllipse(rect)
            icon = theme.get_icon(badge_icon(entity), "accent" if selected else "text")
            px = BADGE_ICON_PX
            pixmap = icon.pixmap(px, px)
            painter.drawPixmap(QPointF(rect.center().x() - px / 2, rect.center().y() - px / 2), pixmap)

    def _label_font(self) -> QFont:
        font = QFont()
        font.setPixelSize(LABEL_PX)
        return font

    def _label_anchor(self, entity: EntityData, text_h: float) -> QRectF:
        """Rectangle à côté duquel se pose l'étiquette : badge, image, ou coin
        haut-gauche d'une carte (l'étiquette va dedans)."""
        if entity.uid in self._badges:
            return QRectF(self._badges[entity.uid])
        if self._tilemap_image(entity) is not None:
            corner = self.world_to_screen(entity.x, entity.y)
            return QRectF(corner.x(), corner.y() + LABEL_PAD, 0, text_h)
        return self._entity_screen_rect(entity)

    def label_rects(self) -> dict[str, QRectF]:
        """Rectangle de l'étiquette de chaque entité montrée (pixels de la vue) :
        aucune n'en chevauche une autre ni un badge."""
        if self._doc is None:
            return {}
        self._update_badges()
        metrics = QFontMetricsF(self._label_font())
        shown = [e for e in self._doc.all_entities() if e.visible]
        focus = {*self._selected_uids, self._hover_uid}
        if not self._show_all_labels or self._zoom < 0.3:
            shown = [e for e in shown if e.uid in focus]
        shown.sort(key=lambda e: e.uid not in focus)             # sélection et survol d'abord
        # Seules comptent les entités à l'écran (ou juste au bord : leur
        # étiquette peut déborder dedans) ; une grande scène en a des centaines.
        view = QRectF(self.rect()).adjusted(-LABEL_MARGIN, -LABEL_MARGIN, LABEL_MARGIN, LABEL_MARGIN)
        items = []
        anchors: dict[str, QRectF] = {}
        for entity in shown:
            size = QSizeF(metrics.horizontalAdvance(entity.name) + 2 * LABEL_PAD,
                          metrics.height() + LABEL_PAD)
            anchor = self._label_anchor(entity, size.height())
            if not entity.has_component("TilemapRenderer"):      # sinon, ancre = coin de la carte
                anchors[entity.uid] = anchor
            # (un rectangle plat, le coin d'une carte, n'« intersecte » rien)
            if anchor.intersects(view) or view.contains(anchor.topLeft()) or entity.uid in focus:
                items.append((entity.uid, anchor, size))
        walls = [r for r in self._badges.values() if r.intersects(view)]
        for e in self._doc.all_entities():
            if e.visible and e.uid not in self._badges and e.has_component("Sprite"):
                rect = anchors.get(e.uid) or self._entity_screen_rect(e)
                if rect.intersects(view):
                    walls.append(rect)
        return place_labels(items, walls)

    def _draw_labels(self, painter: QPainter) -> None:
        """Le nom des entités, chacun sur un fond, sans chevauchement."""
        painter.setFont(self._label_font())
        back = QColor(self._scene_bg())
        back.setAlpha(170)
        for uid, rect in self.label_rects().items():
            entity = self._doc.find_entity(uid)
            color = QColor(self._label_color)
            if uid in self._selected_uids:
                color = QColor(self._sel_color).lighter(130)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(back))
            painter.drawRoundedRect(rect, 3, 3)
            painter.setPen(QPen(color))
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, entity.name)

    # ── Images des cartes ─────────────────────────────────────────────────────

    def _tilemap_image(self, entity: EntityData) -> QImage | None:
        """Image du composant TilemapRenderer, ``None`` si absente ou masquée."""
        tm = entity.get_component("TilemapRenderer")
        if tm is None or not tm.props.get("visible", True):
            return None
        return self._tilemap_images.image(str(tm.props.get("asset", "") or ""), self._asset_root)

    def _draw_tilemap_image(self, painter: QPainter, entity: EntityData, img: QImage) -> None:
        """Carte posée par son coin haut-gauche sur la position de l'entité,
        à l'échelle et à la rotation du Transform. Verrouillée, elle n'est pas
        estompée comme les autres entités : c'est le fond de la scène."""
        w, h = self._sprite_size(entity, img)
        origin = self.world_to_screen(entity.x, entity.y)
        rect = self._map_display_rect(entity)
        if rect is not None:                   # isométrique : le losange autour de la position
            origin = self.display_to_screen(rect.x(), rect.y())
        t = entity.get_component("Transform")
        rotation = float(t.props.get("rotation", 0.0)) if t else 0.0
        painter.save()
        if rotation:
            painter.translate(origin)
            painter.rotate(rotation)
            painter.translate(-origin)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)   # pixel art net
        painter.drawImage(QRectF(origin.x(), origin.y(), w * self._zoom, h * self._zoom), img)
        painter.restore()

    # ── Images des sprites ────────────────────────────────────────────────────

    def _sprite_image(self, entity: EntityData) -> QImage | None:
        """Image du composant Sprite (teintée ; la première image de son
        animation s'il en a une), ``None`` si absente ou masquée."""
        sprite = entity.get_component("Sprite")
        if sprite is None or not sprite.props.get("visible", True):
            return None
        return self._sprite_images.frame(entity, self._asset_root,
                                         str(sprite.props.get("tint", "") or ""))

    @staticmethod
    def _sprite_size(entity: EntityData, img: QImage) -> tuple[float, float]:
        """Taille monde de l'image : taille en pixels × échelle du Transform."""
        t = entity.get_component("Transform")
        sx = float(t.props.get("scale_x", 1.0)) if t else 1.0
        sy = float(t.props.get("scale_y", 1.0)) if t else 1.0
        return img.width() * sx, img.height() * sy

    def _foot(self, entity: EntityData, img: QImage | None) -> float:
        """Hauteur des pieds au-dessus du bas de l'image (réglage ``foot`` du
        Sprite), en pixels du monde ; 0 sans image."""
        sprite = entity.get_component("Sprite")
        if img is None or sprite is None:
            return 0.0
        try:
            foot = max(0.0, float(sprite.props.get("foot", 0.0) or 0.0))
        except (TypeError, ValueError):
            return 0.0
        return foot * abs(self._sprite_size(entity, img)[1]) / max(1, img.height())

    def _draw_sprite_image(self, painter: QPainter, entity: EntityData, img: QImage,
                           sx: float, sy: float, alpha: int) -> None:
        w, h = self._sprite_size(entity, img)
        w, h = w * self._zoom, h * self._zoom
        sprite = entity.get_component("Sprite")
        opacity = max(0.0, min(1.0, float(sprite.props.get("opacity", 1.0))))
        painter.save()
        painter.setOpacity(opacity * alpha / 255)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)   # pixel art net
        # Isométrique : sur ses pieds, à la hauteur « foot » au-dessus du bas de l'image.
        top = sy - h + self._foot(entity, img) * self._zoom if self._iso is not None else sy - h / 2
        painter.drawImage(QRectF(sx - w / 2, top, w, h), img)
        painter.restore()

    def _draw_sprite_placeholder(self, painter: QPainter,
                                   entity: EntityData,
                                   sx: float, sy: float,
                                   selected: bool, alpha: int) -> None:
        bc = entity.get_component("BoxCollider")
        if bc:
            w = float(bc.props.get("width",  32)) * self._zoom
            h = float(bc.props.get("height", 32)) * self._zoom
        else:
            w = h = 32 * self._zoom

        color = QColor(self._entity_color if not selected else self._sel_color)
        color.setAlpha(alpha)
        fill = QColor(color)
        fill.setAlpha(30)

        rect = QRectF(sx - w / 2, sy - h if self._iso is not None else sy - h / 2, w, h)
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(QBrush(fill))
        painter.drawRect(rect)

        # Icône sprite (diagonales)
        painter.setPen(QPen(color, 1))
        painter.drawLine(rect.topLeft(),     rect.bottomRight())
        painter.drawLine(rect.topRight(),    rect.bottomLeft())

    def _draw_camera_placeholder(self, painter: QPainter,
                                   entity: EntityData,
                                   sx: float, sy: float,
                                   selected: bool, alpha: int) -> None:
        if self._iso is not None:              # bornée par la carte : centre déplacé
            center = self._camera_frame(entity).center()
            sx, sy = center.x(), center.y()
        zoom_comp = entity.get_component("Camera")
        z = float(zoom_comp.props.get("zoom", 1.0)) if zoom_comp else 1.0

        if self._doc:
            fw = self._doc.width  * self._zoom / z
            fh = self._doc.height * self._zoom / z
        else:
            fw = CAMERA_W * self._zoom
            fh = CAMERA_H * self._zoom

        color = QColor(self._camera_color)
        color.setAlpha(alpha)
        fill  = QColor(color)
        fill.setAlpha(15)

        # Frustum caméra
        rect = QRectF(sx - fw / 2, sy - fh / 2, fw, fh)
        pen  = QPen(color, 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(QBrush(fill))
        painter.drawRect(rect)

        # Zone morte (le joueur y bouge sans que la vue le suive), en pointillés
        props = zoom_comp.props if zoom_comp else {}
        try:
            dw = float(props.get("dead_zone_width", 0) or 0) * self._zoom
            dh = float(props.get("dead_zone_height", 0) or 0) * self._zoom
        except (TypeError, ValueError):
            dw = dh = 0.0
        if dw > 0 or dh > 0:
            painter.setPen(QPen(color, 1, Qt.PenStyle.DotLine))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(QRectF(sx - dw / 2, sy - dh / 2, dw, dh))

        # Pas de boîtier au centre (il cachait le joueur) : la caméra a un
        # badge dans le coin de son cadre (voir _update_badges)

    def _draw_box_collider(self, painter: QPainter,
                            entity: EntityData,
                            selected: bool) -> None:
        bc = entity.get_component("BoxCollider")
        if not bc:
            return
        w  = float(bc.props.get("width",    32))
        h  = float(bc.props.get("height",   32))
        ox = float(bc.props.get("offset_x",  0))
        oy = float(bc.props.get("offset_y",  0))

        x0, y0 = entity.x + ox - w / 2, entity.y + oy - h / 2
        x1, y1 = entity.x + ox + w / 2, entity.y + oy + h / 2

        sensor = bool(bc.props.get("is_sensor", False))
        color  = QColor(self._collider_color)
        color.setAlpha(200)
        pen = QPen(color, 1, Qt.PenStyle.DashLine if sensor else Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self._iso is not None:              # une boîte de la carte : un losange
            painter.drawPolygon(QPolygonF([self.world_to_screen(x, y) for x, y in
                                           ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))
            return
        painter.drawRect(QRectF(self.world_to_screen(x0, y0), self.world_to_screen(x1, y1)))

    def _draw_circle_collider(self, painter: QPainter,
                               entity: EntityData,
                               selected: bool) -> None:
        cc = entity.get_component("CircleCollider")
        if not cc:
            return
        r  = float(cc.props.get("radius",   16))
        ox = float(cc.props.get("offset_x",  0))
        oy = float(cc.props.get("offset_y",  0))

        center = self.world_to_screen(entity.x + ox, entity.y + oy)
        radius = r * self._zoom
        rx = ry = radius
        if self._iso is not None:              # un cercle de la carte : une ellipse
            rx, ry = radius * self._iso.ratio * math.sqrt(2), radius / math.sqrt(2)

        sensor = bool(cc.props.get("is_sensor", False))
        color  = QColor(self._collider_color)
        color.setAlpha(200)
        pen = QPen(color, 1, Qt.PenStyle.DashLine if sensor else Qt.PenStyle.SolidLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(center, rx, ry)

    # ──────────────────────────────────────────────────────────────────────────
    #  Gizmo
    # ──────────────────────────────────────────────────────────────────────────

    def _draw_gizmo(self, painter: QPainter, entity: EntityData, with_handles: bool = True) -> None:
        rect = self._entity_screen_rect(entity)
        if rect.isEmpty():
            return

        t = entity.get_component("Transform")
        rotation = float(t.props.get("rotation", 0.0)) if t else 0.0
        center = self.world_to_screen(entity.x, entity.y)

        painter.save()
        if rotation:
            painter.translate(center)
            painter.rotate(rotation)
            painter.translate(-center)

        color = QColor(self._gizmo_color)
        if not with_handles:
            color.setAlpha(160)
        painter.setPen(QPen(color, 1.5 if with_handles else 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(rect)

        if with_handles:
            resizable = self._entity_resizable(entity)
            hs = HANDLE_SIZE
            fill = QColor(self._gizmo_color)
            fill.setAlpha(180)

            if resizable:
                handles = [
                    rect.topLeft(), rect.topRight(),
                    rect.bottomLeft(), rect.bottomRight(),
                    QPointF(rect.center().x(), rect.top()),
                    QPointF(rect.center().x(), rect.bottom()),
                    QPointF(rect.left(),       rect.center().y()),
                    QPointF(rect.right(),      rect.center().y()),
                ]
                painter.setBrush(QBrush(fill))
                painter.setPen(QPen(self._handle_border, 1))
                for pt in handles:
                    painter.drawRect(QRectF(pt.x() - hs / 2, pt.y() - hs / 2, hs, hs))

            # Poignée de rotation
            top_mid   = QPointF(rect.center().x(), rect.top())
            rotate_pt = QPointF(rect.center().x(), rect.top() - 20)
            painter.setPen(QPen(color, 1))
            painter.drawLine(top_mid, rotate_pt)
            painter.setBrush(QBrush(fill))
            painter.drawEllipse(rotate_pt, hs / 2, hs / 2)

            # Pivot central
            painter.setPen(QPen(color, 1.5))
            ps = 5
            painter.drawLine(QPointF(center.x() - ps, center.y()), QPointF(center.x() + ps, center.y()))
            painter.drawLine(QPointF(center.x(), center.y() - ps), QPointF(center.x(), center.y() + ps))
            painter.drawEllipse(center, 3, 3)

        painter.restore()

    # ──────────────────────────────────────────────────────────────────────────
    #  Rubber band
    # ──────────────────────────────────────────────────────────────────────────

    def _draw_rubber_band(self, painter: QPainter) -> None:
        color = QColor(self._sel_color)
        fill  = QColor(color)
        fill.setAlpha(SELECT_ALPHA)
        painter.setPen(QPen(color, 1, Qt.PenStyle.DashLine))
        painter.setBrush(QBrush(fill))
        painter.drawRect(self._rubber_rect)

    # ──────────────────────────────────────────────────────────────────────────
    #  Pas de scène
    # ──────────────────────────────────────────────────────────────────────────
    def _draw_no_scene(self, painter: QPainter) -> None:
        painter.setPen(QPen(self._no_scene_color))
        font = QFont()
        font.setPixelSize(13)
        painter.setFont(font)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            translate("SceneEd", "No scene loaded\nCreate or open a project to get started"),
        )


def _clamp_axis(center: float, start: float, length: float, view: float) -> float:
    """Garde une vue de largeur ``view`` dans ``[start, start + length]`` (centrée
    si elle est plus large), comme la caméra du jeu."""
    if view >= length:
        return start + length / 2
    return max(start + view / 2, min(start + length - view / 2, center))


def _ground(entity: EntityData, relief):
    """Hauteur à l'écran du sol (relief de la carte que porte ``entity``) au
    point du monde ``(x, y)``, comme dans le jeu."""
    transform = entity.get_component("Transform")
    sx = float(transform.props.get("scale_x", 1.0)) if transform else 1.0
    sy = float(transform.props.get("scale_y", 1.0)) if transform else 1.0
    ox, oy = float(entity.x), float(entity.y)

    def ground(x: float, y: float) -> float:
        return relief.height((x - ox) / (sx or 1.0), (y - oy) / (sy or 1.0)) * sy

    return ground
