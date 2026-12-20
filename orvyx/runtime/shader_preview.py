"""Aperçu d'un shader du projet, hors du jeu (pour l'éditeur).

Dessine une image (celle d'un sprite, ou une image de la scène pour un shader
d'écran) avec un shader du projet (voir :mod:`orvyx.core.shaders`), dans une
fenêtre pyglet invisible, et rend le résultat en image PIL :

.. code-block:: python

    preview = ShaderPreview((320, 240))
    image = preview.render(sprite, source, {"force": 1.5}, time=0.4)
    preview.error         # "ligne 7 : …" si le shader ne se compile pas

Sans écran, pyglet dessine hors écran grâce à EGL (comme
:mod:`orvyx.runtime.capture`). Le shader est compilé une fois par source ;
une erreur est gardée dans :attr:`ShaderPreview.error` et l'image est alors
dessinée sans l'effet.
"""

from __future__ import annotations

import hashlib
from typing import Any

from PIL import Image

from orvyx.core.shaders import parse_uniforms, shader_problems, uniform_values
from orvyx.runtime.display import has_display, use_headless

#: Fond de l'aperçu d'un sprite (r, g, b de 0 à 1).
BACKGROUND = (0.16, 0.17, 0.2, 1.0)


class ShaderPreview:
    """Rendu hors écran d'un shader du projet.

    Attributes:
        size: taille de l'image rendue, en pixels.
        error: message de la dernière erreur (compilation, fonction absente) ;
            vide si le dernier rendu a utilisé le shader.
    """

    def __init__(self, size: tuple[int, int] = (320, 240)) -> None:
        if not has_display():
            use_headless()
        import pyglet

        self.size = (max(16, int(size[0])), max(16, int(size[1])))
        try:
            self._window = pyglet.window.Window(*self.size, visible=False)
        except Exception as e:  # noqa: BLE001 — pilote absent : message clair
            raise RuntimeError(f"Pas de contexte OpenGL pour l'aperçu : {e}") from e
        self.error = ""
        # Formats des erreurs (l'éditeur les remplace par leur traduction).
        self.line_format = "ligne {line} : {message}"
        self.no_effect_format = "pas de fonction « {signature} »"
        self._programs: dict[tuple, Any] = {}
        self._errors: dict[tuple, str] = {}
        self._textures: dict[str, Any] = {}
        self._target = None
        self._framebuffer = None

    # --- API --------------------------------------------------------------

    def render(self, image: Image.Image, source: str, settings: dict | None = None, *,
               time: float = 0.0, screen: bool = False) -> Image.Image:
        """``image`` passée par le shader ``source`` (son ``effect``), avec ses
        réglages ``settings`` au temps ``time`` (secondes).

        Args:
            screen: un shader d'écran (``image`` couvre tout l'aperçu) ; sinon,
                un sprite (centré, agrandi d'un nombre entier de fois).
        """
        from pyglet.enums import BlendFactor
        from pyglet.sprite import MultiTextureSprite, Sprite

        from orvyx.runtime.visual_fx import effect_sprite_class, shader_sprite_class

        self._window.switch_to()
        texture = self._texture(image)
        program = self._program(source, screen)
        width, height = self.size
        values: dict[str, Any] = {}
        if program is not None:
            values = {k: v for k, v in uniform_values(parse_uniforms(source), settings or {}).items()
                      if k in program.uniforms}
            if "time" in program.uniforms:
                values["time"] = float(time)
        framebuffer = self._framebuffer_for(width, height)
        sprite = None
        try:
            with framebuffer:
                framebuffer.clear(BACKGROUND)
                if screen:
                    if program is not None:
                        sprite = MultiTextureSprite({"screen": texture}, 0, 0, program=program,
                                                    blend_src=BlendFactor.ONE,
                                                    blend_dest=BlendFactor.ZERO)
                        for name, value in values.items():
                            program[name] = value
                    else:
                        sprite = Sprite(texture, 0, 0)
                    sprite.update(scale_x=width / texture.width, scale_y=height / texture.height)
                else:
                    zoom = max(1, min(width * 0.8 // texture.width, height * 0.8 // texture.height))
                    x = (width - texture.width * zoom) / 2
                    y = (height - texture.height * zoom) / 2
                    if program is not None:
                        sprite = shader_sprite_class()(texture, x, y, program=program,
                                                       uniforms=values)
                    else:
                        sprite = effect_sprite_class()(texture, x, y)
                    sprite.scale = zoom
                sprite.draw()
            data = self._target.get_image_data()
        finally:
            if sprite is not None:
                sprite.delete()
        raw = data.get_bytes("RGBA", width * 4)
        return Image.frombytes("RGBA", (width, height), raw).transpose(Image.Transpose.FLIP_TOP_BOTTOM)

    def close(self) -> None:
        """Libère la fenêtre et les ressources OpenGL."""
        if self._framebuffer is not None:
            self._framebuffer.delete()
            self._framebuffer = None
        self._textures.clear()
        self._programs.clear()
        self._window.close()

    # --- interne ----------------------------------------------------------

    def _framebuffer_for(self, width: int, height: int):
        if self._framebuffer is None:
            from pyglet.graphics.framebuffer import Framebuffer
            from pyglet.graphics.texture import Texture

            self._target = Texture.create(width, height)
            self._framebuffer = Framebuffer()
            self._framebuffer.attach_texture(self._target)
        return self._framebuffer

    def _texture(self, image: Image.Image) -> Any:
        """Texture de ``image`` (gardée tant que l'image ne change pas)."""
        import pyglet

        rgba = image.convert("RGBA")
        key = hashlib.sha1(rgba.tobytes() + repr(rgba.size).encode()).hexdigest()
        if key not in self._textures:
            if len(self._textures) > 8:
                self._textures.clear()
            from pyglet.enums import TextureFilter
            from pyglet.graphics.texture import Texture

            data = pyglet.image.ImageData(rgba.width, rgba.height, "RGBA", rgba.tobytes(),
                                          pitch=-rgba.width * 4)
            # Au plus proche : un sprite agrandi garde ses pixels nets.
            self._textures[key] = Texture.create_from_image(data, filters=TextureFilter.NEAREST)
        return self._textures[key]

    def _program(self, source: str, screen: bool) -> Any:
        """Programme du shader ``source`` (``None`` : en erreur, voir :attr:`error`)."""
        from orvyx.runtime.managers.render import _shader_error, compile_message
        from orvyx.runtime.visual_fx import user_program

        key = (hashlib.sha1(source.encode("utf-8")).hexdigest(), screen,
               self.line_format, self.no_effect_format)
        if key not in self._programs:
            problems = shader_problems(source, self.no_effect_format)
            if problems:
                self._programs[key], self._errors[key] = None, "; ".join(problems)
            else:
                try:
                    self._programs[key] = user_program("apercu", source, screen)
                    self._errors[key] = ""
                except (Exception, _shader_error()) as e:  # noqa: BLE001 — pour l'auteur
                    self._programs[key], self._errors[key] = None, compile_message(e, self.line_format)
        self.error = self._errors[key]
        return self._programs[key]


_shared: ShaderPreview | None = None


def shared_preview(size: tuple[int, int] = (320, 240)) -> ShaderPreview:
    """L'aperçu commun de l'éditeur (créé au premier appel, à la taille ``size``)."""
    global _shared
    if _shared is None or _shared.size != size:
        if _shared is not None:
            _shared.close()
        _shared = ShaderPreview(size)
    return _shared
