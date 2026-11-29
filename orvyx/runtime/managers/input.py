"""InputManager : clavier et manettes, ramenés à des actions nommées.

Le jeu ne lit pas les touches mais des actions (``move_left``, ``confirm``…),
chacune liée à des touches et des boutons de manette. Par défaut :

=============  ===============================  ==================
Action         Clavier                          Manette
=============  ===============================  ==================
move_up        ↑, W (QWERTY), Z (AZERTY)        stick gauche, croix
move_down      ↓, S                             stick gauche, croix
move_left      ←, A (QWERTY), Q (AZERTY)        stick gauche, croix
move_right     →, D                             stick gauche, croix
confirm        Entrée, Espace                   A
cancel         Retour arrière, X                B
pause          P, Échap                         Start
=============  ===============================  ==================

Échap ouvre donc la pause au lieu de fermer la fenêtre (comportement par
défaut de pyglet) ; on quitte par le menu. Le stick et la croix déclenchent
aussi les actions ``move_*`` (pour parcourir les menus), sans fausser
:meth:`InputManager.axis`, qui garde l'inclinaison analogique.
"""

from __future__ import annotations

import logging
import math

from pyglet.window import key

from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

DEFAULT_KEYS: dict[str, tuple[int, ...]] = {
    "move_up": (key.UP, key.W, key.Z),
    "move_down": (key.DOWN, key.S),
    "move_left": (key.LEFT, key.A, key.Q),
    "move_right": (key.RIGHT, key.D),
    "confirm": (key.ENTER, key.RETURN, key.SPACE),
    "cancel": (key.BACKSPACE, key.X),
    "pause": (key.P, key.ESCAPE),
}

DEFAULT_BUTTONS: dict[str, tuple[str, ...]] = {
    "confirm": ("a",),
    "cancel": ("b",),
    "pause": ("start",),
}

#: En dessous, l'inclinaison du stick est ignorée.
DEADZONE = 0.3

#: Au-delà, le stick déclenche l'action ``move_*`` de sa direction.
STICK_ACTION = 0.5


class InputManager(Manager):
    """État des actions à chaque image.

    Les événements clavier arrivent entre deux images ; :meth:`update` (premier
    manager mis à jour) les fige pour toute l'image, si bien que
    :meth:`pressed` vaut ``True`` pendant exactement une image.
    """

    name = "input"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.keys: dict[str, set[int]] = {a: set(k) for a, k in DEFAULT_KEYS.items()}
        self.buttons: dict[str, set[str]] = {a: set(b) for a, b in DEFAULT_BUTTONS.items()}
        self.controllers: list = []
        self._held: set[int] = set()
        self._incoming: set[int] = set()
        self._down: set[str] = set()
        self._keys_down: set[str] = set()
        self._previous: set[str] = set()
        self._stick = (0.0, 0.0)

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Écoute le clavier de la fenêtre et ouvre les manettes branchées."""
        window = self.engine.window
        if window is None:
            return
        window.push_handlers(on_key_press=self.on_key_press,
                             on_key_release=self.on_key_release,
                             on_deactivate=self.release_all)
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
        buttons, stick = self._read_controllers()
        down |= {action for action, names in self.buttons.items() if names & buttons}
        self._keys_down = set(down)
        sx, sy = stick
        for action, active in (("move_left", sx < -STICK_ACTION), ("move_right", sx > STICK_ACTION),
                               ("move_up", sy < -STICK_ACTION), ("move_down", sy > STICK_ACTION)):
            if active:
                down.add(action)
        self._down = down
        self._stick = stick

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
        self._held.add(symbol)
        # Une touche enfoncée puis relâchée entre deux images compte quand même.
        self._incoming.add(symbol)
        return True if symbol == key.ESCAPE else None

    def on_key_release(self, symbol: int, modifiers: int) -> None:
        """pyglet : une touche est relâchée."""
        self._held.discard(symbol)

    def release_all(self) -> None:
        """Relâche tout (la fenêtre perd le focus)."""
        self._held.clear()
        self._incoming.clear()

    # --- API --------------------------------------------------------------

    def bind(self, action: str, *keys: int) -> None:
        """Ajoute des touches à ``action`` (crée l'action si besoin)."""
        self.keys.setdefault(action, set()).update(keys)

    def is_down(self, action: str) -> bool:
        """L'action est-elle active pendant cette image ?"""
        return action in self._down

    def pressed(self, action: str) -> bool:
        """L'action vient-elle d'être déclenchée (une seule image) ?"""
        return action in self._down and action not in self._previous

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

    # --- manettes ---------------------------------------------------------

    def _read_controllers(self) -> tuple[set[str], tuple[float, float]]:
        buttons: set[str] = set()
        sx = sy = 0.0
        for controller in self.controllers:
            for name in ("a", "b", "x", "y", "start", "back"):
                if getattr(controller, name, False):
                    buttons.add(name)
            stick = getattr(controller, "leftstick", None)
            dpad = getattr(controller, "dpad", None)
            for vec in (stick, dpad):
                if vec is None or math.hypot(vec[0], vec[1]) < DEADZONE:
                    continue
                sx += vec[0]
                sy -= vec[1]          # pyglet : y vers le haut
        return buttons, (sx, sy)
