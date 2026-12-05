"""
ai_overlay.py — ScenEd : ce que fait l'IA de l'entité sélectionnée, dessiné
dans la vue.

Pour une entité qui a un ``Brain`` (voir :func:`orvyx.runtime.brain.overlay`) :

- portée de vue (cercle tireté) et distance d'abandon (pointillé) ;
- zone d'errance (objet de carte, en transparence), ou rayon d'errance autour
  du poste ;
- chemins de ronde : les points numérotés et reliés dans l'ordre (la ronde
  revient au premier) ;
- distances des transitions (« joueur à moins de 40 px »…).

Avec un état choisi dans le panneau « États de l'IA », seulement ce que fait
cet état ; sinon, tout ce que font ses états.

Les objets de carte sont lus dans les cartes de la scène (composants
``TilemapRenderer``), placés comme le moteur les place (position, échelle et
rotation de l'entité de la carte).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, TilemapObject
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.runtime import brain as brain_format

# Rayon des points d'une ronde (pixels de l'écran) et taille du texte.
POINT_R = 7.0
FONT_PX = 10
# Angles (degrés, 0 : à droite, sens horaire) des étiquettes des cercles
# successifs : deux cercles proches n'écrivent pas au même endroit.
LABEL_ANGLES = (-45, 45, -135, 135, -90, 90)


@dataclass
class PlacedMap:
    """Une carte de la scène, posée dans le monde."""

    document: TilemapDocument
    origin: tuple[float, float]
    scale: tuple[float, float]
    rotation: float

    def to_world(self, x: float, y: float) -> tuple[float, float]:
        """Point de la carte → point du monde (comme le WorldManager)."""
        px, py = x * self.scale[0], y * self.scale[1]
        if self.rotation:
            a = math.radians(self.rotation)
            px, py = px * math.cos(a) - py * math.sin(a), px * math.sin(a) + py * math.cos(a)
        return self.origin[0] + px, self.origin[1] + py

    def objects(self) -> list[TilemapObject]:
        """Objets de tous ses calques d'objets."""
        return [o for lay in self.document.layers if isinstance(lay, ObjectLayer)
                for o in lay.objects]

    def center(self, obj: TilemapObject) -> tuple[float, float]:
        """Centre de ``obj`` (un point : sa position) dans le monde."""
        dx, dy = float(obj.width) / 2, float(obj.height) / 2
        if obj.rotation:
            a = math.radians(float(obj.rotation))
            dx, dy = dx * math.cos(a) - dy * math.sin(a), dx * math.sin(a) + dy * math.cos(a)
        return self.to_world(float(obj.x) + dx, float(obj.y) + dy)

    def outline(self, obj: TilemapObject) -> list[tuple[float, float]] | None:
        """Contour de ``obj`` dans le monde (``None`` : un point)."""
        points = obj.outline()
        return [self.to_world(x, y) for x, y in points] if points else None


class AIOverlay:
    """Dessin de l'IA d'une entité ; garde les cartes lues (relues si leur
    fichier change)."""

    def __init__(self) -> None:
        self._maps: dict[Path, tuple[int, TilemapDocument | None]] = {}

    # --- cartes -----------------------------------------------------------

    def placed_maps(self, scene: SceneDocument, root: str | Path | None) -> list[PlacedMap]:
        """Cartes de la scène (celles qui se lisent)."""
        found = []
        for entity in scene.all_entities():
            component = entity.get_component("TilemapRenderer")
            asset = str(component.props.get("asset") or "") if component is not None else ""
            if not asset:
                continue
            path = Path(asset) if Path(asset).is_absolute() or root is None else Path(root) / asset
            document = self._document(path)
            if document is None:
                continue
            t = entity.get_component("Transform")
            props = t.props if t is not None else {}
            found.append(PlacedMap(document, (entity.x, entity.y),
                                   (float(props.get("scale_x", 1.0)), float(props.get("scale_y", 1.0))),
                                   float(props.get("rotation", 0.0))))
        return found

    def _document(self, path: Path) -> TilemapDocument | None:
        try:
            stamp = path.stat().st_mtime_ns
        except OSError:
            return None
        cached = self._maps.get(path)
        if cached is None or cached[0] != stamp:
            try:
                document = TilemapDocument.load_file(path)
            except Exception:  # noqa: BLE001 — carte illisible : rien à dessiner
                document = None
            cached = self._maps[path] = (stamp, document)
        return cached[1]

    @staticmethod
    def zone(maps: list[PlacedMap], name: str) -> list[tuple[float, float]] | None:
        """Contour de la zone ``name`` dans le monde."""
        for placed in maps:
            for obj in placed.objects():
                if obj.name == name:
                    return placed.outline(obj)
        return None

    @staticmethod
    def path(maps: list[PlacedMap], name: str) -> list[tuple[float, float]]:
        """Points de la ronde ``name`` (comme l'IA les cherche : sommets d'un
        polygone, ou points « nom 1 », « nom 2 »…)."""
        numbered: list[tuple[int, tuple[float, float]]] = []
        single = None
        for placed in maps:
            for obj in placed.objects():
                if obj.name == name:
                    outline = placed.outline(obj)
                    if outline:
                        return outline
                    single = placed.center(obj)
                rest = obj.name[len(name):].strip() if obj.name.startswith(name) else ""
                if rest.isdigit():
                    numbered.append((int(rest), placed.center(obj)))
        if numbered:
            return [p for _n, p in sorted(numbered)]
        return [single] if single is not None else []

    # --- dessin -----------------------------------------------------------

    def draw(self, painter: QPainter, canvas, scene: SceneDocument, entity: EntityData,
             root: str | Path | None, state: str = "") -> None:
        """Dessine l'IA de ``entity`` (rien sans ``Brain``) ; ``state`` : l'état
        choisi dans le panneau des états."""
        component = entity.get_component("Brain")
        if component is None:
            return
        data = brain_format.overlay(component.props, state)
        maps = self.placed_maps(scene, root)
        t = ThemeManager.instance()
        zoom = canvas.zoom
        center = canvas.world_to_screen(entity.x, entity.y)
        font = QFont()
        font.setPixelSize(FONT_PX)
        self._circles = 0
        painter.save()
        painter.setFont(font)

        green = t.get_color("success")
        for name in data.zones:
            outline = self.zone(maps, name)
            if outline:
                polygon = QPolygonF([canvas.world_to_screen(x, y) for x, y in outline])
                fill = QColor(green)
                fill.setAlpha(40)
                painter.setPen(QPen(green, 1.5))
                painter.setBrush(QBrush(fill))
                painter.drawPolygon(polygon)
                self._label(painter, polygon.boundingRect().topLeft() + QPointF(3, -3), green,
                            translate("SceneEd", "Wander zone: {name}").format(name=name))
        if data.radius:
            self._circle(painter, center, data.radius * zoom, green, Qt.PenStyle.DashLine,
                         translate("SceneEd", "Wanders {distance} px").format(
                             distance=_px(data.radius)))

        accent = t.get_color("accent")
        for name in data.paths:
            points = [canvas.world_to_screen(x, y) for x, y in self.path(maps, name)]
            if not points:
                continue
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(accent, 2.0))
            for a, b in zip(points, points[1:]):
                painter.drawLine(a, b)
            if len(points) > 2:                              # retour au premier point
                painter.setPen(QPen(accent, 1.2, Qt.PenStyle.DashLine))
                painter.drawLine(points[-1], points[0])
            for i, p in enumerate(points, 1):
                painter.setPen(QPen(accent, 1.5))
                painter.setBrush(t.get_color("canvas.bg"))
                painter.drawEllipse(p, POINT_R, POINT_R)
                painter.setPen(t.get_color("text"))
                painter.drawText(QRectF(p.x() - POINT_R, p.y() - POINT_R, 2 * POINT_R, 2 * POINT_R),
                                 Qt.AlignmentFlag.AlignCenter, str(i))
            self._label(painter, points[0] + QPointF(POINT_R + 2, -POINT_R - 2), accent,
                        translate("SceneEd", "Patrol: {name}").format(name=name))

        if data.sight:
            self._circle(painter, center, data.sight * zoom, t.get_color("warning"),
                         Qt.PenStyle.DashLine,
                         translate("SceneEd", "Sight {distance} px").format(
                             distance=_px(data.sight)))
        if data.give_up:
            self._circle(painter, center, data.give_up * zoom, t.get_color("danger"),
                         Qt.PenStyle.DotLine,
                         translate("SceneEd", "Gives up beyond {distance} px").format(
                             distance=_px(data.give_up)))
        info = t.get_color("scene.camera")              # orange : distinct de la ronde
        for d in data.distances:
            text = (translate("SceneEd", "→ {state}: player within {distance} px")
                    if d.check == "player_near" else
                    translate("SceneEd", "→ {state}: player beyond {distance} px")).format(
                state=d.target, distance=_px(d.distance))
            self._circle(painter, center, d.distance * zoom, info, Qt.PenStyle.DashDotLine, text)
        painter.restore()

    def _circle(self, painter: QPainter, center: QPointF, radius: float, color: QColor,
                style: Qt.PenStyle, label: str) -> None:
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(color, 1.5, style))
        painter.drawEllipse(center, radius, radius)
        angle = math.radians(LABEL_ANGLES[self._circles % len(LABEL_ANGLES)])
        self._circles += 1
        at = center + QPointF(math.cos(angle) * radius, math.sin(angle) * radius)
        width = painter.fontMetrics().horizontalAdvance(label)
        dx = 3.0 if math.cos(angle) >= -1e-6 else -width - 3.0     # à gauche : texte avant le point
        dy = -3.0 if math.sin(angle) <= 0 else painter.fontMetrics().ascent() + 3.0
        self._label(painter, at + QPointF(dx, dy), color, label)

    @staticmethod
    def _label(painter: QPainter, at: QPointF, color: QColor, text: str) -> None:
        painter.setPen(color)
        painter.drawText(at, text)


def _px(value: float) -> str:
    """Distance lisible : 40, 12.5."""
    return f"{value:g}"
