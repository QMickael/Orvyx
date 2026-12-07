"""Graphes de nœuds : le format de ``logic/*.graph`` (pur Python).

Un graphe décrit de la logique sans script, à la souris : des **nœuds** reliés
par des **liens**. Il se traduit en listes d'actions et de conditions
(:mod:`orvyx.runtime.actions`), que le moteur exécute comme celles écrites à
la main ; les deux restent valables côte à côte.

.. code-block:: json

    {"format": "orvyx.graph", "version": 1,
     "nodes": [
       {"id": "n1", "type": "event", "x": 0, "y": 0, "params": {"event": "start"}},
       {"id": "n2", "type": "branch", "x": 220, "y": 0, "params": {"if": "porte_ouverte"}},
       {"id": "n3", "type": "action", "x": 440, "y": -60,
        "params": {"action": "goto", "scene": "scenes/maison.scene"}}],
     "links": [{"from": "n1", "out": "out", "to": "n2", "in": "in"},
               {"from": "n2", "out": "true", "to": "n3", "in": "in"}],
     "comments": [{"id": "c1", "x": -20, "y": -100, "w": 600, "h": 220,
                   "text": "La porte"}]}

Chaque nœud a des **ports** typés (voir :data:`NODE_TYPES`) :

- **exécution** (:data:`EXEC`) : l'ordre dans lequel les nœuds s'exécutent.
  Une sortie mène à un seul nœud ; une entrée peut venir de plusieurs ;
- **valeur** (:data:`VALUE`) : une condition (vrai ou faux) calculée par des
  nœuds de valeur (``condition``, ``not``, ``all``, ``any``) et lue par un
  embranchement. Une sortie de valeur peut servir à plusieurs nœuds.

Les nœuds :

- ``event`` : point de départ, nommé (``params.event``, ``"start"`` par
  défaut) ; :func:`translate` rend les actions de chaque événement. Le
  moteur déclenche lui-même certains noms (voir :func:`split_event`) :
  ``pressed:dash``, ``held:dash``, ``released:dash`` (action d'entrée
  appuyée, tenue, relâchée), ``enter`` / ``exit`` (zone qui porte le
  graphe) et ``enter:Porte`` / ``exit:Porte`` (zone nommée) ;
- ``action`` : une action du moteur (``params`` est l'action elle-même :
  ``{"action": "set", "var": "vu", "value": true}``) ;
- ``branch`` : condition, avec une sortie « vrai » et une « faux » ; la
  condition est ``params.if`` (toutes celles du moteur), ou celle reliée à
  son entrée de valeur ``if`` ;
- ``sequence`` : ses sorties ``1``, ``2``… s'exécutent l'une après l'autre
  (``params.count`` sorties) ;
- ``wait`` : attend ``params.seconds`` secondes avant la suite ;
- ``condition``, ``not``, ``all``, ``any`` : nœuds de valeur.

Un nœud atteint par deux chemins est traduit deux fois ; une boucle est une
erreur (le moteur n'a pas de boucle d'actions).
"""

from __future__ import annotations

import copy
import json
import re
from dataclasses import dataclass, field
from typing import Any

from orvyx.runtime import actions as fmt

#: Dossier des graphes, dans le projet, et extension des fichiers.
FOLDER = "logic"
EXTENSION = ".graph"
#: Identifiant du format et version écrite par ce module.
FORMAT = "orvyx.graph"
VERSION = 1

#: Sortes de ports.
EXEC, VALUE = "exec", "value"

#: Gravité d'un problème (mêmes valeurs que :mod:`orvyx.core.checks`).
ERROR, WARNING = "error", "warning"

#: Événement par défaut d'un nœud ``event``.
DEFAULT_EVENT = "start"
#: Événements d'une action d'entrée (``pressed:dash``) : appuyée, tenue, relâchée.
INPUT_EVENTS = ("pressed", "held", "released")
#: Événements d'une zone (``enter``, ``enter:Porte``) : le joueur y entre, en sort.
ZONE_EVENTS = ("enter", "exit")
#: Clé ajoutée aux actions traduites avec ``trace`` : le nœud d'où elles viennent.
TRACE_KEY = "_node"
#: Clé que le moteur ajoute à côté : le graphe (fichier relatif au projet).
GRAPH_KEY = "_graph"
#: Nombre de sorties d'une séquence : par défaut, minimum, maximum.
SEQUENCE_DEFAULT, SEQUENCE_MIN, SEQUENCE_MAX = 2, 2, 10

_ID = re.compile(r"^[A-Za-z]+(\d+)$")


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:  # noqa: N802 (nom reconnu par lupdate)
    """Marqueur pour pyside6-lupdate : renvoie le texte source."""
    return text


@dataclass(frozen=True)
class Port:
    """Un port de nœud.

    Attributes:
        name: nom du port (clé ``in`` / ``out`` d'un lien).
        kind: :data:`EXEC` ou :data:`VALUE`.
        label: libellé source (anglais), vide pour le port principal.
        multi: plusieurs liens possibles (entrée d'exécution, sortie de
            valeur, entrée de ``all`` / ``any``).
    """

    name: str
    kind: str
    label: str = ""
    multi: bool = False


@dataclass(frozen=True)
class NodeType:
    """Une sorte de nœud.

    Attributes:
        name: valeur de ``type`` dans le fichier.
        category: ``"event"``, ``"flow"``, ``"action"`` ou ``"value"``.
        label: nom affiché (texte source, contexte ``LogicEd``).
        inputs: ports d'entrée.
        outputs: ports de sortie (ceux d'une séquence dépendent de ``count``).
        params: réglages d'un nouveau nœud.
    """

    name: str
    category: str
    label: str
    inputs: tuple[Port, ...] = ()
    outputs: tuple[Port, ...] = ()
    params: dict = field(default_factory=dict)


_IN = Port("in", EXEC, multi=True)
_OUT = Port("out", EXEC)
_VALUE_OUT = Port("value", VALUE, multi=True)

#: Les sortes de nœuds, par nom.
NODE_TYPES: dict[str, NodeType] = {t.name: t for t in (
    NodeType("event", "event", QT_TRANSLATE_NOOP("LogicEd", "Event"),
             outputs=(_OUT,), params={"event": DEFAULT_EVENT}),
    NodeType("action", "action", QT_TRANSLATE_NOOP("LogicEd", "Action"),
             (_IN,), (_OUT,), params={"action": "set", "var": "", "value": True}),
    NodeType("branch", "flow", QT_TRANSLATE_NOOP("LogicEd", "Condition"),
             (_IN, Port("if", VALUE, QT_TRANSLATE_NOOP("LogicEd", "if"))),
             (Port("true", EXEC, QT_TRANSLATE_NOOP("LogicEd", "true")),
              Port("false", EXEC, QT_TRANSLATE_NOOP("LogicEd", "false"))),
             params={"if": True}),
    NodeType("sequence", "flow", QT_TRANSLATE_NOOP("LogicEd", "Sequence"),
             (_IN,), params={"count": SEQUENCE_DEFAULT}),
    NodeType("wait", "flow", QT_TRANSLATE_NOOP("LogicEd", "Wait"),
             (_IN,), (_OUT,), params={"seconds": 1.0}),
    NodeType("condition", "value", QT_TRANSLATE_NOOP("LogicEd", "Test"),
             outputs=(_VALUE_OUT,), params={"if": True}),
    NodeType("not", "value", QT_TRANSLATE_NOOP("LogicEd", "Not"),
             (Port("a", VALUE),), (_VALUE_OUT,)),
    NodeType("all", "value", QT_TRANSLATE_NOOP("LogicEd", "All of"),
             (Port("items", VALUE, multi=True),), (_VALUE_OUT,)),
    NodeType("any", "value", QT_TRANSLATE_NOOP("LogicEd", "Any of"),
             (Port("items", VALUE, multi=True),), (_VALUE_OUT,)),
)}

#: Catégories, dans l'ordre de la palette.
CATEGORIES = ("event", "flow", "action", "value")


# ══════════════════════════════════════════════════════════════════════════════
#  Lecture et écriture
# ══════════════════════════════════════════════════════════════════════════════

def new_graph() -> dict:
    """Un graphe vide, avec un événement ``start``."""
    return {"format": FORMAT, "version": VERSION,
            "nodes": [{"id": "n1", "type": "event", "x": 0, "y": 0,
                       "params": {"event": DEFAULT_EVENT}}],
            "links": [], "comments": []}


def normalize(data: Any) -> dict:
    """Graphe complété (listes absentes) et monté à la version courante.

    Raises:
        ValueError: pas un graphe, ou version plus récente que ce module.
    """
    if not isinstance(data, dict):
        raise ValueError("un objet JSON est attendu")
    if data.get("format", FORMAT) != FORMAT:
        raise ValueError(f"format inconnu « {data.get('format')} »")
    version = data.get("version", VERSION)
    if not isinstance(version, int) or version > VERSION:
        raise ValueError(f"version {version!r} non prise en charge (au plus {VERSION})")
    graph = {"format": FORMAT, "version": VERSION}
    for key in ("nodes", "links", "comments"):
        value = data.get(key, [])
        if not isinstance(value, list):
            raise ValueError(f"« {key} » attend une liste")
        graph[key] = [dict(x) for x in value if isinstance(x, dict)]
    for node in graph["nodes"]:
        if not isinstance(node.get("params"), dict):
            node["params"] = {}
    return graph


def read(text: str) -> dict:
    """Graphe lu dans le texte d'un fichier ``.graph``.

    Raises:
        ValueError: JSON invalide, ou pas un graphe.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON invalide : {e}") from e
    return normalize(data)


def dumps(graph: dict) -> str:
    """Texte du fichier ``.graph`` (JSON indenté, stable)."""
    return json.dumps(graph, ensure_ascii=False, indent=2) + "\n"


# ══════════════════════════════════════════════════════════════════════════════
#  Nœuds et ports
# ══════════════════════════════════════════════════════════════════════════════

def node_ports(node: dict) -> tuple[tuple[Port, ...], tuple[Port, ...]]:
    """Ports d'entrée et de sortie d'un nœud (``((), ())`` : type inconnu)."""
    kind = NODE_TYPES.get(node.get("type"))
    if kind is None:
        return (), ()
    if kind.name == "sequence":
        return kind.inputs, tuple(Port(str(i), EXEC, str(i))
                                  for i in range(1, sequence_count(node) + 1))
    return kind.inputs, kind.outputs


def sequence_count(node: dict) -> int:
    """Nombre de sorties d'une séquence (borné)."""
    count = node.get("params", {}).get("count", SEQUENCE_DEFAULT)
    if not isinstance(count, int) or isinstance(count, bool):
        count = SEQUENCE_DEFAULT
    return max(SEQUENCE_MIN, min(SEQUENCE_MAX, count))


def find_port(node: dict, name: str, *, output: bool) -> Port | None:
    """Port ``name`` d'un nœud (sortie si ``output``)."""
    inputs, outputs = node_ports(node)
    return next((p for p in (outputs if output else inputs) if p.name == name), None)


def new_node(type_name: str, node_id: str, x: float = 0, y: float = 0,
             params: dict | None = None) -> dict:
    """Nœud ``type_name`` à la position ``x, y`` (réglages par défaut du type)."""
    kind = NODE_TYPES[type_name]
    return {"id": node_id, "type": type_name, "x": round(x), "y": round(y),
            "params": copy.deepcopy(kind.params if params is None else params)}


def next_id(graph: dict, prefix: str = "n") -> str:
    """Identifiant libre (``n7``, ``c2``…)."""
    used = {str(x.get("id")) for key in ("nodes", "comments") for x in graph.get(key, [])}
    highest = 0
    for name in used:
        match = _ID.match(name)
        if match:
            highest = max(highest, int(match.group(1)))
    number = highest + 1
    while f"{prefix}{number}" in used:
        number += 1
    return f"{prefix}{number}"


def nodes_by_id(graph: dict) -> dict[str, dict]:
    """Nœuds, par identifiant."""
    return {str(n.get("id")): n for n in graph.get("nodes", [])}


def can_connect(graph: dict, source: str, out: str, target: str, port_in: str) -> bool:
    """Un lien de ``source.out`` vers ``target.in`` est-il possible (ports qui
    existent, de même sorte, nœuds différents) ?"""
    nodes = nodes_by_id(graph)
    if source == target or source not in nodes or target not in nodes:
        return False
    a = find_port(nodes[source], out, output=True)
    b = find_port(nodes[target], port_in, output=False)
    return a is not None and b is not None and a.kind == b.kind


def links_from(graph: dict, node_id: str, port: str) -> list[dict]:
    """Liens qui partent du port de sortie ``port`` du nœud."""
    return [link for link in graph.get("links", [])
            if link.get("from") == node_id and link.get("out") == port]


def links_to(graph: dict, node_id: str, port: str) -> list[dict]:
    """Liens qui arrivent au port d'entrée ``port`` du nœud."""
    return [link for link in graph.get("links", [])
            if link.get("to") == node_id and link.get("in") == port]


def events(graph: dict) -> list[str]:
    """Noms des événements du graphe, dans l'ordre (sans doublon)."""
    names = [event_name(n) for n in _ordered(graph) if n.get("type") == "event"]
    return list(dict.fromkeys(names))


def event_name(node: dict) -> str:
    """Nom de l'événement d'un nœud ``event``."""
    return str(node.get("params", {}).get("event") or "").strip()


def split_event(name: str) -> tuple[str, str]:
    """Sorte et argument d'un nom d'événement.

    ``"pressed:dash"`` → ``("pressed", "dash")`` ; ``"enter"`` →
    ``("enter", "")`` ; un autre nom (``"start"``, ``"ouvrir"``) est un
    événement libre : ``("", nom)``.
    """
    name = str(name).strip()
    kind, sep, arg = name.partition(":")
    kind = kind.strip()
    if sep and kind in (*INPUT_EVENTS, *ZONE_EVENTS):
        return kind, arg.strip()
    if name in ZONE_EVENTS:
        return name, ""
    return "", name


def join_event(kind: str, arg: str = "") -> str:
    """Nom d'événement (inverse de :func:`split_event`)."""
    arg = str(arg).strip()
    if kind in INPUT_EVENTS or (kind in ZONE_EVENTS and arg):
        return f"{kind}:{arg}"
    return kind or arg


def _ordered(graph: dict) -> list[dict]:
    """Nœuds de haut en bas puis de gauche à droite (ordre de lecture)."""
    return sorted(graph.get("nodes", []), key=lambda n: (_number(n.get("y")), _number(n.get("x"))))


def _number(value: Any) -> float:
    return float(value) if isinstance(value, (int, float)) and not isinstance(value, bool) else 0.0


# ══════════════════════════════════════════════════════════════════════════════
#  Vérification
# ══════════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class GraphProblem:
    """Un problème d'un graphe.

    Attributes:
        severity: :data:`ERROR` ou :data:`WARNING`.
        node: nœud concerné (``None`` : le graphe).
        message: ce qui ne va pas.
    """

    severity: str
    node: str | None
    message: str

    @property
    def is_error(self) -> bool:
        """Est-ce une erreur (et non un avertissement) ?"""
        return self.severity == ERROR


def validate(graph: dict) -> list[GraphProblem]:
    """Problèmes d'un graphe (liste vide : tout va bien).

    Vérifie les nœuds (type, réglages, action et condition du moteur), les
    liens (ports, sortes, nombre), les boucles et les nœuds jamais exécutés.
    """
    problems: list[GraphProblem] = []

    def add(node: str | None, message: str, severity: str = ERROR) -> None:
        problems.append(GraphProblem(severity, node, message))

    nodes: dict[str, dict] = {}
    for node in graph.get("nodes", []):
        node_id = str(node.get("id") or "")
        if not node_id:
            add(None, "nœud sans identifiant")
            continue
        if node_id in nodes:
            add(node_id, f"identifiant en double « {node_id} »")
            continue
        nodes[node_id] = node
        for message in node_problems(node):
            add(node_id, message)

    counts: dict[tuple[str, str, bool], int] = {}
    for link in graph.get("links", []):
        source, target = str(link.get("from")), str(link.get("to"))
        out, port_in = str(link.get("out")), str(link.get("in"))
        if source not in nodes or target not in nodes:
            add(None, f"lien vers un nœud inconnu ({source} → {target})")
            continue
        a = find_port(nodes[source], out, output=True)
        b = find_port(nodes[target], port_in, output=False)
        if a is None:
            add(source, f"sortie inconnue « {out} »")
            continue
        if b is None:
            add(target, f"entrée inconnue « {port_in} »")
            continue
        if a.kind != b.kind:
            add(target, f"lien entre une exécution et une valeur ({out} → {port_in})")
            continue
        for key, port in (((source, out, True), a), ((target, port_in, False), b)):
            counts[key] = counts.get(key, 0) + 1
            if counts[key] == 2 and not port.multi:
                add(key[0], f"plusieurs liens sur le port « {port.name} »")

    for node_id, node in nodes.items():
        if node.get("type") == "branch" and not links_to(graph, node_id, "if") \
                and node["params"].get("if") is None:
            add(node_id, "condition manquante")
        if node.get("type") == "not" and not links_to(graph, node_id, "a"):
            add(node_id, "entrée manquante")
        if node.get("type") in ("all", "any") and not links_to(graph, node_id, "items"):
            add(node_id, "aucune condition reliée")

    for node_id in _cycles(graph, nodes, EXEC):
        add(node_id, "boucle : ce nœud mène à lui-même")
    for node_id in _cycles(graph, nodes, VALUE):
        add(node_id, "boucle de conditions")

    reached = _reachable(graph, nodes)
    for node_id, node in nodes.items():
        category = NODE_TYPES[node["type"]].category if node.get("type") in NODE_TYPES else ""
        if category in ("action", "flow") and node_id not in reached:
            add(node_id, "jamais exécuté (aucun événement n'y mène)", WARNING)
    if nodes and not any(n.get("type") == "event" for n in nodes.values()):
        add(None, "aucun événement : le graphe ne fait rien", WARNING)
    return problems


def node_problems(node: dict) -> list[str]:
    """Problèmes d'un nœud seul (type et réglages), sans ses liens."""
    kind = node.get("type")
    params = node.get("params", {})
    if kind not in NODE_TYPES:
        return [f"type de nœud inconnu « {kind} »"]
    if kind == "event":
        name = event_name(node)
        if not name:
            return ["nom d'événement vide"]
        event, arg = split_event(name)
        if event in INPUT_EVENTS and not arg:
            return ["action d'entrée manquante (pressed:dash…)"]
        return []
    if kind == "action":
        flow = [k for k in ("if", "then", "else") if k in params]
        if flow:
            return [f"clé réservée dans une action : {', '.join(flow)} (utiliser un nœud Condition)"]
        return [p.removeprefix("action 1").removeprefix(" : ").strip()
                for p in fmt.validate([params])]
    if kind in ("branch", "condition") and params.get("if") is not None:
        return fmt.validate_condition(params["if"])
    if kind == "wait":
        seconds = params.get("seconds")
        if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) or seconds < 0:
            return ["durée invalide (un nombre de secondes, positif)"]
    if kind == "sequence":
        count = params.get("count", SEQUENCE_DEFAULT)
        if not isinstance(count, int) or not SEQUENCE_MIN <= count <= SEQUENCE_MAX:
            return [f"nombre de sorties invalide ({SEQUENCE_MIN} à {SEQUENCE_MAX})"]
    return []


def _edges(graph: dict, nodes: dict[str, dict], kind: str) -> dict[str, list[str]]:
    edges: dict[str, list[str]] = {n: [] for n in nodes}
    for link in graph.get("links", []):
        source, target = str(link.get("from")), str(link.get("to"))
        if source in nodes and target in nodes:
            port = find_port(nodes[source], str(link.get("out")), output=True)
            if port is not None and port.kind == kind:
                edges[source].append(target)
    return edges


def _cycles(graph: dict, nodes: dict[str, dict], kind: str) -> list[str]:
    """Nœuds pris dans une boucle de liens ``kind``."""
    edges = _edges(graph, nodes, kind)
    state: dict[str, int] = {}          # 1 : en cours, 2 : fini
    looping: list[str] = []

    def visit(start: str) -> None:
        stack = [(start, iter(edges[start]))]
        state[start] = 1
        path = [start]
        while stack:
            node, children = stack[-1]
            child = next(children, None)
            if child is None:
                state[node] = 2
                stack.pop()
                path.pop()
            elif state.get(child) == 1:
                looping.extend(path[path.index(child):])
            elif child not in state:
                state[child] = 1
                path.append(child)
                stack.append((child, iter(edges[child])))

    for node_id in nodes:
        if node_id not in state:
            visit(node_id)
    return list(dict.fromkeys(looping))


def _reachable(graph: dict, nodes: dict[str, dict]) -> set[str]:
    """Nœuds d'exécution atteints depuis un événement."""
    edges = _edges(graph, nodes, EXEC)
    seen: set[str] = set()
    todo = [n for n, node in nodes.items() if node.get("type") == "event"]
    while todo:
        node = todo.pop()
        if node in seen:
            continue
        seen.add(node)
        todo.extend(edges[node])
    return seen


# ══════════════════════════════════════════════════════════════════════════════
#  Traduction en actions
# ══════════════════════════════════════════════════════════════════════════════

def translate(graph: dict, *, trace: bool = False) -> dict[str, list]:
    """Actions de chaque événement du graphe (voir :mod:`orvyx.runtime.actions`).

    Deux nœuds ``event`` de même nom mettent leurs actions bout à bout (de
    haut en bas). Les nœuds invalides sont traduits tels quels (le moteur les
    signalera) ; une boucle est coupée là où elle revient sur ses pas.

    Args:
        trace: chaque action garde le nœud d'où elle vient (clé
            :data:`TRACE_KEY`), et l'événement, la séquence, ajoutent une
            marque sans action (``{"_node": "n1"}``) : le moteur dit ainsi à
            l'éditeur quel nœud vient de s'exécuter.
    """
    nodes = nodes_by_id(graph)
    result: dict[str, list] = {}
    for node in _ordered(graph):
        if node.get("type") == "event" and event_name(node):
            node_id = str(node.get("id"))
            actions = [{TRACE_KEY: node_id}] if trace else []
            actions += _chain(graph, nodes, node_id, "out", (), trace)
            result.setdefault(event_name(node), []).extend(actions)
    return result


def translate_event(graph: dict, event: str = DEFAULT_EVENT) -> list:
    """Actions de l'événement ``event`` (liste vide s'il n'existe pas)."""
    return translate(graph).get(event, [])


def is_mark(action: Any) -> bool:
    """Est-ce une marque de :func:`translate` (``trace``), sans action ?"""
    return isinstance(action, dict) and TRACE_KEY in action and not (
        set(action) - {TRACE_KEY, GRAPH_KEY})


def _chain(graph: dict, nodes: dict[str, dict], node_id: str, port: str,
           path: tuple[str, ...], trace: bool = False) -> list:
    """Actions qui suivent la sortie ``port`` du nœud ``node_id``."""
    links = links_from(graph, node_id, port)
    if not links:
        return []
    target = str(links[0].get("to"))
    node = nodes.get(target)
    if node is None or target in path:
        return []
    path = (*path, target)
    kind, params = node.get("type"), node.get("params", {})
    mark = {TRACE_KEY: target} if trace else {}
    if kind == "action":
        return [{**copy.deepcopy(params), **mark},
                *_chain(graph, nodes, target, "out", path, trace)]
    if kind == "wait":
        return [{"action": "wait", "seconds": params.get("seconds", 0), **mark},
                *_chain(graph, nodes, target, "out", path, trace)]
    if kind == "sequence":
        out: list = [mark] if trace else []
        for p in node_ports(node)[1]:
            out += _chain(graph, nodes, target, p.name, path, trace)
        return out
    if kind == "branch":
        step: dict[str, Any] = {"if": condition_of(graph, target), **mark}
        then = _chain(graph, nodes, target, "true", path, trace)
        other = _chain(graph, nodes, target, "false", path, trace)
        if then:
            step["then"] = then
        if other:
            step["else"] = other
        return [step] if then or other else []
    return []


def condition_of(graph: dict, node_id: str) -> Any:
    """Condition d'un embranchement (``branch``) ou d'un nœud de valeur."""
    return _value(graph, nodes_by_id(graph), node_id, ())


def _value(graph: dict, nodes: dict[str, dict], node_id: str, path: tuple[str, ...]) -> Any:
    node = nodes.get(node_id)
    if node is None or node_id in path:
        return False
    path = (*path, node_id)
    kind, params = node.get("type"), node.get("params", {})

    def linked(port: str) -> list[Any]:
        return [_value(graph, nodes, str(link.get("from")), path)
                for link in links_to(graph, node_id, port)]

    if kind == "branch":
        values = linked("if")
        return values[0] if values else params.get("if", True)
    if kind == "condition":
        return params.get("if", True)
    if kind == "not":
        values = linked("a")
        return {"not": values[0] if values else True}
    if kind in ("all", "any"):
        return {kind: linked("items")}
    return False
