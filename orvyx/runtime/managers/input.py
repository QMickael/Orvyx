"""InputManager : clavier et manettes, ramenés à des actions nommées.

Le jeu ne lit pas les touches mais des actions (``move_left``, ``confirm``…),
chacune liée à des touches, des boutons et des axes de manette. Les liaisons
viennent de :mod:`orvyx.core.controls` : celles du moteur, la section
``input`` du manifeste (qui en change ou en ajoute, comme ``dash``), puis les
choix du joueur (page « Commandes » des options), gardés dans ses
préférences. Par défaut :

=============  ===============================  ==================
Action         Clavier                          Manette
=============  ===============================  ==================
move_up        ↑, W (QWERTY), Z (AZERTY)        stick gauche, croix
move_down      ↓, S                             stick gauche, croix
move_left      ←, A (QWERTY), Q (AZERTY)        stick gauche, croix
move_right     →, D                             stick gauche, croix
confirm        Entrée, Espace                   A
cancel         Retour arrière, X                B
attack         J, C                             X
inventory      I, Tab                           Y
quests         L                                Back
pause          P, Échap                         Start
=============  ===============================  ==================

Échap ouvre donc la pause au lieu de fermer la fenêtre (comportement par
défaut de pyglet) ; on quitte par le menu. Les axes (stick, croix) déclenchent
les actions ``move_*`` (pour parcourir les menus), sans fausser
:meth:`InputManager.axis`, qui garde l'inclinaison analogique.

Une manette branchée pendant le jeu est reconnue ; une manette débranchée
pendant la partie ouvre la pause (événements ``"input.pad_connected"`` et
``"input.pad_disconnected"``, avec la manette). :attr:`InputManager.device`
dit ce dont le joueur s'est servi en dernier (clavier, souris ou manette) ;
:meth:`InputManager.rumble` fait vibrer les manettes (sauf si le joueur a
coupé les vibrations dans les options).
"""

from __future__ import annotations

import logging
import math

from pyglet.window import key

from orvyx.core import controls as controls_format
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Nom de chaque touche connue → code pyglet.
KEY_CODES: dict[str, int] = {name: getattr(key, name) for name in controls_format.KEYS
                             if hasattr(key, name)}
_KEY_NAMES: dict[int, str] = {code: name for name, code in reversed(KEY_CODES.items())}


def _codes(names) -> tuple[int, ...]:
    return tuple(KEY_CODES[n] for n in names if n in KEY_CODES)


#: Touches par défaut des actions du moteur (codes pyglet).
DEFAULT_KEYS: dict[str, tuple[int, ...]] = {
    name: _codes(spec["keys"]) for name, spec in controls_format.DEFAULT_CONTROLS.items()}

#: Boutons de manette par défaut des actions du moteur.
DEFAULT_BUTTONS: dict[str, tuple[str, ...]] = {
    name: tuple(spec["buttons"]) for name, spec in controls_format.DEFAULT_CONTROLS.items()
    if spec["buttons"]}

#: En dessous, l'inclinaison du stick est ignorée.
DEADZONE = 0.3

#: Au-delà, un axe (stick, croix, gâchette) déclenche son action.
STICK_ACTION = 0.5

#: Gâchettes (axes qui ne sont pas des directions).
TRIGGERS = ("lefttrigger", "righttrigger")

#: En dessous, une gâchette est ignorée (conduite).
TRIGGER_DEADZONE = 0.1

#: Appareils dont le joueur se sert (:attr:`InputManager.device`).
KEYBOARD, MOUSE, PAD = "keyboard", "mouse", "pad"

#: Vibration quand le joueur est touché : force (0 à 1) et durée (secondes).
HURT_RUMBLE = (0.6, 0.25)


def key_name(symbol: int) -> str | None:
    """Nom d'une touche pyglet dans le format des commandes (``None`` : non gérée)."""
    return _KEY_NAMES.get(symbol)


class InputManager(Manager):
    """État des actions à chaque image.

    Les événements clavier arrivent entre deux images ; :meth:`update` (premier
    manager mis à jour) les fige pour toute l'image, si bien que
    :meth:`pressed` vaut ``True`` pendant exactement une image.
    """

    name = "input"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        #: Liaisons en vigueur (moteur, manifeste, choix du joueur).
        self.controls: dict[str, controls_format.Control] = {}
        #: Choix du joueur (format des préférences : ``{action: {"keys": [...]}}``).
        self.player_controls: dict[str, dict[str, list[str]]] = {}
        self.keys: dict[str, set[int]] = {}
        self.buttons: dict[str, set[str]] = {}
        self.axes: dict[str, set[str]] = {}
        self.controllers: list = []
        #: Dernier appareil utilisé : :data:`KEYBOARD`, :data:`MOUSE` ou :data:`PAD`.
        self.device = KEYBOARD
        #: Le joueur veut-il que les manettes vibrent (options) ?
        self.rumble_enabled = True
        self._controller_manager = None
        self._capture = None                   # fonction qui reçoit la prochaine touche
        self._pad_capture = None               # fonction qui reçoit le prochain bouton
        self._pad_inputs: set[tuple[str, str]] = set()     # (champ, nom) tenus cette image
        self._pad_previous: set[tuple[str, str]] = set()
        self._triggers = (0.0, 0.0)
        self._held: set[int] = set()
        self._incoming: set[int] = set()
        self._down: set[str] = set()
        self._keys_down: set[str] = set()
        self._previous: set[str] = set()
        self._stick = (0.0, 0.0)
        #: Souris, en pixels de la fenêtre (y vers le bas) ; ``None`` : hors fenêtre.
        self.mouse: tuple[float, float] | None = None
        #: La souris a bougé pendant cette image.
        self.mouse_moved = False
        #: Le bouton gauche vient d'être enfoncé (une seule image).
        self.clicked = False
        #: Le bouton gauche est tenu.
        self.mouse_down = False
        #: Le bouton gauche vient d'être relâché (une seule image).
        self.mouse_released = False
        #: Le bouton droit vient d'être enfoncé (une seule image).
        self.right_clicked = False
        #: Crans de molette pendant cette image (positif : vers l'avant).
        self.wheel = 0.0
        #: Touches enfoncées pendant cette image (codes pyglet), même relâchées depuis.
        self.typed: set[int] = set()
        self._mouse_in: tuple[float, float] | None = None
        self._moved_in = False
        self._clicked_in = False
        self._released_in = False
        self._right_in = False
        self._wheel_in = 0.0
        self.load_controls()

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Applique les choix du joueur, écoute le clavier de la fenêtre et
        ouvre les manettes branchées."""
        preferences = getattr(self.engine, "preferences", None)
        if preferences is not None:
            self.load_controls(preferences.controls)
            self.rumble_enabled = preferences.rumble
        self.engine.events.subscribe("health.hit", self._on_hit)
        window = self.engine.window
        if window is None:
            return
        window.push_handlers(on_key_press=self.on_key_press,
                             on_key_release=self.on_key_release,
                             on_deactivate=self.release_all,
                             on_mouse_motion=self.on_mouse_motion,
                             on_mouse_drag=self.on_mouse_drag,
                             on_mouse_press=self.on_mouse_press,
                             on_mouse_release=self.on_mouse_release,
                             on_mouse_scroll=self.on_mouse_scroll,
                             on_mouse_leave=self.on_mouse_leave)
        try:
            import pyglet

            manager = pyglet.input.ControllerManager()
            manager.push_handlers(on_connect=self.connect, on_disconnect=self.disconnect)
            self._controller_manager = manager
            controllers = manager.get_controllers()
        except Exception as e:  # noqa: BLE001 — pas de manette n'empêche pas de jouer
            log.info("Manettes indisponibles : %s", e)
            return
        for controller in controllers:
            self.connect(controller, announce=False)

    def update(self, dt: float) -> None:
        """Fige l'état des actions pour cette image."""
        self._previous = self._down
        held = self._held | self._incoming
        self.typed = set(self._incoming)
        self._incoming.clear()
        down = {action for action, keys in self.keys.items() if keys & held}
        buttons, axes, stick = self._read_controllers()
        self._pad_previous = self._pad_inputs
        self._pad_inputs = {("buttons", b) for b in buttons} | {("axes", a) for a in axes}
        if self._pad_inputs - self._pad_previous:
            self.device = PAD
            if self._pad_capture is not None:
                self._deliver_pad(sorted(self._pad_inputs - self._pad_previous)[0])
                buttons, axes = set(), set()   # le bouton choisi ne déclenche rien
        down |= {action for action, names in self.buttons.items() if names & buttons}
        self._keys_down = set(down)
        down |= {action for action, names in self.axes.items() if names & axes}
        transition = getattr(self.engine, "transition", None)
        blocked = transition is not None and transition.active   # pendant un fondu : rien
        if blocked:
            down, stick = set(), (0.0, 0.0)
            self._keys_down = set()
        self._down = down
        self._stick = stick
        self.mouse_moved, self._moved_in = self._moved_in, False
        self.clicked, self._clicked_in = self._clicked_in and not blocked, False
        self.mouse_released, self._released_in = self._released_in, False
        self.right_clicked, self._right_in = self._right_in and not blocked, False
        self.wheel, self._wheel_in = (0.0 if blocked else self._wheel_in), 0.0
        if blocked:
            self.typed = set()
        self.mouse = self._mouse_in

    def shutdown(self) -> None:
        """Ferme les manettes."""
        for controller in self.controllers:
            try:
                controller.close()
            except Exception:  # noqa: BLE001
                pass
        self.controllers.clear()
        if self._controller_manager is not None:
            try:
                self._controller_manager.remove_handlers(on_connect=self.connect,
                                                         on_disconnect=self.disconnect)
            except Exception:  # noqa: BLE001
                pass
            self._controller_manager = None
        self.release_all()

    # --- manettes branchées -----------------------------------------------

    def connect(self, controller, *, announce: bool = True) -> None:
        """Une manette est branchée : on l'ouvre et on la lit
        (événement ``"input.pad_connected"``)."""
        if controller in self.controllers:
            return
        try:
            controller.open()
        except Exception as e:  # noqa: BLE001 — une manette rebelle n'arrête pas le jeu
            log.info("Manette impossible à ouvrir : %s", e)
            return
        self.controllers.append(controller)
        if announce:
            log.info("Manette branchée : %s", getattr(controller, "name", "?"))
            self.engine.events.emit("input.pad_connected", controller)

    def disconnect(self, controller) -> None:
        """Une manette est débranchée (événement ``"input.pad_disconnected"``) :
        pendant la partie, le jeu se met en pause."""
        if controller not in self.controllers:
            return
        self.controllers.remove(controller)
        try:
            controller.close()
        except Exception:  # noqa: BLE001
            pass
        log.info("Manette débranchée : %s", getattr(controller, "name", "?"))
        self.engine.events.emit("input.pad_disconnected", controller)
        screens = getattr(self.engine, "screens", None)
        if screens is not None and not self.controllers and not self.engine.paused:
            screens.open_pause()

    # --- vibrations -------------------------------------------------------

    def rumble(self, strength: float = 1.0, duration: float = 0.5) -> bool:
        """Fait vibrer les manettes (``strength`` de 0 à 1, ``duration`` en secondes).

        Returns:
            ``False`` si rien n'a vibré (pas de manette, vibrations coupées).
        """
        strength = max(0.0, min(1.0, float(strength)))
        duration = max(0.0, float(duration))
        if not self.rumble_enabled or not self.controllers or strength <= 0 or duration <= 0:
            return False
        done = False
        for controller in self.controllers:
            try:
                controller.rumble_play_strong(strength, duration)
                controller.rumble_play_weak(strength, duration)
                done = True
            except Exception:  # noqa: BLE001 — manette sans moteur de vibration
                pass
        return done

    def set_rumble(self, enabled: bool) -> None:
        """Le joueur coupe ou rallume les vibrations (``"input.rumble_changed"``)."""
        enabled = bool(enabled)
        if enabled == self.rumble_enabled:
            return
        self.rumble_enabled = enabled
        if not enabled:
            for controller in self.controllers:
                for stop in ("rumble_stop_strong", "rumble_stop_weak"):
                    try:
                        getattr(controller, stop)()
                    except Exception:  # noqa: BLE001
                        pass
        self.engine.events.emit("input.rumble_changed", enabled)

    def _on_hit(self, entity, *args) -> None:
        """Le joueur est touché : la manette vibre un peu."""
        entities = getattr(self.engine, "entities", None)
        if entities is not None and any(a.entity is entity for a in entities.players):
            self.rumble(*HURT_RUMBLE)

    # --- événements de la fenêtre -----------------------------------------

    def on_key_press(self, symbol: int, modifiers: int) -> bool | None:
        """pyglet : une touche est enfoncée.

        Returns:
            ``True`` (événement traité) pour Échap : la fenêtre ne se ferme pas.
        """
        if self._capture is not None:
            capture, self._capture = self._capture, None
            self._pad_capture = None
            capture(symbol)                    # la touche choisie ne déclenche rien
            return True
        self._held.add(symbol)
        self.device = KEYBOARD
        # Une touche enfoncée puis relâchée entre deux images compte quand même.
        self._incoming.add(symbol)
        return True if symbol == key.ESCAPE else None

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        """pyglet : une touche est relâchée."""
        self._held.discard(symbol)

    def _to_screen(self, x: float, y: float) -> tuple[float, float]:
        """pyglet (y vers le haut) → pixels du jeu, y vers le bas (fenêtre
        agrandie : ramenés à la taille du jeu)."""
        window = getattr(self.engine, "window", None)
        scale = getattr(window, "game_scale", 1) or 1
        return float(x) / scale, self.engine.view_size[1] - float(y) / scale

    def on_mouse_motion(self, x: float, y: float, dx: float, dy: float) -> None:
        """pyglet : la souris bouge."""
        self._mouse_in = self._to_screen(x, y)
        self._moved_in = True
        self.device = MOUSE

    def on_mouse_drag(self, x: float, y: float, dx: float, dy: float, buttons: int,
                      modifiers: int) -> None:
        """pyglet : la souris bouge, un bouton tenu."""
        self.on_mouse_motion(x, y, dx, dy)

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int) -> None:
        """pyglet : un bouton de la souris est enfoncé (le gauche, ou le droit
        pour les ordres d'un jeu de stratégie)."""
        self._mouse_in = self._to_screen(x, y)
        if button == 1:                              # pyglet.window.mouse.LEFT
            self._clicked_in = True
            self.device = MOUSE
            self.mouse_down = True
        elif button == 4:                            # pyglet.window.mouse.RIGHT
            self._right_in = True
            self.device = MOUSE

    def on_mouse_release(self, x: float, y: float, button: int, modifiers: int) -> None:
        """pyglet : un bouton de la souris est relâché."""
        if button == 1:
            self._mouse_in = self._to_screen(x, y)
            self.mouse_down = False
            self._released_in = True

    @property
    def shift(self) -> bool:
        """Une touche Maj est-elle tenue ?"""
        return bool(self._held & {key.LSHIFT, key.RSHIFT})

    @property
    def ctrl(self) -> bool:
        """Une touche Ctrl est-elle tenue ?"""
        return bool(self._held & {key.LCTRL, key.RCTRL})

    def on_mouse_scroll(self, x: float, y: float, scroll_x: float, scroll_y: float) -> None:
        """pyglet : la molette tourne (``scroll_y`` crans, positif vers l'avant)."""
        self._mouse_in = self._to_screen(x, y)
        self._wheel_in += float(scroll_y)
        self.device = MOUSE

    def on_mouse_leave(self, x: float, y: float) -> None:
        """pyglet : la souris sort de la fenêtre."""
        self._mouse_in = None

    def release_all(self) -> None:
        """Relâche tout (la fenêtre perd le focus)."""
        self._held.clear()
        self._incoming.clear()

    # --- liaisons ---------------------------------------------------------

    def load_controls(self, player=None) -> None:
        """Relit les liaisons : moteur, section ``input`` du manifeste, puis
        ``player`` (choix du joueur ; ``None`` : ceux déjà connus)."""
        if player is not None:
            self.player_controls = controls_format.player_overrides(player) or {}
        section = self.engine.project.data.get(controls_format.SECTION)
        self.controls = controls_format.resolve(section, self.player_controls)
        self._rebuild()

    def _rebuild(self) -> None:
        self.keys = {n: set(_codes(c.keys)) for n, c in self.controls.items()}
        self.buttons = {n: set(c.buttons) for n, c in self.controls.items() if c.buttons}
        self.axes = {n: set(c.axes) for n, c in self.controls.items() if c.axes}

    def actions(self) -> list[str]:
        """Les actions du jeu, dans l'ordre (celles du moteur d'abord)."""
        return list(self.controls)

    def key_names(self, action: str) -> list[str]:
        """Touches de ``action`` (noms du format des commandes)."""
        control = self.controls.get(action)
        return list(control.keys) if control is not None else []

    def describe(self, action: str) -> str:
        """Touches de ``action`` pour le joueur (``"J, C"``)."""
        return ", ".join(controls_format.key_label(n) for n in self.key_names(action))

    def users_of(self, name: str, *, besides: str | None = None) -> list[str]:
        """Actions du jeu liées à la touche ``name`` (sauf ``besides``) ; une action
        des menus ne gêne pas une action du jeu, ni deux actions compatibles
        (voir :func:`~orvyx.core.controls.compatible`)."""
        return [a for a, c in self.controls.items() if a != besides and name in c.keys
                and not (controls_format.compatible(a, besides) if besides is not None
                         else a in controls_format.MENU_ACTIONS)]

    def set_keys(self, action: str, names: list[str]) -> bool:
        """Choix du joueur : ``action`` se déclenche avec les touches ``names``.

        Gardé dans ses préférences (événement ``"input.controls_changed"``,
        avec tous ses choix).

        Returns:
            ``False`` : action inconnue, ou aucune touche valide.
        """
        valid = [n for n in (controls_format.key_name(x) for x in names) if n]
        if action not in self.controls or not valid:
            return False
        self.player_controls.setdefault(action, {})["keys"] = list(dict.fromkeys(valid))
        self._changed()
        return True

    def set_pad(self, action: str, field_name: str, names: list[str]) -> bool:
        """Choix du joueur : ``action`` se déclenche avec ces boutons (``field_name``
        ``"buttons"``) ou ces axes (``"axes"``) de la manette.

        Ils remplacent les boutons et les gâchettes de l'action ; ses directions
        (stick, croix) restent, sauf si le choix est lui-même une direction :
        elles sont alors remplacées.

        Returns:
            ``False`` : action inconnue, champ inconnu ou aucun nom valide.
        """
        known = {"buttons": controls_format.BUTTONS, "axes": controls_format.AXES}.get(field_name)
        control = self.controls.get(action)
        if known is None or control is None:
            return False
        valid = list(dict.fromkeys(n for n in names if n in known))
        if not valid:
            return False
        directions = [a for a in control.axes if a not in TRIGGERS]
        if any(n not in TRIGGERS for n in valid if field_name == "axes"):
            directions = []
        overrides = self.player_controls.setdefault(action, {})
        overrides["buttons"] = valid if field_name == "buttons" else []
        overrides["axes"] = directions + (valid if field_name == "axes" else [])
        self._changed()
        return True

    def pad_users_of(self, field_name: str, name: str, *, besides: str | None = None) -> list[str]:
        """Comme :meth:`users_of`, pour un bouton ou un axe de la manette."""
        return [a for a, c in self.controls.items() if a != besides and name in getattr(c, field_name)
                and not (controls_format.compatible(a, besides) if besides is not None
                         else a in controls_format.MENU_ACTIONS)]

    def pad_names(self, action: str) -> list[tuple[str, str]]:
        """Boutons et axes de ``action`` : ``(champ, nom)``."""
        control = self.controls.get(action)
        if control is None:
            return []
        return [(f, n) for f in ("buttons", "axes") for n in getattr(control, f)]

    def reset_controls(self) -> None:
        """Oublie les choix du joueur : retour aux commandes du jeu."""
        self.player_controls = {}
        self._changed()

    def _changed(self) -> None:
        self.load_controls()
        self.release_all()
        self.engine.events.emit("input.controls_changed", dict(self.player_controls))

    def capture(self, callback) -> None:
        """La prochaine touche enfoncée est donnée à ``callback(nom)`` (page
        « Commandes ») au lieu de déclencher une action ; ``nom`` vaut ``None``
        pour une touche que le format ne connaît pas."""
        self._capture = lambda symbol: callback(key_name(symbol))

    def capture_pad(self, callback) -> None:
        """Le prochain bouton (ou axe) de manette enfoncé est donné à
        ``callback(champ, nom)`` (``"buttons"``/``"axes"``) au lieu de déclencher
        une action. Sert avec :meth:`capture` : le premier des deux gagne."""
        self._pad_capture = callback

    def cancel_capture(self) -> None:
        """Abandonne :meth:`capture` et :meth:`capture_pad`."""
        self._capture = None
        self._pad_capture = None

    @property
    def capturing(self) -> bool:
        """Une touche ou un bouton est-il attendu (:meth:`capture`, :meth:`capture_pad`) ?"""
        return self._capture is not None or self._pad_capture is not None

    def _deliver_pad(self, entry: tuple[str, str]) -> None:
        callback, self._pad_capture = self._pad_capture, None
        self._capture = None
        callback(*entry)

    # --- API --------------------------------------------------------------

    def bind(self, action: str, *keys: int) -> None:
        """Ajoute des touches (codes pyglet) à ``action`` pour cette partie
        (crée l'action si besoin ; non gardé)."""
        self.keys.setdefault(action, set()).update(keys)

    def is_down(self, action: str) -> bool:
        """L'action est-elle active pendant cette image ?"""
        return action in self._down

    def pressed(self, action: str) -> bool:
        """L'action vient-elle d'être déclenchée (une seule image) ?"""
        return action in self._down and action not in self._previous

    def consume(self) -> None:
        """Les actions déclenchées pendant cette image ont servi : :meth:`pressed`
        ne les rend plus jusqu'à la prochaine pression (Espace qui ferme un menu
        ou ouvre un dialogue ne fait pas aussi sauter le héros)."""
        self._previous = self._previous | self._down

    def released(self, action: str) -> bool:
        """L'action vient-elle d'être relâchée (une seule image) ?"""
        return action in self._previous and action not in self._down

    def axis(self) -> tuple[float, float]:
        """Direction demandée, en coordonnées du monde (y vers le bas).

        Clavier, croix et stick s'additionnent ; la longueur est au plus 1,
        diagonales comprises.
        """
        held = self._keys_down
        dx = float("move_right" in held) - float("move_left" in held)
        dy = float("move_down" in held) - float("move_up" in held)
        dx += self._stick[0]
        dy += self._stick[1]
        length = math.hypot(dx, dy)
        if length > 1.0:
            dx, dy = dx / length, dy / length
        return dx, dy

    def driving(self) -> tuple[float, float]:
        """Volant et gaz d'un véhicule : ``(steer, throttle)``, chacun de -1 à 1,
        sans réduire les diagonales (on accélère et on tourne à fond ensemble).
        Haut accélère, bas freine ; le stick s'ajoute aux touches, et les
        gâchettes de la manette aussi (droite : gaz, gauche : frein), dosées."""
        held = self._keys_down
        steer = float("move_right" in held) - float("move_left" in held) + self._stick[0]
        throttle = float("move_up" in held) - float("move_down" in held) - self._stick[1]
        throttle += self._triggers[1] - self._triggers[0]
        return max(-1.0, min(1.0, steer)), max(-1.0, min(1.0, throttle))

    # --- manettes ---------------------------------------------------------

    def triggers(self) -> tuple[float, float]:
        """Gâchettes gauche et droite de la manette, de 0 à 1 (la plus enfoncée
        des manettes branchées)."""
        return self._triggers

    def _read_controllers(self) -> tuple[set[str], set[str], tuple[float, float]]:
        """Boutons enfoncés, axes actifs et direction analogique (stick gauche + croix) ;
        retient l'enfoncement des gâchettes (:meth:`triggers`)."""
        buttons: set[str] = set()
        axes: set[str] = set()
        sx = sy = 0.0
        left = right = 0.0
        for controller in self.controllers:
            for name in controls_format.BUTTONS:
                if getattr(controller, name, False) is True:
                    buttons.add(name)
            for name in ("lefttrigger", "righttrigger"):
                value = getattr(controller, name, 0.0)
                if not isinstance(value, (int, float)) or isinstance(value, bool):
                    continue
                if value > STICK_ACTION:
                    axes.add(name)
                pressure = float(value) if value > TRIGGER_DEADZONE else 0.0
                if name == "lefttrigger":
                    left = max(left, pressure)
                else:
                    right = max(right, pressure)
            for stick in ("leftstick", "rightstick", "dpad"):
                vec = getattr(controller, stick, None)
                if vec is None or math.hypot(vec[0], vec[1]) < DEADZONE:
                    continue
                for side, active in (("left", vec[0] < -STICK_ACTION),
                                     ("right", vec[0] > STICK_ACTION),
                                     ("up", vec[1] > STICK_ACTION),       # pyglet : y vers le haut
                                     ("down", vec[1] < -STICK_ACTION)):
                    if active:
                        axes.add(f"{stick}_{side}")
                if stick != "rightstick":
                    sx += vec[0]
                    sy -= vec[1]
        self._triggers = (min(1.0, left), min(1.0, right))
        return buttons, axes, (sx, sy)
