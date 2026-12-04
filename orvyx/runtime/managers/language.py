"""LanguageManager : langues du jeu.

Les langues du jeu sont celles du manifeste (section ``i18n`` : ``default``
et ``languages``). Les textes de chaque langue sont dans le fichier
``lang/<code>.json`` du projet :

.. code-block:: json

    {
      "language": "Français",
      "texts": {"Le village de Clairval": "Le village de Clairval"},
      "dialogues": {"ancien": ["Ah, te voilà enfin réveillé !", "…"]}
    }

- ``texts`` : textes isolés (titre du jeu, noms des personnages…). La clé
  est un identifiant libre, ou le texte lui-même dans la langue par défaut :
  un texte sans traduction s'affiche tel quel.
- ``dialogues`` : les répliques de chaque dialogue, avec éventuellement des
  choix, des conditions et des actions (voir :mod:`orvyx.core.dialogue`).

Les textes du moteur (menus, barre de vie) ont leur traduction intégrée en
français et en anglais (:data:`BUILTIN_TEXTS`) ; un fichier de langue peut
les remplacer (clé ``"menu.resume"``…) ou en ajouter une autre langue.

Hors jeu exporté, un fichier de langue modifié pendant le jeu est relu : la
réplique corrigée s'affiche au dialogue suivant (événement ``"language.reloaded"``).
"""

from __future__ import annotations

import json
import logging

from orvyx.core import dialogue as dialogue_format
from orvyx.core.language import LANGUAGE_NAMES
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.paths import is_frozen

log = logging.getLogger(__name__)

#: Dossier des fichiers de langue, dans le projet.
LANG_FOLDER = "lang"

#: Intervalle de surveillance des fichiers de langue (secondes).
WATCH_INTERVAL = 0.5

#: Langue de secours des textes du moteur.
FALLBACK = "en"

#: Textes du moteur. ``{nom}`` : valeur passée à :meth:`LanguageManager.text`.
BUILTIN_TEXTS: dict[str, dict[str, str]] = {
    "fr": {
        "menu.continue": "Continuer",
        "menu.new_game": "Nouvelle partie",
        "menu.options": "Options",
        "menu.quit": "Quitter",
        "menu.pause": "Pause",
        "menu.resume": "Reprendre",
        "menu.save": "Sauvegarder",
        "menu.saved": "Partie sauvegardée",
        "menu.save_failed": "Sauvegarde impossible",
        "menu.main_menu": "Menu principal",
        "menu.quit_game": "Quitter le jeu",
        "menu.back": "Retour",
        "options.fullscreen": "Plein écran : {value}",
        "options.language": "Langue : {value}",
        "options.music": "Musique : {value} %",
        "options.sounds": "Sons : {value} %",
        "common.yes": "oui",
        "common.no": "non",
        "hud.health": "PV {current} / {maximum}",
    },
    "en": {
        "menu.continue": "Continue",
        "menu.new_game": "New game",
        "menu.options": "Options",
        "menu.quit": "Quit",
        "menu.pause": "Pause",
        "menu.resume": "Resume",
        "menu.save": "Save",
        "menu.saved": "Game saved",
        "menu.save_failed": "Could not save",
        "menu.main_menu": "Main menu",
        "menu.quit_game": "Quit game",
        "menu.back": "Back",
        "options.fullscreen": "Fullscreen: {value}",
        "options.language": "Language: {value}",
        "options.music": "Music: {value}%",
        "options.sounds": "Sounds: {value}%",
        "common.yes": "on",
        "common.no": "off",
        "hud.health": "HP {current} / {maximum}",
    },
}


def builtin_text(key: str, language: str = FALLBACK, **values) -> str:
    """Texte du moteur ``key`` dans ``language`` (sinon en anglais, sinon la clé)."""
    text = BUILTIN_TEXTS.get(language, {}).get(key) or BUILTIN_TEXTS[FALLBACK].get(key, key)
    return _format(text, values)


def _format(text: str, values: dict) -> str:
    if not values:
        return text
    try:
        return text.format(**values)
    except (KeyError, IndexError, ValueError):
        log.warning("Texte mal formé : %r", text)
        return text


class LanguageManager(Manager):
    """Langue courante et traduction des textes.

    Événements : publie ``"language.changed"`` (code) quand la langue change,
    ``"language.reloaded"`` (code) quand son fichier a été modifié et relu.

    Attributes:
        current: code de la langue courante (``"fr"``).
        default: langue par défaut du projet.
        languages: langues proposées, dans l'ordre du manifeste.
        watch: relire les fichiers modifiés pendant le jeu (désactivé dans
            un jeu exporté).
    """

    name = "language"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        project = engine.project
        self.default = project.default_language
        self.languages: list[str] = project.languages
        self.current = self.default
        self._files: dict[str, dict] = {}
        self.watch = not is_frozen()
        self._stamps: dict[str, tuple[int, int]] = {}
        self._watch_clock = 0.0

    def setup(self) -> None:
        """Lit les fichiers de langue du projet."""
        self._files = {code: self._read(code) for code in self.languages}
        self._stamps = {code: self._stamp(code) for code in self.languages}

    def update(self, dt: float) -> None:
        """Relit les fichiers de langue modifiés (toutes les demi-secondes)."""
        if not self.watch:
            return
        self._watch_clock += dt
        if self._watch_clock >= WATCH_INTERVAL:
            self._watch_clock = 0.0
            self.reload_changed()

    def reload_changed(self) -> list[str]:
        """Relit les fichiers de langue modifiés depuis leur lecture.

        Un fichier devenu illisible (JSON en cours d'écriture) laisse en place
        l'ancienne version.

        Returns:
            Les codes des langues relues.
        """
        changed = [code for code in self.languages if self._stamps.get(code) != self._stamp(code)]
        reloaded = []
        for code in changed:
            self._stamps[code] = self._stamp(code)
            data = self._read(code)
            if not data and self._stamps[code] != (0, 0):
                log.warning("Fichier de langue %s illisible : l'ancienne version continue", code)
                continue
            self._files[code] = data
            reloaded.append(code)
            log.info("Fichier de langue relu : %s", code)
            self.engine.events.emit("language.reloaded", code)
        return reloaded

    def shutdown(self) -> None:
        """Oublie les textes lus."""
        self._files.clear()

    # --- API --------------------------------------------------------------

    def text(self, key: str, **values) -> str:
        """Texte ``key`` dans la langue courante, ``{nom}`` remplacés par ``values``.

        Cherche dans le fichier de la langue courante, les textes du moteur de
        cette langue, puis la langue par défaut ; à défaut, ``key`` lui-même.
        """
        for code in dict.fromkeys((self.current, self.default)):
            text = self._files.get(code, {}).get("texts", {}).get(key)
            if text is None:
                text = BUILTIN_TEXTS.get(code, {}).get(key)
            if isinstance(text, str) and text:      # vide : pas encore traduit
                return _format(text, values)
        return _format(BUILTIN_TEXTS[FALLBACK].get(key, key), values)

    def dialogue(self, key: str) -> list:
        """Étapes du dialogue ``key`` dans la langue courante (vide si absent).

        Dialogue à choix (voir :mod:`orvyx.core.dialogue`) : la structure est
        celle de la langue par défaut, les textes ceux de la langue courante
        (à défaut, ceux de la langue par défaut). Ancien format (liste de
        répliques) : comme :meth:`lines`.
        """
        structure = self._dialogue_value(self.default, key)
        if structure is None or not dialogue_format.is_branched(structure):
            translated = self._dialogue_value(self.current, key)
            if translated is not None and dialogue_format.is_branched(translated) \
                    and structure is None:
                return dialogue_format.as_steps(translated)
            return self.lines(key)
        return dialogue_format.localized(structure, self._dialogue_value(self.current, key))

    def has_dialogue(self, key: str) -> bool:
        """Le dialogue ``key`` existe-t-il (dans une des langues du jeu) ?"""
        return any(self._dialogue_value(code, key) is not None for code in self.languages)

    def _dialogue_value(self, code: str, key: str):
        dialogues = self._files.get(code, {}).get("dialogues", {})
        return dialogues.get(key) if isinstance(dialogues, dict) else None

    def lines(self, key: str) -> list[str]:
        """Répliques du dialogue ``key`` (langue courante, sinon par défaut ; vide si absent).

        Pour un dialogue à choix : tous ses textes, dans l'ordre du fichier."""
        structure = self._dialogue_value(self.default, key)
        if structure is not None and dialogue_format.is_branched(structure):
            return [t for t in dialogue_format.texts(self.dialogue(key)) if t]
        for code in dict.fromkeys((self.current, self.default)):
            value = self._files.get(code, {}).get("dialogues", {}).get(key)
            if isinstance(value, str):
                return [value]
            if isinstance(value, list) and value:
                return [str(line) for line in value]
        return []

    def name_of(self, code: str) -> str:
        """Nom affiché de la langue ``code``."""
        name = self._files.get(code, {}).get("language")
        return str(name) if name else LANGUAGE_NAMES.get(code, code)

    def set_language(self, code: str) -> bool:
        """Passe à la langue ``code`` (une de :attr:`languages`).

        Returns:
            ``False`` si le projet ne propose pas cette langue.
        """
        if code not in self.languages:
            return False
        if code != self.current:
            self.current = code
            self.engine.events.emit("language.changed", code)
        return True

    def cycle(self, step: int = 1) -> None:
        """Passe à la langue suivante (``step`` = -1 : précédente)."""
        if self.languages:
            i = self.languages.index(self.current) if self.current in self.languages else 0
            self.set_language(self.languages[(i + step) % len(self.languages)])

    # --- interne ----------------------------------------------------------

    def _stamp(self, code: str) -> tuple[int, int]:
        try:
            st = (self.engine.project.root / LANG_FOLDER / f"{code}.json").stat()
        except OSError:
            return (0, 0)
        return (st.st_mtime_ns, st.st_size)

    def _read(self, code: str) -> dict:
        path = self.engine.project.root / LANG_FOLDER / f"{code}.json"
        if not path.is_file():
            return {}
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as e:
            log.warning("Fichier de langue illisible (%s) : %s", path, e)
            return {}
        if not isinstance(data, dict):
            log.warning("Fichier de langue mal formé (%s) : objet JSON attendu", path)
            return {}
        return data
