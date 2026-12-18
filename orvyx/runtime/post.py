"""Éclairage et effets d'écran : la passe qui suit le dessin du monde.

Quand la scène a une ambiance (composant ``Ambience``) ou des lumières
(composant ``Light``), le RenderManager ne dessine plus le monde directement
dans la fenêtre :

1. le monde est dessiné dans une texture (la **scène**) ;
2. les lumières sont additionnées, sur la couleur ambiante, dans une seconde
   texture (la **carte de lumière**), avec la même caméra que le monde ;
3. une image couvrant l'écran mélange les deux avec un shader : la scène est
   multipliée par la lumière, les lampes ajoutent un halo, puis viennent
   l'étalonnage (saturation, contraste, luminosité, teinte) et le vignettage.

L'interface est dessinée ensuite, telle quelle : la nuit n'assombrit pas les
menus.

Le module se charge sans fenêtre (les réglages, :class:`Ambience`, servent
aux tests et à l'éditeur) ; OpenGL n'est touché que par :class:`PostProcess`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

RGB = tuple[float, float, float]

#: Taille de la texture d'un halo de lumière (dégradé radial).
GLOW_SIZE = 256


def color01(value, default: str = "#ffffff") -> RGB:
    """``"#rrggbb"`` ou ``(r, g, b)`` de 0 à 255 → ``(r, g, b)`` de 0 à 1."""
    if isinstance(value, (tuple, list)) and len(value) >= 3:
        try:
            return tuple(max(0.0, min(1.0, float(c) / 255)) for c in value[:3])  # type: ignore[return-value]
        except (TypeError, ValueError):
            value = default
    text = str(value or default).strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    try:
        return tuple(int(text[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return color01(default) if value != default else (1.0, 1.0, 1.0)


def _number(props: dict, key: str, default: float, low: float, high: float) -> float:
    try:
        value = float(props.get(key, default))
    except (TypeError, ValueError):
        value = default
    return max(low, min(high, value))


@dataclass
class Ambience:
    """Réglages de l'éclairage et des effets d'écran d'une scène.

    Attributes:
        ambient: lumière là où aucune lampe n'éclaire, de 0 à 1 (blanc : le
            plein jour, aucun assombrissement).
        glow: halo des lampes, ajouté aux couleurs qu'elles éclairent (0 : aucun).
        vignette: assombrissement des bords de l'écran, de 0 à 1.
        saturation: 0 noir et blanc, 1 normal, plus : couleurs plus vives.
        contrast: 1 normal.
        brightness: 1 normal.
        tint: teinte multipliée à toute l'image (blanc : aucune).
    """

    ambient: RGB = (1.0, 1.0, 1.0)
    glow: float = 0.35
    vignette: float = 0.0
    saturation: float = 1.0
    contrast: float = 1.0
    brightness: float = 1.0
    tint: RGB = field(default=(1.0, 1.0, 1.0))

    @classmethod
    def from_props(cls, props: dict) -> Ambience:
        """Réglages d'un composant ``Ambience`` (valeurs illisibles : par défaut)."""
        return cls(
            ambient=color01(props.get("ambient", "#ffffff")),
            glow=_number(props, "glow", 0.35, 0.0, 3.0),
            vignette=_number(props, "vignette", 0.0, 0.0, 1.0),
            saturation=_number(props, "saturation", 1.0, 0.0, 3.0),
            contrast=_number(props, "contrast", 1.0, 0.0, 3.0),
            brightness=_number(props, "brightness", 1.0, 0.0, 3.0),
            tint=color01(props.get("tint", "#ffffff")),
        )

    @property
    def grading(self) -> bool:
        """L'image est-elle retouchée (étalonnage, vignettage) ?"""
        return (self.vignette > 0 or self.saturation != 1 or self.contrast != 1
                or self.brightness != 1 or self.tint != (1.0, 1.0, 1.0))

    @property
    def dark(self) -> bool:
        """La lumière ambiante assombrit-elle le monde ?"""
        return self.ambient != (1.0, 1.0, 1.0)

    def mixed(self, other: Ambience, t: float) -> Ambience:
        """Réglages entre ``self`` (``t`` = 0) et ``other`` (``t`` = 1) : fondu
        d'une ambiance à l'autre (la nuit qui tombe)."""
        t = max(0.0, min(1.0, t))

        def mix(a, b):
            if isinstance(a, tuple):
                return tuple(x + (y - x) * t for x, y in zip(a, b))
            return a + (b - a) * t

        return Ambience(*(mix(getattr(self, k), getattr(other, k)) for k in
                          ("ambient", "glow", "vignette", "saturation", "contrast",
                           "brightness", "tint")))


#: Aucune retouche : le monde est dessiné directement dans la fenêtre.
NEUTRAL = Ambience()


VERTEX_SOURCE = """#version 150 core
in vec3 translate;
in vec4 colors;
in vec2 scale;
in vec3 position;
in float rotation;
in vec3 scene_coords;
in vec3 light_coords;

out vec2 scene_uv;
out vec2 light_uv;
out vec4 vertex_colors;

uniform WindowBlock
{
    mat4 projection;
    mat4 view;
} window;

void main()
{
    float a = -radians(rotation);
    vec2 p = position.xy * scale;
    p = vec2(p.x * cos(a) - p.y * sin(a), p.x * sin(a) + p.y * cos(a));
    gl_Position = window.projection * window.view * vec4(p + translate.xy, translate.z + position.z, 1.0);
    scene_uv = scene_coords.xy;
    light_uv = light_coords.xy;
    vertex_colors = colors;
}
"""

FRAGMENT_SOURCE = """#version 150 core
in vec2 scene_uv;
in vec2 light_uv;
in vec4 vertex_colors;
out vec4 final_colors;

uniform sampler2D scene;
uniform sampler2D light;
uniform vec3 ambient;
uniform float glow;
uniform float vignette;
uniform float saturation;
uniform float contrast;
uniform float brightness;
uniform vec3 tint;
uniform vec2 aspect;

void main()
{
    vec3 c = texture(scene, scene_uv).rgb;
    vec3 l = texture(light, light_uv).rgb;
    // Lumière : la scène est multipliée, les lampes ajoutent un halo.
    vec3 lamps = max(l - ambient, 0.0);
    c = c * l + (c + 0.08) * lamps * glow;
    // Étalonnage.
    float grey = dot(c, vec3(0.299, 0.587, 0.114));
    c = mix(vec3(grey), c, saturation);
    c = (c - 0.5) * contrast + 0.5;
    c = c * brightness * tint;
    // Vignettage : les bords de l'écran s'assombrissent en douceur.
    vec2 d = (scene_uv - 0.5) * aspect;
    c *= 1.0 - vignette * smoothstep(0.3, 0.85, length(d));
    final_colors = vec4(clamp(c, 0.0, 1.0), 1.0) * vertex_colors;
}
"""


class PostProcess:
    """Textures, framebuffers et shader de la passe d'éclairage (OpenGL).

    Créé par le RenderManager au premier besoin ; recrée ses textures quand
    la fenêtre change de taille.
    """

    def __init__(self) -> None:
        self._size: tuple[int, int] | None = None
        self._scene_texture = None
        self._light_texture = None
        self._scene_fb = None
        self._light_fb = None
        self._sprite = None
        self._program = None
        self._glow = None

    # --- ressources -------------------------------------------------------

    @property
    def glow_texture(self) -> Any:
        """Texture d'un halo : blanc au centre, noir au bord, sans coupure."""
        if self._glow is None:
            import pyglet
            from PIL import Image

            # radial_gradient : 0 au centre, 181 au milieu d'un bord (255 dans les coins).
            falloff = Image.radial_gradient("L").resize((GLOW_SIZE, GLOW_SIZE)).point(
                lambda v: round(255 * max(0.0, 1.0 - (v / 181) ** 2) ** 2))
            image = Image.merge("RGBA", (falloff, falloff, falloff, Image.new("L", falloff.size, 255)))
            data = pyglet.image.ImageData(GLOW_SIZE, GLOW_SIZE, "RGBA", image.tobytes(),
                                          pitch=-GLOW_SIZE * 4)
            self._glow = data.get_texture()
        return self._glow

    def _ensure(self, width: int, height: int) -> None:
        if self._size == (width, height):
            return
        self._release_targets()
        import pyglet
        from pyglet.enums import BlendFactor
        from pyglet.graphics.attributes import color_byte_layout
        from pyglet.graphics.framebuffer import Framebuffer
        from pyglet.graphics.texture import Texture
        from pyglet.sprite import MultiTextureSprite

        self._scene_texture = Texture.create(width, height)
        self._light_texture = Texture.create(width, height)
        self._scene_fb = Framebuffer()
        self._scene_fb.attach_texture(self._scene_texture)
        self._light_fb = Framebuffer()
        self._light_fb.attach_texture(self._light_texture)
        if self._program is None:
            self._program = pyglet.graphics.api.get_cached_shader(
                "orvyx_post", (VERTEX_SOURCE, "vertex"), (FRAGMENT_SOURCE, "fragment"),
                vertex_layout=color_byte_layout)
        self._sprite = MultiTextureSprite(
            {"scene": self._scene_texture, "light": self._light_texture}, 0, 0,
            program=self._program, blend_src=BlendFactor.ONE, blend_dest=BlendFactor.ZERO)
        self._size = (width, height)

    def _release_targets(self) -> None:
        if self._sprite is not None:
            self._sprite.delete()
        for fb in (self._scene_fb, self._light_fb):
            if fb is not None:
                fb.delete()
        self._sprite = self._scene_fb = self._light_fb = None
        self._scene_texture = self._light_texture = None
        self._size = None

    def release(self) -> None:
        """Libère les ressources OpenGL."""
        self._release_targets()
        self._glow = None

    # --- dessin -----------------------------------------------------------

    def draw(self, ambience: Ambience, framebuffer_size: tuple[int, int],
             view_size: tuple[float, float], background: RGB, draw_world, draw_lights) -> None:
        """Dessine le monde éclairé et retouché dans le framebuffer courant.

        Args:
            ambience: réglages de la scène.
            framebuffer_size: pixels réels de la fenêtre.
            view_size: taille du jeu (celle que voit la projection de la fenêtre).
            background: couleur de fond (0 à 1).
            draw_world: dessine le monde (avec sa caméra).
            draw_lights: additionne les lampes (avec la caméra du monde).
        """
        width, height = (max(1, int(v)) for v in framebuffer_size)
        self._ensure(width, height)
        with self._scene_fb:            # rétablit le framebuffer d'avant en sortant
            self._scene_fb.clear((*background, 1.0))
            draw_world()
        with self._light_fb:
            self._light_fb.clear((*ambience.ambient, 1.0))
            draw_lights()
        program = self._program
        program["ambient"] = ambience.ambient
        program["glow"] = ambience.glow
        program["vignette"] = ambience.vignette
        program["saturation"] = ambience.saturation
        program["contrast"] = ambience.contrast
        program["brightness"] = ambience.brightness
        program["tint"] = ambience.tint
        vw, vh = view_size
        program["aspect"] = (vw / vh, 1.0) if vh else (1.0, 1.0)
        sprite = self._sprite
        sprite.update(x=0, y=0, scale_x=vw / width, scale_y=vh / height)
        sprite.draw()
