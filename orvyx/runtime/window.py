"""Fenêtre du jeu (pyglet 3) : relaie l'affichage et l'horloge à l'``Engine``."""

import os

import pyglet

from orvyx.runtime.engine import WINDOW_SCALE_ENV, Engine
from orvyx.runtime.project import Project


class GameWindow(pyglet.window.Window):
    """Fenêtre du jeu : dimensions et titre du projet, rendu confié au moteur.

    S'attache au moteur (``engine.window``) : à créer avant
    :meth:`Engine.start <orvyx.runtime.engine.Engine.start>`, pour que le
    RenderManager trouve la fenêtre.

    Args:
        engine: le moteur, pas encore démarré.
        visible: fenêtre affichée (``False`` : captures, tests).
        fullscreen: plein écran ; ``None`` : celui choisi par le joueur dans
            les Options (PreferencesManager), sinon celui du projet.
        scale: agrandissement de la fenêtre (entier, 1 à 4) : la fenêtre est
            ``scale`` fois plus grande, l'image du jeu (monde et interface)
            et la souris sont ramenées à la taille du projet. ``None`` : la
            variable :data:`~orvyx.runtime.engine.WINDOW_SCALE_ENV`, sinon 1.
    """

    def __init__(self, engine: Engine, *, visible: bool = True,
                 fullscreen: bool | None = None, scale: int | None = None) -> None:
        project = engine.project
        self.game_scale = window_scale(scale)
        if getattr(engine, "self_test", False):         # test de démarrage : rien à l'écran
            visible, fullscreen = False, False
        if fullscreen is None:
            preferences = getattr(engine, "preferences", None)
            chosen = preferences.fullscreen if preferences is not None else None
            fullscreen = project.fullscreen if chosen is None else chosen
        if fullscreen or getattr(engine, "self_test", False):
            self.game_scale = 1
        super().__init__(
            width=project.width * self.game_scale,
            height=project.height * self.game_scale,
            caption=project.title,
            fullscreen=fullscreen,
            vsync=visible,
            visible=visible,
        )
        self.engine = engine
        engine.window = self
        if self.game_scale != 1:                          # interface : taille du projet
            self.camera.logical_size = (project.width, project.height)

    def _enable_xinput2(self) -> None:
        """pyglet 3.0.dev13, X11 : sans ce remplacement, pyglet demande les
        clics et les mouvements en XInput2 pour les stylets, et le serveur X
        n'envoie plus les événements de la souris ordinaire, que pyglet ignore
        en XInput2 (ils ne viennent pas d'un stylet) : le jeu ne voyait plus
        la souris. Le jeu n'utilise ni stylet ni écran tactile, la souris
        passe par les événements X ordinaires."""

    def on_resize(self, width: int, height: int) -> None:
        """pyglet : la fenêtre change de taille (plein écran choisi dans les
        Options) : l'interface garde l'agrandissement, pour que l'image
        corresponde à :attr:`Engine.view_size` et à la souris."""
        if self.game_scale != 1:
            self.camera.logical_size = (width / self.game_scale, height / self.game_scale)

    def on_draw(self) -> None:
        """pyglet : efface la fenêtre puis fait dessiner les managers."""
        self.clear()
        self.engine.draw()

    def on_close(self) -> None:
        """pyglet : arrête le moteur avant de fermer la fenêtre."""
        self.engine.stop()
        super().on_close()


def window_scale(scale: int | None = None) -> int:
    """Agrandissement de la fenêtre : ``scale``, sinon la variable
    :data:`~orvyx.runtime.engine.WINDOW_SCALE_ENV` ; borné à 1..4 (1 si illisible)."""
    if scale is None:
        try:
            scale = int(os.environ.get(WINDOW_SCALE_ENV, "1") or 1)
        except ValueError:
            scale = 1
    return max(1, min(4, int(scale)))


class App(GameWindow):
    """Compatibilité avec les ``main.py`` générés avant le Sprint 7.

    Ces fichiers font ``App(project)``, planifient ``app.update`` à
    ``1 / app.fps`` puis lancent ``pyglet.app.run()``. Les nouveaux projets
    appellent :func:`orvyx.runtime.launcher.launch_project`.

    Args:
        project: le projet chargé.
    """

    def __init__(self, project: Project) -> None:
        super().__init__(Engine(project))
        self.project = project
        self.fps = project.fps
        self.engine.start()

    def update(self, dt: float) -> None:
        """Fait avancer le moteur de ``dt`` secondes."""
        self.engine.update(dt)
