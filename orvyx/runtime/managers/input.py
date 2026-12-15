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
        self._capture = None                   # fonction qui reçoit la prochaine touche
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
        self._mouse_in: tuple[float, float] | None = None
        self._moved_in = False
        self._clicked_in = False
        self.load_controls()

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Applique les choix du joueur, écoute le clavier de la fenêtre et
        ouvre les manettes branchées."""
        preferences = getattr(self.engine, "preferences", None)
        if preferences is not None:
            self.load_controls(preferences.controls)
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
                             on_mouse_leave=self.on_mouse_leave)
        try:
            import pyglet

            for controller in pyglet.input.get_controllers():
                controller.open()
                self.controllers.append(controller)
        except Exception as e:  # noqa: BLE001 — pas de manette n'empêche pas de jouer
            log.info("Manettes indisponibles : %s", e)

    def update(self, dt: float) -> None:
        """Fige l'état des actions pour cette image."""
        self._previous = self._down
        held = self._held | self._incoming
        self._incoming.clear()
        down = {action for action, keys in self.keys.items() if keys & held}
        buttons, axes, stick = self._read_controllers()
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
        self.mouse = self._mouse_in

    def shutdown(self) -> None:
        """Ferme les manettes."""
        for controller in self.controllers:
            try:
                controller.close()
            except Exception:  # noqa: BLE001
                pass
        self.controllers.clear()
        self.release_all()

    # --- événements de la fenêtre -----------------------------------------

    def on_key_press(self, symbol: int, modifiers: int) -> bool | None:
        """pyglet : une touche est enfoncée.

        Returns:
            ``True`` (événement traité) pour Échap : la fenêtre ne se ferme pas.
        """
        if self._capture is not None:
            capture, self._capture = self._capture, None
            capture(symbol)                    # la touche choisie ne déclenche rien
            return True
        self._held.add(symbol)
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

    def on_mouse_drag(self, x: float, y: float, dx: float, dy: float, buttons: int,
                      modifiers: int) -> None:
        """pyglet : la souris bouge, un bouton tenu."""
        self.on_mouse_motion(x, y, dx, dy)

    def on_mouse_press(self, x: float, y: float, button: int, modifiers: int) -> None:
        """pyglet : un bouton de la souris est enfoncé (seul le gauche compte)."""
        self._mouse_in = self._to_screen(x, y)
        if button == 1:                              # pyglet.window.mouse.LEFT
            self._clicked_in = True
            self.mouse_down = True

    def on_mouse_release(self, x: float, y: float, button: int, modifiers: int) -> None:
        """pyglet : un bouton de la souris est relâché."""
        if button == 1:
            self.mouse_down = False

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

    def cancel_capture(self) -> None:
        """Abandonne :meth:`capture`."""
        self._capture = None

    @property
    def capturing(self) -> bool:
        """Une touche est-elle attendue (:meth:`capture`) ?"""
        return self._capture is not None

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
        Haut accélère, bas freine ; le stick s'ajoute aux touches."""
        held = self._keys_down
        steer = float("move_right" in held) - float("move_left" in held) + self._stick[0]
        throttle = float("move_up" in held) - float("move_down" in held) - self._stick[1]
        return max(-1.0, min(1.0, steer)), max(-1.0, min(1.0, throttle))

    # --- manettes ---------------------------------------------------------

    def _read_controllers(self) -> tuple[set[str], set[str], tuple[float, float]]:
        """Boutons enfoncés, axes actifs et direction analogique (stick gauche + croix)."""
        buttons: set[str] = set()
        axes: set[str] = set()
        sx = sy = 0.0
        for controller in self.controllers:
            for name in controls_format.BUTTONS:
                if getattr(controller, name, False) is True:
                    buttons.add(name)
            for name in ("lefttrigger", "righttrigger"):
                value = getattr(controller, name, 0.0)
                if isinstance(value, (int, float)) and value > STICK_ACTION:
                    axes.add(name)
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
        return buttons, axes, (sx, sy)
