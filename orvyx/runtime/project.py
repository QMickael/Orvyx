from pathlib import Path

from orvyx.core.project import find_project_file, read_project
from orvyx.runtime.paths import get_base_path, is_frozen


class Project:
    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data

    @classmethod
    def load(cls, path: str) -> "Project":
        # En mode bundlé (PyInstaller), on ignore `path` (souvent ".") et on
        # lit directement depuis le dossier de décompression.
        source = get_base_path() if is_frozen() else Path(path)
        p = find_project_file(source)
        if p is None:
            raise FileNotFoundError(f"Aucun projet .orvyx trouvé dans {source}")

        data = read_project(p)

        return cls(root=p.parent, data=data)

    # --- accès rapides aux settings ---
    @property
    def engine(self) -> dict:
        return self.data["engine"]

    @property
    def width(self) -> int:
        return self.engine["width"]

    @property
    def height(self) -> int:
        return self.engine["height"]

    @property
    def fps(self) -> int:
        return self.engine["fps"]

    @property
    def fullscreen(self) -> bool:
        return self.engine["fullscreen"]

    @property
    def title(self) -> str:
        return self.data.get("title", self.data.get("name", "Orvyx Game"))

    @property
    def gravity_enabled(self) -> bool:
        return self.engine.get("gravity", False)

    def scene_path(self, index: int = 0) -> Path:
        return self.root / self.data["scenes"][index]

    def asset_path(self, relative: str) -> Path:
        """Résout un chemin d'asset (ex: 'assets/sprites/player.png')
        qu'on soit en dev ou en mode bundlé."""
        return self.root / relative