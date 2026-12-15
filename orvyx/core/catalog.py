"""Ce que contient un projet, pour les listes de choix des éditeurs.

Au lieu de taper un nom de scène, de dialogue ou d'objet de carte (et de ne
voir la faute de frappe qu'en jeu), les éditeurs proposent les noms qui
existent. :func:`build` les rassemble :

- scènes, menus (ceux du moteur et ``menus/*.json``), sons, images ;
- clés de dialogue et de texte des fichiers de langue ; objets (``items/*.json``) ;
- graphes de nœuds (``logic/*.graph``) ;
- modèles d'entités (``prefabs/*.entity``) ;
- objets des cartes, par scène (zones, points, chemins de ronde) ;
- variables : celles qu'une action écrit (``set``, ``add``, ``toggle``, ou un
  script : ``self.game["x"] = …``) et celles qu'une condition lit.

:meth:`Catalog.choices` donne la liste d'une sorte de valeur,
:meth:`Catalog.known` dit si une valeur existe. Une variable qu'une condition
lit sans que rien ne l'écrive est sans doute une faute de frappe : la
condition serait toujours fausse.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field, replace
from pathlib import Path
from typing import Any

from orvyx.core import dialogue as dialogue_format
from orvyx.core import graph as graph_format
from orvyx.core import prefab as prefab_format
from orvyx.core import controls as controls_format
from orvyx.core import particles
from orvyx.core.language import LanguageDocument
from orvyx.core.project import GAME_DATA_FOLDERS, find_project_file
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, property_items
from orvyx.runtime import actions as fmt
from orvyx.runtime import brain as brain_format
from orvyx.runtime import items as items_format
from orvyx.runtime import quests as quests_format
from orvyx.runtime import menus as menu_format
from orvyx.runtime.texts import BUILTIN_TEXTS

#: Sortes de valeurs (argument ``kind`` de :meth:`Catalog.choices`).
KINDS = ("scene", "menu", "dialogue", "text", "sound", "image", "variable", "entity",
         "object", "path", "spawn", "effect", "weather", "item", "quest", "graph", "input",
         "prefab", "status")

#: Variables de partie que le moteur écrit lui-même (inventaire, monnaie).
ENGINE_VARIABLES = ("inventaire", "argent", "quetes")

#: Entités que les actions nomment toujours (l'entité elle-même, le joueur).
SPECIAL_ENTITIES = ("self", "player")
#: Météos d'une action ``weather`` ou d'une zone ``meteo`` (``none`` : l'arrêter).
WEATHERS = (*particles.WEATHER_EFFECTS, "none")

SOUND_EXTENSIONS = (".wav", ".ogg", ".mp3", ".flac")
IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".bmp", ".gif", ".webp")
#: Dossiers lus pour l'empreinte du projet (voir :func:`fingerprint`).
FOLDERS = GAME_DATA_FOLDERS

# Variables écrites ou lues par un script : self.game["x"] = …, self.state.get("x")…
_SCRIPT_WRITE = re.compile(
    r"\b(?:game|state)\s*(?:\[\s*[\"']([^\"']+)[\"']\s*\]\s*(?:=(?!=)|[-+*/]=)"
    r"|\.setdefault\(\s*[\"']([^\"']+)[\"'])")
_SCRIPT_READ = re.compile(
    r"\b(?:game|state)\s*(?:\[\s*[\"']([^\"']+)[\"']\s*\]|\.get\(\s*[\"']([^\"']+)[\"'])")


#: Un texte qui ressemble à une clé de texte (``menu.credits``) doit en être une.
KEY_PATTERN = re.compile(r"^[A-Za-z_][\w-]*(\.[\w-]+)+$")


def looks_like_key(text: str) -> bool:
    """``text`` ressemble-t-il à une clé de texte (``menu.credits``) plutôt
    qu'à un texte affiché tel quel ?"""
    return bool(KEY_PATTERN.match(str(text).strip()))


@dataclass
class Catalog:
    """Les noms d'un projet (listes triées).

    Attributes:
        scenes: fichiers de scène, relatifs au projet.
        menus: menus du moteur et du projet.
        dialogues: clés de dialogue (toutes langues).
        texts: clés de texte du projet.
        sounds: fichiers son.
        graphs: graphes de nœuds (``logic/*.graph``, relatifs au projet).
        prefabs: modèles d'entités (``prefabs/*.entity``, relatifs au projet).
        inputs: actions d'entrée du jeu (``move_up``, ``dash``…, voir
            :mod:`orvyx.core.controls`).
        images: fichiers image.
        written: variables qu'une action ou un script écrit.
        read: variables qu'une condition ou un script lit.
        scene_maps: cartes de chaque scène.
        map_objects: objets de chaque carte (noms).
        entities: entités de la scène éditée (voir :meth:`for_scene`).
        maps: cartes de la scène éditée (``None`` : toutes).
    """

    scenes: list[str] = field(default_factory=list)
    menus: list[str] = field(default_factory=lambda: list(menu_format.DEFAULT_MENUS))
    dialogues: list[str] = field(default_factory=list)
    texts: list[str] = field(default_factory=list)
    sounds: list[str] = field(default_factory=list)
    images: list[str] = field(default_factory=list)
    items: list[str] = field(default_factory=list)
    quests: list[str] = field(default_factory=list)
    graphs: list[str] = field(default_factory=list)
    prefabs: list[str] = field(default_factory=list)
    inputs: list[str] = field(default_factory=lambda: list(controls_format.DEFAULT_CONTROLS))
    written: set[str] = field(default_factory=set)
    read: set[str] = field(default_factory=set)
    scene_maps: dict[str, list[str]] = field(default_factory=dict)
    map_objects: dict[str, list[str]] = field(default_factory=dict)
    entities: list[str] | None = None
    maps: list[str] | None = None

    @property
    def variables(self) -> list[str]:
        """Toutes les variables nommées dans le projet."""
        return sorted(self.written | self.read)

    def for_scene(self, scene: SceneDocument | None = None, path: str | None = None) -> Catalog:
        """Copie pour éditer une scène : ses entités et ses cartes (celles du
        document ouvert, même pas encore enregistré ; sinon celles de ``path``)."""
        entities = maps = None
        if scene is not None:
            entities = sorted({e.name for e in scene.all_entities() if e.name})
            maps = _maps_of(scene)
        elif path is not None:
            maps = self.scene_maps.get(path)
        return replace(self, entities=entities, maps=maps)

    def objects(self, scene: str | None = None) -> list[str]:
        """Objets des cartes de ``scene`` (par défaut : de la scène éditée,
        sinon de toutes les cartes)."""
        maps = self.scene_maps.get(scene, []) if scene is not None else (
            self.maps if self.maps is not None else list(self.map_objects))
        return sorted({name for m in maps for name in self.map_objects.get(m, [])})

    def paths(self, scene: str | None = None) -> list[str]:
        """Chemins de ronde possibles : objets, et noms communs des points
        « Ronde 1 », « Ronde 2 »… (« Ronde »)."""
        names = self.objects(scene)
        bases = set()
        for name in names:
            base, _, number = name.rpartition(" ")
            if base and number.isdigit():
                bases.add(base)
        return sorted(bases) + [n for n in names if n not in bases]

    def choices(self, kind: str, scene: str | None = None) -> list[str]:
        """Valeurs proposées pour une sorte de valeur (voir :data:`KINDS`) ;
        ``scene`` : la scène visée (point d'arrivée ``spawn``)."""
        if kind == "entity":
            return [*SPECIAL_ENTITIES, *(self.entities or [])]
        if kind in ("object", "spawn"):
            return self.objects(scene if kind == "spawn" else None)
        if kind == "path":
            return self.paths()
        if kind == "variable":
            return self.variables
        if kind == "effect":
            return sorted(particles.EFFECTS)
        if kind == "weather":
            return list(WEATHERS)
        if kind == "status":
            return list(fmt.EFFECTS)
        return list({"scene": self.scenes, "menu": self.menus, "dialogue": self.dialogues,
                     "text": self.texts, "sound": self.sounds, "image": self.images,
                     "item": self.items, "quest": self.quests,
                     "graph": self.graphs, "input": self.inputs,
                     "prefab": self.prefabs}.get(kind, []))

    def known(self, kind: str, value: Any, scene: str | None = None) -> bool | None:
        """La valeur existe-t-elle ? ``None`` : on ne peut pas le dire (entités
        sans scène éditée, sorte sans liste…). Une variable est connue si
        quelque chose l'écrit ; un point d'arrivée, s'il est dans les cartes de
        ``scene``."""
        text = str(value).strip() if value is not None else ""
        if not text:
            return True
        if kind == "variable":
            return text.lstrip("!") in self.written
        if kind == "entity":
            return None if self.entities is None else text in self.choices("entity")
        if kind == "spawn" and (scene is None or scene not in self.scene_maps):
            return None
        if kind == "text":
            return text in self.texts or any(text in t for t in BUILTIN_TEXTS.values())
        if kind == "path":
            return text in self.objects() or text in self.paths()
        if kind == "effect":
            return particles.effect_id(text) is not None
        if kind == "weather":
            return text.lower() in WEATHERS or particles.effect_id(text) in particles.WEATHER_EFFECTS
        if kind not in KINDS:
            return None
        return text in self.choices(kind, scene)


def build(root: str | Path | None) -> Catalog:
    """Catalogue du projet de ``root`` (vide sans projet)."""
    if root is None:
        return Catalog()
    root = Path(root)
    manifest = find_project_file(root)
    if manifest is None:
        return Catalog()
    catalog = Catalog()
    catalog.written.update(ENGINE_VARIABLES)
    try:
        data = json.loads(manifest.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        data = {}
    listed = [s for s in (data.get("scenes") or []) if isinstance(s, str)] \
        if isinstance(data, dict) else []
    section = data.get(controls_format.SECTION) if isinstance(data, dict) else None
    catalog.inputs = list(controls_format.resolve(section if isinstance(section, dict) else None))
    found = [_rel(root, p) for p in sorted((root / "scenes").glob("*.scene"))]
    catalog.scenes = sorted(dict.fromkeys(s for s in [*listed, *found] if (root / s).is_file()))
    menus_dir = root / "menus"
    own = [p.stem for p in sorted(menus_dir.glob("*.json"))] if menus_dir.is_dir() else []
    catalog.menus = sorted(set(menu_format.DEFAULT_MENUS) | set(own))
    assets = [p for p in sorted(root.rglob("*")) if p.is_file() and _in_project(root, p)]
    catalog.sounds = [_rel(root, p) for p in assets if p.suffix.lower() in SOUND_EXTENSIONS]
    catalog.images = [_rel(root, p) for p in assets if p.suffix.lower() in IMAGE_EXTENSIONS]
    quests_dir = root / quests_format.FOLDER
    catalog.quests = [p.stem for p in sorted(quests_dir.glob("*.json"))] \
        if quests_dir.is_dir() else []
    items_dir = root / items_format.FOLDER
    catalog.items = [p.stem for p in sorted(items_dir.glob("*.json"))] if items_dir.is_dir() else []
    for path in sorted(items_dir.glob("*.json")) if items_dir.is_dir() else ():
        try:
            _actions(items_format.read(path.read_text(encoding="utf-8")).get("use"), catalog)
        except (OSError, ValueError):
            pass

    prefab_dir = root / prefab_format.FOLDER
    catalog.prefabs = [_rel(root, p) for p in sorted(prefab_dir.rglob(f"*{prefab_format.EXTENSION}"))] \
        if prefab_dir.is_dir() else []

    logic_dir = root / graph_format.FOLDER
    graph_files = sorted(logic_dir.rglob(f"*{graph_format.EXTENSION}")) if logic_dir.is_dir() else []
    catalog.graphs = [_rel(root, p) for p in graph_files]
    for path in graph_files:
        try:
            graph = graph_format.read(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for actions in graph_format.translate(graph).values():
            _actions(actions, catalog)

    languages = _languages(root)
    if languages is not None:
        catalog.dialogues = sorted(languages.dialogue_keys())
        catalog.texts = sorted(languages.text_keys())
        for key in catalog.dialogues:
            for actions, condition in dialogue_format.parts(languages.structure(key)):
                _actions(actions, catalog)
                _condition(condition, catalog.read)

    maps: set[str] = set()
    for scene in catalog.scenes:
        doc = _scene(root / scene)
        if doc is None:
            continue
        catalog.scene_maps[scene] = _maps_of(doc)
        maps.update(catalog.scene_maps[scene])
        for entity in doc.all_entities():
            health = entity.get_component("Health")
            if health is not None:
                _actions(health.props.get("on_death"), catalog)
            brain = entity.get_component("Brain")
            if brain is not None:
                for state in brain_format.states(brain.props):
                    _actions(state.get("enter"), catalog)
                    _actions(state.get("exit"), catalog)
                    for transition in brain_format.transitions(state):
                        _condition(transition.get("when"), catalog.read)
    tilemaps = (data.get("assets") or {}).get("tilemaps") if isinstance(data, dict) else None
    maps.update(m for m in tilemaps or [] if isinstance(m, str))
    for name in sorted(maps):
        document = _map(root / name)
        if document is None:
            continue
        objects = []
        for layer in document.layers:
            if isinstance(layer, ObjectLayer):
                for obj in layer.objects:
                    if obj.name:
                        objects.append(obj.name)
                    for key, value in property_items(obj.properties):
                        if key in ("action", "actions", "action_sortie", "exit_action"):
                            try:
                                _actions(fmt.parse(value), catalog)
                            except ValueError:
                                pass
        catalog.map_objects[name] = sorted(set(objects))

    for path in sorted(menus_dir.glob("*.json")) if menus_dir.is_dir() else ():
        try:
            menu = menu_format.read(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        for element in menu.get("elements") or []:
            if isinstance(element, dict):
                _actions(element.get("action"), catalog)
                _condition(element.get("if"), catalog.read)

    scripts = root / "scripts"
    for path in sorted(scripts.rglob("*.py")) if scripts.is_dir() else ():
        try:
            source = path.read_text(encoding="utf-8")
        except OSError:
            continue
        catalog.written.update(a or b for a, b in _SCRIPT_WRITE.findall(source))
        catalog.read.update(a or b for a, b in _SCRIPT_READ.findall(source))
    return catalog


def fingerprint(root: str | Path | None) -> tuple:
    """Empreinte des fichiers du projet (noms, dates, tailles) : elle change
    quand un fichier dont le catalogue dépend change."""
    if root is None:
        return ()
    root = Path(root)
    items = []
    for path in sorted(root.glob("*.orvyx")):
        items.append(_stamp(root, path))
    for folder in FOLDERS:
        base = root / folder
        if base.is_dir():
            items.extend(_stamp(root, p) for p in sorted(base.rglob("*")) if p.is_file())
    return tuple(items)


# --- outils ---------------------------------------------------------------------------

def _stamp(root: Path, path: Path) -> tuple:
    try:
        stat = path.stat()
    except OSError:
        return (_rel(root, path), 0, 0)
    return (_rel(root, path), stat.st_mtime_ns, stat.st_size)


def _rel(root: Path, path: Path) -> str:
    try:
        return path.relative_to(root).as_posix()
    except ValueError:
        return path.as_posix()


def _in_project(root: Path, path: Path) -> bool:
    """Fichier du jeu (pas les dossiers de construction ni cachés)."""
    parts = path.relative_to(root).parts
    return not any(p.startswith(".") or p in ("build", "dist", "__pycache__") for p in parts)


def _languages(root: Path) -> LanguageDocument | None:
    try:
        return LanguageDocument.load(root)
    except (OSError, ValueError):
        return None


def _scene(path: Path) -> SceneDocument | None:
    try:
        return SceneDocument.load(path)
    except Exception:  # noqa: BLE001 — scène abîmée : la vérification du projet le dit
        return None


def _map(path: Path) -> TilemapDocument | None:
    if not path.is_file():
        return None
    try:
        return TilemapDocument.load_file(path)
    except Exception:  # noqa: BLE001
        return None


def _maps_of(scene: SceneDocument) -> list[str]:
    maps = []
    for entity in scene.all_entities():
        tilemap = entity.get_component("TilemapRenderer")
        asset = str(tilemap.props.get("asset") or "") if tilemap is not None else ""
        if asset:
            maps.append(asset)
    return maps


def _actions(actions: Any, catalog: Catalog) -> None:
    """Variables écrites ou lues par des actions."""
    for action in fmt.as_list(actions):
        if not isinstance(action, dict):
            continue
        if action.get("action") in ("set", "add", "toggle") and isinstance(action.get("var"), str):
            catalog.written.add(action["var"])
        _condition(action.get("if"), catalog.read)
        _actions(action.get("then"), catalog)
        _actions(action.get("else"), catalog)


def _condition(condition: Any, read: set[str]) -> None:
    """Variables lues par une condition."""
    if isinstance(condition, str):
        if condition.lstrip("!"):
            read.add(condition.lstrip("!"))
    elif isinstance(condition, list):
        for c in condition:
            _condition(c, read)
    elif isinstance(condition, dict):
        for key in ("not", "all", "any"):
            if key in condition:
                _condition(condition[key], read)
        if "if" in condition:
            _condition(condition["if"], read)
