"""Chemins du jeu, en développement comme dans un exécutable PyInstaller."""

import re
import sys
from pathlib import Path

from platformdirs import user_data_dir

#: Dossier qui remplace celui du système pour les données des joueurs
#: (tests) ; ``None`` : celui du système.
USER_DATA_ROOT: Path | None = None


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


def game_user_dir(game: str) -> Path:
    r"""Dossier des données du joueur pour le jeu ``game`` (réglages, parties).

    Hors du projet, dans le dossier utilisateur du système (via platformdirs) :

    - Linux : ``~/.local/share/<jeu>/`` (ou ``$XDG_DATA_HOME/<jeu>``) ;
    - macOS : ``~/Library/Application Support/<jeu>/`` ;
    - Windows : ``%LOCALAPPDATA%\<jeu>\``.

    Les caractères interdits dans un nom de fichier sont remplacés par ``_``.
    Le dossier n'est pas créé ici.
    """
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", game).strip(" .") or "Orvyx Game"
    if USER_DATA_ROOT is not None:
        return Path(USER_DATA_ROOT) / name
    return Path(user_data_dir(name, appauthor=False))
