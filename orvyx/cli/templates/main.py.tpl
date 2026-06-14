import pyglet

from orvyx.runtime.project import Project
from orvyx.runtime.window import App


def main():
    project = Project.load(".")
    app = App(project)
    pyglet.clock.schedule_interval(app.update, 1 / app.fps)
    pyglet.app.run()


if __name__ == "__main__":
    main()