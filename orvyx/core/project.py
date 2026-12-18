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

from orvyx.core.fileio import atomic_write_json
from orvyx.core.scene import SceneDocument

PROJECT_EXTENSION = ".orvyx"

# Templates de projet, dans l'ordre d'affichage
TEMPLATES = ("Empty", "Platformer", "Top-down", "Shmup", "Tower-defense", "Racing", "Strategy",
             "RPG")

PROJECT_FOLDERS = (
    "scenes",
    "assets/sprites",
    "assets/tilemaps",
    "assets/sounds",
    "scripts",
)

#: Dossiers de données du jeu : embarqués par ``orvyx build``, lus pour
#: l'empreinte du projet (:func:`orvyx.core.catalog.fingerprint`).
GAME_DATA_FOLDERS = ("assets", "scenes", "scripts", "maps", "lang", "menus", "items", "quests",
                     "logic", "prefabs")

MAIN_SCENE = "scenes/main.scene"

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


def owning_project(path: str | Path) -> Path | None:
    """Dossier du projet auquel appartient ``path`` : le plus proche dossier
    parent (ou ``path`` lui-même) qui contient un ``.orvyx``. Un projet rangé
    dans le dossier d'un autre est un autre projet. ``None`` : aucun."""
    p = Path(path).resolve()
    if not p.is_dir():
        p = p.parent
    for folder in (p, *p.parents):
        if any(folder.glob(f"*{PROJECT_EXTENSION}")):
            return folder
    return None


def belongs_to(path: str | Path, root: str | Path) -> bool:
    """``path`` appartient-il au projet de racine ``root`` (et non à un projet
    rangé dans un de ses sous-dossiers) ?"""
    owner = owning_project(path)
    return owner is not None and owner == Path(root).resolve()


def outside_projects(folder: str | Path) -> Path:
    """``folder``, ou le dossier qui contient le projet où il se trouve : là
    où créer ou copier un projet sans le ranger dans un autre."""
    p = Path(folder).resolve()
    owner = owning_project(p) if p.is_dir() else None
    while owner is not None:
        p = owner.parent
        owner = owning_project(p)
    return p


def project_file_path(root: Path, data: dict) -> Path:
    """Chemin du manifeste pour un projet de racine ``root``."""
    return Path(root) / f"{data.get('name', 'project')}{PROJECT_EXTENSION}"


def read_project(path: Path) -> dict:
    """Lit un manifeste ``.orvyx`` (JSON). Lève ``OSError`` / ``json.JSONDecodeError``."""
    with Path(path).open("r", encoding="utf-8") as f:
        return json.load(f)


def write_project(path: Path, data: dict) -> None:
    """Écrit un manifeste ``.orvyx`` (JSON indenté, UTF-8, écriture atomique)."""
    atomic_write_json(path, data)


# ── Création ──────────────────────────────────────────────────────────────────

def create_project(name: str, location: str | Path, *,
                   width: int = 1280, height: int = 720,
                   template: str = "Empty", title: str = "", author: str = "",
                   icon: str = "", fullscreen: bool = False,
                   render_mode: str = "nearest", fps: int = 60,
                   gravity: bool = False, languages: list[str] | None = None,
                   default_lang: str = "en", view: str = "orthogonal") -> tuple[Path, dict]:
    """Crée l'arborescence d'un nouveau projet dans ``location/name``.

    Écrit le manifeste ``<name>.orvyx``, la scène principale et ``main.py``.

    Args:
        view: ``"orthogonal"`` (vue de côté ou de dessus) ou ``"isometric"``
            (cases en losanges) : une carte isométrique de départ, ses tuiles
            et, selon le modèle, le joueur et sa caméra (voir
            :mod:`orvyx.core.iso_template` ; pour la Stratégie,
            :mod:`orvyx.core.rts_iso_template`, en rendu lissé). Le
            Platformer reste orthogonal.

    Returns:
        ``(racine du projet, données du manifeste)``

    Raises:
        ValueError: si ``template`` n'est pas dans :data:`TEMPLATES`, ou si
            ``view`` est inconnue ou impossible avec ce modèle.
    """
    from orvyx.core import (
        iso_template, platformer_template, race_template, rts_template, shmup_template,
        td_template, topdown_template,
    )

    if template not in TEMPLATES:
        raise ValueError(f"Template inconnu : {template!r} (attendu : {', '.join(TEMPLATES)})")
    if view not in iso_template.VIEWS:
        raise ValueError(f"Vue inconnue : {view!r} (attendu : {', '.join(iso_template.VIEWS)})")
    isometric = view == iso_template.ISOMETRIC
    if isometric and template not in iso_template.ISOMETRIC_TEMPLATES:
        raise ValueError(f"Le modèle {template!r} n'existe pas en vue isométrique")

    root = Path(location) / name
    root.mkdir(parents=True, exist_ok=True)
    for folder in PROJECT_FOLDERS:
        (root / folder).mkdir(parents=True, exist_ok=True)

    if isometric and template == "Strategy":
        # La même partie sur une carte en losanges, images dessinées en isométrique.
        from orvyx.core import rts_iso_template
        rts_iso_template.write_project_files(root, "main", width, height)
        gravity = False
        render_mode = "linear"                       # images lissées, pas du pixel art
    elif isometric:
        iso_template.write_project_files(root, template, "main", width, height)
        gravity = False
    elif template == "Platformer":
        # Ciel et collines en parallaxe, tuiles, héros, un premier niveau.
        platformer_template.write_project_files(root, "main", width, height)
        gravity = True                               # sans gravité, pas de plateforme
    elif template == "Top-down":
        # Tuiles automatiques (murs, eau), héros, coffre, clé, porte, une première salle.
        topdown_template.write_project_files(root, "main", width, height)
    elif template == "Shmup":
        # Étoiles en parallaxe, roche, vaisseau, ennemis, boss, un premier niveau qui défile.
        shmup_template.write_project_files(root, "main", width, height)
        gravity = False                              # vaisseaux et tirs en ligne droite
    elif template == "Racing":
        # Circuit, voiture du joueur, trois adversaires, passages, tours, compte à rebours.
        race_template.write_project_files(root, "main", width, height)
        gravity = False                              # vu de dessus
    elif template == "Tower-defense":
        # Route, emplacements, tours et ennemis en modèles d'entités, trois vagues.
        td_template.write_project_files(root, "main", width, height)
        gravity = False                              # vu de dessus
    elif template == "Strategy":
        # Deux camps : forums, villageois, gisements ; l'adversaire mené par l'ordinateur.
        rts_template.write_project_files(root, "main", width, height)
        gravity = False                              # vu de dessus
    else:
        SceneDocument.from_template(template, name="main", width=width, height=height) \
            .save(root / MAIN_SCENE)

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
            "view":        view,
            "transition":  {"duration": 0.3, "color": "#000000"},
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


