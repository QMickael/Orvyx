"""Image d'une entité de la scène : son composant ``Sprite``, comme dans ScenEd.

L'image est centrée sur la position de l'entité, à l'échelle et à la rotation
de son Transform, avec l'opacité et la teinte du Sprite. Les entités sont
dessinées au-dessus des cartes et triées par y : plus bas à l'écran, plus
devant. En isométrique, triées par la profondeur de leurs pieds, avec les
tuiles hautes de la carte (arbres, murs).

Partagé par l'EntityManager et l'ObjectManager.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from orvyx.core.scene import EntityData
from orvyx.runtime.managers.camera import parse_color
from orvyx.runtime.managers.render import ANCHOR_CENTER, Drawable
from orvyx.runtime.visual_fx import DEFAULTS as VISUAL_FX_DEFAULTS

#: Réglages du composant VisualFx passés au shader des effets.
VISUAL_FX_KEYS = frozenset(VISUAL_FX_DEFAULTS) - {"flash", "flash_color", "dissolve"}

if TYPE_CHECKING:
    from orvyx.runtime.engine import Engine

#: Ordre de dessin des entités (au-dessus des calques de cartes).
SPRITE_LAYER_BASE = 1000
#: Ordre de dessin des images « au sol » (réglage ``ground`` du Sprite) :
#: sous les entités triées, au-dessus des calques de cartes.
GROUND_LAYER = SPRITE_LAYER_BASE - 1


def sorted_layer(y: float) -> int:
    """Ordre de dessin d'une image dont le centre est à ``y`` (tri par y)."""
    return SPRITE_LAYER_BASE + max(0, int(y))


def depth(engine: Engine, x: float, y: float) -> float:
    """Profondeur du point du monde ``(x, y)`` : son ``y`` ; en isométrique,
    son ``y`` à l'écran (voir :mod:`orvyx.core.isometric`)."""
    world = getattr(engine, "world", None)
    projection = getattr(world, "projection", None)
    return projection.depth(x, y) if projection is not None else y


def entity_layer(engine: Engine, entity: EntityData) -> int:
    """Ordre de dessin de l'image de ``entity`` : tri par profondeur, ou
    :data:`GROUND_LAYER` pour une image au sol."""
    sprite = entity.get_component("Sprite")
    if sprite is not None and sprite.props.get("ground"):
        return GROUND_LAYER
    return sorted_layer(depth(engine, entity.x, entity.y))


def transform(entity: EntityData) -> tuple[float, float, float]:
    """``(scale_x, scale_y, rotation)`` du Transform de ``entity``."""
    t = entity.get_component("Transform")
    if t is None:
        return 1.0, 1.0, 0.0
    return (float(t.props.get("scale_x", 1.0)), float(t.props.get("scale_y", 1.0)),
            float(t.props.get("rotation", 0.0)))


def create_sprite(engine: Engine, owner: object, entity: EntityData,
                  asset: str | None = None) -> Drawable | None:
    """Image de ``entity`` : son composant Sprite, ou la planche de son
    composant Animation (l'AnimationManager choisit alors l'image affichée).

    Args:
        asset: une autre image, posée comme le Sprite (la ruine d'un
            bâtiment détruit) ; l'Animation est alors ignorée.

    Returns:
        L'image, ``None`` si l'entité est masquée ou n'a aucune image lisible.
    """
    sprite = entity.get_component("Sprite")
    props = sprite.props if sprite is not None else {}
    animated = asset is None and entity.has_component("Animation")
    if not entity.visible or not props.get("visible", True) or (sprite is None and not animated):
        return None
    sx, sy, rotation = transform(entity)
    drawable = None
    asset = str(props.get("asset", "") or "") if asset is None else asset
    image = engine.resources.resolve(asset) if asset else None
    if image is not None and engine.resources.image(image) is not None:
        width, height = engine.render.image_size(image)
        drawable = engine.render.add_image(
            owner, image, entity.x, entity.y, size=(width * sx, height * sy),
            anchor=ANCHOR_CENTER, layer=entity_layer(engine, entity))
    animation = getattr(engine, "animation", None)
    if animated and animation is not None:
        drawable = animation.attach(owner, entity, drawable)
    if drawable is None:
        return None
    drawable.set_style(opacity=float(props.get("opacity", 1.0)), rotation=rotation,
                       color=parse_color(str(props.get("tint", "")), "#ffffff"))
    drawable.set_foot(sprite_foot(entity) * abs(sy))
    shader = entity.get_component("Shader")
    asset = str(shader.props.get("asset") or "") if shader is not None else ""
    if asset:
        path = engine.resources.resolve(asset)
        if path is not None:
            drawable.set_shader(path, shader.props)
    fx = entity.get_component("VisualFx")
    if fx is not None:
        drawable.set_effects(**{key: value for key, value in fx.props.items()
                                if key in VISUAL_FX_KEYS})
    return drawable


def image_height(engine: Engine, entity: EntityData) -> float | None:
    """Hauteur affichée (pixels du monde) de l'image de ``entity`` : son
    Sprite ou une image de la planche de son Animation ; ``None`` sans image."""
    _, sy, _ = transform(entity)
    resources = engine.resources
    animation = entity.get_component("Animation")
    if animation is not None and animation.props.get("sheet"):
        data = resources.image(resources.resolve(str(animation.props["sheet"])))
        if data is not None:
            return data.height / max(1, int(animation.props.get("rows", 1))) * abs(sy)
    sprite = entity.get_component("Sprite")
    if sprite is not None and sprite.props.get("asset"):
        data = resources.image(resources.resolve(str(sprite.props["asset"])))
        if data is not None:
            return data.height * abs(sy)
    return None


def sprite_foot(entity: EntityData) -> float:
    """Hauteur des pieds au-dessus du bas de l'image (réglage ``foot`` du
    Sprite, en isométrique), en pixels de l'image."""
    component = entity.get_component("Sprite")
    try:
        return max(0.0, float(component.props.get("foot", 0.0))) if component is not None else 0.0
    except (TypeError, ValueError):
        return 0.0


def sprite_tint(entity: EntityData) -> tuple[int, int, int]:
    """Teinte du Sprite de ``entity`` (blanc : aucune)."""
    component = entity.get_component("Sprite")
    tint = str(component.props.get("tint", "")) if component is not None else ""
    return parse_color(tint, "#ffffff")


def sync_sprite(drawable: Drawable, entity: EntityData, engine: Engine | None = None) -> None:
    """Remet ``drawable`` à la position de ``entity``, à sa hauteur (estrades)
    et à son rang de tri."""
    if (drawable.x, drawable.y) != (entity.x, entity.y):
        drawable.move(entity.x, entity.y)
    world = getattr(engine, "world", None) if engine is not None else None
    if world is not None and world.has_levels:
        drawable.set_lift(world.lift_of(entity))
    drawable.set_layer(entity_layer(engine, entity) if engine is not None
                       else sorted_layer(entity.y))
