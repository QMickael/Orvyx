"""
object_tools.py
═══════════════
Outils d'objets de TileMapEd : créer, sélectionner, déplacer, redimensionner,
tourner et supprimer les objets des calques d'objets (murs, portes, zones,
points d'arrivée…).

Le canevas (:class:`~.tilemap_canvas.TilemapCanvas`) confie la souris et le
clavier à un :class:`ObjectEditor` quand l'outil courant est un outil d'objets.
Les coordonnées sont celles de la carte, en pixels ; chaque modification passe
par les opérations annulables du :class:`~orvyx.core.tilemap.TilemapDocument`.

- **Sélection** : clic sur un objet (calque actif d'abord, puis les autres
  calques d'objets visibles) ; glisser pour déplacer ; poignées des coins pour
  redimensionner (rectangle, ellipse) ; poignée ronde pour tourner autour du
  centre (Maj : par pas de 15°) ; Suppr pour supprimer ; flèches : 1 px
  (Maj : une tuile).
- **Rectangle**, **ellipse** : glisser (un clic : une tuile).
- **Point** : clic (au centre de la tuile).
- **Polygone** : un clic par sommet ; double-clic, Entrée ou clic sur le
  premier sommet pour finir ; Retour arrière retire le dernier ; Échap annule.
- **Objet tuile** : un clic pose la tuile choisie dans le panneau Tilesets,
  librement (sans la grille des calques de tuiles) : une maison, un arbre.
  Le bas de l'image se cale sur la case cliquée (voir
  :mod:`orvyx.core.tile_objects`).

Le magnétisme cale sur la grille des tuiles (Ctrl maintenu : désactivé).
"""
from __future__ import annotations

import math
from typing import TYPE_CHECKING

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QKeyEvent, QPainter, QPen, QPolygonF

from orvyx.core import tile_objects
from orvyx.core.tilemap import ObjectLayer, TilemapObject
from orvyx.editor.ui.common.theme_manager import ThemeManager

if TYPE_CHECKING:
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_canvas import TilemapCanvas

TOOL_OBJECT_SELECT = "objselect"
TOOL_OBJECT_RECT = "objrect"
TOOL_OBJECT_ELLIPSE = "objellipse"
TOOL_OBJECT_POINT = "objpoint"
TOOL_OBJECT_POLYGON = "objpolygon"
TOOL_OBJECT_TILE = "objtile"

OBJECT_TOOLS = (TOOL_OBJECT_SELECT, TOOL_OBJECT_RECT, TOOL_OBJECT_ELLIPSE,
                TOOL_OBJECT_POINT, TOOL_OBJECT_POLYGON, TOOL_OBJECT_TILE)

#: Taille des poignées, en pixels de l'écran.
HANDLE = 8.0
#: Distance entre l'objet et la poignée de rotation, en pixels de l'écran.
ROTATE_OFFSET = 22.0
#: Pas de la rotation avec Maj.
ROTATE_STEP = 15.0

_CORNERS = ((0, 0), (1, 0), (1, 1), (0, 1))        # coins, en fractions de (w, h)


class ObjectEditor:
    """Outils d'objets d'un canevas de TileMapEd.

    Attributes:
        selected: ``(calque, identifiant)`` de l'objet sélectionné, ou ``None``.
    """

    def __init__(self, canvas: "TilemapCanvas") -> None:
        self.canvas = canvas
        self.selected: tuple[int, int] | None = None
        self._drag: str | None = None              # "move", "resize", "rotate", "create"
        self._corner = 0
        self._before: TilemapObject | None = None
        self._press = (0.0, 0.0)
        self._start = (0.0, 0.0)
        self._current = (0.0, 0.0)
        self._polygon: list[tuple[float, float]] = []
        self._snap_current = True
        self.apply_theme()

    # ── thème ────────────────────────────────────────────────────────────

    def apply_theme(self) -> None:
        """Relit les couleurs du thème (sélection, poignées)."""
        t = ThemeManager.instance()
        self._accent = t.get_color("accent")
        self._handle_fill = t.get_color("surface")

    # ── accès ─────────────────────────────────────────────────────────────

    @property
    def doc(self):
        """Carte du canevas."""
        return self.canvas.document

    def selected_object(self) -> TilemapObject | None:
        """L'objet sélectionné (``None`` : aucun, ou disparu après une annulation)."""
        if self.selected is None or self.doc is None:
            return None
        return self.doc.map_object(*self.selected)

    def select(self, layer_idx: int | None, obj_id: int | None = None) -> None:
        """Sélectionne un objet (``None`` : désélectionne) et prévient le canevas."""
        new = None if layer_idx is None or obj_id is None else (layer_idx, obj_id)
        if new == self.selected:
            return
        self.selected = new
        self.canvas.on_object_selection_changed()

    def refresh(self) -> None:
        """Après annuler / rétablir : oublie un objet qui n'existe plus."""
        if self.selected is not None and self.selected_object() is None:
            self.select(None)

    def cancel(self) -> None:
        """Abandonne le geste en cours (polygone commencé, glisser…)."""
        if self._drag in ("move", "resize", "rotate") and self._before is not None:
            obj = self.selected_object()
            if obj is not None:
                self._restore(obj, self._before)
        self._drag = None
        self._before = None
        self._polygon.clear()
        self.canvas.update()

    # ── coordonnées ───────────────────────────────────────────────────────

    def _snap(self, value: float, step: float, snap: bool, offset: float = 0.0) -> float:
        return round((value - offset) / step) * step + offset if snap else value

    def _snapped(self, mx: float, my: float, snap: bool, *, centre: bool = False):
        tw, th = self.canvas.cell_size()        # en isométrique : des cases carrées
        if centre:
            if not snap:
                return mx, my
            return (math.floor(mx / tw) * tw + tw / 2, math.floor(my / th) * th + th / 2)
        return self._snap(mx, tw, snap), self._snap(my, th, snap)

    def _snap_on(self, modifiers) -> bool:
        return self.canvas.snap and not (modifiers & Qt.KeyboardModifier.ControlModifier)

    def _screen(self, mx: float, my: float) -> QPointF:
        return self.canvas.map_to_widget(mx, my)

    # ── poignées ──────────────────────────────────────────────────────────

    @staticmethod
    def _resizable(obj: TilemapObject) -> bool:
        return obj.shape in ("rect", "ellipse")

    @staticmethod
    def _box(obj: TilemapObject) -> tuple[float, float, float, float]:
        """Rectangle ``(x0, y0, x1, y1)`` de l'objet dans son repère."""
        if obj.shape == "polygon":
            pts = obj.local_outline()
            xs, ys = [p[0] for p in pts], [p[1] for p in pts]
            return min(xs), min(ys), max(xs), max(ys)
        return 0.0, 0.0, float(obj.width), float(obj.height)

    def _corner_points(self, obj: TilemapObject) -> list[tuple[float, float]]:
        x0, y0, x1, y1 = self._box(obj)
        return [obj.local_to_map(x0 + fx * (x1 - x0), y0 + fy * (y1 - y0)) for fx, fy in _CORNERS]

    def _rotate_handle(self, obj: TilemapObject) -> tuple[float, float]:
        x0, y0, x1, _ = self._box(obj)
        return obj.local_to_map((x0 + x1) / 2, y0 - ROTATE_OFFSET / self.canvas.zoom)

    def _centre(self, obj: TilemapObject) -> tuple[float, float]:
        x0, y0, x1, y1 = self._box(obj)
        return obj.local_to_map((x0 + x1) / 2, (y0 + y1) / 2)

    def _handle_at(self, obj: TilemapObject, pos: QPointF) -> tuple[str, int] | None:
        if obj.shape in ("point", "tile"):
            return None
        def near(point) -> bool:
            p = self._screen(*point)
            return abs(p.x() - pos.x()) <= HANDLE and abs(p.y() - pos.y()) <= HANDLE
        if near(self._rotate_handle(obj)):
            return "rotate", 0
        if self._resizable(obj):
            for i, corner in enumerate(self._corner_points(obj)):
                if near(corner):
                    return "resize", i
        return None

    # ── recherche ─────────────────────────────────────────────────────────

    def object_at(self, mx: float, my: float) -> tuple[int, int] | None:
        """``(calque, identifiant)`` de l'objet sous le point (le plus haut) :
        calque actif d'abord, puis les autres calques d'objets visibles."""
        doc = self.doc
        if doc is None:
            return None
        tolerance = 4.0 / self.canvas.zoom
        active = self.canvas.active_layer
        order = [active] + [i for i in range(len(doc.layers) - 1, -1, -1) if i != active]
        for idx in order:
            layer = doc.layer_at(idx)
            if not isinstance(layer, ObjectLayer) or not layer.visible or layer.locked:
                continue
            for obj in reversed(layer.objects):
                if not obj.visible:
                    continue
                if obj.gid:                                 # son image, à l'écran
                    if self.canvas.tile_object_rect(obj).contains(self._screen(mx, my)):
                        return idx, obj.id
                elif obj.contains(mx, my, tolerance):
                    return idx, obj.id
        return None

    # ── souris ────────────────────────────────────────────────────────────

    def press(self, pos: QPointF, modifiers, tool: str) -> None:
        """Bouton gauche enfoncé en ``pos`` (pixels du canevas)."""
        if self.doc is None:
            return
        mx, my = self.canvas.widget_to_map(pos.x(), pos.y())
        snap = self._snap_on(modifiers)
        if tool == TOOL_OBJECT_SELECT:
            self._press_select(pos, mx, my)
            return
        layer_idx = self._target_layer()
        if layer_idx is None:
            return
        if tool == TOOL_OBJECT_POINT:
            x, y = self._snapped(mx, my, snap, centre=True)
            self._create(layer_idx, TilemapObject(0, "", "point", x, y))
        elif tool == TOOL_OBJECT_TILE:
            obj = self.tile_object_at(mx, my, snap)
            if obj is not None:
                self._create(layer_idx, obj)
        elif tool in (TOOL_OBJECT_RECT, TOOL_OBJECT_ELLIPSE):
            self._drag = "create"
            self._start = self._current = self._snapped(mx, my, snap)
            self._press = (mx, my)
        elif tool == TOOL_OBJECT_POLYGON:
            point = self._snapped(mx, my, snap)
            if len(self._polygon) >= 3:
                first = self._screen(*self._polygon[0])
                if abs(first.x() - pos.x()) <= HANDLE and abs(first.y() - pos.y()) <= HANDLE:
                    self.finish_polygon()
                    return
            if not self._polygon or point != self._polygon[-1]:
                self._polygon.append(point)
            self._current = point
        self.canvas.update()

    def move(self, pos: QPointF, modifiers, tool: str) -> None:
        """Souris déplacée (bouton enfoncé ou non)."""
        if self.doc is None:
            return
        mx, my = self.canvas.widget_to_map(pos.x(), pos.y())
        snap = self._snap_on(modifiers)
        obj = self.selected_object()
        if self._drag == "move" and obj is not None and self._before is not None:
            b = self._before
            cw, ch = self.canvas.cell_size()
            obj.x = self._snap(b.x + mx - self._press[0], cw, snap and obj.shape != "point")
            obj.y = self._snap(b.y + my - self._press[1], ch, snap and obj.shape != "point")
            if obj.shape == "point" and snap:
                obj.x, obj.y = self._snapped(obj.x, obj.y, True, centre=True)
            self.canvas.on_object_changed()
        elif self._drag == "resize" and obj is not None and self._before is not None:
            self._resize(obj, self._before, mx, my, snap)
            self.canvas.on_object_changed()
        elif self._drag == "rotate" and obj is not None and self._before is not None:
            self._rotate(obj, self._before, mx, my,
                         bool(modifiers & Qt.KeyboardModifier.ShiftModifier))
            self.canvas.on_object_changed()
        elif tool == TOOL_OBJECT_TILE:
            self._current = (mx, my)
            self._snap_current = snap
            self.canvas.update()
        elif self._drag == "create" or (tool == TOOL_OBJECT_POLYGON and self._polygon):
            self._current = self._snapped(mx, my, snap)
            self.canvas.update()

    def release(self, pos: QPointF, modifiers, tool: str) -> None:
        """Bouton gauche relâché : enregistre le geste (une seule annulation)."""
        if self.doc is None:
            return
        drag, self._drag = self._drag, None
        if drag == "create":
            self._finish_box(tool)
        elif drag in ("move", "resize", "rotate") and self._before is not None:
            obj = self.selected_object()
            if obj is not None:
                text = {"move": "Move object", "resize": "Resize object",
                        "rotate": "Rotate object"}[drag]
                self.doc.set_map_object(*self.selected, obj, before=self._before, text=text)
                self.canvas.on_object_committed()
        self._before = None

    def double_click(self, tool: str) -> None:
        """Double-clic : termine le polygone."""
        if tool == TOOL_OBJECT_POLYGON:
            self.finish_polygon()

    # ── clavier ───────────────────────────────────────────────────────────

    def key(self, event: QKeyEvent, tool: str) -> bool:
        """Touche pressée ; ``True`` si l'outil s'en est servi."""
        key = event.key()
        if key == Qt.Key.Key_Escape:
            if self._polygon or self._drag:
                self.cancel()
            else:
                self.select(None)
                self.canvas.update()
            return True
        if tool == TOOL_OBJECT_POLYGON and self._polygon:
            if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
                self.finish_polygon()
                return True
            if key == Qt.Key.Key_Backspace:
                self._polygon.pop()
                self.canvas.update()
                return True
        if self.selected is None or self._drag:
            return False
        if key in (Qt.Key.Key_Delete, Qt.Key.Key_Backspace):
            self.delete_selected()
            return True
        steps = {Qt.Key.Key_Left: (-1, 0), Qt.Key.Key_Right: (1, 0),
                 Qt.Key.Key_Up: (0, -1), Qt.Key.Key_Down: (0, 1)}
        if key in steps:
            obj = self.selected_object()
            if obj is None:
                return False
            dx, dy = steps[key]
            if event.modifiers() & Qt.KeyboardModifier.ShiftModifier:
                cw, ch = self.canvas.cell_size()
                dx, dy = dx * cw, dy * ch
            state = obj.copy()
            state.x, state.y = obj.x + dx, obj.y + dy
            self.doc.set_map_object(*self.selected, state, text="Move object")
            self.canvas.on_object_committed()
            return True
        return False

    def delete_selected(self) -> None:
        """Supprime l'objet sélectionné (annulable)."""
        if self.selected is None:
            return
        layer_idx, obj_id = self.selected
        self.select(None)
        self.doc.remove_map_object(layer_idx, obj_id)
        self.canvas.on_object_committed()

    # ── gestes ────────────────────────────────────────────────────────────

    def _press_select(self, pos: QPointF, mx: float, my: float) -> None:
        obj = self.selected_object()
        handle = self._handle_at(obj, pos) if obj is not None else None
        if handle is None:
            hit = self.object_at(mx, my)
            if hit is None:
                self.select(None)
                self.canvas.update()
                return
            if hit[0] != self.canvas.active_layer:
                self.canvas.request_layer(hit[0])
            self.select(*hit)
            obj = self.selected_object()
            self._drag = "move"
        else:
            self._drag, self._corner = handle
        self._before = obj.copy()
        self._press = (mx, my)
        self.canvas.update()

    def tile_object_at(self, mx: float, my: float, snap: bool) -> TilemapObject | None:
        """Objet tuile de la tuile choisie, posé au point ``(mx, my)`` de la
        carte (``None`` : aucune tuile choisie). Avec le magnétisme, le bas de
        l'image se cale sur la case : son coin avant en isométrique, son coin
        bas-gauche en orthogonal."""
        gid = self.canvas.current_gid
        tileset = self.doc.tileset_for_gid(gid) if gid else None
        if tileset is None:
            return None
        _, _, w, h = tileset.tile_rect(tileset.gid_to_local(gid))
        x, y = mx, my
        if snap:
            cw, ch = self.canvas.cell_size()
            i, j = math.floor(mx / cw), math.floor(my / ch)
            x, y = ((i + 1) * cw, (j + 1) * ch) if self.canvas.isometric else (i * cw, (j + 1) * ch)
        return TilemapObject(0, "", "", round(x, 2), round(y, 2), w, h, gid=gid)

    def _target_layer(self) -> int | None:
        """Calque où créer : le calque actif s'il est un calque d'objets."""
        idx = self.canvas.active_layer
        layer = self.doc.layer_at(idx)
        if isinstance(layer, ObjectLayer) and not layer.locked:
            return idx
        self.canvas.on_object_layer_needed()
        return None

    def _create(self, layer_idx: int, obj: TilemapObject) -> None:
        added = self.doc.add_map_object(layer_idx, obj)
        if added is not None:
            self.select(layer_idx, added.id)
            self.canvas.on_object_committed()

    def _finish_box(self, tool: str) -> None:
        layer_idx = self._target_layer()
        if layer_idx is None:
            return
        (x0, y0), (x1, y1) = self._start, self._current
        x0, x1 = sorted((x0, x1))
        y0, y1 = sorted((y0, y1))
        if x1 - x0 < 1 or y1 - y0 < 1:                 # simple clic : une tuile
            tw, th = self.doc.tile_width, self.doc.tile_height
            x0 = math.floor(self._press[0] / tw) * tw
            y0 = math.floor(self._press[1] / th) * th
            x1, y1 = x0 + tw, y0 + th
        kind = "ellipse" if tool == TOOL_OBJECT_ELLIPSE else "rect"
        self._create(layer_idx, TilemapObject(0, "", kind, x0, y0, x1 - x0, y1 - y0))

    def finish_polygon(self) -> None:
        """Crée le polygone commencé (au moins trois sommets)."""
        points, self._polygon = self._polygon, []
        layer_idx = self._target_layer() if len(points) >= 3 else None
        if layer_idx is not None:
            ox, oy = points[0]
            self._create(layer_idx, TilemapObject(
                0, "", "polygon", ox, oy,
                polygon=[{"x": x - ox, "y": y - oy} for x, y in points]))
        self.canvas.update()

    def _resize(self, obj: TilemapObject, before: TilemapObject, mx: float, my: float,
                snap: bool) -> None:
        if not before.rotation:
            mx, my = self._snapped(mx, my, snap)
        lx, ly = before.map_to_local(mx, my)
        fx, fy = _CORNERS[(self._corner + 2) % 4]          # coin opposé : fixe
        fx, fy = fx * before.width, fy * before.height
        x0, x1 = sorted((fx, lx))
        y0, y1 = sorted((fy, ly))
        x1, y1 = max(x1, x0 + 1), max(y1, y0 + 1)
        obj.x, obj.y = before.local_to_map(x0, y0)
        obj.width, obj.height = x1 - x0, y1 - y0

    def _rotate(self, obj: TilemapObject, before: TilemapObject, mx: float, my: float,
                step: bool) -> None:
        cx, cy = self._centre(before)
        start = math.atan2(self._press[1] - cy, self._press[0] - cx)
        now = math.atan2(my - cy, mx - cx)
        angle = float(before.rotation) + math.degrees(now - start)
        if step:
            angle = round(angle / ROTATE_STEP) * ROTATE_STEP
        angle = round(angle % 360.0, 2)
        x0, y0, x1, y1 = self._box(before)
        local_centre = ((x0 + x1) / 2, (y0 + y1) / 2)
        obj.rotation = angle
        obj.x, obj.y = before.x, before.y
        # Le centre ne bouge pas : l'origine (pivot de Tiled) se déplace.
        nx, ny = obj.local_to_map(*local_centre)
        obj.x, obj.y = before.x + cx - nx, before.y + cy - ny

    @staticmethod
    def _restore(obj: TilemapObject, values: TilemapObject) -> None:
        for name in ("x", "y", "width", "height", "rotation"):
            setattr(obj, name, getattr(values, name))

    # ── dessin ────────────────────────────────────────────────────────────

    def paint(self, painter: QPainter, tool: str) -> None:
        """Sélection, poignées et objet en cours de création."""
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        obj = self.selected_object()
        if obj is not None:
            self._paint_selection(painter, obj)
        pen = QPen(self._accent, 1.5, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if self._drag == "create":
            if getattr(self.canvas, "isometric", False):     # un rectangle de la carte : un losange
                (x0, y0), (x1, y1) = self._start, self._current
                painter.drawPolygon(QPolygonF([self._screen(x, y) for x, y in
                                               ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]))
            else:
                a, b = self._screen(*self._start), self._screen(*self._current)
                rect = QRectF(a, b).normalized()
                if tool == TOOL_OBJECT_ELLIPSE:
                    painter.drawEllipse(rect)
                else:
                    painter.drawRect(rect)
        if tool == TOOL_OBJECT_TILE and self._drag is None and self.canvas.underMouse():
            ghost = self.tile_object_at(*self._current, self._snap_current)
            if ghost is not None:
                painter.setOpacity(0.6)
                self.canvas.draw_tile_object(painter, ghost)
                painter.setOpacity(1.0)
                painter.setPen(pen)
                self._paint_footprint(painter, ghost)
        if self._polygon:
            points = [self._screen(*p) for p in self._polygon]
            points.append(self._screen(*self._current))
            painter.drawPolyline(QPolygonF(points))
            painter.setPen(QPen(self._accent, 1.5))
            painter.setBrush(self._handle_fill)
            for p in points[:-1]:
                painter.drawRect(QRectF(p.x() - HANDLE / 2, p.y() - HANDLE / 2, HANDLE, HANDLE))
        painter.restore()

    def _paint_selection(self, painter: QPainter, obj: TilemapObject) -> None:
        painter.setPen(QPen(self._accent, 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        if obj.shape == "tile":
            painter.drawRect(self.canvas.tile_object_rect(obj))
            self._paint_footprint(painter, obj)
            return
        if obj.shape == "point":
            p = self._screen(obj.x, obj.y)
            r = max(6.0, self.canvas.zoom * 3)
            painter.drawEllipse(p, r, r)
            return
        corners = [self._screen(*c) for c in self._corner_points(obj)]
        painter.drawPolygon(QPolygonF(corners))
        # Poignée de rotation, reliée au milieu du bord haut
        top = QPointF((corners[0].x() + corners[1].x()) / 2, (corners[0].y() + corners[1].y()) / 2)
        handle = self._screen(*self._rotate_handle(obj))
        painter.drawLine(top, handle)
        painter.setBrush(self._handle_fill)
        painter.drawEllipse(handle, HANDLE / 2 + 1, HANDLE / 2 + 1)
        if self._resizable(obj):
            for c in corners:
                painter.drawRect(QRectF(c.x() - HANDLE / 2, c.y() - HANDLE / 2, HANDLE, HANDLE))

    def _paint_footprint(self, painter: QPainter, obj: TilemapObject) -> None:
        """Emprise au sol d'un objet tuile (en pointillés)."""
        x, y, w, h = tile_objects.footprint(self.doc, obj)
        painter.save()
        painter.setPen(QPen(self._accent, 1.5, Qt.PenStyle.DashLine))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(QPolygonF([self._screen(px, py) for px, py in
                                       ((x, y), (x + w, y), (x + w, y + h), (x, y + h))]))
        painter.restore()
