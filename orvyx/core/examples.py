"""Les exemples livrés avec Orvyx (``orvyx/examples``), pur Python.

Cinq démos jouables de bout en bout, sans script propre au jeu :

- ``platformer`` : « Hop Hop », un jeu de plateforme (modèle Platformer) ;
- ``brawler`` : « Baston ! », un beat'em up à défilement latéral ;
- ``shmup`` : « Escadrille », un shoot'em up à défilement horizontal (modèle Shmup) ;
- ``dungeon`` : « Le Donjon », une action-aventure vue de dessus (modèle Top-down) ;
- ``village`` : « Le Village », un petit jeu isométrique (carte décalée comprise).

Elles sont dans le paquet installé ; on n'y travaille pas sur place :
:func:`copy_example` en fait une copie dans un dossier choisi, à ouvrir dans
l'éditeur (lanceur : « Exemples ») ou avec ``orvyx example <nom> <dossier>``.
"""

from __future__ import annotations

import json
import shutil
from dataclasses import dataclass
from pathlib import Path


def QT_TRANSLATE_NOOP(context: str, text: str) -> str:  # noqa: N802 — marqueur pour lupdate
    """Marque ``text`` pour la traduction (fait plus tard, par l'éditeur)."""
    return text


#: Dossier des exemples dans le paquet.
EXAMPLES_DIR = Path(__file__).resolve().parents[1] / "examples"

#: Exemples, dans l'ordre d'affichage : dossier → description (anglais, traduite par l'éditeur).
DESCRIPTIONS = {
    "platformer": QT_TRANSLATE_NOOP(
        "Examples", "Platformer: three levels, moving platforms, spikes, slimes to stomp, "
                    "coins and checkpoints."),
    "brawler": QT_TRANSLATE_NOOP(
        "Examples", "Side-scrolling beat'em up: combos, guard, enemy waves in arenas, "
                    "a boss with states."),
    "shmup": QT_TRANSLATE_NOOP(
        "Examples", "Horizontal shoot'em up: auto-scrolling, bullets and spreads, enemies "
                    "that wait for the screen, a power-up, a spiralling boss."),
    "tower_defense": QT_TRANSLATE_NOOP(
        "Examples", "Tower defense: two maps, towers to build, upgrade and sell, waves of "
                    "goblins and orcs, a flag to call the next wave."),
    "racing": QT_TRANSLATE_NOOP(
        "Examples", "Top-down racing: two tracks, rivals, laps and lap times, grass, mud "
                    "and ice, a countdown."),
    "strategy": QT_TRANSLATE_NOOP(
        "Examples", "Real-time strategy: gather, build and train an army against camps "
                    "led by the computer, on two maps with fog of war and a minimap."),
    "dungeon": QT_TRANSLATE_NOOP(
        "Examples", "Top-down action-adventure: keys and locked doors, levers, chests, "
                    "a pushed-block puzzle, a boss."),
    "village": QT_TRANSLATE_NOOP(
        "Examples", "Isometric village: a quest, a hill with stairs, tile objects sorted "
                    "with the characters, a staggered interior."),
}


@dataclass(frozen=True)
class Example:
    """Un exemple livré.

    Attributes:
        name: son dossier (``platformer``).
        title: le titre du jeu (celui de son manifeste).
        description: ce qu'il montre (anglais).
        path: son dossier dans le paquet.
    """

    name: str
    title: str
    description: str
    path: Path

    @property
    def manifest(self) -> Path:
        """Son manifeste ``.orvyx``."""
        return self.path / f"{self.name}.orvyx"


def list_examples(root: Path = EXAMPLES_DIR) -> list[Example]:
    """Les exemples présents dans ``root`` (ceux de :data:`DESCRIPTIONS` d'abord)."""
    found = []
    if not root.is_dir():
        return found
    names = [n for n in DESCRIPTIONS if (root / n).is_dir()]
    names += sorted(p.name for p in root.iterdir()
                    if p.is_dir() and p.name not in DESCRIPTIONS and (p / f"{p.name}.orvyx").is_file())
    for name in names:
        manifest = root / name / f"{name}.orvyx"
        if not manifest.is_file():
            continue
        try:
            title = str(json.loads(manifest.read_text(encoding="utf-8")).get("title") or name)
        except (OSError, ValueError):
            title = name
        found.append(Example(name, title, DESCRIPTIONS.get(name, ""), root / name))
    return found


def find_example(name: str, root: Path = EXAMPLES_DIR) -> Example | None:
    """L'exemple ``name`` (``None`` s'il n'existe pas)."""
    return next((e for e in list_examples(root) if e.name == name), None)


def copy_example(name: str, destination: str | Path, root: Path = EXAMPLES_DIR) -> Path:
    """Copie l'exemple ``name`` dans ``destination/<name>`` (``<name> 2``, ``<name> 3``…
    si le dossier existe déjà) ; rend le dossier du projet copié.

    Raises:
        KeyError: pas d'exemple de ce nom.
        OSError: la copie a échoué.
    """
    example = find_example(name, root)
    if example is None:
        raise KeyError(name)
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=True)
    target, n = destination / name, 1
    while target.exists():
        n += 1
        target = destination / f"{name} {n}"
    shutil.copytree(example.path, target,
                    ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".orvyx_cache"))
    return target
