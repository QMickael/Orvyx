"""ScriptManager : exécute les scripts du jeu (composant ``Script``).

Chaque entité dont le composant ``Script`` donne un fichier ``.py`` du projet
reçoit une instance de la classe :class:`~orvyx.runtime.script.Behaviour`
définie dans ce fichier (la variable ``BEHAVIOUR`` du module la désigne s'il
en définit plusieurs). Le dossier du script est ajouté au chemin d'import :
un script peut importer ses voisins (``from outils import ...``).

Le module est lu une fois par partie ; ses variables globales durent donc
jusqu'à la fin du jeu. Une erreur dans un script est écrite dans le journal
(avec le fichier et la ligne) et arrête ce comportement seulement.

**Rechargement à chaud** (hors jeu exporté) : les fichiers ``.py`` des
dossiers de scripts sont surveillés. Quand l'un d'eux change, les scripts de
ce dossier sont relus et leurs comportements remplacés sur place : les
attributs de l'instance et ``self.state`` sont gardés, ``start()`` n'est pas
rappelé (``on_reload()`` l'est). Un script arrêté par une erreur reprend avec
la version corrigée. Si la nouvelle version a une erreur, l'ancienne continue
et l'erreur est écrite dans le journal.
"""

from __future__ import annotations

import hashlib
import importlib.util
import inspect
import json
import logging
import sys
from pathlib import Path
from types import ModuleType

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.paths import is_frozen
from orvyx.runtime.script import Behaviour

log = logging.getLogger(__name__)

#: Intervalle de surveillance des fichiers de scripts (secondes).
WATCH_INTERVAL = 0.5

#: Mémoire d'entité qui note son retrait pour de bon (voir
#: :meth:`Engine.remove_entity <orvyx.runtime.engine.Engine.remove_entity>`).
REMOVED = "_removed"


class ScriptManager(Manager):
    """Comportements de la scène.

    Événements : écoute ``"scene.loaded"``, ``"trigger.enter"`` /
    ``"trigger.exit"``, ``"collision.begin"``, ``"dialog.ended"`` et
    ``"game.new"`` (oublie la mémoire des scripts). Publie
    ``"script.reloaded"`` (fichier) après un rechargement à chaud réussi.

    Attributes:
        behaviours: comportements de la scène courante.
        game: mémoire de la partie, partagée par les scripts.
        watch: surveiller les fichiers pour les recharger à chaud
            (désactivé dans un jeu exporté).
    """

    name = "scripts"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.behaviours: list[Behaviour] = []
        self.game: dict = {}
        self._states: dict[tuple[str, str], dict] = {}
        self._modules: dict[Path, ModuleType | None] = {}
        self._paths: list[str] = []
        self._module_names: list[str] = []
        self._pending_start: list[Behaviour] = []
        self._failed: set[int] = set()
        self.watch = not is_frozen()
        self._script_of: dict[int, Path] = {}      # id(comportement) → fichier du script
        self._crashed: list[Behaviour] = []        # arrêtés par une erreur (scène courante)
        self._mtimes: dict[Path, tuple[int, int]] = {}
        self._watch_clock = 0.0

    def setup(self) -> None:
        """Écoute les scènes, les zones, les collisions et les dialogues."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("trigger.enter", lambda zone, other: self._zone("on_zone_enter", zone, other))
        events.subscribe("trigger.exit", lambda zone, other: self._zone("on_zone_exit", zone, other))
        events.subscribe("collision.begin", self._on_collision)
        events.subscribe("dialog.ended", self._on_dialog_ended)
        events.subscribe("game.new", self.reset_memory)
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("entity.added", self._add)
        events.subscribe("entity.gone", lambda e: self.state_of(e).__setitem__(REMOVED, True))

    def update(self, dt: float) -> None:
        """Recharge les scripts modifiés, démarre les nouveaux comportements,
        puis les fait avancer."""
        if self.watch:
            self._watch_clock += dt
            if self._watch_clock >= WATCH_INTERVAL:
                self._watch_clock = 0.0
                self.reload_changed()
        pending, self._pending_start = self._pending_start, []
        for behaviour in pending:
            self._call(behaviour, "start")
        for behaviour in list(self.behaviours):
            self._call(behaviour, "update", dt)

    def shutdown(self) -> None:
        """Arrête les comportements, oublie les modules (scripts et voisins
        importés), rend le chemin d'import."""
        self._stop_all()
        folders = tuple(str(Path(p)) + "/" for p in self._paths)
        for name, module in list(sys.modules.items()):
            file = getattr(module, "__file__", None) or ""
            if folders and str(Path(file)).startswith(folders) if file else False:
                sys.modules.pop(name, None)
        for path in self._paths:
            if path in sys.path:
                sys.path.remove(path)
        self._paths.clear()
        for name in self._module_names:
            sys.modules.pop(name, None)
        self._module_names.clear()
        self._modules.clear()
        self._mtimes.clear()

    # --- API --------------------------------------------------------------

    def of(self, entity: EntityData) -> list[Behaviour]:
        """Comportements de ``entity``."""
        return [b for b in self.behaviours if b.entity is entity]

    def handles(self, entity: EntityData, method: str) -> bool:
        """Un comportement de ``entity`` redéfinit-il ``method`` (``"on_interact"``…) ?"""
        return any(self._overrides(b, method) for b in self.of(entity))

    def interact(self, entity: EntityData, player: EntityData) -> bool:
        """Le joueur agit sur ``entity`` : appelle ``on_interact`` de ses scripts.

        Returns:
            ``True`` si un script s'en est occupé.
        """
        handled = False
        for behaviour in self.of(entity):
            if self._overrides(behaviour, "on_interact"):
                handled = bool(self._call(behaviour, "on_interact", player)) or handled
        return handled

    def state_of(self, entity: EntityData) -> dict:
        """Mémoire de ``entity`` dans la scène courante (gardée d'une visite à l'autre)."""
        scene = str(self.engine.scene_path or "")
        return self._states.setdefault((scene, entity.uid), {})

    def existing_state(self, entity: EntityData) -> dict | None:
        """Mémoire de ``entity`` dans la scène courante, sans la créer (``None`` : vide)."""
        return self._states.get((str(self.engine.scene_path or ""), entity.uid))

    def reset_memory(self) -> None:
        """Oublie la mémoire des scripts (nouvelle partie)."""
        self.game.clear()
        self._states.clear()

    def export_memory(self) -> dict:
        """Mémoire des scripts à sauvegarder : ``{"game": …, "entities": […]}``.

        Les scènes y sont nommées par leur chemin dans le projet. Une valeur
        qui ne s'écrit pas en JSON (objet Python, entité…) est laissée de
        côté, avec un avertissement dans le journal.
        """
        root = Path(self.engine.project.root)
        entities = []
        for (scene, uid), state in self._states.items():
            if not state:
                continue
            entities.append({"scene": _relative(scene, root), "uid": uid,
                             "state": _json_only(state, f"{scene} / {uid}")})
        return {"game": _json_only(self.game, "self.game"), "entities": entities}

    def import_memory(self, data: dict) -> None:
        """Remplace la mémoire des scripts par celle d'une sauvegarde
        (format de :meth:`export_memory`)."""
        self.reset_memory()
        root = Path(self.engine.project.root)
        game = data.get("game")
        if isinstance(game, dict):
            self.game.update(game)
        for item in data.get("entities") or []:
            if not isinstance(item, dict) or not isinstance(item.get("state"), dict):
                continue
            scene = str(root / str(item.get("scene", "")))
            self._states[(scene, str(item.get("uid", "")))] = dict(item["state"])

    def load(self, path: str | Path) -> type[Behaviour] | None:
        """Classe de comportement du script ``path`` (``None`` : illisible ou sans Behaviour)."""
        real = self.engine.resources.resolve(path)
        if real not in self._modules:
            self._modules[real] = self._import(real)
        module = self._modules[real]
        return _behaviour_class(module) if module is not None else None

    def reload_changed(self) -> list[Path]:
        """Recharge les scripts dont un fichier ``.py`` du dossier a changé.

        Returns:
            Les scripts relus sans erreur.
        """
        changed_folders = {path.parent for path in self._watched_files()
                           if self._mtimes.get(path) != _stamp(path)}
        reloaded: list[Path] = []
        for folder in sorted(changed_folders):
            reloaded += self.reload_folder(folder)
        return reloaded

    def reload_folder(self, folder: Path) -> list[Path]:
        """Relit les scripts du dossier ``folder`` (et oublie leurs modules
        voisins, relus à leur tour), puis remplace leurs comportements.

        Returns:
            Les scripts relus sans erreur.
        """
        folder = Path(folder)
        for path in folder.glob("*.py"):
            self._mtimes[path] = _stamp(path)
        script_names = set(self._module_names)
        prefix = str(folder) + "/"
        for name, module in list(sys.modules.items()):
            file = getattr(module, "__file__", None)
            if file and name not in script_names and str(Path(file)).startswith(prefix):
                sys.modules.pop(name, None)
        reloaded = []
        for path in [p for p in self._modules if p.parent == folder]:
            module = self._import(path, keep=self._modules[path])
            if module is None or module is self._modules[path]:
                continue
            self._modules[path] = module
            reloaded.append(path)
        for path in reloaded:
            self._replace_behaviours(path)
            log.info("Script rechargé : %s", path)
            self.engine.events.emit("script.reloaded", path)
        return reloaded

    # --- interne ----------------------------------------------------------

    def _watched_files(self) -> list[Path]:
        files = set(self._modules)
        for folder in self._paths:
            files.update(Path(folder).glob("*.py"))
        return sorted(files)

    def _replace_behaviours(self, path: Path) -> None:
        """Remplace les comportements du script ``path`` par la nouvelle classe."""
        cls = self.load(path)
        if cls is None:
            return
        old_ones = {id(b): b for b in self.behaviours + self._crashed
                    if self._script_of.get(id(b)) == path}
        scene = self.engine.scene
        if scene is None:
            return
        for entity in scene.all_entities():
            for component in entity.components:
                if (component.type_id != "Script" or not component.props.get("path")
                        or self.engine.resources.resolve(component.props["path"]) != path):
                    continue
                old = next((b for b in old_ones.values() if b.entity is entity), None)
                new = self._create(cls, entity, path, start=old is None)
                if new is None or old is None:
                    continue
                del old_ones[id(old)]
                kept = {k: v for k, v in vars(old).items() if k not in ("engine", "entity")}
                vars(new).update(kept)
                self._forget(old)
                if old in self._pending_start:
                    self._pending_start[self._pending_start.index(old)] = new
                if old in self.behaviours:
                    self.behaviours[self.behaviours.index(old)] = new
                else:                                   # arrêté par une erreur : reprend
                    self.behaviours.append(new)
                self._call(new, "on_reload")

    def _create(self, cls: type[Behaviour], entity: EntityData, path: Path, *,
                start: bool = True) -> Behaviour | None:
        try:
            behaviour = cls(self.engine, entity)
        except Exception:  # noqa: BLE001
            log.exception("Impossible de créer %s pour « %s »", cls.__name__, entity.name)
            return None
        self._script_of[id(behaviour)] = path
        if start:
            self.behaviours.append(behaviour)
            self._pending_start.append(behaviour)
        return behaviour

    def _forget(self, behaviour: Behaviour) -> None:
        self._script_of.pop(id(behaviour), None)
        self._failed.discard(id(behaviour))
        if behaviour in self._crashed:
            self._crashed.remove(behaviour)

    def _import(self, path: Path, keep: ModuleType | None = None) -> ModuleType | None:
        """Importe le script ``path`` ; ``keep`` : version actuelle, gardée si
        la nouvelle a une erreur (rechargement à chaud)."""
        if not path.is_file():
            log.warning("Script introuvable : %s", path)
            return keep
        folder = str(path.parent)
        if folder not in sys.path:
            sys.path.insert(0, folder)
            self._paths.append(folder)
        for neighbour in path.parent.glob("*.py"):
            self._mtimes.setdefault(neighbour, _stamp(neighbour))
        digest = hashlib.sha1(str(path).encode()).hexdigest()[:8]
        name = f"orvyx_script_{path.stem}_{digest}"
        try:
            spec = importlib.util.spec_from_file_location(name, path)
            module = importlib.util.module_from_spec(spec)
            sys.modules[name] = module
            if name not in self._module_names:
                self._module_names.append(name)
            spec.loader.exec_module(module)
        except Exception:  # noqa: BLE001 — un script cassé ne doit pas arrêter le jeu
            if keep is not None:
                sys.modules[name] = keep
                log.exception("Erreur dans le script %s : l'ancienne version continue", path)
            else:
                sys.modules.pop(name, None)
                log.exception("Erreur dans le script %s", path)
            return keep
        if _behaviour_class(module) is None:
            log.warning("Le script %s ne définit pas de classe Behaviour : il n'est pas exécuté",
                        path)
        return module

    def _call(self, behaviour: Behaviour, method: str, *args):
        if id(behaviour) in self._failed:
            return None
        try:
            return getattr(behaviour, method)(*args)
        except Exception:  # noqa: BLE001
            self._failed.add(id(behaviour))
            self._crashed.append(behaviour)
            log.exception("Erreur dans %s.%s (entité « %s ») : script arrêté",
                          type(behaviour).__name__, method, behaviour.entity.name)
            if behaviour in self.behaviours:
                self.behaviours.remove(behaviour)
            return None

    @staticmethod
    def _overrides(behaviour: Behaviour, method: str) -> bool:
        return getattr(type(behaviour), method, None) is not getattr(Behaviour, method, None)

    def _stop_all(self) -> None:
        for behaviour in list(self.behaviours):
            self._call(behaviour, "stop")
        self.behaviours.clear()
        self._pending_start.clear()
        self._failed.clear()
        self._crashed.clear()
        self._script_of.clear()

    def _on_removed(self, entity: EntityData) -> None:
        """Les comportements d'une entité qui quitte le jeu s'arrêtent (sa
        mémoire, elle, reste : voir :meth:`state_of`)."""
        self.behaviours = [b for b in self.behaviours if b.entity is not entity]
        self._pending_start = [b for b in self._pending_start if b.entity is not entity]

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._stop_all()
        for entity in scene.all_entities():
            self._add(entity)

    def _add(self, entity: EntityData) -> None:
        """Crée les comportements des composants ``Script`` de ``entity`` (au
        chargement, ou une entité arrivée en cours de jeu)."""
        if any(b.entity is entity for b in self.behaviours):
            return
        for component in entity.components:
            if component.type_id != "Script" or not component.props.get("path"):
                continue
            path = self.engine.resources.resolve(component.props["path"])
            cls = self.load(path)
            if cls is not None:
                self._create(cls, entity, path)

    def _zone(self, method: str, zone, other) -> None:
        if other.entity is not None:
            for behaviour in self.of(other.entity):
                self._call(behaviour, method, zone)

    def _on_collision(self, a, b) -> None:
        for one, other in ((a, b), (b, a)):
            if one.entity is not None:
                for behaviour in self.of(one.entity):
                    self._call(behaviour, "on_collision", other)

    def _on_dialog_ended(self, key: str, entity: EntityData | None) -> None:
        if entity is not None:
            for behaviour in self.of(entity):
                self._call(behaviour, "on_dialog_end", key)


def _behaviour_class(module: ModuleType) -> type[Behaviour] | None:
    """La classe de comportement du module : ``BEHAVIOUR``, sinon la première
    classe dérivée de :class:`Behaviour` définie dans le module."""
    chosen = getattr(module, "BEHAVIOUR", None)
    if inspect.isclass(chosen) and issubclass(chosen, Behaviour):
        return chosen
    for obj in list(vars(module).values()):                  # ordre de définition
        if inspect.isclass(obj) and issubclass(obj, Behaviour) and obj is not Behaviour and obj.__module__ == module.__name__:
            return obj
    return None


def _relative(scene: str, root: Path) -> str:
    """Chemin de ``scene`` dans le projet (``scenes/village.scene``)."""
    try:
        return Path(scene).relative_to(root).as_posix()
    except ValueError:
        return Path(scene).as_posix()


def _json_only(values: dict, where: str) -> dict:
    """Copie de ``values`` sans ce qui ne s'écrit pas en JSON."""
    kept = {}
    for key, value in values.items():
        try:
            json.dumps({str(key): value})
        except (TypeError, ValueError):
            log.warning("Mémoire de script non sauvegardée (%s) : %s = %r", where, key, value)
            continue
        kept[str(key)] = value
    return kept


def _stamp(path: Path) -> tuple[int, int]:
    """Date de modification et taille de ``path`` (``(0, 0)`` s'il a disparu)."""
    try:
        st = path.stat()
    except OSError:
        return (0, 0)
    return (st.st_mtime_ns, st.st_size)
