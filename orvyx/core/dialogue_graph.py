"""Un dialogue vu en graphe de nœuds, et retour (pur Python).

Les dialogues gardent leur format (:mod:`orvyx.core.dialogue`) : le graphe
n'en est qu'une **vue**, calculée à partir des étapes et placée toute seule
(rien n'est ajouté au fichier de langue). :func:`to_graph` puis
:func:`from_graph` rendent exactement les mêmes étapes.

Les nœuds (identifiant : le chemin de l'étape, voir :func:`node_id`) :

- ``start`` : le début du dialogue ;
- ``line`` : une réplique ; ``do`` : des actions sans réplique ;
- ``choice`` : une question et ses choix (une sortie par choix, vers un
  nœud ``option``, dont la sortie mène aux étapes qui suivent ce choix) ;
- ``branch`` : un embranchement (sorties « vrai » et « faux ») ;
- ``option`` : un choix.

Chaque étape a une sortie ``next`` vers l'étape suivante de la même liste
(après des choix ou un embranchement, le dialogue reprend là).
Les liens ont la forme de :mod:`orvyx.core.graph`.
"""

from __future__ import annotations

import copy
from typing import Any

from orvyx.core import dialogue as fmt

#: Identifiant du nœud de départ.
START = "start"
#: Écarts de la mise en place automatique (pixels) : colonne, rangée.
COLUMN, ROW = 250, 120
#: Sorties de chaque sorte de nœud (celles d'un ``choice`` : ``o1``, ``o2``… en plus).
OUTPUTS = {"start": ("next",), "line": ("next",), "do": ("next",), "choice": ("next",),
           "branch": ("true", "false", "next"), "option": ("then",)}
#: Liste d'enfants de chaque sortie (``None`` : l'étape suivante).
CHILD_LISTS = {"true": "then", "false": "else", "then": "then"}


def node_id(path: tuple) -> str:
    """Identifiant du nœud d'une étape ou d'un choix (``"s0/choices/1"``)."""
    return "s" + "/".join(str(p) for p in path)


def path_of(identifier: str) -> tuple | None:
    """Chemin d'un nœud (``None`` : le départ, ou pas un nœud d'étape)."""
    if not identifier.startswith("s") or identifier == START:
        return None
    return tuple(int(p) if p.isdigit() else p for p in identifier[1:].split("/"))


def node_kind(path: tuple, step: Any) -> str:
    """Sorte de nœud d'une étape (``option`` : un choix)."""
    if path[-2:-1] == ("choices",):
        return "option"
    return fmt.kind(step) or "line"


def outputs(kind: str, step: Any = None) -> tuple[str, ...]:
    """Sorties d'un nœud (``o1``… pour chaque choix d'une question)."""
    if kind == "choice":
        count = len(step.get("choices") or []) if isinstance(step, dict) else 0
        return (*(f"o{j + 1}" for j in range(count)), "next")
    return OUTPUTS.get(kind, ("next",))


def _children(kind: str, step: Any) -> list[str]:
    """Listes d'enfants d'une étape (dans l'ordre des sorties)."""
    if kind == "branch":
        return ["then", "else"]
    if kind == "option":
        return ["then"]
    return []


def _base(kind: str, step: Any) -> Any:
    """L'étape sans ses enfants (gardée dans le nœud)."""
    if not isinstance(step, dict):
        return copy.deepcopy(step)
    drop = {"choices"} if kind == "choice" else set(_children(kind, step))
    return {k: copy.deepcopy(v) for k, v in step.items() if k not in drop}


def to_graph(steps: Any) -> dict:
    """Graphe d'un dialogue : ``{"nodes": […], "links": […]}``, nœuds placés."""
    nodes: list[dict] = [{"id": START, "type": "start", "x": -COLUMN, "y": 0, "params": {}}]
    links: list[dict] = []

    def add(path: tuple, step: Any, x: float, y: float) -> str:
        kind = node_kind(path, step)
        params: dict[str, Any] = {"step": _base(kind, step)}
        if isinstance(step, dict):
            params["lists"] = [k for k in ("choices", "then", "else") if k in step]
            params["order"] = list(step)                  # le fichier garde l'ordre des clés
        nodes.append({"id": node_id(path), "type": kind, "x": x, "y": y, "params": params})
        return node_id(path)

    def place(items: list, prefix: tuple, x: float, y: float, source: tuple[str, str]
              ) -> tuple[float, float]:
        """Place la liste ``items`` à partir de ``(x, y)`` ; rend sa largeur et sa hauteur."""
        cx, height = x, 0.0
        for i, step in enumerate(items if isinstance(items, list) else []):
            path = (*prefix, i)
            here = add(path, step, cx, y)
            links.append({"from": source[0], "out": source[1], "to": here, "in": "in"})
            kind = node_kind(path, step)
            width, sub_y = float(COLUMN), y + ROW
            if kind == "choice":
                for j, option in enumerate(step.get("choices") or []):
                    there = (*path, "choices", j)
                    oid = add(there, option, cx + COLUMN / 2, sub_y)
                    links.append({"from": here, "out": f"o{j + 1}", "to": oid, "in": "in"})
                    then = option.get("then") if isinstance(option, dict) else None
                    w, h = place(then or [], (*there, "then"), cx + COLUMN * 1.5, sub_y,
                                 (oid, "then"))
                    width = max(width, COLUMN * 1.5 + w)
                    sub_y += max(ROW, h)
            elif kind == "branch":
                for out, key in (("true", "then"), ("false", "else")):
                    w, h = place(step.get(key) or [], (*path, key), cx + COLUMN / 2, sub_y,
                                 (here, out))
                    width = max(width, COLUMN / 2 + w)
                    sub_y += max(ROW, h)
            height = max(height, sub_y - y)
            source = (here, "next")
            cx += width
        return cx - x, height

    place(fmt.as_steps(steps), (), 0.0, 0.0, (START, "next"))
    return {"nodes": nodes, "links": links}


def from_graph(graph: dict) -> list:
    """Étapes du dialogue décrit par ``graph`` (inverse de :func:`to_graph`)."""
    nodes = {str(n["id"]): n for n in graph.get("nodes", [])}
    out_links: dict[tuple[str, str], str] = {}
    for link in graph.get("links", []):
        out_links.setdefault((str(link["from"]), str(link["out"])), str(link["to"]))

    def chain(source: str, port: str, seen: frozenset) -> list:
        items: list = []
        target = out_links.get((source, port))
        while target is not None and target in nodes and target not in seen:
            seen = seen | {target}
            items.append(build(nodes[target], seen))
            target = out_links.get((target, "next"))
        return items

    def build(node: dict, seen: frozenset) -> Any:
        params = node.get("params", {})
        step = copy.deepcopy(params.get("step"))
        if not isinstance(step, dict):
            return step
        kind, here, lists = node.get("type"), str(node["id"]), params.get("lists", [])
        if kind == "choice":
            count = sum(1 for (source, port) in out_links if source == here
                        and port.startswith("o") and port[1:].isdigit())
            options = []
            for j in range(count):
                target = out_links.get((here, f"o{j + 1}"))
                if target in nodes and target not in seen:
                    options.append(build(nodes[target], seen | {target}))
            step["choices"] = options
        for out, key in (("true", "then"), ("false", "else"), ("then", "then")):
            if out not in OUTPUTS.get(kind, ()):
                continue
            items = chain(here, out, seen)
            if items or key in lists:
                step[key] = items
        return _ordered(step, params.get("order"))

    return chain(START, "next", frozenset())


def _ordered(step: dict, order: list | None) -> dict:
    """``step`` avec ses clés dans l'ordre ``order`` (celui du fichier), les autres après."""
    if not order:
        return step
    first = [k for k in order if k in step]
    return {**{k: step[k] for k in first}, **{k: v for k, v in step.items() if k not in first}}


def relocate(steps: list, path: tuple, list_path: tuple, index: int) -> tuple | None:
    """Déplace l'étape (ou le choix) ``path`` à la place ``index`` de la liste
    ``list_path`` ; rend son nouveau chemin (``None`` : impossible — dans
    elle-même, un choix hors d'une liste de choix, ou l'inverse)."""
    node = fmt.node_at(steps, path)
    if node is None or not path or list_path[:len(path)] == path:
        return None
    is_option, into_choices = path[-2:-1] == ("choices",), list_path[-1:] == ("choices",)
    if is_option != into_choices:
        return None
    marker = object()
    fmt.insert(steps, list_path, index, marker)
    origin = _find(steps, node)
    if origin is None:
        return None
    fmt.remove(steps, origin)
    where = _find(steps, marker)
    holder = fmt.node_at(steps, where[:-1])
    holder[where[-1]] = node
    return where


def _find(tree: Any, target: Any, prefix: tuple = ()) -> tuple | None:
    """Chemin de l'objet ``target`` (par identité) dans les étapes."""
    if isinstance(tree, list):
        for i, item in enumerate(tree):
            if item is target:
                return (*prefix, i)
            found = _find(item, target, (*prefix, i))
            if found is not None:
                return found
    elif isinstance(tree, dict):
        for key in ("choices", "then", "else"):
            if isinstance(tree.get(key), list):
                found = _find(tree[key], target, (*prefix, key))
                if found is not None:
                    return found
    return None


def destination(steps: list, source: str, port: str) -> tuple[tuple, int] | None:
    """Où va une étape reliée à la sortie ``port`` du nœud ``source`` :
    ``(liste, place)`` (``None`` : sortie inconnue)."""
    if source == START:
        return ((), 0) if port == "next" else None
    path = path_of(source)
    if path is None or fmt.node_at(steps, path) is None:
        return None
    if port == "next":
        return path[:-1], path[-1] + 1
    if port in CHILD_LISTS:
        return (*path, CHILD_LISTS[port]), 0
    if port.startswith("o") and port[1:].isdigit():
        return (*path, "choices"), int(port[1:]) - 1
    return None
