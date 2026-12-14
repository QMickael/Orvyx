"""prefab.py — modèles d'entités (« prefabs ») : une entité réutilisable,
enregistrée seule dans un fichier ``prefabs/<nom>.entity``.

Un modèle sert à faire apparaître des entités pendant le jeu (action
``spawn``, composant ``Spawner`` « Générateur ») : 20 gobelins d'une vague,
une voiture adverse, un renfort. Dans ScenEd, une entité s'enregistre comme
modèle (menu de la hiérarchie), et un modèle se glisse dans la vue.

Le fichier contient l'entité au format des scènes (composants et
sous-entités), sa racine ramenée en (0, 0) : les sous-entités gardent leur
place par rapport à elle. Chaque copie reçoit de nouveaux uid.
"""
from __future__ import annotations

import json
from pathlib import Path

from orvyx.core.fileio import atomic_write_json
from orvyx.core.scene import EntityData

#: Extension des fichiers de modèles, et dossier conseillé dans un projet.
EXTENSION = ".entity"
FOLDER = "prefabs"
FORMAT = 1


def to_data(entity: EntityData) -> dict:
    """Contenu du fichier d'un modèle fait d'après ``entity`` (non modifiée)."""
    copy = EntityData.from_dict(entity.to_dict())
    copy.move_by(-entity.x, -entity.y)
    return {"format": FORMAT, "entity": copy.to_dict()}


def save(entity: EntityData, path: str | Path) -> None:
    """Enregistre ``entity`` (et ses sous-entités) comme modèle dans ``path``."""
    atomic_write_json(path, to_data(entity))


def from_data(data: dict) -> EntityData:
    """Entité d'un modèle lu (``data`` : contenu du fichier).

    Raises:
        ValueError: le contenu n'est pas un modèle.
    """
    if not isinstance(data, dict) or not isinstance(data.get("entity"), dict):
        raise ValueError("ce fichier n'est pas un modèle d'entité")
    return EntityData.from_dict(data["entity"])


def load(path: str | Path) -> EntityData:
    """Modèle lu dans ``path``, tel qu'enregistré (racine en (0, 0)).

    Raises:
        OSError: fichier illisible.
        ValueError: le fichier n'est pas un modèle.
    """
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        raise ValueError(f"JSON invalide : {e}") from e
    return from_data(data)


def instantiate(template: EntityData, x: float, y: float, name: str = "") -> EntityData:
    """Copie de ``template`` posée en ``(x, y)``, avec de nouveaux uid.

    Args:
        template: le modèle (racine en (0, 0)), non modifié.
        x: position de la copie, dans le monde.
        y: position de la copie (y vers le bas).
        name: nom de la copie (par défaut celui du modèle).
    """
    copy = EntityData.from_dict(template.to_dict())
    copy.renew_uids()
    copy.move_by(x - template.x, y - template.y)
    if name:
        copy.name = name
    return copy
