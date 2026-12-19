"""Effets visuels des sprites : un shader commun à toutes les images du monde.

Chaque image du monde (:class:`~orvyx.runtime.managers.render.Drawable`) est
dessinée par le même programme, celui de pyglet augmenté de quelques réglages
**par sommet** : les sprites restent regroupés (une texture, un programme), et
un effet ne coûte rien de plus qu'une image sans effet.

=================  ===========================================================
Réglage            Effet
=================  ===========================================================
``flash``          couleur mêlée à l'image, de 0 à 1 (un coup reçu : blanc)
``flash_color``    sa couleur (blanc par défaut)
``outline``        contour de l'image, en pixels de l'image (0 : aucun)
``outline_color``  sa couleur
``dissolve``       l'image se défait en grains, de 0 (entière) à 1 (partie),
                   une braise au bord des grains (un corps qui disparaît)
``sway``           le haut de l'image ondule de ce nombre de pixels (le vent
                   dans un arbre) ; ``sway_speed`` : battements par seconde
``team_color``     couleur de camp : les pixels de la teinte ``team_hue``
                   (degrés, 0 : rouge, 240 : bleu), à ``team_range`` degrés
                   près, prennent cette couleur en gardant leur lumière
=================  ===========================================================

Le contour se dessine dans l'image (ses bords transparents) : une image
collée à son cadre n'a pas de contour de ce côté. Les pixels voisins sont lus
dans la seule région de l'image, jamais dans ses voisines de la planche.

Le module se charge sans OpenGL : :func:`pack` et :data:`NONE` servent aux
tests ; :func:`effect_sprite_class` et :func:`program` touchent pyglet.
"""

from __future__ import annotations

from typing import Any

from orvyx.runtime.post import color01

#: Réglages par défaut (aucun effet).
DEFAULTS: dict[str, Any] = {
    "flash": 0.0, "flash_color": "#ffffff",
    "outline": 0.0, "outline_color": "#ffffff",
    "dissolve": 0.0,
    "sway": 0.0, "sway_speed": 0.5,
    "team_color": "", "team_hue": 240.0, "team_range": 30.0,
}

#: Attributs par sommet : (flash r, g, b, force), (contour r, g, b, épaisseur),
#: (dissolution, ondulation, vitesse, -), (camp r, g, b, active), (teinte, écart, -, -).
NONE = ((1.0, 1.0, 1.0, 0.0), (1.0, 1.0, 1.0, 0.0), (0.0, 0.0, 0.5, 0.0),
        (1.0, 1.0, 1.0, 0.0), (240 / 360, 30 / 360, 0.0, 0.0))


def _number(value, default: float, low: float, high: float) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError):
        number = default
    return max(low, min(high, number))


def pack(effects: dict | None) -> tuple[tuple[float, ...], ...]:
    """Réglages (:data:`DEFAULTS`, les manquants par défaut) → attributs du shader."""
    if not effects:
        return NONE
    get = {**DEFAULTS, **effects}.get
    flash = (*color01(get("flash_color"), "#ffffff"), _number(get("flash"), 0.0, 0.0, 1.0))
    outline = (*color01(get("outline_color"), "#ffffff"), _number(get("outline"), 0.0, 0.0, 8.0))
    misc = (_number(get("dissolve"), 0.0, 0.0, 1.0), _number(get("sway"), 0.0, 0.0, 64.0),
            _number(get("sway_speed"), 0.5, 0.0, 10.0), 0.0)
    team = get("team_color")
    team_rgb = (*color01(team, "#ffffff"), 1.0) if team else NONE[3]
    hue = (_number(get("team_hue"), 240.0, 0.0, 360.0) / 360,
           _number(get("team_range"), 30.0, 1.0, 180.0) / 360, 0.0, 0.0)
    return flash, outline, misc, team_rgb, hue


VERTEX = """#version 150 core
    in vec3 translate;
    in vec4 colors;
    in vec3 tex_coords;
    in vec2 scale;
    in vec3 position;
    in float rotation;
    in vec4 fx_flash;
    in vec4 fx_outline;
    in vec4 fx_misc;
    in vec4 fx_team;
    in vec4 fx_hue;
    in vec4 fx_bounds;

    out vec4 vertex_colors;
    out vec3 texture_coords;
    flat out vec4 v_flash;
    flat out vec4 v_outline;
    flat out vec4 v_misc;
    flat out vec4 v_team;
    flat out vec4 v_hue;
    flat out vec4 v_bounds;

    uniform WindowBlock
    {
        mat4 projection;
        mat4 view;
    } window;

    uniform float time;

    mat4 m_scale = mat4(1.0);
    mat4 m_rotation = mat4(1.0);
    mat4 m_translate = mat4(1.0);

    void main()
    {
        m_scale[0][0] = scale.x;
        m_scale[1][1] = scale.y;
        m_translate[3][0] = translate.x;
        m_translate[3][1] = translate.y;
        m_translate[3][2] = translate.z;
        m_rotation[0][0] =  cos(-radians(rotation));
        m_rotation[0][1] =  sin(-radians(rotation));
        m_rotation[1][0] = -sin(-radians(rotation));
        m_rotation[1][1] =  cos(-radians(rotation));

        vec4 world = m_translate * m_rotation * m_scale * vec4(position, 1.0);
        if (fx_misc.y > 0.0) {
            // Le vent : le haut de l'image (t le plus grand) ondule, le pied reste.
            float span = max(fx_bounds.w - fx_bounds.y, 1e-6);
            float top = clamp((tex_coords.y - fx_bounds.y) / span, 0.0, 1.0);
            float phase = translate.x * 0.013 + translate.y * 0.007;
            float wave = sin(time * fx_misc.z * 6.2831853 + phase)
                       + 0.35 * sin(time * fx_misc.z * 14.1 + phase * 2.3);
            world.x += fx_misc.y * wave * top * top;
        }
        gl_Position = window.projection * window.view * world;

        vertex_colors = colors;
        texture_coords = tex_coords;
        v_flash = fx_flash;
        v_outline = fx_outline;
        v_misc = fx_misc;
        v_team = fx_team;
        v_hue = fx_hue;
        v_bounds = fx_bounds;
    }
"""

FRAGMENT = """#version 150 core
    in vec4 vertex_colors;
    in vec3 texture_coords;
    flat in vec4 v_flash;
    flat in vec4 v_outline;
    flat in vec4 v_misc;
    flat in vec4 v_team;
    flat in vec4 v_hue;
    flat in vec4 v_bounds;
    out vec4 final_colors;

    uniform sampler2D sprite_texture;

    float alpha_at(vec2 uv)
    {
        // Hors de la région de l'image : transparent (pas la voisine de la planche).
        if (uv.x < v_bounds.x || uv.y < v_bounds.y || uv.x > v_bounds.z || uv.y > v_bounds.w)
            return 0.0;
        return texture(sprite_texture, uv).a;
    }

    vec3 rgb_to_hsv(vec3 c)
    {
        vec4 K = vec4(0.0, -1.0 / 3.0, 2.0 / 3.0, -1.0);
        vec4 p = mix(vec4(c.bg, K.wz), vec4(c.gb, K.xy), step(c.b, c.g));
        vec4 q = mix(vec4(p.xyw, c.r), vec4(c.r, p.yzx), step(p.x, c.r));
        float d = q.x - min(q.w, q.y);
        return vec3(abs(q.z + (q.w - q.y) / (6.0 * d + 1e-10)), d / (q.x + 1e-10), q.x);
    }

    float grain(vec2 p)
    {
        return fract(sin(dot(p, vec2(12.9898, 78.233))) * 43758.5453);
    }
/*USER*/

    void main()
    {
        vec2 uv = texture_coords.xy;
        vec4 texel = texture(sprite_texture, uv);
        vec3 rgb = texel.rgb;

        if (v_team.a > 0.0 && texel.a > 0.0) {
            vec3 hsv = rgb_to_hsv(rgb);
            float d = abs(hsv.x - v_hue.x);
            d = min(d, 1.0 - d);
            if (hsv.y > 0.25 && d < v_hue.y) {
                float keep = smoothstep(v_hue.y * 0.6, v_hue.y, d);
                rgb = mix(v_team.rgb * (0.35 + 0.9 * hsv.z), rgb, keep);
            }
        }

        vec4 color = vec4(rgb, texel.a) * vertex_colors;
/*EFFECT*/

        if (v_outline.a > 0.0 && texel.a < 0.5) {
            vec2 texel_size = 1.0 / vec2(textureSize(sprite_texture, 0));
            vec2 step = texel_size * v_outline.a;
            float near = 0.0;
            near = max(near, alpha_at(uv + vec2( step.x, 0.0)));
            near = max(near, alpha_at(uv + vec2(-step.x, 0.0)));
            near = max(near, alpha_at(uv + vec2(0.0,  step.y)));
            near = max(near, alpha_at(uv + vec2(0.0, -step.y)));
            near = max(near, alpha_at(uv + step * 0.7071));
            near = max(near, alpha_at(uv - step * 0.7071));
            near = max(near, alpha_at(uv + vec2(step.x, -step.y) * 0.7071));
            near = max(near, alpha_at(uv + vec2(-step.x, step.y) * 0.7071));
            if (near > 0.5)
                color = vec4(v_outline.rgb, vertex_colors.a);
        }

        if (v_misc.x > 0.0) {
            vec2 size = vec2(textureSize(sprite_texture, 0));
            float g = grain(floor((uv - v_bounds.xy) * size / 2.0));
            if (g < v_misc.x)
                discard;
            if (g < v_misc.x + 0.08)
                color.rgb = mix(color.rgb, vec3(1.0, 0.55, 0.15), 0.85);
        }

        if (v_flash.a > 0.0)
            color.rgb = mix(color.rgb, v_flash.rgb, v_flash.a);

        final_colors = color;
    }
"""

#: Voile des transitions (:mod:`orvyx.core.transitions`) : ``progress`` va de
#: 0 (l'écran découvert) à 1 (couvert) ; ``style`` est le numéro du style.
VEIL_FRAGMENT = """#version 150 core
    in vec4 vertex_colors;
    in vec3 texture_coords;
    out vec4 final_colors;

    uniform sampler2D sprite_texture;
    uniform float progress;
    uniform float style;
    uniform vec3 veil;
    uniform vec2 aspect;

    float cover(float edge, float at, float soft)
    {
        return clamp((edge - at) / soft + 0.5, 0.0, 1.0);
    }

    void main()
    {
        vec2 uv = texture_coords.xy;
        float p = progress;
        float a = p;
        if (style > 0.5 && style < 1.5) {          // dissolution : des carrés au hasard
            vec2 cell = floor(uv * vec2(aspect.x, 1.0) * 24.0);
            float n = fract(sin(dot(cell, vec2(12.9898, 78.233))) * 43758.5453);
            a = cover(p * 1.1, n + 0.05, 0.1);
        } else if (style < 2.5 && style > 1.5) {   // balayage de gauche à droite
            a = cover(p * 1.16 - 0.08, uv.x, 0.08);
        } else if (style < 3.5 && style > 2.5) {   // iris : un cercle qui se referme
            float d = length((uv - 0.5) * vec2(aspect.x, 1.0));
            float r = length(vec2(aspect.x, 1.0) * 0.5);
            a = cover(d, (1.0 - p) * (r + 0.05) - 0.03, 0.02);
        } else if (style < 4.5 && style > 3.5) {   // losange
            float d = abs(uv.x - 0.5) * aspect.x + abs(uv.y - 0.5);
            float r = 0.5 * aspect.x + 0.5;
            a = cover(d, (1.0 - p) * (r + 0.05) - 0.03, 0.02);
        } else if (style > 4.5) {                  // stores, du haut de chaque bande
            float f = fract((1.0 - uv.y) * 10.0);
            a = cover(p * 1.2 - 0.1, f, 0.1);
        }
        final_colors = vec4(veil, a * texture(sprite_texture, uv).a) * vertex_colors;
    }
"""

#: Ce qu'Orvyx donne à un shader du projet (voir :mod:`orvyx.core.shaders`).
USER_HEADER = """
    uniform float time;
    #define resolution vec2(textureSize(sprite_texture, 0))
    vec4 pick(vec2 uv)
    {
        if (uv.x < v_bounds.x || uv.y < v_bounds.y || uv.x > v_bounds.z || uv.y > v_bounds.w)
            return vec4(0.0);
        return texture(sprite_texture, uv);
    }
#line 0
"""
USER_CALL = "        color = effect(color, uv, uv * resolution);"


def declares_time(source: str) -> bool:
    """Le fichier déclare-t-il lui-même ``uniform float time`` (Orvyx ne le redéclare pas) ?"""
    import re
    return re.search(r"^\s*uniform\s+float\s+time\s*;", source, re.MULTILINE) is not None


def user_fragment(source: str) -> str:
    """Le shader des sprites avec l'effet ``effect`` d'un shader du projet."""
    header = USER_HEADER.replace("    uniform float time;\n", "") if declares_time(source) \
        else USER_HEADER
    return (FRAGMENT.replace("/*USER*/", header + source + "\n")
            .replace("/*EFFECT*/", USER_CALL))


def user_program(name: str, source: str, screen: bool = False) -> Any:
    """Programme d'un shader du projet : pour les sprites, ou (``screen``) pour
    tout l'écran. Lève l'erreur de compilation (elle cite les lignes du fichier)."""
    import hashlib

    import pyglet
    from pyglet.graphics.attributes import color_byte_layout

    from orvyx.runtime.post import screen_user_sources
    key = hashlib.sha1(source.encode("utf-8")).hexdigest()[:12]
    if screen:
        vertex, fragment = screen_user_sources(source)
    else:
        vertex, fragment = VERTEX, user_fragment(source)
    return pyglet.graphics.api.get_cached_shader(
        f"orvyx_user_{'screen' if screen else 'sprite'}_{name}_{key}",
        (vertex, "vertex"), (fragment, "fragment"), vertex_layout=color_byte_layout)


_classes: dict[str, type] = {}


def program() -> Any:
    """Le programme des sprites à effets (compilé une fois, OpenGL requis)."""
    import pyglet
    from pyglet.graphics.attributes import color_byte_layout

    return pyglet.graphics.api.get_cached_shader(
        "orvyx_visual_fx", (VERTEX, "vertex"), (FRAGMENT, "fragment"),
        vertex_layout=color_byte_layout)


def _bounds(texture) -> tuple[float, float, float, float]:
    tc = texture.tex_coords
    s, t = tc[0::3], tc[1::3]
    return min(s), min(t), max(s), max(t)


def effect_sprite_class() -> type:
    """La classe de sprite pyglet aux effets (créée au premier appel)."""
    if "sprite" in _classes:
        return _classes["sprite"]
    import pyglet
    from pyglet.enums import GeometryMode

    class EffectSprite(pyglet.sprite.Sprite):
        """Sprite pyglet dessiné par :func:`program`, avec ses réglages d'effets."""

        def __init__(self, *args, **kwargs) -> None:
            self._fx = NONE
            kwargs.setdefault("program", program())
            super().__init__(*args, **kwargs)

        def _create_vertex_list(self) -> None:
            flash, outline, misc, team, hue = self._fx
            self._vertex_list = self.program.vertex_list_indexed(
                4, GeometryMode.TRIANGLES, [0, 1, 2, 0, 2, 3], self._batch, self._group,
                position=self._get_vertices(),
                colors=self._rgba * 4,
                translate=(self._x, self._y, self._z) * 4,
                scale=(self._scale * self._scale_x, self._scale * self._scale_y) * 4,
                rotation=(self._rotation,) * 4,
                tex_coords=self._texture.tex_coords,
                fx_flash=flash * 4, fx_outline=outline * 4, fx_misc=misc * 4,
                fx_team=team * 4, fx_hue=hue * 4,
                fx_bounds=_bounds(self._texture) * 4)

        def _set_texture(self, texture) -> None:
            super()._set_texture(texture)
            if self._vertex_list is not None:
                self._vertex_list.fx_bounds[:] = _bounds(self._texture) * 4

        def set_effects(self, packed) -> None:
            """Pose les réglages (:func:`pack`)."""
            if packed == self._fx:
                return
            self._fx = packed
            flash, outline, misc, team, hue = packed
            vl = self._vertex_list
            vl.fx_flash[:] = flash * 4
            vl.fx_outline[:] = outline * 4
            vl.fx_misc[:] = misc * 4
            vl.fx_team[:] = team * 4
            vl.fx_hue[:] = hue * 4

    _classes["sprite"] = EffectSprite
    return EffectSprite


def shader_sprite_class() -> type:
    """Sprite dessiné par un shader du projet, avec ses réglages (``uniforms`` :
    un dictionnaire partagé par les sprites aux mêmes réglages, relu à chaque image)."""
    if "shader" in _classes:
        return _classes["shader"]
    from pyglet.sprite import SpriteGroup

    class UniformGroup(SpriteGroup):
        """Groupe d'un shader du projet : ses réglages sont posés à chaque dessin."""

        def __init__(self, texture, blend_src, blend_dest, program, parent, uniforms) -> None:
            super().__init__(texture, blend_src, blend_dest, program, parent)
            self.set_shader_uniforms(program, uniforms)

    class ShaderSprite(effect_sprite_class()):
        def __init__(self, *args, uniforms: dict, **kwargs) -> None:
            self._uniforms = uniforms
            super().__init__(*args, **kwargs)

        def get_sprite_group(self):
            return UniformGroup(self._texture, self._blend_src, self._blend_dest, self._program,
                                self._user_group, self._uniforms)

    _classes["shader"] = ShaderSprite
    return ShaderSprite
