import pyglet
import pymunk

from orvyx.runtime.project import Project
from orvyx.runtime.scene import Scene


class App(pyglet.window.Window):
    def __init__(self, project: Project):
        super().__init__(
            width=project.width,
            height=project.height,
            caption=project.title,
            fullscreen=project.fullscreen,
            vsync=True,
        )

        self.project = project
        self.fps = project.fps

        # Physique
        self.space = pymunk.Space()
        if project.gravity_enabled:
            self.space.gravity = (0, -900)
        else:
            self.space.gravity = (0, 0)

        # Scène
        self.scene = Scene.load(project.scene_path())

        print(f"[Orvyx] Projet : {project.data['name']}")
        print(f"[Orvyx] Scène  : {self.scene.name}")
        print(f"[Orvyx] Layers : {[l['name'] for l in self.scene.visible_layers()]}")
        print(f"[Orvyx] Entités: {[e['name'] for e in self.scene.entities]}")

    def on_draw(self):
        self.clear()

    def update(self, dt):
        self.space.step(1 / self.fps)