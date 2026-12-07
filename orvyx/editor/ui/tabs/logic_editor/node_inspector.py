"""
node_inspector.py — LogicEd : les réglages du nœud choisi.

Selon le nœud : événement (nommé, action d'entrée, zone), action (choix et réglages, mêmes champs
que LangEd), condition (toutes celles du moteur), durée, nombre de sorties,
texte d'un cadre. Sans sélection : les événements du graphe, ses problèmes
(double-clic : aller au nœud) et sa traduction en actions.
"""
from __future__ import annotations

import json
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFormLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPlainTextEdit, QSpinBox, QStackedWidget, QVBoxLayout, QWidget,
)

from orvyx.core import graph as fmt
from orvyx.editor.i18n import translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import (
    ACTION_LABELS, ActionParamsForm, ConditionEditor,
)
from orvyx.editor.ui.tabs.logic_editor.node_views import EVENT_HELP, EVENT_LABELS, node_title
from orvyx.runtime import actions as actions_format

#: Pages de l'inspecteur.
PAGES = ("graph", "event", "action", "condition", "wait", "sequence", "comment", "none")


class NodeInspector(QWidget):
    """Réglages du nœud ou du cadre choisi.

    Signals:
        params_changed(str, dict): nouveaux réglages d'un nœud.
        comment_changed(str, str): nouveau texte d'un cadre.
        problem_activated(str): double-clic sur un problème (identifiant du nœud).
    """

    params_changed = Signal(str, dict)
    comment_changed = Signal(str, str)
    problem_activated = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._node: dict | None = None
        self._comment: dict | None = None
        self._filling = False
        lay = QVBoxLayout(self)
        lay.setContentsMargins(Spacing.SM, Spacing.SM, Spacing.SM, Spacing.SM)
        lay.setSpacing(Spacing.SM)
        self.title = QLabel()
        self.title.setFont(ThemeManager.instance().get_font("ui.bold"))
        lay.addWidget(self.title)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)
        lay.addStretch(1)
        self._pages: dict[str, QWidget] = {}

        # Graphe (rien de choisi)
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        self.problems_label = QLabel()
        self.problems = QListWidget()
        self.problems.setMaximumHeight(140)
        self.problems.itemActivated.connect(self._on_problem)
        self.translation_label = QLabel()
        self.translation = QPlainTextEdit()
        self.translation.setReadOnly(True)
        self.translation.setFont(ThemeManager.instance().get_font("code"))
        self.translation.setMinimumHeight(200)
        for w in (self.problems_label, self.problems, self.translation_label, self.translation):
            pl.addWidget(w)
        self._add_page("graph", page)

        # Événement : sa sorte (nommé, entrée, zone) et son argument
        page, form = self._form_page("event")
        self.event_kind = QComboBox()
        for kind in EVENT_LABELS:
            self.event_kind.addItem(kind or "-", kind)
        self.event_kind.currentIndexChanged.connect(self._on_event_kind)
        self._event_kind_label = QLabel()
        form.addRow(self._event_kind_label, self.event_kind)
        self.event = ChoiceBox()
        self.event.editingFinished.connect(self._on_event)
        self._event_label = QLabel()
        form.addRow(self._event_label, self.event)
        self.event_note = QLabel()
        self.event_note.setWordWrap(True)
        form.addRow(self.event_note)
        self._catalog = None

        # Action
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        self.action_name = QComboBox()
        for name in actions_format.ACTIONS:
            self.action_name.addItem(name, name)
        self.action_name.currentIndexChanged.connect(self._on_action_name)
        self.action_params = ActionParamsForm()
        self.action_params.changed.connect(self._on_action_params)
        pl.addWidget(self.action_name)
        pl.addWidget(self.action_params)
        self._add_page("action", page)

        # Condition (embranchement ou nœud de valeur)
        page = QWidget()
        pl = QVBoxLayout(page)
        pl.setContentsMargins(0, 0, 0, 0)
        self.condition = ConditionEditor(ai=True)
        self.condition.changed.connect(self._on_condition)
        self.condition_note = QLabel()
        self.condition_note.setWordWrap(True)
        pl.addWidget(self.condition)
        pl.addWidget(self.condition_note)
        self._add_page("condition", page)

        # Attente
        page, form = self._form_page("wait")
        self.seconds = QDoubleSpinBox()
        self.seconds.setRange(0, 3600)
        self.seconds.setDecimals(2)
        self.seconds.setSingleStep(0.25)
        self.seconds.editingFinished.connect(self._on_seconds)
        self._seconds_label = QLabel()
        form.addRow(self._seconds_label, self.seconds)

        # Séquence
        page, form = self._form_page("sequence")
        self.count = QSpinBox()
        self.count.setRange(fmt.SEQUENCE_MIN, fmt.SEQUENCE_MAX)
        self.count.valueChanged.connect(self._on_count)
        self._count_label = QLabel()
        form.addRow(self._count_label, self.count)

        # Cadre de commentaire
        page, form = self._form_page("comment")
        self.comment_text = QLineEdit()
        self.comment_text.editingFinished.connect(self._on_comment)
        self._comment_label = QLabel()
        form.addRow(self._comment_label, self.comment_text)

        self._add_page("none", QWidget())
        self.retranslate()
        self.show_graph({}, [])

    def _add_page(self, name: str, page: QWidget) -> None:
        self._pages[name] = page
        self.stack.addWidget(page)

    def _form_page(self, name: str) -> tuple[QWidget, QFormLayout]:
        page = QWidget()
        form = QFormLayout(page)
        form.setContentsMargins(0, 0, 0, 0)
        self._add_page(name, page)
        return page, form

    @property
    def page(self) -> str:
        """Page affichée (voir :data:`PAGES`)."""
        return next(n for n, w in self._pages.items() if w is self.stack.currentWidget())

    def retranslate(self) -> None:
        """Libellés dans la langue de l'éditeur."""
        self.problems_label.setText(translate("LogicEd", "Problems"))
        self.translation_label.setText(translate("LogicEd", "Actions of each event"))
        self._event_kind_label.setText(translate("LogicEd", "Event"))
        for i in range(self.event_kind.count()):
            self.event_kind.setItemText(
                i, translate("LogicEd", EVENT_LABELS[self.event_kind.itemData(i)]))
        self._event_texts()
        self._seconds_label.setText(translate("LogicEd", "Seconds"))
        self._count_label.setText(translate("LogicEd", "Outputs"))
        self._comment_label.setText(translate("LogicEd", "Text"))
        for i in range(self.action_name.count()):
            name = self.action_name.itemData(i)
            self.action_name.setItemText(
                i, f"{name} — {translate('LangEd', ACTION_LABELS.get(name, name))}")
        self.condition.retranslate()
        self.condition_note.setText(translate(
            "LogicEd", "A condition linked to the “if” input replaces this one."))

    def _event_texts(self) -> None:
        """Libellé, choix et explication du champ de l'événement, selon sa sorte."""
        kind = self.event_kind.currentData() or ""
        if kind in fmt.INPUT_EVENTS:
            label, choices = translate("LogicEd", "Input action"), "input"
        elif kind in fmt.ZONE_EVENTS:
            label, choices = translate("LogicEd", "Zone"), "object"
        else:
            label, choices = translate("LogicEd", "Name"), None
        self._event_label.setText(label)
        if choices is None:
            self.event.set_choices([fmt.DEFAULT_EVENT])
        else:
            offer(self.event, self._catalog, choices, check=choices == "input")
        self.event_note.setText(translate("LogicEd", EVENT_HELP[kind]) if kind else translate(
            "LogicEd", "“start”: when the scene is loaded (graph of an entity), or run by a "
                       "“graph” action"))
        self.event.setPlaceholderText(
            translate("LogicEd", "(empty: the zone carrying the graph)")
            if kind in fmt.ZONE_EVENTS else "")

    def set_catalog(self, catalog) -> None:
        """Noms du projet pour les listes de choix."""
        self._catalog = catalog
        self._event_texts()
        self.action_params.set_catalog(catalog)
        self.condition.set_catalog(catalog)

    # ── Affichage ─────────────────────────────────────────────────────────

    def show_graph(self, translation: dict[str, list], problems: list[fmt.GraphProblem]) -> None:
        """Rien de choisi : problèmes et traduction du graphe."""
        self._node = self._comment = None
        self.title.setText(translate("LogicEd", "Graph"))
        self.problems.clear()
        for problem in problems:
            where = f"{problem.node} : " if problem.node else ""
            item = QListWidgetItem(f"{where}{problem.message}")
            item.setData(Qt.ItemDataRole.UserRole, problem.node)
            role = "danger" if problem.is_error else "warning"
            item.setForeground(ThemeManager.instance().get_color(role))
            self.problems.addItem(item)
        if not problems:
            self.problems.addItem(translate("LogicEd", "No problem"))
        self.translation.setPlainText(json.dumps(translation, ensure_ascii=False, indent=2))
        self.stack.setCurrentWidget(self._pages["graph"])

    def show_node(self, node: dict, *, linked_condition: bool = False) -> None:
        """Réglages du nœud ``node``."""
        self._node, self._comment = node, None
        self._filling = True
        kind, params = node.get("type"), node.get("params", {})
        self.title.setText(f"{node_title(node)}  ·  {node.get('id')}")
        page = "none"
        if kind == "event":
            event, arg = fmt.split_event(fmt.event_name(node))
            self.event_kind.setCurrentIndex(max(0, self.event_kind.findData(event)))
            self._event_texts()
            self.event.setText(arg)
            page = "event"
        elif kind == "action":
            name = params.get("action")
            index = self.action_name.findData(name)
            self.action_name.setCurrentIndex(index)
            self.action_params.set_action(params)
            page = "action"
        elif kind in ("branch", "condition"):
            self.condition.set_condition(params.get("if"))
            self.condition.setEnabled(not linked_condition)
            self.condition_note.setVisible(kind == "branch")
            page = "condition"
        elif kind == "wait":
            seconds = params.get("seconds", 0)
            self.seconds.setValue(float(seconds) if isinstance(seconds, (int, float)) else 0.0)
            page = "wait"
        elif kind == "sequence":
            self.count.setValue(fmt.sequence_count(node))
            page = "sequence"
        self._filling = False
        self.stack.setCurrentWidget(self._pages[page])

    def show_comment(self, comment: dict) -> None:
        """Texte du cadre ``comment``."""
        self._node, self._comment = None, comment
        self.title.setText(translate("LogicEd", "Comment"))
        self._filling = True
        self.comment_text.setText(str(comment.get("text", "")))
        self._filling = False
        self.stack.setCurrentWidget(self._pages["comment"])

    # ── Modifications ─────────────────────────────────────────────────────

    def _emit(self, params: dict) -> None:
        if self._node is not None and not self._filling:
            self.params_changed.emit(str(self._node.get("id")), params)

    def _params(self) -> dict[str, Any]:
        return dict(self._node.get("params", {})) if self._node else {}

    def _event_name(self) -> str:
        kind = self.event_kind.currentData() or ""
        return fmt.join_event(kind, self.event.text()) or fmt.DEFAULT_EVENT

    def _on_event(self) -> None:
        self._emit({**self._params(), "event": self._event_name()})

    def _on_event_kind(self, _index: int) -> None:
        self._event_texts()
        if self._filling or self._node is None:
            return
        def family(kind: str) -> int:
            return 1 if kind in fmt.INPUT_EVENTS else 2 if kind in fmt.ZONE_EVENTS else 0

        kind = self.event_kind.currentData() or ""
        old = fmt.split_event(fmt.event_name(self._node))[0]
        if family(kind) != family(old):          # « dash » ne nomme pas une zone : on repart de rien
            self.event.setText("" if kind else fmt.DEFAULT_EVENT)
        self._on_event()

    def _on_action_name(self, _index: int) -> None:
        if self._filling or self._node is None:
            return
        name = self.action_name.currentData()
        old = self._params()
        spec = actions_format.ACTIONS[name]
        keep = {k: v for k, v in old.items() if k in (*spec.required, *spec.optional)}
        self._emit({"action": name, **keep})

    def _on_action_params(self, action: dict) -> None:
        self._emit(action)

    def _on_condition(self, condition: Any) -> None:
        self._emit({**self._params(), "if": condition if condition is not None else True})

    def _on_seconds(self) -> None:
        self._emit({**self._params(), "seconds": round(self.seconds.value(), 2)})

    def _on_count(self, value: int) -> None:
        self._emit({**self._params(), "count": value})

    def _on_comment(self) -> None:
        if self._comment is not None and not self._filling:
            self.comment_changed.emit(str(self._comment.get("id")), self.comment_text.text())

    def _on_problem(self, item: QListWidgetItem) -> None:
        node = item.data(Qt.ItemDataRole.UserRole)
        if node:
            self.problem_activated.emit(node)
