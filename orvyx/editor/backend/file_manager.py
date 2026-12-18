"""
orvyx/editor/backend/file_manager.py
════════════════════════════════════
Dialogues de fichiers communs à tous les éditeurs (``app.file_manager``).

    path = app.file_manager.open_file(self, translate("TileMapEd", "Open a map"),
                                      "Tiled maps (*.tmj *.json)", kind="tilemap")
    if path: ...

Par rapport à ``QFileDialog.getOpenFileName(self, titre, "", filtre)`` :

* le dialogue s'ouvre dans le **dernier dossier utilisé pour ce type de
  fichier** (``kind`` : "scene", "tilemap", "sprite"…), retenu dans les
  réglages (``files.last_dirs``) et donc d'une session à l'autre ;
* à défaut, dans le projet ouvert, puis dans le dossier des projets
  (``project.dir``), puis dans le dossier personnel ;
* un dossier retenu qui n'est pas dans le projet ouvert est ignoré : on ne
  part pas dans un autre projet par surprise.

Les écritures sur disque passent par :mod:`orvyx.core.fileio` (atomiques).
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import QFileDialog, QWidget

LAST_DIRS_KEY = "files.last_dirs"
#: Dialogues qui choisissent où est (ou sera) un projet.
PROJECT_KINDS = frozenset({"project", "projects"})


class FileManager:
    """Args:
        settings: ``SettingsManager`` (dossiers retenus, ``project.dir``).
        project_manager: ``ProjectManager`` (projet ouvert), facultatif.
    """

    def __init__(self, settings, project_manager=None):
        self._settings = settings
        self._pm = project_manager

    # ── Dossiers ──────────────────────────────────────────────────────────

    def start_dir(self, kind: str = "default") -> str:
        """Dossier où ouvrir un dialogue pour ce type de fichier. Pour un
        projet (``project``, ``projects`` : en créer, en copier, en ouvrir un),
        jamais dans un projet : on en rangerait un dans un autre."""
        if kind in PROJECT_KINDS:
            return self._projects_dir(kind)
        project = self._project_root()
        last = self._settings.get(LAST_DIRS_KEY).get(kind)
        if last and Path(last).is_dir() and (project is None or _is_within(Path(last), project)):
            return last
        if project is not None:
            return str(project)
        projects_dir = self._settings.get("project.dir")
        if projects_dir and Path(projects_dir).expanduser().is_dir():
            return str(Path(projects_dir).expanduser())
        return str(Path.home())

    def remember(self, kind: str, path: str | Path) -> None:
        """Retient le dossier de ``path`` (fichier ou dossier) pour ``kind``."""
        p = Path(path)
        folder = str(p if p.is_dir() else p.parent)
        dirs = self._settings.get(LAST_DIRS_KEY)
        if dirs.get(kind) != folder:
            dirs[kind] = folder
            self._settings.set(LAST_DIRS_KEY, dirs)

    # ── Dialogues ─────────────────────────────────────────────────────────
    # Renvoient le chemin choisi, ou "" si l'utilisateur annule.

    def open_file(self, parent: QWidget | None, caption: str, filter: str = "", *,
                  kind: str = "default", start: str = "") -> str:
        """Choisir un fichier existant. ``start`` : fichier ou dossier de départ
        imposé (ex. la valeur actuelle d'un champ), sinon :meth:`start_dir`."""
        path, _ = QFileDialog.getOpenFileName(parent, caption, start or self.start_dir(kind), filter)
        return self._chosen(kind, path)

    def save_file(self, parent: QWidget | None, caption: str, filter: str = "", *,
                  kind: str = "default", name: str = "") -> str:
        """Choisir où enregistrer. ``name`` : nom proposé (``"carte.tmj"``) ou
        chemin complet (fichier déjà enregistré)."""
        start = self.start_dir(kind)
        if name:
            start = name if Path(name).is_absolute() else str(Path(start) / name)
        path, _ = QFileDialog.getSaveFileName(parent, caption, start, filter)
        return self._chosen(kind, path)

    def choose_dir(self, parent: QWidget | None, caption: str, *,
                   kind: str = "default", start: str = "") -> str:
        """Choisir un dossier."""
        path = QFileDialog.getExistingDirectory(parent, caption, start or self.start_dir(kind))
        return self._chosen(kind, path)

    # ── Interne ───────────────────────────────────────────────────────────

    def _projects_dir(self, kind: str) -> str:
        from orvyx.core.project import outside_projects

        project = self._project_root()
        candidates = (self._settings.get(LAST_DIRS_KEY).get(kind),
                      self._settings.get("project.dir"),
                      str(project.parent) if project is not None else "")
        for folder in candidates:
            if folder and Path(folder).expanduser().is_dir():
                return str(outside_projects(Path(folder).expanduser()))
        return str(Path.home())

    def _chosen(self, kind: str, path: str) -> str:
        if path:
            self.remember(kind, path)
        return path

    def _project_root(self) -> Path | None:
        if self._pm is not None and self._pm.is_open:
            return Path(self._pm.root)
        return None


def _is_within(path: Path, root: Path) -> bool:
    try:
        path.resolve().relative_to(root.resolve())
        return True
    except ValueError:
        return False
