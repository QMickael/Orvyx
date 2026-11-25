"""
orvyx/core/project.py
═════════════════════
Projet Orvyx (fichier manifeste ``<nom>.orvyx`` + arborescence), en pur Python.

Partagé par le CLI (``orvyx init``), le runtime (``Project.load``) et
l'éditeur (``ProjectManager``, qui ajoute seulement les signaux Qt).
"""
from __future__ import annotations

import json
from pathlib import Path

PROJECT_EXTENSION = ".orvyx"

# Templates de projet, dans l'ordre d'affichage
TEMPLATES = ("Empty", "Platformer", "Top-down", "RPG")

PROJECT_FOLDERS = (
    "scenes",
    "assets/sprites",
    "assets/tilemaps",
    "assets/sounds",
    "scripts",
)

MAIN_SCENE = "scenes/main.json"

_MAIN_PY_TEMPLATE = Path(__file__).resolve().parent.parent / "cli" / "templates" / "main.py.tpl"


# ── Recherche / lecture / écriture ────────────────────────────────────────────

def find_project_file(path: str | Path) -> Path | None:
    """Renvoie le fichier ``.orvyx`` désigné par ``path``.

    ``path`` peut être le fichier lui-même, ou un dossier qui en contient un
    (le premier par ordre alphabétique s'il y en a plusieurs).
    Renvoie ``None`` si rien n'est trouvé.
    """
    p = Path(path)
    if p.is_dir():
        candidates = sorted(p.glob(f"*{PROJECT_EXTENSION}"))
        return candidates[0] if candidates else None
    return p if p.is_file() else None


def project_file_path(root: Path, data: dict) -> Path:
    """Chemin du manifeste pour un projet de racine ``root``."""
    return Path(root) / f"{data.get('name', 'project')}{PROJECT_EXTENSION}"


def read_project(path: Path) -> dict:
    """Lit un manifeste ``.orvyx`` (JSON). Lève ``OSError`` / ``json.JSONDecodeError``."""
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def write_project(path: Path, data: dict) -> None:
    """Écrit un manifeste ``.orvyx`` (JSON indenté, UTF-8)."""
    with Path(path).open("w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)


# ── Création ──────────────────────────────────────────────────────────────────

def create_project(name: str, location: str | Path, *,
                   width: int = 1280, height: int = 720,
                   template: str = "Empty", title: str = "", author: str = "",
                   icon: str = "", fullscreen: bool = False,
                   render_mode: str = "linear", fps: int = 60,
                   gravity: bool = False, languages: list[str] | None = None,
                   default_lang: str = "en") -> tuple[Path, dict]:
    """Crée l'arborescence d'un nouveau projet dans ``location/name``.

    Écrit le manifeste ``<name>.orvyx``, la scène principale et ``main.py``.

    Returns:
        ``(racine du projet, données du manifeste)``

    Raises:
        ValueError: si ``template`` n'est pas dans :data:`TEMPLATES`.
    """
    if template not in TEMPLATES:
        raise ValueError(f"Template inconnu : {template!r} (attendu : {', '.join(TEMPLATES)})")

    root = Path(location) / name
    root.mkdir(parents=True, exist_ok=True)
    for folder in PROJECT_FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)

    with (root / MAIN_SCENE).open("w", encoding="utf-8") as f:
        json.dump(make_scene(template, width, height), f, indent=2, ensure_ascii=False)

    (root / "main.py").write_text(_MAIN_PY_TEMPLATE.read_text(encoding="utf-8"), encoding="utf-8")

    data = {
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
        "scenes": [MAIN_SCENE],
        "assets": {
            "sprites":  [],
            "tilemaps": [],
            "sounds":   [],
        },
    }
    write_project(project_file_path(root, data), data)
    return root, data


# ── Templates de scène ────────────────────────────────────────────────────────

def _entity(name: str, type_: str, x: int, y: int, layer: str) -> dict:
    return {"name": name, "type": type_, "x": x, "y": y, "layer": layer}


def make_scene(template: str, width: int, height: int) -> dict:
    """Scène JSON minimale correspondant au template de projet."""
    cx, cy = width // 2, height // 2
    scene: dict = {"name": "main", "template": template, "layers": [], "entities": []}

    if template == "Platformer":
        scene["layers"] = [
            {"name": "background", "type": "tile",   "visible": True},
            {"name": "world",      "type": "tile",   "visible": True},
            {"name": "entities",   "type": "entity", "visible": True},
        ]
        scene["entities"] = [_entity("Player", "player", cx, cy, "entities")]

    elif template == "Top-down":
        scene["layers"] = [
            {"name": "floor",    "type": "tile",   "visible": True},
            {"name": "objects",  "type": "tile",   "visible": True},
            {"name": "entities", "type": "entity", "visible": True},
        ]
        scene["entities"] = [_entity("Player", "player", cx, cy, "entities")]

    elif template == "RPG":
        scene["layers"] = [
            {"name": "floor",    "type": "tile",   "visible": True},
            {"name": "decor",    "type": "tile",   "visible": True},
            {"name": "entities", "type": "entity", "visible": True},
            {"name": "npcs",     "type": "entity", "visible": True},
        ]
        scene["entities"] = [
            _entity("Player", "player", cx, cy, "entities"),
            _entity("NPC_01", "npc", cx + 100, cy, "npcs"),
        ]

    return scene
