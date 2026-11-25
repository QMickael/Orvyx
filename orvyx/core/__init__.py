"""
orvyx.core
══════════
Modèles de données partagés entre l'éditeur (OrvyxEd) et l'engine (Pyglet/Pymunk).
Zéro dépendance Qt / Pyglet (stdlib, plus Pillow pour les sprites).
"""
from .undo import SnapshotUndo, UndoCommand, UndoStack
from .scene import SceneDocument, EntityData, ComponentData
from .tilemap import (
    TilemapDocument,
    TileLayer,
    ObjectLayer,
    ImageLayer,
    TilesetRef,
    TilemapObject,
    AnyLayer,
)

__all__ = [
    "SceneDocument",
    "EntityData",
    "ComponentData",
    "TilemapDocument",
    "TileLayer",
    "ObjectLayer",
    "ImageLayer",
    "TilesetRef",
    "TilemapObject",
    "UndoStack",
    "UndoCommand",
    "SnapshotUndo",
    "AnyLayer",
]