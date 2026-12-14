"""LogicManager : les graphes de nœuds (``logic/*.graph``) branchés sur le jeu.

Un graphe (voir :mod:`orvyx.core.graph`) se branche de deux façons :

- **sur une entité de la scène**, par un composant ``Logic`` (réglage
  ``graph``) : l'entité est le ``"self"`` de ses actions. Ses événements :

  - ``start`` : la scène vient d'être chargée ;
  - ``pressed:dash``, ``held:dash``, ``released:dash`` : l'action d'entrée
    ``dash`` (voir :mod:`orvyx.core.controls`) vient d'être appuyée, est
    tenue (à chaque image), vient d'être relâchée ;
  - ``enter:Porte``, ``exit:Porte`` : le joueur entre dans la zone de carte
    nommée « Porte », en sort ;

- **sur une zone de carte**, par sa propriété ``graphe`` (ou ``graph``) : un
  fichier ``.graph``, dont les événements ``enter`` et ``exit`` remplacent
  ou complètent ``action`` et ``action_sortie``.

Les actions passent par l':class:`~orvyx.runtime.managers.actions.ActionRunner`
(action ``graph``). Pendant un dialogue ou une pause, les entrées ne
déclenchent rien.

Quand le jeu est lancé par l'éditeur (fichier d'état), :meth:`status` dit
quels nœuds viennent de s'exécuter : LogicEd les allume.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from orvyx.core import graph as graph_format
from orvyx.core.scene import EntityData
from orvyx.runtime.managers.actions import player_crossing
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.physics import map_properties

log = logging.getLogger(__name__)

#: Propriétés d'une zone de carte qui nomment un graphe.
GRAPH_KEYS = ("graphe", "graph")
#: Composant qui branche un graphe sur une entité.
COMPONENT = "Logic"
#: Nœuds gardés au plus, par graphe, entre deux écritures de l'état.
MAX_TRACED = 64


@dataclass
class Attached:
    """Un graphe branché sur une entité de la scène.

    Attributes:
        entity: l'entité qui porte le composant ``Logic`` (``"self"``).
        path: le graphe, relatif au projet.
        inputs: événements d'entrée : ``(sorte, action d'entrée, événement)``.
    """

    entity: EntityData
    path: str
    inputs: list[tuple[str, str, str]]


class LogicManager(Manager):
    """Déclenche les événements des graphes : entrées, zones, scène.

    Événements : écoute ``"scene.loaded"``, ``"trigger.enter"`` /
    ``"trigger.exit"``, ``"entity.removed"`` et ``"graph.node"`` (nœud
    exécuté, publié par l'ActionRunner).

    Attributes:
        attached: graphes branchés sur les entités de la scène courante.
    """

    name = "logic"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.attached: list[Attached] = []
        self._traced: dict[str, list[str]] = {}
        self._runs: dict[str, int] = {}

    def setup(self) -> None:
        """Écoute la scène, les zones et les nœuds exécutés."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("trigger.enter", lambda zone, other: self._zone(zone, other, "enter"))
        events.subscribe("trigger.exit", lambda zone, other: self._zone(zone, other, "exit"))
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("entity.added", self._on_added)
        events.subscribe("graph.node", self._on_node)

    # --- scène ------------------------------------------------------------

    def _on_scene_loaded(self, scene) -> None:
        self.attached = []
        for entity in scene.all_entities():
            self._attach(entity)
        for attached in list(self.attached):
            self._fire(attached, graph_format.DEFAULT_EVENT)

    def _attach(self, entity: EntityData) -> Attached | None:
        """Branche le graphe du composant ``Logic`` de ``entity`` (``None`` : pas de graphe)."""
        component = entity.get_component(COMPONENT)
        path = str(component.props.get("graph") or "").strip() if component else ""
        if not path or any(a.entity is entity for a in self.attached):
            return None
        events = self._events(path, f"entité {entity.name}")
        if events is None:
            return None
        inputs = []
        for name in events:
            kind, action = graph_format.split_event(name)
            if kind in graph_format.INPUT_EVENTS and action:
                inputs.append((kind, action, name))
        attached = Attached(entity, path, inputs)
        self.attached.append(attached)
        return attached

    def _on_added(self, entity: EntityData) -> None:
        """Une entité arrivée en cours de jeu : son graphe démarre tout de suite."""
        attached = self._attach(entity)
        if attached is not None:
            self._fire(attached, graph_format.DEFAULT_EVENT)

    def _on_removed(self, entity: EntityData) -> None:
        self.attached = [a for a in self.attached if a.entity is not entity]

    def _events(self, path: str, source: str) -> dict[str, list] | None:
        try:
            return self.engine.actions.graph_events(path)
        except (OSError, ValueError) as e:
            log.warning("Graphe (%s) : %s illisible : %s", source, path, e)
            return None

    def _fire(self, attached: Attached, event: str) -> None:
        """Exécute l'événement ``event`` du graphe, s'il l'a."""
        events = self._events(attached.path, f"entité {attached.entity.name}")
        if events is not None and event in events:
            self.engine.actions.run({"action": "graph", "path": attached.path, "event": event},
                                    entity=attached.entity,
                                    source=f"graphe {attached.path}, {event}")

    # --- entrées ----------------------------------------------------------

    def update(self, dt: float) -> None:
        """Déclenche les événements d'entrée des graphes branchés."""
        if not self.attached:
            return
        dialog = getattr(self.engine, "dialog", None)
        if dialog is not None and dialog.active:
            return
        source = self.engine.input
        tests = {"pressed": source.pressed, "held": source.is_down, "released": source.released}
        for attached in list(self.attached):
            for kind, action, event in attached.inputs:
                if tests[kind](action):
                    self._fire(attached, event)

    # --- zones ------------------------------------------------------------

    def _zone(self, zone, other, kind: str) -> None:
        if not player_crossing(self.engine, other):
            return
        props = map_properties(zone.properties)
        path = next((str(props[k]).strip() for k in GRAPH_KEYS if props.get(k)), "")
        if path:
            events = self._events(path, f"zone {zone.name}")
            if events is not None and kind in events:
                self.engine.actions.run({"action": "graph", "path": path, "event": kind},
                                        source=f"zone {zone.name}, graphe {path}")
        if zone.name:
            event = graph_format.join_event(kind, zone.name)
            for attached in list(self.attached):
                self._fire(attached, event)

    # --- état pour l'éditeur ----------------------------------------------

    def _on_node(self, graph: str, node: str) -> None:
        nodes = self._traced.setdefault(str(graph), [])
        if node not in nodes:
            nodes.append(str(node))
            del nodes[:-MAX_TRACED]
        self._runs[graph] = self._runs.get(graph, 0) + 1

    def status(self) -> dict:
        """Nœuds exécutés depuis le dernier appel : ``{"logic": {graphe:
        {"nodes": [id…], "runs": total}}}`` ; l'appel les oublie (voir
        :meth:`~orvyx.runtime.engine.Engine.status`)."""
        traced, self._traced = self._traced, {}
        return {"logic": {graph: {"nodes": nodes, "runs": self._runs.get(graph, 0)}
                          for graph, nodes in traced.items()}}
