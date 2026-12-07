"""
node_views.py — LogicEd : ce que le widget de graphe affiche d'un graphe Orvyx.

Traduit les nœuds du format (:mod:`orvyx.core.graph`) en descriptions
génériques (:class:`~orvyx.editor.ui.common.node_graph.NodeView`…) : titres
et résumés traduits, ports, problèmes ; et décrit la palette des nœuds.
"""
from __future__ import annotations

from dataclasses import dataclass

from orvyx.core import graph as fmt
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.node_graph import CommentView, LinkView, NodeView, PortView
from orvyx.editor.ui.tabs.language_editor.dialogue_editor import (
    ACTION_LABELS, describe_action, describe_condition,
)
from orvyx.runtime import actions as actions_format

#: Catégories de la palette : identifiant → titre (texte source).
CATEGORY_LABELS = {
    "event": QT_TRANSLATE_NOOP("LogicEd", "Events"),
    "flow": QT_TRANSLATE_NOOP("LogicEd", "Flow"),
    "action": QT_TRANSLATE_NOOP("LogicEd", "Actions"),
    "value": QT_TRANSLATE_NOOP("LogicEd", "Conditions (values)"),
}

#: Sortes d'événement (voir :func:`orvyx.core.graph.split_event`) → libellé source.
EVENT_LABELS = {
    "": QT_TRANSLATE_NOOP("LogicEd", "Named event"),
    "pressed": QT_TRANSLATE_NOOP("LogicEd", "Input pressed"),
    "held": QT_TRANSLATE_NOOP("LogicEd", "Input held"),
    "released": QT_TRANSLATE_NOOP("LogicEd", "Input released"),
    "enter": QT_TRANSLATE_NOOP("LogicEd", "Player enters a zone"),
    "exit": QT_TRANSLATE_NOOP("LogicEd", "Player leaves a zone"),
}

#: Explication de chaque sorte d'événement (infobulle de la palette).
EVENT_HELP = {
    "": QT_TRANSLATE_NOOP("LogicEd", "Starting point: what follows runs when the event happens"),
    "pressed": QT_TRANSLATE_NOOP(
        "LogicEd", "Runs when an input action (dash, attack…) is pressed, in a graph of an "
                   "entity (Logic component)"),
    "held": QT_TRANSLATE_NOOP("LogicEd", "Runs at every frame while an input action is held"),
    "released": QT_TRANSLATE_NOOP("LogicEd", "Runs when an input action is released"),
    "enter": QT_TRANSLATE_NOOP(
        "LogicEd", "Runs when the player enters the zone carrying the graph (graphe property), "
                   "or the named zone"),
    "exit": QT_TRANSLATE_NOOP(
        "LogicEd", "Runs when the player leaves the zone carrying the graph, or the named zone"),
}

#: Explication de chaque sorte de nœud (infobulle de la palette).
TYPE_HELP = {
    "event": QT_TRANSLATE_NOOP("LogicEd", "Starting point: what follows runs when the event happens"),
    "branch": QT_TRANSLATE_NOOP("LogicEd", "Goes on through “true” or “false” depending on a condition"),
    "sequence": QT_TRANSLATE_NOOP("LogicEd", "Runs its outputs one after the other"),
    "wait": QT_TRANSLATE_NOOP("LogicEd", "Waits a few seconds before going on"),
    "condition": QT_TRANSLATE_NOOP("LogicEd", "A condition, to link to the “if” of a Condition node"),
    "not": QT_TRANSLATE_NOOP("LogicEd", "True when the linked condition is false"),
    "all": QT_TRANSLATE_NOOP("LogicEd", "True when all linked conditions are true"),
    "any": QT_TRANSLATE_NOOP("LogicEd", "True when at least one linked condition is true"),
}


@dataclass(frozen=True)
class PaletteEntry:
    """Un nœud proposé par la palette.

    Attributes:
        key: identifiant (``"branch"``, ``"action:goto"``).
        category: catégorie (voir :data:`CATEGORY_LABELS`).
        type: sorte de nœud du format.
        params: réglages du nouveau nœud (``None`` : ceux du type).
    """

    key: str
    category: str
    type: str
    params: dict | None = None

    def label(self) -> str:
        """Nom affiché, traduit."""
        if self.type == "event":
            kind = fmt.split_event((self.params or {}).get("event", fmt.DEFAULT_EVENT))[0]
            return translate("LogicEd", EVENT_LABELS[kind])
        if self.type == "action":
            name = self.params["action"]
            return f"{translate('LangEd', ACTION_LABELS.get(name, name))} ({name})"
        return translate("LogicEd", fmt.NODE_TYPES[self.type].label)

    def help(self) -> str:
        """Explication, traduite."""
        if self.type == "action":
            spec = actions_format.ACTIONS[self.params["action"]]
            names = [*spec.required, *(f"{k}?" for k in spec.optional)]
            return translate("LogicEd", "Settings: {names}").format(names=", ".join(names)) \
                if names else translate("LogicEd", "No setting")
        if self.type == "event":
            kind = fmt.split_event((self.params or {}).get("event", fmt.DEFAULT_EVENT))[0]
            return translate("LogicEd", EVENT_HELP[kind])
        return translate("LogicEd", TYPE_HELP.get(self.type, ""))


def palette_entries() -> list[PaletteEntry]:
    """Tous les nœuds de la palette, par catégorie."""
    entries = [PaletteEntry(t.name, t.category, t.name) for t in fmt.NODE_TYPES.values()
               if t.category != "action"]
    entries += [PaletteEntry(f"event:{kind}", "event", "event", {"event": fmt.join_event(kind)})
                for kind in (*fmt.INPUT_EVENTS, *fmt.ZONE_EVENTS)]
    entries += [PaletteEntry(f"action:{name}", "action", "action", {"action": name})
                for name in actions_format.ACTIONS]
    order = {c: i for i, c in enumerate(fmt.CATEGORIES)}
    return sorted(entries, key=lambda e: order[e.category])


def node_title(node: dict) -> str:
    """Titre d'un nœud (le nom de son action pour un nœud action)."""
    kind = fmt.NODE_TYPES.get(node.get("type"))
    if kind is None:
        return str(node.get("type") or "?")
    if kind.name == "action":
        name = str(node.get("params", {}).get("action", "?"))
        return translate("LangEd", ACTION_LABELS.get(name, name))
    return translate("LogicEd", kind.label)


def node_lines(graph: dict, node: dict) -> list[str]:
    """Résumé des réglages d'un nœud (une ou deux lignes)."""
    kind, params = node.get("type"), node.get("params", {})
    if kind == "event":
        return [describe_event(fmt.event_name(node))]
    if kind == "action":
        return [describe_action(params)]
    if kind == "branch" and fmt.links_to(graph, str(node.get("id")), "if"):
        return [translate("LogicEd", "(linked condition)")]
    if kind in ("branch", "condition"):
        condition = params.get("if")
        return [describe_condition(condition) if condition is not None else "…"]
    if kind == "wait":
        return [translate("LogicEd", "{n} s").format(n=params.get("seconds", "?"))]
    return []


def describe_event(name: str) -> str:
    """Un événement en clair : « Input pressed: dash », « Player enters this zone »."""
    kind, arg = fmt.split_event(name)
    if not kind:
        return arg or "…"
    if kind in fmt.ZONE_EVENTS and not arg:
        return translate("LogicEd", "Player enters this zone") if kind == "enter" \
            else translate("LogicEd", "Player leaves this zone")
    return translate("LogicEd", "{event}: {value}").format(
        event=translate("LogicEd", EVENT_LABELS[kind]), value=arg or "…")


def node_views(graph: dict) -> tuple[list[NodeView], list[LinkView], list[CommentView]]:
    """Ce que le widget affiche d'un graphe."""
    problems: dict[str, list[fmt.GraphProblem]] = {}
    for problem in fmt.validate(graph):
        if problem.node is not None:
            problems.setdefault(problem.node, []).append(problem)
    nodes = []
    for node in graph.get("nodes", []):
        node_id = str(node.get("id"))
        inputs, outputs = fmt.node_ports(node)
        kind = fmt.NODE_TYPES.get(node.get("type"))
        mine = problems.get(node_id, [])
        nodes.append(NodeView(
            id=node_id, title=node_title(node), lines=node_lines(graph, node),
            inputs=[PortView(p.name, translate("LogicEd", p.label) if p.label else "", p.kind)
                    for p in inputs],
            outputs=[PortView(p.name, translate("LogicEd", p.label) if p.label else "", p.kind)
                     for p in outputs],
            x=_num(node.get("x")), y=_num(node.get("y")),
            category=kind.category if kind else "action",
            problems=[p.message for p in mine if p.is_error],
            warnings=[p.message for p in mine if not p.is_error]))
    by_id = fmt.nodes_by_id(graph)
    links = []
    for link in graph.get("links", []):
        source = by_id.get(str(link.get("from")))
        port = fmt.find_port(source, str(link.get("out")), output=True) if source else None
        links.append(LinkView(str(link.get("from")), str(link.get("out")), str(link.get("to")),
                              str(link.get("in")), port.kind if port else fmt.EXEC))
    comments = [CommentView(str(c.get("id")), _num(c.get("x")), _num(c.get("y")),
                            _num(c.get("w"), 200), _num(c.get("h"), 120), str(c.get("text", "")))
                for c in graph.get("comments", [])]
    return nodes, links, comments


def _num(value, default: float = 0.0) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) \
        else default
