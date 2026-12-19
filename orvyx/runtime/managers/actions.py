"""ActionRunner : exécute les actions et teste les conditions sans script.

Le format est décrit dans :mod:`orvyx.runtime.actions`. Les zones de carte,
les dialogues, les menus et l'IA s'en servent de la même façon ; un script
aussi (``self.run([...])``).

**Zones de carte** : une zone avec la propriété ``action`` (une action ou une
liste, en JSON) l'exécute quand le joueur y entre ; ``action_sortie`` quand
il en sort. Par exemple, une porte :

.. code-block:: json

    {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}

Une action inconnue, ou qui échoue, est écrite dans le journal (avec la zone
ou l'entité d'où elle vient) ; les suivantes s'exécutent quand même.
"""

from __future__ import annotations

import copy
import logging
import math
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from orvyx.core import graph as graph_format
from orvyx.core.scene import EntityData
from orvyx.runtime import actions as fmt
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.camera import DEFAULT_SHAKE
from orvyx.runtime.managers.transition import fade_spec
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Propriétés d'une zone : actions à l'entrée, à la sortie.
ENTER_KEYS = ("action", "actions")
EXIT_KEYS = ("action_sortie", "exit_action")

#: Une action : reçoit le runner, l'action (dict) et le contexte ; rend
#: ``False`` si elle n'a pas pu se faire.
ActionHandler = Callable[["ActionRunner", dict, "Context"], bool | None]
#: Un test du moteur (``{"check": …}``) : rend vrai ou faux.
CheckHandler = Callable[["ActionRunner", dict, "Context"], bool]


@dataclass
class Context:
    """D'où viennent les actions : l'entité qui les porte (``"self"``), la zone…

    Attributes:
        entity: entité d'où vient l'action (``None`` : une zone, un menu).
        source: description pour le journal (« zone Porte »).
    """

    entity: EntityData | None = None
    source: str = ""


#: Profondeur maximale d'actions imbriquées (branches, graphes appelés).
MAX_DEPTH = 64


class _Waiting:
    """Actions mises de côté par ``wait`` : la pile à reprendre et son contexte."""

    def __init__(self, seconds: float, frames: list[list], context: Context) -> None:
        self.remaining = seconds
        self.frames = frames
        self.context = context

    def tick(self, dt: float) -> bool:
        """Avance de ``dt`` ; vrai si l'attente est finie."""
        self.remaining -= dt
        return self.remaining <= 0


#: Mémoire d'entité où ``move`` (avec ``keep``) garde la position.
KEPT_POSITION = "_position"


class ActionRunner(Manager):
    """Actions et conditions sans script.

    Événements : écoute ``"trigger.enter"`` / ``"trigger.exit"`` (zones avec
    ``action`` / ``action_sortie``) ; publie ``"var.changed"`` (nom, valeur,
    entité ou ``None``) quand une action change une variable.
    """

    name = "actions"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._actions: dict[str, ActionHandler] = dict(_BUILTIN_ACTIONS)
        self._checks: dict[str, CheckHandler] = dict(_BUILTIN_CHECKS)
        self._waiting: list[_Waiting] = []
        self._graphs: dict[Path, tuple[int, dict[str, list]]] = {}

    def setup(self) -> None:
        """Écoute les zones et les scènes."""
        events = self.engine.events
        events.subscribe("trigger.enter", lambda zone, other: self._zone(zone, other, ENTER_KEYS))
        events.subscribe("trigger.exit", lambda zone, other: self._zone(zone, other, EXIT_KEYS))
        events.subscribe("scene.loaded", self._on_scene_loaded)

    def _on_scene_loaded(self, scene) -> None:
        """Remet en place les entités déplacées par ``move`` avec ``keep``."""
        scripts = getattr(self.engine, "scripts", None)
        if scripts is None:
            return
        for entity in scene.all_entities():
            state = scripts.existing_state(entity)
            kept = state.get(KEPT_POSITION) if state else None
            if isinstance(kept, (list, tuple)) and len(kept) == 2:
                translate(entity, float(kept[0]) - entity.x, float(kept[1]) - entity.y)

    # --- API --------------------------------------------------------------

    def register(self, name: str, handler: ActionHandler) -> None:
        """Ajoute (ou remplace) l'action ``name``."""
        self._actions[name] = handler

    def register_check(self, name: str, handler: CheckHandler) -> None:
        """Ajoute (ou remplace) le test ``name`` des conditions."""
        self._checks[name] = handler

    @property
    def known(self) -> list[str]:
        """Noms des actions connues."""
        return sorted(self._actions)

    def run(self, actions: Any, *, entity: EntityData | None = None, source: str = "") -> bool:
        """Exécute une action ou une liste d'actions, dans l'ordre.

        Args:
            actions: action (dict), liste, ou texte JSON.
            entity: entité qui porte les actions (``"self"``, orateur d'un dialogue).
            source: d'où elles viennent, pour le journal.

        Returns:
            ``True`` si toutes se sont faites (une condition fausse n'est pas un échec).
        """
        context = Context(entity, source or (f"entité {entity.name}" if entity else ""))
        try:
            actions = fmt.parse(actions)
        except ValueError as e:
            self._warn(context, str(e))
            return False
        return self._execute([list(fmt.as_list(actions))], context)

    def test(self, condition: Any, *, entity: EntityData | None = None, source: str = "") -> bool:
        """Évalue une condition (voir :mod:`orvyx.runtime.actions`) ; une condition
        invalide est fausse (et signalée)."""
        context = Context(entity, source or (f"entité {entity.name}" if entity else ""))
        try:
            return self._test(fmt.parse(condition), context)
        except Exception as e:  # noqa: BLE001 — une condition cassée ne doit pas arrêter le jeu
            self._warn(context, f"condition {condition!r} : {e}")
            return False

    def get(self, var: str, entity: str | EntityData | None = None,
            context: Context | None = None) -> Any:
        """Valeur d'une variable de la partie, ou de l'entité ``entity`` (``None`` si absente)."""
        return self._memory(entity, context or Context()).get(var)

    def set(self, var: str, value: Any, entity: str | EntityData | None = None,
            context: Context | None = None) -> None:
        """Change une variable de la partie, ou de l'entité ``entity``, et publie ``"var.changed"``."""
        context = context or Context()
        memory = self._memory(entity, context)
        memory[var] = value
        target = self._entity(entity, context) if entity is not None else None
        self.engine.events.emit("var.changed", var, value, target)

    # --- exécution --------------------------------------------------------

    def _execute(self, frames: list[list], context: Context) -> bool:
        """Exécute une pile de listes d'actions (la dernière d'abord).

        Un embranchement empile sa branche ; ``graph`` empile les actions du
        graphe ; ``wait`` met la pile de côté et rend la main : :meth:`update`
        la reprend une fois le temps écoulé.
        """
        ok = True
        while frames:
            top = frames[-1]
            if not top:
                frames.pop()
                continue
            action = top.pop(0)
            if not isinstance(action, dict):
                self._warn(context, f"action invalide : {action!r}")
                ok = False
                continue
            if graph_format.TRACE_KEY in action:
                self.engine.events.emit("graph.node", action.get(graph_format.GRAPH_KEY, ""),
                                        action[graph_format.TRACE_KEY])
                if graph_format.is_mark(action):
                    continue
            if "if" in action and not self.test(action["if"], entity=context.entity,
                                                source=context.source):
                frames.append(list(fmt.as_list(action.get("else"))))
                continue
            name = action.get("action")
            if name is None:
                if "if" not in action:
                    self._warn(context, f"clé « action » manquante : {action!r}")
                    ok = False
                else:
                    frames.append(list(fmt.as_list(action.get("then"))))
                continue
            if name in _FLOW_ACTIONS and self._actions.get(name) is _FLOW_ACTIONS[name]:
                if len(frames) > MAX_DEPTH:
                    self._warn(context, f"trop d'actions imbriquées (graphe qui s'appelle "
                                        f"lui-même ?) : « {name} » ignorée")
                    ok = False
                    continue
                if name == "graph":
                    actions = self._graph_actions(action, context)
                    if actions is None:
                        ok = False
                    else:
                        frames.append(actions)
                    continue
                seconds = action.get("seconds")
                if not isinstance(seconds, (int, float)) or isinstance(seconds, bool) \
                        or seconds < 0:
                    self._warn(context, f"wait : durée invalide {seconds!r}")
                    ok = False
                    continue
                if any(frames):
                    self._waiting.append(_Waiting(float(seconds), frames, context))
                return ok
            handler = self._actions.get(name)
            if handler is None:
                self._warn(context, f"action inconnue « {name} »")
                ok = False
                continue
            try:
                ok = handler(self, action, context) is not False and ok
            except Exception as e:  # noqa: BLE001 — une action cassée ne doit pas arrêter le jeu
                self._warn(context, f"action « {name} » : {type(e).__name__}: {e}")
                ok = False
        return ok

    def update(self, dt: float) -> None:
        """Reprend les actions dont l'attente (``wait``) est finie ; le temps
        s'arrête quand le jeu est en pause."""
        if not self._waiting or self.engine.paused:
            return
        due, still = [], []
        for waiting in self._waiting:
            (due if waiting.tick(dt) else still).append(waiting)
        self._waiting = still
        for waiting in due:
            self._execute(waiting.frames, waiting.context)

    @property
    def waiting(self) -> int:
        """Nombre de suites d'actions en attente (``wait``)."""
        return len(self._waiting)

    @property
    def tracing(self) -> bool:
        """Les graphes disent-ils quel nœud s'exécute (événement ``"graph.node"``) ?
        Oui quand le jeu est lancé par l'éditeur (fichier d'état)."""
        return getattr(self.engine, "status_file", None) is not None

    def graph_events(self, path: str | Path) -> dict[str, list]:
        """Actions de chaque événement du graphe ``path`` (relatif au projet), relu
        seulement s'il a changé ; ne pas modifier le résultat.

        Raises:
            OSError: fichier illisible.
            ValueError: pas un graphe.
        """
        path = Path(str(path))
        root = Path(self.engine.project.root)
        if not path.is_absolute():
            path = root / path
        stamp = path.stat().st_mtime_ns
        cached = self._graphs.get(path)
        if cached is None or cached[0] != stamp:
            graph = graph_format.read(path.read_text(encoding="utf-8"))
            events = graph_format.translate(graph, trace=self.tracing)
            if self.tracing:
                try:
                    name = path.resolve().relative_to(root.resolve()).as_posix()
                except ValueError:
                    name = path.as_posix()
                for actions in events.values():
                    _tag(actions, name)
            cached = (stamp, events)
            self._graphs[path] = cached
        return cached[1]

    def _graph_actions(self, action: dict, context: Context) -> list | None:
        """Actions de l'événement d'un graphe (``None`` : graphe illisible)."""
        event = str(action.get("event") or graph_format.DEFAULT_EVENT)
        try:
            events = self.graph_events(str(action.get("path", "")))
        except (OSError, ValueError) as e:
            self._warn(context, f"graph : {action.get('path')} illisible : {e}")
            return None
        if event not in events:
            self._warn(context, f"graph : pas d'événement « {event} » dans {action.get('path')}")
            return None
        return copy.deepcopy(events[event])

    def _test(self, condition: Any, context: Context) -> bool:
        def check(c: dict) -> bool:
            handler = self._checks.get(c["check"])
            if handler is None:
                raise ValueError(f"test inconnu « {c['check']} »")
            return bool(handler(self, c, context))
        return fmt.evaluate(condition, lambda var, entity: self.get(var, entity, context), check)

    # --- mémoire et entités -----------------------------------------------

    def _memory(self, entity: str | EntityData | None, context: Context) -> dict:
        scripts = self.engine.scripts
        if entity is None:
            return scripts.game
        target = self._entity(entity, context)
        if target is None:
            raise ValueError(f"entité introuvable : {entity}")
        return scripts.state_of(target)

    def _entity(self, entity: str | EntityData | None, context: Context) -> EntityData | None:
        """Entité nommée (``"self"`` : celle du contexte, ``"player"`` : le joueur)."""
        if isinstance(entity, EntityData):
            return entity
        if entity in (None, "", "self"):
            return context.entity
        if entity in ("player", "joueur"):
            actor = self.engine.entities.player if hasattr(self.engine, "entities") else None
            return actor.entity if actor is not None else None
        scene = self.engine.scene
        if scene is None:
            return None
        return next((e for e in scene.all_entities() if e.name == entity), None)

    def _require_entity(self, entity: Any, context: Context) -> EntityData:
        target = self._entity(entity, context)
        if target is None:
            raise ValueError(f"entité introuvable : {entity or 'self'}")
        return target

    def _warn(self, context: Context, message: str) -> None:
        where = f" ({context.source})" if context.source else ""
        log.warning("Action%s : %s", where, message)

    def _zone(self, zone, other, keys: tuple[str, ...]) -> None:
        if not player_crossing(self.engine, other):
            return
        props = map_properties(zone.properties)
        actions = next((props[k] for k in keys if props.get(k)), None)
        if actions is not None:
            self.run(actions, source=f"zone {zone.name}")


def player_crossing(engine, other) -> bool:
    """Le corps ``other`` qui entre dans une zone (ou en sort) est-il le joueur,
    hors arrivée sur une porte (pas d'aller-retour) ?"""
    if other.entity is None or not roles.is_player(other.entity):
        return False
    level = getattr(engine, "level", None)
    return level is None or not level.arriving


def _tag(actions: Any, graph: str) -> None:
    """Ajoute le graphe (:data:`~orvyx.core.graph.GRAPH_KEY`) aux actions tracées."""
    if isinstance(actions, dict):
        if graph_format.TRACE_KEY in actions:
            actions[graph_format.GRAPH_KEY] = graph
        for key in ("then", "else"):
            _tag(actions.get(key), graph)
    elif isinstance(actions, list):
        for action in actions:
            _tag(action, graph)


# --- actions du moteur -------------------------------------------------------------------

def _set(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.set(a["var"], a.get("value", True), a.get("entity"), c)


def _add(runner: ActionRunner, a: dict, c: Context) -> None:
    old = runner.get(a["var"], a.get("entity"), c) or 0
    runner.set(a["var"], old + a.get("value", 1), a.get("entity"), c)


def _toggle(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.set(a["var"], not runner.get(a["var"], a.get("entity"), c), a.get("entity"), c)


def _remove(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity"), c)
    if roles.is_player(entity):
        raise ValueError("le joueur ne peut pas être retiré")
    return runner.engine.remove_entity(entity)


def _camera_shake(runner: ActionRunner, a: dict, c: Context) -> None:
    intensity, duration = DEFAULT_SHAKE
    runner.engine.camera.shake(float(a.get("intensity", intensity)),
                               float(a.get("duration", duration)))


def _goto(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.engine.level.goto(a["scene"], a.get("spawn", ""),
                             fade=fade_spec(a.get("fade"), a.get("fade_color"),
                                            a.get("fade_style")))


def _sound(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.engine.sound.play(a["path"], float(a.get("volume", 1.0)))


def _dialog(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._entity(a.get("entity"), c)
    speaker = a.get("speaker", entity.name if entity is not None else "")
    return runner.engine.dialog.start(a["key"], speaker, entity)


def _open_menu(runner: ActionRunner, a: dict, c: Context) -> bool:
    try:
        runner.engine.screens.open_menu(str(a["menu"]))
    except KeyError:
        raise ValueError(f"menu inconnu « {a['menu']} »") from None
    return True


def _new_game(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.screens.new_game()
    return True


def _continue(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.screens.continue_game()


def _give(runner: ActionRunner, a: dict, c: Context) -> bool:
    inventory = runner.engine.inventory
    if a["item"] not in inventory.items:
        raise ValueError(f"objet inconnu : {a['item']}")
    inventory.give(a["item"], int(a.get("count", 1)))
    return True                       # déjà là (objet unique) : ce n'est pas une erreur


def _take(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.inventory.take(a["item"], int(a.get("count", 1)))


def _use_item(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.inventory.use(a["item"])


def _buy(runner: ActionRunner, a: dict, c: Context) -> bool:
    price = a.get("price")
    return runner.engine.inventory.buy(a["item"], None if price is None else int(price),
                                       int(a.get("count", 1)))


def _sell(runner: ActionRunner, a: dict, c: Context) -> bool:
    price = a.get("price")
    return runner.engine.inventory.sell(a["item"], None if price is None else int(price))


def _shop(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.screens.open_shop(a)
    return True


def _quest(runner: ActionRunner, a: dict):
    quests = runner.engine.quests
    if a["quest"] not in quests.quests:
        raise ValueError(f"quête inconnue : {a['quest']}")
    return quests


def _quest_start(runner: ActionRunner, a: dict, c: Context) -> bool:
    _quest(runner, a).start(a["quest"])
    return True                       # déjà commencée : ce n'est pas une erreur


def _quest_step(runner: ActionRunner, a: dict, c: Context) -> bool:
    _quest(runner, a).step(a["quest"], None if a.get("step") is None else int(a["step"]))
    return True


def _quest_done(runner: ActionRunner, a: dict, c: Context) -> bool:
    _quest(runner, a).done(a["quest"])
    return True


def _load_game(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.screens.continue_game(a.get("slot"))


def _restart(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.screens.restart()


def _respawn(runner: ActionRunner, a: dict, c: Context) -> bool:
    checkpoints = getattr(runner.engine, "checkpoints", None)
    return checkpoints is not None and checkpoints.respawn()


def _close_menu(runner: ActionRunner, a: dict, c: Context) -> bool:
    screens = runner.engine.screens
    if a.get("all"):
        screens.reset()
        return True
    return screens.pop() is not None


def _move(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a["entity"], c)
    if "to" in a:
        point = runner.engine.level.spawn_point(a["to"])
        if point is None:
            raise ValueError(f"objet de carte introuvable : {a['to']}")
        x, y = point
    else:
        x = float(a.get("x", entity.x)) + float(a.get("dx", 0))
        y = float(a.get("y", entity.y)) + float(a.get("dy", 0))
    translate(entity, x - entity.x, y - entity.y)
    if a.get("keep"):                         # gardée d'une visite (et d'une sauvegarde) à l'autre
        runner.engine.scripts.state_of(entity)[KEPT_POSITION] = [x, y]
    return True


def _weather(runner: ActionRunner, a: dict, c: Context) -> bool:
    effect = a["effect"]
    if effect in ("", "none", "aucune", "aucun"):
        effect = None
    kwargs = {k: float(a[k]) for k in ("intensity", "fade") if k in a}
    return runner.engine.weather.set(effect, **kwargs)


def _save(runner: ActionRunner, a: dict, c: Context) -> bool:
    saves = runner.engine.saves
    return saves.save(a["slot"]) if "slot" in a else saves.save()


def _quit(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.engine.quit()


def _call(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a["entity"], c)
    method = a["method"]
    if method.startswith("_"):
        raise ValueError(f"méthode privée : {method}")
    behaviours = [b for b in runner.engine.scripts.of(entity) if callable(getattr(b, method, None))]
    if not behaviours:
        raise ValueError(f"aucun script de {entity.name} n'a de méthode {method}")
    args = a.get("args", [])
    for behaviour in behaviours:
        getattr(behaviour, method)(*(args if isinstance(args, list) else [args]))
    return True


def _life_target(runner: ActionRunner, a: dict, c: Context) -> EntityData:
    """Entité de ``damage`` / ``heal`` : le joueur par défaut."""
    entity = runner._require_entity(a.get("entity") or "player", c)
    if not entity.has_component("Health"):
        raise ValueError(f"{entity.name} n'a pas de composant Health")
    return entity


def _damage(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.health.hit(_life_target(runner, a, c), int(a.get("amount", 1)), c.entity)
    return True                    # invulnérable : rien, mais ce n'est pas une erreur


def _heal(runner: ActionRunner, a: dict, c: Context) -> bool:
    amount = a.get("amount")
    runner.engine.health.heal(_life_target(runner, a, c), None if amount is None else int(amount))
    return True


#: ``boost`` : multiplicateur et durée par défaut.
DEFAULT_BOOST = (2.0, 0.3)


def _boost(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity") or "player", c)
    factor, duration = DEFAULT_BOOST
    if not runner.engine.entities.boost(entity, float(a.get("factor", factor)),
                                        float(a.get("duration", duration))):
        raise ValueError(f"{entity.name} n'est pas piloté par le joueur")
    return True


def _fire(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity") or "self", c)
    if not entity.has_component("Shooter"):
        raise ValueError(f"{entity.name} n'a pas de composant Shooter")
    return runner.engine.projectiles.fire(entity) > 0


def _shooter(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity") or "player", c)
    changes = {k: v for k, v in a.items() if k in fmt.SHOOTER_KEYS}
    if not runner.engine.projectiles.set_shooter(entity, **changes):
        raise ValueError(f"réglage de tir inconnu : {sorted(changes)}")
    return True


def _scroll(runner: ActionRunner, a: dict, c: Context) -> None:
    runner.engine.camera.set_scroll(float(a.get("x", 0.0)), float(a.get("y", 0.0)))


def _spawn(runner: ActionRunner, a: dict, c: Context) -> bool:
    at = str(a.get("at") or "")
    x, y = float(a.get("x", 0.0) or 0.0), float(a.get("y", 0.0) or 0.0)
    world = getattr(runner.engine, "world", None)
    found = world.find_object(at) if (at and world is not None) else None
    if found is not None:
        ox, oy = found[0].object_center(found[1])
        x, y = ox + x, oy + y
    elif at or c.entity is not None:
        where = runner._require_entity(at or "self", c)
        x, y = where.x + x, where.y + y
    return runner.engine.spawns.spawn(str(a["prefab"]), x, y, name=str(a.get("name") or "")) \
        is not None


def _spawner(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity") or "self", c)
    if not entity.has_component("Spawner"):
        raise ValueError(f"{entity.name} n'a pas de composant Spawner")
    run = a.get("run", True)
    if run == "restart":
        return runner.engine.spawns.start(entity, restart=True)
    if run in (False, "false", "stop", 0):
        return runner.engine.spawns.stop(entity)
    return runner.engine.spawns.start(entity)


def _race(runner: ActionRunner, a: dict, c: Context) -> bool:
    if a.get("run", True) in (False, "false", "stop", 0):
        runner.engine.race.stop()
        return True
    return runner.engine.race.start()


def _effect_target(runner: ActionRunner, a: dict, c: Context) -> EntityData:
    return runner._require_entity(a.get("entity") or "player", c)


def _effect(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = _effect_target(runner, a, c)
    strength = a.get("strength")
    return runner.engine.effects.apply(entity, str(a["kind"]), float(a.get("duration", 3.0)),
                                       None if strength is None else float(strength))


def _cure(runner: ActionRunner, a: dict, c: Context) -> bool:
    kind = str(a.get("kind") or "") or None
    if kind is not None and kind not in fmt.EFFECTS:
        raise ValueError(f"effet inconnu : {kind}")
    runner.engine.effects.cure(_effect_target(runner, a, c), kind)
    return True


def _check_has_effect(runner: ActionRunner, cond: dict, c: Context) -> bool:
    entity = runner._require_entity(cond.get("entity") or "player", c)
    return runner.engine.effects.has(entity, str(cond.get("kind") or "") or None)


def _score(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.score.add(int(a["points"]))
    return True


def _record_score(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.score.record(str(a.get("board") or "main"))
    return True


def _send_units(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.units.send_units(str(a["to"]), int(a.get("camp", 2)))


def _difficulty(runner: ActionRunner, a: dict, c: Context) -> bool:
    strategy = getattr(runner.engine, "strategy", None)
    return strategy is not None and strategy.set_difficulty(str(a["level"]))


def _rumble(runner: ActionRunner, a: dict, c: Context) -> bool:
    runner.engine.input.rumble(float(a.get("strength", 1.0)), float(a.get("duration", 0.5)))
    return True                    # sans manette : rien, mais ce n'est pas une erreur


def _wave(runner: ActionRunner, a: dict, c: Context) -> bool:
    return runner.engine.spawns.next_wave()


def _build(runner: ActionRunner, a: dict, c: Context) -> bool:
    spot = runner._require_entity(a.get("entity") or "self", c)
    if not spot.has_component("BuildSpot"):
        raise ValueError(f"{spot.name} n'est pas un emplacement de tour (BuildSpot)")
    return runner.engine.towers.build(spot, str(a["prefab"]), free=bool(a.get("free"))) is not None


def _upgrade_tower(runner: ActionRunner, a: dict, c: Context) -> bool:
    tower = runner._require_entity(a.get("entity") or "self", c)
    return runner.engine.towers.upgrade(tower) is not None


def _sell_tower(runner: ActionRunner, a: dict, c: Context) -> bool:
    tower = runner._require_entity(a.get("entity") or "self", c)
    return runner.engine.towers.sell(tower) is not None


def _attack(runner: ActionRunner, a: dict, c: Context) -> bool:
    entity = runner._require_entity(a.get("entity") or "self", c)
    if not entity.has_component("Attack"):
        raise ValueError(f"{entity.name} n'a pas de composant Attack")
    facing = str(a.get("facing") or "") or None
    if facing is not None and facing not in ("left", "right", "up", "down"):
        raise ValueError(f"direction inconnue : {facing}")
    runner.engine.health.attack(entity, facing)
    return True                    # en recharge : rien, mais ce n'est pas une erreur


def _emit(runner: ActionRunner, a: dict, c: Context) -> None:
    args = a.get("args", [])
    runner.engine.events.emit(a["event"], *(args if isinstance(args, list) else [args]))


def _flow_only(runner: ActionRunner, a: dict, c: Context) -> bool:
    """``wait`` et ``graph`` sont traités par :meth:`ActionRunner._execute`."""
    return True


#: Actions qui changent le déroulement (traitées par l'exécution elle-même).
_FLOW_ACTIONS: dict[str, ActionHandler] = {"wait": _flow_only, "graph": _flow_only}

_BUILTIN_ACTIONS: dict[str, ActionHandler] = {
    **_FLOW_ACTIONS,
    "set": _set, "add": _add, "toggle": _toggle, "goto": _goto, "camera_shake": _camera_shake, "remove": _remove, "sound": _sound,
    "dialog": _dialog, "open_menu": _open_menu, "close_menu": _close_menu, "move": _move,
    "weather": _weather, "save": _save, "quit": _quit, "call": _call, "emit": _emit,
    "new_game": _new_game, "continue": _continue, "damage": _damage, "heal": _heal,
    "load_game": _load_game, "restart": _restart, "respawn": _respawn, "boost": _boost,
    "attack": _attack, "fire": _fire, "shooter": _shooter, "scroll": _scroll,
    "spawn": _spawn, "spawner": _spawner, "wave": _wave, "race": _race, "rumble": _rumble,
    "effect": _effect, "cure": _cure,
    "score": _score, "record_score": _record_score,
    "build": _build, "upgrade_tower": _upgrade_tower, "sell_tower": _sell_tower,
    "send_units": _send_units, "difficulty": _difficulty,
    "give": _give, "take": _take, "use_item": _use_item,
    "buy": _buy, "sell": _sell, "shop": _shop,
    "quest_start": _quest_start, "quest_step": _quest_step, "quest_done": _quest_done,
}


# --- tests du moteur ---------------------------------------------------------------------

def _check_scene(runner: ActionRunner, cond: dict, c: Context) -> bool:
    current = runner.engine.scene_path
    if current is None:
        return False
    wanted = Path(cond["scene"])
    if not wanted.is_absolute():
        wanted = Path(runner.engine.project.root) / wanted
    return current.resolve() == wanted.resolve()


def _check_in_zone(runner: ActionRunner, cond: dict, c: Context) -> bool:
    entity = runner._entity(cond.get("entity", "player"), c)
    return entity is not None and runner.engine.collision.is_in_zone(entity, cond["zone"])


def _check_saved(runner: ActionRunner, cond: dict, c: Context) -> bool:
    saves = runner.engine.saves
    return saves.exists(cond["slot"]) if "slot" in cond else saves.exists()


def _check_title_screen(runner: ActionRunner, cond: dict, c: Context) -> bool:
    return bool(runner.engine.project.title_screen)


def _check_languages(runner: ActionRunner, cond: dict, c: Context) -> bool:
    language = getattr(runner.engine, "language", None)
    return language is not None and len(language.languages) > 1


def _player_distance(runner: ActionRunner, cond: dict, c: Context) -> float | None:
    entity = runner._entity(cond.get("entity"), c)
    player = runner._entity("player", c)
    if entity is None or player is None:
        return None
    return math.hypot(entity.x - player.x, entity.y - player.y)


def _check_player_near(runner: ActionRunner, cond: dict, c: Context) -> bool:
    distance = _player_distance(runner, cond, c)
    return distance is not None and distance <= float(cond["distance"])


def _check_player_far(runner: ActionRunner, cond: dict, c: Context) -> bool:
    distance = _player_distance(runner, cond, c)
    return distance is not None and distance > float(cond["distance"])


def _check_health_below(runner: ActionRunner, cond: dict, c: Context) -> bool:
    entity = runner._entity(cond.get("entity"), c)
    health = entity.get_component("Health") if entity is not None else None
    if health is None:
        return False
    maximum = max(1.0, float(health.props.get("maximum", 10)))
    current = float(health.props.get("current", maximum))
    return current / maximum * 100 < float(cond["percent"])


_BUILTIN_CHECKS: dict[str, CheckHandler] = {
    "scene": _check_scene, "in_zone": _check_in_zone, "saved": _check_saved,
    "title_screen": _check_title_screen, "languages": _check_languages,
    "controller": lambda runner, cond, c: bool(runner.engine.input.controllers),
    "has_effect": _check_has_effect,
    "has_scores": lambda runner, cond, c: bool(
        runner.engine.score.table(str(cond.get("board") or "main"))),
    "new_record": lambda runner, cond, c: bool(runner.engine.scripts.game.get("nouveau_record")),
    "player_near": _check_player_near, "player_far": _check_player_far,
    "health_below": _check_health_below,
    "waves_done": lambda runner, cond, c: runner.engine.spawns.all_waves_done(),
    "race_finished": lambda runner, cond, c: runner.engine.race.finished(),
    "camp_defeated": lambda runner, cond, c: runner.engine.units.is_defeated(
        int(cond.get("camp", 2))),
    "has_item": lambda runner, cond, c: runner.engine.inventory.has(
        cond["item"], int(cond.get("count", 1))),
    "quest_active": lambda runner, cond, c: runner.engine.quests.is_active(cond["quest"]),
    "quest_done": lambda runner, cond, c: runner.engine.quests.is_done(cond["quest"]),
}
