"""Couleurs favorites de SpritEd, gardées d'une session à l'autre (fichier de configuration)."""

import json

from orvyx.core.fileio import atomic_write_json
from orvyx.editor.backend.paths import FAVORITE_COLORS_FILE

CONFIG_PATH = FAVORITE_COLORS_FILE
MAX_COLORS = 10


def load_favorites() -> list[str]:
    """Couleurs favorites enregistrées (``"#RRGGBB"`` ; fichier absent ou abîmé : liste vide)."""
    try:
        data = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
        return data.get("favorite_colors", [])
    except (FileNotFoundError, json.JSONDecodeError):
        return []


def save_favorites(colors: list[str]) -> None:
    """Enregistre les couleurs favorites (écriture atomique)."""
    CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
    atomic_write_json(CONFIG_PATH, {"favorite_colors": colors}, ensure_ascii=True)
