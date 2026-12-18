"""SoundManager : musique et bruitages.

- **Musique** : une seule à la fois, jouée en boucle. Une entité de la scène
  dont le composant ``AudioSource`` est en lecture automatique et en boucle
  donne la musique de la scène ; si la scène suivante a la même, elle continue
  sans reprendre au début. Une scène sans musique la coupe.
- **Bruitages** : :meth:`SoundManager.play` ; un ``AudioSource`` en lecture
  automatique sans boucle est joué une fois à l'arrivée dans la scène.
- **Sons de l'interface** : ceux du manifeste (``"sounds"`` dans la section
  ``engine``) : ``menu`` (changer de ligne), ``confirm`` (valider),
  ``dialog`` (nouvelle réplique), ``jump`` (le joueur saute), ``pickup``
  (objet ramassé), ``checkpoint`` (point de reprise atteint), ``hit`` (une
  entité est touchée).

Deux volumes, réglables dans le menu Options : musique et bruitages (0 à 1) ;
chaque changement publie ``"sound.volume_changed"`` (``"music"`` ou
``"sound"``, valeur), que le PreferencesManager garde pour le prochain lancement.
Sans fenêtre (tests), rien n'est joué, mais l'état est tenu à jour.
"""

from __future__ import annotations

import logging
from pathlib import Path

from orvyx.core.scene import SceneDocument
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Un même bruitage positionné (:meth:`SoundManager.play_at`) ne repart pas
#: avant ce délai (secondes) : dix bûcherons ne font pas dix coups à la fois.
REPEAT_GAP = 0.12
#: Bruitages joués en même temps, au plus.
MAX_PLAYING = 16
#: Événement → son de l'interface (clé de ``engine.sounds``).
UI_EVENTS = {"menu.moved": "menu", "menu.confirmed": "confirm", "dialog.line": "dialog",
             "entity.jumped": "jump", "pickup.collected": "pickup",
             "checkpoint.reached": "checkpoint", "health.hit": "hit"}


def _clamp(value: float) -> float:
    return max(0.0, min(1.0, round(float(value), 2)))


class SoundManager(Manager):
    """Lecture de la musique et des bruitages.

    Attributes:
        active: une fenêtre est là : le son est vraiment joué.
        music: fichier de la musique en cours (``None`` : silence).
        music_volume: volume de la musique (0 à 1).
        sound_volume: volume des bruitages (0 à 1).
        last_sound: dernier bruitage demandé.
    """

    name = "sound"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.active = False
        self.music: Path | None = None
        self.music_volume = 1.0
        self.sound_volume = 1.0
        self.last_sound: Path | None = None
        self._music_gain = 1.0
        self._music_player = None
        self._players: list = []
        self._sources: dict[Path, object | None] = {}
        self._clock = 0.0
        self._last_played: dict[str, float] = {}

    def setup(self) -> None:
        """Écoute les scènes et l'interface ; le son n'est joué qu'avec une fenêtre."""
        self.active = self.engine.window is not None
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        for event, sound in UI_EVENTS.items():
            events.subscribe(event, lambda *_, s=sound: self.play_ui(s))

    def update(self, dt: float) -> None:
        """Libère les bruitages terminés."""
        self._clock += dt
        if self._players:
            finished = [p for p in self._players if not p.playing]
            for player in finished:
                self._players.remove(player)
                player.delete()

    def shutdown(self) -> None:
        """Arrête tout."""
        self.stop_music()
        for player in self._players:
            player.delete()
        self._players.clear()
        self._sources.clear()

    # --- musique ----------------------------------------------------------

    def play_music(self, path: str | Path, volume: float = 1.0) -> None:
        """Joue ``path`` en boucle (rien ne change si c'est déjà la musique en cours)."""
        real = self.engine.resources.resolve(path)
        self._music_gain = _clamp(volume)
        if real == self.music:
            self._apply_music_volume()
            return
        self.stop_music()
        self.music = real
        if not self.active:
            return
        try:
            import pyglet

            source = pyglet.media.load_audio(str(real), streaming=True)
            player = pyglet.media.AudioPlayer()
            player.queue(source)
            player.loop = True
            self._music_player = player
            self._apply_music_volume()
            player.play()
        except Exception as e:  # noqa: BLE001 — une musique illisible ne doit pas arrêter le jeu
            log.warning("Musique illisible (%s) : %s", real, e)
            self._music_player = None

    def stop_music(self) -> None:
        """Coupe la musique."""
        if self._music_player is not None:
            self._music_player.delete()
            self._music_player = None
        self.music = None

    # --- bruitages --------------------------------------------------------

    def play(self, path: str | Path, volume: float = 1.0) -> None:
        """Joue le bruitage ``path`` une fois."""
        real = self.engine.resources.resolve(path)
        self.last_sound = real
        if not self.active or self.sound_volume <= 0:
            return
        source = self._source(real)
        if source is None:
            return
        try:
            player = source.play()
            player.volume = _clamp(volume) * self.sound_volume
            self._players.append(player)
        except Exception as e:  # noqa: BLE001
            log.warning("Son impossible à jouer (%s) : %s", real, e)

    def play_at(self, path: str | Path, x: float, y: float, volume: float = 1.0) -> bool:
        """Joue le bruitage ``path`` d'une chose en ``(x, y)`` (monde), si le
        joueur la voit : dans la vue, hors du brouillard. Le même bruitage ne
        repart pas avant :data:`REPEAT_GAP` secondes.

        Returns:
            ``True`` s'il est joué (ou le serait, sans fenêtre).
        """
        if not path:
            return False
        camera = getattr(self.engine, "camera", None)
        if camera is not None and not camera.on_screen(x, y, 32.0):
            return False
        fog = getattr(self.engine, "fog", None)
        visible = getattr(fog, "visible_at", None) if fog is not None and fog.active else None
        if visible is not None and not visible(x, y):
            return False
        key = str(path)
        if self._clock - self._last_played.get(key, -1e9) < REPEAT_GAP \
                or len(self._players) >= MAX_PLAYING:
            return False
        self._last_played[key] = self._clock
        self.play(path, volume)
        return True

    def play_ui(self, name: str) -> None:
        """Joue le son d'interface ``name`` du manifeste, s'il y en a un."""
        path = self.engine.project.sounds.get(name)
        if path:
            self.play(path)

    # --- volumes ----------------------------------------------------------

    def set_music_volume(self, value: float) -> None:
        """Volume de la musique, de 0 à 1."""
        self.music_volume = _clamp(value)
        self._apply_music_volume()
        self.engine.events.emit("sound.volume_changed", "music", self.music_volume)

    def set_sound_volume(self, value: float) -> None:
        """Volume des bruitages, de 0 à 1."""
        self.sound_volume = _clamp(value)
        self.engine.events.emit("sound.volume_changed", "sound", self.sound_volume)

    # --- interne ----------------------------------------------------------

    def _apply_music_volume(self) -> None:
        if self._music_player is not None:
            self._music_player.volume = self._music_gain * self.music_volume

    def _source(self, path: Path):
        if path not in self._sources:
            try:
                import pyglet

                self._sources[path] = pyglet.media.load_audio(str(path), streaming=False)
            except Exception as e:  # noqa: BLE001
                log.warning("Son illisible (%s) : %s", path, e)
                self._sources[path] = None
        return self._sources[path]

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        music = None
        for entity in scene.all_entities():
            source = entity.get_component("AudioSource")
            if source is None:
                continue
            props = source.props
            asset = props.get("asset")
            if not asset or not props.get("autoplay", False):
                continue
            volume = float(props.get("volume", 1.0))
            if props.get("loop", False):
                if music is None:
                    music = (asset, volume)
            else:
                self.play(asset, volume)
        if music is None:
            self.stop_music()
        else:
            self.play_music(*music)
