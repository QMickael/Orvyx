"""
orvyx/editor/backend/project_manager.py

Projet courant de l'éditeur : adaptateur Qt (signaux) autour de
orvyx.core.project, qui contient toute la logique fichiers.

Créé par l'application (``app.project_manager``) : il existe avant toute
fenêtre, pour que le lanceur de projets (ticket 2.4) puisse s'en servir.

Projets récents : chaque projet créé, ouvert ou enregistré passe en tête de
la liste ``project.recent`` des réglages (quand un ``SettingsManager`` est
fourni). Une entrée vaut ``{"path": manifeste .orvyx, "name", "opened": date ISO}``.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QObject, Signal

from orvyx.core import catalog as core_catalog
from orvyx.core import project as core_project

RECENT_KEY = "project.recent"


class ProjectManager(QObject):
    """Projet ouvert dans l'éditeur, et liste des projets récents.

    La logique (fichiers, manifeste ``.orvyx``) est dans ``orvyx.core.project``,
    partagée avec la ligne de commande ; ce gestionnaire y ajoute les signaux
    Qt et les projets récents (réglage ``project.recent``).

    Signals:
        project_opened(str): chemin du dossier du projet ouvert.
        project_closed: le projet a été fermé.
        project_saved: le manifeste a été enregistré.
        recent_changed: la liste des projets récents a changé.

    Args:
        settings (SettingsManager | None): où ranger les projets récents
            (``None`` : pas de liste de projets récents).
        parent: parent Qt.
    """
    project_opened  = Signal(str)   # émet le chemin racine du projet
    project_closed  = Signal()
    project_saved   = Signal()
    recent_changed  = Signal()      # liste des projets récents modifiée

    def __init__(self, settings=None, parent: QObject | None = None):
        super().__init__(parent)
        self._settings = settings
        self._root: Path | None = None
        self._file: Path | None = None   # manifeste .orvyx ouvert
        self._data: dict        = {}
        self._catalog: tuple[tuple, core_catalog.Catalog] | None = None

    # ------------------------------------------------------------------ #
    # Propriétés                                                           #
    # ------------------------------------------------------------------ #
    @property
    def is_open(self) -> bool:
        """Un projet est-il ouvert ?"""
        return self._root is not None

    @property
    def root(self) -> Path | None:
        """Dossier du projet ouvert (``None`` : aucun)."""
        return self._root

    def catalog(self) -> core_catalog.Catalog:
        """Noms du projet ouvert pour les listes de choix des éditeurs (voir
        :mod:`orvyx.core.catalog`) ; relu seulement si un fichier a changé."""
        if self._root is None:
            return core_catalog.Catalog()
        stamp = (str(self._root), core_catalog.fingerprint(self._root))
        if self._catalog is None or self._catalog[0] != stamp:
            self._catalog = (stamp, core_catalog.build(self._root))
        return self._catalog[1]

    @property
    def data(self) -> dict:
        """Contenu du manifeste ``.orvyx`` du projet ouvert (vide : aucun)."""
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
                render_mode: str = "nearest", fps: int = 60,
                gravity: bool = False, languages: list | None = None,
                default_lang: str = "en", view: str = "orthogonal") -> Path:

        """Crée un projet (dossiers, manifeste, scène, ``main.py``) et l'ouvre.

        Args:
            name: nom du projet (et de son dossier).
            location: dossier où le créer.
            width: largeur de la fenêtre du jeu (px).
            height: hauteur de la fenêtre du jeu (px).
            template: modèle (``Empty``, ``Platformer``, ``Top-down``, ``Shmup``, ``Tower-defense``, ``Racing``, ``Strategy``, ``RPG``).
            title: titre du jeu.
            author: auteur.
            icon: icône du jeu (chemin dans le projet).
            fullscreen: le jeu s'ouvre en plein écran.
            render_mode: mise à l'échelle des pixels (``linear`` : lisse, ``nearest`` : pixel art).
            fps: images par seconde visées.
            gravity: la physique applique la gravité.
            languages: langues du jeu (codes).
            default_lang: langue par défaut.
            view: ``"orthogonal"`` ou ``"isometric"`` (voir
                :func:`orvyx.core.project.create_project`).

        Returns:
            Le dossier du projet créé.

        Raises:
            OSError: écriture impossible.
            ValueError: nom invalide ou dossier déjà existant.
        """
        root, data = core_project.create_project(
            name, location, width=width, height=height, template=template,
            title=title, author=author, icon=icon, fullscreen=fullscreen,
            render_mode=render_mode, fps=fps, gravity=gravity,
            languages=languages, default_lang=default_lang, view=view,
        )
        self._data = data
        self._root = root
        self._file = core_project.project_file_path(root, data)
        self._remember()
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
        self._remember()
        self.project_opened.emit(str(self._root))
        return True

    # ------------------------------------------------------------------ #
    # Sauvegarde                                                           #
    # ------------------------------------------------------------------ #
    def save(self) -> bool:
        """Enregistre le manifeste du projet ouvert.

        Returns:
            ``False`` si aucun projet n'est ouvert.
        """
        if not self.is_open:
            return False
        self._write()
        self._remember()          # le nom du projet a pu changer
        self.project_saved.emit()
        return True

    def _write(self):
        core_project.write_project(self._file, self._data)

    # ------------------------------------------------------------------ #
    # Fermeture                                                            #
    # ------------------------------------------------------------------ #
    def close(self):
        """Ferme le projet (sans rien enregistrer) et émet ``project_closed``."""
        self._root = None
        self._file = None
        self._data = {}
        self.project_closed.emit()

    # ------------------------------------------------------------------ #
    # Projets récents                                                      #
    # ------------------------------------------------------------------ #
    def recent_projects(self) -> list[dict]:
        """Projets récents, le plus récent d'abord (copie modifiable).

        Chaque entrée : ``{"path", "name", "opened"}`` ; ``path`` est le
        manifeste ``.orvyx``, qui peut avoir disparu depuis.
        """
        if self._settings is None:
            return []
        return self._settings.get(RECENT_KEY)

    def remove_recent(self, path: str | Path) -> bool:
        """Retire un projet de la liste (le projet lui-même n'est pas touché)."""
        key = _key(path)
        recent = self.recent_projects()
        kept = [e for e in recent if e["path"] != key]
        if len(kept) == len(recent):
            return False
        self._set_recent(kept)
        return True

    def clear_recent(self) -> None:
        """Vide la liste des projets récents."""
        if self.recent_projects():
            self._set_recent([])

    def _remember(self) -> None:
        if self._settings is None or self._file is None:
            return
        key = _key(self._file)
        entry = {
            "path":   key,
            "name":   str(self._data.get("name") or self._file.stem),
            "opened": datetime.now().isoformat(timespec="seconds"),
        }
        others = [e for e in self.recent_projects() if e["path"] != key]
        self._set_recent([entry, *others])

    def _set_recent(self, entries: list[dict]) -> None:
        if self._settings.update({RECENT_KEY: entries}):
            self.recent_changed.emit()


def _key(path: str | Path) -> str:
    """Chemin absolu normalisé, pour reconnaître un même projet."""
    return str(Path(path).expanduser().resolve())
