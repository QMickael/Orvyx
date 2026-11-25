"""
orvyx/editor/backend/project_manager.py

Projet courant de l'éditeur : adaptateur Qt (signaux) autour de
orvyx.core.project, qui contient toute la logique fichiers.
"""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from orvyx.core import project as core_project


class ProjectManager(QObject):
    project_opened  = Signal(str)   # émet le chemin racine du projet
    project_closed  = Signal()
    project_saved   = Signal()

    def __init__(self, app=None):
        super().__init__()
        self._app = app
        self._root: Path | None = None
        self._file: Path | None = None   # manifeste .orvyx ouvert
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
        """Fichier .orvyx effectivement ouvert (et non déduit du nom du projet)."""
        return self._file

    # ------------------------------------------------------------------ #
    # Création                                                             #
    # ------------------------------------------------------------------ #
    def create(self, name: str, location: str, width: int, height: int,
                template: str, title: str = "", author: str = "",
                icon: str = "", fullscreen: bool = False,
                render_mode: str = "linear", fps: int = 60,
                gravity: bool = False, languages: list | None = None,
                default_lang: str = "en") -> Path:

        root, data = core_project.create_project(
            name, location, width=width, height=height, template=template,
            title=title, author=author, icon=icon, fullscreen=fullscreen,
            render_mode=render_mode, fps=fps, gravity=gravity,
            languages=languages, default_lang=default_lang,
        )
        self._data = data
        self._root = root
        self._file = core_project.project_file_path(root, data)
        self.project_opened.emit(str(root))
        return root

    # ------------------------------------------------------------------ #
    # Chargement                                                           #
    # ------------------------------------------------------------------ #
    def open(self, path: str) -> bool:
        """
        Ouvre un projet depuis un fichier .orvyx ou un dossier qui en contient un.
        Retourne True si succès.
        """
        p = core_project.find_project_file(path)
        if p is None:
            return False

        try:
            self._data = core_project.read_project(p)
        except (json.JSONDecodeError, OSError):
            return False

        self._root = p.parent
        self._file = p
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
        core_project.write_project(self._file, self._data)

    # ------------------------------------------------------------------ #
    # Fermeture                                                            #
    # ------------------------------------------------------------------ #
    def close(self):
        self._root = None
        self._file = None
        self._data = {}
        self.project_closed.emit()