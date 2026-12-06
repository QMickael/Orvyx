"""TransitionManager : fondu de l'écran pendant un changement de scène.

Un fondu se fait en trois temps :

1. **sortie** : l'écran se couvre de la couleur du fondu (noir par défaut)
   en ``duration`` secondes ;
2. **au noir** : les actions demandées sont faites (changer de scène,
   reprendre la sauvegarde, ouvrir le menu de défaite…), puis l'écran reste
   couvert tant que le changement n'est pas fini (le LevelManager et le
   SaveManager le font au début de l'image suivante) et pendant au moins
   :data:`HOLD_FRAMES` images : la caméra a rejoint le joueur quand l'image
   réapparaît ;
3. **entrée** : l'écran se découvre en ``duration`` secondes.

Pendant tout le fondu, les entrées du joueur sont ignorées (voir
:attr:`TransitionManager.active`). Le fondu continue quand le jeu est en
pause (un menu peut s'ouvrir pendant qu'il est noir).

Réglages : la section ``transition`` du manifeste donne le fondu par défaut
(``{"duration": 0.3, "color": "#000000"}``, ``duration`` à 0 : pas de fondu) ;
une porte (propriétés ``transition`` et ``couleur_transition``) ou une action ``goto``
(``fade`` et ``fade_color``) le remplace.

Événements : publie ``"transition.covered"`` quand l'écran est couvert et
``"transition.done"`` à la fin du fondu.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Any

from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.camera import parse_color

log = logging.getLogger(__name__)

#: Fondu par défaut (secondes pour se couvrir, autant pour se découvrir).
DEFAULT_DURATION = 0.3
DEFAULT_COLOR = "#000000"
#: Images passées au noir au minimum, une fois le changement fait.
HOLD_FRAMES = 2
#: Calque du voile : au-dessus des menus et de l'interface.
LAYER = 1000

IDLE, OUT, HOLD, IN = "idle", "out", "hold", "in"


def fade_spec(duration: Any = None, color: Any = None) -> dict:
    """Réglages d'un fondu lus dans une porte ou une action : ``{"duration": s,
    "color": "#rrggbb"}``, sans les valeurs absentes ou invalides."""
    spec: dict = {}
    if duration not in (None, ""):
        try:
            spec["duration"] = max(0.0, float(str(duration).replace(",", ".")))
        except ValueError:
            log.warning("Durée de fondu invalide : %r", duration)
    if isinstance(color, str) and color.strip():
        spec["color"] = color.strip()
    return spec


class TransitionManager(Manager):
    """Fondu au noir (ou à une couleur) entre deux scènes.

    Attributes:
        phase: ``"idle"``, ``"out"`` (l'écran se couvre), ``"hold"`` (couvert)
            ou ``"in"`` (il se découvre).
        alpha: opacité du voile, de 0 à 1.
        color: couleur du fondu en cours, ``(r, g, b)``.
        duration: durée de chaque moitié du fondu en cours (secondes).
    """

    name = "transition"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.phase = IDLE
        self.alpha = 0.0
        self.color = parse_color(DEFAULT_COLOR)
        self.duration = DEFAULT_DURATION
        self._todo: list[Callable[[], Any]] = []
        self._held = 0
        self._veil = None

    # --- cycle de vie -----------------------------------------------------

    def update(self, dt: float) -> None:
        """Fait avancer le fondu ; au noir, fait les actions demandées."""
        if self.phase == OUT:
            self.alpha = 1.0 if self.duration <= 0 else min(1.0, self.alpha + dt / self.duration)
            if self.alpha >= 1.0:
                self._cover()
        elif self.phase == HOLD:
            self._held += 1
            if self._held >= HOLD_FRAMES and not self._changing():
                self.phase = IN
        elif self.phase == IN:
            self.alpha = 0.0 if self.duration <= 0 else max(0.0, self.alpha - dt / self.duration)
            if self.alpha <= 0.0:
                self.phase = IDLE
                self.engine.events.emit("transition.done")
        self._draw()

    def shutdown(self) -> None:
        """Retire le voile."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._veil = None
        self.phase, self.alpha, self._todo = IDLE, 0.0, []

    # --- API --------------------------------------------------------------

    @property
    def active(self) -> bool:
        """Un fondu est-il en cours (les entrées sont alors ignorées) ?"""
        return self.phase != IDLE

    @property
    def covered(self) -> bool:
        """L'écran est-il entièrement couvert (au noir) ?"""
        return self.phase == HOLD

    def default(self) -> dict:
        """Fondu par défaut du projet (section ``transition`` du manifeste)."""
        raw = self.engine.project.engine.get("transition")
        spec = {"duration": DEFAULT_DURATION, "color": DEFAULT_COLOR}
        if isinstance(raw, dict):
            spec.update(fade_spec(raw.get("duration"), raw.get("color")))
        elif raw is False:
            spec["duration"] = 0.0
        return spec

    def fade(self, then: Callable[[], Any] | None = None, *, duration: float | None = None,
             color: str | None = None) -> None:
        """Couvre l'écran, fait ``then`` au noir, puis le découvre.

        Sans fondu (durée nulle), ``then`` est fait tout de suite. Pendant un
        fondu déjà en cours, ``then`` est fait au même moment que les autres
        actions (ou tout de suite, si l'écran est déjà couvert).

        Args:
            then: ce qu'il faut faire quand l'écran est couvert.
            duration: secondes pour se couvrir (et autant pour se découvrir) ;
                ``None`` : celle du projet.
            color: ``"#rrggbb"`` ; ``None`` : celle du projet.
        """
        if self.phase == HOLD:
            if then is not None:
                self._run(then)
            return
        spec = self.default()
        length = float(spec["duration"] if duration is None else duration)
        if self.phase == IDLE and length <= 0:
            if then is not None:
                self._run(then)
            return
        if then is not None:
            self._todo.append(then)
        if self.phase == OUT:
            return                                         # il se couvre déjà
        self.duration = max(0.0, length)
        self.color = parse_color(spec["color"] if color is None else color, DEFAULT_COLOR)
        self.phase = OUT                                   # depuis IDLE, ou en se découvrant
        if self.duration <= 0:
            self.alpha = 1.0
            self._cover()

    # --- interne ----------------------------------------------------------

    def _cover(self) -> None:
        self.alpha = 1.0
        self.phase, self._held = HOLD, 0
        todo, self._todo = self._todo, []
        for action in todo:
            self._run(action)
        self.engine.events.emit("transition.covered")

    @staticmethod
    def _run(action: Callable[[], Any]) -> None:
        try:
            action()
        except Exception:  # noqa: BLE001 — un fondu ne doit pas arrêter le jeu
            log.exception("Action du fondu en échec")

    def _changing(self) -> bool:
        """Un changement de scène ou une reprise attend-il encore ?"""
        level = getattr(self.engine, "level", None)
        saves = getattr(self.engine, "saves", None)
        return bool(getattr(level, "pending", None) or getattr(saves, "pending", None))

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        if self.alpha <= 0.0:
            if self._veil is not None:
                render.remove_owner(self)
                self._veil = None
            return
        width, height = self.engine.view_size
        color = (*self.color, round(255 * self.alpha))
        if self._veil is None:
            self._veil = render.add_rect(self, 0, 0, width, height, color, layer=LAYER)
        else:
            self._veil.set(width=width, height=height, color=color)
