"""Éclairage et effets d'écran : la passe qui suit le dessin du monde.

Quand la scène a une ambiance (composant ``Ambience``) ou des lumières
(composant ``Light``), le RenderManager ne dessine plus le monde directement
dans la fenêtre :

1. le monde est dessiné dans une texture (la **scène**) ;
2. les lumières sont additionnées, sur la couleur ambiante, dans une seconde
   texture (la **carte de lumière**), avec la même caméra que le monde ;
3. une image couvrant l'écran mélange les deux avec un shader : la scène est
   multipliée par la lumière, les lampes ajoutent un halo, puis viennent
   l'étalonnage (saturation, contraste, luminosité, teinte) et le vignettage ;
4. avec des **effets d'écran**, cette image est dessinée dans une troisième
   texture, puis une dernière passe y ajoute :

   - le **bloom** (``bloom``) : ce qui est plus lumineux que
     ``bloom_threshold`` rayonne (un flou en deux passes, horizontale puis
     verticale) ;
   - l'**aberration chromatique** (``aberration``) : rouge et bleu décalés
     vers les bords, comme une vieille lentille ;
   - les **gros pixels** (``pixelate``, en pixels du jeu) ;
   - le rendu **CRT** (``crt``) : bords bombés, lignes de balayage ;
   - le **grain** de film (``grain``) ;
   - l'**ondulation de chaleur** (``heat``) : l'air qui tremble.

L'interface est dessinée ensuite, telle quelle : la nuit n'assombrit pas les
menus.

Le module se charge sans fenêtre (les réglages, :class:`Ambience`, servent
aux tests et à l'éditeur) ; OpenGL n'est touché que par :class:`PostProcess`.
"""

from __future__ import annotations

from collections.abc import Callable
from contextlib import nullcontext
from dataclasses import dataclass, field, fields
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
    value = props.get(key, default)
    try:
        value = float(value.replace(",", ".") if isinstance(value, str) else value)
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
        bloom: rayonnement des parties lumineuses (0 : aucun, 1 : franc).
        bloom_threshold: luminosité (0 à 1) à partir de laquelle on rayonne.
        aberration: décalage du rouge et du bleu vers les bords, de 0 à 1.
        pixelate: taille des gros pixels, en pixels du jeu (moins de 2 : aucun).
        crt: écran cathodique (bords bombés, lignes), de 0 à 1.
        grain: grain de film, de 0 à 1.
        heat: ondulation de l'air (chaleur, rêve), de 0 à 1.
    """

    ambient: RGB = (1.0, 1.0, 1.0)
    glow: float = 0.35
    vignette: float = 0.0
    saturation: float = 1.0
    contrast: float = 1.0
    brightness: float = 1.0
    tint: RGB = field(default=(1.0, 1.0, 1.0))
    bloom: float = 0.0
    bloom_threshold: float = 0.7
    aberration: float = 0.0
    pixelate: float = 0.0
    crt: float = 0.0
    grain: float = 0.0
    heat: float = 0.0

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
            bloom=_number(props, "bloom", 0.0, 0.0, 3.0),
            bloom_threshold=_number(props, "bloom_threshold", 0.7, 0.0, 1.0),
            aberration=_number(props, "aberration", 0.0, 0.0, 1.0),
            pixelate=_number(props, "pixelate", 0.0, 0.0, 64.0),
            crt=_number(props, "crt", 0.0, 0.0, 1.0),
            grain=_number(props, "grain", 0.0, 0.0, 1.0),
            heat=_number(props, "heat", 0.0, 0.0, 1.0),
        )

    @property
    def grading(self) -> bool:
        """L'image est-elle retouchée (étalonnage, vignettage) ?"""
        return (self.vignette > 0 or self.saturation != 1 or self.contrast != 1
                or self.brightness != 1 or self.tint != (1.0, 1.0, 1.0))

    @property
    def screen(self) -> bool:
        """Des effets d'écran (bloom, CRT…) demandent-ils la dernière passe ?"""
        return (self.bloom > 0 or self.aberration > 0 or self.pixelate >= 2 or self.crt > 0
                or self.grain > 0 or self.heat > 0)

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

        return Ambience(*(mix(getattr(self, f.name), getattr(other, f.name))
                          for f in fields(Ambience)))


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


def _vertex(*names: str) -> str:
    """Shader de sommets d'une image couvrant l'écran (MultiTextureSprite) qui
    lit les textures ``names`` : coordonnées ``<nom>_uv``."""
    ins = "\n".join(f"in vec3 {n}_coords;\nout vec2 {n}_uv;" for n in names)
    sets = "\n    ".join(f"{n}_uv = {n}_coords.xy;" for n in names)
    return f"""#version 150 core
in vec3 translate;
in vec4 colors;
in vec2 scale;
in vec3 position;
in float rotation;
{ins}
out vec4 vertex_colors;

uniform WindowBlock
{{
    mat4 projection;
    mat4 view;
}} window;

void main()
{{
    float a = -radians(rotation);
    vec2 p = position.xy * scale;
    p = vec2(p.x * cos(a) - p.y * sin(a), p.x * sin(a) + p.y * cos(a));
    gl_Position = window.projection * window.view * vec4(p + translate.xy, translate.z + position.z, 1.0);
    {sets}
    vertex_colors = colors;
}}
"""


#: Flou du bloom, dans un sens (``step`` : un pas, en coordonnées de texture) ;
#: ``extract`` : ne garde d'abord que ce qui dépasse ``threshold``.
BLUR_FRAGMENT = """#version 150 core
in vec2 src_uv;
in vec4 vertex_colors;
out vec4 final_colors;

uniform sampler2D src;
uniform vec2 step;
uniform float threshold;
uniform float extract;

vec3 pick(vec2 uv)
{
    vec3 c = texture(src, uv).rgb;
    if (extract > 0.5) {
        float b = max(c.r, max(c.g, c.b));
        c *= smoothstep(threshold, threshold + 0.25, b);
    }
    return c;
}

void main()
{
    vec3 c = pick(src_uv) * 0.227027;
    c += (pick(src_uv + step) + pick(src_uv - step)) * 0.1945946;
    c += (pick(src_uv + step * 2.0) + pick(src_uv - step * 2.0)) * 0.1216216;
    c += (pick(src_uv + step * 3.0) + pick(src_uv - step * 3.0)) * 0.054054;
    c += (pick(src_uv + step * 4.0) + pick(src_uv - step * 4.0)) * 0.016216;
    final_colors = vec4(c, 1.0) * vertex_colors;
}
"""

#: Dernière passe : bloom, aberration, gros pixels, CRT, grain, chaleur.
SCREEN_FRAGMENT = """#version 150 core
in vec2 lit_uv;
in vec2 glow_uv;
in vec4 vertex_colors;
out vec4 final_colors;

uniform sampler2D lit;
uniform sampler2D glow;
uniform float bloom;
uniform float aberration;
uniform float pixelate;
uniform float crt;
uniform float grain;
uniform float heat;
uniform float time;
uniform vec2 resolution;

void main()
{
    vec2 uv = lit_uv;
    if (crt > 0.0) {                       // bords bombés
        vec2 c = uv * 2.0 - 1.0;
        c *= 1.0 + crt * 0.12 * dot(c.yx, c.yx);
        uv = c * 0.5 + 0.5;
        if (uv.x < 0.0 || uv.y < 0.0 || uv.x > 1.0 || uv.y > 1.0) {
            final_colors = vec4(0.0, 0.0, 0.0, 1.0) * vertex_colors;
            return;
        }
    }
    if (heat > 0.0) {                      // l'air qui tremble
        uv.x += heat * (sin(uv.y * 38.0 + time * 3.1) * 0.0022 + sin(uv.y * 91.0 - time * 5.3) * 0.0009);
        uv.y += heat * sin(uv.x * 27.0 + time * 2.3) * 0.0014;
    }
    if (pixelate >= 2.0) {                 // gros pixels
        vec2 cell = pixelate / resolution;
        uv = (floor(uv / cell) + 0.5) * cell;
    }
    vec3 col;
    if (aberration > 0.0) {
        vec2 off = (uv - 0.5) * aberration * 0.012;
        col = vec3(texture(lit, uv + off).r, texture(lit, uv).g, texture(lit, uv - off).b);
    } else {
        col = texture(lit, uv).rgb;
    }
    if (bloom > 0.0)
        col += texture(glow, glow_uv + (uv - lit_uv)).rgb * bloom;
    if (crt > 0.0) {                       // lignes de balayage
        float line = 0.5 + 0.5 * sin(lit_uv.y * resolution.y * 3.14159265);
        col *= 1.0 - crt * 0.35 * (1.0 - line);
        col *= 1.0 + crt * 0.1;
    }
    if (grain > 0.0) {
        float n = fract(sin(dot(floor(lit_uv * resolution) + fract(time * 7.13) * 97.0,
                                vec2(12.9898, 78.233))) * 43758.5453);
        col += (n - 0.5) * grain * 0.16;
    }
    final_colors = vec4(clamp(col, 0.0, 1.0), 1.0) * vertex_colors;
}
"""

#: Shader d'écran du projet (voir :mod:`orvyx.core.shaders`) : son ``effect``
#: reçoit chaque pixel de l'écran, après l'éclairage et les effets d'écran.
USER_SCREEN_FRAGMENT = """#version 150 core
in vec2 screen_uv;
in vec4 vertex_colors;
out vec4 final_colors;

uniform sampler2D screen;
uniform float time;
#define resolution vec2(textureSize(screen, 0))
vec4 pick(vec2 uv)
{
    return texture(screen, uv);
}
#line 0
%s
void main()
{
    vec4 color = texture(screen, screen_uv);
    final_colors = effect(color, screen_uv, screen_uv * resolution) * vertex_colors;
}
"""


def screen_user_sources(source: str) -> tuple[str, str]:
    """Shaders (sommets, pixels) d'un shader d'écran du projet."""
    from orvyx.runtime.visual_fx import declares_time

    fragment = USER_SCREEN_FRAGMENT
    if declares_time(source):
        fragment = fragment.replace("uniform float time;\n", "", 1)
    return _vertex("screen"), fragment.replace("%s", source)


#: Écart entre deux prises du flou du bloom (pixels de l'écran).
BLOOM_SPREAD = 2.5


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
        # Effets d'écran : l'image éclairée, deux textures pour le flou du bloom.
        self._lit_texture = self._blur_textures = None
        self._lit_fb = self._blur_fbs = None
        self._blur_sprites = None
        self._screen_sprite = None
        self._blur_program = self._screen_program = None
        # Shader d'écran du projet : l'image finie, et sa passe.
        self._user_texture = self._user_fb = self._user_sprite = None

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

    def _ensure_screen(self) -> None:
        """Textures et passes des effets d'écran (à la taille de :meth:`_ensure`)."""
        if self._screen_sprite is not None:
            return
        import pyglet
        from pyglet.enums import BlendFactor
        from pyglet.graphics.attributes import color_byte_layout
        from pyglet.graphics.framebuffer import Framebuffer
        from pyglet.graphics.texture import Texture
        from pyglet.sprite import MultiTextureSprite

        width, height = self._size
        if self._blur_program is None:
            self._blur_program = pyglet.graphics.api.get_cached_shader(
                "orvyx_post_blur", (_vertex("src"), "vertex"), (BLUR_FRAGMENT, "fragment"),
                vertex_layout=color_byte_layout)
            self._screen_program = pyglet.graphics.api.get_cached_shader(
                "orvyx_post_screen", (_vertex("lit", "glow"), "vertex"),
                (SCREEN_FRAGMENT, "fragment"), vertex_layout=color_byte_layout)
        self._lit_texture = Texture.create(width, height)
        self._blur_textures = (Texture.create(width, height), Texture.create(width, height))
        self._lit_fb = Framebuffer()
        self._lit_fb.attach_texture(self._lit_texture)
        self._blur_fbs = []
        for texture in self._blur_textures:
            fb = Framebuffer()
            fb.attach_texture(texture)
            self._blur_fbs.append(fb)
        opaque = {"blend_src": BlendFactor.ONE, "blend_dest": BlendFactor.ZERO}
        self._blur_sprites = (
            MultiTextureSprite({"src": self._lit_texture}, 0, 0, program=self._blur_program, **opaque),
            MultiTextureSprite({"src": self._blur_textures[0]}, 0, 0, program=self._blur_program,
                               **opaque))
        self._screen_sprite = MultiTextureSprite(
            {"lit": self._lit_texture, "glow": self._blur_textures[1]}, 0, 0,
            program=self._screen_program, **opaque)

    def _release_targets(self) -> None:
        if self._user_sprite is not None:
            self._user_sprite.delete()
        if self._user_fb is not None:
            self._user_fb.delete()
        self._user_texture = self._user_fb = self._user_sprite = None
        for sprite in (self._screen_sprite, *(self._blur_sprites or ())):
            if sprite is not None:
                sprite.delete()
        for fb in (self._lit_fb, *(self._blur_fbs or ())):
            if fb is not None:
                fb.delete()
        self._screen_sprite = self._blur_sprites = self._lit_fb = self._blur_fbs = None
        self._lit_texture = self._blur_textures = None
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
             view_size: tuple[float, float], background: RGB,
             draw_world: Callable[[], None], draw_lights: Callable[[], None],
             time: float = 0.0, user: tuple[Any, dict] | None = None) -> None:
        """Dessine le monde éclairé et retouché dans le framebuffer courant.

        Args:
            ambience: réglages de la scène.
            framebuffer_size: pixels réels de la fenêtre.
            view_size: taille du jeu (celle que voit la projection de la fenêtre).
            background: couleur de fond (0 à 1).
            draw_world: dessine le monde (avec sa caméra).
            draw_lights: additionne les lampes (avec la caméra du monde).
            time: temps du jeu (secondes), pour le grain et la chaleur.
            user: shader d'écran du projet, ``(programme, réglages)`` ; ``None`` : aucun.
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
        target = nullcontext()
        if user is not None:                     # le shader d'écran du projet lit l'image finie
            self._ensure_user(user[0])
            target = self._user_fb
        if not ambience.screen:
            with target:
                sprite.draw()
            self._draw_user(user, vw, vh, time)
            return
        self._ensure_screen()
        with self._lit_fb:
            sprite.draw()
        if ambience.bloom > 0:
            blur = self._blur_program
            for k, (fb, pass_sprite) in enumerate(zip(self._blur_fbs, self._blur_sprites)):
                pass_sprite.update(x=0, y=0, scale_x=vw / width, scale_y=vh / height)
                blur["step"] = (BLOOM_SPREAD / width, 0.0) if k == 0 else (0.0, BLOOM_SPREAD / height)
                blur["extract"] = 1.0 if k == 0 else 0.0
                blur["threshold"] = ambience.bloom_threshold
                with fb:
                    pass_sprite.draw()
        screen = self._screen_program
        screen["bloom"] = ambience.bloom
        screen["aberration"] = ambience.aberration
        screen["pixelate"] = ambience.pixelate * width / vw if vw else ambience.pixelate
        screen["crt"] = ambience.crt
        screen["grain"] = ambience.grain
        screen["heat"] = ambience.heat
        screen["time"] = float(time)
        screen["resolution"] = (float(width), float(height))
        final = self._screen_sprite
        final.update(x=0, y=0, scale_x=vw / width, scale_y=vh / height)
        with target:
            final.draw()
        self._draw_user(user, vw, vh, time)

    def _ensure_user(self, program) -> None:
        """Texture de l'image finie et passe du shader d'écran ``program``."""
        from pyglet.enums import BlendFactor
        from pyglet.graphics.framebuffer import Framebuffer
        from pyglet.graphics.texture import Texture
        from pyglet.sprite import MultiTextureSprite

        if self._user_fb is None:
            self._user_texture = Texture.create(*self._size)
            self._user_fb = Framebuffer()
            self._user_fb.attach_texture(self._user_texture)
        if self._user_sprite is None or self._user_sprite.program is not program:
            if self._user_sprite is not None:
                self._user_sprite.delete()
            self._user_sprite = MultiTextureSprite(
                {"screen": self._user_texture}, 0, 0, program=program,
                blend_src=BlendFactor.ONE, blend_dest=BlendFactor.ZERO)

    def _draw_user(self, user, vw: float, vh: float, time: float) -> None:
        if user is None:
            return
        program, uniforms = user
        for name, value in {**uniforms, "time": float(time)}.items():
            if name in program.uniforms:          # le compilateur retire ceux qui ne servent pas
                program[name] = value
        width, height = self._size
        sprite = self._user_sprite
        sprite.update(x=0, y=0, scale_x=vw / width, scale_y=vh / height)
        sprite.draw()
