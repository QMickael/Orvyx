"""
orvyx.core
══════════
Modèles de données partagés entre l'éditeur (OrvyxEd) et l'engine (Pyglet/Pymunk).
Zéro dépendance Qt / Pyglet (stdlib, plus Pillow pour les sprites).
"""
from .scene import SceneDocument, EntityData, ComponentData
from .tilemap import (
    TilemapDocument,
    TileLayer,
    ObjectLayer,
    ImageLayer,
    TilesetRef,
    TilemapObject,
    UndoStack,
    UndoCommand,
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
    "AnyLayer",
]