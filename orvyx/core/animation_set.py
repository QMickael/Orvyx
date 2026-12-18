"""
animation_set.py — Les animations d'une planche (fichier ``.oanim``), lues
par l'AnimationManager et écrites par le panneau d'animations de SpritEd.

Une **planche** (une image PNG) est découpée en cases de même taille, avec
une marge autour et un espacement entre les cases. Une **animation**
(``walk``, ``idle``, ``attack``…) a un nom, boucle ou non, et pour chaque
**direction** (``down``, ``left``, ``right``, ``up``) une suite d'images :
une case et sa durée. Une animation sans direction (clé ``""``) sert pour
toutes.

Fichier ``.oanim`` (JSON) ::

    {
      "format": "orvyx.animations", "version": 1,
      "sheet": "loup_marche.png",            # relatif au fichier .oanim
      "cell": [16, 16], "margin": [0, 0], "spacing": [0, 0],
      "animations": [
        {"name": "walk", "loop": true,
         "directions": {"down": [{"cell": [0, 0], "duration": 0.15}, ...], ...}}
      ]
    }

L'ancien réglage du composant Animation (une grille de ``columns`` ×
``rows``, une ligne par direction, des listes de colonnes et une cadence)
se convertit en :class:`AnimationSet` (:meth:`AnimationSet.from_grid`).
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core.fileio import atomic_write_json

#: Extension des fichiers d'animations.
EXTENSION = ".oanim"
FORMAT = "orvyx.animations"
VERSION = 1
#: Directions, dans l'ordre des lignes d'une planche classique.
DIRECTIONS = ("down", "left", "right", "up")
#: Clé des images communes à toutes les directions.
ANY = ""
#: Durée d'une image par défaut (secondes).
DEFAULT_DURATION = 0.125



#: Clips lus dans le composant Animation (nom du clip = nom de la propriété).
CLIP_NAMES = ("idle", "walk", "attack", "attack2", "attack3", "jump", "fall", "guard", "hurt", "death")
#: Clips joués une seule fois (la dernière image reste) dans une planche en grille.
ONCE_CLIPS = frozenset({"death"})
#: Directions des lignes de la planche, par défaut.
DEFAULT_DIRECTIONS = ("down", "left", "right", "up")


def parse_frames(text: str) -> list[int]:
    """``"1, 2"`` → ``[1, 2]`` ; les valeurs invalides sont ignorées."""
    frames = []
    for part in str(text).replace(";", ",").split(","):
        part = part.strip()
        if part.lstrip("-").isdigit():
            frames.append(int(part))
    return frames

@dataclass
class Frame:
    """Une image d'une animation : la case ``(colonne, ligne)`` et sa durée."""

    cell: tuple[int, int]
    duration: float = DEFAULT_DURATION

    def to_dict(self) -> dict:
        """Forme du fichier."""
        return {"cell": [int(self.cell[0]), int(self.cell[1])], "duration": round(float(self.duration), 4)}

    @classmethod
    def from_dict(cls, data) -> Frame | None:
        """Depuis le fichier (``None`` si illisible)."""
        try:
            col, row = data["cell"]
            duration = float(data.get("duration", DEFAULT_DURATION))
        except (KeyError, TypeError, ValueError):
            return None
        return cls((max(0, int(col)), max(0, int(row))), max(0.01, duration))


@dataclass
class Animation:
    """Une animation nommée : ses images par direction."""

    name: str
    loop: bool = True
    directions: dict[str, list[Frame]] = field(default_factory=dict)

    def frames(self, direction: str = ANY) -> list[Frame]:
        """Images pour ``direction`` : les siennes, sinon les communes, sinon
        celles de la première direction qui en a."""
        for key in (direction, ANY):
            if self.directions.get(key):
                return self.directions[key]
        return next((f for f in self.directions.values() if f), [])

    def duration(self, direction: str = ANY) -> float:
        """Durée totale (secondes)."""
        return sum(f.duration for f in self.frames(direction))

    def frame_at(self, time: float, direction: str = ANY) -> Frame | None:
        """Image affichée au temps ``time`` ; sans boucle, la dernière reste."""
        frames = self.frames(direction)
        if not frames:
            return None
        total = sum(f.duration for f in frames)
        if total <= 0:
            return frames[0]
        if self.loop:
            time %= total
        elif time >= total:
            return frames[-1]
        for frame in frames:
            if time < frame.duration:
                return frame
            time -= frame.duration
        return frames[-1]

    def to_dict(self) -> dict:
        """Forme du fichier."""
        return {"name": self.name, "loop": self.loop,
                "directions": {d: [f.to_dict() for f in frames]
                               for d, frames in self.directions.items()}}

    @classmethod
    def from_dict(cls, data) -> Animation | None:
        """Depuis le fichier (``None`` si illisible)."""
        if not isinstance(data, dict) or not str(data.get("name", "")).strip():
            return None
        directions = {}
        for key, frames in (data.get("directions") or {}).items():
            if isinstance(frames, list):
                directions[str(key).strip().lower()] = [
                    f for f in (Frame.from_dict(x) for x in frames) if f is not None]
        return cls(str(data["name"]).strip(), bool(data.get("loop", True)), directions)


@dataclass
class AnimationSet:
    """Les animations d'une planche.

    Attributes:
        sheet: chemin de la planche, relatif au fichier ``.oanim`` (ou absolu).
        cell: taille d'une case ``(largeur, hauteur)``, en pixels.
        margin: marge autour de la grille ``(x, y)``.
        spacing: espace entre deux cases ``(x, y)``.
        animations: les animations, dans l'ordre.
    """

    sheet: str = ""
    cell: tuple[int, int] = (16, 16)
    margin: tuple[int, int] = (0, 0)
    spacing: tuple[int, int] = (0, 0)
    animations: list[Animation] = field(default_factory=list)

    # --- découpe -----------------------------------------------------------

    def grid(self, sheet_size: tuple[int, int]) -> tuple[int, int]:
        """``(colonnes, lignes)`` de cases entières dans une planche de cette taille."""
        counts = []
        for total, cell, margin, gap in zip(sheet_size, self.cell, self.margin, self.spacing):
            usable = total - 2 * margin + gap
            counts.append(max(0, usable // max(1, cell + gap)))
        return counts[0], counts[1]

    def cell_rect(self, col: int, row: int) -> tuple[int, int, int, int]:
        """Rectangle ``(x, y, largeur, hauteur)`` de la case dans la planche."""
        w, h = self.cell
        return (self.margin[0] + col * (w + self.spacing[0]),
                self.margin[1] + row * (h + self.spacing[1]), w, h)

    # --- animations ----------------------------------------------------------

    def names(self) -> list[str]:
        """Noms des animations."""
        return [a.name for a in self.animations]

    def get(self, name: str) -> Animation | None:
        """L'animation ``name`` (``None`` : absente)."""
        return next((a for a in self.animations if a.name == name), None)

    def resolve_sheet(self, base: str | Path | None) -> Path:
        """Chemin de la planche, relatif au dossier ``base`` (celui du ``.oanim``)."""
        path = Path(self.sheet)
        return path if path.is_absolute() or base is None else Path(base) / path

    # --- fichier -------------------------------------------------------------

    def to_dict(self) -> dict:
        """Forme du fichier ``.oanim``."""
        return {"format": FORMAT, "version": VERSION, "sheet": self.sheet,
                "cell": list(self.cell), "margin": list(self.margin), "spacing": list(self.spacing),
                "animations": [a.to_dict() for a in self.animations]}

    @classmethod
    def from_dict(cls, data: dict) -> AnimationSet:
        """Depuis le fichier ; ``ValueError`` si ce n'en est pas un."""
        if not isinstance(data, dict) or data.get("format") != FORMAT:
            raise ValueError("pas un fichier d'animations Orvyx")

        def pair(key, default, low):
            try:
                a, b = data.get(key, default)
                return max(low, int(a)), max(low, int(b))
            except (TypeError, ValueError):
                return default
        animations = [a for a in (Animation.from_dict(x) for x in data.get("animations") or [])
                      if a is not None]
        return cls(str(data.get("sheet", "") or ""), pair("cell", (16, 16), 1),
                   pair("margin", (0, 0), 0), pair("spacing", (0, 0), 0), animations)

    @classmethod
    def load(cls, path: str | Path) -> AnimationSet:
        """Lit un fichier ``.oanim`` (``OSError``, ``ValueError`` si illisible)."""
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def save(self, path: str | Path) -> None:
        """Écrit le fichier ``.oanim`` (atomiquement)."""
        atomic_write_json(Path(path), self.to_dict())

    def copy(self) -> AnimationSet:
        """Copie indépendante (annuler / refaire)."""
        return AnimationSet.from_dict(self.to_dict())

    def first_frame_rect(self, direction: str = ANY) -> tuple[int, int, int, int]:
        """Rectangle de l'image montrée au repos (``idle``, sinon la première
        animation ; première image dans ``direction``) : ce que le jeu affiche
        avant de bouger, et ce que ScenEd dessine."""
        animation = self.get("idle") or (self.animations[0] if self.animations else None)
        frame = animation.frame_at(0.0, direction) if animation else None
        return self.cell_rect(*(frame.cell if frame else (0, 0)))

    # --- ancien réglage ---------------------------------------------------------

    @classmethod
    def from_component(cls, props: dict, sheet: str,
                       sheet_size: tuple[int, int]) -> tuple[AnimationSet, str]:
        """``(animations, première direction)`` d'un composant Animation réglé
        en grille (sa planche est une image, pas un ``.oanim``)."""
        directions = [d.strip().lower() for d in str(props.get("directions", "")).split(",") if d.strip()]
        directions = directions or list(DEFAULT_DIRECTIONS)
        try:
            columns, rows = int(props.get("columns", 1)), int(props.get("rows", 1))
            fps = float(props.get("fps", 8.0))
        except (TypeError, ValueError):
            columns, rows, fps = 1, 1, 8.0
        clips = {name: parse_frames(props.get(name, "")) for name in CLIP_NAMES}
        if not any(clips.values()):
            clips["idle"] = [0]
        return cls.from_grid(sheet, sheet_size, columns, rows, directions, clips, fps), directions[0]

    @classmethod
    def from_grid(cls, sheet: str, sheet_size: tuple[int, int], columns: int, rows: int,
                  directions: list[str], clips: dict[str, list[int]], fps: float) -> AnimationSet:
        """Réglage du composant Animation (grille, une ligne par direction,
        colonnes de chaque clip, cadence) en animations."""
        columns, rows = max(1, columns), max(1, rows)
        cell = (max(1, sheet_size[0] // columns), max(1, sheet_size[1] // rows))
        duration = 1.0 / max(0.1, fps)
        animations = []
        for name, cols in clips.items():
            if not cols:
                continue
            per_direction = {d: [Frame((c, row), duration) for c in cols]
                             for row, d in enumerate(directions[:rows])}
            animations.append(Animation(name, name not in ONCE_CLIPS, per_direction))
        return cls(sheet, cell, (0, 0), (0, 0), animations)
