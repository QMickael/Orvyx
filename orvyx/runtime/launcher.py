"""Lancement d'un jeu : charge le projet, démarre le moteur, ouvre sa fenêtre."""

from pathlib import Path

import pyglet

from orvyx.runtime import console
from orvyx.runtime.display import is_headless
from orvyx.runtime.engine import Engine, self_test_requested
from orvyx.runtime.project import Project
from orvyx.runtime.window import GameWindow


def launch_project(path: str = ".", scene: str | None = None) -> None:
    """Ouvre la fenêtre du jeu du projet ``path`` et lance la boucle pyglet.

    Args:
        path: dossier du projet, ou un fichier qu'il contient (``main.py``).
        scene: scène de départ (relative au projet) ; sans menu titre.

    Raises:
        SystemExit: pas d'écran (le jeu tournerait sans que personne le voie ;
            pour une image, voir :mod:`orvyx.runtime.capture`).
    """
    console.install()                     # journal pour la console de l'éditeur, s'il nous lance
    if is_headless() and not self_test_requested():
        raise SystemExit("Erreur : aucun écran disponible pour ouvrir la fenêtre du jeu.")
    p = Path(path)

    # Si on passe un fichier (ex: main.py), on prend son dossier parent
    if p.is_file():
        p = p.parent

    engine = Engine(Project.load(p), start_scene=scene)
    window = GameWindow(engine)
    engine.start()

    scene = engine.scene
    print(f"[Orvyx] Projet : {engine.project.data['name']}")
    print(f"[Orvyx] Scène  : {scene.name}")
    print(f"[Orvyx] Entités: {[e.name for e in scene.all_entities()]}")

    pyglet.clock.schedule_interval(engine.update, 1 / engine.project.fps)
    try:
        pyglet.app.run()
    finally:
        engine.stop()
        pyglet.clock.unschedule(engine.update)
        window.close()
