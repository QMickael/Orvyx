"""ScreenManager : pile d'écrans (titre, jeu, pause, options).

« Continuer » (menu titre) et « Sauvegarder » (pause) passent par le
SaveManager (:mod:`.saves`).

L'écran du dessus reçoit les entrées. Un écran qui « met le jeu en pause »
(tous sauf :class:`GameScreen`) arrête les managers ``pausable`` : le monde
se fige sous le menu. L'UIManager dessine le menu de l'écran du dessus.

Navigation des menus : ``move_up`` / ``move_down`` choisissent, ``confirm``
valide, ``move_left`` / ``move_right`` règlent une valeur (langue, volume),
``cancel`` (ou ``pause``, donc Échap) revient en arrière, sauf au menu titre.

Les textes des menus sont traduits par le LanguageManager (:mod:`.language`).

Le menu titre n'est montré que si le projet l'active (``"title_screen": true``
dans la section ``engine`` du manifeste) : sinon F5 mène droit au jeu.
"""

from __future__ import annotations

import logging
from collections.abc import Callable
from dataclasses import dataclass

from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.language import builtin_text

log = logging.getLogger(__name__)


@dataclass
class MenuItem:
    """Une ligne de menu.

    Attributes:
        label: texte, ou fonction qui le donne (valeur qui change : « Plein écran : oui »).
        action: appelée quand la ligne est validée.
        adjust: appelée avec -1 ou +1 par ``move_left`` / ``move_right``
            (valeur réglable), ``None`` sinon.
    """

    label: str | Callable[[], str]
    action: Callable[[], None]
    adjust: Callable[[int], None] | None = None

    @property
    def text(self) -> str:
        """Texte affiché."""
        return self.label() if callable(self.label) else self.label


class Screen:
    """Un écran de la pile.

    Attributes:
        name: identifiant (``"game"``, ``"pause"``…).
        title_key: clé du titre (traduit par :attr:`title`).
        pauses_game: fige le monde tant qu'il est au-dessus de la pile.
        opaque: cache entièrement le jeu (sinon il reste visible, assombri).
        items: lignes du menu (vide : pas de menu).
        selected: ligne choisie.
    """

    name = "screen"
    title_key = ""
    pauses_game = True
    opaque = False
    can_go_back = True

    def __init__(self, manager: ScreenManager) -> None:
        self.manager = manager
        self.engine = manager.engine
        self.items: list[MenuItem] = []
        self.selected = 0

    @property
    def title(self) -> str:
        """Titre affiché au-dessus du menu (traduit)."""
        return self.text(self.title_key) if self.title_key else ""

    def text(self, key: str, **values) -> str:
        """Texte ``key`` dans la langue du jeu."""
        language = getattr(self.engine, "language", None)
        if language is None:
            return builtin_text(key, **values)
        return language.text(key, **values)

    def on_enter(self) -> None:
        """L'écran arrive au-dessus de la pile."""

    def update(self, dt: float) -> None:
        """Parcourt le menu avec les actions de l'InputManager."""
        if not self.items:
            return
        inp = self.engine.input
        events = self.engine.events
        item = self.items[self.selected]
        if inp.pressed("move_down"):
            self.selected = (self.selected + 1) % len(self.items)
            events.emit("menu.moved", self)
        elif inp.pressed("move_up"):
            self.selected = (self.selected - 1) % len(self.items)
            events.emit("menu.moved", self)
        elif item.adjust is not None and (inp.pressed("move_left") or inp.pressed("move_right")):
            item.adjust(1 if inp.pressed("move_right") else -1)
            events.emit("menu.moved", self)
        elif inp.pressed("confirm"):
            events.emit("menu.confirmed", self)
            item.action()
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
    """Menu titre : continuer (s'il y a une sauvegarde), nouvelle partie,
    options, quitter."""

    name = "title"
    opaque = True
    can_go_back = False

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        saves = getattr(self.engine, "saves", None)
        self.items = []
        if saves is not None and saves.exists():
            self.items.append(MenuItem(lambda: self.text("menu.continue"), self.continue_game))
        self.items += [
            MenuItem(lambda: self.text("menu.new_game"), self.new_game),
            MenuItem(lambda: self.text("menu.options"), lambda: manager.push(OptionsScreen(manager))),
            MenuItem(lambda: self.text("menu.quit"), self.engine.quit),
        ]

    @property
    def title(self) -> str:
        """Titre du jeu (traduit si le fichier de langue le connaît)."""
        return self.text(self.engine.project.title)

    def new_game(self) -> None:
        """Lance le jeu ; après une partie, repart de la première scène."""
        if self.manager.played:
            level = getattr(self.engine, "level", None)
            if level is not None:
                level.goto(0, carry=False)
            self.engine.events.emit("game.new")
        self.manager.played = True
        self.manager.reset()

    def continue_game(self) -> None:
        """Reprend la sauvegarde ; si elle est illisible, la ligne disparaît."""
        saves = getattr(self.engine, "saves", None)
        if saves is None or not saves.load():
            self.items = [i for i in self.items if i.action != self.continue_game]
            self.selected = 0
            return
        self.manager.played = True
        self.manager.reset()


class PauseScreen(Screen):
    """Pause : reprendre, sauvegarder, options, menu principal (s'il existe)
    ou quitter.

    Attributes:
        saved: résultat de la dernière sauvegarde faite depuis ce menu
            (``None`` : pas encore sauvegardé) ; la ligne l'affiche.
    """

    name = "pause"
    title_key = "menu.pause"

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        self.saved: bool | None = None
        self.items = [MenuItem(lambda: self.text("menu.resume"), manager.pop)]
        if getattr(self.engine, "saves", None) is not None:
            self.items.append(MenuItem(self._save_label, self.save))
        self.items.append(
            MenuItem(lambda: self.text("menu.options"), lambda: manager.push(OptionsScreen(manager))))
        if self.engine.project.title_screen:
            self.items.append(MenuItem(lambda: self.text("menu.main_menu"), manager.show_title))
        self.items.append(MenuItem(lambda: self.text("menu.quit_game"), self.engine.quit))

    def save(self) -> None:
        """Sauvegarde la partie ; la ligne dit si c'est fait."""
        self.saved = self.engine.saves.save()

    def _save_label(self) -> str:
        if self.saved is None:
            return self.text("menu.save")
        return self.text("menu.saved" if self.saved else "menu.save_failed")

    def update(self, dt: float) -> None:
        """L'action ``pause`` referme la pause."""
        if self.engine.input.pressed("pause"):
            self.manager.pop()
            return
        super().update(dt)


class OptionsScreen(Screen):
    """Options : plein écran, langue (si le jeu en a plusieurs), volumes."""

    name = "options"
    title_key = "menu.options"

    def __init__(self, manager: ScreenManager) -> None:
        super().__init__(manager)
        self.opaque = manager.top is not None and manager.top.opaque
        yes_no = lambda on: self.text("common.yes" if on else "common.no")  # noqa: E731
        self.items = [
            MenuItem(lambda: self.text("options.fullscreen", value=yes_no(self.fullscreen)),
                     self.toggle_fullscreen, lambda step: self.toggle_fullscreen()),
        ]
        language = getattr(self.engine, "language", None)
        if language is not None and len(language.languages) > 1:
            self.items.append(MenuItem(
                lambda: self.text("options.language", value=language.name_of(language.current)),
                language.cycle, language.cycle))
        sound = getattr(self.engine, "sound", None)
        if sound is not None:
            self.items += [
                MenuItem(lambda: self.text("options.music", value=round(sound.music_volume * 100)),
                         lambda: sound.set_music_volume(_next_volume(sound.music_volume)),
                         lambda step: sound.set_music_volume(sound.music_volume + step * VOLUME_STEP)),
                MenuItem(lambda: self.text("options.sounds", value=round(sound.sound_volume * 100)),
                         lambda: sound.set_sound_volume(_next_volume(sound.sound_volume)),
                         lambda step: sound.set_sound_volume(sound.sound_volume + step * VOLUME_STEP)),
            ]
        self.items.append(MenuItem(lambda: self.text("menu.back"), manager.pop))

    @property
    def fullscreen(self) -> bool:
        """La fenêtre est-elle en plein écran ?"""
        window = self.engine.window
        return bool(window is not None and window.fullscreen)

    def toggle_fullscreen(self) -> None:
        """Passe en plein écran ou en revient (publie ``"window.fullscreen_changed"``)."""
        window = self.engine.window
        if window is not None:
            window.set_fullscreen(not window.fullscreen)
            self.engine.events.emit("window.fullscreen_changed", bool(window.fullscreen))


#: Pas de réglage des volumes.
VOLUME_STEP = 0.1


def _next_volume(volume: float) -> float:
    """Volume suivant quand la ligne est validée : +10 %, puis retour à 0 après 100 %."""
    return 0.0 if volume >= 1.0 - 1e-6 else volume + VOLUME_STEP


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
        """Le jeu au fond de la pile, le menu titre par-dessus si le projet l'active
        (sauf départ sur une scène choisie : « Lancer depuis cette scène »)."""
        self.stack = [GameScreen(self)]
        if self.engine.project.title_screen and not getattr(self.engine, "start_scene", None):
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
