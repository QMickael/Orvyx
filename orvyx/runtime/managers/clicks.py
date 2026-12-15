"""ClickManager : entités sur lesquelles on clique pendant le jeu.

Une entité avec un composant ``Clickable`` (« Cliquable ») réagit au clic
gauche de la souris : elle exécute ses actions ``on_click`` (un drapeau
« vague suivante », un levier, un objet d'un jeu d'aventure). Les
emplacements et les tours de tower defense (``BuildSpot``, ``Tower``, voir
:mod:`orvyx.runtime.managers.towers`) se cliquent de la même façon.

La zone cliquable est le collider de l'entité, sinon un carré de ``size``
pixels centré sur elle. Sous la souris, l'entité dont le centre est le plus
proche l'emporte. Le jeu en pause (un menu ouvert) ne reçoit pas de clic.

Sans souris — à la manette ou au clavier —, quand la scène n'a pas de joueur
à diriger (un tower defense), les directions (``move_*``) passent d'une
entité cliquable à la plus proche dans cette direction, encadrée, et
``confirm`` la « clique » (pas en vue libre : elles déplacent la vue). Bouger
la souris retire le cadre.

Publie ``"entity.clicked"`` (entité) et ``"click.focused"`` (entité ou
``None``).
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

#: Directions qui déplacent le cadre : action → vecteur (y vers le bas).
DIRECTIONS = {"move_left": (-1.0, 0.0), "move_right": (1.0, 0.0),
              "move_up": (0.0, -1.0), "move_down": (0.0, 1.0)}
#: Écart de côté compté plus cher que la distance dans la direction voulue.
SIDE_COST = 2.0
#: Couleur du cadre (celle de la ligne choisie d'un menu) et épaisseur (pixels).
FOCUS_COLOR = (255, 217, 102, 255)
FOCUS_WIDTH = 2.0
#: Marge autour de la zone cliquable (pixels de l'écran).
FOCUS_MARGIN = 3.0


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


def _direction_score(origin: tuple[float, float], target: tuple[float, float],
                     direction: tuple[float, float]) -> float | None:
    """Coût pour aller de ``origin`` à ``target`` dans ``direction`` (``None`` :
    pas dans cette direction)."""
    dx, dy = target[0] - origin[0], target[1] - origin[1]
    ahead = dx * direction[0] + dy * direction[1]
    side = abs(dx * direction[1] - dy * direction[0])
    if ahead <= 0 or side > ahead * 2:        # derrière, ou trop de côté
        return None
    return ahead + side * SIDE_COST


class ClickManager(Manager):
    """Clics de la souris sur les entités (``engine.clicks``), et choix au
    stick ou aux flèches (:attr:`focus`).

    Attributes:
        focus: entité encadrée (``None`` : aucune).
    """

    name = "clicks"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.focus: EntityData | None = None
        self._frame: list = []

    def setup(self) -> None:
        """Oublie le cadre quand la scène change."""
        self.engine.events.subscribe("scene.loaded", lambda *_: self.set_focus(None))

    def shutdown(self) -> None:
        """Retire le cadre."""
        self._clear_frame()
        self.focus = None

    def update(self, dt: float) -> None:
        """Un clic dans la fenêtre : l'entité cliquable qui est dessous réagit ;
        sans souris, les directions et ``confirm`` choisissent et cliquent."""
        inp = getattr(self.engine, "input", None)
        camera = getattr(self.engine, "camera", None)
        if inp is None or camera is None:
            return
        if self.focus is not None and (inp.mouse_moved or not self._alive(self.focus)):
            self.set_focus(None)
        if inp.clicked and inp.mouse is not None:
            mx, my = inp.mouse
            x, y = camera.screen_to_world(mx, self.engine.view_size[1] - my)
            entity = self.entity_at(x, y)
            if entity is not None:
                self.click(entity)
            return
        if self.navigates():
            self._navigate(inp)
        self._draw_frame()

    # --- choix au stick ---------------------------------------------------

    def navigates(self) -> bool:
        """Les directions choisissent-elles les entités cliquables ? (Oui quand la
        scène n'a pas de joueur à diriger, sauf en vue libre : elles déplacent
        alors la vue.)"""
        if self.engine.scene is None or getattr(getattr(self.engine, "camera", None),
                                                "free", False):
            return False
        entities = getattr(self.engine, "entities", None)
        return entities is None or entities.player is None

    def clickables(self) -> list[EntityData]:
        """Les entités cliquables de la scène."""
        scene = self.engine.scene
        if scene is None:
            return []
        return [e for e in scene.all_entities() if click_box(e) is not None]

    def set_focus(self, entity: EntityData | None) -> None:
        """Encadre ``entity`` (``None`` : plus rien) ; événement ``"click.focused"``."""
        if entity is self.focus:
            return
        self.focus = entity
        self.engine.events.emit("click.focused", entity)
        if entity is None:
            self._clear_frame()

    def move_focus(self, direction: tuple[float, float]) -> EntityData | None:
        """Passe à l'entité cliquable la plus proche dans ``direction`` (``(dx,
        dy)``, y vers le bas) ; sans cadre, encadre la plus proche du centre de
        la vue.

        Returns:
            L'entité encadrée (la même s'il n'y a rien dans cette direction).
        """
        candidates = self.clickables()
        if not candidates:
            return None
        if self.focus is None or self.focus not in candidates:
            camera = getattr(self.engine, "camera", None)
            width, height = self.engine.view_size
            cx, cy = camera.screen_to_world(width / 2, height / 2) if camera is not None \
                else (0.0, 0.0)
            best = min(candidates, key=lambda e: math.hypot(click_box(e).center[0] - cx,
                                                            click_box(e).center[1] - cy))
            self.set_focus(best)
            return best
        origin = click_box(self.focus).center
        scored = [(score, e) for e in candidates if e is not self.focus
                  for score in [_direction_score(origin, click_box(e).center, direction)]
                  if score is not None]
        if scored:
            self.set_focus(min(scored, key=lambda pair: pair[0])[1])
        return self.focus

    def _navigate(self, inp) -> None:
        for action, direction in DIRECTIONS.items():
            if inp.pressed(action):
                self.move_focus(direction)
                return
        if inp.pressed("confirm"):
            if self.focus is None:
                self.move_focus((0.0, 0.0))
                return
            focus = self.focus
            inp.consume()                     # le menu qui s'ouvre ne reçoit pas ce « confirm »
            self.click(focus)

    def _alive(self, entity: EntityData) -> bool:
        scene = self.engine.scene
        return scene is not None and click_box(entity) is not None and \
            any(e is entity for e in scene.all_entities())

    def _draw_frame(self) -> None:
        render = getattr(self.engine, "render", None)
        camera = getattr(self.engine, "camera", None)
        if self.focus is None or render is None or camera is None or render.ui_batch is None:
            return
        box = click_box(self.focus)
        x0, y0 = camera.world_to_screen(box.x0, box.y0)
        x1, y1 = camera.world_to_screen(box.x1, box.y1)
        x0, y0 = min(x0, x1) - FOCUS_MARGIN, min(y0, y1) - FOCUS_MARGIN
        w = abs(x1 - x0) + FOCUS_MARGIN
        h = abs(y1 - y0) + FOCUS_MARGIN
        w, h = max(w, 1.0), max(h, 1.0)
        t = FOCUS_WIDTH
        sides = ((x0, y0, w, t), (x0, y0 + h - t, w, t), (x0, y0, t, h), (x0 + w - t, y0, t, h))
        if not self._frame:
            self._frame = [render.add_rect(self, *side, FOCUS_COLOR, layer=-1) for side in sides]
        for widget, (x, y, sw, sh) in zip(self._frame, sides):
            widget.set(x=x, y=y, width=sw, height=sh, visible=True)

    def _clear_frame(self) -> None:
        for widget in self._frame:
            widget.delete()
        self._frame = []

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
