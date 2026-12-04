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
