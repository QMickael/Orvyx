"""shooter_overlay.py — ScenEd : les tirs de l'entité sélectionnée, dessinés
dans la vue.

Pour une entité qui a un ``Shooter`` (voir :func:`orvyx.core.shooter.preview`) :

- une flèche par projectile du premier tir, partant de la bouche du canon
  (``offset_x``, ``offset_y``) : la salve en éventail se voit telle quelle ;
- la portée (``speed × life``) en pointillé au bout de la flèche du milieu ;
- quand la direction tourne (``spin``), les tirs suivants, de plus en plus
  pâles ;
- la portée de la visée (``range``), en cercle tireté ;
- une étiquette : qui est visé, quand l'entité tire, la portée.

La couleur dit qui les projectiles blessent : rouge le joueur, vert les
ennemis, orange tout le monde.
"""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF

from orvyx.core import shooter
from orvyx.core.scene import EntityData
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.theme_manager import ThemeManager

# Longueur d'une flèche (pixels de l'écran) et de sa pointe.
ARROW_PX = 56.0
HEAD_PX = 8.0
FONT_PX = 10
# Opacité des tirs suivants (``spin``) : de la plus forte à la plus faible.
NEXT_ALPHA = (150, 100, 60)

TARGET_ROLES = {"player": "danger", "enemies": "success", "all": "warning", "foes": "info"}


class ShooterOverlay:
    """Dessin des tirs d'une entité."""

    def draw(self, painter: QPainter, canvas, entity: EntityData) -> None:
        """Dessine les tirs de ``entity`` (rien sans ``Shooter``).

        Args:
            painter: peintre de la vue.
            canvas: la vue (``world_to_screen``, ``zoom``).
            entity: l'entité sélectionnée.
        """
        data = shooter.preview(entity)
        if data is None:
            return
        color = ThemeManager.instance().get_color(TARGET_ROLES.get(data.target, "warning"))
        mx, my = data.muzzle
        start = canvas.world_to_screen(mx, my)
        painter.save()
        if data.reach:                                   # portée de la visée
            self._reach(painter, canvas, (mx, my), data.reach, color)
        for k in range(len(data.shots) - 1, -1, -1):          # les suivants dessous
            ink = QColor(color)
            if k:
                ink.setAlpha(NEXT_ALPHA[min(k, len(NEXT_ALPHA)) - 1])
            for angle in data.shots[k]:
                self._arrow(painter, canvas, start, (mx, my), angle, ink, 2.0 if not k else 1.5)
        first = data.shots[0]
        middle = first[len(first) // 2]
        self._range_line(painter, canvas, (mx, my), middle, data.range, color)
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(ThemeManager.instance().get_color("canvas.bg"))
        painter.drawEllipse(start, 3.0, 3.0)
        d = self._direction(canvas, (mx, my), middle)
        self._label(painter, start + d * (ARROW_PX + 4), d.x() < -0.3, color, self._text(data))
        painter.restore()

    def _direction(self, canvas, origin: tuple[float, float], angle: float) -> QPointF:
        """Direction à l'écran (vecteur unitaire) d'un projectile lancé à
        ``angle`` : passe par la projection de la vue (isométrique)."""
        vx, vy = shooter.velocity(angle, 1.0)
        a = canvas.world_to_screen(*origin)
        b = canvas.world_to_screen(origin[0] + vx * 100, origin[1] + vy * 100)
        dx, dy = b.x() - a.x(), b.y() - a.y()
        n = math.hypot(dx, dy) or 1.0
        return QPointF(dx / n, dy / n)

    def _arrow(self, painter: QPainter, canvas, start: QPointF, origin: tuple[float, float],
               angle: float, color: QColor, width: float) -> None:
        d = self._direction(canvas, origin, angle)
        tip = start + d * ARROW_PX
        painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        painter.drawLine(start, tip)
        side = QPointF(-d.y(), d.x())
        head = QPolygonF([tip, tip - d * HEAD_PX + side * (HEAD_PX / 2),
                          tip - d * HEAD_PX - side * (HEAD_PX / 2)])
        painter.setBrush(color)
        painter.drawPolygon(head)

    def _range_line(self, painter: QPainter, canvas, origin: tuple[float, float], angle: float,
                    distance: float, color: QColor) -> None:
        """Pointillé de la flèche du milieu jusqu'à la portée."""
        start = canvas.world_to_screen(*origin)
        d = self._direction(canvas, origin, angle)
        vx, vy = shooter.velocity(angle, distance)
        end = canvas.world_to_screen(origin[0] + vx, origin[1] + vy)
        if math.hypot(end.x() - start.x(), end.y() - start.y()) <= ARROW_PX:
            return
        faint = QColor(color)
        faint.setAlpha(120)
        painter.setPen(QPen(faint, 1.2, Qt.PenStyle.DashLine))
        painter.drawLine(start + d * ARROW_PX, end)
        side = QPointF(-d.y(), d.x()) * 5
        painter.drawLine(end - side, end + side)                 # trait de fin

    @staticmethod
    def _reach(painter: QPainter, canvas, origin: tuple[float, float], reach: float,
               color: QColor) -> None:
        """Cercle de portée (une ellipse en vue isométrique), légèrement teinté."""
        points = [canvas.world_to_screen(origin[0] + reach * math.cos(a), origin[1] + reach * math.sin(a))
                  for a in (i * math.tau / 48 for i in range(48))]
        fill = QColor(color)
        fill.setAlpha(28)
        painter.setBrush(fill)
        painter.setPen(QPen(color, 1.2, Qt.PenStyle.DashLine))
        painter.drawPolygon(QPolygonF(points))

    @staticmethod
    def _text(data: shooter.ShotPreview) -> str:
        who = {"player": translate("SceneEd", "Hurts the player"),
               "enemies": translate("SceneEd", "Hurts enemies"),
               "all": translate("SceneEd", "Hurts everyone"),
               "foes": translate("SceneEd", "Hurts the other camps")}.get(data.target, "")
        when = {"auto": translate("SceneEd", "on its own"),
                "key": translate("SceneEd", "with the attack key"),
                "actions": translate("SceneEd", "with the fire action")}.get(data.fire, "")
        parts = [f"{who}, {when}" if who and when else who or when,
                 translate("SceneEd", "range {distance} px").format(distance=f"{data.range:g}")]
        if data.reach:
            parts.append(translate("SceneEd", "fires within {distance} px").format(
                distance=f"{data.reach:g}"))
        if data.aim:
            parts.append(translate("SceneEd", "aims at its target"))
        if data.spin % 360:
            parts.append(translate("SceneEd", "turns {angle}° per shot").format(
                angle=f"{data.spin:g}"))
        return " · ".join(p for p in parts if p)

    @staticmethod
    def _label(painter: QPainter, at: QPointF, left: bool, color: QColor, text: str) -> None:
        """Écrit ``text`` près de ``at`` (à gauche du point quand la flèche
        part vers la gauche : le texte reste du côté de la flèche)."""
        font = QFont()
        font.setPixelSize(FONT_PX)
        painter.setFont(font)
        painter.setPen(color)
        metrics = painter.fontMetrics()
        width = metrics.horizontalAdvance(text)
        base = at + QPointF(-width - 4 if left else 4, -4)
        back = ThemeManager.instance().get_color("canvas.bg")
        back.setAlpha(200)
        painter.fillRect(QRectF(base.x() - 2, base.y() - metrics.ascent() - 1,
                                width + 4, metrics.height() + 2), back)
        painter.setPen(color)
        painter.drawText(base, text)
