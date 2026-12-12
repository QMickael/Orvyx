"""AnimationManager : anime les entités qui ont un composant ``Animation``.

Deux façons de décrire les animations dans le composant :

* ``sheet`` est un fichier ``.oanim`` (fait dans le panneau d'animations de
  SpritEd, voir :mod:`orvyx.core.animation_set`) : découpe de la planche,
  animations nommées, images et durée de chacune par direction, boucle ;
* ``sheet`` est une image découpée en ``columns`` × ``rows`` images de même
  taille : une ligne par direction (``directions``), une colonne par image ;
  un clip (``idle``, ``walk``, ``attack``, ``jump``, ``fall``) est la liste des colonnes à
  enchaîner, à ``fps`` images par seconde.

Les deux deviennent un :class:`~orvyx.core.animation_set.AnimationSet`.

Les autres managers attachent leurs entités (:meth:`attach`), choisissent le
clip et la direction (:meth:`play`) et les détachent quand ils les retirent
(:meth:`detach`) ; celui-ci fait avancer le temps et change l'image affichée.

**Quatre ou huit directions** : une planche peut avoir, en plus de ``down``,
``left``, ``right`` et ``up``, les diagonales ``down_left``, ``down_right``,
``up_left`` et ``up_right`` (voir :data:`orvyx.core.isometric.DIRECTIONS_8`).
Quand l'entité se déplace, la direction vient de son déplacement **à
l'écran** (projeté en isométrique) : la diagonale si la planche l'a, sinon
la plus proche des quatre.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from orvyx.core import isometric
from orvyx.core.animation_set import EXTENSION, Animation, AnimationSet
from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import ANCHOR_CENTER, Drawable

log = logging.getLogger(__name__)

#: Clips lus dans le composant Animation (nom du clip = nom de la propriété).
CLIP_NAMES = ("idle", "walk", "attack", "attack2", "attack3", "jump", "fall", "guard", "hurt")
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
        animations: découpe et animations de la planche.
        clip: animation en cours (``idle``, ``walk``…).
        direction: direction en cours.
        time: temps écoulé dans l'animation, en secondes.
    """

    entity: EntityData
    drawable: Drawable
    sheet: Path
    animations: AnimationSet
    clip: str = "idle"
    direction: str = ""
    time: float = 0.0

    @property
    def frame_size(self) -> tuple[int, int]:
        """Taille d'une image de la planche, en pixels."""
        return self.animations.cell

    @property
    def animation(self) -> Animation | None:
        """L'animation en cours (sinon ``idle``, sinon la première)."""
        anims = self.animations
        return anims.get(self.clip) or anims.get("idle") or (anims.animations[0] if anims.animations else None)

    @property
    def region(self) -> tuple[int, int, int, int]:
        """Rectangle de l'image courante dans la planche."""
        animation = self.animation
        frame = animation.frame_at(self.time, self.direction) if animation else None
        return self.animations.cell_rect(*(frame.cell if frame else (0, 0)))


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
        loaded = self._animations(sheet_asset, props)
        if loaded is None:
            return drawable
        sheet, animations, first_direction = loaded
        frame_size = animations.cell
        state = AnimationState(entity=entity, drawable=drawable, sheet=sheet, animations=animations)
        state.direction = first_direction
        t = entity.get_component("Transform")
        sx = float(t.props.get("scale_x", 1.0)) if t else 1.0
        sy = float(t.props.get("scale_y", 1.0)) if t else 1.0
        size = (frame_size[0] * sx, frame_size[1] * sy)
        if drawable is None:
            from orvyx.runtime.sprites import entity_layer

            drawable = self.engine.render.add_image(
                owner, sheet, entity.x, entity.y, region=state.region, size=size,
                anchor=ANCHOR_CENTER, layer=entity_layer(self.engine, entity))
            state.drawable = drawable
        else:
            drawable.set_image(sheet, state.region, size)
        self._states[entity.uid] = state
        return drawable

    def _animations(self, asset: str, props: dict) -> tuple[Path, AnimationSet, str] | None:
        """``(planche, animations, première direction)`` du composant, ``None``
        si la planche (ou le ``.oanim``) est illisible."""
        resources = self.engine.resources
        path = resources.resolve(asset)
        if path.suffix.lower() == EXTENSION:
            try:
                animations = AnimationSet.load(path)
            except (OSError, ValueError) as e:
                log.warning("Animations illisibles (%s) : %s", asset, e)
                return None
            sheet = animations.resolve_sheet(path.parent).resolve()
            if resources.image(sheet) is None:
                log.warning("Planche introuvable pour %s : %s", asset, animations.sheet)
                return None
            first = next((d for a in animations.animations for d in a.directions if d), DEFAULT_DIRECTIONS[0])
            return sheet, animations, first
        image = resources.image(path)
        if image is None:
            return None
        directions = [d.strip().lower() for d in str(props.get("directions", "")).split(",") if d.strip()]
        directions = directions or list(DEFAULT_DIRECTIONS)
        try:
            columns, rows = int(props.get("columns", 1)), int(props.get("rows", 1))
            fps = float(props.get("fps", 8.0))
        except (TypeError, ValueError):
            columns, rows, fps = 1, 1, 8.0
        clips = {name: parse_frames(props.get(name, "")) for name in CLIP_NAMES}
        if not any(clips.values()):
            clips["idle"] = [0]
        animations = AnimationSet.from_grid(asset, (image.width, image.height), columns, rows,
                                            directions, clips, fps)
        return path, animations, directions[0]

    def has_clip(self, entity: EntityData | str, clip: str) -> bool:
        """L'animation de ``entity`` a-t-elle un clip ``clip`` (avec des images) ?"""
        state = self.state(entity)
        if state is None:
            return False
        animation = state.animations.get(clip)
        return animation is not None and any(animation.directions.values())

    def detach(self, entity: EntityData | str) -> None:
        """Arrête d'animer ``entity`` (appelé par le manager propriétaire de l'image)."""
        uid = entity if isinstance(entity, str) else entity.uid
        self._states.pop(uid, None)

    def play(self, entity: EntityData | str, clip: str, direction: str | None = None,
             motion: tuple[float, float] | None = None) -> None:
        """Joue ``clip`` (repart du début s'il change), tourné vers ``direction``.

        Args:
            motion: déplacement dans le monde, s'il y en a un : la direction
                en vient (à l'écran ; une diagonale si la planche l'a). Sans
                déplacement, en isométrique ou après une diagonale, la
                direction affichée reste celle du dernier déplacement.
        """
        state = self.state(entity)
        if state is None:
            return
        if clip != state.clip:
            state.clip, state.time = clip, 0.0
        chosen = self._direction(state, motion)
        projection = getattr(getattr(self.engine, "world", None), "projection", None)
        if chosen is not None:
            state.direction = chosen
        elif direction is not None and not (projection is not None or "_" in state.direction):
            # Immobile : en isométrique ou en diagonale, l'image garde la
            # direction de son dernier déplacement à l'écran.
            state.direction = direction
        self._apply(state)

    def _direction(self, state: AnimationState, motion: tuple[float, float] | None) -> str | None:
        """Direction d'après un déplacement : la diagonale si la planche l'a ;
        en isométrique, sinon la plus proche des quatre ; ``None`` : celle donnée."""
        if motion is None:
            return None
        projection = getattr(getattr(self.engine, "world", None), "projection", None)
        dx, dy = projection.screen_vector(*motion) if projection is not None else motion
        names = {d for a in state.animations.animations for d, f in a.directions.items() if f}
        eight = isometric.direction_8(dx, dy)
        if eight is not None and eight in names:
            return eight
        if projection is not None:
            four = isometric.direction_4(dx, dy)
            if four is not None and abs(abs(dx) - abs(dy)) < 1e-6 and state.direction in names \
                    and state.direction in eight.split("_"):
                return state.direction              # diagonale parfaite : on garde
            return four
        return None

    def state(self, entity: EntityData | str) -> AnimationState | None:
        """Animation de ``entity`` (entité ou uid), ``None`` si elle n'est pas animée."""
        uid = entity if isinstance(entity, str) else entity.uid
        return self._states.get(uid)

    @staticmethod
    def _apply(state: AnimationState) -> None:
        state.drawable.set_image(state.sheet, state.region)
