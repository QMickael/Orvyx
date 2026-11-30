"""Engine : crée les managers, les fait avancer et les arrête.

Ne dépend pas de pyglet : la fenêtre (:mod:`orvyx.runtime.window`) appelle
:meth:`Engine.update` et :meth:`Engine.draw`, ce qui permet de tester le
moteur sans écran.
"""

from collections.abc import Iterable
from pathlib import Path

from orvyx.core.scene import SceneDocument
from orvyx.runtime.events import EventBus
from orvyx.runtime.managers import DEFAULT_MANAGERS, Manager
from orvyx.runtime.project import Project


class Engine:
    """Cœur du moteur : projet, scène, bus d'événements et managers.

    Chaque manager est accessible par son nom : ``engine.physics``.

    La fenêtre (:attr:`window`) est facultative : sans elle, le moteur tourne
    sans rendu, ce qui sert aux tests.

    Événements publiés :

    - ``"engine.started"`` () : tous les managers sont prêts ;
    - ``"scene.loaded"`` (scene) : une scène vient d'être chargée
      (:attr:`scene_path` donne son fichier) ;
    - ``"engine.stopping"`` () : juste avant l'arrêt des managers.

    Args:
        project: le projet chargé.
        managers: classes de managers, dans l'ordre de mise à jour
            (par défaut :data:`~orvyx.runtime.managers.DEFAULT_MANAGERS`).
    """

    def __init__(self, project: Project,
                 managers: Iterable[type[Manager]] | None = None) -> None:
        self.project = project
        self.events = EventBus()
        self.scene: SceneDocument | None = None
        #: Fichier de la scène courante.
        self.scene_path: Path | None = None
        self.running = False
        #: Jeu en pause (menu ouvert) : les managers ``pausable`` ne sont plus mis à jour.
        self.paused = False
        self._updating = False
        self._quit_requested = False
        #: Fenêtre pyglet, attachée par :class:`~orvyx.runtime.window.GameWindow`.
        self.window = None
        self._managers: list[Manager] = []
        for cls in DEFAULT_MANAGERS if managers is None else managers:
            self.add_manager(cls(self))

    # --- managers ---------------------------------------------------------

    def add_manager(self, manager: Manager) -> Manager:
        """Enregistre ``manager`` à la fin de l'ordre de mise à jour.

        Raises:
            ValueError: nom vide, déjà pris, ou qui masquerait un attribut.
            RuntimeError: le moteur est déjà démarré.
        """
        if self.running:
            raise RuntimeError("Impossible d'ajouter un manager moteur démarré")
        name = manager.name
        if not name or hasattr(self, name):
            raise ValueError(f"Nom de manager invalide ou déjà pris : {name!r}")
        setattr(self, name, manager)
        self._managers.append(manager)
        return manager

    @property
    def managers(self) -> list[Manager]:
        """Les managers, dans l'ordre de mise à jour."""
        return list(self._managers)

    @property
    def view_size(self) -> tuple[float, float]:
        """Taille de l'affichage en pixels : la fenêtre, sinon celle du projet."""
        if self.window is not None:
            return tuple(map(float, self.window.get_size()))
        return float(self.project.width), float(self.project.height)

    # --- cycle de vie -----------------------------------------------------

    def start(self) -> None:
        """Prépare les managers puis charge la première scène du projet."""
        if self.running:
            return
        for manager in self._managers:
            manager.setup()
        self.running = True
        self.events.emit("engine.started")
        self.load_scene(0)

    def load_scene(self, target: int | str | Path = 0) -> SceneDocument:
        """Charge une scène et publie ``"scene.loaded"``.

        Args:
            target: rang dans le manifeste, ou fichier (relatif au projet).

        Raises:
            FileNotFoundError: le fichier n'existe pas.
        """
        if isinstance(target, int):
            path = self.project.scene_path(target)
        else:
            path = Path(target)
            if not path.is_absolute():
                path = self.project.root / path
        if not path.is_file():
            raise FileNotFoundError(f"Scène introuvable : {path}")
        self.scene = SceneDocument.load(path)
        self.scene_path = path
        self.events.emit("scene.loaded", self.scene)
        return self.scene

    def update(self, dt: float) -> None:
        """Fait avancer chaque manager de ``dt`` secondes."""
        if not self.running:
            return
        self._updating = True
        try:
            for manager in self._managers:
                if not (self.paused and manager.pausable):
                    manager.update(dt)
        finally:
            self._updating = False
        if self._quit_requested:
            self.quit()

    def draw(self) -> None:
        """Fait dessiner chaque manager, dans l'ordre de mise à jour."""
        if not self.running:
            return
        for manager in self._managers:
            manager.draw()

    def quit(self) -> None:
        """Quitte le jeu : arrête le moteur et ferme la fenêtre.

        Demandé pendant :meth:`update` (depuis un menu), l'arrêt attend la fin
        de l'image : les managers suivants ne travaillent pas sur une fenêtre fermée.
        """
        if self._updating:
            self._quit_requested = True
            return
        self._quit_requested = False
        self.stop()
        if self.window is not None:
            self.window.close()

    def stop(self) -> None:
        """Arrête les managers (ordre inverse) et vide le bus."""
        if not self.running:
            return
        self.events.emit("engine.stopping")
        for manager in reversed(self._managers):
            manager.shutdown()
        self.running = False
        self.events.clear()
