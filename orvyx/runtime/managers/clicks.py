"""ClickManager : entités sur lesquelles on clique pendant le jeu.

Une entité avec un composant ``Clickable`` (« Cliquable ») réagit au clic
gauche de la souris : elle exécute ses actions ``on_click`` (un drapeau
« vague suivante », un levier, un objet d'un jeu d'aventure). Les
emplacements et les tours de tower defense (``BuildSpot``, ``Tower``, voir
:mod:`orvyx.runtime.managers.towers`) se cliquent de la même façon.

La zone cliquable est le collider de l'entité, sinon un carré de ``size``
pixels centré sur elle. Sous la souris, l'entité dont le centre est le plus
proche l'emporte. Le jeu en pause (un menu ouvert) ne reçoit pas de clic.

Publie ``"entity.clicked"`` (entité).
"""

from __future__ import annotations

import math

from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.health import Box, collider_box

#: Composants qui rendent une entité cliquable.
CLICK_COMPONENTS = ("Clickable", "BuildSpot", "Tower")
#: Côté du carré cliquable d'une entité sans collider ni réglage ``size`` (pixels).
DEFAULT_SIZE = 24.0


def click_box(entity: EntityData) -> Box | None:
    """Zone cliquable de ``entity`` dans le monde (``None`` : pas cliquable)."""
    component = next((entity.get_component(t) for t in CLICK_COMPONENTS
                      if entity.has_component(t)), None)
    if component is None:
        return None
    if entity.has_component("BoxCollider") or entity.has_component("CircleCollider"):
        return collider_box(entity)
    half = max(1.0, float(component.props.get("size", DEFAULT_SIZE) or DEFAULT_SIZE)) / 2
    return Box(entity.x - half, entity.y - half, entity.x + half, entity.y + half)


class ClickManager(Manager):
    """Clics de la souris sur les entités (``engine.clicks``)."""

    name = "clicks"
    pausable = True

    def update(self, dt: float) -> None:
        """Un clic dans la fenêtre : l'entité cliquable qui est dessous réagit."""
        inp = getattr(self.engine, "input", None)
        camera = getattr(self.engine, "camera", None)
        if inp is None or camera is None or not inp.clicked or inp.mouse is None:
            return
        mx, my = inp.mouse
        x, y = camera.screen_to_world(mx, self.engine.view_size[1] - my)
        entity = self.entity_at(x, y)
        if entity is not None:
            self.click(entity)

    def entity_at(self, x: float, y: float) -> EntityData | None:
        """Entité cliquable sous le point du monde ``(x, y)`` (``None`` : aucune)."""
        scene = self.engine.scene
        if scene is None:
            return None
        best, best_distance = None, math.inf
        for entity in scene.all_entities():
            box = click_box(entity)
            if box is None or not (box.x0 <= x <= box.x1 and box.y0 <= y <= box.y1):
                continue
            cx, cy = box.center
            distance = math.hypot(cx - x, cy - y)
            if distance < best_distance:
                best, best_distance = entity, distance
        return best

    def click(self, entity: EntityData) -> None:
        """Fait comme si l'on avait cliqué sur ``entity`` : ``"entity.clicked"``,
        puis ses actions ``on_click``."""
        self.engine.events.emit("entity.clicked", entity)
        component = entity.get_component("Clickable")
        actions = component.props.get("on_click") if component is not None else None
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=entity, source=f"clic sur {entity.name}")
