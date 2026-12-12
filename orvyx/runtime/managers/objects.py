"""ObjectManager : tout ce qui n'est pas une entité (coffres, décors, objets).

Un objet est une entité de la scène avec un ``Sprite`` mais sans rôle
d'entité (voir :mod:`orvyx.runtime.roles`). Il est dessiné comme dans ScenEd
et suit sa position dans la scène (qu'un script ou une sous-entité peut changer).
"""

from __future__ import annotations

from dataclasses import dataclass

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import Drawable
from orvyx.runtime.sprites import create_sprite, sync_sprite


@dataclass
class GameObject:
    """Un objet de la scène.

    Attributes:
        entity: l'entité de la scène.
        drawable: son image, ``None`` si elle n'en a pas (image illisible).
    """

    entity: EntityData
    drawable: Drawable | None = None

    def has_tag(self, tag: str) -> bool:
        """L'objet porte-t-il ``tag`` (casse ignorée) ?"""
        return tag.lower() in {t.strip().lower() for t in self.entity.tags}


class ObjectManager(Manager):
    """Objets de la scène courante.

    Événements : écoute ``"scene.loaded"`` (reconstruit les objets).

    Attributes:
        objects: objets, dans l'ordre de la scène.
    """

    name = "objects"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.objects: list[GameObject] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)
        self.engine.events.subscribe("entity.added", self._add)

    def shutdown(self) -> None:
        """Retire les objets."""
        self.clear()

    def clear(self) -> None:
        """Retire les objets et leurs images."""
        animation = getattr(self.engine, "animation", None)
        for obj in self.objects:
            if animation is not None:
                animation.detach(obj.entity)
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self.objects.clear()

    def update(self, dt: float) -> None:
        """Recale les images sur la position des objets."""
        for obj in self.objects:
            if obj.drawable is not None:
                sync_sprite(obj.drawable, obj.entity, self.engine)

    def find(self, uid: str) -> GameObject | None:
        """Objet d'uid ``uid``."""
        return next((o for o in self.objects if o.entity.uid == uid), None)

    def with_tag(self, tag: str) -> list[GameObject]:
        """Objets portant ``tag``."""
        return [o for o in self.objects if o.has_tag(tag)]

    def refresh(self, entity: EntityData) -> bool:
        """Redessine l'objet ``entity`` (son image a changé : un coffre ouvert).

        Returns:
            ``False`` si ce n'est pas un objet de la scène.
        """
        obj = self.find(entity.uid)
        if obj is None:
            return False
        if obj.drawable is not None:
            obj.drawable.delete()
        obj.drawable = create_sprite(self.engine, self, entity)
        return True

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            self._add(entity)

    def _add(self, entity: EntityData) -> None:
        if entity.get_component("TilemapRenderer") is not None or not roles.is_object(entity) \
                or self.find(entity.uid) is not None:
            return
        self.objects.append(GameObject(entity, create_sprite(self.engine, self, entity)))

    def _on_removed(self, entity: EntityData) -> None:
        for obj in [o for o in self.objects if o.entity is entity]:
            animation = getattr(self.engine, "animation", None)
            if animation is not None:
                animation.detach(entity)
            if obj.drawable is not None:
                obj.drawable.delete()
            self.objects.remove(obj)
