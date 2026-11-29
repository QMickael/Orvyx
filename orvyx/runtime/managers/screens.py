"""ScreenManager : pile d'écrans (titre, jeu, pause, options).

L'écran du dessus reçoit les entrées. Un écran qui « met le jeu en pause »
(tous sauf :class:`GameScreen`) arrête les managers ``pausable`` : le monde
se fige sous le menu. L'UIManager dessine le menu de l'écran du dessus.

Navigation des menus : ``move_up`` / ``move_down`` choisissent, ``confirm``
valide, ``cancel`` (ou ``pause``, donc Échap) revient en arrière, sauf au
menu titre.

Le menu titre n'est montré que si le projet l'active (``"title_screen": true``
dans la section ``engine`` du manifeste) : sinon F5 mène droit au jeu.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)


@dataclass
class MenuItem:
    """Une ligne de menu.

    Attributes:
        label: texte, ou fonction qui le donne (valeur qui change : « Plein écran : oui »).
        action: appelée quand la ligne est validée.
    """

    label: str | Callable[[], str]
    action: Callable[[], None]

    @property
    def text(self) -> str:
        """Texte affiché."""
        return self.label() if callable(self.label) else self.label


class Screen:
    """Un écran de la pile.

    Attributes:
        name: identifiant (``"game"``, ``"pause"``…).
        title: titre affiché au-dessus du menu.
        pauses_game: fige le monde tant qu'il est au-dessus de la pile.
        opaque: cache entièrement le jeu (sinon il reste visible, assombri).
        items: lignes du menu (vide : pas de menu).
        selected: ligne choisie.
    """

    name = "screen"
    title = ""
    pauses_game = True
    opaque = False
    can_go_back = True

    def __init__(self, manager: ScreenManager) -> None:
        self.manager = manager
        self.engine = manager.engine
        self.items: list[MenuItem] = []
        self.selected = 0

    def on_enter(self) -> None:
        """L'écran arrive au-dessus de la pile."""

    def update(self, dt: float) -> None:
        """Parcourt le menu avec les actions de l'InputManager."""
        if not self.items:
            return
        inp = self.engine.input
        if inp.pressed("move_down"):
            self.selected = (self.selected + 1) % len(self.items)
        elif inp.pressed("move_up"):
            self.selected = (self.selected - 1) % len(self.items)
        elif inp.pressed("confirm"):
            self.items[self.selected].action()
        elif (inp.pressed("cancel") or inp.pressed("pause")) and self.can_go_back:
            self.manager.pop()


class GameScreen(Screen):
    """Le jeu lui-même : toujours au fond de la pile ; ``pause`` ouvre la pause."""

    name = "game"
    pauses_game = False

    def update(self, dt: float) -> None:
        """Ouvre la pause sur l'action ``pause``."""
        if self.engine.input.pressed("pause"):
            self.manager.push(PauseScreen(self.manager))


class TitleScreen(Screen):
    """Menu titre : nouvelle partie, options, quitter."""

    name = "title"
    opaque = True
    can_go_back = False

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        self.title = self.engine.project.title
        self.items = [
            MenuItem("Nouvelle partie", self.new_game),
            MenuItem("Options", lambda: manager.push(OptionsScreen(manager))),
            MenuItem("Quitter", self.engine.quit),
        ]

    def new_game(self) -> None:
        """Lance le jeu ; après une partie, repart de la première scène."""
        if self.manager.played:
            level = getattr(self.engine, "level", None)
            if level is not None:
                level.goto(0)
        self.manager.played = True
        self.manager.reset()


class PauseScreen(Screen):
    """Pause : reprendre, options, menu principal (s'il existe) ou quitter."""

    name = "pause"
    title = "Pause"

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        self.items = [
            MenuItem("Reprendre", manager.pop),
            MenuItem("Options", lambda: manager.push(OptionsScreen(manager))),
        ]
        if self.engine.project.title_screen:
            self.items.append(MenuItem("Menu principal", manager.show_title))
        self.items.append(MenuItem("Quitter le jeu", self.engine.quit))

    def update(self, dt: float) -> None:
        """L'action ``pause`` referme la pause."""
        if self.engine.input.pressed("pause"):
            self.manager.pop()
            return
        super().update(dt)


class OptionsScreen(Screen):
    """Options : plein écran."""

    name = "options"
    title = "Options"

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        self.opaque = manager.top is not None and manager.top.opaque
        self.items = [
            MenuItem(lambda: "Plein écran : " + ("oui" if self.fullscreen else "non"),
                     self.toggle_fullscreen),
            MenuItem("Retour", manager.pop),
        ]

    @property
    def fullscreen(self) -> bool:
        """La fenêtre est-elle en plein écran ?"""
        window = self.engine.window
        return bool(window is not None and window.fullscreen)

    def toggle_fullscreen(self) -> None:
        """Passe en plein écran ou en revient."""
        window = self.engine.window
        if window is not None:
            window.set_fullscreen(not window.fullscreen)


class ScreenManager(Manager):
    """Pile d'écrans ; l'écran du dessus est actif.

    Événements : publie ``"screen.changed"`` (top) quand la pile change.

    Attributes:
        stack: les écrans, du fond (le jeu) au dessus.
        played: une partie a-t-elle déjà été lancée depuis le menu titre ?
    """

    name = "screens"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.stack: list[Screen] = []
        self.played = False

    def setup(self) -> None:
        """Le jeu au fond de la pile, le menu titre par-dessus si le projet l'active."""
        self.stack = [GameScreen(self)]
        if self.engine.project.title_screen:
            self.push(TitleScreen(self))
        else:
            self.played = True
            self._changed()

    def update(self, dt: float) -> None:
        """Fait réagir l'écran du dessus, puis règle la pause du moteur."""
        top = self.top
        if top is not None:
            top.update(dt)
        self._apply_pause()

    def shutdown(self) -> None:
        """Vide la pile."""
        self.stack.clear()
        self.engine.paused = False

    # --- API --------------------------------------------------------------

    @property
    def top(self) -> Screen | None:
        """L'écran actif."""
        return self.stack[-1] if self.stack else None

    def push(self, screen: Screen) -> None:
        """Pose ``screen`` au-dessus de la pile."""
        self.stack.append(screen)
        screen.on_enter()
        self._changed()

    def pop(self) -> Screen | None:
        """Retire l'écran du dessus (jamais le jeu, au fond)."""
        if len(self.stack) <= 1:
            return None
        screen = self.stack.pop()
        self.stack[-1].on_enter()
        self._changed()
        return screen

    def reset(self) -> None:
        """Retire tous les menus : retour au jeu."""
        del self.stack[1:]
        self._changed()

    def show_title(self) -> None:
        """Revient au menu titre."""
        del self.stack[1:]
        self.push(TitleScreen(self))

    @property
    def names(self) -> list[str]:
        """Noms des écrans, du fond au dessus."""
        return [s.name for s in self.stack]

    # --- interne ----------------------------------------------------------

    def _apply_pause(self) -> None:
        top = self.top
        self.engine.paused = bool(top is not None and top.pauses_game)

    def _changed(self) -> None:
        self._apply_pause()
        log.debug("Écrans : %s", self.names)
        self.engine.events.emit("screen.changed", self.top)
