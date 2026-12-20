"""RenderManager : textures, couches de dessin et caméra pyglet 3.

Seul manager qui touche à OpenGL. Les autres managers manipulent des
:class:`Drawable` en coordonnées du monde de l'éditeur (y vers le bas) ; la
conversion vers pyglet (y vers le haut) se fait ici.

Sans fenêtre (tests, outils), le rendu est inactif : les ``Drawable`` gardent
leur état mais ne dessinent rien.

**Isométrique** : quand la scène a une carte isométrique, :attr:`RenderManager.projection`
(posée par le WorldManager) fait passer les positions du monde (espace de la
carte) à l'écran au moment de dessiner ; une image centrée (une entité) a
alors ses **pieds** sur sa position : le bas de l'image y est posé.

**Effets** : les images du monde sont dessinées par un même shader, qui sait
les éclairer d'un flash, les cerner d'un contour, les dissoudre, les faire
onduler au vent ou les teindre aux couleurs d'un camp (voir
:mod:`orvyx.runtime.visual_fx` et :meth:`Drawable.set_effects`).

**Shaders du projet** (voir :mod:`orvyx.core.shaders`) : un fichier ``.glsl``
branché sur une image (:meth:`Drawable.set_shader`) ou sur tout l'écran
(:attr:`RenderManager.screen_shader`). Il est compilé à la première image qui
s'en sert et rechargé quand le fichier change ; une erreur est écrite dans le
journal, et l'image est dessinée sans l'effet.

**Relief** : les tuiles du sol posées sur une pente sont des :class:`Mesh`,
des images déformées et éclairées (un petit shader multiplie leurs couleurs
par la lumière de la pente, au-delà de 1 sur celle tournée vers le soleil).
"""

from __future__ import annotations

import logging
import re
import textwrap
from collections import defaultdict
from pathlib import Path
from typing import TYPE_CHECKING, Any

from orvyx.runtime.managers.base import Manager

if TYPE_CHECKING:
    from orvyx.core.relief import TileMesh
from orvyx.runtime.post import NEUTRAL, Ambience, PostProcess

log = logging.getLogger(__name__)

Region = tuple[int, int, int, int]

#: Ancres d'un Drawable : coin haut-gauche (cartes) ou centre (sprites).
ANCHOR_TOPLEFT = "topleft"
ANCHOR_CENTER = "center"


class Drawable:
    """Une image placée dans le monde.

    Créé par :meth:`RenderManager.add_image`. Chaque modification est
    reportée sur le sprite pyglet quand le rendu est actif.

    Attributes:
        owner: manager propriétaire.
        image: fichier de l'image.
        region: ``(x, y, largeur, hauteur)`` dans l'image (origine en haut à
            gauche), ``None`` : l'image entière.
        x: position dans le monde (selon :attr:`anchor`).
        y: position dans le monde, y vers le bas.
        width: largeur dans le monde.
        height: hauteur dans le monde.
        anchor: ``"topleft"`` ou ``"center"``.
        layer: ordre de dessin.
        opacity: de 0 à 1.
        rotation: degrés, sens horaire, autour de l'ancre (``"center"`` pour
            tourner une image sur elle-même).
        flip_x: image retournée de gauche à droite (miroir, avant la rotation).
        flip_y: image retournée de haut en bas.
        color: teinte ``(r, g, b)``.
        visible: dessiné ou non.
        projected: position dans le monde, projetée en isométrique (``False`` :
            déjà à l'écran, comme les tuiles d'une carte isométrique).
        lift: pixels du monde affiché dont l'image est montée (un personnage
            sur une estrade, voir :mod:`orvyx.core.levels`).
        foot: en isométrique, hauteur des pieds (la position) au-dessus du bas
            de l'image, en pixels du monde affiché (réglage ``foot`` du Sprite).
        effects: réglages d'effets (:mod:`orvyx.runtime.visual_fx`), vide : aucun.
        shader: shader du projet, ``(fichier, réglages)`` ; ``None`` : aucun.
        sprite: sprite pyglet, ``None`` si le rendu est inactif.
    """

    def __init__(self, render: RenderManager, owner: object, image: Path,
                 region: Region | None, x: float, y: float,
                 size: tuple[float, float] | None, anchor: str, layer: int,
                 opacity: float, projected: bool = True) -> None:
        self._render = render
        self.owner = owner
        self.projected = projected
        self.image = image
        self.region = region
        self.x, self.y = float(x), float(y)
        self.width, self.height = size if size is not None else render.image_size(image, region)
        self.anchor = anchor
        self.layer = layer
        self.opacity = max(0.0, min(1.0, opacity))
        self.rotation = 0.0
        self.flip_x = self.flip_y = False
        self.color = (255, 255, 255)
        self.visible = True
        self.lift = 0.0
        self.foot = 0.0
        self.effects: dict[str, Any] = {}
        self.shader: tuple[Path, dict] | None = None
        self.sprite = render._create_sprite(self)

    def move(self, x: float, y: float) -> None:
        """Place l'image en ``(x, y)`` (coordonnées du monde)."""
        self.x, self.y = float(x), float(y)
        self._sync_position()

    def set_foot(self, foot: float) -> None:
        """En isométrique, met les pieds ``foot`` pixels au-dessus du bas de l'image."""
        if float(foot) != self.foot:
            self.foot = float(foot)
            self._sync_position()

    def set_lift(self, lift: float) -> None:
        """Monte l'image de ``lift`` pixels à l'écran, sans changer sa position."""
        if float(lift) != self.lift:
            self.lift = float(lift)
            self._sync_position()

    def set_image(self, image: Path, region: Region | None = None,
                  size: tuple[float, float] | None = None) -> None:
        """Change d'image ou de région (image d'une animation)."""
        if (image, region) == (self.image, self.region) and size in (None, (self.width, self.height)):
            return
        self.image, self.region = image, region
        if size is not None:
            self.width, self.height = size
        if self.sprite is not None:
            texture = self._render._region(image, region, self.anchor)
            if texture is not None:
                self.sprite.image = texture
            self._sync_scale()
            self._sync_position()

    def set_layer(self, layer: int) -> None:
        """Change l'ordre de dessin."""
        if layer == self.layer:
            return
        self.layer = layer
        if self.sprite is not None:
            self.sprite.group = self._render._layer(layer)

    def set_style(self, *, opacity: float | None = None, rotation: float | None = None,
                  color: tuple[int, int, int] | None = None, visible: bool | None = None) -> None:
        """Change l'opacité, la rotation, la teinte ou la visibilité."""
        if opacity is not None:
            self.opacity = max(0.0, min(1.0, opacity))
        if rotation is not None:
            self.rotation = float(rotation)
        if color is not None:
            self.color = tuple(color)
        if visible is not None:
            self.visible = bool(visible)
        if self.sprite is not None:
            self._sync_style()

    def set_effects(self, **effects) -> None:
        """Change des réglages d'effets (:data:`~orvyx.runtime.visual_fx.DEFAULTS` :
        ``flash=0.8``, ``outline=1``…) ; ``None`` retire un réglage."""
        changed = False
        for key, value in effects.items():
            if value is None:
                changed |= self.effects.pop(key, None) is not None
            elif self.effects.get(key) != value:
                self.effects[key] = value
                changed = True
        if changed and self.sprite is not None:
            self._sync_effects()

    def set_shader(self, path: Path | None, settings: dict | None = None) -> None:
        """Dessine l'image avec le shader du projet ``path`` (``None`` : sans),
        ses réglages pris dans ``settings`` (voir :mod:`orvyx.core.shaders`)."""
        shader = (Path(path), dict(settings or {})) if path else None
        if shader == self.shader:
            return
        self.shader = shader
        if self.sprite is not None:
            self._render._rebuild_sprite(self)

    def set_flip(self, flip_x: bool = False, flip_y: bool = False) -> None:
        """Retourne l'image (miroirs) ; à utiliser avec l'ancre ``"center"``,
        sinon l'image se retourne autour de son coin."""
        self.flip_x, self.flip_y = bool(flip_x), bool(flip_y)
        if self.sprite is not None:
            self._sync_scale()

    def delete(self) -> None:
        """Retire l'image du rendu."""
        self._render._forget(self)
        if self.sprite is not None:
            self.sprite.delete()
            self.sprite = None

    def screen_position(self) -> tuple[float, float]:
        """Point d'ancrage affiché (coin haut-gauche ou centre), y vers le bas :
        la position, projetée en isométrique (une image centrée y a ses pieds)."""
        projection = self._render.projection if self.projected else None
        if projection is None:
            return self.x, self.y - self.lift
        sx, sy = projection.to_screen(self.x, self.y)
        if self.anchor == ANCHOR_CENTER:
            sy -= self.height / 2
        return sx, sy - self.lift + self.foot

    # --- interne ----------------------------------------------------------

    def _sync_style(self) -> None:
        # La couleur porte l'opacité : une couleur RGB seule la remettrait à 255.
        self.sprite.color = (*self.color, round(self.opacity * 255))
        self.sprite.rotation = self.rotation
        self.sprite.visible = self.visible

    def _sync_effects(self) -> None:
        if hasattr(self.sprite, "set_effects"):
            from orvyx.runtime.visual_fx import pack
            self.sprite.set_effects(pack(self.effects))

    def _sync_scale(self) -> None:
        texture = self.sprite.image
        self.sprite.update(scale_x=self.width / texture.width * (-1 if self.flip_x else 1),
                           scale_y=self.height / texture.height * (-1 if self.flip_y else 1))

    def _sync_position(self) -> None:
        if self.sprite is None:
            return
        x, y = self.screen_position()
        if self.anchor == ANCHOR_CENTER:
            self.sprite.position = (x, -y, 0)
        else:
            self.sprite.position = (x, -(y + self.height), 0)


class Widget:
    """Élément d'interface (rectangle, texte ou image), en coordonnées de l'écran :
    pixels, origine en haut à gauche, y vers le bas ; dessiné par-dessus le monde,
    sans caméra.

    Créé par :meth:`RenderManager.add_rect` ou :meth:`RenderManager.add_text` ;
    :meth:`set` change ses attributs et met à jour le dessin.

    Attributes:
        kind: ``"rect"``, ``"text"`` ou ``"image"``.
        x: position (bord gauche, ou point d'ancrage du texte).
        y: position (bord haut, ou point d'ancrage du texte).
        width: largeur (rectangle) ; pour un texte, largeur où il passe à
            la ligne (0 : une seule ligne).
        height: hauteur (rectangle).
        color: ``(r, g, b, a)``.
        text: texte affiché.
        font_size: taille du texte en points.
        anchor_x: ``"left"``, ``"center"`` ou ``"right"`` (texte).
        anchor_y: ``"top"``, ``"center"`` ou ``"bottom"`` (texte).
        layer: ordre de dessin parmi les éléments d'interface.
        visible: affiché ?
        font: police du texte (nom, ou fichier du projet ; ``None`` : celle du jeu).
        image: fichier de l'image (``"image"``), étirée sur ``width`` × ``height``.
        shape: l'objet pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, kind: str, **attrs) -> None:
        self._render = render
        self.owner = owner
        self.kind = kind
        self.x = self.y = 0.0
        self.width = self.height = 0.0
        self.color: tuple[int, int, int, int] = (255, 255, 255, 255)
        self.text = ""
        self.font_size = 16.0
        self.anchor_x = "left"
        self.anchor_y = "top"
        self.layer = 0
        self.visible = True
        self.font: str | None = None
        self.image: Path | None = None
        self.shape = None
        for name, value in attrs.items():
            setattr(self, name, value)
        self.color = _rgba(self.color)
        self.shape = render._create_widget(self)

    def set(self, **changes) -> None:
        """Change des attributs (``x``, ``text``, ``color``…) ; sans effet s'ils sont identiques."""
        if "color" in changes:
            changes["color"] = _rgba(changes["color"])
        if all(getattr(self, k) == v for k, v in changes.items()):
            return
        for name, value in changes.items():
            setattr(self, name, value)
        if self.shape is not None:
            self._render._sync_widget(self)

    def delete(self) -> None:
        """Retire l'élément."""
        self._render._forget(self)
        if self.shape is not None:
            self.shape.delete()
            self.shape = None


class Dot:
    """Petit rectangle coloré dans le monde (une particule), centré sur ``(x, y)``.

    Créé par :meth:`RenderManager.add_dot` ; :meth:`place` le déplace et le
    recolore à chaque image, sans recréer la forme pyglet.

    Attributes:
        x: centre, en pixels du monde.
        y: centre (y vers le bas).
        size: côté du carré.
        color: ``(r, g, b, a)``.
        layer: ordre de dessin parmi les images du monde.
        shape: l'objet pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, x: float, y: float,
                 size: float, color, layer: int) -> None:
        self._render = render
        self.owner = owner
        self.layer = layer
        self.x, self.y, self.size = x, y, size
        self.color = _rgba(color)
        self.shape = render._create_dot(self)

    def place(self, x: float, y: float, size: float, color) -> None:
        """Déplace, redimensionne et recolore le point."""
        self.x, self.y, self.size, self.color = x, y, size, color
        shape = self.shape
        if shape is not None:
            half = size / 2
            x, y = self._render.to_screen(x, y)
            shape.position = (x - half, -y - half)
            shape.width = shape.height = size
            shape.color = color
            shape.visible = True

    def hide(self) -> None:
        """Cache le point (gardé pour être réutilisé)."""
        if self.shape is not None:
            self.shape.visible = False

    def delete(self) -> None:
        """Retire le point."""
        self._render._forget(self)
        if self.shape is not None:
            self.shape.delete()
            self.shape = None


class Patch:
    """Rectangle plein du monde, dessiné projeté : un rectangle sur une carte
    orthogonale, un losange en isométrique (une case du brouillard de guerre).
    Créé par :meth:`RenderManager.add_patch`.

    Attributes:
        x: bord gauche, en pixels du monde.
        y: bord haut (y vers le bas).
        width: largeur, dans le monde.
        height: hauteur, dans le monde.
        color: ``(r, g, b, a)``.
        layer: ordre de dessin parmi les images du monde.
        visible: affiché ?
        shape: l'objet pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, x: float, y: float,
                 width: float, height: float, color, layer: int) -> None:
        self._render = render
        self.owner = owner
        self.layer = layer
        self.x, self.y, self.width, self.height = x, y, width, height
        self.color = _rgba(color)
        self.visible = True
        self.shape = render._create_patch(self)

    def corners(self) -> list[tuple[float, float]]:
        """Les quatre coins à l'écran (y vers le haut, celui de pyglet)."""
        to_screen = self._render.to_screen
        x0, y0, x1, y1 = self.x, self.y, self.x + self.width, self.y + self.height
        return [(sx, -sy) for sx, sy in (to_screen(x0, y0), to_screen(x1, y0),
                                         to_screen(x1, y1), to_screen(x0, y1))]

    def set_color(self, color) -> None:
        """Recolore le rectangle (et le montre)."""
        self.color, self.visible = _rgba(color), True
        if self.shape is not None:
            self.shape.color = self.color
            self.shape.visible = True

    def set_corners(self, colors) -> None:
        """Une couleur par coin (haut-gauche, haut-droit, bas-droit,
        bas-gauche, dans le monde), fondues entre elles : les bords adoucis
        du brouillard. Montre le rectangle."""
        colors = [_rgba(c) for c in colors]
        self.color, self.visible = colors[0], True
        if self.shape is not None:
            self.shape.visible = True
            vertices = getattr(self.shape, "_vertex_list", None)
            if vertices is not None and len(vertices.colors) == 16:
                vertices.colors[:] = [v for c in colors for v in c]
            else:
                self.shape.color = self.color

    def hide(self) -> None:
        """Cache le rectangle (gardé pour être réutilisé)."""
        self.visible = False
        if self.shape is not None:
            self.shape.visible = False

    def delete(self) -> None:
        """Retire le rectangle."""
        self._render._forget(self)
        if self.shape is not None:
            self.shape.delete()
            self.shape = None


class Shadow:
    """Ombre au sol d'une entité : une ellipse sombre centrée sur ses pieds
    (projetée en isométrique). Créée par :meth:`RenderManager.add_shadow`.

    Attributes:
        x: pieds, en pixels du monde.
        y: pieds (y vers le bas).
        width: largeur de l'ellipse à l'écran (sa hauteur en est la moitié).
        color: ``(r, g, b, a)``.
        layer: ordre de dessin.
        lift: pixels du monde affiché dont l'ombre est montée (sur une estrade).
        visible: dessinée ? (une unité cachée par le brouillard cache aussi son ombre)
        shape: l'objet pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, x: float, y: float,
                 width: float, color, layer: int) -> None:
        self._render = render
        self.owner = owner
        self.layer = layer
        self.lift = 0.0
        self.visible = True
        self.x, self.y, self.width = x, y, width
        self.color = _rgba(color)
        self.shape = render._create_shadow(self)

    def place(self, x: float, y: float, width: float | None = None,
              lift: float | None = None) -> None:
        """Déplace l'ombre sous les pieds ``(x, y)``, montée de ``lift``."""
        self.x, self.y = x, y
        if width is not None:
            self.width = width
        if lift is not None:
            self.lift = float(lift)
        if self.shape is not None:
            sx, sy = self._render.to_screen(x, y)
            self.shape.position = (sx, -(sy - self.lift))
            self.shape.a, self.shape.b = self.width / 2, self.width / 4

    def set_layer(self, layer: int) -> None:
        """Change l'ordre de dessin."""
        if layer != self.layer:
            self.layer = layer
            if self.shape is not None:
                self.shape.group = self._render._layer(layer)

    def set_visible(self, visible: bool) -> None:
        """Montre ou cache l'ombre."""
        self.visible = bool(visible)
        if self.shape is not None:
            self.shape.visible = self.visible

    def delete(self) -> None:
        """Retire l'ombre."""
        self._render._forget(self)
        if self.shape is not None:
            self.shape.delete()
            self.shape = None


class Light:
    """Une lampe : un halo de lumière colorée dans le monde, qui éclaire la
    scène assombrie par son ambiance (voir :mod:`orvyx.runtime.post`).
    Créée par :meth:`RenderManager.add_light`.

    Attributes:
        x: centre, en pixels du monde.
        y: centre (y vers le bas).
        radius: portée en pixels du monde (la lumière s'éteint au bord).
        color: ``(r, g, b)`` de 0 à 255.
        intensity: 0 éteinte, 1 pleine ; au-delà, la couleur est saturée.
        sprite: le halo pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, x: float, y: float,
                 radius: float, color, intensity: float) -> None:
        self._render = render
        self.owner = owner
        self.x, self.y = float(x), float(y)
        self.radius = max(1.0, float(radius))
        self.color = tuple(int(c) for c in tuple(color)[:3])
        self.intensity = max(0.0, float(intensity))
        self.sprite = render._create_light(self)
        self._sync()

    def place(self, x: float, y: float) -> None:
        """Déplace la lampe (coordonnées du monde)."""
        self.x, self.y = float(x), float(y)
        self._sync()

    def set(self, *, radius: float | None = None, color=None,
            intensity: float | None = None) -> None:
        """Change la portée, la couleur ou l'intensité."""
        if radius is not None:
            self.radius = max(1.0, float(radius))
        if color is not None:
            self.color = tuple(int(c) for c in tuple(color)[:3])
        if intensity is not None:
            self.intensity = max(0.0, float(intensity))
        self._sync()

    def _sync(self) -> None:
        if self.sprite is None:
            return
        sx, sy = self._render.to_screen(self.x, self.y)
        size = self.sprite.image.width
        self.sprite.update(x=sx, y=-sy, scale=2 * self.radius / size)
        k = self.intensity
        self.sprite.color = tuple(min(255, round(c * k)) for c in self.color)

    def delete(self) -> None:
        """Éteint et retire la lampe."""
        if self in self._render._owned.get(id(self.owner), ()):
            self._render._lights -= 1
        self._render._forget(self)
        if self.sprite is not None:
            self.sprite.delete()
            self.sprite = None


class Mesh:
    """Une image déformée, déjà à l'écran : une tuile du sol sur une pente
    (voir :class:`orvyx.core.relief.TileMesh`). Créée par :meth:`RenderManager.add_mesh`.

    Attributes:
        image: fichier de l'image.
        region: ``(x, y, largeur, hauteur)`` dans l'image, ``None`` : l'image entière.
        mesh: les sommets, leur place dans l'image et leur lumière.
        layer: ordre de dessin.
        opacity: de 0 à 1.
        flip_x: image retournée de gauche à droite.
        flip_y: image retournée de haut en bas.
        vertices: la liste de sommets pyglet (``None`` si le rendu est inactif).
    """

    def __init__(self, render: RenderManager, owner: object, image: Path, region: Region | None,
                 mesh, layer: int, opacity: float, flip_x: bool = False,
                 flip_y: bool = False) -> None:
        self._render = render
        self.owner = owner
        self.image, self.region, self.mesh = image, region, mesh
        self.layer = layer
        self.opacity = max(0.0, min(1.0, opacity))
        self.flip_x, self.flip_y = bool(flip_x), bool(flip_y)
        self.vertices = render._create_mesh(self)

    def delete(self) -> None:
        """Retire l'image du rendu."""
        self._render._forget(self)
        if self.vertices is not None:
            self.vertices.delete()
            self.vertices = None


#: Shader des images déformées : position déjà à l'écran, lumière et opacité par sommet.
MESH_VERTEX = """#version 150 core
    in vec3 position;
    in vec3 tex_coords;
    in vec2 shade;
    out vec3 texture_coords;
    out vec2 vertex_shade;

    uniform WindowBlock
    {
        mat4 projection;
        mat4 view;
    } window;

    void main()
    {
        gl_Position = window.projection * window.view * vec4(position, 1.0);
        texture_coords = tex_coords;
        vertex_shade = shade;
    }
"""

MESH_FRAGMENT = """#version 150 core
    in vec3 texture_coords;
    in vec2 vertex_shade;
    out vec4 final_colors;

    uniform sampler2D sprite_texture;

    void main()
    {
        vec4 color = texture(sprite_texture, texture_coords.xy);
        final_colors = vec4(min(color.rgb * vertex_shade.x, vec3(1.0)), color.a * vertex_shade.y);
    }
"""


_GL_ERROR = re.compile(r"(?:^|\s)0[(:](\d+)\)?(?:\(\d+\))?\s*:\s*error(?:\s+\w+)?\s*:\s*(.*)$",
                       re.IGNORECASE)


def compile_message(error: BaseException, fmt: str = "ligne {line} : {message}") -> str:
    """Message court d'une erreur de compilation : ``ligne 7 : …`` pour chaque
    erreur (les lignes du fichier du projet), sans la source recopiée par pyglet.

    Args:
        fmt: le format d'une erreur (traduit par l'éditeur), avec ``{line}``
            et ``{message}`` (le message du pilote, en anglais).
    """
    found = []
    for line in str(error).splitlines():
        match = _GL_ERROR.search(line)
        if match is not None:
            found.append(fmt.format(line=match.group(1), message=match.group(2).strip()))
    if found:
        return "; ".join(found)
    lines = [line.strip() for line in str(error).splitlines() if "error" in line.lower()]
    return "; ".join(lines) or str(error).strip().splitlines()[-1:][0] if str(error).strip() else "?"


def _shader_error() -> type:
    """L'erreur de shader de pyglet (elle ne dérive pas d'``Exception``)."""
    from pyglet.graphics.shader import ShaderException
    return ShaderException


#: Secondes entre deux regards aux fichiers des shaders du projet (rechargement).
SHADER_CHECK = 0.5


class _UserShader:
    """Un shader du projet : sa source, ses réglages, ses programmes compilés."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.mtime: float | None = None
        self.source = ""
        self.fields: list[dict] = []
        self.ok = False
        self._programs: dict[bool, Any] = {}

    def load(self) -> None:
        from orvyx.core.shaders import parse_uniforms, shader_problems

        try:
            self.mtime = self.path.stat().st_mtime
            self.source = self.path.read_text(encoding="utf-8")
        except OSError as e:
            log.error("Shader %s illisible : %s", self.path, e)
            self.ok = False
            return
        self.fields = parse_uniforms(self.source)
        self._programs = {}
        problems = shader_problems(self.source)
        for problem in problems:
            log.error("Shader %s : %s", self.path.name, problem)
        self.ok = not problems

    def reload(self) -> bool:
        """Relit le fichier s'il a changé ; ``True`` s'il a changé."""
        try:
            mtime = self.path.stat().st_mtime
        except OSError:
            return False
        if mtime == self.mtime:
            return False
        self.load()
        return True

    def _program(self, screen: bool) -> Any:
        if screen not in self._programs:
            from orvyx.runtime.visual_fx import user_program
            try:
                self._programs[screen] = user_program(self.path.stem, self.source, screen)
            except (Exception, _shader_error()) as e:  # noqa: BLE001 — l'erreur de compilation, pour l'auteur
                log.error("Shader %s : %s", self.path.name, compile_message(e))
                self._programs[screen] = None
        return self._programs[screen]

    def sprite_program(self) -> Any:
        """Programme pour les sprites (``None`` : erreur de compilation)."""
        return self._program(False)

    def screen_program(self) -> Any:
        """Programme pour tout l'écran (``None`` : erreur de compilation)."""
        return self._program(True)


def _rgba(color) -> tuple[int, int, int, int]:
    color = tuple(int(c) for c in color)
    return color if len(color) == 4 else (*color[:3], 255)


class RenderManager(Manager):
    """Dessine tout ce que les autres managers lui confient, dans un seul Batch.

    Attributes:
        active: une fenêtre est là, le rendu fonctionne.
        batch: le Batch pyglet du monde (``None`` si inactif).
        ui_batch: le Batch de l'interface, dessiné après le monde, sans caméra.
    """

    name = "render"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.active = False
        self.batch = None
        self.ui_batch = None
        self._ui_layers: dict[int, Any] = {}
        self._fonts: dict[str, str | None] = {}
        #: Famille de la police du jeu (``None`` : police par défaut de pyglet).
        self.font_name: str | None = None
        #: Projection de l'affichage (carte isométrique), ``None`` : aucune.
        self.projection = None
        self._camera = None
        self._world_group = None
        self._layers: dict[int, Any] = {}
        self._textures: dict[Path, Any] = {}
        self._regions: dict[tuple[Path, Region | None, str], Any] = {}
        self._owned: dict[int, list[Drawable]] = defaultdict(list)
        self._view_size: tuple[float, float] | None = None
        #: Éclairage et effets d'écran de la scène (LightingManager).
        self.ambience: Ambience = NEUTRAL
        #: Batch des lampes (halos additionnés dans la carte de lumière).
        self.light_batch = None
        self._light_group = None
        self._lights = 0
        self._post: PostProcess | None = None
        self._mesh_program = None
        #: Classe des sprites du monde (aux effets), ``None`` : pas encore choisie.
        self._sprite_class = None
        self._fx_program = None
        #: Temps du jeu (secondes) : l'ondulation au vent le suit.
        self.time = 0.0
        #: Shaders du projet : fichier → :class:`_UserShader`.
        self._user_shaders: dict[Path, _UserShader] = {}
        self._uniforms: dict[tuple, dict] = {}
        self._shader_check = 0.0
        #: Shader d'écran du projet, ``(fichier, réglages)`` ; ``None`` : aucun.
        self.screen_shader: tuple[Path, dict] | None = None
        #: Voile d'une transition dessiné par shader, par-dessus tout :
        #: ``(style, couverture de 0 à 1, (r, g, b))`` ; ``None`` : aucun.
        self.veil: tuple | None = None
        self._veil_sprite = None
        self._veil_program = None
        self._veil_failed = False

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Crée le Batch et la caméra pyglet si une fenêtre est attachée."""
        window = self.engine.window
        if window is None:
            return
        import pyglet
        from pyglet.window.camera import Camera2D

        self._camera = Camera2D(window, min_zoom=0.01, max_zoom=100.0)
        if getattr(window, "game_scale", 1) != 1:          # fenêtre agrandie : taille du jeu
            self._camera.logical_size = self.engine.view_size
        self._camera.center_origin()
        self.batch = pyglet.graphics.Batch()
        self._world_group = pyglet.graphics.Group()
        self._world_group.set_camera(self._camera)
        self.ui_batch = pyglet.graphics.Batch()
        self.light_batch = pyglet.graphics.Batch()
        self._light_group = pyglet.graphics.Group()
        self._light_group.set_camera(self._camera)
        self.font_name = self._load_font(self.engine.project.font)
        self.active = True

    def update(self, dt: float) -> None:
        """Suit la taille de la fenêtre et règle la couleur de fond pour la
        prochaine image."""
        self.time += dt
        if self.active:
            self._follow_view_size()
            self._shader_check += dt
            if self._shader_check >= SHADER_CHECK and self._user_shaders:
                self._shader_check = 0.0
                self._reload_shaders()
        camera = getattr(self.engine, "camera", None)
        if self.active and camera is not None:
            r, g, b = camera.background
            self.engine.window.context.set_clear_color(r / 255, g / 255, b / 255, 1.0)

    def draw(self) -> None:
        """Place la caméra pyglet comme le CameraManager puis dessine le Batch."""
        if not self.active:
            return
        self._follow_view_size()
        camera = getattr(self.engine, "camera", None)
        if camera is not None:
            zoom = camera.zoom
            x, y = camera.view_position
            # Arrondi au pixel écran : pas de tuiles qui « tremblent » en pixel art.
            self._camera.zoom = zoom
            self._camera.position = (round(x * zoom) / zoom, -round(y * zoom) / zoom)
        if self._fx_program is not None:
            self._fx_program["time"] = self.time
        for uniforms in self._uniforms.values():
            if "time" in uniforms:
                uniforms["time"] = self.time
        user = self._screen_user()
        ambience = self.ambience
        if self._lights or ambience.dark or ambience.grading or ambience.screen or user:
            if self._post is None:
                self._post = PostProcess()
            r, g, b = camera.background if camera is not None else (0, 0, 0)
            window = self.engine.window
            self._post.draw(ambience, window.get_framebuffer_size(), self.engine.view_size,
                            (r / 255, g / 255, b / 255), self.batch.draw, self.light_batch.draw,
                            self.time, user)
        else:
            self.batch.draw()
        self.ui_batch.draw()
        if self.veil is not None:
            self._draw_veil()

    def _follow_view_size(self) -> None:
        """La fenêtre a changé de taille (plein écran choisi dans les Options) :
        la caméra garde l'agrandissement et l'interface, placée depuis le haut
        de l'écran, est recalée."""
        size = self.engine.view_size
        if size == self._view_size:
            return
        self._view_size = size
        scaled = getattr(self.engine.window, "game_scale", 1) != 1
        self._camera.logical_size = size if scaled else None
        for drawables in list(self._owned.values()):
            for drawable in drawables:
                if isinstance(drawable, Widget) and drawable.shape is not None:
                    self._sync_widget(drawable)

    def shutdown(self) -> None:
        """Supprime les images et oublie les textures."""
        for drawables in list(self._owned.values()):
            for drawable in list(drawables):
                drawable.delete()
        self._owned.clear()
        self._regions.clear()
        self._textures.clear()
        self._layers.clear()
        self._ui_layers.clear()
        if self._post is not None:
            self._post.release()
            self._post = None
        self.active = False
        self.batch = None
        self.ui_batch = None
        self.light_batch = None
        self._lights = 0
        self.ambience = NEUTRAL

    # --- API --------------------------------------------------------------

    def add_image(self, owner: object, image: Path, x: float, y: float, *,
                  region: Region | None = None, size: tuple[float, float] | None = None,
                  anchor: str = ANCHOR_TOPLEFT, layer: int = 0,
                  opacity: float = 1.0, projected: bool = True) -> Drawable:
        """Ajoute une image au monde.

        Args:
            owner: manager propriétaire (voir :meth:`remove_owner`).
            image: fichier de l'image.
            x: position dans le monde (coin haut-gauche ou centre, selon ``anchor``).
            y: position dans le monde, y vers le bas.
            region: ``(x, y, largeur, hauteur)`` dans l'image, origine en haut
                à gauche ; ``None`` : l'image entière.
            size: taille dans le monde ; ``None`` : taille en pixels.
            anchor: ``"topleft"`` ou ``"center"``.
            layer: ordre de dessin (les plus grands par-dessus).
            opacity: de 0 à 1.
            projected: ``x``, ``y`` sont dans le monde (projetés en isométrique) ;
                ``False`` : déjà à l'écran.
        """
        drawable = Drawable(self, owner, image, region, x, y, size, anchor, layer, opacity,
                            projected)
        self._owned[id(owner)].append(drawable)
        return drawable

    def add_mesh(self, owner: object, image: Path, mesh: TileMesh, *, region: Region | None = None,
                 layer: int = 0, opacity: float = 1.0, flip_x: bool = False,
                 flip_y: bool = False) -> Mesh:
        """Ajoute une image déformée, déjà à l'écran (voir :class:`Mesh`).

        Args:
            mesh: ses sommets (:class:`orvyx.core.relief.TileMesh`).
            region: ``(x, y, largeur, hauteur)`` dans l'image ; ``None`` : l'image entière.
            flip_x: image retournée de gauche à droite.
            flip_y: image retournée de haut en bas.
        """
        shape = Mesh(self, owner, image, region, mesh, layer, opacity, flip_x, flip_y)
        self._owned[id(owner)].append(shape)
        return shape

    def add_rect(self, owner: object, x: float, y: float, width: float, height: float,
                 color=(255, 255, 255, 255), *, layer: int = 0) -> Widget:
        """Ajoute un rectangle plein à l'interface (coordonnées de l'écran, voir :class:`Widget`)."""
        widget = Widget(self, owner, "rect", x=x, y=y, width=width, height=height,
                        color=color, layer=layer)
        self._owned[id(owner)].append(widget)
        return widget

    def add_text(self, owner: object, text: str, x: float, y: float, *,
                 font_size: float = 16.0, color=(255, 255, 255, 255),
                 anchor_x: str = "left", anchor_y: str = "top", layer: int = 0,
                 width: float = 0.0, font: str | None = None) -> Widget:
        """Ajoute un texte à l'interface (coordonnées de l'écran, voir :class:`Widget`).

        Args:
            width: largeur au-delà de laquelle le texte passe à la ligne (0 : une seule ligne).
        """
        widget = Widget(self, owner, "text", text=text, x=x, y=y, font_size=font_size,
                        color=color, anchor_x=anchor_x, anchor_y=anchor_y, layer=layer,
                        width=width, font=font)
        self._owned[id(owner)].append(widget)
        return widget

    def add_ui_image(self, owner: object, image: Path, x: float, y: float, width: float,
                     height: float, *, layer: int = 0, opacity: float = 1.0) -> Widget:
        """Ajoute une image à l'interface, étirée sur ``width`` × ``height``
        (coordonnées de l'écran, voir :class:`Widget`)."""
        widget = Widget(self, owner, "image", image=Path(image), x=x, y=y, width=width,
                        height=height, layer=layer,
                        color=(255, 255, 255, round(255 * max(0.0, min(1.0, opacity)))))
        self._owned[id(owner)].append(widget)
        return widget

    def to_screen(self, x: float, y: float) -> tuple[float, float]:
        """Point du monde → point affiché (projeté en isométrique), y vers le bas."""
        return self.projection.to_screen(x, y) if self.projection is not None else (x, y)

    def font_family(self, font: str | None) -> str | None:
        """Famille d'une police : un nom, ou un fichier ``.ttf`` / ``.otf`` du
        projet (chargé une fois) ; ``None`` : la police du jeu."""
        if not font:
            return self.font_name
        if font not in self._fonts:
            self._fonts[font] = self._load_font(font) if self.active else font
        return self._fonts[font] or self.font_name

    def add_dot(self, owner: object, x: float, y: float, size: float, color,
                layer: int = 0) -> Dot:
        """Ajoute un point coloré dans le monde (voir :class:`Dot`)."""
        dot = Dot(self, owner, x, y, size, color, layer)
        self._owned[id(owner)].append(dot)
        return dot

    def add_patch(self, owner: object, x: float, y: float, width: float, height: float,
                  color, layer: int = 0) -> Patch:
        """Ajoute un rectangle du monde, dessiné projeté (voir :class:`Patch`)."""
        patch = Patch(self, owner, x, y, width, height, color, layer)
        self._owned[id(owner)].append(patch)
        return patch

    def add_shadow(self, owner: object, x: float, y: float, width: float,
                   color=(0, 0, 0, 70), layer: int = 0) -> Shadow:
        """Ajoute une ombre au sol (voir :class:`Shadow`)."""
        shadow = Shadow(self, owner, x, y, width, color, layer)
        self._owned[id(owner)].append(shadow)
        return shadow

    def add_light(self, owner: object, x: float, y: float, radius: float,
                  color=(255, 220, 160), intensity: float = 1.0) -> Light:
        """Ajoute une lampe au monde (voir :class:`Light`) : elle éclaire la
        scène assombrie par la lumière ambiante (:attr:`ambience`)."""
        light = Light(self, owner, x, y, radius, color, intensity)
        self._owned[id(owner)].append(light)
        self._lights += 1
        return light

    def set_ambience(self, ambience: Ambience | None) -> None:
        """Éclairage et effets d'écran de la scène ; ``None`` : aucun."""
        self.ambience = ambience if ambience is not None else NEUTRAL

    def measure_text(self, text: str, font_size: float = 16.0,
                     width: float = 0.0, font: str | None = None) -> tuple[float, float]:
        """Taille en pixels de ``text`` affiché (passé à la ligne à ``width`` si > 0).

        Sans fenêtre, une estimation (largeur moyenne des lettres).
        """
        if self.active:
            import pyglet

            label = pyglet.text.Label(text, font_name=self.font_family(font), font_size=font_size,
                                      width=int(width) or None, multiline=width > 0)
            size = float(label.content_width), float(label.content_height)
            label.delete()
            return size
        char = font_size * 0.6
        if width > 0:
            lines = textwrap.wrap(text, max(1, int(width // char))) or [""]
        else:
            lines = text.splitlines() or [""]
        return max(len(line) for line in lines) * char, len(lines) * font_size * 1.5

    def drawable_of(self, entity) -> Drawable | None:
        """L'image affichée de l'entité ``entity`` (un personnage, une unité,
        un bâtiment), ``None`` si elle n'en a pas."""
        for name in ("entities", "objects"):
            manager = getattr(self.engine, name, None)
            found = manager.find(entity.uid) if manager is not None else None
            drawable = getattr(found, "drawable", None)
            if drawable is not None:
                return drawable
        return None

    def owned(self, owner: object) -> list[Drawable]:
        """Les images ajoutées par ``owner``."""
        return list(self._owned.get(id(owner), ()))

    def remove_owner(self, owner: object) -> None:
        """Supprime toutes les images ajoutées par ``owner``."""
        for drawable in self.owned(owner):
            drawable.delete()
        self._owned.pop(id(owner), None)

    def image_size(self, image: Path, region: Region | None = None) -> tuple[float, float]:
        """Taille en pixels de ``region`` (ou de l'image), ``(0, 0)`` si illisible."""
        if region is not None:
            return float(region[2]), float(region[3])
        data = self.engine.resources.image(image)
        return (float(data.width), float(data.height)) if data is not None else (0.0, 0.0)

    # --- interne ----------------------------------------------------------

    def _create_sprite(self, drawable: Drawable) -> Any | None:
        if not self.active:
            return None
        texture = self._region(drawable.image, drawable.region, drawable.anchor)
        if texture is None:
            return None

        # pyglet 3 : l'ancre est celle du Sprite (celle de la texture est ignorée) ;
        # nommée, elle suit la taille de chaque nouvelle image d'une animation.
        anchor = "center" if drawable.anchor == ANCHOR_CENTER else None
        user = self._sprite_user(drawable)
        if user is not None:
            from orvyx.runtime.visual_fx import shader_sprite_class
            sprite = shader_sprite_class()(texture, 0, 0, batch=self.batch,
                                           group=self._layer(drawable.layer), anchor=anchor,
                                           program=user[0], uniforms=user[1])
        else:
            sprite = self._world_sprite_class()(texture, 0, 0, batch=self.batch,
                                                group=self._layer(drawable.layer), anchor=anchor)
        drawable.sprite = sprite
        drawable._sync_scale()
        drawable._sync_position()
        drawable._sync_style()
        if drawable.effects:
            drawable._sync_effects()
        return sprite

    # --- shaders du projet ---------------------------------------------------

    def _user_shader(self, path: Path) -> _UserShader | None:
        """Le shader du projet ``path``, compilé (``None`` : illisible ou en erreur)."""
        entry = self._user_shaders.get(path)
        if entry is None:
            entry = self._user_shaders[path] = _UserShader(path)
            entry.load()
        return entry if entry.ok else None

    def _values(self, entry: _UserShader, program, settings: dict) -> dict:
        """Réglages à poser sur ``program`` (ceux qu'il lit), partagés entre les
        images aux mêmes réglages ; ``time`` suit le temps du jeu."""
        from orvyx.core.shaders import uniform_values

        values = {k: v for k, v in uniform_values(entry.fields, settings).items()
                  if k in program.uniforms}
        if "time" in program.uniforms:
            values["time"] = self.time
        key = (id(program), tuple(sorted((k, repr(v)) for k, v in values.items() if k != "time")))
        if key not in self._uniforms:
            self._uniforms[key] = values
        return self._uniforms[key]

    def _sprite_user(self, drawable: Drawable) -> tuple | None:
        """``(programme, réglages)`` du shader de ``drawable``, ``None`` : sans."""
        if drawable.shader is None or self._world_sprite_class() is not self._sprite_class \
                or self._fx_program is None:
            return None
        entry = self._user_shader(drawable.shader[0])
        if entry is None or entry.sprite_program() is None:
            return None
        program = entry.sprite_program()
        return program, self._values(entry, program, drawable.shader[1])

    def _screen_user(self) -> tuple | None:
        if self.screen_shader is None or not self.active:
            return None
        entry = self._user_shader(self.screen_shader[0])
        program = entry.screen_program() if entry is not None else None
        if program is None:
            return None
        return program, self._values(entry, program, self.screen_shader[1])

    def _rebuild_sprite(self, drawable: Drawable) -> None:
        """Refait le sprite de ``drawable`` (son shader a changé)."""
        if drawable.sprite is None:
            return
        drawable.sprite.delete()
        drawable.sprite = None
        self._create_sprite(drawable)

    def _reload_shaders(self) -> None:
        """Recharge les shaders du projet dont le fichier a changé."""
        changed = [path for path, entry in self._user_shaders.items() if entry.reload()]
        if not changed:
            return
        self._uniforms.clear()
        for drawables in self._owned.values():
            for drawable in drawables:
                if drawable.shader is not None and drawable.shader[0] in changed:
                    self._rebuild_sprite(drawable)

    def veil_ready(self) -> bool:
        """Le voile des transitions par shader peut-il être dessiné ?"""
        if not self.active or self._veil_failed:
            return False
        if self._veil_program is None:
            import pyglet

            from orvyx.runtime.visual_fx import VEIL_FRAGMENT
            try:
                from pyglet.graphics.api.gl.sprite import vertex_source
                from pyglet.graphics.attributes import color_byte_layout
                self._veil_program = pyglet.graphics.api.get_cached_shader(
                    "orvyx_veil", (vertex_source, "vertex"), (VEIL_FRAGMENT, "fragment"),
                    vertex_layout=color_byte_layout)
                white = pyglet.image.SolidColorImagePattern((255, 255, 255, 255))
                self._veil_sprite = pyglet.sprite.Sprite(
                    white.create_image(4, 4).get_texture(), 0, 0, program=self._veil_program)
            except (Exception, _shader_error()):  # noqa: BLE001 — une carte graphique trop ancienne
                log.exception("Shader des transitions indisponible : simples fondus")
                self._veil_failed = True
                return False
        return True

    def _draw_veil(self) -> None:
        from orvyx.core.transitions import STYLES

        if not self.veil_ready():
            return
        style, amount, color = self.veil
        width, height = self.engine.view_size
        program = self._veil_program
        program["progress"] = float(amount)
        program["style"] = float(STYLES.index(style)) if style in STYLES else 0.0
        program["veil"] = tuple(c / 255 for c in color[:3])
        program["aspect"] = (width / height if height else 1.0, 1.0)
        sprite = self._veil_sprite
        sprite.update(x=0, y=0, scale_x=width / 4, scale_y=height / 4)
        sprite.draw()

    def _world_sprite_class(self) -> type:
        """Le sprite aux effets ; celui de pyglet si son shader ne se compile pas."""
        if self._sprite_class is None:
            import pyglet

            from orvyx.runtime import visual_fx
            try:
                self._fx_program = visual_fx.program()
                self._sprite_class = visual_fx.effect_sprite_class()
            except (Exception, _shader_error()):  # noqa: BLE001 — une carte graphique trop ancienne
                log.exception("Shader des effets indisponible : sprites sans effets")
                self._fx_program = None
                self._sprite_class = pyglet.sprite.Sprite
        return self._sprite_class

    def _create_mesh(self, shape: Mesh) -> Any | None:
        if not self.active:
            return None
        texture = self._region(shape.image, shape.region)
        if texture is None:
            return None
        import pyglet
        from pyglet.enums import BlendFactor, GeometryMode
        from pyglet.sprite import SpriteGroup

        if self._mesh_program is None:
            self._mesh_program = pyglet.graphics.api.get_cached_shader(
                "orvyx_relief_mesh", (MESH_VERTEX, "vertex"), (MESH_FRAGMENT, "fragment"),
                vertex_layout=None)
        group = SpriteGroup(texture, BlendFactor.SRC_ALPHA,
                            BlendFactor.ONE_MINUS_SRC_ALPHA, self._mesh_program,
                            parent=self._layer(shape.layer))
        tc = texture.tex_coords                  # bas-gauche, bas-droit, haut-droit, haut-gauche
        s0, s1, t_bottom, t_top = tc[0], tc[3], tc[1], tc[10]
        mesh = shape.mesh
        position, tex_coords, shade = [], [], []
        for (x, y), (u, v), light in zip(mesh.points, mesh.uvs, mesh.shades):
            u = 1.0 - u if shape.flip_x else u
            v = 1.0 - v if shape.flip_y else v
            position += (x, -y, 0.0)
            tex_coords += (s0 + (s1 - s0) * u, t_top + (t_bottom - t_top) * v, 0.0)
            shade += (light, shape.opacity)
        return self._mesh_program.vertex_list_indexed(
            len(mesh.points), GeometryMode.TRIANGLES, mesh.triangles, self.batch, group,
            position=position, tex_coords=tex_coords, shade=shade)

    def _create_dot(self, dot: Dot) -> Any | None:
        if not self.active:
            return None
        import pyglet

        half = dot.size / 2
        x, y = self.to_screen(dot.x, dot.y)
        shape = pyglet.shapes.Rectangle(x - half, -y - half, dot.size, dot.size,
                                        color=dot.color, batch=self.batch,
                                        group=self._layer(dot.layer))
        return shape

    def _create_patch(self, patch: Patch) -> Any | None:
        if not self.active:
            return None
        import pyglet

        return pyglet.shapes.Polygon(*patch.corners(), color=patch.color, batch=self.batch,
                                     group=self._layer(patch.layer))

    def _create_shadow(self, shadow: Shadow) -> Any | None:
        if not self.active:
            return None
        import pyglet

        x, y = self.to_screen(shadow.x, shadow.y)
        return pyglet.shapes.Ellipse(x, -y, shadow.width / 2, shadow.width / 4,
                                     color=shadow.color, batch=self.batch,
                                     group=self._layer(shadow.layer))

    def _create_light(self, light: Light) -> Any | None:
        if not self.active:
            return None
        import pyglet
        from pyglet.enums import BlendFactor

        if self._post is None:
            self._post = PostProcess()
        # Additionnée à la lumière ambiante : les halos qui se croisent s'ajoutent.
        return pyglet.sprite.Sprite(self._post.glow_texture, 0, 0, anchor="center",
                                    blend_src=BlendFactor.ONE, blend_dest=BlendFactor.ONE,
                                    batch=self.light_batch, group=self._light_group,
                                    subpixel=True)

    def _create_widget(self, widget: Widget) -> Any | None:
        if not self.active:
            return None
        import pyglet

        group = self._ui_layer(widget.layer)
        if widget.kind == "rect":
            shape = pyglet.shapes.Rectangle(0, 0, 1, 1, batch=self.ui_batch, group=group)
        elif widget.kind == "image":
            texture = self._texture(widget.image) if widget.image is not None else None
            if texture is None:
                return None
            shape = pyglet.sprite.Sprite(texture, 0, 0, batch=self.ui_batch, group=group)
        else:
            shape = pyglet.text.Label("", font_name=self.font_family(widget.font),
                                      batch=self.ui_batch, group=group)
        widget.shape = shape
        self._sync_widget(widget)
        return shape

    def _sync_widget(self, widget: Widget) -> None:
        shape = widget.shape
        screen_height = self.engine.view_size[1]
        if widget.kind == "rect":
            shape.position = (widget.x, screen_height - widget.y - widget.height)
            shape.width, shape.height = widget.width, widget.height
        elif widget.kind == "image":
            texture = shape.image
            shape.update(x=widget.x, y=screen_height - widget.y - widget.height,
                         scale_x=widget.width / max(1, texture.width),
                         scale_y=widget.height / max(1, texture.height))
            shape.opacity = widget.color[3]
            shape.visible = widget.visible
            return
        else:
            shape.text = widget.text
            shape.font_size = widget.font_size
            if widget.width > 0:                    # pyglet : largeur avant multiline
                shape.width = int(widget.width)
                shape.multiline = True
            else:
                shape.multiline = False
                shape.width = None
            shape.anchor_x, shape.anchor_y = widget.anchor_x, widget.anchor_y
            shape.position = (widget.x, screen_height - widget.y, 0)
        shape.color = widget.color
        shape.visible = widget.visible

    def _load_font(self, font: str) -> str | None:
        """Famille de la police du jeu : un nom, ou un fichier .ttf/.otf du projet
        (chargé dans pyglet) ; ``None`` : police par défaut."""
        if not font:
            return None
        if Path(font).suffix.lower() not in (".ttf", ".otf"):
            return font
        path = self.engine.resources.resolve(font)
        try:
            import pyglet
            from PIL import ImageFont

            family = ImageFont.truetype(str(path)).getname()[0]   # vérifie le fichier d'abord
            pyglet.font.add_file(str(path))
            return family
        except Exception as e:  # noqa: BLE001 — sans sa police, le jeu reste lisible
            log.warning("Police illisible (%s) : %s", path, e)
            return None

    def _ui_layer(self, order: int) -> Any:
        if order not in self._ui_layers:
            import pyglet

            self._ui_layers[order] = pyglet.graphics.Group(order=order)
        return self._ui_layers[order]

    def _forget(self, drawable: Drawable) -> None:
        owned = self._owned.get(id(drawable.owner))
        if owned and drawable in owned:
            owned.remove(drawable)

    def _layer(self, order: int) -> Any:
        if order not in self._layers:
            import pyglet

            self._layers[order] = pyglet.graphics.Group(order=order, parent=self._world_group)
        return self._layers[order]

    def _texture(self, image: Path) -> Any | None:
        if image not in self._textures:
            data = self.engine.resources.image(image)
            if data is None:
                self._textures[image] = None
            else:
                from pyglet.enums import TextureFilter
                from pyglet.graphics.texture import Texture

                smooth = self.engine.project.render_mode != "nearest"
                filters = TextureFilter.LINEAR if smooth else TextureFilter.NEAREST
                if smooth:
                    from orvyx.runtime.managers.resources import bleed_edges

                    data = bleed_edges(data)  # pas de liseré noir au bord des images
                self._textures[image] = Texture.create_from_image(data, filters=filters)
        return self._textures[image]

    def _region(self, image: Path, region: Region | None, anchor: str = ANCHOR_TOPLEFT) -> Any | None:
        """Texture de ``region``, gardée en cache (l'ancre est posée sur le Sprite)."""
        texture = self._texture(image)
        if texture is None:
            return None
        key = (image, region)
        if key not in self._regions:
            if region is None:
                result = texture
            else:
                rx, ry, rw, rh = region if region is not None else (0, 0, texture.width, texture.height)
                # pyglet compte les lignes depuis le bas de l'image.
                result = texture.get_region(rx, texture.height - ry - rh, rw, rh)
            self._regions[key] = result
        return self._regions[key]
