"""Quêtes du jeu : le format de ``quests/*.json`` (pur Python).

Chaque fichier décrit une quête ; son nom de fichier est son identifiant
(``quests/pont.json`` → ``pont``) :

.. code-block:: json

    {"title": "quest.pont", "description": "quest.pont.desc",
     "steps": ["quest.pont.1", "quest.pont.2"]}

``title``, ``description`` et chaque étape sont des textes, ou des clés de
texte des fichiers de langue (traduites par la langue du jeu). Le
QuestManager (:mod:`orvyx.runtime.managers.quests`) tient le journal du
joueur ; ce module ne fait que lire et vérifier le format.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

#: Dossier des quêtes, dans le projet.
FOLDER = "quests"
#: Réglages d'une quête.
KEYS = ("title", "description", "steps")
#: Valeurs par défaut.
DEFAULTS: dict[str, Any] = {"title": "", "description": "", "steps": []}
#: Identifiant valide : lettres, chiffres, ``_`` et ``-`` (c'est un nom de fichier).
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def quest(data: dict) -> dict:
    """Quête complétée par les valeurs par défaut (étapes : des textes)."""
    out = {**DEFAULTS, **{k: v for k, v in data.items() if k in KEYS}}
    steps = out.get("steps")
    out["steps"] = [str(s) for s in steps] if isinstance(steps, list) else []
    return out


def read(text: str) -> dict:
    """Quête lue dans le texte d'un fichier ``quests/*.json``.

    Raises:
        ValueError: JSON invalide, ou pas un objet.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON invalide : {e}") from e
    if not isinstance(data, dict):
        raise ValueError("un objet JSON est attendu")
    return data


def load(root: str | Path) -> tuple[dict[str, dict], dict[str, str]]:
    """Quêtes du projet : ``({id: quête complétée}, {fichier: erreur})``."""
    folder = Path(root) / FOLDER
    found: dict[str, dict] = {}
    errors: dict[str, str] = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        try:
            found[path.stem] = quest(read(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            errors[path.name] = str(e)
    return found, errors


def validate(data: Any) -> list[str]:
    """Problèmes d'une quête (liste vide : tout va bien)."""
    if not isinstance(data, dict):
        return ["un objet JSON est attendu"]
    problems = [f"réglage inconnu : {k}" for k in data if k not in KEYS]
    for key in ("title", "description"):
        if key in data and not isinstance(data[key], str):
            problems.append(f"« {key} » doit être un texte")
    if not data.get("title"):
        problems.append("la quête n'a pas de titre")
    steps = data.get("steps", [])
    if not isinstance(steps, list) or not all(isinstance(s, str) for s in steps):
        problems.append("« steps » attend une liste de textes")
    return problems


def journal(value: Any) -> dict[str, dict]:
    """Journal lu dans la mémoire de la partie : ``{id: {"step": n, "done": bool}}``."""
    found: dict[str, dict] = {}
    if isinstance(value, dict):
        for key, entry in value.items():
            if isinstance(entry, dict):
                step = entry.get("step", 0)
                found[str(key)] = {"step": int(step) if isinstance(step, int) else 0,
                                   "done": bool(entry.get("done", False))}
    return found
