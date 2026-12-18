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
        self._opaque: dict[tuple, tuple[float, float, float, float] | None] = {}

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

    def opaque_width(self, path: str | Path, region: tuple[int, int, int, int] | None = None) -> float | None:
        """Part (0 à 1) de la largeur de ``region`` (``(x, y, largeur,
        hauteur)``, y depuis le haut ; toute l'image sans région) occupée par
        des pixels visibles : un personnage dans une case élargie pour son
        arme ne fait pas une ombre de la largeur de la case. ``None`` si
        l'image est illisible ou la région vide. Gardée en cache."""
        box = self.opaque_box(path, region)
        return None if box is None else box[2] - box[0]

    def opaque_box(self, path: str | Path, region: tuple[int, int, int, int] | None = None
                   ) -> tuple[float, float, float, float] | None:
        """Rectangle des pixels visibles de ``region`` (voir :meth:`opaque_width`),
        en parts de sa largeur et de sa hauteur : ``(gauche, haut, droite,
        bas)``, de 0 à 1, y depuis le haut. ``None`` si l'image est illisible.
        Gardé en cache."""
        key = (str(path), tuple(region) if region else None)
        if key not in self._opaque:
            self._opaque[key] = _opaque_box(self.image(path), region)
        return self._opaque[key]

    def shutdown(self) -> None:
        """Oublie les images en cache."""
        self._images.clear()
        self._opaque.clear()


#: Pixels de bord recolorés par :func:`bleed_edges` : assez pour le filtrage
#: linéaire (il lit les texels voisins), zoom avant comme arrière.
BLEED_PASSES = 2
#: Alpha au-delà duquel un pixel compte comme visible (:func:`_opaque_width`).
OPAQUE_ALPHA = 64


def _opaque_box(data: ImageData | None, region) -> tuple[float, float, float, float] | None:
    """Voir :meth:`ResourceManager.opaque_box`."""
    if data is None:
        return None
    from PIL import Image

    w, h = data.width, data.height
    img = Image.frombytes("RGBA", (w, h), data.get_bytes("RGBA", -w * 4))
    if region:
        x, y, rw, rh = (int(v) for v in region)
        img = img.crop((x, y, x + rw, y + rh))
    if img.width <= 0 or img.height <= 0:
        return None
    box = img.getchannel("A").point(lambda a: 255 if a > OPAQUE_ALPHA else 0).getbbox()
    if box is None:
        return (0.5, 0.5, 0.5, 0.5)
    return box[0] / img.width, box[1] / img.height, box[2] / img.width, box[3] / img.height


def _opaque_width(data: ImageData | None, region) -> float | None:
    """Voir :meth:`ResourceManager.opaque_width`."""
    box = _opaque_box(data, region)
    return None if box is None else box[2] - box[0]


def bleed_edges(data: ImageData) -> ImageData:
    """Copie de ``data`` dont les pixels transparents prennent la couleur de
    leur voisin visible (leur alpha reste nul).

    En filtrage linéaire, un bord d'image mélange ses texels visibles à ceux
    d'à côté : s'ils sont transparents *et noirs* (le cas d'une image
    détourée), le bord s'assombrit. On voit alors un liseré autour des
    sprites et un joint sombre entre les tuiles qui se touchent (losanges
    isométriques) dès que le zoom n'est pas entier. Une image sans pixel
    transparent est rendue telle quelle.
    """
    from PIL import Image, ImageChops

    w, h = data.width, data.height
    img = Image.frombytes("RGBA", (w, h), bytes(data.get_bytes("RGBA", -w * 4)))
    alpha = img.getchannel("A")
    if alpha.getextrema()[0] > 0:
        return data
    known = alpha.point(lambda v: 255 if v else 0)
    if known.getextrema()[1] == 0:
        return data
    color = img.copy()
    color.putalpha(known)
    for _ in range(BLEED_PASSES):
        grown = color.copy()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            moved = Image.new("RGBA", (w, h), (0, 0, 0, 0))
            moved.paste(color, (dx, dy))
            # Les trous (rien de connu) que le voisin décalé peut remplir.
            holes = ImageChops.invert(grown.getchannel("A"))
            grown.paste(moved, (0, 0), ImageChops.multiply(holes, moved.getchannel("A")))
        color = grown
    color.putalpha(alpha)
    return ImageData(w, h, "RGBA", color.tobytes(), pitch=-w * 4)


def _load_image(path: Path) -> ImageData:
    """Décode ``path`` en :class:`ImageData` (``.osprite`` via le cœur d'Orvyx)."""
    if path.suffix.lower() == ".osprite":
        from orvyx.core.sprite import SpriteDocument

        pil = SpriteDocument.load_orvyx(path).composite(0).convert("RGBA")
        # Pas négatif : lignes de haut en bas, comme dans PIL.
        return ImageData(pil.width, pil.height, "RGBA", pil.tobytes(), pitch=-pil.width * 4)
    return pyglet.image.load(str(path))
