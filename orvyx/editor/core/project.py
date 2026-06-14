@dataclass
class ProjectManifest:
    name: str
    version: str
    tilemaps: list[str]   # chemins relatifs
    sprites: list[str]
    entry_scene: str | None