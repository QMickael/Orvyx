"""Dialogues à choix : le format des dialogues de ``lang/<code>.json`` (pur Python).

Partagé par le moteur (:mod:`orvyx.runtime.managers.dialog`) et l'éditeur de
langues. Un dialogue est une **liste d'étapes**, lues dans l'ordre :

.. code-block:: json

    "marchand": [
      "Bonjour, voyageur !",
      {"text": "Une potion ? Dix pièces.", "choices": [
        {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
         "actions": [{"action": "add", "var": "pieces", "value": -10},
                     {"action": "set", "var": "potion", "value": true}],
         "then": ["Merci !"]},
        {"text": "Partir", "end": true}
      ]},
      "À bientôt."
    ]

Étapes :

- ``"texte"`` : une réplique ;
- ``{"text": …}`` : une réplique, avec en plus ``speaker`` (nom affiché),
  ``if`` (montrée seulement si la condition est vraie) et ``actions``
  (faites quand le joueur passe à la suite) ;
- ``{"choices": […]}`` : des choix proposés au joueur, avec une question
  (``text``) ou sous la réplique précédente. Un choix a un ``text``, et
  peut avoir ``if`` (proposé seulement si…), ``actions`` et ``then`` (les
  étapes qui suivent ce choix) ; le dialogue reprend ensuite après les choix ;
- ``{"if": …, "then": […], "else": […]}`` : un embranchement ;
- ``{"actions": […]}`` : des actions, sans réplique.

Toute étape (et tout choix) peut finir le dialogue (``"end": true``) ou
continuer par un autre (``"goto": "clé"``). Les conditions et les actions
sont celles de :mod:`orvyx.runtime.actions`.

L'ancien format, une liste de répliques (ou une seule chaîne), reste valable.

**Langues** : la structure d'un dialogue (conditions, choix, actions) est
celle du fichier de la langue par défaut ; les autres langues n'en
traduisent que les textes, au même endroit de la même structure (voir
:func:`localized`). Un texte non traduit s'affiche dans la langue par défaut.
"""

from __future__ import annotations

import copy
from collections.abc import Callable
from typing import Any

Path = tuple  # chemin d'un texte dans la structure : (0, "choices", 1, "text")

#: Réglages permis par sorte d'étape.
STEP_KEYS: dict[str, tuple[str, ...]] = {
    "line":   ("text", "speaker", "if", "actions", "end", "goto"),
    "choice": ("text", "speaker", "if", "choices", "end", "goto"),
    "branch": ("if", "then", "else"),
    "do":     ("if", "actions", "end", "goto"),
}
#: Réglages permis d'un choix.
CHOICE_KEYS = ("text", "if", "actions", "then", "end", "goto")


def as_steps(value: Any) -> list:
    """Étapes d'un dialogue lu dans un fichier de langue (une chaîne : une réplique)."""
    if isinstance(value, str):
        return [value] if value else []
    if isinstance(value, list):
        return value
    if isinstance(value, dict):
        return [value]
    return []


def is_branched(value: Any) -> bool:
    """Le dialogue utilise-t-il le nouveau format (pas seulement des répliques) ?"""
    return any(isinstance(step, dict) for step in as_steps(value))


def kind(step: Any) -> str | None:
    """Sorte d'une étape : ``"line"``, ``"choice"``, ``"branch"``, ``"do"``
    (``None`` : ni texte ni dictionnaire)."""
    if isinstance(step, str):
        return "line"
    if not isinstance(step, dict):
        return None
    if "choices" in step:
        return "choice"
    if "text" in step:
        return "line"
    if "then" in step or "else" in step:
        return "branch"
    return "do"


# --- textes ----------------------------------------------------------------------------

def text_paths(steps: Any, prefix: Path = ()) -> list[Path]:
    """Chemins des textes à traduire, dans l'ordre de lecture du fichier."""
    paths: list[Path] = []
    for i, step in enumerate(as_steps(steps) if not prefix else steps):
        here = (*prefix, i)
        if isinstance(step, str):
            paths.append(here)
            continue
        if not isinstance(step, dict):
            continue
        if isinstance(step.get("text"), str):
            paths.append((*here, "text"))
        for j, choice in enumerate(step.get("choices") or []):
            if not isinstance(choice, dict):
                continue
            if isinstance(choice.get("text"), str):
                paths.append((*here, "choices", j, "text"))
            if isinstance(choice.get("then"), list):
                paths += text_paths(choice["then"], (*here, "choices", j, "then"))
        for branch in ("then", "else"):
            if isinstance(step.get(branch), list) and "choices" not in step:
                paths += text_paths(step[branch], (*here, branch))
    return paths


def get_at(tree: Any, path: Path) -> Any:
    """Valeur au chemin ``path`` (``None`` si la structure ne l'a pas).

    Une réplique écrite comme simple chaîne vaut pour ``…/text`` : une
    traduction peut garder l'ancien format là où l'original a des réglages.
    """
    node = as_steps(tree)
    for n, part in enumerate(path):
        if isinstance(part, int) and isinstance(node, list) and 0 <= part < len(node):
            node = node[part]
        elif isinstance(part, str) and isinstance(node, dict) and part in node:
            node = node[part]
        elif part == "text" and n == len(path) - 1 and isinstance(node, str):
            return node
        else:
            return None
    return node


def texts(value: Any) -> list[str]:
    """Textes d'un dialogue, dans l'ordre de :func:`text_paths`."""
    return [get_at(value, p) for p in text_paths(value)]


def localized(structure: Any, translation: Any) -> list:
    """La structure (langue par défaut) avec les textes de ``translation``.

    Un texte absent ou vide de la traduction garde celui de la structure.
    """
    steps = copy.deepcopy(as_steps(structure))
    if translation is None or translation is structure:
        return steps
    for path in text_paths(steps):
        text = get_at(translation, path)
        if isinstance(text, str) and text:
            set_at(steps, path, text)
    return steps


def set_at(steps: list, path: Path, value: str) -> None:
    """Remplace le texte au chemin ``path`` (qui doit exister dans ``steps``)."""
    *parents, last = path
    node: Any = steps
    for part in parents:
        node = node[part]
    node[last] = value


def with_texts(structure: Any, values: list[str]) -> list:
    """La structure avec les textes ``values`` (ordre de :func:`text_paths`) ;
    les textes en trop sont ignorés, ceux qui manquent sont vides."""
    steps = copy.deepcopy(as_steps(structure))
    for i, path in enumerate(text_paths(steps)):
        set_at(steps, path, values[i] if i < len(values) else "")
    return steps


# --- vérification ----------------------------------------------------------------------

def validate(value: Any, *, check_condition: Callable[[Any], list[str]] | None = None,
             check_actions: Callable[[Any], list[str]] | None = None,
             known: Callable[[str], bool] | None = None) -> list[str]:
    """Problèmes d'un dialogue (liste vide : tout va bien).

    Args:
        check_condition: vérifie une condition (le moteur passe
            :func:`orvyx.runtime.actions.validate_condition`).
        check_actions: vérifie des actions (:func:`orvyx.runtime.actions.validate`).
        known: le dialogue ``goto`` existe-t-il ?
    """
    problems: list[str] = []

    def common(where: str, node: dict) -> None:
        if "if" in node and check_condition:
            problems.extend(f"{where} : {p}" for p in check_condition(node["if"]))
        if "actions" in node and check_actions:
            problems.extend(f"{where} : {p}" for p in check_actions(node["actions"]))
        goto = node.get("goto")
        if goto is not None and (not isinstance(goto, str) or (known and not known(goto))):
            problems.append(f"{where} : dialogue inconnu « {goto} »")

    def walk(steps: Any, where: str) -> None:
        if not isinstance(steps, list):
            problems.append(f"{where} : une liste d'étapes est attendue")
            return
        for i, step in enumerate(steps, 1):
            here = f"{where}étape {i}"
            sort = kind(step)
            if sort is None:
                problems.append(f"{here} : texte ou dictionnaire attendu, pas {step!r}")
                continue
            if isinstance(step, str):
                continue
            unknown = [k for k in step if k not in STEP_KEYS[sort]]
            if unknown:
                problems.append(f"{here} : réglage inconnu : {', '.join(unknown)}")
            if "text" in step and not isinstance(step["text"], str):
                problems.append(f"{here} : « text » doit être un texte")
            if sort == "branch" and "if" not in step:
                problems.append(f"{here} : embranchement sans « if »")
            common(here, step)
            for branch in ("then", "else"):
                if branch in step and sort == "branch":
                    walk(step[branch], f"{here}, {branch}, ")
            if sort == "choice":
                choices = step["choices"]
                if not isinstance(choices, list) or not choices:
                    problems.append(f"{here} : « choices » attend une liste de choix")
                    continue
                for j, choice in enumerate(choices, 1):
                    there = f"{here}, choix {j}"
                    if not isinstance(choice, dict) or not isinstance(choice.get("text"), str):
                        problems.append(f"{there} : un choix a un « text »")
                        continue
                    unknown = [k for k in choice if k not in CHOICE_KEYS]
                    if unknown:
                        problems.append(f"{there} : réglage inconnu : {', '.join(unknown)}")
                    common(there, choice)
                    if "then" in choice:
                        walk(choice["then"], f"{there}, then, ")

    walk(as_steps(value), "")
    return problems


def parts(value: Any) -> list[tuple[Any, Any]]:
    """Actions et conditions d'un dialogue, à tous les niveaux (choix,
    embranchements) : ``[(actions, condition)]`` (``None`` si absentes)."""
    found: list[tuple[Any, Any]] = []

    def walk(node: Any) -> None:
        if isinstance(node, list):
            for item in node:
                walk(item)
        elif isinstance(node, dict):
            found.append((node.get("actions"), node.get("if")))
            for key in ("then", "else", "choices"):
                if key in node:
                    walk(node[key])

    walk(as_steps(value))
    return found


# --- lecture ---------------------------------------------------------------------------

#: Au-delà, un dialogue qui ne montre rien (boucle de ``goto``) est arrêté.
MAX_STEPS = 1000


class Cursor:
    """Lecture d'un dialogue, étape par étape.

    Le même lecteur sert au moteur (:class:`~orvyx.runtime.managers.dialog.DialogManager`)
    et à l'aperçu « jouer le dialogue » de l'éditeur : seuls changent les
    fonctions qui testent les conditions et font les actions.

    Args:
        steps: étapes du dialogue (textes déjà dans la langue du jeu).
        test: ``test(condition) -> bool``.
        run: ``run(actions) -> bool`` ; ``False`` : le dialogue s'arrête là
            (une action a ouvert autre chose).
        lookup: ``lookup(clé) -> étapes`` d'un autre dialogue (``goto``).
        speaker: nom affiché par défaut.
        localize: traduit un nom d'orateur (``speaker`` d'une réplique).
        warn: reçoit les messages d'erreur (étape illisible, suite inconnue…).

    Attributes:
        text: réplique affichée.
        name: nom affiché avec cette réplique.
        choices: choix proposés (textes et choix d'origine), vide sinon.
        selected: choix sélectionné.
        ended: le dialogue est fini.
        path: chemins (dans ``steps``) des étapes et choix déjà passés.
    """

    def __init__(self, steps: list, *, test: Callable[[Any], bool] = lambda c: True,
                 run: Callable[[Any], bool] = lambda a: True,
                 lookup: Callable[[str], list] = lambda k: [], speaker: str = "",
                 localize: Callable[[str], str] = lambda s: s,
                 warn: Callable[[str], None] = lambda m: None) -> None:
        self.steps = steps
        self.speaker = speaker
        self._test, self._run, self._lookup = test, run, lookup
        self._localize, self._warn = localize, warn
        self.text = ""
        self.name = speaker
        self.choices: list[tuple[str, dict]] = []
        self.selected = 0
        self.ended = False
        self.path: list[Path] = []
        self._stack: list[list] = []
        self._after: dict | None = None
        self._choice_paths: list[Path] = []

    def start(self) -> bool:
        """Va à la première réplique (ou aux premiers choix).

        Returns:
            ``False`` si le dialogue n'a rien à montrer.
        """
        self._stack = [[self.steps, 0, ()]]
        return self._next()

    def advance(self) -> bool:
        """Après une réplique : ses actions, puis la suite.

        Returns:
            ``False`` si le dialogue est fini (ou arrêté par une action).
        """
        if self.choices:
            return self.choose(self.selected)
        after, self._after = self._after, None
        if after is not None and not self._finish(after):
            return False
        return self._next()

    def select(self, step: int) -> None:
        """Sélectionne le choix suivant (``step`` = 1) ou précédent (-1)."""
        if self.choices:
            self.selected = (self.selected + step) % len(self.choices)

    def choose(self, index: int) -> bool:
        """Valide le choix ``index`` : ses actions, ses étapes (``then``), puis la suite.

        Returns:
            ``False`` si le dialogue est fini (ou arrêté par une action), ou
            s'il n'y a pas de tel choix.
        """
        if not 0 <= index < len(self.choices):
            return False
        _text, choice = self.choices[index]
        where = self._choice_paths[index]
        self.path.append(where)
        self.choices = []
        if not self._finish(choice):
            return False
        then = choice.get("then")
        if isinstance(then, list) and then:
            self._stack.append([then, 0, (*where, "then")])
        return self._next()

    # --- interne --------------------------------------------------------------------

    def _finish(self, node: dict) -> bool:
        if node.get("actions") is not None and not self._run(node["actions"]):
            return False
        if node.get("end"):
            self.ended = True
            return False
        goto = node.get("goto")
        if isinstance(goto, str) and goto:
            steps = self._lookup(goto)
            if not steps:
                self._warn(f"suite inconnue « {goto} »")
            self._stack[:] = [[steps, 0, ("goto", goto)]]
        return True

    def _next(self) -> bool:
        stack = self._stack
        budget = MAX_STEPS
        while stack:
            budget -= 1
            if budget < 0:
                self._warn("trop d'étapes sans réplique, arrêté")
                break
            frame = stack[-1]
            steps, i, prefix = frame
            if i >= len(steps):
                stack.pop()
                continue
            frame[1] = i + 1
            step, here = steps[i], (*prefix, i)
            sort = kind(step)
            if sort is None:
                self._warn(f"étape illisible {step!r}")
                continue
            if isinstance(step, str):
                self.path.append(here)
                self.text, self.name, self._after = step, self.speaker, None
                return True
            if sort == "branch":
                side = "then" if self._test(step.get("if", True)) else "else"
                branch = step.get(side)
                if isinstance(branch, list) and branch:
                    stack.append([branch, 0, (*here, side)])
                continue
            if "if" in step and not self._test(step["if"]):
                continue
            self.path.append(here)
            name = self._localize(str(step["speaker"])) if step.get("speaker") else self.speaker
            if sort == "line":
                self.text, self.name, self._after = str(step["text"]), name, step
                return True
            if sort == "choice":
                options, paths = [], []
                for j, c in enumerate(step.get("choices") or []):
                    if isinstance(c, dict) and ("if" not in c or self._test(c["if"])):
                        options.append((str(c.get("text", "")), c))
                        paths.append((*here, "choices", j))
                if not options:
                    continue
                if step.get("text"):
                    self.text, self.name = str(step["text"]), name
                self.choices, self.selected, self._after = options, 0, None
                self._choice_paths = paths
                return True
            if not self._finish(step):                     # "do" : actions seules
                return False
        self.ended = True
        return False


# --- édition de la structure ------------------------------------------------------------
#
# Un chemin désigne une étape (``(2,)``, ``(1, "then", 0)``), un choix
# (``(1, "choices", 0)``) ou une liste d'étapes (``()``, ``(1, "else")``,
# ``(1, "choices", 0, "then")``).

def node_at(steps: list, path: Path) -> Any:
    """Étape, choix ou liste au chemin ``path`` (``None`` s'il n'existe pas)."""
    node: Any = steps
    for part in path:
        if isinstance(part, int) and isinstance(node, list) and 0 <= part < len(node):
            node = node[part]
        elif isinstance(part, str) and isinstance(node, dict) and part in node:
            node = node[part]
        else:
            return None
    return node


def _list_at(steps: list, path: Path, create: bool = False) -> list | None:
    if not path:
        return steps
    parent = node_at(steps, path[:-1])
    key = path[-1]
    if isinstance(parent, dict) and isinstance(key, str):
        if create and not isinstance(parent.get(key), list):
            parent[key] = []
        value = parent.get(key)
        return value if isinstance(value, list) else None
    return None


def insert(steps: list, list_path: Path, index: int, node: Any) -> Path:
    """Insère ``node`` dans la liste ``list_path`` (créée au besoin) ; rend son chemin."""
    target = _list_at(steps, list_path, create=True)
    if target is None:
        raise ValueError(f"pas de liste au chemin {list_path!r}")
    index = max(0, min(index, len(target)))
    target.insert(index, node)
    return (*list_path, index)


def remove(steps: list, path: Path) -> Any:
    """Retire l'étape ou le choix au chemin ``path`` ; le rend."""
    target = _list_at(steps, path[:-1])
    if target is None or not 0 <= path[-1] < len(target):
        raise ValueError(f"rien au chemin {path!r}")
    return target.pop(path[-1])


def move(steps: list, path: Path, delta: int) -> Path | None:
    """Déplace l'étape ou le choix d'un cran (``delta`` = -1 : vers le haut) ;
    rend son nouveau chemin (``None`` : déjà au bout)."""
    target = _list_at(steps, path[:-1])
    i = path[-1]
    if target is None or not 0 <= i + delta < len(target):
        return None
    target[i], target[i + delta] = target[i + delta], target[i]
    return (*path[:-1], i + delta)


def set_field(steps: list, path: Path, key: str, value: Any) -> None:
    """Change un réglage de l'étape ou du choix ``path`` (``None`` : le retire).

    Une réplique écrite comme simple texte devient ``{"text": …}``.
    """
    node = node_at(steps, path)
    if isinstance(node, str):
        node = {"text": node}
        _list_at(steps, path[:-1])[path[-1]] = node
    if not isinstance(node, dict):
        raise ValueError(f"rien à régler au chemin {path!r}")
    if value is None or value is False and key == "end":
        node.pop(key, None)
    else:
        node[key] = value


def text_path(steps: list, path: Path) -> Path | None:
    """Chemin du texte de l'étape ou du choix ``path`` (``None`` : pas de texte)."""
    node = node_at(steps, path)
    if isinstance(node, str):
        return path
    if isinstance(node, dict) and kind(node) in ("line", "choice") or (
            isinstance(node, dict) and path and path[-2:-1] == ("choices",)):
        return (*path, "text")
    return None


# --- branches impossibles à atteindre -----------------------------------------------------

def _fact(condition: Any) -> tuple[tuple[str, str], bool] | None:
    """``((entité, variable), valeur)`` d'une condition simple, ``None`` sinon."""
    if isinstance(condition, str) and condition.lstrip("!"):
        return ("", condition.lstrip("!")), not condition.startswith("!")
    if isinstance(condition, dict) and isinstance(condition.get("if"), str) and not any(
            k in condition for k in ("eq", "ne", "lt", "le", "gt", "ge", "in")):
        name = condition["if"]
        return (str(condition.get("entity", "")), name.lstrip("!")), not name.startswith("!")
    if isinstance(condition, dict) and set(condition) == {"not"}:
        inner = _fact(condition["not"])
        return (inner[0], not inner[1]) if inner else None
    return None


def _known(condition: Any, facts: dict) -> bool | None:
    """Valeur certaine d'une condition, d'après ce qu'on sait déjà (``None`` : inconnue)."""
    if isinstance(condition, bool):
        return condition
    fact = _fact(condition)
    if fact is None or fact[0] not in facts:
        return None
    return facts[fact[0]] == fact[1]


def _apply(actions: Any, facts: dict) -> dict:
    """Ce qu'on sait encore après des actions (une variable changée est oubliée,
    ou connue si elle reçoit vrai ou faux)."""
    facts = dict(facts)
    for action in actions if isinstance(actions, list) else [actions]:
        if not isinstance(action, dict) or not isinstance(action.get("var"), str):
            continue
        var = (str(action.get("entity", "")), action["var"])
        value = action.get("value", True)
        if action.get("action") == "set" and isinstance(value, bool) and "if" not in action:
            facts[var] = value
        else:
            facts.pop(var, None)
    return facts


def unreachable(value: Any) -> dict[Path, str]:
    """Étapes, choix et branches impossibles à atteindre : chemin → raison.

    Raisons : ``"after_end"`` (après une fin ou un ``goto`` toujours pris),
    ``"never"`` (sa condition est toujours fausse à cet endroit : par exemple
    ``"!vu"`` dans la branche ``"vu"``), ``"branch_never"`` (branche ``then``
    ou ``else`` jamais prise).
    """
    found: dict[Path, str] = {}

    def stops(node: dict) -> bool:
        return bool(node.get("end")) or bool(node.get("goto"))

    def walk(steps: Any, prefix: Path, facts: dict) -> tuple[bool, dict]:
        """Rend (le dialogue peut-il continuer après cette liste, faits à la sortie)."""
        if not isinstance(steps, list):
            return True, facts
        alive = True
        for i, step in enumerate(steps):
            here = (*prefix, i)
            if not alive:
                found[here] = "after_end"
                continue
            sort = kind(step)
            if sort is None or isinstance(step, str):
                continue
            known = _known(step.get("if"), facts) if "if" in step else True
            if sort == "branch":
                fact = _fact(step.get("if"))
                ends = []
                outs = []
                for side, truth in (("then", True), ("else", False)):
                    if known is not None and known != truth:
                        if step.get(side):
                            found[(*here, side)] = "branch_never"
                        continue
                    inner = dict(facts)
                    if fact is not None:
                        inner[fact[0]] = fact[1] == truth
                    cont, out = walk(step.get(side) or [], (*here, side), inner)
                    ends.append(cont)
                    if cont:
                        outs.append(out)
                alive = any(ends)
                facts = _merge(outs) if outs else facts
                continue
            if known is False:
                found[here] = "never"
                continue
            if sort == "choice":
                outs, any_open = [], False
                for j, choice in enumerate(step.get("choices") or []):
                    there = (*here, "choices", j)
                    if not isinstance(choice, dict):
                        continue
                    if "if" in choice and _known(choice["if"], facts) is False:
                        found[there] = "never"
                        continue
                    inner = _apply(choice.get("actions", []), facts)
                    if stops(choice):
                        continue
                    cont, out = walk(choice.get("then") or [], (*there, "then"), inner)
                    if cont:
                        any_open = True
                        outs.append(out)
                may_skip = known is None or not step.get("choices")
                alive = any_open or may_skip
                facts = _merge(outs + ([facts] if may_skip else [])) if alive else facts
                continue
            after = _apply(step.get("actions", []), facts)
            if stops(step) and known is True:
                alive = False
            facts = after if known is True else _merge([facts, after])
        return alive, facts

    walk(as_steps(value), (), {})
    return found


def _merge(all_facts: list[dict]) -> dict:
    """Ce qui est vrai sur tous les chemins."""
    if not all_facts:
        return {}
    first, *rest = all_facts
    return {k: v for k, v in first.items() if all(f.get(k, not v) == v for f in rest)}
