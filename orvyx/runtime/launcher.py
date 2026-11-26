"""Lancement d'un jeu : charge le projet et ouvre sa fenêtre."""

from pathlib import Path

import pyglet

from orvyx.runtime.project import Project
from orvyx.runtime.window import App


def launch_project(path: str = ".") -> None:
    """Ouvre la fenêtre du jeu du projet ``path`` et lance la boucle pyglet.

    Args:
        path: dossier du projet, ou un fichier qu'il contient (``main.py``).
    """
    p = Path(path)

    # Si on passe un fichier (ex: main.py), on prend son dossier parent
    if p.is_file():
        p = p.parent

    project = Project.load(p)

    app = App(project)
    pyglet.clock.schedule_interval(app.update, 1 / app.fps)
    pyglet.app.run()