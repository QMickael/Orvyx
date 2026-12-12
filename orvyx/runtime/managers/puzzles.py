"""PuzzleManager : coffres, portes verrouillées, interrupteurs, blocs à pousser.

Des briques de donjon sans script, chacune un composant :

- **Coffre** (``Chest``) : le joueur l'ouvre avec ``confirm`` (Entrée,
  Espace, bouton A) quand il est tout près. Il reçoit ``count`` ``item``
  (s'il y en a), l'image devient ``opened_image``, les actions ``actions``
  s'exécutent (``"self"`` : le coffre). Un coffre ouvert le reste (mémoire de
  l'entité : sauvegardée).
- **Porte verrouillée** (``Lock``) : un obstacle (donnez-lui un collider)
  qui disparaît pour de bon quand elle s'ouvre :

  - avec la clé ``key`` : le joueur qui la touche ou fait ``confirm`` devant
    elle l'ouvre s'il a l'objet (retiré de l'inventaire si ``consume``) ;
    sinon, ``confirm`` affiche ``message`` (« C'est fermé à clé. ») ;
  - avec la variable ``variable`` : elle s'ouvre quand la variable de
    partie devient vraie (un interrupteur, une quête).

- **Interrupteur** (``Switch``) : il tient la variable de partie
  ``variable`` (vraie : allumé). Un **levier** (``mode`` : ``lever``) bascule
  avec ``confirm`` ; une **dalle** (``plate``) est allumée tant qu'une entité
  (le joueur, un bloc, un ennemi) a le centre de son collider dessus (sa
  boîte : son collider s'il en a un, sinon :data:`PLATE_SIZE` pixels).
  Allumé, son image est ``on_image`` ; ses actions ``actions_on`` /
  ``actions_off`` s'exécutent à chaque changement.
- **Bloc à pousser** (``Pushable``) : un obstacle (collider sans corps
  rigide) que le joueur pousse en marchant contre lui ``push_time``
  secondes : il glisse de ``step`` pixels (à ``speed`` pixels par seconde)
  si la place est libre (ni mur, ni autre corps). Sa position est retenue
  (mémoire de l'entité).

Publie ``"chest.opened"`` (coffre, objet), ``"lock.opened"`` (porte),
``"switch.changed"`` (interrupteur, allumé) et ``"block.pushed"`` (bloc).
"""

from __future__ import annotations

import logging
import math

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.health import Box, collider_box
from orvyx.runtime.tree import translate

log = logging.getLogger(__name__)

#: Le joueur agit sur ce qui est à moins de ces pixels de son collider.
INTERACT_GAP = 10.0
#: Touché : à moins de ces pixels (une porte qu'on heurte avec la clé).
TOUCH_GAP = 1.5
#: Côté d'une dalle sans collider (pixels).
PLATE_SIZE = 14.0
#: Réglages par défaut d'un bloc à pousser : pas, vitesse, temps de poussée.
PUSH_STEP, PUSH_SPEED, PUSH_TIME = 16.0, 64.0, 0.25
#: Modes d'un interrupteur.
SWITCH_MODES = ("lever", "plate")
#: Clés de mémoire d'une entité.
OPENED, POSITION = "opened", "position"


def _truthy(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in ("true", "1", "yes", "oui", "vrai")
    return bool(value)


class PuzzleManager(Manager):
    """Coffres, portes, interrupteurs et blocs de la scène courante.

    Attributes:
        chests, locks, switches, blocks: entités de chaque sorte.
    """

    name = "puzzles"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.chests: list[EntityData] = []
        self.locks: list[EntityData] = []
        self.switches: list[EntityData] = []
        self.blocks: list[EntityData] = []
        self._off_images: dict[str, str] = {}          # uid → image éteinte d'un interrupteur
        self._lit: dict[str, bool] = {}                 # uid → allumé (dernier état vu)
        self._push: dict[str, float] = {}               # uid → temps de poussée
        self._sliding: dict[str, list[float]] = {}      # uid → [dx, dy, reste, x, y d'arrivée]
        self._states: dict[str, dict] = {}              # sans ScriptManager (tests)

    def setup(self) -> None:
        """S'abonne aux scènes (avant les autres managers, pour l'état retenu)."""
        events = self.engine.events
        events.subscribe("scene.loading", self._restore)
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.removed", self._on_removed)

    def shutdown(self) -> None:
        """Oublie les entités."""
        for kind in (self.chests, self.locks, self.switches, self.blocks):
            kind.clear()
        self._lit.clear()
        self._push.clear()
        self._sliding.clear()

    def update(self, dt: float) -> None:
        """Interactions, portes, dalles, blocs."""
        player = self._player()
        dialog = getattr(self.engine, "dialog", None)
        busy = dialog is not None and dialog.active
        if player is not None and not busy and self.engine.input.pressed("confirm"):
            target = self._facing_target(player)
            if target is not None:
                self.engine.input.consume()
                self.interact(target, player)
        for lock in list(self.locks):
            self._check_lock(lock, player)
        for switch in self.switches:
            self._check_switch(switch)
        for block in self.blocks:
            self._slide(block, dt)
        if player is not None and not busy:
            self._pushing(player, dt)

    # --- API --------------------------------------------------------------

    def interact(self, entity: EntityData, player: EntityData | None = None) -> bool:
        """Le joueur agit sur ``entity`` : ouvre un coffre ou une porte,
        bascule un levier. ``False`` s'il n'y a rien à faire."""
        if entity in self.chests:
            return self.open_chest(entity)
        if entity in self.locks:
            if self._has_key(entity):
                return self.open_lock(entity)
            props = entity.get_component("Lock").props
            if props.get("key"):
                self._say(str(props.get("message") or "lock.locked"))
            return False
        if entity in self.switches and self._mode(entity) == "lever":
            self.set_switch(entity, not self.is_on(entity))
            return True
        return False

    def open_chest(self, chest: EntityData) -> bool:
        """Ouvre ``chest`` ; ``False`` s'il l'est déjà."""
        state = self._state(chest)
        if state.get(OPENED):
            return False
        state[OPENED] = True
        props = chest.get_component("Chest").props
        item, count = str(props.get("item") or ""), max(1, int(props.get("count", 1)))
        inventory = getattr(self.engine, "inventory", None)
        if item and inventory is not None and inventory.give(item, count):
            name = inventory.item_name(item)
            self._notify(self._text("chest.found", item=name if count == 1 else f"{name} ×{count}"))
        self._show_image(chest, str(props.get("opened_image") or ""))
        self._run(props.get("actions"), chest)
        log.info("Coffre ouvert : %s", chest.name)
        self.engine.events.emit("chest.opened", chest, item)
        return True

    def open_lock(self, lock: EntityData) -> bool:
        """Ouvre ``lock`` (retire la clé si elle se consomme) ; elle quitte le jeu pour de bon."""
        if lock not in self.locks:
            return False
        props = lock.get_component("Lock").props
        key = str(props.get("key") or "")
        inventory = getattr(self.engine, "inventory", None)
        if key and props.get("consume", True) and inventory is not None \
                and inventory.has(key) and self._has_key(lock):
            inventory.take(key)
        self.locks.remove(lock)
        particles = getattr(self.engine, "particles", None)
        if particles is not None:
            x, y = collider_box(lock).center
            particles.burst("dust", x, y)
        log.info("Porte ouverte : %s", lock.name)
        self.engine.events.emit("lock.opened", lock)
        self.engine.remove_entity(lock)
        return True

    def is_on(self, switch: EntityData) -> bool:
        """L'interrupteur est-il allumé (sa variable est-elle vraie) ?"""
        var = self._variable(switch)
        return bool(var) and _truthy(self._game().get(var))

    def set_switch(self, switch: EntityData, on: bool) -> None:
        """Allume ou éteint ``switch`` : sa variable, son image, ses actions."""
        var = self._variable(switch)
        runner = getattr(self.engine, "actions", None)
        if var:
            if runner is not None:
                runner.set(var, bool(on))
            else:
                self._game()[var] = bool(on)
        self._apply_switch(switch, bool(on))

    # --- interne : chargement -----------------------------------------------

    def _restore(self, scene: SceneDocument) -> None:
        """Avant les autres managers : coffres ouverts, blocs déplacés."""
        scripts = getattr(self.engine, "scripts", None)
        if scripts is None:
            return
        for entity in scene.all_entities():
            state = scripts.existing_state(entity) or {}
            chest = entity.get_component("Chest")
            if chest is not None and state.get(OPENED) and chest.props.get("opened_image"):
                sprite = entity.get_component("Sprite")
                if sprite is not None:
                    sprite.props["asset"] = str(chest.props["opened_image"])
            saved = state.get(POSITION)
            if entity.has_component("Pushable") and isinstance(saved, list) and len(saved) == 2:
                translate(entity, float(saved[0]) - entity.x, float(saved[1]) - entity.y)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.shutdown()
        for entity in scene.all_entities():
            if entity.has_component("Chest"):
                self.chests.append(entity)
            if entity.has_component("Lock"):
                self.locks.append(entity)
            if entity.has_component("Pushable"):
                self.blocks.append(entity)
            if entity.has_component("Switch"):
                self.switches.append(entity)
                sprite = entity.get_component("Sprite")
                self._off_images[entity.uid] = str(sprite.props.get("asset", "")) if sprite else ""
                self._lit[entity.uid] = False
                if self.is_on(entity):
                    self._apply_switch(entity, True, quiet=True)

    def _on_removed(self, entity: EntityData) -> None:
        for kind in (self.chests, self.locks, self.switches, self.blocks):
            if entity in kind:
                kind.remove(entity)
        self._push.pop(entity.uid, None)
        self._sliding.pop(entity.uid, None)

    # --- interne : portes et interrupteurs --------------------------------

    def _check_lock(self, lock: EntityData, player: EntityData | None) -> None:
        props = lock.get_component("Lock").props
        var = str(props.get("variable") or "")
        if var and _truthy(self._game().get(var)):
            self.open_lock(lock)
            return
        if player is not None and props.get("key") and self._has_key(lock) \
                and collider_box(player).gap(collider_box(lock)) <= TOUCH_GAP:
            self.open_lock(lock)

    def _check_switch(self, switch: EntityData) -> None:
        if self._mode(switch) == "plate":
            pressed = self._pressed(switch)
            if pressed != self.is_on(switch):
                self.set_switch(switch, pressed)
                return
        on = self.is_on(switch)
        if on != self._lit.get(switch.uid, False):         # changée ailleurs (une action)
            self._apply_switch(switch, on)

    def _apply_switch(self, switch: EntityData, on: bool, quiet: bool = False) -> None:
        if self._lit.get(switch.uid) == on and not quiet:
            return
        self._lit[switch.uid] = on
        props = switch.get_component("Switch").props
        image = str(props.get("on_image") or "") if on else self._off_images.get(switch.uid, "")
        if image:
            self._show_image(switch, image)
        if quiet:
            return
        self._run(props.get("actions_on" if on else "actions_off"), switch)
        self.engine.events.emit("switch.changed", switch, on)

    def _pressed(self, plate: EntityData) -> bool:
        area = self._plate_box(plate)
        scene = self.engine.scene
        if scene is None:
            return False
        for entity in scene.all_entities():
            if entity is plate or not (entity.has_component("BoxCollider")
                                       or entity.has_component("CircleCollider")):
                continue
            if entity.has_component("Lock") or entity.has_component("Switch"):
                continue
            health = getattr(self.engine, "health", None)
            if health is not None and health.is_dead(entity):
                continue
            x, y = collider_box(entity).center
            if area.x0 <= x <= area.x1 and area.y0 <= y <= area.y1:
                return True
        return False

    def _plate_box(self, plate: EntityData) -> Box:
        if plate.has_component("BoxCollider") or plate.has_component("CircleCollider"):
            return collider_box(plate)
        half = PLATE_SIZE / 2
        return Box(plate.x - half, plate.y - half, plate.x + half, plate.y + half)

    def _has_key(self, lock: EntityData) -> bool:
        key = str(lock.get_component("Lock").props.get("key") or "")
        inventory = getattr(self.engine, "inventory", None)
        return bool(key) and inventory is not None and inventory.has(key)

    # --- interne : blocs ------------------------------------------------------

    def _pushing(self, player: EntityData, dt: float) -> None:
        ax, ay = self.engine.input.axis()
        if abs(ax) > abs(ay):
            direction = (1.0 if ax > 0 else -1.0, 0.0)
        elif abs(ay) > 0.0:
            direction = (0.0, 1.0 if ay > 0 else -1.0)
        else:
            direction = (0.0, 0.0)
        me = collider_box(player)
        for block in self.blocks:
            if block.uid in self._sliding or direction == (0.0, 0.0) \
                    or not self._against(me, collider_box(block), direction):
                self._push.pop(block.uid, None)
                continue
            props = block.get_component("Pushable").props
            self._push[block.uid] = self._push.get(block.uid, 0.0) + dt
            if self._push[block.uid] >= float(props.get("push_time", PUSH_TIME)):
                self._push.pop(block.uid, None)
                self._start_slide(block, direction, player)

    @staticmethod
    def _against(me: Box, box: Box, direction: tuple[float, float]) -> bool:
        """``me`` est-il collé à ``box``, du côté d'où il pousse ?"""
        dx, dy = direction
        if dx:
            touching = abs((me.x1 - box.x0) if dx > 0 else (box.x1 - me.x0)) <= TOUCH_GAP
            overlap = min(me.y1, box.y1) - max(me.y0, box.y0)
            return touching and overlap >= min(me.y1 - me.y0, box.y1 - box.y0) * 0.5
        touching = abs((me.y1 - box.y0) if dy > 0 else (box.y1 - me.y0)) <= TOUCH_GAP
        overlap = min(me.x1, box.x1) - max(me.x0, box.x0)
        return touching and overlap >= min(me.x1 - me.x0, box.x1 - box.x0) * 0.5

    def _start_slide(self, block: EntityData, direction: tuple[float, float],
                     player: EntityData) -> bool:
        props = block.get_component("Pushable").props
        step = float(props.get("step", PUSH_STEP))
        box = collider_box(block)
        cx, cy = box.center
        tx, ty = cx + direction[0] * step, cy + direction[1] * step
        physics = getattr(self.engine, "physics", None)
        if physics is not None and physics.solid_in_box(
                tx, ty, (box.x1 - box.x0) / 2 - 1, (box.y1 - box.y0) / 2 - 1,
                ignore=(block, player)):
            return False                                       # la place est prise
        self._sliding[block.uid] = [direction[0], direction[1], step,
                                    block.x + direction[0] * step, block.y + direction[1] * step]
        return True

    def _slide(self, block: EntityData, dt: float) -> None:
        sliding = self._sliding.get(block.uid)
        if sliding is None:
            return
        speed = float(block.get_component("Pushable").props.get("speed", PUSH_SPEED))
        move = min(sliding[2], speed * dt)
        sliding[2] -= move
        translate(block, sliding[0] * move, sliding[1] * move)
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            physics.stop(block)
        if sliding[2] <= 1e-6:
            translate(block, sliding[3] - block.x, sliding[4] - block.y)   # pile sur sa case
            if physics is not None:
                physics.stop(block)
            del self._sliding[block.uid]
            self._state(block)[POSITION] = [block.x, block.y]
            self.engine.events.emit("block.pushed", block)

    # --- interne : outils ---------------------------------------------------

    def _facing_target(self, player: EntityData) -> EntityData | None:
        """Ce sur quoi le joueur peut agir : le plus proche, à moins de :data:`INTERACT_GAP`."""
        me = collider_box(player)
        best, best_gap = None, INTERACT_GAP
        candidates = [*self.chests, *self.locks,
                      *(s for s in self.switches if self._mode(s) == "lever")]
        for entity in candidates:
            if entity in self.chests and self._state(entity).get(OPENED):
                continue
            gap = me.gap(collider_box(entity)) if self._has_collider(entity) else \
                max(0.0, math.hypot(entity.x - me.center[0], entity.y - me.center[1]) - 8.0)
            if gap <= best_gap:
                best, best_gap = entity, gap
        return best

    @staticmethod
    def _has_collider(entity: EntityData) -> bool:
        return entity.has_component("BoxCollider") or entity.has_component("CircleCollider")

    def _show_image(self, entity: EntityData, image: str) -> None:
        if not image:
            return
        sprite = entity.get_component("Sprite")
        if sprite is None or sprite.props.get("asset") == image:
            return
        sprite.props["asset"] = image
        objects = getattr(self.engine, "objects", None)
        if objects is not None:
            objects.refresh(entity)

    def _mode(self, switch: EntityData) -> str:
        mode = str(switch.get_component("Switch").props.get("mode", "lever"))
        return mode if mode in SWITCH_MODES else "lever"

    @staticmethod
    def _variable(switch: EntityData) -> str:
        return str(switch.get_component("Switch").props.get("variable") or "")

    def _state(self, entity: EntityData) -> dict:
        scripts = getattr(self.engine, "scripts", None)
        if scripts is None:
            return self._states.setdefault(entity.uid, {})
        return scripts.state_of(entity)

    def _game(self) -> dict:
        scripts = getattr(self.engine, "scripts", None)
        return scripts.game if scripts is not None else self._states.setdefault("", {})

    def _run(self, actions, entity: EntityData) -> None:
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=entity, source=f"entité {entity.name}")

    def _text(self, key: str, **values) -> str:
        language = getattr(self.engine, "language", None)
        return language.text(key, **values) if language is not None else key

    def _say(self, key: str) -> None:
        dialog = getattr(self.engine, "dialog", None)
        if dialog is not None:
            dialog.say(self._text(key))

    def _notify(self, text: str) -> None:
        ui = getattr(self.engine, "ui", None)
        if ui is not None:
            ui.notify(text)

    def _player(self) -> EntityData | None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.player if entities is not None else None
        return actor.entity if actor is not None else None
