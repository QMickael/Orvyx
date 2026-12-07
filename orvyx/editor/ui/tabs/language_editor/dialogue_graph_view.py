"""
dialogue_graph_view.py — LangEd : un dialogue vu en graphe de nœuds.

La vue générique de LogicEd (:class:`~orvyx.editor.ui.common.node_graph.GraphView`)
montre les étapes du dialogue (format : :mod:`orvyx.core.dialogue_graph`),
placées toutes seules : répliques, questions et leurs choix,
embranchements « vrai » / « faux », actions. Le fichier de langue ne
change pas de format ; la vue se refait à chaque modification.

Un clic choisit l'étape (ses réglages s'éditent dans le formulaire de
l'éditeur de dialogues) ; tirer une sortie vers l'entrée d'une étape
**déplace** cette étape à cet endroit (après une réplique, au début d'une
branche ou de la suite d'un choix).
"""
from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal

from orvyx.core import dialogue as fmt
from orvyx.core import dialogue_graph as dg
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.node_graph import EXEC, GraphView, LinkView, NodeView, PortView

#: Titre de chaque sorte de nœud (texte source, contexte « LangEd »).
TITLES = {
    "start": QT_TRANSLATE_NOOP("LangEd", "Start"),
    "line": QT_TRANSLATE_NOOP("LangEd", "Line"),
    "choice": QT_TRANSLATE_NOOP("LangEd", "Choices"),
    "option": QT_TRANSLATE_NOOP("LangEd", "Choice"),
    "branch": QT_TRANSLATE_NOOP("LangEd", "Condition"),
    "do": QT_TRANSLATE_NOOP("LangEd", "Actions"),
}
#: Couleur d'en-tête (catégorie du widget) de chaque sorte de nœud.
CATEGORIES = {"start": "event", "line": "action", "choice": "flow", "option": "value",
              "branch": "flow", "do": "action"}
#: Libellés des sorties.
PORT_LABELS = {
    "next": QT_TRANSLATE_NOOP("LangEd", "then"),
    "true": QT_TRANSLATE_NOOP("LangEd", "true"),
    "false": QT_TRANSLATE_NOOP("LangEd", "false"),
    "then": QT_TRANSLATE_NOOP("LangEd", "then"),
}


class DialogueGraphView(GraphView):
    """Les étapes d'un dialogue en nœuds.

    Signals:
        step_selected(object): chemin de l'étape choisie (``None`` : aucune).
        relocate_requested(object, object, int): déplacer l'étape (chemin)
            dans la liste (chemin) à la place donnée.
    """

    step_selected = Signal(object)
    relocate_requested = Signal(object, object, int)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._steps: list = []
        self._quiet = False
        self.selection_changed.connect(self._on_selected)
        self.connect_requested.connect(self._on_connect)

    def set_steps(self, steps: Any, unreachable: dict | None = None,
                  reasons: dict[str, str] | None = None) -> None:
        """Affiche les étapes ``steps`` (textes de la langue par défaut) ;
        ``unreachable`` : chemin → raison (voir :func:`orvyx.core.dialogue.unreachable`),
        ``reasons`` : raison → texte affiché."""
        self._steps = fmt.as_steps(steps)
        graph = dg.to_graph(self._steps)
        unreachable, reasons = unreachable or {}, reasons or {}
        nodes = []
        for node in graph["nodes"]:
            kind = node["type"]
            step = node["params"].get("step")
            path = dg.path_of(node["id"])
            full = fmt.node_at(self._steps, path) if path is not None else None
            outputs = dg.outputs(kind, full)
            ports = []
            for name in outputs:
                if name.startswith("o") and name[1:].isdigit():
                    option = (full.get("choices") or [])[int(name[1:]) - 1]
                    text = option.get("text", "") if isinstance(option, dict) else str(option)
                    ports.append(PortView(name, f"{name[1:]}. {text}", EXEC))
                else:
                    ports.append(PortView(name, translate("LangEd", PORT_LABELS.get(name, name)),
                                          EXEC))
            reason = unreachable.get(path) if path is not None else None
            nodes.append(NodeView(
                id=node["id"], title=translate("LangEd", TITLES.get(kind, kind)),
                lines=_lines(kind, step), inputs=[] if kind == "start" else [
                    PortView("in", "", EXEC)], outputs=ports,
                x=node["x"], y=node["y"], category=CATEGORIES.get(kind, "action"),
                warnings=[reasons.get(reason, reason)] if reason else [], movable=False))
        links = [LinkView(str(link["from"]), str(link["out"]), str(link["to"]), "in")
                 for link in graph["links"]]
        self._quiet = True
        self.set_content(nodes, links)
        self._quiet = False

    def select_path(self, path: tuple | None) -> None:
        """Choisit le nœud de l'étape ``path`` (sans le signaler)."""
        self._quiet = True
        node = dg.node_id(tuple(path)) if path else None
        GraphView.select(self, [node] if node in self.nodes else [])
        if node in self.nodes:
            self.ensureVisible(self.nodes[node], 40, 40)
        self._quiet = False

    def _on_selected(self) -> None:
        if self._quiet:
            return
        nodes = self.selected_nodes()
        path = dg.path_of(nodes[0]) if len(nodes) == 1 else None
        self.step_selected.emit(path)

    def _on_connect(self, source: str, out: str, target: str, _port: str) -> None:
        path = dg.path_of(target)
        where = dg.destination(self._steps, source, out)
        if path is not None and where is not None:
            self.relocate_requested.emit(path, where[0], where[1])


def _lines(kind: str, step: Any) -> list[str]:
    """Résumé d'une étape : son texte, puis ses réglages."""
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import (
        describe_action, describe_condition,
    )
    if kind == "start":
        return []
    if isinstance(step, str):
        return [f"« {step} »"]
    if not isinstance(step, dict):
        return ["?"]
    lines = []
    if step.get("text"):
        lines.append(f"« {step['text']} »")
    if step.get("speaker"):
        lines.append(translate("LangEd", "Speaker: {name}").format(name=step["speaker"]))
    if "if" in step:
        lines.append(translate("LangEd", "if {condition}").format(
            condition=describe_condition(step["if"])))
    for action in fmt.as_steps(step.get("actions")):
        lines.append(describe_action(action))
    if step.get("goto"):
        lines.append(translate("LangEd", "then « {key} »").format(key=step["goto"]))
    if step.get("end"):
        lines.append(translate("LangEd", "end"))
    return lines
