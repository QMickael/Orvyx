"""
orvyx/editor/ui/tabs/scene_editor/brain_panel.py

Panneau « États de l'IA » de ScenEd : la machine à états du composant
``Brain`` de l'entité choisie (format : :mod:`orvyx.runtime.brain`).

  ┌──────────────────────────────────────┬───────────────────────────────┐
  │ ＋État  －  ▶ Départ                  │ Nom, Comportement             │
  │  ┌────────┐        ┌────────┐        │ Réglages (vide : composant)   │
  │  │▶ Poste │ → Ronde│ Ronde  │        │ À l'entrée / À la sortie      │
  │  │  entrée ▷──┐    └────────┘        │ Transitions → Halte : …       │
  │  └────────┘   ▼ [Action] → [Action]  │   Vers [ ▾]  Condition [ ▾]   │
  └──────────────────────────────────────┴───────────────────────────────┘

Graphe : la vue générique de LogicEd (:class:`BrainGraph`, format
:mod:`orvyx.core.brain_graph`) : un nœud par état, ses actions d'entrée et
de sortie en nœuds sous lui, ses transitions en liens. Un clic choisit un
état, une action ou une transition ; glisser un état le déplace ; tirer le
« + » d'un état vers un autre crée une transition, tirer une transition la
redirige. L'état de départ est marqué ▶, ceux qu'on ne peut pas atteindre
ont un bord jaune, celui où est l'entité dans le jeu lancé un halo vert.
Toute modification passe par l'annulation de la scène.

Couleurs : rôles du ThemeManager ; textes : contexte « SceneEd » (les
conditions et les actions : « LangEd », éditeurs partagés avec les dialogues).
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QPainter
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
from orvyx.editor.ui.common.node_graph import EXEC, GraphView, LinkView, NodeView, PortView
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import (
    ActionListEditor, ConditionEditor, describe_action, describe_condition,
)
from orvyx.core import brain_graph
from orvyx.runtime import brain as fmt

# Écart entre les états ajoutés (pixels du fichier).
NODE_W, NODE_H = 132.0, 42.0
# Les positions des états sont agrandies dans la vue (ses nœuds sont grands).
VIEW_SCALE = 2.0
# Rayon de la poignée qui crée une transition, rayon de clic d'une flèche.
HANDLE_R, ARROW_HIT = 6.0, 6.0

# Libellés des comportements : ceux du composant (contexte « Components »).
BEHAVIOUR_LABELS = {
    "idle": QT_TRANSLATE_NOOP("Components", "Stand still"),
    "wander": QT_TRANSLATE_NOOP("Components", "Wander"),
    "patrol": QT_TRANSLATE_NOOP("Components", "Patrol a path"),
    "pace": QT_TRANSLATE_NOOP("Components", "Walk back and forth"),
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

class BrainGraph(GraphView):
    """Les états d'un ``Brain`` en nœuds : le graphe générique de LogicEd
    (:class:`~orvyx.editor.ui.common.node_graph.GraphView`), vue de
    :mod:`orvyx.core.brain_graph`.

    Un état a une entrée et des sorties : « À l'entrée » et « À la sortie »
    (ses actions, en nœuds sous lui), une par transition (reliée à l'état
    visé) et « + » : la tirer vers un autre état crée une transition ; tirer
    une transition vers un autre état la redirige.

    Signals:
        state_selected(str): état choisi (``""`` : aucun).
        transition_selected(str, int): transition choisie (état, numéro).
        action_selected(str, str, int): action choisie (état, ``"enter"`` ou
            ``"exit"``, rang).
        state_dragged(str, float, float): état glissé à (x, y) ; ``drag_finished()`` à la fin.
        link_requested(str, str): nouvelle transition de l'un vers l'autre.
        retarget_requested(str, int, str): la transition (état, numéro) mène ailleurs.
    """

    state_selected = Signal(str)
    transition_selected = Signal(str, int)
    action_selected = Signal(str, str, int)
    state_dragged = Signal(str, float, float)
    drag_finished = Signal()
    link_requested = Signal(str, str)
    retarget_requested = Signal(str, int, str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(240, 140)
        self.props: dict = {}
        self.current: str = ""
        self.current_transition: tuple[str, int] | None = None
        self.unreachable: set[str] = set()
        #: État où est l'entité dans le jeu lancé (``""`` : le jeu ne tourne pas).
        self.live: str = ""
        self.empty_text = ""
        self._quiet = False
        self.selection_changed.connect(self._on_selected)
        self.moved.connect(self._on_moved)
        self.connect_requested.connect(self._on_connect)

    # --- données ----------------------------------------------------------

    def set_brain(self, props: dict | None) -> None:
        """Affiche les états de ``props`` (propriétés du composant)."""
        fresh = (props if props is not None else {}) is not self.props
        self.props = props if props is not None else {}
        self.unreachable = set(fmt.unreachable(self.props))
        if not fmt.find(self.props, self.current):
            self.current, self.current_transition = "", None
        self._rebuild()
        if fresh:
            self.zoom_to_fit()

    def _rebuild(self) -> None:
        graph = brain_graph.to_graph(self.props, VIEW_SCALE)
        nodes = []
        for node in graph["nodes"]:
            if node["type"] == "state":
                nodes.append(self._state_view(node))
            else:
                action = node["params"]["action"]
                nodes.append(NodeView(
                    id=node["id"], title=translate("SceneEd", "Action"),
                    lines=[describe_action(action) if isinstance(action, dict) else str(action)],
                    inputs=[PortView("in", "", EXEC)], outputs=[PortView("next", "", EXEC)],
                    x=node["x"], y=node["y"], category="action", movable=False))
        links = [LinkView(str(link["from"]), str(link["out"]), str(link["to"]), "in")
                 for link in graph["links"]]
        self._quiet = True
        self.set_content(nodes, links)
        self._quiet = False
        self._select_current()

    def _state_view(self, node: dict) -> NodeView:
        state = node["params"]["state"]
        name = str(state.get("name", ""))
        behaviour = translate("Components", BEHAVIOUR_LABELS.get(
            str(state.get("behaviour", "idle")), "?"))
        lines = [behaviour]
        outputs = [PortView("enter", translate("SceneEd", "On enter"), EXEC),
                   PortView("exit", translate("SceneEd", "On exit"), EXEC)]
        for i, transition in enumerate(fmt.transitions(state)):
            target = str(transition.get("to", "?"))
            outputs.append(PortView(brain_graph.transition_port(i), f"→ {target}", EXEC))
            lines.append(f"→ {target} : {describe_condition(transition.get('when'))}")
        outputs.append(PortView(brain_graph.NEW_PORT, "+", EXEC))
        if name == self.live:
            lines.insert(0, "● " + translate("SceneEd", "in game"))
        start = node["params"]["start"]
        return NodeView(
            id=node["id"], title=("▶ " if start else "") + (name or "?"), lines=lines,
            inputs=[PortView("in", "", EXEC)], outputs=outputs,
            x=float(node["x"]), y=float(node["y"]), category="event" if start else "flow",
            warnings=[translate("SceneEd", "Never reached: {states}").format(states=name)]
            if name in self.unreachable else [], live=name == self.live)

    def node_rect(self, name: str) -> QRectF | None:
        """Rectangle de l'état ``name`` (coordonnées de la vue : celles du
        fichier × :data:`VIEW_SCALE`)."""
        item = self.nodes.get(brain_graph.state_id(name))
        return item.sceneBoundingRect().adjusted(9, 9, -9, -9) if item is not None else None

    def arrows(self) -> list[tuple[str, int, QPointF, QPointF]]:
        """Transitions dessinées : (état source, numéro, départ, arrivée)."""
        out = []
        for (source, port, _target, _in), item in self.links.items():
            index = brain_graph.transition_index(port)
            parsed = brain_graph.parse_id(source)
            if index is not None and parsed is not None:
                path = item.path()
                out.append((parsed[1], index, path.pointAtPercent(0), path.pointAtPercent(1)))
        return out

    def refresh(self) -> None:
        """Redessine (``live``, choix courant)."""
        self._rebuild()

    # --- choix ------------------------------------------------------------

    def select(self, name: str) -> None:
        """Choisit l'état ``name`` (``""`` : aucun) et le signale."""
        self.current, self.current_transition = name, None
        self._select_current()
        self.state_selected.emit(name)

    def select_transition(self, source: str, index: int) -> None:
        """Choisit une transition (et son état) et la signale."""
        self.current, self.current_transition = source, (source, index)
        self._select_current()
        self.transition_selected.emit(source, index)

    def _select_current(self) -> None:
        self._quiet = True
        if self.current_transition is not None:
            source, index = self.current_transition
            port = brain_graph.transition_port(index)
            keys = [k for k in self.links if k[0] == brain_graph.state_id(source) and k[1] == port]
            GraphView.select(self, (), keys)
        elif self.current:
            GraphView.select(self, [brain_graph.state_id(self.current)])
        else:
            GraphView.select(self)
        self._quiet = False

    def _on_selected(self) -> None:
        if self._quiet:
            return
        nodes, links = self.selected_nodes(), self.selected_links()
        if len(nodes) == 1:
            parsed = brain_graph.parse_id(nodes[0])
            if parsed is not None and parsed[0] == "state":
                self.current, self.current_transition = parsed[1], None
                self.state_selected.emit(parsed[1])
            elif parsed is not None:
                self.current, self.current_transition = parsed[1], None
                self.state_selected.emit(parsed[1])
                self.action_selected.emit(parsed[1], parsed[2], parsed[3])
            return
        if not nodes and len(links) == 1:
            parsed, index = brain_graph.parse_id(links[0][0]), \
                brain_graph.transition_index(links[0][1])
            if parsed is not None and index is not None:
                self.current, self.current_transition = parsed[1], (parsed[1], index)
                self.transition_selected.emit(parsed[1], index)
                return
        if not nodes and not links:
            self.current, self.current_transition = "", None
            self.state_selected.emit("")

    # --- souris -----------------------------------------------------------

    def _on_moved(self, positions: dict) -> None:
        for key, (x, y) in positions.items():
            parsed = brain_graph.parse_id(key)
            if parsed is not None and parsed[0] == "state":
                self.state_dragged.emit(parsed[1], round(max(0.0, x / VIEW_SCALE)),
                                        round(max(0.0, y / VIEW_SCALE)))
        self.drag_finished.emit()

    def _on_connect(self, source: str, out: str, target: str, _port: str) -> None:
        a, b = brain_graph.parse_id(source), brain_graph.parse_id(target)
        if a is None or b is None or a[0] != "state" or b[0] != "state" or a[1] == b[1]:
            return
        if out == brain_graph.NEW_PORT:
            self.link_requested.emit(a[1], b[1])
        elif brain_graph.transition_index(out) is not None:
            self.retarget_requested.emit(a[1], brain_graph.transition_index(out), b[1])

    def drawForeground(self, painter: QPainter, rect: QRectF) -> None:  # noqa: N802 (API Qt)
        """Qt : sans états, un texte d'aide au milieu."""
        if self.nodes or not self.empty_text:
            return
        painter.save()
        painter.resetTransform()
        painter.setPen(ThemeManager.instance().get_color("text.dim"))
        painter.drawText(QRectF(self.viewport().rect()).adjusted(16, 16, -16, -16),
                         Qt.AlignmentFlag.AlignCenter | Qt.TextFlag.TextWordWrap, self.empty_text)
        painter.restore()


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
        self.graph = BrainGraph()
        self.graph.state_selected.connect(lambda _n: self._show_state())
        self.graph.transition_selected.connect(self._on_transition_clicked)
        self.graph.action_selected.connect(self._on_action_clicked)
        self.graph.state_dragged.connect(self._on_dragged)
        self.graph.drag_finished.connect(self._end_group)
        self.graph.link_requested.connect(self.add_transition)
        self.graph.retarget_requested.connect(self.retarget_transition)
        split.addWidget(self.graph)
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
        for key in ("", *fmt.CALM_BEHAVIOURS):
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
        self.transitions.itemClicked.connect(          # la transition choisie, aussi dans le graphe
            lambda _i: self.graph.select_transition(self.graph.current, self.transitions.currentRow()))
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
        self.graph.refresh()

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
                       "drag from the + of a state to another to add a transition.")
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

    def retarget_transition(self, source: str, index: int, target: str) -> None:
        """La transition ``index`` de ``source`` mène désormais à ``target``."""
        state = fmt.find(self.props or {}, source)
        items = fmt.transitions(state) if state is not None else []
        if not 0 <= index < len(items) or items[index].get("to") == target:
            return

        def apply(p: dict) -> None:
            fmt.transitions(fmt.find(p, source))[index]["to"] = target
        self._change(translate("SceneEd", "Change transition of {name}").format(name=source),
                     None, apply)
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

    def _on_action_clicked(self, _state: str, which: str, index: int) -> None:
        """Une action choisie dans le graphe : la même, dans la liste du formulaire."""
        editor = self.enter if which == "enter" else self.exit
        editor.list.setCurrentRow(index)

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
            self.graph.refresh()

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
