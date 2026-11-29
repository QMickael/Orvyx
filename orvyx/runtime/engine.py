"""Engine : crée les managers, les fait avancer et les arrête.

Ne dépend pas de pyglet : la fenêtre (:mod:`orvyx.runtime.window`) appelle
:meth:`Engine.update` et :meth:`Engine.draw`, ce qui permet de tester le
moteur sans écran.
"""

from collections.abc import Iterable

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
    - ``"scene.loaded"`` (scene) : une scène vient d'être chargée ;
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
        self.running = False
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

    def load_scene(self, index: int = 0) -> SceneDocument:
        """Charge la scène ``index`` du manifeste et publie ``"scene.loaded"``."""
        self.scene = SceneDocument.load(self.project.scene_path(index))
        self.events.emit("scene.loaded", self.scene)
        return self.scene

    def update(self, dt: float) -> None:
        """Fait avancer chaque manager de ``dt`` secondes."""
        if not self.running:
            return
        for manager in self._managers:
            manager.update(dt)

    def draw(self) -> None:
        """Fait dessiner chaque manager, dans l'ordre de mise à jour."""
        if not self.running:
            return
        for manager in self._managers:
            manager.draw()

    def stop(self) -> None:
        """Arrête les managers (ordre inverse) et vide le bus."""
        if not self.running:
            return
        self.events.emit("engine.stopping")
        for manager in reversed(self._managers):
            manager.shutdown()
        self.running = False
        self.events.clear()
