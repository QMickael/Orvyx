"""Objets du jeu : le format de ``items/*.json`` (pur Python).

Chaque fichier décrit un objet ; son nom de fichier est l'identifiant de
l'objet (``items/potion.json`` → ``potion``) :

.. code-block:: json

    {"name": "item.potion", "description": "item.potion.desc",
     "icon": "assets/items/potion.png", "stack": true, "price": 10,
     "use": [{"action": "heal", "amount": 3}], "consume": true}

- ``name``, ``description`` : textes, ou clés de texte des fichiers de langue
  (traduites par la langue du jeu) ;
- ``icon`` : image affichée dans l'inventaire ;
- ``stack`` : on peut en avoir plusieurs (sinon, un seul : une clé, une épée) ;
- ``price`` : prix, pour la boutique ;
- ``use`` : actions quand le joueur l'utilise (voir :mod:`orvyx.runtime.actions`,
  ``"self"`` : le joueur) ; sans actions, l'objet ne s'utilise pas ;
- ``consume`` : l'utiliser le retire (une potion), sinon il reste (une carte).

L'InventoryManager (:mod:`orvyx.runtime.managers.inventory`) tient
l'inventaire du joueur ; ce module ne fait que lire et vérifier le format
(les éditeurs s'en servent aussi).
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from orvyx.runtime import actions as fmt

#: Dossier des objets, dans le projet.
FOLDER = "items"
#: Réglages d'un objet.
KEYS = ("name", "description", "icon", "stack", "price", "use", "consume")
#: Valeurs par défaut.
DEFAULTS: dict[str, Any] = {"name": "", "description": "", "icon": "", "stack": True,
                            "price": 0, "use": [], "consume": True}
#: Identifiant valide : lettres, chiffres, ``_`` et ``-`` (c'est un nom de fichier).
ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]+$")


def item(data: dict) -> dict:
    """Objet complété par les valeurs par défaut."""
    return {**DEFAULTS, **{k: v for k, v in data.items() if k in KEYS}}


def read(text: str) -> dict:
    """Objet lu dans le texte d'un fichier ``items/*.json``.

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
    """Objets du projet : ``({id: objet complété}, {fichier: erreur})``."""
    folder = Path(root) / FOLDER
    found: dict[str, dict] = {}
    errors: dict[str, str] = {}
    for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
        try:
            found[path.stem] = item(read(path.read_text(encoding="utf-8")))
        except (OSError, ValueError) as e:
            errors[path.name] = str(e)
    return found, errors


def validate(data: Any) -> list[str]:
    """Problèmes d'un objet (liste vide : tout va bien)."""
    if not isinstance(data, dict):
        return ["un objet JSON est attendu"]
    problems = [f"réglage inconnu : {k}" for k in data if k not in KEYS]
    for key in ("name", "description", "icon"):
        if key in data and not isinstance(data[key], str):
            problems.append(f"« {key} » doit être un texte")
    for key in ("stack", "consume"):
        if key in data and not isinstance(data[key], bool):
            problems.append(f"« {key} » doit être vrai ou faux")
    price = data.get("price", 0)
    if isinstance(price, bool) or not isinstance(price, (int, float)) or price < 0:
        problems.append("« price » doit être un nombre positif")
    if "use" in data:
        problems += [f"use : {p}" for p in fmt.validate(data["use"])]
    return problems


def counts(value: Any) -> dict[str, int]:
    """Inventaire lu dans la mémoire de la partie : ``{id: nombre}`` (une liste
    d'anciennes parties compte chaque nom)."""
    if isinstance(value, dict):
        return {str(k): int(v) for k, v in value.items()
                if isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0}
    if isinstance(value, list):
        found: dict[str, int] = {}
        for name in value:
            found[str(name)] = found.get(str(name), 0) + 1
        return found
    return {}
