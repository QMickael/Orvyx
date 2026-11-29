"""ResourceManager : chemins des assets et cache des images décodées."""

from __future__ import annotations

import logging
from pathlib import Path

import pyglet
from pyglet.image import ImageData

from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)


class ResourceManager(Manager):
    """Résout les chemins d'assets et garde chaque image décodée une seule fois.

    Les images sont lues sans contexte OpenGL (:class:`pyglet.image.ImageData`) :
    le RenderManager en fait des textures. Formats : ceux de pyglet (PNG…) et
    les sprites Orvyx ``.osprite`` (première image, calques fusionnés).
    """

    name = "resources"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._images: dict[Path, ImageData | None] = {}

    def resolve(self, path: str | Path, relative_to: Path | None = None) -> Path:
        """Chemin réel d'un asset.

        Args:
            path: chemin absolu, ou relatif (à ``relative_to``, sinon à la
                racine du projet).
            relative_to: dossier de référence, par exemple celui d'une carte
                pour ses jeux de tuiles.
        """
        p = Path(path)
        if p.is_absolute():
            return p
        base = relative_to if relative_to is not None else self.engine.project.root
        return (base / p).resolve()

    def image(self, path: str | Path, relative_to: Path | None = None) -> ImageData | None:
        """Image décodée de ``path`` (gardée en cache), ``None`` si illisible.

        Un fichier absent ou abîmé est signalé une seule fois dans le journal.
        """
        real = self.resolve(path, relative_to)
        if real not in self._images:
            try:
                self._images[real] = _load_image(real)
            except Exception as e:  # noqa: BLE001 — un asset abîmé ne doit pas arrêter le jeu
                log.warning("Image illisible (%s) : %s", real, e)
                self._images[real] = None
        return self._images[real]

    def shutdown(self) -> None:
        """Oublie les images en cache."""
        self._images.clear()


def _load_image(path: Path) -> ImageData:
    """Décode ``path`` en :class:`ImageData` (``.osprite`` via le cœur d'Orvyx)."""
    if path.suffix.lower() == ".osprite":
        from orvyx.core.sprite import SpriteDocument

        pil = SpriteDocument.load_orvyx(path).composite(0).convert("RGBA")
        # Pas négatif : lignes de haut en bas, comme dans PIL.
        return ImageData(pil.width, pil.height, "RGBA", pil.tobytes(), pitch=-pil.width * 4)
    return pyglet.image.load(str(path))
