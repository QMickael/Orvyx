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

**Mort** : une entité dont la planche a un clip ``death`` laisse un **corps**
quand elle meurt (:meth:`leave_corpse`, appelé par la vie) : une image à sa
place, qui joue ``death`` une fois (la dernière image reste), puis se défait
en grains (la dissolution du shader des effets, :mod:`orvyx.runtime.visual_fx`)
pendant :data:`CORPSE_FADE` secondes. Une entité qui a une image de
**restes** (réglage ``remains`` de la Santé : la ruine d'un bâtiment) laisse
celle-ci à la place (:meth:`leave_remains`), posée comme son Sprite. L'entité,
elle, a déjà quitté le jeu : corps et ruines ne se sélectionnent pas, ne
bloquent rien, et le brouillard les cache comme l'entité qu'ils étaient.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path

from orvyx.core import isometric
from orvyx.core.animation_set import (  # noqa: F401 — CLIP_NAMES… : réexportés
    CLIP_NAMES, DEFAULT_DIRECTIONS, EXTENSION, Animation, AnimationSet, parse_frames,
)
from orvyx.core.scene import EntityData
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.render import ANCHOR_CENTER, Drawable

log = logging.getLogger(__name__)

#: Clip joué par le corps d'une entité morte.
DEATH_CLIP = "death"
#: Dernières secondes d'un corps, pendant lesquelles il s'efface.
CORPSE_FADE = 1.5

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


@dataclass
class Corpse:
    """Restes d'une entité morte : son corps (:meth:`AnimationManager.leave_corpse`)
    ou sa ruine (:meth:`AnimationManager.leave_remains`).

    Attributes:
        entity: l'entité morte (sa position, son camp : pour le brouillard).
        drawable: l'image laissée au sol.
        left: secondes avant qu'elle disparaisse.
        opacity: opacité de l'image de l'entité à sa mort.
        state: l'animation du corps (le clip ``death``) ; ``None`` : une image fixe.
    """

    entity: EntityData
    drawable: Drawable
    left: float
    opacity: float = 1.0
    state: AnimationState | None = None


class AnimationManager(Manager):
    """Animations par planche des entités et des objets."""

    name = "animation"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._states: dict[str, AnimationState] = {}
        #: Corps des entités mortes, encore au sol.
        self.corpses: list[Corpse] = []

    def setup(self) -> None:
        """Les corps restent dans leur scène."""
        self.engine.events.subscribe("scene.loaded", lambda *_: self.clear_corpses())

    def shutdown(self) -> None:
        """Oublie les animations."""
        self._states.clear()
        self.clear_corpses()

    def update(self, dt: float) -> None:
        """Fait avancer chaque animation et met à jour son image."""
        for state in self._states.values():
            state.time += dt
            self._apply(state)
        if self.corpses:
            self._update_corpses(dt)

    # --- corps ------------------------------------------------------------

    def leave_corpse(self, entity: EntityData, seconds: float) -> bool:
        """Laisse le corps de ``entity`` à sa place ``seconds`` secondes : il
        joue le clip ``death`` dans la direction où elle regardait, puis
        s'efface. Rien si sa planche n'a pas ce clip, ou si ``seconds`` est nul.

        Returns:
            ``True`` si un corps est resté.
        """
        state = self.state(entity)
        render = getattr(self.engine, "render", None)
        if (state is None or render is None or seconds <= 0.0 or state.drawable is None
                or not self.has_clip(entity, DEATH_CLIP)):
            return False
        old = state.drawable
        body = AnimationState(entity=entity, drawable=old, sheet=state.sheet,
                              animations=state.animations, clip=DEATH_CLIP,
                              direction=state.direction)
        drawable = render.add_image(self, state.sheet, old.x, old.y, region=body.region,
                                    size=(old.width, old.height), anchor=old.anchor,
                                    layer=old.layer, opacity=old.opacity, projected=old.projected)
        drawable.set_foot(old.foot)
        drawable.set_lift(old.lift)
        drawable.set_flip(old.flip_x, old.flip_y)
        drawable.set_style(rotation=old.rotation, color=old.color, visible=old.visible)
        body.drawable = drawable
        self.corpses.append(Corpse(entity, drawable, float(seconds), old.opacity, body))
        return True

    def leave_remains(self, entity: EntityData, asset: str, seconds: float) -> bool:
        """Laisse l'image ``asset`` (la ruine d'un bâtiment) à la place de
        ``entity`` ``seconds`` secondes, posée comme son Sprite (échelle,
        pieds, teinte), puis l'efface. Rien si l'image est illisible.

        Returns:
            ``True`` si des restes sont restés.
        """
        if seconds <= 0.0 or not asset or getattr(self.engine, "render", None) is None:
            return False
        from orvyx.runtime.sprites import create_sprite

        drawable = create_sprite(self.engine, self, entity, asset=asset)
        if drawable is None:
            return False
        self.corpses.append(Corpse(entity, drawable, float(seconds), drawable.opacity))
        return True

    def clear_corpses(self) -> None:
        """Retire tous les corps."""
        for corpse in self.corpses:
            corpse.drawable.delete()
        self.corpses.clear()

    def _update_corpses(self, dt: float) -> None:
        fog = getattr(self.engine, "fog", None)
        kept = []
        for corpse in self.corpses:
            corpse.left -= dt
            drawable = corpse.drawable
            if corpse.left <= 0.0:
                drawable.delete()
                continue
            if corpse.state is not None:
                corpse.state.time += dt
                self._apply(corpse.state)
            fade = min(1.0, corpse.left / CORPSE_FADE) if CORPSE_FADE > 0 else 1.0
            shown = fog is None or fog.shown(corpse.entity)
            # Il se défait en grains (shader des effets) ; sans ce shader, il pâlit.
            if hasattr(drawable.sprite, "set_effects"):
                drawable.set_effects(dissolve=1.0 - fade if fade < 1.0 else None)
            else:
                drawable.set_style(opacity=corpse.opacity * fade)
            drawable.set_style(visible=shown)
            kept.append(corpse)
        self.corpses = kept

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
        animations, first = AnimationSet.from_component(props, asset, (image.width, image.height))
        return path, animations, first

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
