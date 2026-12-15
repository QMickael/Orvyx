"""SaveManager : sauvegarde et reprise de la partie.

Une sauvegarde garde :

- la scène courante (son chemin dans le projet) ;
- la position du joueur et ses composants gardés d'une scène à l'autre
  (``Health``, ``Shooter`` : voir :data:`~orvyx.runtime.managers.level.CARRIED_COMPONENTS`) ;
- la mémoire des scripts : ``self.game`` et ``self.state`` de chaque entité,
  dans toutes les scènes visitées (un coffre ouvert reste ouvert) ; elle
  contient aussi l'inventaire, l'argent et le journal de quêtes, et note les
  entités retirées pour de bon (ennemis vaincus, objets ramassés), qui ne
  reviennent pas ;
- les entités de la scène courante (version 2) : position des PNJ et des
  ennemis, leur vie, l'état de leur ``Brain`` et le temps passé dedans ;
- les unités et bâtiments d'un jeu de stratégie nés en cours de partie
  (version 3, ``spawned``) : entiers, ils ne sont pas dans le fichier de la
  scène (voir :data:`KEPT_SPAWNS`) ;
- l'état des managers qui en ont un (version 3, ``managers``) : un manager
  qui définit ``export_state()`` (un dictionnaire JSON, ou ``None``) et
  ``import_state(état)`` le retrouve à la reprise, une fois la scène et ses
  entités en place (réserves, chantiers et files de formation, ordres des
  unités, IA des camps, brouillard déjà vu, vue libre).

« Sauvegarder » (menu pause) écrit ``saves/partie.json`` dans le dossier du
joueur (:attr:`Project.user_dir <orvyx.runtime.project.Project.user_dir>`),
jamais dans le projet. « Continuer » (menu titre, s'il y a une sauvegarde) la
relit. Format JSON versionné :

.. code-block:: json

    {
      "version": 3,
      "saved_at": "2026-12-03T10:15:00",
      "scene": "scenes/village.scene",
      "player": {"x": 120.0, "y": 96.0,
                 "components": {"Health": {"current": 4, "maximum": 6}}},
      "entities": [{"uid": "…", "x": 300.0, "y": 140.0,
                    "health": {"current": 2, "maximum": 3},
                    "brain": {"state": "Halte", "time": 1.5, "step": 2}}],
      "scripts": {"game": {"vu_ancien": true, "inventaire": {"potion": 1}},
                  "entities": [{"scene": "scenes/village.scene", "uid": "…",
                                "state": {"ouvert": true}}]},
      "spawned": [{"uid": "…", "name": "Villager", "components": ["…"]}],
      "managers": {"economy": {"stocks": {"1": {"food": 120}}}}
    }

Une sauvegarde des versions 1 (sans ``entities``) et 2 (sans ``spawned`` ni
``managers``) se relit : ce qu'elle ne contient pas reprend son état de
départ.

Seules les valeurs JSON (nombres, textes, listes, dictionnaires, ``True``,
``None``) de la mémoire des scripts sont sauvegardées ; un tuple revient en
liste, une clé de dictionnaire revient en texte.
"""

from __future__ import annotations

import json
import logging
import os
from datetime import datetime
from pathlib import Path

from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.level import CARRIED_COMPONENTS
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Version du format des sauvegardes (1 : sans les entités de la scène ; 2 :
#: sans les entités nées en cours de partie ni l'état des managers).
VERSION = 3
#: Composants des entités nées en cours de partie que la sauvegarde garde
#: (unités formées, bâtiments posés) ; les autres (ennemis d'une vague, tirs…)
#: reviennent avec ce qui les fait naître.
KEPT_SPAWNS = ("Unit", "Building")
#: Dossier des sauvegardes, dans le dossier du joueur.
SAVES_FOLDER = "saves"
#: Emplacement par défaut.
DEFAULT_SLOT = "partie"


class SaveError(Exception):
    """Sauvegarde illisible, d'une version inconnue, ou d'une scène disparue."""


class SaveManager(Manager):
    """Écrit et relit les sauvegardes.

    Événements : publie ``"game.saved"`` (chemin) et ``"game.loaded"``
    (données) ; la reprise publie aussi ``"game.new"`` avant de charger la
    scène (les managers oublient la partie en cours).

    Attributes:
        pending: sauvegarde à reprendre à la prochaine image.
    """

    name = "saves"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.pending: dict | None = None
        self._initial: set[str] = set()

    def setup(self) -> None:
        """Retient les entités du fichier de chaque scène chargée."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)

    def update(self, dt: float) -> None:
        """Fait la reprise demandée, au début de l'image (pendant un fondu :
        une fois l'écran couvert)."""
        transition = getattr(self.engine, "transition", None)
        if transition is not None and transition.active and not transition.covered:
            return
        if self.pending is not None:
            data, self.pending = self.pending, None
            self._restore(data)

    # --- API --------------------------------------------------------------

    def path(self, slot: str = DEFAULT_SLOT) -> Path:
        """Fichier de la sauvegarde ``slot``."""
        return self.engine.project.user_dir / SAVES_FOLDER / f"{slot}.json"

    def exists(self, slot: str = DEFAULT_SLOT) -> bool:
        """Y a-t-il une sauvegarde ``slot`` ?"""
        return self.path(slot).is_file()

    def snapshot(self) -> dict:
        """État de la partie en cours, au format des sauvegardes."""
        engine = self.engine
        data: dict = {"version": VERSION,
                      "saved_at": datetime.now().isoformat(timespec="seconds"),
                      "scene": self._scene_name()}
        player = self._player()
        if player is not None:
            data["player"] = {
                "x": player.x, "y": player.y,
                "components": {c.type_id: dict(c.props) for c in player.components
                               if c.type_id in CARRIED_COMPONENTS},
            }
        data["entities"] = self._export_entities()
        scripts = getattr(engine, "scripts", None)
        if scripts is not None:
            data["scripts"] = scripts.export_memory()
        data["spawned"] = self._export_spawned()
        data["managers"] = {}
        for manager in engine.managers:
            export = getattr(manager, "export_state", None)
            state = export() if export is not None else None
            if state is not None:
                data["managers"][manager.name] = state
        return data

    def save(self, slot: str = DEFAULT_SLOT) -> bool:
        """Sauvegarde la partie en cours (remplacement atomique du fichier).

        Returns:
            ``False`` si rien n'a pu être écrit (le jeu continue).
        """
        if self.engine.scene_path is None:
            return False
        path = self.path(slot)
        tmp = path.with_name(path.name + ".tmp")
        try:
            text = json.dumps(self.snapshot(), indent=2, ensure_ascii=False) + "\n"
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(text, encoding="utf-8")
            os.replace(tmp, path)
        except (OSError, TypeError, ValueError) as e:
            log.warning("Sauvegarde impossible (%s) : %s", path, e)
            return False
        log.info("Partie sauvegardée : %s", path)
        self.engine.events.emit("game.saved", path)
        return True

    def read(self, slot: str = DEFAULT_SLOT) -> dict:
        """Lit et vérifie la sauvegarde ``slot``.

        Raises:
            SaveError: fichier absent, illisible, d'une version plus récente,
                ou dont la scène n'existe plus dans le projet.
        """
        path = self.path(slot)
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except FileNotFoundError as e:
            raise SaveError(f"Aucune sauvegarde : {path}") from e
        except (OSError, ValueError) as e:
            raise SaveError(f"Sauvegarde illisible ({path}) : {e}") from e
        if not isinstance(data, dict) or not isinstance(data.get("scene"), str):
            raise SaveError(f"Sauvegarde mal formée : {path}")
        version = data.get("version")
        if not isinstance(version, int) or version > VERSION:
            raise SaveError(f"Sauvegarde d'une version inconnue ({version!r}) : {path}")
        if not (self.engine.project.root / data["scene"]).is_file():
            raise SaveError(f"Scène de la sauvegarde introuvable : {data['scene']}")
        return data

    def load(self, slot: str = DEFAULT_SLOT) -> bool:
        """Reprend la sauvegarde ``slot`` au début de la prochaine image.

        Returns:
            ``False`` (avec un avertissement dans le journal) si elle est
            absente ou illisible : la partie en cours continue.
        """
        try:
            self.pending = self.read(slot)
        except SaveError as e:
            log.warning("%s", e)
            return False
        return True

    def delete(self, slot: str = DEFAULT_SLOT) -> None:
        """Supprime la sauvegarde ``slot``."""
        try:
            self.path(slot).unlink(missing_ok=True)
        except OSError as e:
            log.warning("Impossible de supprimer la sauvegarde : %s", e)

    # --- interne ----------------------------------------------------------

    def _restore(self, data: dict) -> None:
        engine = self.engine
        engine.events.emit("game.new")
        scripts = getattr(engine, "scripts", None)
        if scripts is not None:
            scripts.import_memory(data.get("scripts") or {})
        level = getattr(engine, "level", None)
        if level is not None:
            if not level.change(data["scene"], carry=False):
                return
        else:
            engine.load_scene(data["scene"])
        self._restore_spawned(data.get("spawned"))
        self._restore_player(data.get("player"))
        self._restore_entities(data.get("entities"))
        self._restore_managers(data.get("managers"))
        engine.events.emit("game.loaded", data)

    def _on_scene_loaded(self, scene) -> None:
        self._initial = {e.uid for e in scene.all_entities()}

    def _export_spawned(self) -> list[dict]:
        """Unités et bâtiments nés en cours de partie (voir :data:`KEPT_SPAWNS`), entiers."""
        scene = self.engine.scene
        if scene is None:
            return []
        return [entity.to_dict() for entity in scene.entities
                if entity.uid not in self._initial
                and any(entity.has_component(c) for c in KEPT_SPAWNS)]

    def _restore_spawned(self, saved) -> None:
        """Fait revenir les unités et bâtiments nés en cours de partie."""
        if not isinstance(saved, list):
            return
        from orvyx.core.scene import EntityData

        for item in saved:
            if not isinstance(item, dict):
                continue
            try:
                entity = EntityData.from_dict(item)
            except (KeyError, TypeError, ValueError) as e:
                log.warning("Entité de la sauvegarde illisible : %s", e)
                continue
            self.engine.add_entity(entity)

    def _restore_managers(self, saved) -> None:
        """Rend leur état aux managers (dans l'ordre de mise à jour)."""
        if not isinstance(saved, dict):
            return
        for manager in self.engine.managers:
            state = saved.get(manager.name)
            restore = getattr(manager, "import_state", None)
            if restore is None or not isinstance(state, dict):
                continue
            try:
                restore(state)
            except (KeyError, TypeError, ValueError) as e:
                log.warning("État de « %s » illisible dans la sauvegarde : %s", manager.name, e)

    def _export_entities(self) -> list[dict]:
        """PNJ, ennemis et entités qui ont une vie ou un ``Brain`` (hors joueur et
        ses sous-entités) : position, vie, état de l'IA."""
        scene = self.engine.scene
        if scene is None:
            return []
        player = self._player()
        skip = {e.uid for e in player.all_entities()} if player is not None else set()
        ai = getattr(self.engine, "ai", None)
        found = []
        for entity in scene.all_entities():
            health = entity.get_component("Health")
            if entity.uid in skip or not (roles.is_actor(entity) or health is not None):
                continue
            item: dict = {"uid": entity.uid, "x": entity.x, "y": entity.y}
            if health is not None:
                item["health"] = {k: health.props[k] for k in ("current", "maximum")
                                  if k in health.props}
            brain = ai.export_brain(entity) if ai is not None else None
            if brain is not None:
                item["brain"] = brain
            found.append(item)
        return found

    def _restore_entities(self, saved) -> None:
        """Remet les entités de la scène comme elles étaient (voir
        :meth:`_export_entities`) ; une entité absente de la scène est ignorée."""
        scene = self.engine.scene
        if scene is None or not isinstance(saved, list):
            return
        ai = getattr(self.engine, "ai", None)
        for item in saved:
            if not isinstance(item, dict):
                continue
            entity = scene.find_entity(str(item.get("uid", "")))
            if entity is None:
                continue
            try:
                x, y = float(item["x"]), float(item["y"])
            except (KeyError, TypeError, ValueError):
                pass
            else:
                translate(entity, x - entity.x, y - entity.y)
            health = entity.get_component("Health")
            if health is not None and isinstance(item.get("health"), dict):
                health.props.update({k: v for k, v in item["health"].items()
                                     if k in ("current", "maximum") and isinstance(v, int)})
            if ai is not None and isinstance(item.get("brain"), dict):
                ai.import_brain(entity, item["brain"])

    def _restore_player(self, saved) -> None:
        player = self._player()
        if player is None or not isinstance(saved, dict):
            return
        try:
            x, y = float(saved["x"]), float(saved["y"])
        except (KeyError, TypeError, ValueError):
            log.warning("Position du joueur absente de la sauvegarde")
        else:
            translate(player, x - player.x, y - player.y)
        components = saved.get("components")
        if isinstance(components, dict):
            for component in player.components:
                props = components.get(component.type_id)
                if component.type_id in CARRIED_COMPONENTS and isinstance(props, dict):
                    component.props.update(props)

    def _scene_name(self) -> str:
        scene = Path(self.engine.scene_path)
        try:
            return scene.relative_to(self.engine.project.root).as_posix()
        except ValueError:
            return scene.as_posix()

    def _player(self):
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        return actor.entity if actor is not None else None
