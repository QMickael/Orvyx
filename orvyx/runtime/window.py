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
        self._window_scale = window_scale(scale)
        if getattr(engine, "self_test", False):         # test de démarrage : rien à l'écran
            visible, fullscreen, self._window_scale = False, False, 1
        if fullscreen is None:
            preferences = getattr(engine, "preferences", None)
            chosen = preferences.fullscreen if preferences is not None else None
            fullscreen = project.fullscreen if chosen is None else chosen
        super().__init__(
            width=project.width * self._window_scale,
            height=project.height * self._window_scale,
            caption=project.title,
            vsync=visible,
            visible=visible,
        )
        self.engine = engine
        engine.window = self
        self._fit_camera()
        if fullscreen:          # après coup : l'écran garde sa résolution
            self.set_fullscreen(True)

    @property
    def game_scale(self) -> int:
        """Agrandissement de l'image du jeu : celui de la fenêtre, et en plein
        écran le plus grand entier qui y fait tenir la taille du projet."""
        if not getattr(self, "_fullscreen", False):
            return self._window_scale
        project = self.engine.project
        width, height = self.get_size()
        return fullscreen_scale(width, height, project.width, project.height)

    def _fit_camera(self) -> None:
        """L'interface est dessinée à la taille du jeu (fenêtre sans son
        agrandissement), comme :attr:`Engine.view_size` et la souris."""
        if getattr(self, "engine", None) is None:      # pendant la création
            return
        scale = self.game_scale
        width, height = self.get_size()
        size = (width / scale, height / scale) if scale != 1 else None
        if self.camera.logical_size != size:
            self.camera.logical_size = size

    def _enable_xinput2(self) -> None:
        """pyglet 3.0.dev13, X11 : sans ce remplacement, pyglet demande les
        clics et les mouvements en XInput2 pour les stylets, et le serveur X
        n'envoie plus les événements de la souris ordinaire, que pyglet ignore
        en XInput2 (ils ne viennent pas d'un stylet) : le jeu ne voyait plus
        la souris. Le jeu n'utilise ni stylet ni écran tactile, la souris
        passe par les événements X ordinaires."""

    def on_resize(self, width: int, height: int) -> None:
        """pyglet : la fenêtre change de taille (plein écran des Options)."""
        self._fit_camera()

    def on_draw(self) -> None:
        """pyglet : efface la fenêtre puis fait dessiner les managers."""
        self._fit_camera()
        self.clear()
        self.engine.draw()

    def on_close(self) -> None:
        """pyglet : arrête le moteur avant de fermer la fenêtre."""
        self.engine.stop()
        super().on_close()


def fullscreen_scale(screen_width: float, screen_height: float,
                     width: float, height: float) -> int:
    """Agrandissement en plein écran : le plus grand entier qui fait tenir
    ``width`` × ``height`` (le projet) dans l'écran, au moins 1."""
    if width <= 0 or height <= 0:
        return 1
    return max(1, int(min(screen_width / width, screen_height / height)))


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
