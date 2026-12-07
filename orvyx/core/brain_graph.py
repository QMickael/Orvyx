"""Les états d'un ``Brain`` vus en graphe de nœuds, et retour (pur Python).

Le format du composant ne change pas (:mod:`orvyx.runtime.brain`) : le graphe
en est une **vue**. :func:`to_graph` puis :func:`from_graph` rendent les
mêmes réglages.

- un nœud ``state`` par état (identifiant ``state:<nom>``), placé en
  ``x, y`` comme dans le fichier. Ses sorties : ``enter`` et ``exit`` (les
  actions à l'entrée et à la sortie), ``t1``, ``t2``… (ses transitions, dans
  l'ordre, chacune reliée à l'état visé, avec sa condition) et ``new`` (pour
  en tirer une nouvelle) ;
- un nœud ``action`` par action d'entrée ou de sortie (identifiant
  ``action:<état>:enter:<rang>``), en chaîne sous son état (sortie ``next``).
"""

from __future__ import annotations

import copy
from typing import Any

from orvyx.runtime import brain as fmt

#: Sorties d'un état avant ses transitions, et celle qui en crée une.
STATE_PORTS = ("enter", "exit")
NEW_PORT = "new"
#: Mise en place des actions sous leur état (pixels).
ACTION_DX, ACTION_DY, ACTION_ROW = 30, 150, 90
#: Décalage horizontal de la chaîne de sortie par rapport à celle d'entrée.
EXIT_DX = 230


def state_id(name: str) -> str:
    """Identifiant du nœud d'un état."""
    return f"state:{name}"


def action_id(state: str, which: str, index: int) -> str:
    """Identifiant du nœud d'une action d'entrée (``which`` = ``"enter"``) ou de sortie."""
    return f"action:{state}:{which}:{index}"


def parse_id(identifier: str) -> tuple[str, str, str, int] | None:
    """``("state", nom, "", -1)`` ou ``("action", état, "enter", rang)`` ; ``None`` sinon."""
    if identifier.startswith("state:"):
        return "state", identifier[len("state:"):], "", -1
    if identifier.startswith("action:"):
        rest, _, index = identifier[len("action:"):].rpartition(":")
        name, _, which = rest.rpartition(":")
        if which in STATE_PORTS and index.isdigit():
            return "action", name, which, int(index)
    return None


def transition_port(index: int) -> str:
    """Sortie de la transition ``index`` (à partir de 0) : ``t1``, ``t2``…"""
    return f"t{index + 1}"


def transition_index(port: str) -> int | None:
    """Rang de la transition d'une sortie ``t1``… (``None`` : pas une transition)."""
    return int(port[1:]) - 1 if port.startswith("t") and port[1:].isdigit() else None


def to_graph(props: dict, scale: float = 1.0) -> dict:
    """Graphe des états : ``{"brain": réglages, "nodes": […], "links": […]}``.

    Args:
        scale: les positions des états sont multipliées par ``scale`` (les
            nœuds de l'éditeur sont plus grands que les boîtes d'autrefois) ;
            :func:`from_graph` les divise d'autant.
    """
    nodes: list[dict] = []
    links: list[dict] = []
    start = fmt.start(props)
    for state in fmt.states(props):
        name = str(state.get("name", ""))
        x, y = _number(state.get("x")) * scale, _number(state.get("y")) * scale
        nodes.append({"id": state_id(name), "type": "state", "x": x, "y": y,
                      "params": {"state": copy.deepcopy(state), "start": name == start}})
        for which, dx in (("enter", 0), ("exit", EXIT_DX)):
            actions = state.get(which)
            source = (state_id(name), which)
            for i, action in enumerate(actions if isinstance(actions, list) else []):
                aid = action_id(name, which, i)
                nodes.append({"id": aid, "type": "action", "x": x + ACTION_DX + dx,
                              "y": y + ACTION_DY + i * ACTION_ROW,
                              "params": {"action": copy.deepcopy(action)}})
                links.append({"from": source[0], "out": source[1], "to": aid, "in": "in"})
                source = (aid, "next")
        for i, transition in enumerate(fmt.transitions(state)):
            links.append({"from": state_id(name), "out": transition_port(i),
                          "to": state_id(str(transition.get("to", ""))), "in": "in",
                          "transition": copy.deepcopy(transition)})
    return {"brain": copy.deepcopy(props), "scale": scale, "nodes": nodes, "links": links}


def from_graph(graph: dict) -> dict:
    """Réglages du ``Brain`` décrit par ``graph`` (inverse de :func:`to_graph`) :
    positions, actions et transitions sont relues dans le graphe."""
    props = copy.deepcopy(graph.get("brain") or {})
    nodes = {str(n["id"]): n for n in graph.get("nodes", [])}
    links = graph.get("links", [])
    after = {(str(link["from"]), str(link["out"])): str(link["to"]) for link in links}
    states = []
    for node in graph.get("nodes", []):
        if node.get("type") != "state":
            continue
        state = copy.deepcopy(node["params"]["state"])
        here = str(node["id"])
        scale = graph.get("scale") or 1.0
        for axis in ("x", "y"):
            value = _number(node.get(axis)) / scale
            if axis in state and value != _number(state[axis]):  # inchangée : telle quelle (16 reste 16)
                state[axis] = value
            elif axis not in state and value:
                state[axis] = value
        for which in STATE_PORTS:
            actions, target, seen = [], after.get((here, which)), set()
            while target in nodes and target not in seen:
                seen.add(target)
                actions.append(copy.deepcopy(nodes[target]["params"]["action"]))
                target = after.get((target, "next"))
            if actions or which in state:
                state[which] = actions
        ordered = sorted((transition_index(str(link["out"])), link) for link in links
                         if str(link["from"]) == here
                         and transition_index(str(link["out"])) is not None)
        if ordered or "transitions" in state:
            transitions = []
            for _i, link in ordered:
                transition = copy.deepcopy(link.get("transition") or {})
                target = parse_id(str(link["to"]))
                if target is not None and target[0] == "state":
                    transition["to"] = target[1]
                transitions.append(transition)
            state["transitions"] = transitions
        states.append(state)
    if "states" in props or states:
        props["states"] = states
    return props


def _number(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0
