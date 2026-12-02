"""
orvyx/core/sprite.py
════════════════════
Modèle de données sprite partagé entre OrvyxEd et l'engine Orvyx.

Zéro dépendance Qt — PIL/Pillow uniquement.

Classes publiques :
  SpriteDocument  — document complet (frames, layers, undo/redo)
  LayerData       — couche avec N images PIL (une par frame)

Format de sérialisation natif Orvyx (.osprite) :
  JSON + pixels PNG encodés en base64, un par (layer, frame).
"""
from __future__ import annotations

import base64
import io
import json
from dataclasses import dataclass, field
from pathlib import Path

from PIL import Image

from orvyx.core.fileio import atomic_write_json
from orvyx.core.undo import SnapshotUndo

# ── Constantes ────────────────────────────────────────────────────────────────

ORVYX_FORMAT_VERSION = "1.0"
PIL_MODE    = "RGBA"
MAX_UNDO    = 64
DEFAULT_W   = 16
DEFAULT_H   = 16


# ── Helpers PIL ───────────────────────────────────────────────────────────────

def blank_image(w: int, h: int) -> Image.Image:
    """Image RGBA transparente."""
    return Image.new(PIL_MODE, (w, h), (0, 0, 0, 0))


def clone_image(img: Image.Image) -> Image.Image:
    """Copie indépendante d'une image PIL."""
    return img.copy()


def image_to_b64(img: Image.Image) -> str:
    """PIL.Image → PNG base64 string."""
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def b64_to_image(data: str) -> Image.Image:
    """PNG base64 string → PIL.Image (RGBA)."""
    buf = io.BytesIO(base64.b64decode(data))
    return Image.open(buf).convert(PIL_MODE)


# ══════════════════════════════════════════════════════════════════════════════
#  LAYER
# ══════════════════════════════════════════════════════════════════════════════

@dataclass
class LayerData:
    """Calque d'un sprite : une image PIL RGBA par image de l'animation.

    Attributes:
        name: nom affiché.
        visible: affiché et fusionné dans le rendu.
        locked: protégé contre le dessin.
        opacity: opacité de fusion (0 à 1).
        images: une image par image de l'animation.
    """
    name:    str
    visible: bool  = True
    locked:  bool  = False
    opacity: float = 1.0

    # Une PIL.Image par frame
    images: list[Image.Image] = field(default_factory=list)

    def clone(self) -> "LayerData":
        """Copie indépendante du calque (images comprises)."""
        c = LayerData(self.name, self.visible, self.locked, self.opacity)
        c.images = [clone_image(img) for img in self.images]
        return c

    def to_orvyx(self) -> dict:
        """Calque au format ``.osprite`` (images en PNG base64)."""
        return {
            "name":    self.name,
            "visible": self.visible,
            "locked":  self.locked,
            "opacity": self.opacity,
            "frames":  [image_to_b64(img) for img in self.images],
        }

    @staticmethod
    def from_orvyx(d: dict) -> "LayerData":
        """Calque lu depuis :meth:`to_orvyx`."""
        layer = LayerData(
            name    = d.get("name",    "Layer"),
            visible = d.get("visible", True),
            locked  = d.get("locked",  False),
            opacity = d.get("opacity", 1.0),
        )
        layer.images = [b64_to_image(f) for f in d.get("frames", [])]
        return layer


# ══════════════════════════════════════════════════════════════════════════════
#  DOCUMENT
# ══════════════════════════════════════════════════════════════════════════════

class SpriteDocument:
    """
    Document sprite complet — modèle partagé editor/engine.

    Toutes les mutations passent par cette classe pour que
    l'undo/redo reste cohérent.
    Les pixels sont stockés en PIL.Image (RGBA).
    """

    def __init__(self, width: int = DEFAULT_W, height: int = DEFAULT_H,
                 frame_count: int = 1):
        self.width        = width
        self.height       = height
        self.frame_rate   = 8
        self.layers: list[LayerData] = []
        self._frame_count = frame_count
        self._path: Path | None = None
        #: Colonnes de la planche d'origine (:meth:`from_spritesheet`), reprises
        #: par :meth:`to_spritesheet` ; ``None`` : une seule ligne.
        self.sheet_columns: int | None = None

        self._history: SnapshotUndo[list[LayerData]] = SnapshotUndo(
            capture=lambda: [layer.clone() for layer in self.layers],
            restore=self._restore_layers,
            limit=MAX_UNDO,
        )
        self._dirty = False
        self.mark_saved()

    # ── Modifications non enregistrées ────────────────────────────────────────

    def _signature(self) -> tuple:
        """Contenu comparable du document (dimensions, calques, pixels)."""
        return (self.width, self.height, self.frame_rate, tuple(
            (layer.name, layer.visible, layer.locked, layer.opacity,
             tuple((img.mode, img.size, img.tobytes()) for img in layer.images))
            for layer in self.layers))

    def mark_saved(self) -> None:
        """L'état courant devient la référence (fichier chargé ou enregistré)."""
        self._saved = self._signature()
        self._dirty = False

    # ── Factory ───────────────────────────────────────────────────────────────

    @classmethod
    def blank(cls, width: int = DEFAULT_W, height: int = DEFAULT_H,
              frame_count: int = 1) -> "SpriteDocument":
        """Sprite transparent d'un calque, marqué enregistré."""
        doc = cls(width, height, frame_count)
        layer = LayerData("Layer 0")
        layer.images = [blank_image(width, height) for _ in range(frame_count)]
        doc.layers.append(layer)
        doc.mark_saved()
        return doc

    # ── Frame helpers ─────────────────────────────────────────────────────────

    @property
    def frame_count(self) -> int:
        """Nombre d'images de l'animation."""
        if not self.layers:
            return self._frame_count
        return len(self.layers[0].images)

    def add_frame(self) -> None:
        """Ajoute une image vide à la fin de l'animation (point d'annulation)."""
        self._push_undo()
        for layer in self.layers:
            layer.images.append(blank_image(self.width, self.height))

    def duplicate_frame(self, idx: int) -> None:
        """Insère une copie de l'image ``idx`` juste après elle (point d'annulation)."""
        self._push_undo()
        for layer in self.layers:
            layer.images.insert(idx + 1, clone_image(layer.images[idx]))

    def remove_frame(self, idx: int) -> None:
        """Supprime l'image ``idx`` (jamais la dernière restante)."""
        if self.frame_count <= 1:
            return
        self._push_undo()
        for layer in self.layers:
            del layer.images[idx]

    # ── Layer helpers ─────────────────────────────────────────────────────────

    def add_layer(self, name: str | None = None) -> int:
        """Ajoute un calque vide au-dessus des autres (point d'annulation).

        Returns:
            Son index (0 : en haut).
        """
        self._push_undo()
        n = name or f"Layer {len(self.layers)}"
        layer = LayerData(n)
        layer.images = [blank_image(self.width, self.height)
                        for _ in range(self.frame_count)]
        self.layers.insert(0, layer)
        return 0

    def remove_layer(self, idx: int) -> None:
        """Supprime le calque ``idx`` (jamais le dernier restant)."""
        if len(self.layers) <= 1:
            return
        self._push_undo()
        del self.layers[idx]

    def duplicate_layer(self, idx: int) -> int:
        """Duplique le calque ``idx`` (« … copy ») au-dessus de lui.

        Returns:
            L'index de la copie.
        """
        self._push_undo()
        clone = self.layers[idx].clone()
        clone.name = clone.name + " copy"
        self.layers.insert(idx, clone)
        return idx

    def move_layer_up(self, idx: int) -> None:
        """Monte le calque ``idx`` d'un cran (vers l'avant-plan)."""
        if idx <= 0:
            return
        self._push_undo()
        self.layers[idx], self.layers[idx - 1] = (
            self.layers[idx - 1], self.layers[idx])

    def move_layer_down(self, idx: int) -> None:
        """Descend le calque ``idx`` d'un cran (vers l'arrière-plan)."""
        if idx >= len(self.layers) - 1:
            return
        self._push_undo()
        self.layers[idx], self.layers[idx + 1] = (
            self.layers[idx + 1], self.layers[idx])

    # ── Pixel access ──────────────────────────────────────────────────────────

    def image(self, layer_idx: int, frame_idx: int) -> Image.Image:
        """Image PIL du calque ``layer_idx`` pour l'image ``frame_idx`` (modifiable)."""
        return self.layers[layer_idx].images[frame_idx]

    def set_pixel(self, layer_idx: int, frame_idx: int,
                  x: int, y: int, rgba: tuple[int, int, int, int]) -> None:
        """Change un pixel (RGBA) ; hors du sprite : ignoré."""
        if 0 <= x < self.width and 0 <= y < self.height:
            self.layers[layer_idx].images[frame_idx].putpixel((x, y), rgba)
            self._dirty = True

    def get_pixel(self, layer_idx: int, frame_idx: int,
                  x: int, y: int) -> tuple[int, int, int, int]:
        """Couleur RGBA d'un pixel."""
        return self.layers[layer_idx].images[frame_idx].getpixel((x, y))  # type: ignore

    def in_bounds(self, x: int, y: int) -> bool:
        """Le pixel (x, y) est-il dans le sprite ?"""
        return 0 <= x < self.width and 0 <= y < self.height

    # ── Composite ─────────────────────────────────────────────────────────────

    def composite(self, frame_idx: int) -> Image.Image:
        """Fusionne tous les layers visibles (bas → haut) en une PIL.Image."""
        result = blank_image(self.width, self.height)
        for layer in reversed(self.layers):   # layers[0] = top
            if not layer.visible:
                continue
            src = layer.images[frame_idx]
            if layer.opacity < 1.0:
                r, g, b, a = src.split()
                a = a.point(lambda v: int(v * layer.opacity))
                src = Image.merge(PIL_MODE, (r, g, b, a))
            result = Image.alpha_composite(result, src)
        return result

    # ── Flip ──────────────────────────────────────────────────────────────────

    def flip_horizontal(self, frame_idx: int) -> None:
        """Retourne horizontalement l'image ``frame_idx`` de tous les calques."""
        self._push_undo()
        for layer in self.layers:
            layer.images[frame_idx] = layer.images[frame_idx].transpose(
                Image.Transpose.FLIP_LEFT_RIGHT)

    def flip_vertical(self, frame_idx: int) -> None:
        """Retourne verticalement l'image ``frame_idx`` de tous les calques."""
        self._push_undo()
        for layer in self.layers:
            layer.images[frame_idx] = layer.images[frame_idx].transpose(
                Image.Transpose.FLIP_TOP_BOTTOM)

    # ── Undo / redo ───────────────────────────────────────────────────────────

    def push_undo(self) -> None:
        """Appeler AVANT toute mutation de pixels (outils)."""
        self._push_undo()

    def _push_undo(self) -> None:
        self._history.checkpoint()

    def _restore_layers(self, snapshot: list[LayerData]) -> None:
        # Copie : le snapshot reste intact pour un éventuel redo
        self.layers = [layer.clone() for layer in snapshot]

    def undo(self) -> bool:
        """Annule la dernière modification ; ``False`` s'il n'y en a pas."""
        return self._history.undo()

    def redo(self) -> bool:
        """Rétablit la dernière modification annulée ; ``False`` s'il n'y en a pas."""
        return self._history.redo()

    @property
    def can_undo(self) -> bool:
        """Y a-t-il une modification à annuler ?"""
        return self._history.can_undo
    @property
    def can_redo(self) -> bool:
        """Y a-t-il une modification à rétablir ?"""
        return self._history.can_redo

    # ── Spritesheet ───────────────────────────────────────────────────────────

    @classmethod
    def sheet_grid(cls, sheet_size: tuple[int, int], frame_w: int, frame_h: int) -> tuple[int, int]:
        """Colonnes et lignes d'images de ``frame_w``×``frame_h`` dans une planche
        (les pixels qui dépassent à droite et en bas sont ignorés)."""
        if frame_w <= 0 or frame_h <= 0:
            return 0, 0
        return sheet_size[0] // frame_w, sheet_size[1] // frame_h

    @classmethod
    def from_spritesheet(cls, sheet: Image.Image, frame_w: int, frame_h: int) -> "SpriteDocument":
        """Découpe une planche en images d'animation, de gauche à droite puis
        de haut en bas, sur un calque ; marqué enregistré.

        Les images entièrement transparentes à la fin de la planche (dernière
        ligne incomplète) sont retirées.

        Raises:
            ValueError: l'image est plus petite qu'une image d'animation.
        """
        cols, rows = cls.sheet_grid(sheet.size, frame_w, frame_h)
        if cols == 0 or rows == 0:
            raise ValueError("Planche plus petite qu'une image d'animation.")
        sheet = sheet.convert("RGBA")
        frames = [sheet.crop((c * frame_w, r * frame_h, (c + 1) * frame_w, (r + 1) * frame_h))
                  for r in range(rows) for c in range(cols)]
        while len(frames) > 1 and frames[-1].getbbox() is None:
            frames.pop()
        doc = cls(frame_w, frame_h, len(frames))
        layer = LayerData("Layer 0")
        layer.images = frames
        doc.layers = [layer]
        doc.sheet_columns = cols
        doc.mark_saved()
        return doc

    def to_spritesheet(self, columns: int | None = None) -> Image.Image:
        """Planche des images composites, de gauche à droite puis de haut en bas.

        Args:
            columns: colonnes ; ``None`` : celles de la planche d'origine
                (:attr:`sheet_columns`), sinon une seule ligne.
        """
        n = self.frame_count
        cols = max(1, min(n, columns or self.sheet_columns or n))
        rows = -(-n // cols)
        sheet = blank_image(self.width * cols, self.height * rows)
        for fi in range(n):
            sheet.paste(self.composite(fi), ((fi % cols) * self.width, (fi // cols) * self.height))
        return sheet

    # ── Sérialisation Orvyx (.osprite) ───────────────────────────────────────

    def to_orvyx_dict(self) -> dict:
        """Sprite au format ``.osprite`` (JSON, calques en PNG base64)."""
        return {
            "orvyx_version": ORVYX_FORMAT_VERSION,
            "type":          "orvyx_sprite",
            "width":         self.width,
            "height":        self.height,
            "frame_rate":    self.frame_rate,
            "layers":        [layer.to_orvyx() for layer in self.layers],
        }

    def save_orvyx(self, path: str | Path | None = None) -> None:
        """Sauvegarde au format natif Orvyx (.osprite)."""
        target = Path(path) if path else self._path
        if target is None:
            raise ValueError("Pas de chemin de sauvegarde spécifié.")
        target.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_json(target, self.to_orvyx_dict())
        self._path  = target
        self.mark_saved()

    @staticmethod
    def load_orvyx(path: str | Path) -> "SpriteDocument":
        """Charge depuis un fichier natif Orvyx (.osprite)."""
        path = Path(path)
        raw  = json.loads(path.read_text(encoding="utf-8"))
        doc  = SpriteDocument(
            width       = raw.get("width",      DEFAULT_W),
            height      = raw.get("height",     DEFAULT_H),
            frame_count = 1,
        )
        doc.frame_rate = raw.get("frame_rate", 8)
        doc.layers     = [LayerData.from_orvyx(layer) for layer in raw.get("layers", [])]
        doc._path      = path
        doc.mark_saved()
        return doc

    # ── Propriétés ────────────────────────────────────────────────────────────

    @property
    def modified(self) -> bool:
        """``True`` si le contenu diffère de la référence (comparaison des pixels)."""
        return self._signature() != self._saved
    @property
    def path(self) -> Path | None:
        """Fichier ``.osprite`` du sprite (``None`` : jamais enregistré)."""
        return self._path
