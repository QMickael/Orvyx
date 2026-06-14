"""
orvyx/editor/core/project_manager.py

Service singleton qui gère le projet courant :
  - création du dossier + fichier .orvyx
  - chargement / sauvegarde
  - signal projet_changed pour notifier les widgets
"""

from __future__ import annotations

import json
from pathlib import Path

from PyQt6.QtCore import QObject, pyqtSignal


class ProjectManager(QObject):
    project_opened  = pyqtSignal(str)   # émet le chemin racine du projet
    project_closed  = pyqtSignal()
    project_saved   = pyqtSignal()

    def __init__(self, app=None):
        super().__init__()
        self._app = app
        self._root: Path | None = None
        self._data: dict        = {}

    # ------------------------------------------------------------------ #
    # Propriétés                                                           #
    # ------------------------------------------------------------------ #
    @property
    def is_open(self) -> bool:
        return self._root is not None

    @property
    def root(self) -> Path | None:
        return self._root

    @property
    def data(self) -> dict:
        return self._data

    @property
    def orvyx_file(self) -> Path | None:
        if self._root is None:
            return None
        return self._root / f"{self._data.get('name', 'project')}.orvyx"

    # ------------------------------------------------------------------ #
    # Création                                                             #
    # ------------------------------------------------------------------ #
    def create(self, name: str, location: str, width: int, height: int,
                template: str, title: str = "", author: str = "",
                icon: str = "", fullscreen: bool = False,
                render_mode: str = "linear", fps: int = 60,
                gravity: bool = False, languages: list | None = None,
                default_lang: str = "en") -> Path:

        root = Path(location) / name
        root.mkdir(parents=True, exist_ok=True)

        for folder in ("scenes", "assets/sprites", "assets/tilemaps",
                       "assets/sounds", "scripts"):
            (root / folder).mkdir(parents=True, exist_ok=True)

        scene_file = "scenes/main.json"
        scene_data = self._make_scene(template, width, height)
        with (root / scene_file).open("w", encoding="utf-8") as f:
            json.dump(scene_data, f, indent=2, ensure_ascii=False)

        self._write_main_py(root)

        self._data = {
            "name":     name,
            "title":    title or name,
            "author":   author,
            "version":  "0.1",
            "template": template,
            "icon":     icon,
            "engine": {
                "width":       width,
                "height":      height,
                "fps":         fps,
                "fullscreen":  fullscreen,
                "render_mode": render_mode,
                "gravity":     gravity,
            },
            "i18n": {
                "default":   default_lang,
                "languages": languages or ["en"],
            },
            "scenes": [scene_file],
            "assets": {
                "sprites":  [],
                "tilemaps": [],
                "sounds":   [],
            },
        }
        self._root = root
        self._write()
        self.project_opened.emit(str(root))
        return root

    # ------------------------------------------------------------------ #
    # Templates de scène                                                   #
    # ------------------------------------------------------------------ #
    @staticmethod
    def _make_scene(template: str, width: int, height: int) -> dict:
        """Retourne un dict JSON de scène minimal selon le template."""

        base = {
            "name":     "main",
            "template": template,
            "layers":   [],
            "entities": [],
        }

        if template == "Empty":
            pass

        elif template == "Platformer":
            base["layers"] = [
                {"name": "background", "type": "tile",   "visible": True},
                {"name": "world",      "type": "tile",   "visible": True},
                {"name": "entities",   "type": "entity", "visible": True},
            ]
            base["entities"] = [
                {
                    "name":     "Player",
                    "type":     "player",
                    "x":        width // 2,
                    "y":        height // 2,
                    "layer":    "entities",
                }
            ]

        elif template == "Top-down":
            base["layers"] = [
                {"name": "floor",    "type": "tile",   "visible": True},
                {"name": "objects",  "type": "tile",   "visible": True},
                {"name": "entities", "type": "entity", "visible": True},
            ]
            base["entities"] = [
                {
                    "name":  "Player",
                    "type":  "player",
                    "x":     width // 2,
                    "y":     height // 2,
                    "layer": "entities",
                }
            ]

        elif template == "RPG":
            base["layers"] = [
                {"name": "floor",    "type": "tile",   "visible": True},
                {"name": "decor",    "type": "tile",   "visible": True},
                {"name": "entities", "type": "entity", "visible": True},
                {"name": "npcs",     "type": "entity", "visible": True},
            ]
            base["entities"] = [
                {
                    "name":  "Player",
                    "type":  "player",
                    "x":     width // 2,
                    "y":     height // 2,
                    "layer": "entities",
                },
                {
                    "name":  "NPC_01",
                    "type":  "npc",
                    "x":     width // 2 + 100,
                    "y":     height // 2,
                    "layer": "npcs",
                },
            ]

        return base

    @staticmethod
    def _write_main_py(root: Path) -> None:
        template_path = (
            Path(__file__).resolve().parents[2]
            / "cli" / "templates" / "main.py.tpl"
        )
        content = template_path.read_text(encoding="utf-8")
        (root / "main.py").write_text(content, encoding="utf-8")
    # ------------------------------------------------------------------ #
    # Chargement                                                           #
    # ------------------------------------------------------------------ #
    def open(self, path: str) -> bool:
        """
        Ouvre un projet depuis un fichier .orvyx ou un dossier qui en contient un.
        Retourne True si succès.
        """
        p = Path(path)

        # Si on passe un dossier, cherche le premier .orvyx dedans
        if p.is_dir():
            candidates = list(p.glob("*.orvyx"))
            if not candidates:
                return False
            p = candidates[0]

        if not p.exists():
            return False

        try:
            with p.open("r", encoding="utf-8") as f:
                self._data = json.load(f)
        except (json.JSONDecodeError, OSError):
            return False

        self._root = p.parent
        self.project_opened.emit(str(self._root))
        return True

    # ------------------------------------------------------------------ #
    # Sauvegarde                                                           #
    # ------------------------------------------------------------------ #
    def save(self) -> bool:
        if not self.is_open:
            return False
        self._write()
        self.project_saved.emit()
        return True

    def _write(self):
        orvyx_file = self.orvyx_file
        with orvyx_file.open("w", encoding="utf-8") as f:
            json.dump(self._data, f, indent=2, ensure_ascii=False)

    # ------------------------------------------------------------------ #
    # Fermeture                                                            #
    # ------------------------------------------------------------------ #
    def close(self):
        self._root = None
        self._data = {}
        self.project_closed.emit()