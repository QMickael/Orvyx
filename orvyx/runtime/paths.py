"""Chemins du jeu, en développement comme dans un exécutable PyInstaller."""

import sys
from pathlib import Path


def is_frozen() -> bool:
    """True si on tourne dans un exécutable PyInstaller."""
    return getattr(sys, "frozen", False)


def get_base_path() -> Path:
    """
    Racine des assets bundlés.
    - En mode bundlé : dossier temporaire de décompression PyInstaller.
    - En mode dev : dossier courant (cwd du jeu, contenant le .orvyx).
    """
    if is_frozen():
        return Path(sys._MEIPASS)
    return Path(".")