"""SpawnManager : entités qui apparaissent pendant le jeu, d'après un modèle.

Un **modèle d'entité** (``prefabs/<nom>.entity``, voir
:mod:`orvyx.core.prefab`) est une entité enregistrée seule, avec ses
composants et ses sous-entités. Pendant le jeu, on en fait apparaître des
copies :

- avec :meth:`SpawnManager.spawn` (scripts) ou l'action ``spawn`` ;
- avec un **Générateur** : une entité avec un composant ``Spawner`` fait
  apparaître ``count`` copies du modèle ``prefab`` à sa place (dispersées au
  hasard de ``spread`` pixels), une toutes les ``interval`` secondes, la
  première ``delay`` secondes après son départ. Il part (``start``) avec la
  scène (``auto``), quand il arrive à l'écran (``screen``), ou seulement avec
  l'action ``spawner`` (``actions``). ``alive`` limite le nombre de copies
  présentes en même temps (le générateur attend qu'une disparaisse) ;
  ``count`` à 0 : sans fin. Quand il a tout fait apparaître et que toutes
  ses copies ont quitté le jeu, ses actions ``on_done`` s'exécutent.

Chaque copie entre dans le jeu comme une entité de la scène (voir
:meth:`~orvyx.runtime.engine.Engine.add_entity`) : image, corps, IA, vie,
tir, plateforme mobile, scripts… Elle n'est pas enregistrée dans le fichier
de la scène.

Publie ``"entity.spawned"`` (copie, générateur ou ``None``) et
``"spawner.done"`` (générateur).
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass, field
from pathlib import Path

from orvyx.core import prefab as prefab_format
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Départs possibles d'un générateur.
STARTS = ("auto", "screen", "actions")
#: Un générateur « à l'écran » part quand il est à moins de ces pixels de la vue.
SCREEN_MARGIN = 16.0


def setting(entity: EntityData, key: str):
    """Réglage ``key`` du ``Spawner`` de ``entity`` (sa valeur par défaut s'il manque)."""
    component = entity.get_component("Spawner")
    props = component.props if component is not None else {}
    if key in props:
        return props[key]
    return next((f["default"] for f in ComponentData.REGISTRY.get("Spawner", [])
                 if f["key"] == key), None)


@dataclass
class Spawner:
    """Un générateur en jeu.

    Attributes:
        entity: l'entité qui porte le ``Spawner``.
        running: il fait apparaître ses copies.
        timer: secondes avant la prochaine copie.
        made: copies déjà faites.
        alive: uid des copies encore en jeu.
        done: tout est fait et toutes ses copies sont parties (``on_done`` lancé).
    """

    entity: EntityData
    running: bool = False
    timer: float = 0.0
    made: int = 0
    alive: set[str] = field(default_factory=set)
    done: bool = False

    @property
    def count(self) -> int:
        """Nombre de copies à faire (0 : sans fin)."""
        return max(0, int(setting(self.entity, "count") or 0))

    @property
    def finished(self) -> bool:
        """Toutes les copies sont faites."""
        return self.count > 0 and self.made >= self.count


class SpawnManager(Manager):
    """Modèles d'entités et générateurs (``engine.spawns``)."""

    name = "spawns"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.spawners: dict[str, Spawner] = {}
        #: Modèles lus : chemin réel → (date du fichier, entité).
        self._templates: dict[Path, tuple[int, EntityData]] = {}
        #: Copie → uid de son générateur.
        self._owner: dict[str, str] = {}
        self.rng = random.Random()

    def setup(self) -> None:
        """Suit les scènes et les entités qui entrent ou quittent le jeu."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.added", self._add)
        events.subscribe("entity.removed", self._on_removed)

    # --- API --------------------------------------------------------------

    def template(self, path: str) -> EntityData | None:
        """Modèle ``path`` (relatif au projet), relu si son fichier a changé ;
        ``None`` s'il est introuvable ou illisible (journal)."""
        resources = getattr(self.engine, "resources", None)
        real = resources.resolve(path) if resources is not None else Path(path)
        try:
            stamp = real.stat().st_mtime_ns
        except OSError:
            log.warning("Modèle d'entité introuvable : %s", path)
            return None
        cached = self._templates.get(real)
        if cached is None or cached[0] != stamp:
            try:
                cached = self._templates[real] = (stamp, prefab_format.load(real))
            except (OSError, ValueError) as e:
                log.warning("Modèle d'entité illisible %s : %s", path, e)
                return None
        return cached[1]

    def spawn(self, path: str, x: float, y: float, *, name: str = "",
              spawner: EntityData | None = None) -> EntityData | None:
        """Fait apparaître une copie du modèle ``path`` en ``(x, y)``.

        Args:
            path: le modèle, relatif au projet (``prefabs/gobelin.entity``).
            x: position dans le monde.
            y: position (y vers le bas).
            name: nom de la copie (par défaut celui du modèle).
            spawner: le générateur qui la fait apparaître (pour ``on_done``).

        Returns:
            La copie entrée en jeu, ou ``None`` (modèle introuvable, pas de scène).
        """
        template = self.template(path)
        if template is None:
            return None
        entity = prefab_format.instantiate(template, x, y, name)
        if spawner is not None:
            self._owner[entity.uid] = spawner.uid
            gen = self.spawners.get(spawner.uid)
            if gen is not None:
                gen.alive.add(entity.uid)
        if not self.engine.add_entity(entity):
            self._owner.pop(entity.uid, None)
            return None
        self.engine.events.emit("entity.spawned", entity, spawner)
        return entity

    def start(self, entity: EntityData, *, restart: bool = False) -> bool:
        """Fait partir le générateur de ``entity`` (``restart`` : il recommence
        son compte à zéro).

        Returns:
            ``False`` si ``entity`` n'a pas de ``Spawner`` en jeu.
        """
        gen = self.spawners.get(entity.uid)
        if gen is None:
            return False
        if restart or gen.done:
            gen.made, gen.done = 0, False
        if not gen.running:
            gen.running = True
            gen.timer = max(0.0, float(setting(entity, "delay") or 0.0))
        return True

    def stop(self, entity: EntityData) -> bool:
        """Arrête le générateur de ``entity`` (ses copies restent)."""
        gen = self.spawners.get(entity.uid)
        if gen is None:
            return False
        gen.running = False
        return True

    # --- boucle -----------------------------------------------------------

    def update(self, dt: float) -> None:
        """Fait partir les générateurs à l'écran et apparaître les copies dues."""
        camera = getattr(self.engine, "camera", None)
        for gen in list(self.spawners.values()):
            entity = gen.entity
            if (not gen.running and not gen.done and gen.made == 0
                    and str(setting(entity, "start")) == "screen" and camera is not None
                    and camera.on_screen(entity.x, entity.y, SCREEN_MARGIN)):
                self.start(entity)
            if not gen.running:
                continue
            gen.timer -= dt
            interval = max(0.0, float(setting(entity, "interval") or 0.0))
            limit = max(0, int(setting(entity, "alive") or 0))
            while gen.running and gen.timer <= 0.0:
                if gen.finished:
                    gen.running = False
                    break
                if limit and len(gen.alive) >= limit:
                    gen.timer = 0.0                     # attend qu'une copie parte
                    break
                self._make(gen)
                if interval <= 0.0 and gen.count == 0:   # sans fin ni délai : une par image
                    gen.timer = 0.0
                    break
                gen.timer += interval
            self._check_done(gen)

    # --- interne ----------------------------------------------------------

    def _make(self, gen: Spawner) -> None:
        entity = gen.entity
        gen.made += 1
        spread = max(0.0, float(setting(entity, "spread") or 0.0))
        dx = self.rng.uniform(-spread, spread) if spread else 0.0
        dy = self.rng.uniform(-spread, spread) if spread else 0.0
        path = str(setting(entity, "prefab") or "")
        if not path or self.spawn(path, entity.x + dx, entity.y + dy, spawner=entity) is None:
            gen.running = False                         # rien à faire apparaître : il s'arrête
            gen.made = max(gen.made, gen.count)

    def _check_done(self, gen: Spawner) -> None:
        if gen.done or gen.running or not gen.finished or gen.alive:
            return
        gen.done = True
        self.engine.events.emit("spawner.done", gen.entity)
        actions = setting(gen.entity, "on_done")
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=gen.entity, source=f"générateur {gen.entity.name}")

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.spawners.clear()
        self._owner.clear()
        for entity in scene.all_entities():
            self._add(entity)

    def _add(self, entity: EntityData) -> None:
        if not entity.has_component("Spawner") or entity.uid in self.spawners:
            return
        self.spawners[entity.uid] = Spawner(entity)
        if str(setting(entity, "start")) == "auto":
            self.start(entity)

    def _on_removed(self, entity: EntityData) -> None:
        self.spawners.pop(entity.uid, None)
        owner = self._owner.pop(entity.uid, None)
        gen = self.spawners.get(owner) if owner is not None else None
        if gen is not None:
            gen.alive.discard(entity.uid)
            self._check_done(gen)
