from pathlib import Path

import pyglet

from orvyx.runtime.project import Project
from orvyx.runtime.window import App


def launch_project(path: str = ".") -> None:
    project = Project.load(path)

    app = App(project)
    pyglet.clock.schedule_interval(app.update, 1 / app.fps)
    pyglet.app.run()