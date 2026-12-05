"""AnimationManager : anime les entités qui ont un composant ``Animation``.

La planche est découpée en ``columns`` × ``rows`` images de même taille :
une ligne par direction (``directions``, dans l'ordre des lignes), une
colonne par image. Un clip (``idle``, ``walk``) est la liste des colonnes à
enchaîner, à ``fps`` images par seconde.

Les autres managers attachent leurs entités (:meth:`attach`), choisissent le
clip et la direction (:meth:`play`) et les détachent quand ils les retirent
(:meth:`detach`) ; celui-ci fait avancer le temps et change l'image affichée.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import ANCHOR_CENTER, Drawable

log = logging.getLogger(__name__)

#: Clips lus dans le composant Animation (nom du clip = nom de la propriété).
CLIP_NAMES = ("idle", "walk", "attack")
DEFAULT_DIRECTIONS = ("down", "left", "right", "up")


def parse_frames(text: str) -> list[int]:
    """``"1, 2"`` → ``[1, 2]`` ; les valeurs invalides sont ignorées."""
    frames = []
    for part in str(text).replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            frames.append(int(part))
    return frames


@dataclass
class AnimationState:
    """Animation d'une entité.

    Attributes:
        entity: l'entité animée.
        drawable: son image.
        sheet: fichier de la planche.
        frame_size: taille d'une image de la planche, en pixels.
        directions: nom de la direction de chaque ligne.
        clips: colonnes de chaque clip.
        fps: images par seconde.
        clip: clip en cours.
        direction: direction en cours.
        time: temps écoulé dans le clip, en secondes.
    """

    entity: EntityData
    drawable: Drawable
    sheet: Path
    frame_size: tuple[int, int]
    directions: list[str]
    clips: dict[str, list[int]]
    fps: float
    clip: str = "idle"
    direction: str = ""
    time: float = 0.0

    @property
    def column(self) -> int:
        """Colonne de l'image courante."""
        frames = self.clips.get(self.clip) or self.clips.get("idle") or [0]
        return frames[int(self.time * self.fps) % len(frames)]

    @property
    def row(self) -> int:
        """Ligne de la direction courante (0 si elle n'existe pas)."""
        return self.directions.index(self.direction) if self.direction in self.directions else 0

    @property
    def region(self) -> tuple[int, int, int, int]:
        """Rectangle de l'image courante dans la planche."""
        w, h = self.frame_size
        return self.column * w, self.row * h, w, h


class AnimationManager(Manager):
    """Animations par planche des entités et des objets."""

    name = "animation"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._states: dict[str, AnimationState] = {}

    def shutdown(self) -> None:
        """Oublie les animations."""
        self._states.clear()

    def update(self, dt: float) -> None:
        """Fait avancer chaque animation et met à jour son image."""
        for state in self._states.values():
            state.time += dt
            self._apply(state)

    # --- API --------------------------------------------------------------

    def attach(self, owner: object, entity: EntityData,
               drawable: Drawable | None) -> Drawable | None:
        """Prend en charge l'image de ``entity`` selon son composant Animation.

        Args:
            owner: manager propriétaire de l'image.
            entity: l'entité.
            drawable: son image actuelle (``None`` : en créer une depuis la planche).

        Returns:
            L'image animée, ou ``drawable`` tel quel si la planche est illisible.
        """
        component = entity.get_component("Animation")
        if component is None:
            return drawable
        props = component.props
        sheet_asset = str(props.get("sheet", "") or "")
        if not sheet_asset:
            sprite = entity.get_component("Sprite")
            sheet_asset = str(sprite.props.get("asset", "") or "") if sprite else ""
        if not sheet_asset:
            return drawable
        resources = self.engine.resources
        sheet = resources.resolve(sheet_asset)
        image = resources.image(sheet)
        if image is None:
            return drawable
        columns = max(1, int(props.get("columns", 1)))
        rows = max(1, int(props.get("rows", 1)))
        frame_size = (image.width // columns, image.height // rows)
        directions = [d.strip().lower() for d in str(props.get("directions", "")).split(",") if d.strip()]
        state = AnimationState(
            entity=entity, drawable=drawable, sheet=sheet, frame_size=frame_size,
            directions=directions or list(DEFAULT_DIRECTIONS),
            clips={name: parse_frames(props.get(name, "")) for name in CLIP_NAMES},
            fps=max(0.1, float(props.get("fps", 8.0))))
        state.direction = state.directions[0]
        t = entity.get_component("Transform")
        sx = float(t.props.get("scale_x", 1.0)) if t else 1.0
        sy = float(t.props.get("scale_y", 1.0)) if t else 1.0
        size = (frame_size[0] * sx, frame_size[1] * sy)
        if drawable is None:
            from orvyx.runtime.sprites import sorted_layer

            drawable = self.engine.render.add_image(
                owner, sheet, entity.x, entity.y, region=state.region, size=size,
                anchor=ANCHOR_CENTER, layer=sorted_layer(entity.y))
            state.drawable = drawable
        else:
            drawable.set_image(sheet, state.region, size)
        self._states[entity.uid] = state
        return drawable

    def detach(self, entity: EntityData | str) -> None:
        """Arrête d'animer ``entity`` (appelé par le manager propriétaire de l'image)."""
        uid = entity if isinstance(entity, str) else entity.uid
        self._states.pop(uid, None)

    def play(self, entity: EntityData | str, clip: str, direction: str | None = None) -> None:
        """Joue ``clip`` (repart du début s'il change), tourné vers ``direction``."""
        state = self.state(entity)
        if state is None:
            return
        if clip != state.clip:
            state.clip, state.time = clip, 0.0
        if direction is not None:
            state.direction = direction
        self._apply(state)

    def state(self, entity: EntityData | str) -> AnimationState | None:
        """Animation de ``entity`` (entité ou uid), ``None`` si elle n'est pas animée."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self._states.get(uid)

    @staticmethod
    def _apply(state: AnimationState) -> None:
        state.drawable.set_image(state.sheet, state.region)
