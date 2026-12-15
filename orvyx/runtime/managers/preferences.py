"""PreferencesManager : les Options du joueur, gardées d'un lancement à l'autre.

Langue, volumes, plein écran, vibrations de la manette et touches (page « Commandes ») choisis dans
le menu Options sont écrits dans
``settings.json``, dans le dossier du joueur (:attr:`Project.user_dir
<orvyx.runtime.project.Project.user_dir>`), jamais dans le projet : un jeu
exporté n'a pas le droit d'écrire à côté de lui, et chaque joueur a ses
réglages.

Seuls les réglages que le joueur a changés sont écrits ; les autres suivent
le manifeste (langue par défaut, plein écran) et peuvent donc évoluer avec le
jeu. Un fichier illisible, une valeur invalide ou un dossier en lecture seule
n'empêchent jamais le jeu de démarrer : le réglage en cause est ignoré.

Exemple de fichier :

.. code-block:: json

    {"version": 1, "language": "en", "music_volume": 0.5, "fullscreen": true,
     "controls": {"attack": {"keys": ["K"]}}}
"""

from __future__ import annotations

import json
import logging
import os
from pathlib import Path

from orvyx.core import controls as controls_format
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Nom du fichier des réglages, dans le dossier du joueur.
SETTINGS_FILE = "settings.json"
#: Version du format du fichier.
VERSION = 1
#: Réglages gardés.
KEYS = ("language", "music_volume", "sound_volume", "fullscreen", "rumble", "controls")


def _volume(value) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return max(0.0, min(1.0, round(float(value), 2)))


class PreferencesManager(Manager):
    """Relit les Options du joueur au démarrage et les écrit quand elles changent.

    Écoute ``"language.changed"``, ``"sound.volume_changed"``,
    ``"window.fullscreen_changed"``, ``"input.rumble_changed"`` et
    ``"input.controls_changed"``.

    Le fichier est lu dès la création du moteur : la fenêtre, créée avant
    :meth:`Engine.start <orvyx.runtime.engine.Engine.start>`, s'ouvre en plein
    écran si le joueur l'a choisi (:attr:`fullscreen`).

    Attributes:
        enabled: ``False`` : ni lu ni écrit (captures d'écran : l'image ne
            dépend pas des réglages de la machine).
        values: réglages changés par le joueur (clés de :data:`KEYS`).
    """

    name = "preferences"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.enabled = True
        self.values: dict = {}
        self._loaded = False
        self._applying = False

    # --- API --------------------------------------------------------------

    @property
    def path(self) -> Path:
        """Fichier des réglages du joueur."""
        return self.engine.project.user_dir / SETTINGS_FILE

    @property
    def fullscreen(self) -> bool | None:
        """Plein écran choisi par le joueur (``None`` : celui du manifeste)."""
        self._ensure_loaded()
        return self.values.get("fullscreen")

    @property
    def rumble(self) -> bool:
        """Vibrations de la manette (vraies tant que le joueur ne les a pas coupées)."""
        self._ensure_loaded()
        return self.values.get("rumble", True)

    @property
    def controls(self) -> dict:
        """Touches choisies par le joueur (format de :mod:`orvyx.core.controls`), lues
        par l'InputManager à son démarrage."""
        self._ensure_loaded()
        return dict(self.values.get("controls") or {})

    def load(self) -> dict:
        """(Re)lit le fichier ; garde seulement les réglages valides.

        Returns:
            Les réglages lus (vide si le fichier manque ou est illisible).
        """
        self._loaded = True
        self.values = {}
        if not self.enabled:
            return self.values
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return self.values
        except (OSError, ValueError) as e:
            log.warning("Réglages du joueur illisibles (%s), ignorés : %s", self.path, e)
            return self.values
        if not isinstance(data, dict):
            log.warning("Réglages du joueur mal formés (%s), ignorés", self.path)
            return self.values
        for key in KEYS:
            if key in data:
                value = self._valid(key, data[key])
                if value is None:
                    log.warning("Réglage du joueur invalide ignoré : %s = %r", key, data[key])
                else:
                    self.values[key] = value
        return self.values

    def save(self) -> bool:
        """Écrit les réglages changés (remplacement atomique du fichier).

        Returns:
            ``False`` si l'écriture a échoué (le jeu continue).
        """
        if not self.enabled:
            return False
        path = self.path
        data = {"version": VERSION, **{k: self.values[k] for k in KEYS if k in self.values}}
        tmp = path.with_name(path.name + ".tmp")
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n",
                           encoding="utf-8")
            os.replace(tmp, path)
        except OSError as e:
            log.warning("Impossible d'écrire les réglages du joueur (%s) : %s", path, e)
            return False
        return True

    def set(self, key: str, value) -> None:
        """Retient un réglage du joueur et l'écrit (sans l'appliquer)."""
        value = self._valid(key, value)
        if value is None or self.values.get(key) == value:
            return
        if key == "controls" and not value:
            self.values.pop(key, None)            # retour aux commandes du jeu
        else:
            self.values[key] = value
        self.save()

    def reset(self) -> None:
        """Oublie les réglages du joueur (fichier supprimé) ; effet au prochain lancement."""
        self.values = {}
        if self.enabled:
            try:
                self.path.unlink(missing_ok=True)
            except OSError as e:
                log.warning("Impossible de supprimer %s : %s", self.path, e)

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """Applique les réglages lus, puis écoute leurs changements."""
        self._ensure_loaded()
        self._applying = True
        try:
            self._apply()
        finally:
            self._applying = False
        events = self.engine.events
        events.subscribe("language.changed", lambda code: self._changed("language", code))
        events.subscribe("sound.volume_changed", self._on_volume)
        events.subscribe("window.fullscreen_changed",
                         lambda on: self._changed("fullscreen", on))
        events.subscribe("input.rumble_changed", lambda on: self._changed("rumble", on))
        events.subscribe("input.controls_changed",
                         lambda controls: self._changed("controls", controls))

    # --- interne ----------------------------------------------------------

    def _ensure_loaded(self) -> None:
        if not self._loaded:
            self.load()

    def _apply(self) -> None:
        engine = self.engine
        language = getattr(engine, "language", None)
        code = self.values.get("language")
        if language is not None and code is not None and not language.set_language(code):
            log.info("Langue %r absente du jeu : langue par défaut", code)
            del self.values["language"]
        sound = getattr(engine, "sound", None)
        if sound is not None:
            if "music_volume" in self.values:
                sound.set_music_volume(self.values["music_volume"])
            if "sound_volume" in self.values:
                sound.set_sound_volume(self.values["sound_volume"])
        window = engine.window
        on = self.values.get("fullscreen")
        if window is not None and on is not None and bool(window.fullscreen) != on:
            window.set_fullscreen(on)

    def _on_volume(self, kind: str, value: float) -> None:
        self._changed(f"{kind}_volume", value)

    def _changed(self, key: str, value) -> None:
        if not self._applying:
            self.set(key, value)

    @staticmethod
    def _valid(key: str, value):
        if key == "language":
            return value if isinstance(value, str) and value else None
        if key in ("music_volume", "sound_volume"):
            return _volume(value)
        if key in ("fullscreen", "rumble"):
            return value if isinstance(value, bool) else None
        if key == "controls":
            return controls_format.player_overrides(value)
        return None
