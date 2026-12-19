"""Vérification d'un projet : les références cassées, avant de lancer le jeu.

Une faute de frappe dans un nom de scène, de dialogue ou d'objet de carte ne
se voit d'habitude qu'en jeu, au moment où elle sert. :func:`check_project`
parcourt tout le projet et rend la liste des problèmes :

- manifeste : scènes, images, sons et police qui n'existent pas ;
- scènes : fichiers d'un composant absents (image, carte, son, script),
  dialogue inconnu, effet de particules inconnu, zone d'errance ou chemin de
  ronde introuvables dans les cartes de la scène, états d'IA invalides ou
  jamais atteints, actions et conditions des états ;
- cartes : images des tilesets ; propriétés des objets (porte vers une scène
  absente, point d'arrivée introuvable, dialogue, particules, météo,
  actions) ;
- langues : fichier illisible, dialogues invalides (``goto`` vers un dialogue
  inconnu, actions…), branches jamais atteintes, traductions manquantes ;
- menus (``menus/*.json``) : format, images, actions, textes ;
- objets (``items/*.json``) : format, icône, textes, actions ``use`` ;
- quêtes (``quests/*.json``) : format, textes ;
- commandes (section ``input`` du manifeste) : touche, bouton ou axe inconnus,
  touche liée à plusieurs actions du jeu ;
- graphes (``logic/*.graph``) : format, nœuds invalides, liens, boucles,
  nœuds jamais exécutés, action d'entrée inconnue (``pressed:dash``), puis ce
  que nomment leurs actions et conditions ; graphe d'une entité (composant
  ``Logic``) ou d'une zone (propriété ``graphe``) absent, ou dont les
  événements ne servent pas là (zone inconnue, zone sans ``enter`` / ``exit``) ;
- scripts (``scripts/*.py``) : erreurs de syntaxe, action d'entrée inconnue
  (``self.pressed("dash")`` sans action ``dash``).

Les actions et conditions (voir :mod:`orvyx.runtime.actions`) sont vérifiées
deux fois : leur format, puis ce qu'elles nomment (scène, son, dialogue,
menu, entité, objet de carte).

Chaque problème dit où il est (:class:`Problem`) : l'éditeur ouvre le bon
fichier au bon endroit, ``orvyx check`` l'écrit dans le terminal.
"""

from __future__ import annotations

import json
import re
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from orvyx.core import controls as controls_format
from orvyx.core.transitions import STYLES, transition_style
from orvyx.core import dialogue as dialogue_format
from orvyx.core import graph as graph_format
from orvyx.core import particles
from orvyx.core import prefab as prefab_format
from orvyx.core.catalog import looks_like_key
from orvyx.core.language import LANG_FOLDER, LanguageDocument
from orvyx.core.project import find_project_file
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, property_items
from orvyx.runtime import actions as fmt
from orvyx.runtime import brain as brain_format
from orvyx.runtime import items as items_format
from orvyx.runtime import quests as quests_format
from orvyx.runtime import menus as menu_format
from orvyx.runtime import roles
from orvyx.runtime.texts import BUILTIN_TEXTS

#: Gravité d'un problème : le jeu se trompera (erreur), ou c'est sans doute un
#: oubli (avertissement : traduction manquante, état jamais atteint…).
ERROR, WARNING = "error", "warning"
#: Orientations de carte Tiled que le moteur dessine (« hexagonal » : plus tard).
SUPPORTED_ORIENTATIONS = ("orthogonal", "isometric", "staggered")

# Propriétés des objets de carte lues par le moteur (voir les managers).
TARGET_KEYS = ("cible", "target", "scene")
SPAWN_KEYS = ("arrivee", "arrivée", "spawn")
#: Fondu d'une porte (voir orvyx.runtime.managers.level).
FADE_KEYS = ("transition",)
FADE_COLOR_KEYS = ("couleur_transition", "transition_color")
FADE_STYLE_KEYS = ("style_transition", "transition_style")
_COLOR = re.compile(r"^#?[0-9A-Fa-f]{6}$")
DIALOGUE_KEYS = ("dialogue",)
PARTICLE_KEYS = ("particules", "particles")
WEATHER_KEYS = ("meteo", "météo", "weather")
WEATHER_NONE = ("", "aucune", "aucun", "none", "stop", "rien", "beau", "clair")
ACTION_KEYS = ("action", "actions", "action_sortie", "exit_action")
#: Graphe d'une zone (voir orvyx.runtime.managers.logic).
GRAPH_KEYS = ("graphe", "graph")

#: Entités que les actions nomment sans qu'elles soient dans la scène.
SPECIAL_ENTITIES = ("", "self", "player", "joueur")

MENU_FOLDER = "menus"
SCRIPT_FOLDER = "scripts"

# Action d'entrée lue par un script : self.pressed("dash"), input.is_down("dash")…
_INPUT_CALL = re.compile(r"\b(?:pressed|held|is_down)\(\s*[\"']([A-Za-z][A-Za-z0-9_]*)[\"']\s*\)")



@dataclass(frozen=True)
class Problem:
    """Un problème du projet.

    Attributes:
        severity: :data:`ERROR` ou :data:`WARNING`.
        file: fichier concerné, relatif au projet (``scenes/village.scene``).
        where: endroit dans le fichier, lisible (« entité « Garde du pont » »).
        message: ce qui ne va pas.
        ref: endroit pour l'éditeur : ``("entity", uid[, état])``,
            ``("object", calque, id)``, ``("dialogue", clé)``, ``("text", clé)``,
            ``("element", index)``, ``("line", numéro)``, ``("node", id)`` ;
            vide : le fichier.
    """

    severity: str
    file: str
    where: str
    message: str
    ref: tuple = field(default=())

    @property
    def is_error(self) -> bool:
        """Est-ce une erreur (et non un avertissement) ?"""
        return self.severity == ERROR

    def __str__(self) -> str:
        where = f" ({self.where})" if self.where else ""
        label = "erreur" if self.is_error else "avertissement"
        return f"{self.file}{where} : {label} : {self.message}"


@dataclass
class _Context:
    """Ce que les actions d'un endroit peuvent nommer : entités et objets de carte
    (``None`` : inconnu, on ne vérifie pas)."""

    entities: set[str] | None = None
    objects: set[str] | None = None


def check_project(root: str | Path) -> list[Problem]:
    """Problèmes du projet de ``root`` : les erreurs d'abord, puis par fichier.

    Raises:
        FileNotFoundError: pas de manifeste ``.orvyx`` dans ``root``.
    """
    return _Checker(Path(root)).run()


def count(problems: Iterable[Problem]) -> tuple[int, int]:
    """Nombre d'erreurs et d'avertissements."""
    problems = list(problems)
    errors = sum(1 for p in problems if p.is_error)
    return errors, len(problems) - errors


def map_objects(document: TilemapDocument) -> set[str]:
    """Noms des objets d'une carte (calques d'objets)."""
    return {obj.name for layer in document.layers if isinstance(layer, ObjectLayer)
            for obj in layer.objects if obj.name}


def has_path(objects: set[str], name: str) -> bool:
    """Le chemin de ronde ``name`` existe-t-il : un objet de ce nom, ou des
    points « nom 1 », « nom 2 »… (comme l'IA les cherche)."""
    if name in objects:
        return True
    return any(o.startswith(name) and o[len(name):].strip().isdigit() for o in objects)


def fade_problems(duration: Any, color: Any, style: Any = None) -> list[str]:
    """Problèmes des réglages d'un fondu (durée en secondes, couleur ``#rrggbb``,
    style de :mod:`orvyx.core.transitions`)."""
    problems = []
    if duration not in (None, ""):
        try:
            if float(str(duration).replace(",", ".")) < 0:
                problems.append(f"durée de fondu négative : {duration}")
        except ValueError:
            problems.append(f"durée de fondu invalide « {duration} » (des secondes)")
    if color not in (None, "") and not (isinstance(color, str) and _COLOR.match(color.strip())):
        problems.append(f"couleur de fondu invalide « {color} » (#rrggbb)")
    if style not in (None, "") and transition_style(style) is None:
        problems.append(f"style de transition inconnu « {style} » ({', '.join(STYLES)})")
    return problems


def _first(props: dict, keys: tuple[str, ...]) -> Any:
    for k in keys:
        value = props.get(k)
        if value not in (None, ""):
            return value
    return None


class _Checker:
    """Un passage de vérification (garde ce qui est lu : cartes, langues…)."""

    def __init__(self, root: Path) -> None:
        manifest = find_project_file(root)
        if manifest is None:
            raise FileNotFoundError(f"Aucun projet .orvyx dans {root}")
        self.root = root
        self.manifest = manifest
        self.problems: list[Problem] = []
        self.data: dict = {}
        self.scenes: list[str] = []
        self._maps: dict[Path, TilemapDocument | None] = {}
        self._scene_objects: dict[str, set[str] | None] = {}
        self._scene_docs: dict[str, SceneDocument | None] = {}
        self.languages: LanguageDocument | None = None
        self.dialogues: set[str] = set()
        self.texts: set[str] = set()
        folder = root / items_format.FOLDER
        self.items: set[str] = {p.stem for p in folder.glob("*.json")} if folder.is_dir() else set()
        folder = root / quests_format.FOLDER
        self.quests: set[str] = {p.stem for p in folder.glob("*.json")} if folder.is_dir() else set()
        self._graphs: dict[Path, dict | None] = {}

    # --- outils -------------------------------------------------------------------

    def add(self, severity: str, file: str | Path, where: str, message: str,
            ref: tuple = ()) -> None:
        self.problems.append(Problem(severity, self.rel(file), where, message, ref))

    def rel(self, path: str | Path) -> str:
        path = Path(path)
        try:
            return path.resolve().relative_to(self.root.resolve()).as_posix()
        except ValueError:
            return path.as_posix()

    def exists(self, relative: str, folder: Path | None = None) -> bool:
        return bool(relative) and ((folder or self.root) / relative).is_file()

    def map_document(self, path: Path) -> TilemapDocument | None:
        """Carte lue une seule fois (``None`` : illisible, déjà signalé)."""
        path = path.resolve()
        if path not in self._maps:
            try:
                self._maps[path] = TilemapDocument.load_file(path)
            except Exception as e:  # noqa: BLE001 — une carte abîmée est un problème du projet
                self._maps[path] = None
                self.add(ERROR, path, "", f"carte illisible : {e}")
        return self._maps[path]

    def scene_document(self, scene: str) -> SceneDocument | None:
        """Scène lue une seule fois (``None`` : absente ou illisible)."""
        if scene not in self._scene_docs:
            path = self.root / scene
            doc = None
            if path.is_file():
                try:
                    doc = SceneDocument.load(path)
                except Exception as e:  # noqa: BLE001
                    self.add(ERROR, path, "", f"scène illisible : {e}")
            self._scene_docs[scene] = doc
        return self._scene_docs[scene]

    def scene_objects(self, scene: str) -> set[str] | None:
        """Objets des cartes d'une scène (``None`` : scène illisible)."""
        if scene not in self._scene_objects:
            doc = self.scene_document(scene)
            objects: set[str] | None = None
            if doc is not None:
                objects = set()
                for entity in doc.all_entities():
                    tilemap = entity.get_component("TilemapRenderer")
                    asset = str(tilemap.props.get("asset", "") or "") if tilemap else ""
                    if asset and self.exists(asset):
                        document = self.map_document(self.root / asset)
                        if document is not None:
                            objects |= map_objects(document)
            self._scene_objects[scene] = objects
        return self._scene_objects[scene]

    def scene_name(self, value: Any) -> str:
        """Fichier de scène d'une cible (un numéro : la scène du manifeste)."""
        text = str(value).strip()
        if text.isdigit() and int(text) < len(self.scenes):
            return self.scenes[int(text)]
        return text

    def known_menu(self, name: str) -> bool:
        return name in menu_format.DEFAULT_MENUS or (self.root / MENU_FOLDER / f"{name}.json").is_file()

    # --- passage ------------------------------------------------------------------

    def run(self) -> list[Problem]:
        self.check_manifest()
        self.load_languages()
        scene_files = list(dict.fromkeys(
            [*self.scenes, *(self.rel(p) for p in sorted((self.root / "scenes").glob("*.scene")))]))
        map_users: dict[Path, set[str]] = {}
        for scene in scene_files:
            if self.exists(scene):
                for path in self.check_scene(scene):
                    map_users.setdefault(path.resolve(), set()).add(scene)
        tilemaps = [self.root / p for p in (self.data.get("assets") or {}).get("tilemaps") or []
                    if isinstance(p, str) and self.exists(p)]
        for path in tilemaps:
            map_users.setdefault(path.resolve(), set())
        for path, users in sorted(map_users.items()):
            self.check_map(path, users)
        self.check_languages()
        self.check_items()
        self.check_quests()
        self.check_menus()
        self.check_graphs()
        self.check_scripts()
        unique = list(dict.fromkeys(self.problems))
        return sorted(unique, key=lambda p: (not p.is_error, p.file, p.where))

    # --- manifeste ----------------------------------------------------------------

    def check_manifest(self) -> None:
        name = self.manifest
        try:
            data = json.loads(name.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            self.add(ERROR, name, "", f"manifeste illisible : {e}")
            return
        if not isinstance(data, dict):
            self.add(ERROR, name, "", "le manifeste doit être un objet JSON")
            return
        self.data = data
        self.scenes = [s for s in data.get("scenes") or [] if isinstance(s, str)]
        if not self.scenes:
            self.add(ERROR, name, "scenes", "le jeu n'a aucune scène")
        for scene in self.scenes:
            if not self.exists(scene):
                self.add(ERROR, name, "scenes", f"scène absente : {scene}")
        for kind, paths in (data.get("assets") or {}).items():
            for path in paths if isinstance(paths, list) else ():
                if isinstance(path, str) and not self.exists(path):
                    self.add(ERROR, name, f"assets, {kind}", f"fichier absent : {path}")
        engine = data.get("engine") or {}
        sounds = engine.get("sounds") or {}
        for key, path in sounds.items() if isinstance(sounds, dict) else ():
            if path and not self.exists(str(path)):
                self.add(ERROR, name, f"engine, sounds, {key}", f"son absent : {path}")
        for key in ("font",):
            if engine.get(key) and not self.exists(str(engine[key])):
                self.add(ERROR, name, f"engine, {key}", f"fichier absent : {engine[key]}")
        if data.get("icon") and not self.exists(str(data["icon"])):
            self.add(ERROR, name, "icon", f"fichier absent : {data['icon']}")
        self.check_controls()

    def check_controls(self) -> None:
        """Section ``input`` : noms inconnus (erreurs), touches en double (avertissements)."""
        section = self.data.get(controls_format.SECTION)
        for action, message in controls_format.validate(section):
            where = f"input, {action}" if action else "input"
            self.add(ERROR, self.manifest, where, message)
        if section is None or isinstance(section, dict):
            controls = controls_format.resolve(section)
            for (kind, input_name), actions in sorted(controls_format.conflicts(controls).items()):
                what, bound = {"keys": ("touche", "liée"), "buttons": ("bouton", "lié"),
                               "axes": ("axe", "lié")}[kind]
                self.add(WARNING, self.manifest, "input",
                         f"{what} « {controls_format.input_label(kind, input_name)} » {bound} à "
                         f"plusieurs actions : {', '.join(actions)}")

    # --- langues ------------------------------------------------------------------

    def load_languages(self) -> None:
        try:
            self.languages = LanguageDocument.load(self.root)
        except (OSError, ValueError):
            return
        self.dialogues = set(self.languages.dialogue_keys())
        self.texts = set(self.languages.text_keys())

    def check_languages(self) -> None:
        doc = self.languages
        if doc is None:
            return
        for code in doc.languages:
            path = self.root / LANG_FOLDER / f"{code}.json"
            if not path.is_file():
                self.add(WARNING, self.manifest, "i18n", f"fichier de langue absent : {self.rel(path)}")
                continue
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"fichier de langue illisible : {e}")
                continue
            if not isinstance(data, dict):
                self.add(ERROR, path, "", "un objet JSON est attendu")
                continue
            missing = doc.missing(code)
            for key in missing.texts:
                self.add(WARNING, path, f"texte « {key} »", "traduction manquante", ("text", key))
            for key in missing.dialogues:
                self.add(WARNING, path, f"dialogue « {key} »", "répliques manquantes",
                         ("dialogue", key))
        default = self.root / LANG_FOLDER / f"{doc.default}.json"
        context = _Context()
        for key in sorted(self.dialogues):
            where, ref = f"dialogue « {key} »", ("dialogue", key)
            structure = doc.structure(key)
            for message in dialogue_format.validate(
                    structure, check_condition=fmt.validate_condition,
                    check_actions=fmt.validate, known=lambda k: k in self.dialogues):
                self.add(ERROR, default, where, message, ref)
            for actions, condition in dialogue_format.parts(structure):
                for message in self.action_refs(actions, context):
                    self.add(ERROR, default, where, message, ref)
                for message in self.condition_refs(condition, context):
                    self.add(ERROR, default, where, message, ref)
            if dialogue_format.is_branched(structure):
                for path, reason in doc.unreachable(key).items():
                    step = " > ".join(str(i + 1) for i in path if isinstance(i, int))
                    self.add(WARNING, default, where,
                             f"branche jamais atteinte (étape {step}) : {reason}", ref)

    def known_text(self, key: str) -> bool:
        return key in self.texts or any(key in texts for texts in BUILTIN_TEXTS.values())

    # --- scènes -------------------------------------------------------------------

    def check_scene(self, scene: str) -> list[Path]:
        """Vérifie une scène ; rend les cartes qu'elle utilise."""
        doc = self.scene_document(scene)
        if doc is None:
            return []
        path = self.root / scene
        entities = doc.all_entities()
        context = _Context({e.name for e in entities}, self.scene_objects(scene))
        maps: list[Path] = []
        for entity in entities:
            where, ref = f"entité « {entity.name} »", ("entity", entity.uid)
            for component in entity.components:
                here = f"{where}, {component.type_id}"
                for f in component.editor_fields:
                    value = component.props.get(f["key"])
                    if f.get("type") == "asset" and value and not self.exists(str(value)):
                        self.add(ERROR, path, here, f"fichier absent : {value}", ref)
                props = component.props
                if component.type_id == "TilemapRenderer" and self.exists(str(props.get("asset") or "")):
                    maps.append(self.root / str(props["asset"]))
                elif component.type_id == "Dialogue":
                    key = str(props.get("key") or "")
                    if key and key not in self.dialogues:
                        self.add(ERROR, path, here, f"dialogue inconnu « {key} »", ref)
                elif component.type_id == "ParticleEmitter":
                    effect = props.get("effect")
                    if effect and particles.effect_id(str(effect)) is None:
                        self.add(ERROR, path, here, f"effet de particules inconnu « {effect} »", ref)
                elif component.type_id == "Brain":
                    self.check_brain(path, entity, props, context)
                elif component.type_id == "Pickup":
                    if props.get("item") and str(props["item"]) not in self.items:
                        self.add(ERROR, path, here, f"objet inconnu « {props['item']} »", ref)
                    if props.get("actions"):
                        for message in fmt.validate(props["actions"]):
                            self.add(ERROR, path, here, f"actions : {message}", ref)
                        for message in self.action_refs(props["actions"], context):
                            self.add(ERROR, path, here, f"actions : {message}", ref)
                elif component.type_id == "Mover" and props.get("path") \
                        and context.objects is not None \
                        and not has_path(context.objects, str(props["path"])):
                    self.add(ERROR, path, here, "chemin de plateforme mobile introuvable dans "
                             f"les cartes : « {props['path']} »", ref)
                elif component.type_id in ("Chest", "Lock"):
                    item = str(props.get("item" if component.type_id == "Chest" else "key") or "")
                    if item and item not in self.items:
                        self.add(ERROR, path, here, f"objet inconnu « {item} »", ref)
                    if component.type_id == "Chest" and props.get("actions"):
                        for message in fmt.validate(props["actions"]):
                            self.add(ERROR, path, here, f"actions : {message}", ref)
                elif component.type_id == "Camera" and props.get("on_scroll_end"):
                    for message in fmt.validate(props["on_scroll_end"]):
                        self.add(ERROR, path, here, f"on_scroll_end : {message}", ref)
                    for message in self.action_refs(props["on_scroll_end"], context):
                        self.add(ERROR, path, here, f"on_scroll_end : {message}", ref)
                elif component.type_id == "Shooter":
                    effect = str(props.get("effect") or "")
                    if effect and particles.effect_id(effect) is None:
                        self.add(ERROR, path, here, f"effet de particules inconnu « {effect} »", ref)
                    if props.get("fire") == "key" and not roles.is_player(entity):
                        self.add(WARNING, path, here, "tir à la touche d'attaque sur une entité "
                                 "qui n'est pas le joueur : elle ne tirera jamais", ref)
                elif component.type_id == "Spawner":
                    prefab = str(props.get("prefab") or "")
                    problems = self.prefab_problems(prefab) if prefab else \
                        ["générateur sans modèle d'entité"]
                    for message in problems:
                        self.add(ERROR if prefab else WARNING, path, here, message, ref)
                    for message in fmt.validate(props.get("on_done") or []):
                        self.add(ERROR, path, here, f"on_done : {message}", ref)
                    for message in self.action_refs(props.get("on_done") or [], context):
                        self.add(ERROR, path, here, f"on_done : {message}", ref)
                elif component.type_id in ("BuildSpot", "Tower"):
                    keys = ("tower_1", "tower_2", "tower_3", "tower_4") \
                        if component.type_id == "BuildSpot" else ("upgrade",)
                    for key in keys:
                        target = str(props.get(key) or "")
                        for message in self.tower_problems(target) if target else ():
                            self.add(ERROR, path, here, f"{key} : {message}", ref)
                elif component.type_id == "Race":
                    for key in ("on_lap", "on_finish"):
                        for message in fmt.validate(props.get(key) or []):
                            self.add(ERROR, path, here, f"{key} : {message}", ref)
                        for message in self.action_refs(props.get(key) or [], context):
                            self.add(ERROR, path, here, f"{key} : {message}", ref)
                elif component.type_id == "Clickable" and props.get("on_click"):
                    for message in fmt.validate(props["on_click"]):
                        self.add(ERROR, path, here, f"on_click : {message}", ref)
                    for message in self.action_refs(props["on_click"], context):
                        self.add(ERROR, path, here, f"on_click : {message}", ref)
                elif component.type_id == "Switch":
                    if not props.get("variable"):
                        self.add(WARNING, path, here, "interrupteur sans variable", ref)
                    for key in ("actions_on", "actions_off"):
                        for message in fmt.validate(props.get(key) or []):
                            self.add(ERROR, path, here, f"{key} : {message}", ref)
                elif component.type_id == "Wave" and context.objects is not None \
                        and str(props.get("arena") or "") not in context.objects:
                    self.add(ERROR, path, here, "arène de la vague introuvable dans les "
                             f"cartes : « {props.get('arena') or ''} »", ref)
                elif component.type_id == "Logic" and props.get("graph"):
                    self.check_logic(path, here, ref, str(props["graph"]), context)
                elif component.type_id == "Health" and props.get("on_death"):
                    for message in fmt.validate(props["on_death"]):
                        self.add(ERROR, path, here, f"on_death : {message}", ref)
                    for message in self.action_refs(props["on_death"], context):
                        self.add(ERROR, path, here, f"on_death : {message}", ref)
        self.check_race(path, entities)
        return maps

    def check_race(self, path: Path, entities) -> None:
        """Une course : une ligne d'arrivée (passage d'ordre 0), un seul réglage."""
        gates = [e for e in entities if e.has_component("RaceGate")]
        races = [e for e in entities if e.has_component("Race")]
        drivers = [e for e in entities if e.has_component("RaceDriver")]
        if (gates or races or drivers) and not any(
                int(e.get_component("RaceGate").props.get("order", 1) or 0) == 0 for e in gates):
            first = (gates or races or drivers)[0]
            self.add(WARNING, path, f"entité « {first.name} »", "course sans ligne d'arrivée "
                     "(un passage d'ordre 0) : les tours ne comptent pas", ("entity", first.uid))
        for extra in races[1:]:
            self.add(WARNING, path, f"entité « {extra.name} », Race", "plusieurs réglages de "
                     f"course dans la scène : seul celui de « {races[0].name} » compte",
                     ("entity", extra.uid))

    def check_brain(self, path: Path, entity, props: dict, context: _Context) -> None:
        where, ref = f"entité « {entity.name} », Brain", ("entity", entity.uid)
        objects = context.objects
        self.check_places(path, where, ref, props, objects)
        for message in brain_format.validate(props):
            self.add(ERROR, path, where, message, ref)
        for name in brain_format.unreachable(props):
            self.add(WARNING, path, where, f"état « {name} » jamais atteint",
                     ("entity", entity.uid, name))
        for state in brain_format.states(props):
            name = str(state.get("name", ""))
            here, there = f"{where}, état « {name} »", ("entity", entity.uid, name)
            self.check_places(path, here, there, state, objects)
            for key in ("enter", "exit"):
                for message in self.action_refs(state.get(key), context):
                    self.add(ERROR, path, here, f"{key} : {message}", there)
            for i, transition in enumerate(brain_format.transitions(state), 1):
                for message in self.condition_refs(transition.get("when"), context):
                    self.add(ERROR, path, here, f"transition {i} : {message}", there)

    def check_logic(self, path: Path, where: str, ref: tuple, graph_path: str,
                    context: _Context) -> None:
        """Graphe d'une entité : ses événements de zone nomment des objets des cartes."""
        if not self.exists(graph_path):
            return                                     # « fichier absent », déjà signalé
        graph = self.graph(self.root / graph_path)
        if graph is None:
            self.add(ERROR, path, where, f"graphe illisible : {graph_path}", ref)
            return
        for name in graph_format.events(graph):
            kind, zone = graph_format.split_event(name)
            if kind in graph_format.ZONE_EVENTS and not zone:
                self.add(WARNING, path, where, f"événement « {name} » sans zone : il ne se "
                         "déclenche que dans le graphe d'une zone de carte", ref)
            elif kind in graph_format.ZONE_EVENTS and context.objects is not None \
                    and zone not in context.objects:
                self.add(ERROR, path, where, f"{graph_path} : zone introuvable dans les "
                         f"cartes : « {zone} »", ref)

    def check_places(self, path: Path, where: str, ref: tuple, props: dict,
                     objects: set[str] | None) -> None:
        """Zone d'errance et chemin de ronde : des objets des cartes de la scène."""
        if objects is None:
            return
        zone, route = str(props.get("zone") or ""), str(props.get("path") or "")
        if zone and zone not in objects:
            self.add(ERROR, path, where, f"zone d'errance introuvable dans les cartes : « {zone} »", ref)
        if route and not has_path(objects, route):
            self.add(ERROR, path, where, f"chemin de ronde introuvable dans les cartes : « {route} »",
                     ref)

    # --- cartes -------------------------------------------------------------------

    def check_map(self, path: Path, users: set[str]) -> None:
        document = self.map_document(path)
        if document is None:
            return
        if document.orientation not in SUPPORTED_ORIENTATIONS:
            self.add(WARNING, path, "", f"orientation « {document.orientation} » non prise en "
                     "charge : la carte est dessinée comme une carte orthogonale")
        for tileset in document.tilesets:
            if tileset.image and not self.exists(tileset.image, path.parent):
                self.add(ERROR, path, f"tileset « {tileset.name} »",
                         f"image absente : {tileset.image}")
        objects = map_objects(document)
        for scene in users:
            objects |= self.scene_objects(scene) or set()
        entities: set[str] | None = None
        if len(users) == 1:
            doc = self.scene_document(next(iter(users)))
            entities = {e.name for e in doc.all_entities()} if doc is not None else None
        context = _Context(entities, objects)
        for index, layer in enumerate(document.layers):
            if not isinstance(layer, ObjectLayer):
                continue
            for obj in layer.objects:
                where = f"objet « {obj.name or obj.id} » (calque {layer.name})"
                self.check_object(path, where, ("object", index, obj.id),
                                  dict(property_items(obj.properties)), context)

    def check_object(self, path: Path, where: str, ref: tuple, props: dict,
                     context: _Context) -> None:
        def error(message: str) -> None:
            self.add(ERROR, path, where, message, ref)

        target = _first(props, TARGET_KEYS)
        if target is not None:
            scene = self.scene_name(target)
            if not self.exists(scene):
                error(f"la porte mène à une scène absente : {scene}")
            else:
                spawn = _first(props, SPAWN_KEYS)
                objects = self.scene_objects(scene)
                if spawn is not None and objects is not None and str(spawn) not in objects:
                    error(f"point d'arrivée « {spawn} » introuvable dans {scene}")
            for message in fade_problems(_first(props, FADE_KEYS), _first(props, FADE_COLOR_KEYS),
                                         _first(props, FADE_STYLE_KEYS)):
                error(message)
        key = _first(props, DIALOGUE_KEYS)
        if key is not None and str(key) not in self.dialogues:
            error(f"dialogue inconnu « {key} »")
        effect = _first(props, PARTICLE_KEYS)
        if effect is not None and particles.effect_id(str(effect)) is None:
            error(f"effet de particules inconnu « {effect} »")
        weather = _first(props, WEATHER_KEYS)
        if weather is not None and str(weather).strip().lower() not in WEATHER_NONE \
                and particles.effect_id(str(weather)) not in particles.WEATHER_EFFECTS:
            error(f"météo inconnue « {weather} »")
        graph_path = _first(props, GRAPH_KEYS)
        if graph_path:
            graph_path = str(graph_path).strip()
            graph = self.graph(self.root / graph_path) if self.exists(graph_path) else None
            if not self.exists(graph_path):
                error(f"graphe absent : {graph_path}")
            elif graph is None:
                error(f"graphe illisible : {graph_path}")
            elif not set(graph_format.events(graph)) & set(graph_format.ZONE_EVENTS):
                self.add(WARNING, path, where, f"le graphe {graph_path} n'a ni événement "
                         "« enter » ni « exit » : il ne fait rien ici", ref)
        for name in ACTION_KEYS:
            if name not in props:
                continue
            try:
                actions = fmt.parse(props[name])
            except ValueError as e:
                error(f"{name} : {e}")
                continue
            for message in fmt.validate(actions):
                error(f"{name} : {message}")
            for message in self.action_refs(actions, context):
                error(f"{name} : {message}")

    # --- menus --------------------------------------------------------------------

    def check_menus(self) -> None:
        folder = self.root / MENU_FOLDER
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            try:
                menu = menu_format.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"menu illisible : {e}")
                continue
            for message in menu_format.validate(menu, check_actions=fmt.validate,
                                                check_condition=fmt.validate_condition):
                self.add(ERROR, path, "", message)
            background = menu.get("background")
            image = background.get("image") if isinstance(background, dict) else None
            if image and not self.exists(str(image)):
                self.add(ERROR, path, "fond", f"image absente : {image}")
            context = _Context()
            elements = menu.get("elements")
            for i, element in enumerate(elements if isinstance(elements, list) else ()):
                if not isinstance(element, dict):
                    continue
                where = f"élément {i + 1} « {element.get('id') or element.get('type')} »"
                ref = ("element", i)
                if element.get("image") and not self.exists(str(element["image"])):
                    self.add(ERROR, path, where, f"image absente : {element['image']}", ref)
                for message in self.action_refs(element.get("action"), context):
                    self.add(ERROR, path, where, message, ref)
                for message in self.condition_refs(element.get("if"), context):
                    self.add(ERROR, path, where, message, ref)
                text = element.get("text")
                if isinstance(text, str) and looks_like_key(text) and not self.known_text(text):
                    self.add(WARNING, path, where, f"texte inconnu « {text} » (affiché tel quel)", ref)

    # --- objets -------------------------------------------------------------------

    def check_items(self) -> None:
        folder = self.root / items_format.FOLDER
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            if not items_format.ID_PATTERN.match(path.stem):
                self.add(WARNING, path, "", "nom de fichier à éviter (lettres, chiffres, _ et -)")
            try:
                data = items_format.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"objet illisible : {e}")
                continue
            for message in items_format.validate(data):
                self.add(ERROR, path, "", message)
            icon = data.get("icon")
            if icon and not self.exists(str(icon)):
                self.add(ERROR, path, "icon", f"image absente : {icon}")
            for key in ("name", "description"):
                text = data.get(key)
                if isinstance(text, str) and looks_like_key(text) and not self.known_text(text):
                    self.add(WARNING, path, key, f"texte inconnu « {text} » (affiché tel quel)")
            for message in self.action_refs(data.get("use"), _Context()):
                self.add(ERROR, path, "use", message)

    # --- quêtes -------------------------------------------------------------------

    def check_quests(self) -> None:
        folder = self.root / quests_format.FOLDER
        for path in sorted(folder.glob("*.json")) if folder.is_dir() else ():
            if not quests_format.ID_PATTERN.match(path.stem):
                self.add(WARNING, path, "", "nom de fichier à éviter (lettres, chiffres, _ et -)")
            try:
                data = quests_format.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"quête illisible : {e}")
                continue
            for message in quests_format.validate(data):
                self.add(ERROR, path, "", message)
            texts = [("title", data.get("title")), ("description", data.get("description"))]
            steps = data.get("steps")
            texts += [(f"étape {i}", s) for i, s in enumerate(steps if isinstance(steps, list) else [], 1)]
            for where, text in texts:
                if isinstance(text, str) and looks_like_key(text) and not self.known_text(text):
                    self.add(WARNING, path, where, f"texte inconnu « {text} » (affiché tel quel)")

    # --- graphes ------------------------------------------------------------------

    def graph(self, path: Path) -> dict | None:
        """Graphe lu une seule fois (``None`` : absent ou illisible)."""
        path = path.resolve()
        if path not in self._graphs:
            try:
                self._graphs[path] = graph_format.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                self._graphs[path] = None
        return self._graphs[path]

    def check_graphs(self) -> None:
        section = self.data.get(controls_format.SECTION)
        controls = controls_format.resolve(section if isinstance(section, dict) else None)
        folder = self.root / graph_format.FOLDER
        for path in sorted(folder.rglob(f"*{graph_format.EXTENSION}")) if folder.is_dir() else ():
            try:
                graph = graph_format.read(path.read_text(encoding="utf-8"))
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"graphe illisible : {e}")
                continue
            self._graphs[path.resolve()] = graph
            for problem in graph_format.validate(graph):
                where = f"nœud {problem.node}" if problem.node else ""
                self.add(problem.severity, path, where, problem.message,
                         ("node", problem.node) if problem.node else ())
            for node in graph["nodes"]:
                node_id, params = str(node.get("id")), node.get("params", {})
                messages: list[str] = []
                if node.get("type") == "action" and isinstance(params, dict):
                    messages = [f"({params.get('action')}) : {p}"
                                for p in self._action_ref(params, _Context())]
                elif node.get("type") in ("branch", "condition"):
                    messages = self.condition_refs(params.get("if"), _Context())
                elif node.get("type") == "event":
                    kind, action = graph_format.split_event(graph_format.event_name(node))
                    if kind in graph_format.INPUT_EVENTS and action and action not in controls:
                        self.add(WARNING, path, f"nœud {node_id}",
                                 f"action d'entrée inconnue « {action} » (section « input » "
                                 "du manifeste)", ("node", node_id))
                for message in messages:
                    self.add(ERROR, path, f"nœud {node_id}", message, ("node", node_id))

    # --- scripts ------------------------------------------------------------------

    def check_scripts(self) -> None:
        folder = self.root / SCRIPT_FOLDER
        for path in sorted(folder.rglob("*.py")) if folder.is_dir() else ():
            try:
                source = path.read_text(encoding="utf-8")
                compile(source, str(path), "exec")
            except SyntaxError as e:
                self.add(ERROR, path, f"ligne {e.lineno}", f"erreur de syntaxe : {e.msg}",
                         ("line", e.lineno or 1))
                continue
            except (OSError, ValueError) as e:
                self.add(ERROR, path, "", f"script illisible : {e}")
                continue
            self.check_script_inputs(path, source)

    def check_script_inputs(self, path: Path, source: str) -> None:
        """Actions d'entrée lues par un script et que le jeu ne définit pas."""
        section = self.data.get(controls_format.SECTION)
        known = controls_format.resolve(section if isinstance(section, dict) else None)
        for number, line in enumerate(source.splitlines(), 1):
            for match in _INPUT_CALL.finditer(line):
                if match.group(1) not in known:
                    self.add(WARNING, path, f"ligne {number}",
                             f"action d'entrée inconnue « {match.group(1)} » (section « input » "
                             "du manifeste)", ("line", number))

    # --- références des actions et conditions -------------------------------------

    def action_refs(self, actions: Any, context: _Context) -> list[str]:
        """Ce que nomment des actions et qui n'existe pas."""
        problems: list[str] = []
        for i, action in enumerate(fmt.as_list(actions), 1):
            if not isinstance(action, dict):
                continue
            where = f"action {i}"
            problems += [f"{where} : {p}" for p in self.condition_refs(action.get("if"), context)]
            for branch in ("then", "else"):
                problems += [f"{where}, {branch} : {p}"
                             for p in self.action_refs(action.get(branch), context)]
            name = action.get("action")
            problems += [f"{where} ({name}) : {p}" for p in self._action_ref(action, context)]
        return problems

    def _action_ref(self, action: dict, context: _Context) -> list[str]:
        name = action.get("action")
        problems: list[str] = []
        if name == "goto" and action.get("scene"):
            scene = self.scene_name(action["scene"])
            if not self.exists(scene):
                problems.append(f"scène absente : {scene}")
            elif action.get("spawn"):
                objects = self.scene_objects(scene)
                if objects is not None and str(action["spawn"]) not in objects:
                    problems.append(f"point d'arrivée « {action['spawn']} » introuvable dans {scene}")
            problems += fade_problems(action.get("fade"), action.get("fade_color"),
                                      action.get("fade_style"))
        elif name == "sound" and action.get("path") and not self.exists(str(action["path"])):
            problems.append(f"son absent : {action['path']}")
        elif name == "dialog" and action.get("key") and str(action["key"]) not in self.dialogues:
            problems.append(f"dialogue inconnu « {action['key']} »")
        elif name == "open_menu" and action.get("menu") and not self.known_menu(str(action["menu"])):
            problems.append(f"menu inconnu « {action['menu']} »")
        elif name in ("give", "take", "use_item", "buy", "sell") and action.get("item") \
                and str(action["item"]) not in self.items:
            problems.append(f"objet inconnu « {action['item']} »")
        elif name in ("quest_start", "quest_step", "quest_done") and action.get("quest") \
                and str(action["quest"]) not in self.quests:
            problems.append(f"quête inconnue « {action['quest']} »")
        elif name == "shop":
            entries = action.get("items")
            if not isinstance(entries, list):
                problems.append("« items » attend une liste d'objets")
            for entry in entries if isinstance(entries, list) else ():
                item = entry.get("item") if isinstance(entry, dict) else entry
                if not isinstance(item, str) or item not in self.items:
                    problems.append(f"objet inconnu « {item} » dans la boutique")
        elif name == "weather" and action.get("effect"):
            effect = str(action["effect"])
            if effect.strip().lower() not in WEATHER_NONE \
                    and particles.effect_id(effect) not in particles.WEATHER_EFFECTS:
                problems.append(f"météo inconnue « {effect} »")
        elif name in ("effect", "cure") and action.get("kind") \
                and str(action["kind"]) not in fmt.EFFECTS:
            problems.append(f"effet inconnu « {action['kind']} » (attendu : "
                            f"{', '.join(fmt.EFFECTS)})")
        elif name == "spawn" and action.get("prefab"):
            problems += self.prefab_problems(str(action["prefab"]))
        elif name == "build" and action.get("prefab"):
            problems += self.tower_problems(str(action["prefab"]))
        elif name == "graph" and action.get("path"):
            target = str(action["path"])
            if not self.exists(target):
                problems.append(f"graphe absent : {target}")
            else:
                graph = self.graph(self.root / target)
                event = str(action.get("event") or graph_format.DEFAULT_EVENT)
                if graph is not None and event not in graph_format.events(graph):
                    problems.append(f"pas d'événement « {event} » dans {target}")
        if name == "spawn" and action.get("at") and context.objects is not None \
                and context.entities is not None and str(action["at"]) not in context.objects \
                and str(action["at"]) not in context.entities \
                and str(action["at"]) not in SPECIAL_ENTITIES:
            problems.append(f"point d'apparition introuvable « {action['at']} »")
        if name == "move" and action.get("to") and context.objects is not None \
                and str(action["to"]) not in context.objects:
            problems.append(f"objet de carte introuvable « {action['to']} »")
        problems += self._entity_ref(action.get("entity"), context)
        return problems

    def tower_problems(self, target: str) -> list[str]:
        """Problèmes de la tour ``target`` (modèle absent, illisible, sans ``Tower``)."""
        problems = self.prefab_problems(target)
        if problems:
            return problems
        entity = prefab_format.load(self.root / target)
        return [] if entity.has_component("Tower") else \
            [f"le modèle {target} n'a pas de composant Tower (prix)"]

    def prefab_problems(self, target: str) -> list[str]:
        """Problèmes du modèle d'entité ``target`` (absent, illisible)."""
        if not self.exists(target):
            return [f"modèle d'entité absent : {target}"]
        try:
            prefab_format.load(self.root / target)
        except (OSError, ValueError) as e:
            return [f"modèle d'entité illisible {target} : {e}"]
        return []

    def _entity_ref(self, entity: Any, context: _Context) -> list[str]:
        if context.entities is None or not isinstance(entity, str) or entity in SPECIAL_ENTITIES:
            return []
        return [] if entity in context.entities else [f"entité introuvable « {entity} »"]

    def condition_refs(self, condition: Any, context: _Context) -> list[str]:
        """Ce que nomme une condition et qui n'existe pas."""
        if isinstance(condition, list):
            return [p for c in condition for p in self.condition_refs(c, context)]
        if not isinstance(condition, dict):
            return []
        problems: list[str] = []
        for key in ("not", "all", "any"):
            if key in condition:
                problems += self.condition_refs(condition[key], context)
        check = condition.get("check")
        if check == "scene" and condition.get("scene"):
            scene = self.scene_name(condition["scene"])
            if not self.exists(scene):
                problems.append(f"test scene : scène absente : {scene}")
        elif check in ("quest_active", "quest_done") and condition.get("quest") \
                and str(condition["quest"]) not in self.quests:
            problems.append(f"test {check} : quête inconnue « {condition['quest']} »")
        elif check == "has_item" and condition.get("item") \
                and str(condition["item"]) not in self.items:
            problems.append(f"test has_item : objet inconnu « {condition['item']} »")
        elif check == "in_zone" and condition.get("zone") and context.objects is not None \
                and str(condition["zone"]) not in context.objects:
            problems.append(f"test in_zone : zone introuvable « {condition['zone']} »")
        if "if" in condition and not isinstance(condition["if"], str):
            problems += self.condition_refs(condition["if"], context)
        problems += self._entity_ref(condition.get("entity"), context)
        return problems

