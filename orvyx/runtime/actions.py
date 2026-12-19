"""Actions et conditions sans script : le format de données commun.

Une **action** est un dictionnaire dont la clé ``"action"`` nomme ce qu'il
faut faire ; les autres clés sont ses réglages :

.. code-block:: json

    {"action": "set", "var": "vu_ancien", "value": true}
    {"action": "goto", "scene": "scenes/maison.scene", "spawn": "Entrée"}

Une liste d'actions s'exécute dans l'ordre. Une action peut porter une
condition (``"if"``) : elle n'est faite que si la condition est vraie, sinon
ce sont les actions de ``"else"`` qui le sont (s'il y en a). Un dictionnaire
sans ``"action"`` mais avec ``"if"`` est un embranchement :

.. code-block:: json

    {"if": "porte_ouverte", "then": [{"action": "goto", "scene": "scenes/maison.scene"}],
     "else": [{"action": "dialog", "key": "porte_fermee"}]}

Une **condition** est :

- un nom de variable de jeu : ``"vu_ancien"`` (vraie si la valeur l'est),
  ``"!vu_ancien"`` (vraie si elle ne l'est pas) ;
- un dictionnaire ``{"if": "pieces", "ge": 10}`` : comparaison avec
  ``eq``, ``ne``, ``lt``, ``le``, ``gt``, ``ge`` ou ``in`` (sans comparaison :
  la valeur est-elle vraie ?) ; ``"entity": "Coffre"`` lit la mémoire de
  cette entité au lieu de celle de la partie (``"self"`` : l'entité qui
  déclenche l'action) ;
- ``{"not": c}``, ``{"all": [c, …]}``, ``{"any": [c, …]}`` ;
- ``{"check": "scene", "scene": "scenes/maison.scene"}`` : un test du moteur
  (voir :data:`CHECKS`) ;
- une liste de conditions : toutes doivent être vraies ;
- ``true`` ou ``false``.

Les variables sont celles des scripts : ``self.game`` pour la partie,
``self.state`` pour une entité ; elles sont donc sauvegardées avec la partie.

Ce module ne fait que décrire et vérifier le format (les éditeurs s'en
servent pour proposer des listes) ; c'est
:class:`~orvyx.runtime.managers.actions.ActionRunner` qui exécute.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ActionSpec:
    """Description d'une action : ses réglages, pour vérifier et pour les éditeurs.

    Attributes:
        name: nom de l'action (valeur de la clé ``"action"``).
        required: réglages obligatoires.
        optional: réglages facultatifs.
        doc: explication courte (en anglais, texte source des éditeurs).
    """

    name: str
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    doc: str = ""
    #: Au moins un de ces réglages doit être présent (``move`` : ``x``, ``to`` ou ``dx``…).
    one_of: tuple[str, ...] = field(default=())


#: Réglages du composant ``Shooter`` que l'action ``shooter`` peut changer.
SHOOTER_KEYS: tuple[str, ...] = (
    "fire", "target", "amount", "bullet", "color", "size", "speed", "direction", "aim",
    "range", "priority",
    "count", "spread", "spin", "cooldown", "delay", "offset_x", "offset_y", "life",
    "walls", "trail", "splash", "vs_buildings", "effect", "sound")

#: Actions connues du moteur.
ACTIONS: dict[str, ActionSpec] = {spec.name: spec for spec in (
    ActionSpec("set", ("var",), ("value", "entity"),
               "Set a game variable (or an entity's with entity)"),
    ActionSpec("add", ("var",), ("value", "entity"),
               "Add a number to a variable (1 by default)"),
    ActionSpec("toggle", ("var",), ("entity",), "Switch a variable between true and false"),
    ActionSpec("goto", ("scene",), ("spawn", "fade", "fade_color", "fade_style"),
               "Go to a scene, at a map object named spawn (fade: seconds, 0 for none)"),
    ActionSpec("sound", ("path",), ("volume",), "Play a sound of the project"),
    ActionSpec("remove", (), ("entity",),
               "Remove an entity from the game for good (a picked-up item)"),
    ActionSpec("camera_shake", (), ("intensity", "duration"),
               "Shake the camera (intensity in pixels, duration in seconds)"),
    ActionSpec("dialog", ("key",), ("entity", "speaker"),
               "Open a dialogue of the language file"),
    ActionSpec("open_menu", ("menu",), (),
               "Open a menu: title, pause, options, or one of the project (menus/*.json)"),
    ActionSpec("close_menu", (), ("all",), "Close the menu on top (all: every menu)"),
    ActionSpec("move", ("entity",), ("x", "y", "to", "dx", "dy", "keep"),
               "Move an entity to x, y, to a map object (to), or by dx, dy; "
               "keep: it stays there when the scene is loaded again",
               one_of=("x", "y", "to", "dx", "dy")),
    ActionSpec("weather", ("effect",), ("intensity", "fade"),
               "Change the weather: snow, rain or none"),
    ActionSpec("save", (), ("slot",), "Save the game"),
    ActionSpec("quit", (), (), "Quit the game"),
    ActionSpec("call", ("entity", "method"), ("args",),
               "Call a method of the entity's scripts"),
    ActionSpec("emit", ("event",), ("args",), "Publish an engine event"),
    ActionSpec("damage", (), ("amount", "entity"),
               "Hurt the player (or entity) by amount points, 1 by default"),
    ActionSpec("heal", (), ("amount", "entity"),
               "Heal the player (or entity) by amount points, fully by default"),
    ActionSpec("new_game", (), (), "Start a new game (from the first scene)"),
    ActionSpec("continue", (), (), "Resume the saved game"),
    ActionSpec("load_game", (), ("slot",), "Load the saved game (defeat menu)"),
    ActionSpec("give", ("item",), ("count",), "Give items to the player (1 by default)"),
    ActionSpec("take", ("item",), ("count",),
               "Take items from the player (fails if there are not enough)"),
    ActionSpec("use_item", ("item",), (), "The player uses an item (its use actions)"),
    ActionSpec("quest_start", ("quest",), (), "Start a quest (announced on screen)"),
    ActionSpec("quest_step", ("quest",), ("step",),
               "Move a quest to its next step (or to step, from 0)"),
    ActionSpec("quest_done", ("quest",), (), "Complete a quest (announced on screen)"),
    ActionSpec("buy", ("item",), ("price", "count"),
               "Buy an item (its price by default); fails without enough money"),
    ActionSpec("sell", ("item",), ("price",), "Sell an item (half its price by default)"),
    ActionSpec("shop", ("items",), ("sell", "title"),
               "Open the shop: items (identifiers, or {item, price}); sell: the player can sell"),
    ActionSpec("restart", (), (), "Restart the current scene, the player healed"),
    ActionSpec("respawn", (), (), "Bring the player back to the last checkpoint"),
    ActionSpec("wait", ("seconds",), (),
               "Wait before the next actions (seconds; the game paused, time stops)"),
    ActionSpec("graph", ("path",), ("event",),
               "Run the actions of a logic graph (logic/*.graph) for an event (start by default)"),
    ActionSpec("attack", (), ("entity", "facing"),
               "Make the entity (self by default) attack with its Attack component, "
               "facing a direction (left, right, up, down; by default where it looks)"),
    ActionSpec("boost", (), ("factor", "duration", "entity"),
               "Speed up the player (or entity) for a moment: speed × factor (2 by default) "
               "for duration seconds (0.3 by default)"),
    ActionSpec("fire", (), ("entity",),
               "Make the entity (self by default) fire now with its Shooter component"),
    ActionSpec("shooter", (), ("entity", *SHOOTER_KEYS),
               "Change how the entity (the player by default) fires: any setting of the "
               "Shooter component (count, spread, cooldown…), a power-up"),
    ActionSpec("scroll", (), ("x", "y"),
               "Set the camera auto-scroll speed (pixels per second; 0 stops the view)"),
    ActionSpec("spawn", ("prefab",), ("at", "x", "y", "name"),
               "Make a copy of an entity template appear at a map object or an entity "
               "(self by default), moved by x and y"),
    ActionSpec("wave", (), (),
               "Start the next wave of spawners now (tower defense: call a wave early)"),
    ActionSpec("build", ("prefab",), ("entity", "free"),
               "Build a tower (entity template with a Tower component) on a tower spot "
               "(self by default), paying its price unless free"),
    ActionSpec("upgrade_tower", (), ("entity",),
               "Upgrade a built tower (self by default), paying the upgrade's price"),
    ActionSpec("sell_tower", (), ("entity",),
               "Sell a built tower (self by default): part of its cost comes back"),
    ActionSpec("race", (), ("run",),
               "Start (run true, by default: chronos at zero) or stop (false) the race of "
               "the scene (race gates)"),
    ActionSpec("effect", ("kind",), ("duration", "strength", "entity"),
               "Give an effect to the player (or entity) for duration seconds (3 by "
               "default): slow, haste, poison, regen or stun"),
    ActionSpec("cure", (), ("kind", "entity"),
               "Remove an effect from the player (or entity); all of them without kind"),
    ActionSpec("score", ("points",), (),
               "Add points to the score (score variable); negative points remove some"),
    ActionSpec("record_score", (), ("board",),
               "Enter the score in the high score table (board: main by default); done "
               "by itself when the defeat or victory menu opens"),
    ActionSpec("rumble", (), ("strength", "duration"),
               "Make the gamepads vibrate (strength 0 to 1, 1 by default; duration in "
               "seconds, 0.5 by default), unless the player turned vibrations off"),
    ActionSpec("send_units", ("to",), ("camp",),
               "Send the fighting units of a camp (2 by default) to a point of the map, "
               "attacking what they meet on the way (strategy game)"),
    ActionSpec("difficulty", ("level",), (),
               "Set the computer's level for this game and the next ones: easy, normal "
               "or hard (strategy game; before new_game, in a title menu)"),
    ActionSpec("spawner", (), ("entity", "run"),
               "Start (run true), stop (false) or restart (\"restart\") the entity's "
               "Spawner component (self by default)"),
)}

#: Effets passagers (voir :mod:`orvyx.runtime.managers.effects`).
EFFECTS = ("slow", "haste", "poison", "regen", "stun")

#: Comparaisons d'une condition sur une variable.
OPERATORS = ("eq", "ne", "lt", "le", "gt", "ge", "in")

#: Tests du moteur (``{"check": nom, …}``) : nom → réglages obligatoires.
CHECKS: dict[str, tuple[str, ...]] = {
    "scene": ("scene",),          # la scène courante est ce fichier
    "in_zone": ("zone",),         # l'entité (``entity``, par défaut le joueur) est dans la zone
    "saved": (),                  # une sauvegarde existe
    "has_item": ("item",),        # le joueur a l'objet (``count`` : au moins tant)
    "quest_active": ("quest",),   # la quête est en cours
    "quest_done": ("quest",),     # la quête est terminée
    "title_screen": (),           # le jeu a un menu titre
    "languages": (),              # le jeu propose plusieurs langues
    "controller": (),             # une manette est branchée
    "has_scores": (),             # la table des meilleurs scores (``board``) n'est pas vide
    "new_record": (),             # le dernier score enregistré bat la table
    "has_effect": (),             # l'entité (le joueur par défaut) a l'effet ``kind`` (un effet sans)
    "player_near": ("distance",), # le joueur est à moins de ``distance`` pixels de l'entité
    "player_far": ("distance",),  # … à plus de ``distance`` pixels
    "health_below": ("percent",), # la vie de l'entité est sous ``percent`` % de son maximum
    "waves_done": (),             # la dernière vague des générateurs est finie (tower defense)
    "race_finished": (),          # le joueur a passé l'arrivée de la course
    "camp_defeated": (),          # le camp ``camp`` (2 par défaut) n'a plus ni unité ni bâtiment
    # Tests d'une entité qui a un Brain à états (voir orvyx.runtime.brain) :
    "sees_player": (),            # le joueur est à portée de vue, sans mur entre eux
    "timer": ("seconds",),        # l'entité est dans son état depuis ``seconds`` secondes
    "event": ("event",),          # l'événement a été publié depuis l'entrée dans l'état
}

#: Clés réservées d'une action (en plus de ses réglages).
FLOW_KEYS = ("action", "if", "then", "else")


def parse(value: Any) -> Any:
    """Actions ou condition lues dans une propriété de carte ou un champ texte.

    Une chaîne qui commence par ``{`` ou ``[`` est lue comme du JSON ; les
    autres valeurs sont rendues telles quelles (un nom de variable reste un nom).

    Raises:
        ValueError: le JSON est invalide.
    """
    if isinstance(value, str):
        text = value.strip()
        if text[:1] in ("{", "["):
            try:
                return json.loads(text)
            except json.JSONDecodeError as e:
                raise ValueError(f"JSON invalide : {e}") from e
        return text
    return value


def as_list(actions: Any) -> list:
    """Une action seule ou une liste d'actions, en liste (``None`` : liste vide)."""
    if actions is None:
        return []
    return list(actions) if isinstance(actions, list) else [actions]


def validate(actions: Any) -> list[str]:
    """Problèmes d'une action ou d'une liste d'actions (liste vide : tout va bien).

    Sert aux éditeurs et au journal : une action inconnue n'empêche pas les
    autres de s'exécuter.
    """
    problems: list[str] = []
    for i, action in enumerate(as_list(actions), 1):
        where = f"action {i}"
        if not isinstance(action, dict):
            problems.append(f"{where} : un dictionnaire est attendu, pas {action!r}")
            continue
        if "if" in action:
            problems += [f"{where} : {p}" for p in validate_condition(action["if"])]
        for branch in ("then", "else"):
            if branch in action:
                problems += [f"{where}, {branch} : {p}" for p in validate(action[branch])]
        name = action.get("action")
        if name is None:
            if "if" not in action:
                problems.append(f"{where} : clé « action » manquante")
            continue
        spec = ACTIONS.get(name)
        if spec is None:
            problems.append(f"{where} : action inconnue « {name} »")
            continue
        missing = [k for k in spec.required if k not in action]
        if missing:
            problems.append(f"{where} ({name}) : réglage manquant : {', '.join(missing)}")
        if spec.one_of and not any(k in action for k in spec.one_of):
            problems.append(f"{where} ({name}) : il faut l'un de : {', '.join(spec.one_of)}")
        unknown = [k for k in action if k not in FLOW_KEYS
                   and k not in spec.required and k not in spec.optional]
        if unknown:
            problems.append(f"{where} ({name}) : réglage inconnu : {', '.join(unknown)}")
    return problems


def validate_condition(condition: Any) -> list[str]:
    """Problèmes d'une condition (liste vide : tout va bien)."""
    if isinstance(condition, bool):
        return []
    if isinstance(condition, str):
        return [] if condition.lstrip("!") else ["condition vide"]
    if isinstance(condition, list):
        return [p for c in condition for p in validate_condition(c)]
    if not isinstance(condition, dict):
        return [f"condition invalide : {condition!r}"]
    if "not" in condition:
        return validate_condition(condition["not"])
    for key in ("all", "any"):
        if key in condition:
            if not isinstance(condition[key], list):
                return [f"« {key} » attend une liste"]
            return validate_condition(condition[key])
    if "check" in condition:
        name = condition["check"]
        if name not in CHECKS:
            return [f"test inconnu « {name} »"]
        missing = [k for k in CHECKS[name] if k not in condition]
        return [f"test {name} : réglage manquant : {', '.join(missing)}"] if missing else []
    if "if" in condition:
        var = condition["if"]
        if not isinstance(var, str):
            return validate_condition(var)
        ops = [k for k in condition if k in OPERATORS]
        if len(ops) > 1:
            return [f"une seule comparaison à la fois ({', '.join(ops)})"]
        return [] if var else ["nom de variable vide"]
    return [f"condition invalide : {condition!r}"]


# --- évaluation ----------------------------------------------------------------------

def compare(op: str, value: Any, other: Any) -> bool:
    """Comparaison ``op`` (voir :data:`OPERATORS`) de ``value`` avec ``other``
    (une variable absente n'est ni plus petite ni plus grande)."""
    if op == "eq":
        return value == other
    if op == "ne":
        return value != other
    if op == "in":
        return value in (other or ())
    if value is None:
        return False
    return {"lt": value < other, "le": value <= other,
            "gt": value > other, "ge": value >= other}[op]


def evaluate(condition: Any, get: Callable[[str, Any], Any],
             check: Callable[[dict], bool]) -> bool:
    """Valeur d'une condition (le moteur et l'aperçu des dialogues s'en servent).

    Args:
        get: ``get(variable, entité ou None)`` : valeur d'une variable.
        check: ``check(condition)`` : un test du moteur (``{"check": …}``).

    Raises:
        ValueError: condition invalide.
    """
    def test(c: Any) -> bool:
        if isinstance(c, bool):
            return c
        if isinstance(c, str):
            negate = c.startswith("!")
            return bool(get(c.lstrip("!"), None)) != negate
        if isinstance(c, list):
            return all(test(x) for x in c)
        if not isinstance(c, dict):
            raise ValueError("condition invalide")
        if "not" in c:
            return not test(c["not"])
        if "all" in c:
            return all(test(x) for x in c["all"])
        if "any" in c:
            return any(test(x) for x in c["any"])
        if "check" in c:
            return bool(check(c))
        if "if" in c:
            var = c["if"]
            if not isinstance(var, str):
                return test(var)
            value = get(var, c.get("entity"))
            for op in OPERATORS:
                if op in c:
                    return compare(op, value, c[op])
            return bool(value)
        raise ValueError("condition invalide")

    return test(condition)
