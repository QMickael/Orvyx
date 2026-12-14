"""
file_icons.py — Icône d'un fichier selon son type (explorateurs de ScenEd et CodEd).

    icon_name_for(Path("main.scene"), is_dir=False)   # → "file.scene"
    theme.get_icon(icon_name_for(path, is_dir))
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtGui import QImageReader

PROJECT_SUFFIX = ".orvyx"
SCENE_SUFFIXES = {".scene"}
SPRITE_SUFFIX = ".osprite"
PREFAB_SUFFIX = ".entity"
CODE_SUFFIXES = {".py", ".pyi", ".json", ".toml", ".txt", ".md", ".cfg", ".ini", ".yaml", ".yml",
                 ".js", ".ts", ".html", ".css", ".sh", ".c", ".cpp", ".h", ".rs", ".lua", ".xml"}
MAP_SUFFIXES = {".tmj", ".tmx", ".tsj", ".tsx"}
AUDIO_SUFFIXES = {".wav", ".ogg", ".mp3", ".flac"}

_image_suffixes: set[str] | None = None


def image_suffixes() -> set[str]:
    """Extensions d'images lisibles par Qt (``.png``, ``.jpg``…)."""
    global _image_suffixes
    if _image_suffixes is None:
        _image_suffixes = {"." + bytes(f).decode() for f in QImageReader.supportedImageFormats()}
    return _image_suffixes


def is_sprite_asset(path: str | Path) -> bool:
    """Fichier utilisable comme image de sprite : image ou ``.osprite``."""
    suffix = Path(path).suffix.lower()
    return suffix == SPRITE_SUFFIX or suffix in image_suffixes()


def is_scene_asset(path: str | Path) -> bool:
    """Fichier qui se dépose dans la vue de ScenEd : image, ``.osprite`` ou
    modèle d'entité (``.entity``)."""
    return Path(path).suffix.lower() == PREFAB_SUFFIX or is_sprite_asset(path)


def icon_name_for(path: Path, is_dir: bool) -> str:
    """Nom d'icône (voir ``icons.ICONS``) selon le type de fichier."""
    if is_dir:
        return "file.folder"
    suffix = path.suffix.lower()
    if suffix in SCENE_SUFFIXES:
        return "file.scene"
    if suffix == PROJECT_SUFFIX:
        return "file.project"
    if suffix == PREFAB_SUFFIX:
        return "file.prefab"
    if is_sprite_asset(path):
        return "file.image"
    if suffix in MAP_SUFFIXES:
        return "file.map"
    if suffix in AUDIO_SUFFIXES:
        return "file.audio"
    if suffix in CODE_SUFFIXES:
        return "file.code"
    return "file.generic"
