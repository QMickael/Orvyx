"""Engine : crée les managers, les fait avancer et les arrête.

Ne dépend pas de pyglet : la fenêtre (:mod:`orvyx.runtime.window`) appelle
:meth:`Engine.update` et :meth:`Engine.draw`, ce qui permet de tester le
moteur sans écran.
"""

import json
import logging
import os
from collections.abc import Iterable
from pathlib import Path

from orvyx.core.scene import SceneDocument
from orvyx.runtime.events import EventBus
from orvyx.runtime.managers import DEFAULT_MANAGERS, Manager
from orvyx.runtime.managers.scripts import REMOVED
from orvyx.runtime.paths import is_frozen
from orvyx.runtime.project import Project

log = logging.getLogger(__name__)

#: Variable d'environnement : scène de départ (chemin dans le projet), donnée
#: par l'éditeur (« Lancer depuis cette scène ») ; ignorée par un jeu exporté.
START_SCENE_ENV = "ORVYX_START_SCENE"

#: Variable d'environnement : menu ouvert au démarrage, par-dessus le jeu
#: (aperçu d'un menu de ScreenEd) ; ignorée par un jeu exporté.
START_MENU_ENV = "ORVYX_START_MENU"

#: Variable d'environnement : options de débogage, séparées par des virgules
#: (``ai`` : l'état de chaque IA au-dessus d'elle) ; ignorée par un jeu exporté.
DEBUG_ENV = "ORVYX_DEBUG"

#: Variable d'environnement : fichier où le jeu lancé par l'éditeur écrit son
#: état (scène, états des IA, nœuds des graphes, voir :meth:`Engine.status`), relu par l'éditeur ; ignorée par un jeu exporté.
STATUS_ENV = "ORVYX_STATUS_FILE"

#: Variable d'environnement : agrandissement de la fenêtre du jeu (``2`` : deux
#: fois plus grande ; les pixels restent nets, le jeu garde sa taille),
#: donné par l'éditeur (réglage « Taille de la fenêtre du jeu ») ou
#: ``orvyx run --scale`` ; ignorée par un jeu exporté.
WINDOW_SCALE_ENV = "ORVYX_WINDOW_SCALE"

#: Intervalle d'écriture du fichier d'état (secondes).
STATUS_INTERVAL = 0.2

#: Variable d'environnement : test de démarrage (``1``) ; le jeu tourne sans
#: fenêtre visible, fait une image puis quitte (test d'un exécutable construit
#: par ``orvyx build``). Seule variable lue aussi par un jeu exporté.
SELF_TEST_ENV = "ORVYX_SELF_TEST"

#: Ligne écrite sur la sortie standard quand le test de démarrage réussit.
SELF_TEST_OK = "[Orvyx] Test de démarrage réussi"


def self_test_requested() -> bool:
    """Le test de démarrage est-il demandé (voir :data:`SELF_TEST_ENV`) ?"""
    return os.environ.get(SELF_TEST_ENV, "").strip() not in ("", "0")


class Engine:
    """Cœur du moteur : projet, scène, bus d'événements et managers.

    Chaque manager est accessible par son nom : ``engine.physics``.

    La fenêtre (:attr:`window`) est facultative : sans elle, le moteur tourne
    sans rendu, ce qui sert aux tests.

    Événements publiés :

    - ``"engine.started"`` () : tous les managers sont prêts ;
    - ``"scene.loaded"`` (scene) : une scène vient d'être chargée
      (:attr:`scene_path` donne son fichier) ;
    - ``"entity.removed"`` (entity) : une entité quitte le jeu
      (:meth:`remove_entity`) ; chaque manager l'oublie ;
    - ``"entity.gone"`` (entity) : elle en est retirée pour de bon (la
      mémoire des scripts le note : elle ne revient ni quand on repasse dans
      la scène, ni à la reprise d'une sauvegarde) ;
    - ``"engine.stopping"`` () : juste avant l'arrêt des managers.

    Args:
        project: le projet chargé.
        managers: classes de managers, dans l'ordre de mise à jour
            (par défaut :data:`~orvyx.runtime.managers.DEFAULT_MANAGERS`).
        start_scene: scène de départ (fichier, relatif au projet) au lieu
            de la première du manifeste ; le menu titre est alors sauté.
            ``None`` : celle de la variable :data:`START_SCENE_ENV`, s'il y en a une.
        start_menu: menu ouvert au démarrage, par-dessus le jeu, au lieu du
            menu titre (aperçu de ScreenEd) ; ``None`` : celui de la variable
            :data:`START_MENU_ENV`, s'il y en a un.
    """

    def __init__(self, project: Project,
                 managers: Iterable[type[Manager]] | None = None, *,
                 start_scene: str | Path | None = None,
                 start_menu: str | None = None) -> None:
        self.project = project
        if start_scene is None and not is_frozen():
            start_scene = os.environ.get(START_SCENE_ENV) or None
        if start_menu is None and not is_frozen():
            start_menu = os.environ.get(START_MENU_ENV) or None
        #: Scène de départ choisie (``None`` : la première du manifeste).
        self.start_scene: str | Path | None = start_scene
        #: Menu ouvert au démarrage (``None`` : le menu titre, s'il y en a un).
        self.start_menu: str | None = start_menu
        #: Options de débogage (``"ai"`` : afficher l'état des IA), voir :data:`DEBUG_ENV`.
        self.debug: set[str] = set()
        #: Fichier d'état pour l'éditeur (voir :data:`STATUS_ENV`), ``None`` : aucun.
        self.status_file: Path | None = None
        if not is_frozen():
            self.debug = {o.strip() for o in os.environ.get(DEBUG_ENV, "").split(",") if o.strip()}
            status = os.environ.get(STATUS_ENV, "").strip()
            self.status_file = Path(status) if status else None
        #: Test de démarrage (voir :data:`SELF_TEST_ENV`) : quitter après la première image.
        self.self_test = self_test_requested()
        self.events = EventBus()
        self.scene: SceneDocument | None = None
        #: Fichier de la scène courante.
        self.scene_path: Path | None = None
        self.running = False
        #: Jeu en pause (menu ouvert) : les managers ``pausable`` ne sont plus mis à jour.
        self.paused = False
        self._updating = False
        self._quit_requested = False
        self._removals: list = []           # entités à retirer à la fin de l'image
        self._status_clock = 0.0
        self._reported: dict | None = None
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
        """Taille de l'affichage en pixels du jeu : la fenêtre (sans son
        agrandissement, voir :data:`WINDOW_SCALE_ENV`), sinon celle du projet."""
        if self.window is not None:
            scale = getattr(self.window, "game_scale", 1) or 1
            width, height = self.window.get_size()
            return float(width) / scale, float(height) / scale
        return float(self.project.width), float(self.project.height)

    # --- cycle de vie -----------------------------------------------------

    def start(self) -> None:
        """Prépare les managers puis charge la scène de départ (:attr:`start_scene`),
        sinon la première du projet."""
        if self.running:
            return
        if self.start_scene and not self._scene_file(self.start_scene).is_file():
            log.warning("Scène de départ introuvable (%s) : le jeu part de sa première scène",
                        self.start_scene)
            self.start_scene = None                  # avant les managers : menu titre gardé
        for manager in self._managers:
            manager.setup()
        self.running = True
        self.events.emit("engine.started")
        self.load_scene(self.start_scene or 0)

    def load_scene(self, target: int | str | Path = 0) -> SceneDocument:
        """Charge une scène et publie ``"scene.loaded"``.

        Args:
            target: rang dans le manifeste, ou fichier (relatif au projet).

        Raises:
            FileNotFoundError: le fichier n'existe pas.
        """
        path = self._scene_file(target)
        if not path.is_file():
            raise FileNotFoundError(f"Scène introuvable : {path}")
        self.scene = SceneDocument.load(path)
        self.scene_path = path
        self._drop_gone(self.scene)
        self.events.emit("scene.loading", self.scene)   # avant les managers (vagues…)
        self.events.emit("scene.loaded", self.scene)
        return self.scene

    def _drop_gone(self, scene: SceneDocument) -> None:
        """Retire de ``scene`` les entités retirées pour de bon pendant la
        partie (ennemis vaincus, objets ramassés)."""
        scripts = getattr(self, "scripts", None)
        if scripts is None:
            return
        for entity in list(scene.all_entities()):
            state = scripts.existing_state(entity)
            if state and state.get(REMOVED) and scene.find_entity(entity.uid) is not None:
                scene.remove_entity(entity.uid, undo=False)

    def add_entity(self, entity, parent=None) -> bool:
        """Fait entrer ``entity`` (et ses sous-entités) dans la scène qui se
        joue, à la racine ou sous ``parent`` : un ennemi qui arrive en renfort.

        Chaque entité ajoutée est publiée (``"entity.added"``), le parent
        d'abord. Les managers des personnages la prennent en charge : image et
        animation, corps et colliders, Brain, vie, dégâts, attaque, objet à
        ramasser. La scène en mémoire est modifiée, pas son fichier.

        Returns:
            ``False`` sans scène, ou si l'entité y est déjà.
        """
        if self.scene is None or self.scene.find_entity(entity.uid) is not None:
            return False
        if parent is not None and self.scene.find_entity(parent.uid) is not None:
            parent.children.append(entity)
        else:
            self.scene.entities.append(entity)
        for added in entity.all_entities():
            self.events.emit("entity.added", added)
        return True

    def remove_entity(self, entity, *, forever: bool = True) -> bool:
        """Retire ``entity`` et ses sous-entités du jeu (un ennemi vaincu…).

        Pendant une image, le retrait attend la fin de l'image (aucun manager
        ne voit sa liste changer en la parcourant). Chaque entité retirée est
        publiée (``"entity.removed"``), les sous-entités d'abord. La scène en
        mémoire est modifiée, pas son fichier.

        Args:
            forever: retirée pour de bon (``"entity.gone"``) : elle ne revient
                ni quand on repasse dans la scène, ni à la reprise d'une
                sauvegarde (jusqu'à une nouvelle partie). ``False`` : elle
                revient avec la scène.

        Returns:
            ``False`` si l'entité n'est pas dans la scène courante.
        """
        if self.scene is None or self.scene.find_entity(entity.uid) is None:
            return False
        if all(e is not entity for e, _f in self._removals):
            self._removals.append((entity, forever))
        if not self._updating:
            self._flush_removals()
        return True

    def _flush_removals(self) -> None:
        removals, self._removals = self._removals, []
        for entity, forever in removals:
            if self.scene is None or self.scene.find_entity(entity.uid) is None:
                continue                        # scène changée entre-temps
            for gone in reversed(entity.all_entities()):
                self.events.emit("entity.removed", gone)
            self.scene.remove_entity(entity.uid, undo=False)
            if forever:
                self.events.emit("entity.gone", entity)

    def _scene_file(self, target: int | str | Path) -> Path:
        """Fichier d'une scène : rang dans le manifeste, ou chemin (relatif au projet)."""
        if isinstance(target, int):
            return self.project.scene_path(target)
        path = Path(target)
        return path if path.is_absolute() else self.project.root / path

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
        if self._removals:
            self._flush_removals()
        self._report(dt)
        if self.self_test and not self._quit_requested:
            print(SELF_TEST_OK, flush=True)
            self._quit_requested = True
        if self._quit_requested:
            self.quit()

    def status(self) -> dict:
        """État du jeu pour l'éditeur qui l'a lancé : ``{"scene": fichier
        relatif au projet}``, complété par chaque manager (``"ai"`` : état des
        IA, ``"logic"`` : nœuds des graphes qui viennent de s'exécuter…)."""
        status: dict = {"scene": ""}
        if self.scene_path is not None:
            try:
                status["scene"] = Path(self.scene_path).resolve().relative_to(
                    Path(self.project.root).resolve()).as_posix()
            except ValueError:
                status["scene"] = Path(self.scene_path).as_posix()
        for manager in self._managers:
            status.update(manager.status())
        return status

    def _report(self, dt: float) -> None:
        """Écrit :meth:`status` dans le fichier d'état de l'éditeur
        (:attr:`status_file`), s'il a changé, au plus toutes les
        :data:`STATUS_INTERVAL` secondes."""
        if self.status_file is None:
            return
        self._status_clock -= dt
        if self._status_clock > 0.0:
            return
        self._status_clock = STATUS_INTERVAL
        status = self.status()
        if status == self._reported:
            return
        self._reported = status
        try:
            tmp = Path(f"{self.status_file}.tmp")
            tmp.write_text(json.dumps(status, ensure_ascii=False), encoding="utf-8")
            os.replace(tmp, self.status_file)       # l'éditeur ne lit jamais un fichier à moitié écrit
        except OSError as e:
            log.debug("État du jeu non écrit (%s) : %s", self.status_file, e)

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
