import json
from pathlib import Path

from orvyx.runtime.paths import get_base_path, is_frozen


class Project:
    def __init__(self, root: Path, data: dict):
        self.root = root
        self.data = data

    @classmethod
    def load(cls, path: str) -> "Project":
        base = get_base_path()

        if is_frozen():
            # En mode bundlé, on ignore `path` (souvent ".") et on lit
            # directement depuis le dossier de décompression.
            candidates = list(base.glob("*.orvyx"))
            if not candidates:
                raise FileNotFoundError(f"Aucun .orvyx trouvé dans {base}")
            p = candidates[0]
        else:
            p = Path(path)
            if p.is_dir():
                candidates = list(p.glob("*.orvyx"))
                if not candidates:
                    raise FileNotFoundError(f"Aucun .orvyx trouvé dans {p}")
                p = candidates[0]

        if not p.exists():
            raise FileNotFoundError(f".orvyx introuvable : {p}")

        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)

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