"""États d'un ``Brain`` : le format de données de la machine à états.

Sans états, un ``Brain`` fait toujours la même chose (son comportement, voir
:mod:`orvyx.runtime.managers.ai`). Avec des états, il passe de l'un à l'autre :
chaque état a son comportement, ses réglages (ceux du composant par défaut),
des actions à l'entrée et à la sortie, et des transitions vers d'autres états,
chacune sous une condition :

.. code-block:: json

    {"behaviour": "idle", "start": "Ronde", "states": [
      {"name": "Ronde", "behaviour": "patrol", "path": "Ronde du garde",
       "transitions": [{"to": "Halte", "when": {"check": "player_near", "distance": 40}}]},
      {"name": "Halte", "behaviour": "idle", "look": true,
       "enter": [{"action": "sound", "path": "assets/sounds/halte.wav"}],
       "transitions": [{"to": "Ronde", "when": {"check": "player_far", "distance": 64}}]}
    ]}

Les conditions et les actions sont celles de :mod:`orvyx.runtime.actions`
(``"self"`` : l'entité du ``Brain``). Quelques tests y servent surtout à
l'IA : ``player_near``, ``player_far``, ``sees_player``, ``health_below``,
``timer`` (secondes passées dans l'état) et ``event`` (un événement publié
depuis l'entrée dans l'état ; s'il concerne des entités, il faut que ce soit
celle-ci). Les transitions sont essayées dans l'ordre, la première vraie
l'emporte ; une transition sans condition (``when``) se fait tout de suite.
``start`` est l'état de départ (par défaut, le premier).

``x`` et ``y`` placent l'état dans l'éditeur graphique de ScenEd.

Ce module ne fait que décrire, vérifier et modifier le format (l'éditeur s'en
sert) ; c'est :class:`~orvyx.runtime.managers.ai.AIManager` qui exécute.
"""

from __future__ import annotations

from typing import Any

from orvyx.runtime import actions as fmt

#: Comportements d'un état (ceux du composant ``Brain``).
BEHAVIOURS = ("idle", "wander", "patrol", "chase", "flee", "return")
#: Réglages qu'un état peut changer (les autres sont ceux du composant).
SETTINGS = ("calm", "speed", "run_speed", "sight", "give_up", "pause", "radius",
            "zone", "path", "turn", "look")
#: Clés d'un état.
STATE_KEYS = ("name", "behaviour", "enter", "exit", "transitions", "x", "y", *SETTINGS)


def states(props: dict) -> list[dict]:
    """États du composant (liste vide : pas de machine à états)."""
    value = props.get("states")
    return [s for s in value if isinstance(s, dict)] if isinstance(value, list) else []


def names(props: dict) -> list[str]:
    """Noms des états, dans l'ordre."""
    return [str(s.get("name", "")) for s in states(props)]


def find(props: dict, name: str) -> dict | None:
    """L'état ``name`` (``None`` : il n'existe pas)."""
    return next((s for s in states(props) if s.get("name") == name), None)


def start(props: dict) -> str | None:
    """Nom de l'état de départ : ``start`` s'il existe, sinon le premier."""
    wanted = props.get("start")
    all_names = names(props)
    if wanted in all_names:
        return wanted
    return all_names[0] if all_names else None


def transitions(state: dict) -> list[dict]:
    """Transitions d'un état."""
    value = state.get("transitions")
    return [t for t in value if isinstance(t, dict)] if isinstance(value, list) else []


def unique_name(props: dict, base: str) -> str:
    """``base``, ou ``base 2``, ``base 3``… s'il est déjà pris."""
    taken = set(names(props))
    if base not in taken:
        return base
    n = 2
    while f"{base} {n}" in taken:
        n += 1
    return f"{base} {n}"


# --- modifications (l'éditeur) ------------------------------------------------------

def add_state(props: dict, name: str, behaviour: str = "idle", x: float = 0.0,
              y: float = 0.0) -> dict:
    """Ajoute un état (nom rendu unique) ; le premier devient l'état de départ."""
    if not isinstance(props.get("states"), list):
        props["states"] = []
    state = {"name": unique_name(props, name or "State"), "behaviour": behaviour,
             "x": float(x), "y": float(y), "transitions": []}
    props["states"].append(state)
    if len(props["states"]) == 1:
        props["start"] = state["name"]
    return state


def remove_state(props: dict, name: str) -> bool:
    """Retire l'état ``name`` et les transitions qui y mènent."""
    state = find(props, name)
    if state is None:
        return False
    props["states"].remove(state)
    for other in states(props):
        if "transitions" in other:
            other["transitions"] = [t for t in transitions(other) if t.get("to") != name]
    if props.get("start") == name:
        props["start"] = start({"states": props["states"]}) or ""
    return True


def rename_state(props: dict, old: str, new: str) -> str:
    """Renomme un état (et les transitions qui y mènent) ; rend le nom donné
    (rendu unique), ou ``old`` si ``new`` est vide."""
    state = find(props, old)
    new = new.strip()
    if state is None or not new or new == old:
        return old
    new = unique_name(props, new)
    state["name"] = new
    for other in states(props):
        for t in transitions(other):
            if t.get("to") == old:
                t["to"] = new
    if props.get("start") == old:
        props["start"] = new
    return new


def add_transition(props: dict, source: str, target: str, when: Any = None) -> dict | None:
    """Ajoute une transition de ``source`` vers ``target`` (condition ``when``,
    ``None`` : sans condition, elle se fait tout de suite)."""
    state = find(props, source)
    if state is None or find(props, target) is None:
        return None
    transition: dict = {"to": target}
    if when is not None:
        transition["when"] = when
    if not isinstance(state.get("transitions"), list):
        state["transitions"] = []
    state["transitions"].append(transition)
    return transition


def remove_transition(props: dict, source: str, index: int) -> bool:
    """Retire la transition numéro ``index`` de l'état ``source``."""
    state = find(props, source)
    items = transitions(state) if state is not None else []
    if not 0 <= index < len(items):
        return False
    state["transitions"] = items[:index] + items[index + 1:]
    return True


# --- vérifications ------------------------------------------------------------------

def unreachable(props: dict) -> list[str]:
    """États qu'aucune suite de transitions ne mène depuis l'état de départ."""
    first = start(props)
    if first is None:
        return []
    seen, todo = {first}, [first]
    while todo:
        state = find(props, todo.pop())
        for t in transitions(state) if state is not None else ():
            target = t.get("to")
            if target not in seen and find(props, target) is not None:
                seen.add(target)
                todo.append(target)
    return [n for n in names(props) if n not in seen]


def events(props: dict) -> set[str]:
    """Événements attendus par les transitions (tests ``event``)."""
    found: set[str] = set()

    def walk(c: Any) -> None:
        if isinstance(c, list):
            for x in c:
                walk(x)
        elif isinstance(c, dict):
            if c.get("check") == "event" and isinstance(c.get("event"), str):
                found.add(c["event"])
            for key in ("not", "all", "any", "if"):
                if key in c and not isinstance(c[key], str):
                    walk(c[key])

    for state in states(props):
        for t in transitions(state):
            walk(t.get("when"))
    return found


def validate(props: dict) -> list[str]:
    """Problèmes des états (liste vide : tout va bien)."""
    problems: list[str] = []
    all_names = names(props)
    for name in sorted({n for n in all_names if all_names.count(n) > 1}):
        problems.append(f"deux états s'appellent « {name} »")
    if "" in all_names:
        problems.append("un état n'a pas de nom")
    wanted = props.get("start")
    if wanted and all_names and wanted not in all_names:
        problems.append(f"état de départ inconnu « {wanted} »")
    for state in states(props):
        where = f"état « {state.get('name', '')} »"
        if state.get("behaviour", "idle") not in BEHAVIOURS:
            problems.append(f"{where} : comportement inconnu « {state.get('behaviour')} »")
        for key in ("enter", "exit"):
            problems += [f"{where}, {key} : {p}" for p in fmt.validate(state.get(key))]
        for i, t in enumerate(transitions(state), 1):
            if t.get("to") not in all_names:
                problems.append(f"{where}, transition {i} : état inconnu « {t.get('to')} »")
            if "when" in t:
                problems += [f"{where}, transition {i} : {p}"
                             for p in fmt.validate_condition(t["when"])]
    return problems
