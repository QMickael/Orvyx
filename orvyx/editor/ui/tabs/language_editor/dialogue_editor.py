"""
dialogue_editor.py — LangEd : l'éditeur des dialogues à choix.

  ┌────────────────────────────┬──────────────────────────────────┐
  │ ＋Réplique ＋Choix ＋Si …  ▶ │                                  │
  ├────────────────────────────┤  Texte, Nom affiché              │
  │ arbre des étapes :         │  Condition  [Variable vraie ▾]   │
  │  « Bonjour »               │  Actions    [set achete = true]  │
  │  Choix : Que veux-tu ?     │  Fin du dialogue ☐               │
  │    → Acheter               │  Puis le dialogue [ ▾]           │
  │    → Partir                │                                  │
  └────────────────────────────┴──────────────────────────────────┘

La structure (étapes, choix, conditions, actions) est commune à toutes les
langues ; les textes affichés et modifiés ici sont ceux de la langue par
défaut, les traductions se font dans le tableau sous l'éditeur. Les étapes
impossibles à atteindre sont signalées dans l'arbre
(:func:`orvyx.core.dialogue.unreachable`). « Jouer » ouvre
:class:`DialoguePlayer`, qui lit le dialogue avec le même lecteur que le jeu
(:class:`orvyx.core.dialogue.Cursor`) en suivant les choix qu'on fait.

Couleurs : rôles du ThemeManager ; textes : contexte « LangEd ».
"""
from __future__ import annotations

import json
from collections.abc import Callable
from typing import Any

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFormLayout, QFrame, QScrollArea, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QMenu, QPlainTextEdit, QPushButton, QSplitter, QStackedWidget, QTableWidget,
    QTableWidgetItem, QToolButton, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget,
)

from orvyx.core import dialogue as fmt
from orvyx.core.language import LanguageDocument
from orvyx.editor.i18n import QT_TRANSLATE_NOOP, translate
from orvyx.editor.ui.common.choice_box import ChoiceBox, offer
from orvyx.editor.ui.common.metrics import Spacing
from orvyx.editor.ui.common.toolbar import OrvyxToolBar
from orvyx.editor.ui.tabs.language_editor.dialogue_graph_view import DialogueGraphView
from orvyx.editor.ui.common.theme_manager import ThemeManager
from orvyx.runtime import actions as actions_format

CTX = "LangEd"
PATH_ROLE = Qt.ItemDataRole.UserRole

# Explications des actions, pour les listes (les noms restent ceux du format).
ACTION_LABELS = {
    "set": QT_TRANSLATE_NOOP("LangEd", "Set a variable"),
    "add": QT_TRANSLATE_NOOP("LangEd", "Add to a variable"),
    "toggle": QT_TRANSLATE_NOOP("LangEd", "Switch a variable"),
    "goto": QT_TRANSLATE_NOOP("LangEd", "Go to a scene"),
    "sound": QT_TRANSLATE_NOOP("LangEd", "Play a sound"),
    "dialog": QT_TRANSLATE_NOOP("LangEd", "Open a dialogue"),
    "open_menu": QT_TRANSLATE_NOOP("LangEd", "Open a menu"),
    "close_menu": QT_TRANSLATE_NOOP("LangEd", "Close the menu"),
    "move": QT_TRANSLATE_NOOP("LangEd", "Move an entity"),
    "weather": QT_TRANSLATE_NOOP("LangEd", "Change the weather"),
    "save": QT_TRANSLATE_NOOP("LangEd", "Save the game"),
    "quit": QT_TRANSLATE_NOOP("LangEd", "Quit the game"),
    "call": QT_TRANSLATE_NOOP("LangEd", "Call a script method"),
    "emit": QT_TRANSLATE_NOOP("LangEd", "Publish an event"),
    "damage": QT_TRANSLATE_NOOP("LangEd", "Hurt the player"),
    "heal": QT_TRANSLATE_NOOP("LangEd", "Heal the player"),
    "new_game": QT_TRANSLATE_NOOP("LangEd", "Start a new game"),
    "continue": QT_TRANSLATE_NOOP("LangEd", "Resume the saved game"),
    "load_game": QT_TRANSLATE_NOOP("LangEd", "Load the save"),
    "give": QT_TRANSLATE_NOOP("LangEd", "Give an item"),
    "take": QT_TRANSLATE_NOOP("LangEd", "Take an item"),
    "use_item": QT_TRANSLATE_NOOP("LangEd", "Use an item"),
    "buy": QT_TRANSLATE_NOOP("LangEd", "Buy an item"),
    "sell": QT_TRANSLATE_NOOP("LangEd", "Sell an item"),
    "shop": QT_TRANSLATE_NOOP("LangEd", "Open the shop"),
    "camera_shake": QT_TRANSLATE_NOOP("LangEd", "Shake the camera"),
    "remove": QT_TRANSLATE_NOOP("LangEd", "Remove an entity for good"),
    "quest_start": QT_TRANSLATE_NOOP("LangEd", "Start a quest"),
    "quest_step": QT_TRANSLATE_NOOP("LangEd", "Next quest step"),
    "quest_done": QT_TRANSLATE_NOOP("LangEd", "Complete a quest"),
    "restart": QT_TRANSLATE_NOOP("LangEd", "Restart the scene"),
    "respawn": QT_TRANSLATE_NOOP("LangEd", "Back to the last checkpoint"),
    "wait": QT_TRANSLATE_NOOP("LangEd", "Wait"),
    "graph": QT_TRANSLATE_NOOP("LangEd", "Run a logic graph"),
    "boost": QT_TRANSLATE_NOOP("LangEd", "Speed up for a moment"),
    "attack": QT_TRANSLATE_NOOP("LangEd", "Attack"),
    "fire": QT_TRANSLATE_NOOP("LangEd", "Fire now"),
    "shooter": QT_TRANSLATE_NOOP("LangEd", "Change how it fires"),
    "scroll": QT_TRANSLATE_NOOP("LangEd", "Set the camera scrolling"),
    "spawn": QT_TRANSLATE_NOOP("LangEd", "Make an entity appear"),
    "spawner": QT_TRANSLATE_NOOP("LangEd", "Start or stop a spawner"),
    "wave": QT_TRANSLATE_NOOP("LangEd", "Start the next wave"),
    "race": QT_TRANSLATE_NOOP("LangEd", "Start or stop the race"),
    "rumble": QT_TRANSLATE_NOOP("LangEd", "Make the gamepad vibrate"),
    "effect": QT_TRANSLATE_NOOP("LangEd", "Give an effect (slow, poison…)"),
    "cure": QT_TRANSLATE_NOOP("LangEd", "Remove an effect"),
    "score": QT_TRANSLATE_NOOP("LangEd", "Add points to the score"),
    "record_score": QT_TRANSLATE_NOOP("LangEd", "Enter the score in the high scores"),
    "build": QT_TRANSLATE_NOOP("LangEd", "Build a tower"),
    "upgrade_tower": QT_TRANSLATE_NOOP("LangEd", "Upgrade a tower"),
    "sell_tower": QT_TRANSLATE_NOOP("LangEd", "Sell a tower"),
    "send_units": QT_TRANSLATE_NOOP("LangEd", "Send a camp's units to a point"),
    "difficulty": QT_TRANSLATE_NOOP("LangEd", "Set the computer's level"),
}

# Réglage d'une action → sorte de valeur du catalogue du projet (listes de choix).
PARAM_KINDS = {"var": "variable", "entity": "entity", "scene": "scene", "spawn": "spawn",
               "path": "sound", "key": "dialogue", "menu": "menu", "to": "object",
               "effect": "weather", "item": "item", "quest": "quest",
               "prefab": "prefab"}

# Réglages propres à une action : (action, réglage) → sorte (None : texte libre).
ACTION_PARAM_KINDS = {("graph", "path"): "graph", ("graph", "event"): None,
                      ("spawn", "at"): None, ("spawn", "name"): None,
                      ("effect", "kind"): "status", ("cure", "kind"): "status"}

# Sortes de conditions proposées : (identifiant, libellé).
CONDITION_KINDS = (
    ("none", QT_TRANSLATE_NOOP("LangEd", "Always")),
    ("true", QT_TRANSLATE_NOOP("LangEd", "Variable is true")),
    ("false", QT_TRANSLATE_NOOP("LangEd", "Variable is false")),
    ("compare", QT_TRANSLATE_NOOP("LangEd", "Compare a variable")),
    ("scene", QT_TRANSLATE_NOOP("LangEd", "Current scene is")),
    ("zone", QT_TRANSLATE_NOOP("LangEd", "Player is in zone")),
    ("saved", QT_TRANSLATE_NOOP("LangEd", "A save exists")),
    ("item", QT_TRANSLATE_NOOP("LangEd", "Player has an item")),
    ("quest_active", QT_TRANSLATE_NOOP("LangEd", "Quest in progress")),
    ("quest_done", QT_TRANSLATE_NOOP("LangEd", "Quest completed")),
    ("json", QT_TRANSLATE_NOOP("LangEd", "Other (JSON)")),
)
# Sortes de conditions de l'IA (transitions d'un Brain) : (identifiant, libellé).
AI_CONDITION_KINDS = (
    ("near", QT_TRANSLATE_NOOP("LangEd", "Player is near (px)")),
    ("far", QT_TRANSLATE_NOOP("LangEd", "Player is far (px)")),
    ("sees", QT_TRANSLATE_NOOP("LangEd", "Sees the player")),
    ("health", QT_TRANSLATE_NOOP("LangEd", "Health below (%)")),
    ("timer", QT_TRANSLATE_NOOP("LangEd", "Time in this state (s)")),
    ("event", QT_TRANSLATE_NOOP("LangEd", "Event published")),
)
# Tests du moteur des sortes de l'IA avec un nombre : sorte → (test, réglage).
_AI_NUMBER_CHECKS = {"near": ("player_near", "distance"), "far": ("player_far", "distance"),
                     "health": ("health_below", "percent"), "timer": ("timer", "seconds")}
OPERATOR_SIGNS = {"eq": "=", "ne": "≠", "lt": "<", "le": "≤", "gt": ">", "ge": "≥"}

# Raisons d'une étape inatteignable (voir fmt.unreachable).
UNREACHABLE = {
    "after_end": QT_TRANSLATE_NOOP("LangEd", "Never reached: the dialogue has ended before"),
    "never": QT_TRANSLATE_NOOP("LangEd", "Never reached: its condition is always false here"),
    "branch_never": QT_TRANSLATE_NOOP("LangEd", "Never taken: the condition is always the same"),
}


# ══════════════════════════════════════════════════════════════════════════════
#  Résumés
# ══════════════════════════════════════════════════════════════════════════════

def _value_text(value: Any) -> str:
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def _text(value: Any) -> str | None:
    return str(value) if value not in (None, "") else None


def _parse_value(text: str) -> Any:
    """Valeur saisie : JSON si possible (``10``, ``true``), sinon le texte."""
    text = text.strip()
    try:
        return json.loads(text)
    except ValueError:
        return text


def describe_condition(condition: Any) -> str:
    """Condition en peu de mots (``pieces ≥ 10``, ``non vu``)."""
    kind, fields = parse_condition(condition)
    who = translate("LangEd", "{var} (character)") if fields.get("self") else "{var}"
    var = who.format(var=fields.get("var", ""))
    if kind == "true":
        return var
    if kind == "false":
        return translate("LangEd", "not {var}").format(var=var)
    if kind == "compare":
        return f"{var} {OPERATOR_SIGNS[fields['op']]} {_value_text(fields['value'])}"
    if kind == "scene":
        return translate("LangEd", "scene {scene}").format(scene=fields["scene"])
    if kind == "zone":
        return translate("LangEd", "in zone {zone}").format(zone=fields["zone"])
    if kind == "saved":
        return translate("LangEd", "a save exists")
    if kind == "quest_active":
        return translate("LangEd", "quest {quest} in progress").format(quest=fields.get("quest", ""))
    if kind == "quest_done":
        return translate("LangEd", "quest {quest} completed").format(quest=fields.get("quest", ""))
    if kind == "item":
        count = fields.get("value", 1)
        item = fields.get("item", "")
        return translate("LangEd", "has {item}").format(
            item=f"{item} ×{count}" if isinstance(count, int) and count > 1 else item)
    if kind == "none":
        return translate("LangEd", "always")
    number = _value_text(fields.get("value", ""))
    if kind == "near":
        return translate("LangEd", "player within {n} px").format(n=number)
    if kind == "far":
        return translate("LangEd", "player beyond {n} px").format(n=number)
    if kind == "sees":
        return translate("LangEd", "sees the player")
    if kind == "health":
        return translate("LangEd", "health < {n} %").format(n=number)
    if kind == "timer":
        return translate("LangEd", "after {n} s").format(n=number)
    if kind == "event":
        return translate("LangEd", "event {event}").format(event=fields.get("event", ""))
    return json.dumps(condition, ensure_ascii=False)


def describe_action(action: Any) -> str:
    """Action en peu de mots (``set achete = true``)."""
    if not isinstance(action, dict):
        return json.dumps(action, ensure_ascii=False)
    name = str(action.get("action", "?"))
    rest = {k: v for k, v in action.items() if k != "action"}
    if name in ("set", "add") and "var" in rest:
        value = rest.get("value", True if name == "set" else 1)
        sign = "=" if name == "set" else "+="
        owner = " (self)" if rest.get("entity") == "self" else ""
        return f"{rest['var']}{owner} {sign} {_value_text(value)}"
    args = ", ".join(f"{k}: {_value_text(v)}" for k, v in rest.items())
    return f"{name} ({args})" if args else name


def parse_condition(condition: Any) -> tuple[str, dict]:
    """Sorte de condition (voir :data:`CONDITION_KINDS`) et ses champs."""
    if condition is None:
        return "none", {}
    if isinstance(condition, str) and condition.lstrip("!"):
        kind = "false" if condition.startswith("!") else "true"
        return kind, {"var": condition.lstrip("!"), "self": False}
    if isinstance(condition, dict):
        keys = set(condition)
        if keys == {"not"} and isinstance(condition["not"], dict):
            inner = condition["not"]
            if set(inner) <= {"if", "entity"} and isinstance(inner.get("if"), str) \
                    and inner.get("entity", "self") == "self":
                return "false", {"var": inner["if"], "self": "entity" in inner}
        if isinstance(condition.get("if"), str) and condition.get("entity", "self") == "self":
            ops = [k for k in OPERATOR_SIGNS if k in condition]
            if keys <= {"if", "entity"}:
                return "true", {"var": condition["if"], "self": "entity" in condition}
            if len(ops) == 1 and keys <= {"if", "entity", ops[0]}:
                return "compare", {"var": condition["if"], "self": "entity" in condition,
                                   "op": ops[0], "value": condition[ops[0]]}
        if condition.get("check") == "scene" and keys == {"check", "scene"}:
            return "scene", {"scene": str(condition["scene"])}
        if condition.get("check") == "in_zone" and keys == {"check", "zone"}:
            return "zone", {"zone": str(condition["zone"])}
        if condition == {"check": "saved"}:
            return "saved", {}
        if condition.get("check") in ("quest_active", "quest_done") and keys == {"check", "quest"}:
            return condition["check"], {"quest": str(condition["quest"])}
        if condition.get("check") == "has_item" and keys <= {"check", "item", "count"}:
            return "item", {"item": str(condition.get("item", "")),
                            "value": condition.get("count", 1)}
        for kind, (check, key) in _AI_NUMBER_CHECKS.items():
            if condition.get("check") == check and keys == {"check", key}:
                return kind, {"value": condition[key]}
        if condition == {"check": "sees_player"}:
            return "sees", {}
        if condition.get("check") == "event" and keys == {"check", "event"}:
            return "event", {"event": str(condition["event"])}
    return "json", {}


def build_condition(kind: str, fields: dict) -> Any:
    """Condition faite des champs de l'éditeur (``None`` : toujours)."""
    var, mine = str(fields.get("var", "")).strip(), bool(fields.get("self"))
    if kind in ("true", "false", "compare") and not var:
        return None
    if kind == "true":
        return {"if": var, "entity": "self"} if mine else var
    if kind == "false":
        return {"not": {"if": var, "entity": "self"}} if mine else f"!{var}"
    if kind == "compare":
        out = {"if": var, fields.get("op", "eq"): fields.get("value")}
        return {**out, "entity": "self"} if mine else out
    if kind == "scene":
        return {"check": "scene", "scene": fields.get("scene", "")}
    if kind == "zone":
        return {"check": "in_zone", "zone": fields.get("zone", "")}
    if kind == "saved":
        return {"check": "saved"}
    if kind in ("quest_active", "quest_done"):
        return {"check": kind, "quest": str(fields.get("quest", "")).strip()}
    if kind == "item":
        count = fields.get("value")
        out = {"check": "has_item", "item": str(fields.get("item", "")).strip()}
        if isinstance(count, int) and not isinstance(count, bool) and count > 1:
            out["count"] = count
        return out
    if kind in _AI_NUMBER_CHECKS:
        check, key = _AI_NUMBER_CHECKS[kind]
        value = fields.get("value")
        return {"check": check, key: value if isinstance(value, (int, float)) else 0}
    if kind == "sees":
        return {"check": "sees_player"}
    if kind == "event":
        return {"check": "event", "event": str(fields.get("event", "")).strip()}
    if kind == "json":
        return fields.get("json")
    return None


def variable_refs(doc: LanguageDocument) -> list[tuple[str, str]]:
    """Variables nommées dans les dialogues : ``(entité, nom)`` (entité ``""`` :
    la partie, ``"self"`` : le personnage qui parle)."""
    found: set[tuple[str, str]] = set()

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for x in node:
                walk(x)
        elif isinstance(node, str):
            if node.lstrip("!"):
                found.add(("", node.lstrip("!")))
        elif isinstance(node, dict):
            owner = str(node.get("entity") or "")
            for k in ("if", "var"):
                v = node.get(k)
                if isinstance(v, str) and v.lstrip("!"):
                    found.add((owner, v.lstrip("!")))
            for k in ("if", "not", "all", "any"):
                if not isinstance(node.get(k), str) and node.get(k) is not None:
                    walk(node[k])

    def steps(items: Any) -> None:
        for step in items if isinstance(items, list) else []:
            if not isinstance(step, dict):
                continue
            if "if" in step:
                walk(step["if"])
            for action in fmt.as_steps(step.get("actions")):
                if isinstance(action, dict):
                    walk({k: action[k] for k in ("var", "entity") if k in action})
            for choice in step.get("choices") or []:
                if isinstance(choice, dict):
                    steps([{k: v for k, v in choice.items() if k in ("if", "actions")}])
                    steps(choice.get("then"))
            steps(step.get("then"))
            steps(step.get("else"))
    for key in doc.dialogue_keys():
        steps(doc.structure(key))
    return sorted(found)


def variables(doc: LanguageDocument) -> list[str]:
    """Noms des variables des dialogues (pour les listes des éditeurs)."""
    return sorted({name for _owner, name in variable_refs(doc)})


def node_label(node: Any, *, choice: bool = False) -> str:
    """Libellé d'une étape (ou d'un choix : ``choice``) dans l'arbre."""
    if isinstance(node, str):
        return f"« {node} »"
    if not isinstance(node, dict):
        return "?"
    kind = fmt.kind(node)
    text = str(node.get("text", ""))
    if choice:
        label = f"→ {text}"
    elif kind == "branch":
        return translate("LangEd", "If {condition}").format(condition=describe_condition(node.get("if")))
    elif kind == "choice":
        label = translate("LangEd", "Choices")
        label = f"{label} : {text}" if text else label
    elif kind == "do":
        label = translate("LangEd", "Actions")
    else:
        label = f"« {text} »"
    extras = []
    if "if" in node:
        extras.append(translate("LangEd", "if {condition}").format(
            condition=describe_condition(node["if"])))
    if node.get("actions"):
        extras.append(", ".join(describe_action(a) for a in fmt.as_steps(node["actions"])))
    if node.get("goto"):
        extras.append(translate("LangEd", "then « {key} »").format(key=node["goto"]))
    if node.get("end"):
        extras.append(translate("LangEd", "end"))
    return f"{label}   [{' · '.join(extras)}]" if extras else label


# ══════════════════════════════════════════════════════════════════════════════
#  Condition
# ══════════════════════════════════════════════════════════════════════════════

class ConditionEditor(QWidget):
    """Une condition, choisie dans une liste (variable vraie, comparaison…) ;
    avec ``ai``, celles de l'IA en plus (joueur proche, minuteur…)."""

    changed = Signal(object)

    def __init__(self, parent=None, *, ai: bool = False) -> None:
        super().__init__(parent)
        self._kinds = CONDITION_KINDS[:-1] + AI_CONDITION_KINDS + CONDITION_KINDS[-1:] if ai \
            else CONDITION_KINDS
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.XS)
        self.kind = QComboBox()
        for value, _label in self._kinds:
            self.kind.addItem("", value)
        row = QHBoxLayout()
        row.setSpacing(Spacing.SM)
        self.var = ChoiceBox()
        self.owner = QComboBox()
        self.owner.addItem("", False)
        self.owner.addItem("", True)
        self.op = QComboBox()
        for op, sign in OPERATOR_SIGNS.items():
            self.op.addItem(sign, op)
        self.value = QLineEdit()
        self.value.setMaximumWidth(80)
        self.place = ChoiceBox()                    # scène ou zone, dans les listes du projet
        self.text = QLineEdit()                     # événement ou JSON
        for w in (self.var, self.owner, self.op, self.value, self.place, self.text):
            row.addWidget(w)
        row.setStretch(0, 1)
        lay.addWidget(self.kind)
        lay.addLayout(row)
        self._filling = False
        self._json_value: Any = None
        self._catalog = None
        self._variables: list[str] = []
        self.kind.currentIndexChanged.connect(self._on_kind)
        self.var.editingFinished.connect(self._emit)
        self.place.editingFinished.connect(self._emit)
        self.owner.currentIndexChanged.connect(lambda _i: self._emit())
        self.op.currentIndexChanged.connect(lambda _i: self._emit())
        self.value.editingFinished.connect(self._emit)
        self.text.editingFinished.connect(self._emit)
        self.retranslate()
        self._update_visible()

    def retranslate(self) -> None:
        """Libellés dans la langue de l'éditeur."""
        for i, (_value, label) in enumerate(self._kinds):
            self.kind.setItemText(i, translate("LangEd", label))
        self.owner.setItemText(0, translate("LangEd", "of the game"))
        self.owner.setItemText(1, translate("LangEd", "of this character"))
        self.var.setPlaceholderText(translate("LangEd", "variable"))
        self.value.setPlaceholderText(translate("LangEd", "value"))
        self._update_visible()

    def set_variables(self, names: list[str]) -> None:
        """Variables proposées dans la liste (en plus de celles du projet)."""
        self._variables = list(names)
        self._offer()

    def set_catalog(self, catalog) -> None:
        """Noms du projet (:class:`orvyx.core.catalog.Catalog`) : listes de
        variables, scènes et zones ; une variable que rien n'écrit, une scène
        ou une zone inconnues sont signalées."""
        self._catalog = catalog
        self._offer()

    def _offer(self) -> None:
        was_filling, self._filling = self._filling, True
        offer(self.var, self._catalog, "variable", extra=self._variables)
        kind = self.kind.currentData()
        offer(self.place, self._catalog,
              {"zone": "object", "item": "item", "quest_active": "quest",
               "quest_done": "quest"}.get(kind, "scene"))
        self._filling = was_filling

    def set_condition(self, condition: Any) -> None:
        """Affiche ``condition`` (sans émettre :attr:`changed`)."""
        self._filling = True
        kind, fields = parse_condition(condition)
        if self.kind.findData(kind) < 0:                # condition de l'IA ici : en JSON
            kind = "json"
        self.kind.setCurrentIndex(self.kind.findData(kind))
        self.var.setCurrentText(fields.get("var", ""))
        self.owner.setCurrentIndex(1 if fields.get("self") else 0)
        if kind == "compare":
            self.op.setCurrentIndex(self.op.findData(fields["op"]))
        if "value" in fields:
            self.value.setText(_value_text(fields["value"]))
        else:
            self.value.clear()
        self._json_value = condition if kind == "json" else None
        self.place.setText(fields.get("scene") or fields.get("zone") or fields.get("item")
                           or fields.get("quest") or "")
        self.text.setText(fields.get("event") or (
            json.dumps(condition, ensure_ascii=False) if kind == "json" else ""))
        self._filling = False
        self._update_visible()

    def condition(self) -> Any:
        """La condition affichée (``None`` : toujours)."""
        kind = self.kind.currentData()
        fields = {"var": self.var.currentText(), "self": bool(self.owner.currentData()),
                  "op": self.op.currentData(), "value": _parse_value(self.value.text()),
                  "scene": self.place.text().strip(), "zone": self.place.text().strip(),
                  "item": self.place.text().strip(), "quest": self.place.text().strip(),
                  "event": self.text.text().strip()}
        if kind == "json":
            text = self.text.text().strip()
            try:
                fields["json"] = json.loads(text) if text else None
            except ValueError:
                fields["json"] = text or None              # un nom de variable, peut-être
        return build_condition(kind, fields)

    def _update_visible(self) -> None:
        kind = self.kind.currentData()
        on_var = kind in ("true", "false", "compare")
        self.var.setVisible(on_var)
        self.owner.setVisible(on_var)
        self.op.setVisible(kind == "compare")
        self.value.setVisible(kind in ("compare", "item") or kind in _AI_NUMBER_CHECKS)
        self.place.setVisible(kind in ("scene", "zone", "item", "quest_active", "quest_done"))
        self.place.setPlaceholderText({"scene": "scenes/maison.scene",
                                       "zone": translate("LangEd", "zone"),
                                       "item": translate("LangEd", "item"),
                                       "quest_active": translate("LangEd", "quest"),
                                       "quest_done": translate("LangEd", "quest")}.get(kind, ""))
        self.text.setVisible(kind in ("json", "event"))
        self.text.setPlaceholderText({"event": "dialog.ended",
                                      "json": '{"any": ["a", "b"]}'}.get(kind, ""))

    def _on_kind(self, _index: int) -> None:
        self._offer()
        self._update_visible()
        self._emit()

    def _emit(self) -> None:
        if not self._filling:
            self.changed.emit(self.condition())


# ══════════════════════════════════════════════════════════════════════════════
#  Actions
# ══════════════════════════════════════════════════════════════════════════════

class ActionParamsForm(QWidget):
    """Les réglages d'une action, en champs (listes de choix du projet pour
    les scènes, sons, dialogues…) ; :attr:`changed` émet l'action modifiée."""

    changed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._action: dict | None = None
        self._variables: list[str] = []
        self._catalog = None
        self._form = QFormLayout(self)
        self._form.setContentsMargins(0, 0, 0, 0)
        self._fields: dict[str, QWidget] = {}

    def set_variables(self, names: list[str]) -> None:
        """Variables proposées dans le champ ``var`` (en plus de celles du projet)."""
        self._variables = list(names)

    def set_catalog(self, catalog) -> None:
        """Noms du projet (:class:`orvyx.core.catalog.Catalog`) ; une valeur
        inconnue est signalée."""
        self._catalog = catalog
        self.set_action(self._action)

    def set_action(self, action: dict | None) -> None:
        """Affiche les réglages de ``action`` (sans émettre :attr:`changed`)."""
        self._action = dict(action) if isinstance(action, dict) else None
        while self._form.rowCount():
            self._form.removeRow(0)
        self._fields.clear()
        action = self._action
        spec = actions_format.ACTIONS.get(action.get("action")) if action else None
        if spec is None:
            return
        for key in (*spec.required, *spec.optional):
            kind = ACTION_PARAM_KINDS.get((spec.name, key), PARAM_KINDS.get(key))
            if spec.name in ("call", "emit") and key != "entity":
                kind = None                          # path/key n'y sont pas des fichiers
            if kind is not None:
                w = ChoiceBox()
                # Une variable qu'on écrit peut être nouvelle : rien n'est signalé.
                offer(w, self._catalog, kind, scene=_text(action.get("scene")),
                      check=kind != "variable", extra=self._variables if kind == "variable" else ())
            else:
                w = QLineEdit()
            w.setText(_value_text(action[key]) if key in action else "")
            w.editingFinished.connect(lambda k=key: self._param_done(k))
            if key not in spec.required:
                w.setPlaceholderText(translate("LangEd", "(optional)"))
            self._form.addRow(key, w)
            self._fields[key] = w

    def action(self) -> dict | None:
        """L'action affichée."""
        return dict(self._action) if self._action is not None else None

    def set_param(self, key: str, text: str) -> None:
        """Comme si l'utilisateur tapait ``text`` dans le champ ``key``."""
        self._fields[key].setText(text)
        self._param_done(key)

    def _param_done(self, key: str) -> None:
        action, widget = self._action, self._fields.get(key)
        if action is None or widget is None:
            return
        text = widget.text()
        old = action.get(key)
        if text.strip():
            action[key] = text.strip() if key in ("var", "entity") else _parse_value(text)
        else:
            action.pop(key, None)
        if action.get(key) != old:
            self.changed.emit(dict(action))
            if key == "scene" and "spawn" in self._fields:      # points d'arrivée de cette scène
                spawn = self._fields["spawn"]
                offer(spawn, self._catalog, "spawn", scene=_text(action.get("scene")))


class ActionListEditor(QWidget):
    """Une liste d'actions ; chaque action est choisie dans la liste du moteur
    (:data:`orvyx.runtime.actions.ACTIONS`) et ses réglages sont des champs
    (:class:`ActionParamsForm`)."""

    changed = Signal(object)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._actions: list[dict] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(Spacing.XS)
        self.list = QListWidget()
        self.list.setMaximumHeight(72)
        self.list.currentRowChanged.connect(self._show_params)
        lay.addWidget(self.list)
        bar = QHBoxLayout()
        bar.setSpacing(Spacing.XS)
        t = ThemeManager.instance()
        self.btn_add = QToolButton()
        self.btn_add.setIcon(t.get_icon("list.add"))
        self.btn_add.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu = QMenu(self.btn_add)
        for name in actions_format.ACTIONS:
            act = self.menu.addAction(name)
            act.setData(name)
            act.triggered.connect(lambda _=False, n=name: self.add_action(n))
        self.btn_add.setMenu(self.menu)
        self.btn_remove = QToolButton()
        self.btn_remove.setIcon(t.get_icon("list.remove"))
        self.btn_remove.clicked.connect(self.remove_action)
        self.btn_up = QToolButton()
        self.btn_up.setIcon(t.get_icon("item.up"))
        self.btn_up.clicked.connect(lambda: self._move(-1))
        self.btn_down = QToolButton()
        self.btn_down.setIcon(t.get_icon("item.down"))
        self.btn_down.clicked.connect(lambda: self._move(1))
        for b in (self.btn_add, self.btn_remove, self.btn_up, self.btn_down):
            bar.addWidget(b)
        bar.addStretch(1)
        lay.addLayout(bar)
        self.params = ActionParamsForm()
        self.params.changed.connect(self._on_params)
        lay.addWidget(self.params)
        self.retranslate()

    @property
    def _fields(self) -> dict[str, QWidget]:
        """Champs des réglages de l'action choisie."""
        return self.params._fields

    def retranslate(self) -> None:
        """Libellés dans la langue de l'éditeur."""
        self.btn_add.setToolTip(translate("LangEd", "Add an action"))
        self.btn_remove.setToolTip(translate("LangEd", "Remove the action"))
        for act in self.menu.actions():
            name = act.data()
            act.setText(f"{name} — {translate('LangEd', ACTION_LABELS.get(name, name))}")
        self._refresh_list()

    def set_variables(self, names: list[str]) -> None:
        """Variables proposées dans les champs ``var`` (en plus de celles du projet)."""
        self.params.set_variables(names)

    def set_catalog(self, catalog) -> None:
        """Noms du projet (:class:`orvyx.core.catalog.Catalog`) : listes de
        scènes, sons, dialogues, menus, entités, objets de carte… ; une valeur
        inconnue est signalée."""
        self.params.set_catalog(catalog)

    def set_actions(self, actions: Any) -> None:
        """Affiche ``actions`` (sans émettre :attr:`changed`)."""
        self._actions = [dict(a) if isinstance(a, dict) else a for a in fmt.as_steps(actions)]
        self._refresh_list()
        self.list.setCurrentRow(0 if self._actions else -1)
        self._show_params(self.list.currentRow())

    def actions(self) -> list:
        """Les actions affichées."""
        return [dict(a) if isinstance(a, dict) else a for a in self._actions]

    def add_action(self, name: str) -> dict:
        """Ajoute une action ``name`` (après la sélection) ; rend son dictionnaire."""
        action = {"action": name}
        row = self.list.currentRow() + 1 if self.list.currentRow() >= 0 else len(self._actions)
        self._actions.insert(row, action)
        self._refresh_list()
        self.list.setCurrentRow(row)
        self._emit()
        return action

    def set_param(self, key: str, text: str) -> None:
        """Comme si l'utilisateur tapait ``text`` dans le champ ``key`` de l'action choisie."""
        self.params.set_param(key, text)

    def remove_action(self) -> None:
        """Retire l'action choisie."""
        row = self.list.currentRow()
        if 0 <= row < len(self._actions):
            del self._actions[row]
            self._refresh_list()
            self.list.setCurrentRow(min(row, len(self._actions) - 1))
            self._emit()

    def _move(self, delta: int) -> None:
        row = self.list.currentRow()
        if 0 <= row < len(self._actions) and 0 <= row + delta < len(self._actions):
            a = self._actions
            a[row], a[row + delta] = a[row + delta], a[row]
            self._refresh_list()
            self.list.setCurrentRow(row + delta)
            self._emit()

    def _refresh_list(self) -> None:
        row = self.list.currentRow()
        self.list.blockSignals(True)
        self.list.clear()
        for action in self._actions:
            self.list.addItem(describe_action(action))
        self.list.blockSignals(False)
        if 0 <= row < self.list.count():
            self.list.setCurrentRow(row)

    def _show_params(self, row: int) -> None:
        action = self._actions[row] if 0 <= row < len(self._actions) else None
        self.params.set_action(action if isinstance(action, dict) else None)

    def _on_params(self, action: dict) -> None:
        row = self.list.currentRow()
        if not 0 <= row < len(self._actions):
            return
        self._actions[row] = action
        self._refresh_list()
        self._emit()

    def _emit(self) -> None:
        self.changed.emit(self.actions())


# ══════════════════════════════════════════════════════════════════════════════
#  Éditeur de la structure
# ══════════════════════════════════════════════════════════════════════════════

class DialogueEditor(QWidget):
    """Arbre des étapes d'un dialogue et réglages de l'étape choisie.

    Signals:
        edited(): la structure ou un texte a changé (le tableau des
            traductions doit être relu).
    """

    edited = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self._doc: LanguageDocument | None = None
        self._key: str | None = None
        self._filling = False
        self._player: DialoguePlayer | None = None
        self._unreachable: dict = {}
        self._remembered: dict[str, tuple] = {}         # étape choisie, par dialogue
        #: Noms du projet pour les listes de choix (voir :mod:`orvyx.core.catalog`).
        self.catalog_provider: Callable[[], Any] | None = None

        split = QSplitter(Qt.Orientation.Horizontal)
        left = QWidget()
        ll = QVBoxLayout(left)
        ll.setContentsMargins(0, 0, 0, 0)
        ll.setSpacing(0)
        self.toolbar = OrvyxToolBar(CTX, self)
        tb = self.toolbar
        tb.add_action("step.line", QT_TRANSLATE_NOOP("LangEd", "Add a line"), "dialog.line",
                      self.add_line)
        tb.add_action("step.choices", QT_TRANSLATE_NOOP("LangEd", "Add choices"),
                      "dialog.choices", self.add_choices)
        tb.add_action("step.choice", QT_TRANSLATE_NOOP("LangEd", "Add a choice"), "list.add",
                      self.add_choice)
        tb.add_action("step.branch", QT_TRANSLATE_NOOP("LangEd", "Add a condition (if / else)"),
                      "dialog.branch", self.add_branch)
        tb.add_action("step.actions", QT_TRANSLATE_NOOP("LangEd", "Add actions without a line"),
                      "dialog.actions", self.add_actions)
        tb.add_separator()
        tb.add_action("step.up", QT_TRANSLATE_NOOP("LangEd", "Move up"), "item.up",
                      lambda: self.move(-1))
        tb.add_action("step.down", QT_TRANSLATE_NOOP("LangEd", "Move down"), "item.down",
                      lambda: self.move(1))
        tb.add_action("step.remove", QT_TRANSLATE_NOOP("LangEd", "Remove"), "edit.delete",
                      self.remove)
        tb.add_separator()
        tb.add_action("view.graph", QT_TRANSLATE_NOOP("LangEd", "Show as a node graph"),
                      "dialog.graph", self.show_graph, checkable=True)
        tb.add_stretch()
        tb.add_action("step.play", QT_TRANSLATE_NOOP("LangEd", "Play the dialogue"), "run",
                      self.play, icon_role="success")
        ll.addWidget(tb)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.currentItemChanged.connect(lambda *_: self._show_node())
        self.graph = DialogueGraphView()
        self.graph.step_selected.connect(self._on_graph_selected)
        self.graph.relocate_requested.connect(self.relocate)
        self.views = QStackedWidget()                   # l'arbre, ou le graphe (même choix)
        self.views.addWidget(self.tree)
        self.views.addWidget(self.graph)
        ll.addWidget(self.views, 1)
        split.addWidget(left)

        self.form_box = QWidget()
        form = QFormLayout(self.form_box)
        self.text_edit = QLineEdit()
        self.text_edit.editingFinished.connect(self._on_text)
        self.speaker_edit = QLineEdit()
        self.speaker_edit.editingFinished.connect(
            lambda: self._set_field("speaker", self.speaker_edit.text().strip() or None))
        self.condition = ConditionEditor()
        self.condition.changed.connect(self._on_condition)
        self.actions = ActionListEditor()
        self.actions.changed.connect(lambda a: self._set_field("actions", a or None))
        self.end_check = QCheckBox()
        self.end_check.toggled.connect(lambda on: self._set_field("end", True if on else None))
        self.goto = QComboBox()
        self.goto.activated.connect(
            lambda _i: self._set_field("goto", self.goto.currentData() or None))
        self.hint = QLabel()
        self.hint.setWordWrap(True)
        self.hint.setObjectName("dialogue_hint")
        self._rows: dict[str, tuple[QLabel, QWidget]] = {}
        for key, widget in (("text", self.text_edit), ("speaker", self.speaker_edit),
                            ("if", self.condition), ("actions", self.actions),
                            ("end", self.end_check), ("goto", self.goto)):
            label = QLabel()
            form.addRow(label, widget)
            self._rows[key] = (label, widget)
        form.addRow(self.hint)
        scroll = QScrollArea()                           # les réglages d'une action prennent de la place
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(self.form_box)
        split.addWidget(scroll)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(split)
        self.retranslate()
        self._apply_theme()
        ThemeManager.instance().theme_changed.connect(lambda _n: self._apply_theme())
        self.set_dialogue(None, None)

    # --- thème et langue ------------------------------------------------------------

    def _apply_theme(self) -> None:
        t = ThemeManager.instance()
        self.setStyleSheet(f"QLabel#dialogue_hint {{ color: {t.get_css('text.dim')}; }}")
        self.refresh()

    def retranslate(self) -> None:
        """Libellés dans la langue de l'éditeur."""
        labels = {"text": QT_TRANSLATE_NOOP("LangEd", "Text"),
                  "speaker": QT_TRANSLATE_NOOP("LangEd", "Speaker"),
                  "if": QT_TRANSLATE_NOOP("LangEd", "Condition"),
                  "actions": QT_TRANSLATE_NOOP("LangEd", "Actions"),
                  "end": QT_TRANSLATE_NOOP("LangEd", "End of the dialogue"),
                  "goto": QT_TRANSLATE_NOOP("LangEd", "Then the dialogue")}
        for key, (label, _w) in self._rows.items():
            label.setText(translate("LangEd", labels[key]))
        self.speaker_edit.setPlaceholderText(translate("LangEd", "(the character)"))
        self.condition.retranslate()
        self.actions.retranslate()
        self.refresh()

    # --- document -------------------------------------------------------------------

    def set_dialogue(self, doc: LanguageDocument | None, key: str | None) -> None:
        """Affiche le dialogue ``key`` de ``doc``."""
        changed = (doc, key) != (self._doc, self._key)
        self._doc, self._key = doc, key
        if changed:                         # la liste des dialogues a pu être refaite
            self.refresh(select=self._remembered.get(key, ()) if key else ())
        self.setEnabled(doc is not None and key is not None)

    def refresh(self, select: tuple | None = None) -> None:
        """Reconstruit l'arbre (en gardant l'étape choisie, ou ``select``)."""
        if not hasattr(self, "tree"):
            return
        keep = self.current_path() if select is None else select
        self._filling = True
        self.tree.clear()
        self._unreachable = {}
        if self._doc is not None and self._key is not None \
                and self._key in self._doc.dialogue_keys():
            steps = self._doc.structure(self._key)
            self._unreachable = self._doc.unreachable(self._key)
            self._fill(self.tree.invisibleRootItem(), steps, ())
            self.tree.expandAll()
            self.graph.set_steps(steps, self._unreachable,
                                 {k: translate("LangEd", v) for k, v in UNREACHABLE.items()})
            names = variables(self._doc)
            self.condition.set_variables(names)
            self.actions.set_variables(names)
            catalog = self.catalog_provider() if self.catalog_provider is not None else None
            self.condition.set_catalog(catalog)
            self.actions.set_catalog(catalog)
            self.goto.clear()
            self.goto.addItem("", None)
            for other in self._doc.dialogue_keys():
                if other != self._key:
                    self.goto.addItem(other, other)
        else:
            self.graph.set_steps([])
        self._filling = False
        if keep:
            self.select_path(keep)
        else:
            self._show_node()
        self._refresh_actions()

    def _fill(self, parent: QTreeWidgetItem, steps: list, prefix: tuple) -> None:
        t = ThemeManager.instance()
        for i, step in enumerate(steps if isinstance(steps, list) else []):
            path = (*prefix, i)
            item = self._item(parent, step, path)
            kind = fmt.kind(step)
            item.setIcon(0, t.get_icon({"line": "dialog.line", "choice": "dialog.choices",
                                        "branch": "dialog.branch",
                                        "do": "dialog.actions"}.get(kind or "", "dialog.line")))
            if kind == "choice":
                for j, choice in enumerate(step.get("choices") or []):
                    there = (*path, "choices", j)
                    sub = self._item(item, choice, there, choice=True)
                    if isinstance(choice, dict):
                        self._fill(sub, choice.get("then") or [], (*there, "then"))
            elif kind == "branch":
                for side, label in (("then", QT_TRANSLATE_NOOP("LangEd", "Then")),
                                    ("else", QT_TRANSLATE_NOOP("LangEd", "Else"))):
                    box = QTreeWidgetItem(item, [translate("LangEd", label)])
                    box.setData(0, PATH_ROLE, ("list", (*path, side)))
                    self._mark(box, (*path, side))
                    self._fill(box, step.get(side) or [], (*path, side))

    def _item(self, parent, node, path: tuple, choice: bool = False) -> QTreeWidgetItem:
        item = QTreeWidgetItem(parent, [node_label(node, choice=choice)])
        item.setData(0, PATH_ROLE, ("node", path))
        self._mark(item, path)
        return item

    def _mark(self, item: QTreeWidgetItem, path: tuple) -> None:
        reason = self._unreachable.get(path)
        if reason:
            t = ThemeManager.instance()
            item.setIcon(0, t.get_icon("lang.missing", "warning"))
            item.setForeground(0, t.get_color("warning"))
            item.setToolTip(0, translate("LangEd", UNREACHABLE[reason]))

    # --- sélection ------------------------------------------------------------------

    def current_path(self) -> tuple | None:
        """Chemin de l'étape (ou de la liste) choisie dans l'arbre."""
        item = self.tree.currentItem()
        data = item.data(0, PATH_ROLE) if item is not None else None
        return tuple(data[1]) if data else None

    def _current(self) -> tuple[str, tuple] | None:
        item = self.tree.currentItem()
        data = item.data(0, PATH_ROLE) if item is not None else None
        return (data[0], tuple(data[1])) if data else None

    def select_path(self, path: tuple) -> bool:
        """Choisit l'étape (ou la liste) ``path`` dans l'arbre."""
        def find(item: QTreeWidgetItem):
            for i in range(item.childCount()):
                child = item.child(i)
                data = child.data(0, PATH_ROLE)
                if data and tuple(data[1]) == tuple(path):
                    return child
                found = find(child)
                if found is not None:
                    return found
            return None
        item = find(self.tree.invisibleRootItem())
        if item is not None:
            self.tree.setCurrentItem(item)
        self._show_node()
        return item is not None

    def show_graph(self, on: bool = True) -> None:
        """Montre le dialogue en graphe de nœuds (``False`` : en arbre)."""
        self.views.setCurrentWidget(self.graph if on else self.tree)
        action = self.toolbar.action("view.graph")
        if action.isChecked() != on:
            action.setChecked(on)
        if on:
            self.graph.select_path(self.current_path())
            self.graph.zoom_to_fit()

    def _on_graph_selected(self, path: tuple | None) -> None:
        """Une étape choisie dans le graphe : la même dans l'arbre (et le formulaire)."""
        if path is None:
            self.tree.setCurrentItem(None)
            self._show_node()
        else:
            self.select_path(path)

    def relocate(self, path: tuple, list_path: tuple, index: int) -> tuple | None:
        """Déplace l'étape ``path`` à la place ``index`` de la liste ``list_path``
        (tirer un lien dans le graphe) ; rend son nouveau chemin."""
        if self._doc is None or self._key is None:
            return None
        where = self._doc.relocate_step(self._key, tuple(path), tuple(list_path), index)
        if where is not None:
            self.refresh(select=where)
            self.edited.emit()
        return where

    def items(self) -> list[tuple[tuple, str, str]]:
        """``(chemin, libellé, infobulle)`` de chaque ligne de l'arbre, dans l'ordre."""
        out = []

        def walk(item):
            for i in range(item.childCount()):
                child = item.child(i)
                out.append((tuple(child.data(0, PATH_ROLE)[1]), child.text(0), child.toolTip(0)))
                walk(child)
        walk(self.tree.invisibleRootItem())
        return out

    # --- ajouts ---------------------------------------------------------------------

    def _target(self) -> tuple[tuple, int]:
        """Où ajouter une étape : (liste, position)."""
        current = self._current()
        steps = self._doc.structure(self._key)
        if current is None:
            return (), len(steps)
        sort, path = current
        if sort == "list":
            return path, len(fmt.node_at(steps, path) or [])
        if path[-2:-1] == ("choices",):                     # un choix : à la suite de ce choix
            then = fmt.node_at(steps, (*path, "then"))
            return (*path, "then"), len(then or [])
        return path[:-1], path[-1] + 1

    def _insert(self, node: Any, target: tuple[tuple, int] | None = None) -> tuple | None:
        if self._doc is None or self._key is None:
            return None
        list_path, index = target or self._target()
        path = self._doc.insert_step(self._key, list_path, index, node)
        self.refresh(select=path)
        self.edited.emit()
        return path

    def add_line(self, text: str = "") -> tuple | None:
        """Ajoute une réplique après l'étape choisie (ou dans la branche choisie)."""
        return self._insert(text)

    def add_choices(self, question: str = "", choices: tuple[str, ...] = ("", "")) -> tuple | None:
        """Ajoute une étape de choix (une question et ses réponses)."""
        node: dict = {"choices": [{"text": c} for c in choices]}
        if question:
            node = {"text": question, **node}
        return self._insert(node)

    def add_choice(self, text: str = "") -> tuple | None:
        """Ajoute un choix : à l'étape de choix choisie, ou après le choix choisi."""
        current = self._current()
        if current is not None and self._doc is not None:
            sort, path = current
            steps = self._doc.structure(self._key)
            node = fmt.node_at(steps, path)
            if sort == "node" and fmt.kind(node) == "choice" and path[-2:-1] != ("choices",):
                return self._insert({"text": text}, ((*path, "choices"),
                                                     len(node.get("choices") or [])))
            if sort == "node" and path[-2:-1] == ("choices",):
                return self._insert({"text": text}, (path[:-1], path[-1] + 1))
        return self.add_choices(choices=(text,))

    def add_branch(self, condition: Any = True) -> tuple | None:
        """Ajoute un embranchement (si… alors… sinon)."""
        return self._insert({"if": condition, "then": [], "else": []})

    def add_actions(self) -> tuple | None:
        """Ajoute une étape d'actions, sans réplique."""
        return self._insert({"actions": []})

    def remove(self) -> None:
        """Retire l'étape ou le choix choisi."""
        current = self._current()
        if current is None or current[0] != "node" or self._doc is None:
            return
        path = current[1]
        self._doc.remove_step(self._key, path)
        self.refresh(select=())
        self.edited.emit()

    def move(self, delta: int) -> None:
        """Monte (-1) ou descend (1) l'étape ou le choix choisi."""
        current = self._current()
        if current is None or current[0] != "node" or self._doc is None:
            return
        path = self._doc.move_step(self._key, current[1], delta)
        if path is not None:
            self.refresh(select=path)
            self.edited.emit()

    # --- réglages de l'étape --------------------------------------------------------

    def _node(self) -> tuple[tuple, Any] | None:
        current = self._current()
        if current is None or current[0] != "node" or self._doc is None:
            return None
        return current[1], fmt.node_at(self._doc.structure(self._key), current[1])

    def _show_node(self) -> None:
        if not self._filling and self._key is not None and self.current_path() is not None:
            self._remembered[self._key] = self.current_path()
        if not self._filling:
            self.graph.select_path(self.current_path())
        found = self._node() if self._doc is not None and self._key is not None else None
        path, node = found if found else ((), None)
        is_choice = bool(path) and path[-2:-1] == ("choices",)
        kind = "choice_item" if is_choice else fmt.kind(node) if node is not None else None
        shown = {
            "line": ("text", "speaker", "if", "actions", "end", "goto"),
            "choice": ("text", "speaker", "if"),
            "choice_item": ("text", "if", "actions", "end", "goto"),
            "branch": ("if",),
            "do": ("if", "actions", "end", "goto"),
        }.get(kind, ())
        for key, (label, widget) in self._rows.items():
            label.setVisible(key in shown)
            widget.setVisible(key in shown)
        self._filling = True
        data = node if isinstance(node, dict) else {}
        self.text_edit.setText(self._doc.step_text(self._doc.default, self._key, path)
                               if kind in ("line", "choice", "choice_item") else "")
        self.text_edit.setPlaceholderText(translate("LangEd", "Question (optional)")
                                          if kind == "choice" else "")
        self.speaker_edit.setText(str(data.get("speaker", "")))
        self.condition.set_condition(data.get("if"))
        self.actions.set_actions(data.get("actions"))
        self.end_check.setChecked(bool(data.get("end")))
        self.goto.setCurrentIndex(max(0, self.goto.findData(data.get("goto"))))
        self._filling = False
        reason = self._unreachable.get(path) if found else None
        self.hint.setText(translate("LangEd", UNREACHABLE[reason]) if reason else (
            translate("LangEd", "Choose a step in the tree, or add one.") if node is None else ""))
        self._refresh_actions()

    def _refresh_actions(self) -> None:
        tb = self.toolbar
        on = self._doc is not None and self._key is not None
        current = self._current() if on else None
        node = current is not None and current[0] == "node"
        for action_id in ("step.line", "step.choices", "step.choice", "step.branch",
                          "step.actions", "step.play"):
            tb.action(action_id).setEnabled(on)
        for action_id in ("step.up", "step.down", "step.remove"):
            tb.action(action_id).setEnabled(on and node)

    def _on_text(self) -> None:
        found = self._node()
        if self._filling or found is None:
            return
        path = found[0]
        self._doc.set_step_text(self._doc.default, self._key, path, self.text_edit.text())
        self.refresh(select=path)
        self.edited.emit()

    def _on_condition(self, condition: Any) -> None:
        found = self._node()
        if found is not None and fmt.kind(found[1]) == "branch" and condition is None:
            condition = True                                  # un embranchement a une condition
        self._set_field("if", condition)

    def _set_field(self, name: str, value: Any) -> None:
        found = self._node()
        if self._filling or found is None:
            return
        path = found[0]
        before = self._doc.structure(self._key)
        self._doc.set_step_field(self._key, path, name, value)
        if self._doc.structure(self._key) == before:
            return                    # rien de changé (sorte de condition sans variable…)
        self.refresh(select=path)
        self.edited.emit()

    # --- jouer ----------------------------------------------------------------------

    def play(self) -> DialoguePlayer | None:
        """Ouvre l'aperçu « jouer le dialogue »."""
        if self._doc is None or self._key is None:
            return None
        if self._player is not None:
            self._player.close()
        self._player = DialoguePlayer(self._doc, self._key, self)
        self._player.show()
        return self._player


# ══════════════════════════════════════════════════════════════════════════════
#  Jouer le dialogue
# ══════════════════════════════════════════════════════════════════════════════

class DialoguePlayer(QDialog):
    """Joue un dialogue comme le jeu, en suivant les choix qu'on fait.

    Les conditions sont évaluées comme dans le jeu
    (:func:`orvyx.runtime.actions.evaluate`) sur les variables du tableau,
    que les actions ``set``, ``add`` et ``toggle`` modifient ; les autres
    actions sont seulement notées dans le journal.
    """

    def __init__(self, doc: LanguageDocument, key: str, parent=None) -> None:
        super().__init__(parent)
        self.setModal(False)
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self._doc, self._key = doc, key
        self.cursor: fmt.Cursor | None = None
        self.memory: dict[str, dict] = {"": {}}
        self.setWindowTitle(translate("LangEd", "Play « {key} »").format(key=key))
        self.resize(640, 420)

        root = QHBoxLayout(self)
        left = QVBoxLayout()
        top = QHBoxLayout()
        self.language = QComboBox()
        for code in doc.languages:
            self.language.addItem(doc.name_of(code), code)
        self.language.currentIndexChanged.connect(lambda _i: self.restart())
        self.btn_restart = QPushButton(translate("LangEd", "Restart"))
        self.btn_restart.clicked.connect(self.restart)
        top.addWidget(self.language)
        top.addStretch(1)
        top.addWidget(self.btn_restart)
        left.addLayout(top)
        self.speaker = QLabel()
        self.speaker.setStyleSheet("font-weight: bold;")
        self.text = QLabel()
        self.text.setWordWrap(True)
        self.text.setMinimumHeight(48)
        self.choices = QListWidget()
        self.choices.itemActivated.connect(lambda item: self.choose(self.choices.row(item)))
        self.btn_next = QPushButton(translate("LangEd", "Next"))
        self.btn_next.clicked.connect(self.next)
        self.log = QPlainTextEdit()
        self.log.setReadOnly(True)
        for w in (self.speaker, self.text, self.choices, self.btn_next):
            left.addWidget(w)
        left.addWidget(QLabel(translate("LangEd", "What happened")))
        left.addWidget(self.log, 1)
        root.addLayout(left, 3)

        right = QVBoxLayout()
        right.addWidget(QLabel(translate("LangEd", "Game variables")))
        self.vars = QTableWidget(0, 2)
        self.vars.setHorizontalHeaderLabels([translate("LangEd", "Variable"), translate("LangEd", "Value")])
        self.vars.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.vars.verticalHeader().hide()
        self.vars.itemChanged.connect(self._on_var_edited)
        right.addWidget(self.vars, 1)
        self.btn_var = QPushButton(translate("LangEd", "Add a variable"))
        self.btn_var.clicked.connect(lambda: self.set_variable("", ""))
        right.addWidget(self.btn_var)
        root.addLayout(right, 2)
        self._filling = False
        for owner, name in variable_refs(doc):
            self.set_variable(name, None, entity=owner, log=False)
        self.restart()

    # --- variables ------------------------------------------------------------------

    def set_variable(self, name: str, value: Any, *, entity: str = "", log: bool = True) -> None:
        """Donne une valeur à une variable (``entity`` : ``"self"`` ou un nom)."""
        memory = self.memory.setdefault(entity, {})
        if name:
            memory[name] = value
        label = f"{name} (self)" if entity == "self" else name if not entity \
            else f"{name} ({entity})"
        self._filling = True
        row = next((r for r in range(self.vars.rowCount())
                    if self.vars.item(r, 0).data(PATH_ROLE) == (entity, name) and name), None)
        if row is None:
            row = self.vars.rowCount()
            self.vars.insertRow(row)
            self.vars.setItem(row, 0, QTableWidgetItem(label))
            self.vars.item(row, 0).setData(PATH_ROLE, (entity, name))
        self.vars.setItem(row, 1, QTableWidgetItem("" if value is None else _value_text(value)))
        self._filling = False
        if log and name:
            self._log(translate("LangEd", "  {var} = {value}").format(var=label,
                                                                 value=_value_text(value)))

    def _on_var_edited(self, item: QTableWidgetItem) -> None:
        if self._filling:
            return
        row = item.row()
        name_item, value_item = self.vars.item(row, 0), self.vars.item(row, 1)
        if name_item is None:
            return
        entity, old = name_item.data(PATH_ROLE) or ("", "")
        name = name_item.text().split(" (")[0].strip() if item.column() == 0 else old
        if not name:
            return
        if old and old != name:
            self.memory.get(entity, {}).pop(old, None)
        name_item.setData(PATH_ROLE, (entity, name))
        text = value_item.text() if value_item is not None else ""
        self.memory.setdefault(entity, {})[name] = _parse_value(text) if text.strip() else None

    def _get(self, var: str, entity: Any) -> Any:
        return self.memory.get(str(entity or ""), {}).get(var)

    # --- lecture --------------------------------------------------------------------

    def restart(self) -> None:
        """Rejoue le dialogue depuis le début (variables gardées)."""
        code = self.language.currentData() or self._doc.default
        self.log.clear()
        self._logged = None
        self.cursor = fmt.Cursor(self._steps(self._key, code), test=self._test, run=self._run,
                                 lookup=lambda k: self._steps(k, code),
                                 warn=lambda m: self._log("⚠ " + m))
        self._show(self.cursor.start())

    def _steps(self, key: str, code: str) -> list:
        structure = self._doc.structure(key)
        own = fmt.with_texts(structure, self._doc.lines(code, key))
        return fmt.localized(structure, own)

    def next(self) -> None:
        """Passe à la suite (après une réplique)."""
        if self.cursor is not None and not self.cursor.choices and not self.cursor.ended:
            self._show(self.cursor.advance())

    def choose(self, index: int) -> None:
        """Fait le choix ``index``."""
        if self.cursor is None or not 0 <= index < len(self.cursor.choices):
            return
        self._log(translate("LangEd", "→ {choice}").format(choice=self.cursor.choices[index][0]))
        self._show(self.cursor.choose(index))

    def _show(self, more: bool) -> None:
        cursor = self.cursor
        self.choices.clear()
        if not more:
            self.speaker.clear()
            self.text.setText(translate("LangEd", "(end of the dialogue)"))
            self._log(translate("LangEd", "— end —"))
            self.btn_next.setEnabled(False)
            return
        self.speaker.setText(cursor.name)
        self.text.setText(cursor.text)
        if cursor.text and cursor.path and cursor.path[-1] != self._logged:
            self._logged = cursor.path[-1]
            self._log(f"« {cursor.text} »")
        for text, _choice in cursor.choices:
            QListWidgetItem(text, self.choices)
        if cursor.choices:
            self.choices.setCurrentRow(0)
        self.btn_next.setEnabled(not cursor.choices)

    def _test(self, condition: Any) -> bool:
        try:
            return actions_format.evaluate(condition, self._get, self._check)
        except ValueError as e:
            self._log(f"⚠ {e}")
            return False

    def _check(self, condition: dict) -> bool:
        self._log(translate("LangEd", "  test {name}: false in the preview").format(
            name=condition.get("check")))
        return False

    def _run(self, todo: Any) -> bool:
        for action in fmt.as_steps(todo):
            if not isinstance(action, dict):
                continue
            if "if" in action and not self._test(action["if"]):
                continue
            name, var = action.get("action"), action.get("var")
            entity = str(action.get("entity") or "")
            if name in ("set", "add", "toggle") and isinstance(var, str):
                old = self._get(var, entity)
                value = {"set": lambda: action.get("value", True),
                         "add": lambda: (old or 0) + action.get("value", 1),
                         "toggle": lambda: not old}[name]()
                self.set_variable(var, value, entity=entity)
            else:
                self._log(translate("LangEd", "  action {action}").format(
                    action=describe_action(action)))
        return True

    def _log(self, text: str) -> None:
        if text:
            self.log.appendPlainText(text)

    @property
    def history(self) -> str:
        """Le journal : répliques, choix et actions, dans l'ordre."""
        return self.log.toPlainText()
