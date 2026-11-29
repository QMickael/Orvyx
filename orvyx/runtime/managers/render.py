"""RenderManager : textures, couches de dessin et caméra pyglet 3.

Seul manager qui touche à OpenGL. Sans fenêtre (tests, outils), il reste
inactif : :meth:`RenderManager.add_image` ne crée rien et renvoie ``None``.

Les autres managers parlent en coordonnées du monde de l'éditeur (y vers
le bas) ; la conversion vers pyglet (y vers le haut) se fait ici.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from pathlib import Path
from typing import Any

from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

Region = tuple[int, int, int, int]


class RenderManager(Manager):
    """Dessine tout ce que les autres managers lui confient, dans un seul Batch.

    Attributes:
        active: une fenêtre est là, le rendu fonctionne.
        batch: le Batch pyglet du monde (``None`` si inactif).
    """

    name = "render"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.active = False
        self.batch = None
        self._camera = None
        self._world_group = None
        self._layers: dict[int, Any] = {}
        self._textures: dict[Path, Any] = {}
        self._regions: dict[tuple[Path, Region], Any] = {}
        self._owned: dict[int, list[Any]] = defaultdict(list)

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Crée le Batch et la caméra pyglet si une fenêtre est attachée."""
        window = self.engine.window
        if window is None:
            return
        import pyglet
        from pyglet.window.camera import Camera2D

        self._camera = Camera2D(window, min_zoom=0.01, max_zoom=100.0)
        self._camera.center_origin()
        self.batch = pyglet.graphics.Batch()
        self._world_group = pyglet.graphics.Group()
        self._world_group.set_camera(self._camera)
        self.active = True

    def update(self, dt: float) -> None:
        """Règle la couleur de fond pour la prochaine image."""
        camera = getattr(self.engine, "camera", None)
        if self.active and camera is not None:
            r, g, b = camera.background
            self.engine.window.context.set_clear_color(r / 255, g / 255, b / 255, 1.0)

    def draw(self) -> None:
        """Place la caméra pyglet comme le CameraManager puis dessine le Batch."""
        if not self.active:
            return
        camera = getattr(self.engine, "camera", None)
        if camera is not None:
            zoom = camera.zoom
            x, y = camera.view_position
            # Arrondi au pixel écran : pas de tuiles qui « tremblent » en pixel art.
            self._camera.zoom = zoom
            self._camera.position = (round(x * zoom) / zoom, -round(y * zoom) / zoom)
        self.batch.draw()

    def shutdown(self) -> None:
        """Supprime les sprites et oublie les textures."""
        for sprites in self._owned.values():
            for sprite in sprites:
                sprite.delete()
        self._owned.clear()
        self._regions.clear()
        self._textures.clear()
        self._layers.clear()
        self.active = False
        self.batch = None

    # --- API --------------------------------------------------------------

    def add_image(self, owner: object, image: Path, x: float, y: float, *,
                  region: Region | None = None, size: tuple[float, float] | None = None,
                  layer: int = 0, opacity: float = 1.0) -> Any | None:
        """Ajoute une image au monde.

        Args:
            owner: manager propriétaire (voir :meth:`remove_owner`).
            image: fichier de l'image.
            x: bord gauche dans le monde.
            y: bord haut dans le monde (y vers le bas).
            region: ``(x, y, largeur, hauteur)`` dans l'image, origine en haut
                à gauche ; ``None`` : l'image entière.
            size: taille dans le monde ; ``None`` : taille en pixels.
            layer: ordre de dessin (les plus grands par-dessus).
            opacity: de 0 à 1.

        Returns:
            Le sprite pyglet, ou ``None`` (rendu inactif, image illisible).
        """
        if not self.active:
            return None
        texture = self._region(image, region)
        if texture is None:
            return None
        import pyglet

        width, height = size if size is not None else (texture.width, texture.height)
        sprite = pyglet.sprite.Sprite(texture, x, -(y + height),
                                      batch=self.batch, group=self._layer(layer))
        sprite.update(scale_x=width / texture.width, scale_y=height / texture.height)
        sprite.opacity = round(max(0.0, min(1.0, opacity)) * 255)
        self._owned[id(owner)].append(sprite)
        return sprite

    def remove_owner(self, owner: object) -> None:
        """Supprime toutes les images ajoutées par ``owner``."""
        for sprite in self._owned.pop(id(owner), []):
            sprite.delete()

    # --- textures ---------------------------------------------------------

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
                self._textures[image] = Texture.create_from_image(data, filters=filters)
        return self._textures[image]

    def _region(self, image: Path, region: Region | None) -> Any | None:
        texture = self._texture(image)
        if texture is None or region is None:
            return texture
        key = (image, region)
        if key not in self._regions:
            rx, ry, rw, rh = region
            # pyglet compte les lignes depuis le bas de l'image.
            self._regions[key] = texture.get_region(rx, texture.height - ry - rh, rw, rh)
        return self._regions[key]
