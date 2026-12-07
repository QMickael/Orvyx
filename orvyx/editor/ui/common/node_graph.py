"""
node_graph.py — Widget générique d'édition de graphes de nœuds (Design System).

  ┌──────────────────────────────────────────────────────────┐
  │   ┌─────────────┐          ┌────────────────┐            │
  │   │■ Événement  │          │■ Condition     │            │
  │   │ start     ▷─┼──────────┼─▷ in    vrai ▷─┼───▶ …      │
  │   └─────────────┘     ┌────┼─● if    faux ▷ │            │
  │   ┌─────────────┐     │    └────────────────┘            │
  │   │■ Test       │     │                                  │
  │   │ porte  ● ───┼─────┘     (cadre de commentaire)       │
  │   └─────────────┘                                        │
  └──────────────────────────────────────────────────────────┘

Le widget ne connaît ni le format ni les sortes de nœuds : l'hôte lui donne
des descriptions (:class:`NodeView`, :class:`LinkView`, :class:`CommentView`)
et reçoit des demandes (signaux) qu'il applique à son document, avec
annuler / refaire, avant de redonner le contenu (:meth:`GraphView.set_content`).
Il sert à LogicEd et servira aux dialogues et à l'IA.

À la souris : glisser un nœud ou un cadre (le cadre emmène les nœuds qu'il
contient), tirer un lien d'un port à un autre de même sorte, rectangle de
sélection sur le fond, Ctrl+clic pour ajouter à la sélection, molette pour
le zoom, bouton du milieu (ou Espace + glisser) pour déplacer la vue, coin
d'un cadre pour le redimensionner. Couleurs : rôles ``graph.*`` du thème.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QBrush, QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QGraphicsItem, QGraphicsPathItem, QGraphicsScene, QGraphicsView, QStyleOptionGraphicsItem,
    QWidget,
)

from orvyx.editor.ui.common.metrics import Metrics
from orvyx.editor.ui.common.theme_manager import ThemeManager

#: Sortes de ports (mêmes valeurs que :mod:`orvyx.core.graph`).
EXEC, VALUE = "exec", "value"

NODE_WIDTH = 200
HEADER_HEIGHT = 24
LINE_HEIGHT = 18
PORT_ROW = 22
PORT_SIZE = 12
PADDING = 8
ZOOM_MIN, ZOOM_MAX = 0.2, 3.0
GRID = 20
HANDLE = 14
#: Durée de l'éclat d'un nœud allumé (:meth:`GraphView.flash`), en secondes.
FLASH_SECONDS = 1.2
FLASH_STEP_MS = 40


@dataclass
class PortView:
    """Un port affiché : nom (clé des liens), libellé, sorte."""

    name: str
    label: str = ""
    kind: str = EXEC


@dataclass
class NodeView:
    """Un nœud affiché.

    Attributes:
        id: identifiant du nœud.
        title: titre (en-tête).
        lines: lignes de résumé sous le titre (réglages).
        inputs: ports d'entrée, à gauche.
        outputs: ports de sortie, à droite.
        x: position (coin haut gauche, coordonnées du graphe).
        y: position.
        category: catégorie, qui choisit la couleur d'en-tête (rôle
            ``graph.header.<catégorie>``).
        problems: problèmes du nœud (bord rouge, infobulle).
        warnings: avertissements (bord jaune, infobulle).
        movable: peut-on le glisser (non : placé par l'hôte) ?
        live: marqué « en cours » (le jeu lancé y est) : halo permanent.
        tooltip: infobulle en plus des problèmes.
    """

    id: str
    title: str
    lines: list[str] = field(default_factory=list)
    inputs: list[PortView] = field(default_factory=list)
    outputs: list[PortView] = field(default_factory=list)
    x: float = 0
    y: float = 0
    category: str = "action"
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    movable: bool = True
    live: bool = False
    tooltip: str = ""


@dataclass
class LinkView:
    """Un lien : ``(source, sortie) → (cible, entrée)``."""

    source: str
    out: str
    target: str
    port_in: str
    kind: str = EXEC

    @property
    def key(self) -> tuple[str, str, str, str]:
        """Clé du lien : ``(source, sortie, cible, entrée)``."""
        return (self.source, self.out, self.target, self.port_in)


@dataclass
class CommentView:
    """Un cadre de commentaire, derrière les nœuds."""

    id: str
    x: float
    y: float
    w: float
    h: float
    text: str = ""


def _color(role: str) -> QColor:
    return ThemeManager.instance().get_color(role)


def _port_color(kind: str) -> QColor:
    return _color("graph.port.value" if kind == VALUE else "graph.port.exec")


# ══════════════════════════════════════════════════════════════════════════════
#  Éléments de la scène
# ══════════════════════════════════════════════════════════════════════════════

class PortItem(QGraphicsItem):
    """Un port : triangle (exécution) ou rond (valeur), enfant de son nœud."""

    def __init__(self, node: NodeItem, port: PortView, output: bool, center: QPointF) -> None:
        super().__init__(node)
        self.node, self.port, self.output = node, port, output
        self.setPos(center)
        self.setAcceptHoverEvents(True)
        self.highlight = False
        self.connected = False

    def boundingRect(self) -> QRectF:  # noqa: N802 (API Qt)
        """Qt : zone sensible, un peu plus grande que le dessin."""
        r = PORT_SIZE
        return QRectF(-r, -r, 2 * r, 2 * r)

    def scene_center(self) -> QPointF:
        """Centre du port, en coordonnées de la scène."""
        return self.mapToScene(QPointF(0, 0))

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None) -> None:
        """Qt : forme de la sorte du port, pleine si le port est relié."""
        color = _color("accent") if self.highlight else _port_color(self.port.kind)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(color, 1.5))
        painter.setBrush(QBrush(color) if self.connected or self.highlight else Qt.BrushStyle.NoBrush)
        h = PORT_SIZE / 2
        if self.port.kind == VALUE:
            painter.drawEllipse(QPointF(0, 0), h - 1, h - 1)
        else:
            painter.drawPolygon(QPolygonF([QPointF(-h + 1, -h + 1), QPointF(h - 1, 0),
                                           QPointF(-h + 1, h - 1)]))

    def hoverEnterEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : le port s'allume sous la souris."""
        self.highlight = True
        self.update()

    def hoverLeaveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : le port s'éteint."""
        self.highlight = False
        self.update()


class NodeItem(QGraphicsItem):
    """Un nœud : en-tête coloré, lignes de résumé, ports à gauche et à droite."""

    def __init__(self, view: NodeView) -> None:
        super().__init__()
        self.view = view
        self.links: list[LinkItem] = []
        #: Éclat (0 à 1) : le nœud vient de s'exécuter dans le jeu lancé.
        self.glow = 0.0
        flags = QGraphicsItem.GraphicsItemFlag.ItemIsSelectable \
            | QGraphicsItem.GraphicsItemFlag.ItemSendsGeometryChanges
        if view.movable:
            flags |= QGraphicsItem.GraphicsItemFlag.ItemIsMovable
        self.setFlags(flags)
        self.setPos(view.x, view.y)
        self.setZValue(1)
        rows = max(len(view.inputs), len(view.outputs))
        self._body_top = HEADER_HEIGHT + PADDING / 2 + len(view.lines) * LINE_HEIGHT
        self._height = self._body_top + rows * PORT_ROW + PADDING / 2
        self.ports: dict[tuple[str, bool], PortItem] = {}
        for output, ports in ((False, view.inputs), (True, view.outputs)):
            for i, port in enumerate(ports):
                y = self._body_top + i * PORT_ROW + PORT_ROW / 2
                x = NODE_WIDTH if output else 0
                self.ports[(port.name, output)] = PortItem(self, port, output, QPointF(x, y))
        tips = [*view.problems, *view.warnings, *([view.tooltip] if view.tooltip else [])]
        self.setToolTip("\n".join(tips))

    def boundingRect(self) -> QRectF:  # noqa: N802 (API Qt)
        """Qt : le cadre du nœud (et la marge du trait et de l'éclat)."""
        return QRectF(-9, -9, NODE_WIDTH + 18, self._height + 18)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None) -> None:
        """Qt : fond, en-tête, textes ; bord rouge si le nœud est invalide."""
        v = self.view
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0, 0, NODE_WIDTH, self._height)
        radius = Metrics.RADIUS * 1.5
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(_color("graph.node.bg"))
        painter.drawRoundedRect(rect, radius, radius)
        header = QPainterPath()
        header.setFillRule(Qt.FillRule.WindingFill)        # les deux formes se recouvrent
        header.addRoundedRect(QRectF(0, 0, NODE_WIDTH, HEADER_HEIGHT), radius, radius)
        header.addRect(QRectF(0, HEADER_HEIGHT / 2, NODE_WIDTH, HEADER_HEIGHT / 2))
        painter.fillPath(header, _color(f"graph.header.{v.category}"))
        if v.problems:
            border, width = _color("danger"), 2.0
        elif v.warnings:
            border, width = _color("warning"), 1.5
        else:
            border, width = _color("graph.node.border"), 1.0
        painter.setPen(QPen(border, width))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(rect, radius, radius)
        if v.live:                            # le jeu lancé y est : un halo qui reste
            painter.setPen(QPen(_color("success"), 3.0))
            painter.drawRoundedRect(rect.adjusted(-6, -6, 6, 6), radius + 4, radius + 4)
        if self.glow > 0.0:                   # vient de s'exécuter : un halo qui s'efface
            painter.save()
            painter.setOpacity(min(1.0, self.glow))
            painter.setPen(QPen(_color("graph.node.live"), 4.0))
            painter.drawRoundedRect(rect.adjusted(-6, -6, 6, 6), radius + 4, radius + 4)
            painter.restore()
        if self.isSelected():                 # à l'extérieur : le bord d'erreur reste visible
            painter.setPen(QPen(_color("graph.node.selected"), 2.0))
            painter.drawRoundedRect(rect.adjusted(-3, -3, 3, 3), radius + 2, radius + 2)
        theme = ThemeManager.instance()
        painter.setFont(theme.get_font("ui.bold"))
        painter.setPen(_color("graph.header.text"))
        title = ("⚠ " if v.problems else "") + v.title
        painter.drawText(QRectF(PADDING, 0, NODE_WIDTH - 2 * PADDING, HEADER_HEIGHT),
                         Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                         painter.fontMetrics().elidedText(title, Qt.TextElideMode.ElideRight,
                                                          NODE_WIDTH - 2 * PADDING))
        painter.setFont(theme.get_font("ui.small"))
        metrics = painter.fontMetrics()
        painter.setPen(_color("text"))
        for i, line in enumerate(v.lines):
            painter.drawText(QRectF(PADDING, HEADER_HEIGHT + PADDING / 2 + i * LINE_HEIGHT,
                                    NODE_WIDTH - 2 * PADDING, LINE_HEIGHT),
                             Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                             metrics.elidedText(line, Qt.TextElideMode.ElideRight,
                                                NODE_WIDTH - 2 * PADDING))
        painter.setPen(_color("text.secondary"))
        half = NODE_WIDTH / 2 - PADDING - PORT_SIZE
        for output, ports in ((False, v.inputs), (True, v.outputs)):
            for i, port in enumerate(ports):
                if not port.label:
                    continue
                y = self._body_top + i * PORT_ROW
                x = NODE_WIDTH / 2 if output else PADDING + PORT_SIZE / 2
                align = Qt.AlignmentFlag.AlignRight if output else Qt.AlignmentFlag.AlignLeft
                painter.drawText(QRectF(x, y, half, PORT_ROW),
                                 Qt.AlignmentFlag.AlignVCenter | align,
                                 metrics.elidedText(port.label, Qt.TextElideMode.ElideRight, half))

    def itemChange(self, change, value):  # noqa: N802 (API Qt)
        """Qt : les liens suivent le nœud ; le bord suit la sélection."""
        if change == QGraphicsItem.GraphicsItemChange.ItemPositionHasChanged:
            for link in self.links:
                link.refresh()
        return super().itemChange(change, value)


class LinkItem(QGraphicsPathItem):
    """Un lien : courbe d'une sortie vers une entrée."""

    def __init__(self, view: LinkView, start: PortItem, end: PortItem) -> None:
        super().__init__()
        self.view, self.start, self.end = view, start, end
        self.setFlag(QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.setZValue(0.5)
        start.connected = end.connected = True
        start.node.links.append(self)
        end.node.links.append(self)
        self.refresh()

    def refresh(self) -> None:
        """Recalcule la courbe (un nœud a bougé)."""
        self.setPath(curve(self.start.scene_center(), self.end.scene_center()))

    def shape(self) -> QPainterPath:
        """Qt : zone cliquable plus large que le trait."""
        from PySide6.QtGui import QPainterPathStroker
        stroker = QPainterPathStroker()
        stroker.setWidth(10)
        return stroker.createStroke(self.path())

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None) -> None:
        """Qt : trait de la couleur de la sorte, accent si choisi."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = _color("graph.node.selected") if self.isSelected() else _port_color(self.view.kind)
        painter.setPen(QPen(color, 3 if self.isSelected() else 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPath(self.path())


class CommentItem(QGraphicsItem):
    """Cadre de commentaire : déplacé, il emmène les nœuds qu'il contient ; son
    coin bas droit le redimensionne."""

    def __init__(self, view: CommentView) -> None:
        super().__init__()
        self.view = view
        self.size = QPointF(view.w, view.h)
        self.setPos(view.x, view.y)
        self.setZValue(-1)
        self.setFlags(QGraphicsItem.GraphicsItemFlag.ItemIsMovable
                      | QGraphicsItem.GraphicsItemFlag.ItemIsSelectable)
        self.resizing = False

    def boundingRect(self) -> QRectF:  # noqa: N802 (API Qt)
        """Qt : le cadre."""
        return QRectF(0, 0, self.size.x(), self.size.y())

    def handle_rect(self) -> QRectF:
        """Poignée de redimensionnement (coin bas droit)."""
        return QRectF(self.size.x() - HANDLE, self.size.y() - HANDLE, HANDLE, HANDLE)

    def paint(self, painter: QPainter, option: QStyleOptionGraphicsItem, widget=None) -> None:
        """Qt : fond translucide, titre, poignée."""
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.boundingRect()
        painter.setBrush(_color("graph.comment"))
        border = _color("graph.node.selected") if self.isSelected() else _color("graph.comment.border")
        painter.setPen(QPen(border, 1.5))
        painter.drawRoundedRect(rect, Metrics.RADIUS, Metrics.RADIUS)
        painter.setFont(ThemeManager.instance().get_font("ui.bold"))
        painter.setPen(_color("text"))
        painter.drawText(rect.adjusted(PADDING, PADDING / 2, -PADDING, 0),
                         Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft
                         | Qt.TextFlag.TextWordWrap, self.view.text)
        handle = self.handle_rect()
        painter.setPen(QPen(border, 1))
        for i in range(3):
            d = 4 + i * 4
            painter.drawLine(QPointF(handle.right() - d, handle.bottom() - 2),
                             QPointF(handle.right() - 2, handle.bottom() - d))

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : le coin redimensionne ; ailleurs, le cadre se déplace."""
        self.resizing = self.handle_rect().contains(event.pos())
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : redimensionne (coin) ou déplace."""
        if self.resizing:
            self.prepareGeometryChange()
            self.size = QPointF(max(40.0, event.pos().x()), max(40.0, event.pos().y()))
            self.update()
            return
        super().mouseMoveEvent(event)


def curve(a: QPointF, b: QPointF) -> QPainterPath:
    """Courbe de Bézier horizontale de ``a`` (sortie) à ``b`` (entrée)."""
    path = QPainterPath(a)
    dx = max(40.0, abs(b.x() - a.x()) * 0.5)
    path.cubicTo(QPointF(a.x() + dx, a.y()), QPointF(b.x() - dx, b.y()), b)
    return path


# ══════════════════════════════════════════════════════════════════════════════
#  Vue
# ══════════════════════════════════════════════════════════════════════════════

class GraphView(QGraphicsView):
    """Vue d'un graphe de nœuds, éditable à la souris.

    Signals:
        selection_changed(): la sélection a changé.
        moved(dict): fin d'un déplacement — identifiant → ``(x, y)`` des nœuds
            et cadres déplacés.
        connect_requested(str, str, str, str): relier ``source.sortie`` à
            ``cible.entrée``.
        comment_resized(str, float, float): nouvelle taille d'un cadre.
        context_requested(QPointF, QPoint): menu contextuel sur le fond
            (position dans le graphe, position à l'écran).
        node_activated(str): double-clic sur un nœud.
        zoom_changed(float): le zoom a changé.
    """

    selection_changed = Signal()
    moved = Signal(dict)
    connect_requested = Signal(str, str, str, str)
    comment_resized = Signal(str, float, float)
    context_requested = Signal(QPointF, object)
    node_activated = Signal(str)
    zoom_changed = Signal(float)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._scene = QGraphicsScene(self)
        self._scene.setSceneRect(QRectF(-20000, -20000, 40000, 40000))
        self.setScene(self._scene)
        self.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        self.setViewportUpdateMode(QGraphicsView.ViewportUpdateMode.FullViewportUpdate)
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorUnderMouse)
        self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.nodes: dict[str, NodeItem] = {}
        self.links: dict[tuple, LinkItem] = {}
        self.comments: dict[str, CommentItem] = {}
        self._drag_link: QGraphicsPathItem | None = None
        self._drag_port: PortItem | None = None
        self._press_positions: dict[str, QPointF] = {}
        self._carried: dict[str, list[NodeItem]] = {}
        self._pan: QPointF | None = None
        self._space = False
        self._filling = False
        self._glow: dict[str, float] = {}
        self._glow_timer = QTimer(self)
        self._glow_timer.setInterval(FLASH_STEP_MS)
        self._glow_timer.timeout.connect(self._fade)
        self._scene.selectionChanged.connect(self._on_selection)

    # ── Contenu ───────────────────────────────────────────────────────────

    def set_content(self, nodes: list[NodeView], links: list[LinkView],
                    comments: list[CommentView] = ()) -> None:
        """Remplace ce qui est affiché ; la sélection est gardée (par identifiant)."""
        selected = set(self.selected_nodes()) | set(self.selected_comments())
        selected_links = set(self.selected_links())
        self._filling = True
        self._cancel_link()
        self._scene.clear()
        self.nodes, self.links, self.comments = {}, {}, {}
        for comment in comments:
            item = CommentItem(comment)
            self._scene.addItem(item)
            self.comments[comment.id] = item
            item.setSelected(comment.id in selected)
        for node in nodes:
            item = NodeItem(node)
            self._scene.addItem(item)
            self.nodes[node.id] = item
            item.setSelected(node.id in selected)
            item.glow = self._glow.get(node.id, 0.0)
        for link in links:
            source, target = self.nodes.get(link.source), self.nodes.get(link.target)
            start = source.ports.get((link.out, True)) if source else None
            end = target.ports.get((link.port_in, False)) if target else None
            if start is None or end is None:
                continue
            item = LinkItem(link, start, end)
            self._scene.addItem(item)
            self.links[link.key] = item
            item.setSelected(link.key in selected_links)
        self._filling = False
        self.selection_changed.emit()

    # ── Nœuds allumés ─────────────────────────────────────────────────────

    def flash(self, ids) -> None:
        """Allume ces nœuds (ils viennent de s'exécuter) ; l'éclat s'efface en
        :data:`FLASH_SECONDS` secondes."""
        for node_id in ids:
            if node_id in self.nodes:
                self._glow[node_id] = 1.0
                self.nodes[node_id].glow = 1.0
                self.nodes[node_id].update()
        if self._glow and not self._glow_timer.isActive():
            self._glow_timer.start()

    @property
    def lit_nodes(self) -> list[str]:
        """Nœuds encore allumés."""
        return list(self._glow)

    def _fade(self) -> None:
        step = FLASH_STEP_MS / 1000 / FLASH_SECONDS
        for node_id in list(self._glow):
            glow = max(0.0, self._glow[node_id] - step)
            if glow:
                self._glow[node_id] = glow
            else:
                del self._glow[node_id]
            item = self.nodes.get(node_id)
            if item is not None and _alive(item):
                item.glow = glow
                item.update()
        if not self._glow:
            self._glow_timer.stop()

    # ── Sélection ─────────────────────────────────────────────────────────

    def selected_nodes(self) -> list[str]:
        """Nœuds choisis."""
        return [i for i, item in self.nodes.items() if _alive(item) and item.isSelected()]

    def selected_comments(self) -> list[str]:
        """Cadres choisis."""
        return [i for i, item in self.comments.items() if _alive(item) and item.isSelected()]

    def selected_links(self) -> list[tuple]:
        """Liens choisis (clés ``(source, sortie, cible, entrée)``)."""
        return [k for k, item in self.links.items() if _alive(item) and item.isSelected()]

    def select(self, ids=(), links=()) -> None:
        """Choisit ces nœuds ou cadres et ces liens (le reste ne l'est plus)."""
        ids, links = set(ids), set(links)
        self._filling = True
        for key, item in (*self.nodes.items(), *self.comments.items()):
            item.setSelected(key in ids)
        for key, item in self.links.items():
            item.setSelected(key in links)
        self._filling = False
        self.selection_changed.emit()

    def select_all(self) -> None:
        """Choisit tous les nœuds et cadres."""
        self.select([*self.nodes, *self.comments])

    def _on_selection(self) -> None:
        if not self._filling:
            self.selection_changed.emit()

    # ── Vue : zoom et déplacement ─────────────────────────────────────────

    @property
    def zoom(self) -> float:
        """Zoom actuel (1 : taille réelle)."""
        return self.transform().m11()

    def set_zoom(self, value: float) -> None:
        """Règle le zoom (borné), autour du centre de la vue."""
        value = max(ZOOM_MIN, min(ZOOM_MAX, value))
        anchor = self.transformationAnchor()
        self.setTransformationAnchor(QGraphicsView.ViewportAnchor.AnchorViewCenter)
        self.scale(value / self.zoom, value / self.zoom)
        self.setTransformationAnchor(anchor)
        self.zoom_changed.emit(self.zoom)

    def zoom_to_fit(self) -> None:
        """Montre tout le graphe (sans dépasser la taille réelle)."""
        items = [*self.nodes.values(), *self.comments.values()]
        if not items:
            self.set_zoom(1.0)
            self.centerOn(0, 0)
            return
        rect = QRectF()
        for item in items:
            rect = rect.united(item.sceneBoundingRect())
        rect.adjust(-40, -40, 40, 40)
        self.fitInView(rect, Qt.AspectRatioMode.KeepAspectRatio)
        if self.zoom > 1.0:
            self.set_zoom(1.0)
        self.centerOn(rect.center())
        self.zoom_changed.emit(self.zoom)

    def view_center(self) -> QPointF:
        """Centre de la vue, en coordonnées du graphe."""
        return self.mapToScene(self.viewport().rect().center())

    def wheelEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : la molette zoome autour de la souris."""
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        value = max(ZOOM_MIN, min(ZOOM_MAX, self.zoom * factor))
        self.scale(value / self.zoom, value / self.zoom)
        self.zoom_changed.emit(self.zoom)

    def drawBackground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802 (API Qt)
        """Qt : fond et grille du thème."""
        painter.fillRect(rect, _color("canvas.bg"))
        if self.zoom < 0.4:
            return
        left, top = int(rect.left()) - int(rect.left()) % GRID, int(rect.top()) - int(rect.top()) % GRID
        for step, role in ((GRID, "canvas.grid"), (GRID * 5, "canvas.grid.accent")):
            painter.setPen(QPen(_color(role), 0))
            x = left - left % step
            while x < rect.right():
                painter.drawLine(QPointF(x, rect.top()), QPointF(x, rect.bottom()))
                x += step
            y = top - top % step
            while y < rect.bottom():
                painter.drawLine(QPointF(rect.left(), y), QPointF(rect.right(), y))
                y += step

    # ── Souris ────────────────────────────────────────────────────────────

    def _port_at(self, pos) -> PortItem | None:
        for item in self.items(pos):
            if isinstance(item, PortItem):
                return item
        return None

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : port → tirer un lien ; milieu ou Espace → déplacer la vue."""
        if event.button() == Qt.MouseButton.MiddleButton or \
                (self._space and event.button() == Qt.MouseButton.LeftButton):
            self._pan = event.position()
            self.viewport().setCursor(Qt.CursorShape.ClosedHandCursor)
            return
        if event.button() == Qt.MouseButton.LeftButton:
            port = self._port_at(event.position().toPoint())
            if port is not None:
                self._drag_port = port
                self._drag_link = QGraphicsPathItem()
                self._drag_link.setPen(QPen(_port_color(port.port.kind), 2, Qt.PenStyle.DashLine))
                self._drag_link.setZValue(3)
                self._scene.addItem(self._drag_link)
                return
        super().mousePressEvent(event)
        if event.button() == Qt.MouseButton.LeftButton:
            self._remember_positions()

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : suit le lien tiré, la vue déplacée, ou les éléments glissés."""
        if self._pan is not None:
            delta = event.position() - self._pan
            self._pan = event.position()
            self.horizontalScrollBar().setValue(self.horizontalScrollBar().value() - int(delta.x()))
            self.verticalScrollBar().setValue(self.verticalScrollBar().value() - int(delta.y()))
            return
        if self._drag_link is not None:
            here = self.mapToScene(event.position().toPoint())
            start = self._drag_port.scene_center()
            path = curve(start, here) if self._drag_port.output else curve(here, start)
            self._drag_link.setPath(path)
            return
        super().mouseMoveEvent(event)
        self._carry_nodes()

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : finit le lien (sur un port compatible), le déplacement ou le
        redimensionnement."""
        if self._pan is not None:
            self._pan = None
            self.viewport().unsetCursor()
            return
        if self._drag_link is not None:
            port = self._port_at(event.position().toPoint())
            start = self._drag_port
            self._cancel_link()
            if port is not None and port.output != start.output and port.node is not start.node \
                    and port.port.kind == start.port.kind:
                a, b = (start, port) if start.output else (port, start)
                self.connect_requested.emit(a.node.view.id, a.port.name, b.node.view.id, b.port.name)
            return
        resized = [c for c in self.comments.values() if c.resizing]
        super().mouseReleaseEvent(event)
        for comment in resized:
            comment.resizing = False
            self.comment_resized.emit(comment.view.id, comment.size.x(), comment.size.y())
        if resized:
            return
        self._emit_moves()

    def mouseDoubleClickEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : double-clic sur un nœud."""
        for item in self.items(event.position().toPoint()):
            if isinstance(item, NodeItem):
                self.node_activated.emit(item.view.id)
                return
        super().mouseDoubleClickEvent(event)

    def contextMenuEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : demande un menu contextuel à l'hôte."""
        self.context_requested.emit(self.mapToScene(event.pos()), event.globalPos())

    def keyPressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : Espace maintenu → déplacer la vue à la souris ; Échap → annuler un lien."""
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space = True
            self.setDragMode(QGraphicsView.DragMode.NoDrag)
            self.viewport().setCursor(Qt.CursorShape.OpenHandCursor)
            return
        if event.key() == Qt.Key.Key_Escape and self._drag_link is not None:
            self._cancel_link()
            return
        super().keyPressEvent(event)

    def keyReleaseEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Qt : Espace relâché."""
        if event.key() == Qt.Key.Key_Space and not event.isAutoRepeat():
            self._space = False
            self.setDragMode(QGraphicsView.DragMode.RubberBandDrag)
            self.viewport().unsetCursor()
            return
        super().keyReleaseEvent(event)

    def _cancel_link(self) -> None:
        if self._drag_link is not None and _alive(self._drag_link):
            self._scene.removeItem(self._drag_link)
        self._drag_link = None
        self._drag_port = None

    # ── Déplacements ──────────────────────────────────────────────────────

    def _remember_positions(self) -> None:
        """Positions au début d'un glisser ; un cadre retient les nœuds qu'il contient."""
        self._press_positions = {}
        self._carried = {}
        for key, item in (*self.nodes.items(), *self.comments.items()):
            if item.isSelected():
                self._press_positions[key] = QPointF(item.pos())
        for key, comment in self.comments.items():
            if comment.isSelected() and not comment.resizing:
                area = comment.sceneBoundingRect()
                inside = [n for n in self.nodes.values()
                          if not n.isSelected() and area.contains(n.sceneBoundingRect())]
                self._carried[key] = inside
                for node in inside:
                    self._press_positions[node.view.id] = QPointF(node.pos())

    def _carry_nodes(self) -> None:
        for key, inside in self._carried.items():
            comment = self.comments.get(key)
            start = self._press_positions.get(key)
            if comment is None or start is None:
                continue
            delta = comment.pos() - start
            for node in inside:
                node.setPos(self._press_positions[node.view.id] + delta)

    def _emit_moves(self) -> None:
        moved = {}
        for key, start in self._press_positions.items():
            item = self.nodes.get(key) or self.comments.get(key)
            if item is not None and _alive(item) and item.pos() != start:
                moved[key] = (item.pos().x(), item.pos().y())
        self._press_positions, self._carried = {}, {}
        if moved:
            self.moved.emit(moved)


def _alive(item) -> bool:
    """L'élément Qt existe-t-il encore (pas détruit par ``scene.clear()``) ?"""
    try:
        item.scene()
    except RuntimeError:
        return False
    return True
