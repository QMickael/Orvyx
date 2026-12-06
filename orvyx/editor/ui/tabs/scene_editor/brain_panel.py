"""
orvyx/editor/ui/tabs/scene_editor/brain_panel.py

Panneau « États de l'IA » de ScenEd : la machine à états du composant
``Brain`` de l'entité choisie (format : :mod:`orvyx.runtime.brain`).

  ┌──────────────────────────────────────┬───────────────────────────────┐
  │ ＋État  －  ▶ Départ                  │ Nom, Comportement             │
  │  ┌────────┐        ┌────────┐        │ Réglages (vide : composant)   │
  │  │▶ Poste │──────▶│ Ronde  │○       │ À l'entrée / À la sortie      │
  │  └────────┘        └────────┘        │ Transitions → Halte : …       │
  │                      ▲   │           │   Vers [ ▾]  Condition [ ▾]   │
  │                    ┌─┴───▼──┐        │                               │
  │                    │ Halte  │        │                               │
  └──────────────────────────────────────┴───────────────────────────────┘

Graphe : un clic choisit un état (ou une flèche : sa transition), glisser
le déplace ; glisser depuis la poignée ○ d'un état vers un autre crée une
transition. L'état de départ est marqué ▶, ceux qu'on ne peut pas atteindre
sont en pointillés. Toute modification passe par l'annulation de la scène.

Couleurs : rôles du ThemeManager ; textes : contexte « SceneEd » (les
conditions et les actions : « LangEd », éditeurs partagés avec les dialogues).
"""
from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit, QListWidget, QMenu,
    QScrollArea, QSplitter, QStackedWidget, QToolButton, QVBoxLayout, QWidget,
)

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.dock import OrvyxDockWidget
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import (
    ActionListEditor, ConditionEditor, describe_condition,
)
from orvyx.runtime import brain as fmt

# Taille d'un état dans le graphe (pixels).
NODE_W, NODE_H = 132.0, 42.0
# Rayon de la poignée qui crée une transition, rayon de clic d'une flèche.
HANDLE_R, ARROW_HIT = 6.0, 6.0

# Libellés des comportements : ceux du composant (contexte « Components »).
BEHAVIOUR_LABELS = {
    "idle": QT_TRANSLATE_NOOP("Components", "Stand still"),
    "wander": QT_TRANSLATE_NOOP("Components", "Wander"),
    "patrol": QT_TRANSLATE_NOOP("Components", "Patrol a path"),
    "chase": QT_TRANSLATE_NOOP("Components", "Chase the player"),
    "flee": QT_TRANSLATE_NOOP("Components", "Flee the player"),
    "return": QT_TRANSLATE_NOOP("Components", "Go back to its post"),
}
# Réglages d'un état modifiables ici (texte libre ou nombre) : clé → libellé.
TEXT_SETTINGS = {
    "path": QT_TRANSLATE_NOOP("Components", "Patrol path"),
    "zone": QT_TRANSLATE_NOOP("Components", "Wander zone"),
}
# … et la liste de choix du projet de chacun (voir orvyx.core.catalog).
TEXT_SETTINGS_SOURCES = {"path": "path", "zone": "object"}
NUMBER_SETTINGS = {
    "speed": QT_TRANSLATE_NOOP("Components", "Speed"),
    "run_speed": QT_TRANSLATE_NOOP("Components", "Running speed"),
    "sight": QT_TRANSLATE_NOOP("Components", "Sight range"),
    "give_up": QT_TRANSLATE_NOOP("Components", "Gives up beyond"),
    "pause": QT_TRANSLATE_NOOP("Components", "Pause (s)"),
}


def _number(text: str) -> float | None:
    try:
        return float(text.replace(",", ".").strip())
    except ValueError:
        return None


# ══════════════════════════════════════════════════════════════════════════════
#  Graphe
# ══════════════════════════════════════════════════════════════════════════════

class StateGraph(QWidget):
    """Les états d'un ``Brain`` en boîtes, les transitions en flèches.

    Signals:
        state_selected(str): état choisi (``""`` : aucun).
        transition_selected(str, int): transition choisie (état, numéro).
        state_dragged(str, float, float): état glissé à (x, y) ; ``drag_finished()`` à la fin.
        link_requested(str, str): glisser d'une poignée : transition de l'un vers l'autre.
    """

    state_selected = Signal(str)
    transition_selected = Signal(str, int)
    state_dragged = Signal(str, float, float)
    drag_finished = Signal()
    link_requested = Signal(str, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(240, 140)
        self.setMouseTracking(True)
        self.props: dict = {}
        self.current: str = ""
        self.current_transition: tuple[str, int] | None = None
        self.unreachable: set[str] = set()
        # État où est l'entité dans le jeu lancé (``""`` : le jeu ne tourne pas).
        self.live: str = ""
        self.empty_text = ""
        self._drag: tuple[str, QPointF] | None = None     # état, décalage du clic
        self._link: tuple[str, QPointF] | None = None     # état source, point courant

    # --- données ----------------------------------------------------------

    def set_brain(self, props: dict | None) -> None:
        """Affiche les états de ``props`` (propriétés du composant)."""
        self.props = props if props is not None else {}
        self.unreachable = set(fmt.unreachable(self.props))
        if not fmt.find(self.props, self.current):
            self.current = ""
        self.fit_size()
        self.update()

    def fit_size(self) -> None:
        """Taille minimale : tous les états (le panneau défile au-delà)."""
        right = bottom = 0.0
        for state in fmt.states(self.props):
            right = max(right, float(state.get("x", 0)) + NODE_W)
            bottom = max(bottom, float(state.get("y", 0)) + NODE_H)
        self.setMinimumSize(int(max(240, right + 48)), int(max(140, bottom + 32)))

    def node_rect(self, name: str) -> QRectF | None:
        """Rectangle de l'état ``name`` (pixels du widget)."""
        state = fmt.find(self.props, name)
        if state is None:
            return None
        return QRectF(float(state.get("x", 0)), float(state.get("y", 0)), NODE_W, NODE_H)

    def handle_center(self, name: str) -> QPointF | None:
        """Centre de la poignée de l'état ``name`` (bord droit)."""
        rect = self.node_rect(name)
        return None if rect is None else QPointF(rect.right(), rect.center().y())

    def state_at(self, point: QPointF) -> str:
        """État sous ``point`` (``""`` : aucun) ; le dernier dessiné l'emporte."""
        for name in reversed(fmt.names(self.props)):
            rect = self.node_rect(name)
            if rect is not None and rect.contains(point):
                return name
        return ""

    def handle_at(self, point: QPointF) -> str:
        """État dont la poignée est sous ``point``."""
        for name in reversed(fmt.names(self.props)):
            center = self.handle_center(name)
            if center is not None and math.dist((center.x(), center.y()),
                                                (point.x(), point.y())) <= HANDLE_R + 2:
                return name
        return ""

    def arrows(self) -> list[tuple[str, int, QPointF, QPointF]]:
        """Flèches dessinées : (état source, numéro de transition, départ, arrivée)."""
        out = []
        for state in fmt.states(self.props):
            source = str(state.get("name", ""))
            for i, t in enumerate(fmt.transitions(state)):
                target = str(t.get("to", ""))
                a, b = self.node_rect(source), self.node_rect(target)
                if a is None or b is None or source == target:
                    continue
                both = any(x.get("to") == source for x in fmt.transitions(
                    fmt.find(self.props, target) or {}))
                start, end = _edge(a, b, 7.0 if both else 0.0)
                out.append((source, i, start, end))
        return out

    def transition_at(self, point: QPointF) -> tuple[str, int] | None:
        """Transition dont la flèche passe sous ``point``."""
        for source, i, start, end in self.arrows():
            if _segment_distance(point, start, end) <= ARROW_HIT:
                return source, i
        return None

    # --- souris -----------------------------------------------------------

    def mousePressEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Poignée : début d'une transition ; état : choix et glissement ; flèche : choix."""
        if event.button() != Qt.MouseButton.LeftButton:
            return
        point = event.position()
        source = self.handle_at(point)
        if source:
            self._link = (source, point)
            return
        name = self.state_at(point)
        if name:
            rect = self.node_rect(name)
            self._drag = (name, point - rect.topLeft())
            self.select(name)
            return
        hit = self.transition_at(point)
        if hit is not None:
            self.select_transition(*hit)
        else:
            self.select("")

    def mouseMoveEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Glisse l'état, ou tire la flèche d'une nouvelle transition."""
        point = event.position()
        if self._link is not None:
            self._link = (self._link[0], point)
            self.update()
        elif self._drag is not None:
            name, offset = self._drag
            top_left = point - offset
            self.state_dragged.emit(name, round(max(0.0, top_left.x())),
                                    round(max(0.0, top_left.y())))
        else:
            self.setCursor(Qt.CursorShape.CrossCursor if self.handle_at(point)
                           else Qt.CursorShape.ArrowCursor)

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802 (API Qt)
        """Fin du glissement ; lâché sur un état : la transition est demandée."""
        if self._link is not None:
            source, _ = self._link
            self._link = None
            target = self.state_at(event.position())
            if target and target != source:
                self.link_requested.emit(source, target)
            self.update()
        elif self._drag is not None:
            self._drag = None
            self.drag_finished.emit()

    def select(self, name: str) -> None:
        """Choisit l'état ``name`` (``""`` : aucun) et le signale."""
        self.current, self.current_transition = name, None
        self.update()
        self.state_selected.emit(name)

    def select_transition(self, source: str, index: int) -> None:
        """Choisit une transition (et son état) et la signale."""
        self.current, self.current_transition = source, (source, index)
        self.update()
        self.transition_selected.emit(source, index)

    # --- dessin -----------------------------------------------------------

    def paintEvent(self, _event) -> None:  # noqa: N802 (API Qt)
        """Flèches, états, poignées ; un texte d'aide sans états."""
        t = ThemeManager.instance()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.fillRect(self.rect(), t.get_color("canvas.bg"))
        if not fmt.states(self.props):
            painter.setPen(t.get_color("text.dim"))
            painter.drawText(QRectF(self.rect()).adjusted(16, 16, -16, -16),
                             Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap,
                             self.empty_text)
            painter.end()
            return
        metrics = QFontMetricsF(self.font())
        for source, i, start, end in self.arrows():
            chosen = self.current_transition == (source, i)
            color = t.get_color("accent" if chosen else "text.secondary")
            self._paint_arrow(painter, start, end, color, 2.0 if chosen else 1.2)
            state = fmt.find(self.props, source)
            when = fmt.transitions(state)[i].get("when")
            label = metrics.elidedText(describe_condition(when), Qt.TextElideMode.ElideRight,
                                       150)
            box = metrics.boundingRect(label).adjusted(-3, -1, 3, 1)
            box.moveCenter(_label_center(start, end, box))
            painter.fillRect(box, t.get_color("canvas.bg"))
            painter.setPen(color)
            painter.drawText(box, Qt.AlignmentFlag.AlignCenter, label)
        start_name = fmt.start(self.props)
        for name in fmt.names(self.props):
            self._paint_state(painter, name, name == start_name, metrics)
        if self._link is not None:
            source, point = self._link
            self._paint_arrow(painter, self.handle_center(source), point,
                              t.get_color("accent"), 1.5)
        painter.end()

    def _paint_state(self, painter: QPainter, name: str, first: bool,
                     metrics: QFontMetricsF) -> None:
        t = ThemeManager.instance()
        rect = self.node_rect(name)
        state = fmt.find(self.props, name) or {}
        chosen = name == self.current and self.current_transition is None
        pen = QPen(t.get_color("accent" if chosen or first else "border"),
                   2.0 if chosen or first else 1.0)
        if name in self.unreachable:
            pen.setStyle(Qt.PenStyle.DashLine)
        painter.setPen(pen)
        painter.setBrush(t.get_color("surface.selected" if chosen else "surface"))
        if name == self.live:                            # l'état en cours, dans le jeu
            painter.save()
            painter.setPen(QPen(t.get_color("success"), 3.0))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(rect.adjusted(-4, -4, 4, 4), 8, 8)
            painter.restore()
        painter.drawRoundedRect(rect, 6, 6)
        title = ("▶ " if first else "") + (name or "?")
        painter.setPen(t.get_color("text.dim" if name in self.unreachable else "text"))
        inner = rect.adjusted(8, 3, -10, -3)
        top = QRectF(inner.left(), inner.top(), inner.width(), inner.height() / 2)
        painter.drawText(top, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         metrics.elidedText(title, Qt.TextElideMode.ElideRight, top.width()))
        behaviour = translate("Components", BEHAVIOUR_LABELS.get(
            str(state.get("behaviour", "idle")), "?"))
        bottom = top.translated(0, inner.height() / 2)
        painter.setPen(t.get_color("text.secondary"))
        painter.drawText(bottom, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                         metrics.elidedText(behaviour, Qt.TextElideMode.ElideRight,
                                            bottom.width()))
        if name == self.live:
            painter.setPen(t.get_color("success"))
            painter.drawText(QRectF(rect.left(), rect.top() - 18, rect.width(), 14),
                             Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                             "● " + translate("SceneEd", "in game"))
        handle = self.handle_center(name)
        painter.setPen(QPen(t.get_color("accent"), 1.5))
        painter.setBrush(t.get_color("canvas.bg"))
        painter.drawEllipse(handle, HANDLE_R / 1.5, HANDLE_R / 1.5)

    @staticmethod
    def _paint_arrow(painter: QPainter, start: QPointF, end: QPointF, color, width: float) -> None:
        painter.setPen(QPen(color, width))
        painter.drawLine(start, end)
        dx, dy = end.x() - start.x(), end.y() - start.y()
        length = math.hypot(dx, dy) or 1.0
        ux, uy = dx / length, dy / length
        size = 8.0
        head = QPolygonF([end,
                          QPointF(end.x() - ux * size - uy * size / 2,
                                  end.y() - uy * size + ux * size / 2),
                          QPointF(end.x() - ux * size + uy * size / 2,
                                  end.y() - uy * size - ux * size / 2)])
        path = QPainterPath()
        path.addPolygon(head)
        painter.fillPath(path, color)


def _label_center(start: QPointF, end: QPointF, box: QRectF) -> QPointF:
    """Centre de l'étiquette d'une flèche : à côté de son milieu, du côté où
    les flèches d'un aller-retour s'écartent (les deux étiquettes ne se
    recouvrent pas)."""
    dx, dy = end.x() - start.x(), end.y() - start.y()
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length, dx / length
    reach = 4 + abs(nx) * box.width() / 2 + abs(ny) * box.height() / 2
    middle = (start + end) / 2
    return QPointF(middle.x() + nx * reach, middle.y() + ny * reach)


def _edge(a: QRectF, b: QRectF, shift: float) -> tuple[QPointF, QPointF]:
    """Segment du bord de ``a`` au bord de ``b`` (décalé de ``shift`` sur le
    côté : les deux sens d'un aller-retour ne se recouvrent pas)."""
    ca, cb = a.center(), b.center()
    dx, dy = cb.x() - ca.x(), cb.y() - ca.y()
    length = math.hypot(dx, dy) or 1.0
    nx, ny = -dy / length * shift, dx / length * shift
    ca, cb = QPointF(ca.x() + nx, ca.y() + ny), QPointF(cb.x() + nx, cb.y() + ny)
    return _clip(a, ca, cb), _clip(b, cb, ca)


def _clip(rect: QRectF, inside: QPointF, toward: QPointF) -> QPointF:
    """Point où le segment ``inside → toward`` sort de ``rect``."""
    dx, dy = toward.x() - inside.x(), toward.y() - inside.y()
    hw, hh = rect.width() / 2, rect.height() / 2
    s = min(1.0, hw / abs(dx) if dx else math.inf, hh / abs(dy) if dy else math.inf)
    return QPointF(inside.x() + dx * s, inside.y() + dy * s)


def _segment_distance(p: QPointF, a: QPointF, b: QPointF) -> float:
    ax, ay, bx, by = a.x(), a.y(), b.x(), b.y()
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy or 1.0
    k = max(0.0, min(1.0, ((p.x() - ax) * dx + (p.y() - ay) * dy) / length2))
    return math.hypot(p.x() - (ax + k * dx), p.y() - (ay + k * dy))


# ══════════════════════════════════════════════════════════════════════════════
#  Panneau
# ══════════════════════════════════════════════════════════════════════════════

class BrainPanel(OrvyxDockWidget):
    """Panneau « États de l'IA » : graphe et formulaire de l'état choisi.

    Signals:
        changed(str): les états de l'entité ``uid`` ont changé.
    """

    changed = Signal(str)

    def __init__(self, parent=None) -> None:
        self._content: QWidget | None = None
        self._doc: SceneDocument | None = None
        self._entity: EntityData | None = None
        self._filling = False
        #: État de chaque IA dans le jeu lancé : uid → nom de l'état.
        self.live_states: dict[str, str] = {}
        #: Noms du projet pour les listes de choix (voir :mod:`orvyx.core.catalog`).
        self.catalog_provider: Callable[[], Any] | None = None
        super().__init__("scene.brain", QT_TRANSLATE_NOOP("SceneEd", "AI states"), parent,
                         tr_context="SceneEd", floatable=True, movable=True)
        self._build_ui()

    # --- construction -------------------------------------------------------

    def _build_ui(self) -> None:
        t = ThemeManager.instance()
        content = QWidget()
        root = QVBoxLayout(content)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        self._pages = QStackedWidget()
        root.addWidget(self._pages)

        self._hint = QLabel()
        self._hint.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._hint.setWordWrap(True)
        self._pages.addWidget(self._hint)

        editor = QWidget()
        lay = QVBoxLayout(editor)
        lay.setContentsMargins(Spacing.SM, Spacing.XS, Spacing.SM, Spacing.SM)
        lay.setSpacing(Spacing.XS)
        bar = QHBoxLayout()
        bar.setSpacing(Spacing.XS)
        self.btn_add = QToolButton()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_add.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextBesideIcon)
        self.btn_add.clicked.connect(lambda: self.add_state())
        self.btn_remove = QToolButton()
        self.btn_remove.setIcon(t.get_icon("list.remove"))
        self.btn_remove.clicked.connect(self.remove_state)
        self.btn_start = QToolButton()
        self.btn_start.clicked.connect(self.make_start)
        for b in (self.btn_add, self.btn_remove, self.btn_start):
            bar.addWidget(b)
        bar.addStretch(1)
        self.problems = QLabel()
        self.problems.setWordWrap(True)
        bar.addWidget(self.problems, 3)
        lay.addLayout(bar)

        split = QSplitter(Qt.Orientation.Horizontal)
        self.graph = StateGraph()
        graph_scroll = QScrollArea()
        graph_scroll.setWidgetResizable(True)
        graph_scroll.setWidget(self.graph)
        self.graph.state_selected.connect(lambda _n: self._show_state())
        self.graph.transition_selected.connect(self._on_transition_clicked)
        self.graph.state_dragged.connect(self._on_dragged)
        self.graph.drag_finished.connect(self._end_group)
        self.graph.link_requested.connect(self.add_transition)
        split.addWidget(graph_scroll)
        split.addWidget(self._build_form())
        split.setStretchFactor(0, 3)
        split.setStretchFactor(1, 2)
        lay.addWidget(split, 1)
        self._pages.addWidget(editor)

        self._content = content
        self.setWidget(content)
        self._retranslate()
        self._apply_theme()
        self.set_entity(None)

    def _build_form(self) -> QWidget:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.form = QWidget()
        form = QFormLayout(self.form)
        form.setContentsMargins(Spacing.SM, 0, 0, 0)
        form.setSpacing(Spacing.XS)
        self._form = form
        self.name = QLineEdit()
        self.name.editingFinished.connect(self._on_name)
        self.behaviour = QComboBox()
        for key in fmt.BEHAVIOURS:
            self.behaviour.addItem("", key)
        self.behaviour.currentIndexChanged.connect(
            lambda _i: self._set_setting("behaviour", self.behaviour.currentData()))
        self.calm = QComboBox()
        for key in ("", "idle", "wander", "patrol", "return"):
            self.calm.addItem("", key)
        self.calm.currentIndexChanged.connect(
            lambda _i: self._set_setting("calm", self.calm.currentData() or None))
        self.look = QCheckBox()
        self.look.toggled.connect(lambda on: self._set_setting("look", True if on else None))
        self.settings: dict[str, QLineEdit | ChoiceBox] = {}
        for key in (*TEXT_SETTINGS, *NUMBER_SETTINGS):
            edit = ChoiceBox() if key in TEXT_SETTINGS else QLineEdit()
            edit.editingFinished.connect(lambda k=key: self._on_setting(k))
            self.settings[key] = edit
        self.enter = ActionListEditor()
        self.enter.changed.connect(lambda a: self._set_setting("enter", a or None))
        self.exit = ActionListEditor()
        self.exit.changed.connect(lambda a: self._set_setting("exit", a or None))

        self.transitions = QListWidget()
        self.transitions.setMaximumHeight(80)
        self.transitions.currentRowChanged.connect(self._show_transition)
        t = ThemeManager.instance()
        tbar = QHBoxLayout()
        tbar.setSpacing(Spacing.XS)
        self.btn_add_transition = QToolButton()
        self.btn_add_transition.setIcon(t.get_icon("list.add"))
        self.btn_add_transition.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.targets_menu = QMenu(self.btn_add_transition)
        self.targets_menu.aboutToShow.connect(self._fill_targets_menu)
        self.btn_add_transition.setMenu(self.targets_menu)
        self.btn_remove_transition = QToolButton()
        self.btn_remove_transition.setIcon(t.get_icon("list.remove"))
        self.btn_remove_transition.clicked.connect(self.remove_transition)
        self.btn_up = QToolButton()
        self.btn_up.setIcon(t.get_icon("item.up"))
        self.btn_up.clicked.connect(lambda: self.move_transition(-1))
        self.btn_down = QToolButton()
        self.btn_down.setIcon(t.get_icon("item.down"))
        self.btn_down.clicked.connect(lambda: self.move_transition(1))
        for b in (self.btn_add_transition, self.btn_remove_transition, self.btn_up, self.btn_down):
            tbar.addWidget(b)
        tbar.addStretch(1)
        self.target = QComboBox()
        self.target.activated.connect(lambda _i: self._on_target())
        self.condition = ConditionEditor(ai=True)
        self.condition.changed.connect(self._on_condition)
        box = QWidget()
        box_lay = QVBoxLayout(box)
        box_lay.setContentsMargins(0, 0, 0, 0)
        box_lay.setSpacing(Spacing.XS)
        box_lay.addWidget(self.transitions)
        box_lay.addLayout(tbar)
        self.transition_form = QWidget()
        tf = QFormLayout(self.transition_form)
        tf.setContentsMargins(0, 0, 0, 0)
        tf.setSpacing(Spacing.XS)
        self._lbl_target, self._lbl_condition = QLabel(), QLabel()
        tf.addRow(self._lbl_target, self.target)
        tf.addRow(self._lbl_condition, self.condition)
        box_lay.addWidget(self.transition_form)

        self._labels: dict[str, QLabel] = {}
        rows: list[tuple[str, QWidget]] = [
            ("name", self.name), ("behaviour", self.behaviour), ("calm", self.calm),
            ("look", self.look), *[(k, self.settings[k]) for k in self.settings],
            ("enter", self.enter), ("exit", self.exit), ("transitions", box)]
        for key, widget in rows:
            label = QLabel()
            self._labels[key] = label
            form.addRow(label, widget)
        scroll.setWidget(self.form)
        return scroll

    def _apply_theme(self) -> None:
        super()._apply_theme()
        if self._content is None:               # appelé par le constructeur parent
            return
        t = self.theme
        self._content.setStyleSheet(f"""
            QLabel {{ color: {t.get_css("text.secondary")}; }}
            QScrollArea {{ border: none; background: {t.get_css("window.bg")}; }}
        """)
        self._hint.setStyleSheet(f"color: {t.get_css('text.dim')}; padding: {Spacing.LG}px;")
        self.problems.setStyleSheet(f"color: {t.get_css('warning')};")
        self.btn_start.setIcon(t.get_icon("game.play"))
        self.graph.update()

    def _retranslate(self) -> None:
        super()._retranslate()
        if self._content is None:
            return
        self._hint.setText(translate(
            "SceneEd", "Select an entity with a Brain component to edit its states."))
        self.btn_add.setText(translate("SceneEd", "State"))
        self.btn_add.setToolTip(translate("SceneEd", "Add a state"))
        self.btn_remove.setToolTip(translate("SceneEd", "Remove the state"))
        self.btn_start.setToolTip(translate("SceneEd", "Start in this state"))
        self.btn_add_transition.setToolTip(translate("SceneEd", "Add a transition to…"))
        self.btn_remove_transition.setToolTip(translate("SceneEd", "Remove the transition"))
        self.graph.empty_text = translate(
            "SceneEd", "No states: the Brain always does its behaviour.\n"
                       "Add states to switch between behaviours on conditions; "
                       "drag from the ○ of a state to another to add a transition.")
        texts = {"name": translate("SceneEd", "Name"),
                 "behaviour": translate("Components", "Behaviour"),
                 "calm": translate("Components", "When calm"),
                 "look": translate("SceneEd", "Look at the player"),
                 "enter": translate("SceneEd", "On enter"),
                 "exit": translate("SceneEd", "On exit"),
                 "transitions": translate("SceneEd", "Transitions")}
        texts.update({k: translate("Components", v) for k, v in
                      {**TEXT_SETTINGS, **NUMBER_SETTINGS}.items()})
        for key, label in self._labels.items():
            label.setText(texts[key])
        for i in range(self.behaviour.count()):
            self.behaviour.setItemText(i, translate(
                "Components", BEHAVIOUR_LABELS[self.behaviour.itemData(i)]))
        self.calm.setItemText(0, translate("SceneEd", "(as the component)"))
        for i in range(1, self.calm.count()):
            self.calm.setItemText(i, translate("Components",
                                               BEHAVIOUR_LABELS[self.calm.itemData(i)]))
        self._lbl_target.setText(translate("SceneEd", "To"))
        self._lbl_condition.setText(translate("SceneEd", "When"))
        for w in (self.condition, self.enter, self.exit):
            w.retranslate()
        self._refresh()

    # --- API --------------------------------------------------------------

    def set_document(self, doc: SceneDocument | None) -> None:
        """Scène des entités (pour les points d'annulation)."""
        self._doc = doc

    def set_entity(self, entity: EntityData | None) -> None:
        """Affiche les états de ``entity`` (rien sans composant ``Brain``)."""
        if entity is not self._entity:
            self.graph.current = ""
        self._entity = entity
        self._refresh()

    @property
    def props(self) -> dict | None:
        """Propriétés du ``Brain`` affiché (``None`` : aucun)."""
        comp = self._entity.get_component("Brain") if self._entity is not None else None
        return comp.props if comp is not None else None

    @property
    def current_state(self) -> dict | None:
        """L'état choisi dans le graphe."""
        props = self.props
        return fmt.find(props, self.graph.current) if props is not None else None

    def add_state(self, name: str = "", behaviour: str | None = None) -> str:
        """Ajoute un état (choisi ensuite) ; rend son nom."""
        props = self.props
        if props is None:
            return ""
        count = len(fmt.states(props))
        behaviour = behaviour or (str(props.get("behaviour") or "idle") if not count else "idle")
        base = name or translate("SceneEd", "State")
        x, y = 16 + (count % 3) * (NODE_W + 120), 24 + (count // 3) * (NODE_H + 72)
        created: dict = {}
        self._change(translate("SceneEd", "Add state"), None,
                     lambda p: created.update(fmt.add_state(p, base, behaviour, x, y)))
        self.graph.select(created["name"])
        return created["name"]

    def remove_state(self) -> None:
        """Retire l'état choisi (et les transitions qui y mènent)."""
        name = self.graph.current
        if self.current_state is not None:
            self._change(translate("SceneEd", "Remove state {name}").format(name=name), None,
                         lambda p: fmt.remove_state(p, name))
            self.graph.select("")

    def make_start(self) -> None:
        """L'état choisi devient l'état de départ."""
        name = self.graph.current
        if self.current_state is not None:
            self._change(translate("SceneEd", "Make {name} the start state").format(name=name), None,
                         lambda p: p.__setitem__("start", name))

    def rename_state(self, new: str) -> str:
        """Renomme l'état choisi ; rend le nom gardé."""
        old = self.graph.current
        result = [old]
        if self.current_state is not None and new.strip() and new.strip() != old:
            self._change(translate("SceneEd", "Rename state {name}").format(name=old), None,
                         lambda p: result.__setitem__(0, fmt.rename_state(p, old, new)))
            self.graph.current = result[0]
            self._show_state()
        return result[0]

    def add_transition(self, source: str, target: str) -> None:
        """Transition de ``source`` vers ``target`` (le joueur proche, par défaut)."""
        when = {"check": "player_near", "distance": 40}
        done: list = []
        self._change(translate("SceneEd", "Add transition {source} → {target}").format(
                     source=source, target=target), None,
                     lambda p: done.append(fmt.add_transition(p, source, target, when)))
        if done and done[0] is not None:
            index = len(fmt.transitions(fmt.find(self.props, source))) - 1
            self.graph.select_transition(source, index)

    def remove_transition(self) -> None:
        """Retire la transition choisie."""
        row, name = self.transitions.currentRow(), self.graph.current
        if self.current_state is not None and row >= 0:
            self._change(translate("SceneEd", "Remove transition of {name}").format(name=name), None,
                         lambda p: fmt.remove_transition(p, name, row))
            self._show_state()

    def move_transition(self, delta: int) -> None:
        """Monte ou descend la transition choisie (la première vraie l'emporte)."""
        state, row = self.current_state, self.transitions.currentRow()
        items = fmt.transitions(state) if state is not None else []
        if not (0 <= row < len(items) and 0 <= row + delta < len(items)):
            return

        def swap(_p: dict) -> None:
            items[row], items[row + delta] = items[row + delta], items[row]
            state["transitions"] = items
        self._change(translate("SceneEd", "Reorder transitions of {name}").format(
            name=self.graph.current), None, swap)
        self.graph.select_transition(self.graph.current, row + delta)

    # --- modifications ------------------------------------------------------

    def _change(self, label: str, edit: Any, apply: Callable[[dict], Any]) -> None:
        """Point d'annulation ``label`` (un seul pour une suite de modifications
        du même champ ``edit``, voir :meth:`SceneDocument.push_undo`),
        modification, puis rafraîchissement."""
        props = self.props
        if props is None:
            return
        if self._doc is not None:
            group = None if edit is None else ("brain", self._entity.uid, *edit)
            self._doc.push_undo(label, group)
        apply(props)
        self._refresh(keep_form=edit is not None)
        self.changed.emit(self._entity.uid)

    def _end_group(self) -> None:
        if self._doc is not None:
            self._doc.end_undo_group()

    def _set_setting(self, key: str, value: Any) -> None:
        state = self.current_state
        if self._filling or state is None or state.get(key) == value:
            return
        name = self.graph.current

        def apply(p: dict) -> None:
            target = fmt.find(p, name)
            if value is None:
                target.pop(key, None)
            else:
                target[key] = value
        source = {**TEXT_SETTINGS, **NUMBER_SETTINGS}.get(key)
        label = (translate("SceneEd", "Change {setting} of {name}").format(
                     setting=translate("Components", source), name=name) if source
                 else translate("SceneEd", "Change state {name}").format(name=name))
        self._change(label, (name, key), apply)

    def _on_name(self) -> None:
        if not self._filling:
            self.name.setText(self.rename_state(self.name.text()))

    def _on_setting(self, key: str) -> None:
        text = self.settings[key].text().strip()
        if key in NUMBER_SETTINGS:
            value = _number(text) if text else None
            if text and value is None:
                self._show_state()                    # saisie invalide : on revient
                return
        else:
            value = text or None
        self._set_setting(key, value)

    def _on_dragged(self, name: str, x: float, y: float) -> None:
        def apply(p: dict) -> None:
            state = fmt.find(p, name)
            state["x"], state["y"] = x, y
        self._change(translate("SceneEd", "Move state {name}").format(name=name),
                     (name, "position"), apply)

    def _on_transition_clicked(self, source: str, index: int) -> None:
        self._show_state()
        self.transitions.setCurrentRow(index)

    def _fill_targets_menu(self) -> None:
        self.targets_menu.clear()
        source = self.graph.current
        for name in fmt.names(self.props or {}):
            if name != source:
                act = self.targets_menu.addAction(name)
                act.triggered.connect(lambda _=False, n=name: self.add_transition(source, n))

    def _on_target(self) -> None:
        self._set_transition("to", self.target.currentData())

    def _on_condition(self, condition: Any) -> None:
        self._set_transition("when", condition)

    def _set_transition(self, key: str, value: Any) -> None:
        state, row, name = self.current_state, self.transitions.currentRow(), self.graph.current
        items = fmt.transitions(state) if state is not None else []
        if self._filling or not 0 <= row < len(items) or items[row].get(key) == value:
            return

        def apply(p: dict) -> None:
            transition = fmt.transitions(fmt.find(p, name))[row]
            if value is None:
                transition.pop(key, None)
            else:
                transition[key] = value
        self._change(translate("SceneEd", "Change transition of {name}").format(name=name),
                     (name, "transition", row, key), apply)
        self.transitions.setCurrentRow(row)

    # --- affichage ----------------------------------------------------------

    def set_live_states(self, states: dict[str, str]) -> None:
        """États des IA dans le jeu lancé (uid → état ; vide : il ne tourne
        pas) : celui de l'entité affichée est surligné dans le graphe."""
        self.live_states = dict(states)
        self._update_live()

    def _update_live(self) -> None:
        live = self.live_states.get(self._entity.uid, "") if self._entity is not None else ""
        if live != self.graph.live:
            self.graph.live = live
            self.graph.update()

    def _refresh(self, keep_form: bool = False) -> None:
        props = self.props
        if self._content is None:
            return
        self._update_live()
        self._pages.setCurrentIndex(0 if props is None else 1)
        self.graph.set_brain(props)
        if props is None:
            return
        problems = fmt.validate(props)
        lost = fmt.unreachable(props)
        if lost:
            problems.insert(0, translate("SceneEd", "Never reached: {states}").format(
                states=", ".join(lost)))
        self.problems.setText(" · ".join(problems))
        self.problems.setToolTip("\n".join(problems))
        if keep_form:
            row = self.transitions.currentRow()
            self._fill_transitions()
            self.transitions.setCurrentRow(row)
        else:
            self._show_state()

    def _show_state(self) -> None:
        state = self.current_state
        props = self.props or {}
        self.form.setEnabled(state is not None)
        self.btn_remove.setEnabled(state is not None)
        self.btn_start.setEnabled(state is not None and fmt.start(props) != self.graph.current)
        self._filling = True
        state = state or {}
        self.name.setText(str(state.get("name", "")))
        self.behaviour.setCurrentIndex(max(0, self.behaviour.findData(
            state.get("behaviour", "idle"))))
        self.calm.setCurrentIndex(max(0, self.calm.findData(state.get("calm") or "")))
        self.look.setChecked(bool(state.get("look", False)))
        catalog = self.catalog_provider() if self.catalog_provider is not None else None
        for key, kind in TEXT_SETTINGS_SOURCES.items():
            offer(self.settings[key], catalog, kind)
        for editor in (self.enter, self.exit, self.condition):
            editor.set_catalog(catalog)
        for key, edit in self.settings.items():
            value = state.get(key)
            edit.setText("" if value in (None, "") else str(value))
            default = props.get(key)
            edit.setPlaceholderText("" if default in (None, "") else str(default))
        self.enter.set_actions(state.get("enter") or [])
        self.exit.set_actions(state.get("exit") or [])
        self._filling = False
        self._fill_transitions()
        selected = self.graph.current_transition
        self.transitions.setCurrentRow(selected[1] if selected else
                                       (0 if self.transitions.count() else -1))
        self._show_transition(self.transitions.currentRow())

    def _fill_transitions(self) -> None:
        state = self.current_state
        self.transitions.blockSignals(True)
        self.transitions.clear()
        for t in fmt.transitions(state) if state is not None else []:
            self.transitions.addItem(f"→ {t.get('to', '?')} : {describe_condition(t.get('when'))}")
        self.transitions.blockSignals(False)
        self.graph.update()

    def _show_transition(self, row: int) -> None:
        state = self.current_state
        items = fmt.transitions(state) if state is not None else []
        on = 0 <= row < len(items)
        self.transition_form.setVisible(on)
        self.btn_remove_transition.setEnabled(on)
        self.btn_up.setEnabled(on and row > 0)
        self.btn_down.setEnabled(on and row < len(items) - 1)
        if not on:
            return
        self._filling = True
        self.target.clear()
        for name in fmt.names(self.props or {}):
            self.target.addItem(name, name)
        self.target.setCurrentIndex(self.target.findData(items[row].get("to")))
        self.condition.set_condition(items[row].get("when"))
        self._filling = False
        self.graph.current_transition = (self.graph.current, row)
        self.graph.update()
