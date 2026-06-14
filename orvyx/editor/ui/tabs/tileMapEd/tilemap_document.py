"""
tilemap_document.py
═══════════════════
Stub de compatibilité — redirige vers orvyx.core.tilemap.

Le modèle de données tilemap est désormais dans orvyx/core/tilemap.py
afin d'être partagé entre OrvyxEd et l'engine Pyglet/Pymunk.

Tous les imports existants du type :
    from .tilemap_document import TilemapDocument, TileLayer, ...
continuent de fonctionner sans modification.
"""
from orvyx.core.tilemap import (   # noqa: F401  (re-export)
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