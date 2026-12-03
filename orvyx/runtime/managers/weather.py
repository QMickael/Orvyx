"""WeatherManager : neige et pluie, avec intensité et fondus.

**Météo de la scène** : une entité dont le ``ParticleEmitter`` couvre tout
l'écran avec un effet de météo (neige ou pluie) donne la météo de la scène,
comme l'``AudioSource`` donne sa musique. Une scène sans météo (l'intérieur
d'une maison) n'en a pas : la neige s'arrête en entrant, reprend en sortant.

**Pendant la partie**, jusqu'au prochain changement de scène :

- une zone de carte avec la propriété ``meteo`` (``neige``, ``pluie``,
  ``aucune``), et au besoin ``intensite`` (1 : normale) et ``fondu``
  (secondes), change la météo quand le joueur y entre ;
- un script appelle ``self.weather("pluie", intensity=1.5, fade=3)``
  (``self.weather(None)`` : arrêt).

L'intensité multiplie le débit de l'effet : 0,5 donne une petite neige, 2 une
tempête. Le fondu fait monter ou baisser le débit peu à peu ; passer de la
neige à la pluie fait l'un et l'autre en même temps.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass

from orvyx.core.scene import SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.particles import EFFECTS, WEATHER_EFFECTS, Emitter, effect_id
from orvyx.runtime.managers.physics import map_properties

log = logging.getLogger(__name__)

#: Propriétés d'une zone : effet, intensité, durée du fondu.
WEATHER_KEYS = ("meteo", "météo", "weather")
INTENSITY_KEYS = ("intensite", "intensité", "intensity")
FADE_KEYS = ("fondu", "fade")
#: Valeurs de ``meteo`` qui arrêtent la météo.
NONE_VALUES = ("", "aucune", "aucun", "none", "stop", "rien", "beau", "clair")
#: Intensité la plus forte.
MAX_INTENSITY = 3.0
#: Fondu par défaut (secondes).
DEFAULT_FADE = 1.0


@dataclass
class Track:
    """Un effet de météo en cours (plusieurs pendant un fondu de l'un à l'autre).

    Attributes:
        effect: ``"snow"`` ou ``"rain"``.
        emitter: émetteur « tout l'écran » du ParticleManager.
        base_rate: débit pour l'intensité 1.
        intensity: intensité actuelle.
        target: intensité visée.
        speed: variation d'intensité par seconde (fondu).
    """

    effect: str
    emitter: Emitter
    base_rate: float
    intensity: float
    target: float
    speed: float = 0.0


def weather_id(name) -> str | None:
    """``"snow"``, ``"rain"`` ou ``None`` (aucune météo, ou effet qui n'en est pas)."""
    if name is None:
        return None
    eid = effect_id(str(name))
    return eid if eid in WEATHER_EFFECTS else None


def _first(props: dict, keys: tuple[str, ...]):
    return next((props[k] for k in keys if k in props), None)


class WeatherManager(Manager):
    """La météo : un effet de particules « tout l'écran » piloté.

    Événements : écoute ``"scene.loaded"`` et ``"trigger.enter"`` ; publie
    ``"weather.changed"`` (effet ou ``None``, intensité visée).

    Attributes:
        tracks: effets en cours (un seul, sauf pendant un fondu).
        scene_weather: météo de la scène, ``(effet, débit)`` ou ``None``.
    """

    name = "weather"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.tracks: list[Track] = []
        self.scene_weather: tuple[str, float] | None = None
        #: Réglages de l'émetteur de la météo de la scène (couleurs, vitesse…).
        self.scene_settings: dict | None = None

    def setup(self) -> None:
        """Écoute les scènes (après le ParticleManager, qui les vide) et les zones."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("trigger.enter", self._on_trigger)

    def update(self, dt: float) -> None:
        """Avance les fondus ; un effet éteint est retiré."""
        for track in list(self.tracks):
            if track.intensity != track.target:
                step = track.speed * dt if track.speed > 0 else abs(track.target - track.intensity)
                if track.intensity < track.target:
                    track.intensity = min(track.target, track.intensity + step)
                else:
                    track.intensity = max(track.target, track.intensity - step)
                self._apply(track)
            if track.intensity <= 0 and track.target <= 0:
                self._particles().stop(track.emitter)
                self.tracks.remove(track)

    def shutdown(self) -> None:
        """Oublie la météo."""
        self.tracks.clear()
        self.scene_weather = None
        self.scene_settings = None

    # --- API --------------------------------------------------------------

    @property
    def effect(self) -> str | None:
        """Météo visée (``"snow"``, ``"rain"``) ; ``None`` : aucune."""
        return next((t.effect for t in self.tracks if t.target > 0), None)

    @property
    def intensity(self) -> float:
        """Intensité actuelle de la météo visée (0 : aucune)."""
        return next((t.intensity for t in self.tracks if t.target > 0), 0.0)

    def set(self, effect: str | None, intensity: float = 1.0,
            fade: float = DEFAULT_FADE) -> bool:
        """Change la météo.

        Args:
            effect: ``"neige"``/``"snow"``, ``"pluie"``/``"rain"`` ; ``None``,
                ``""`` ou ``"aucune"`` : plus de météo.
            intensity: 1 : normale (débit de l'effet) ; de 0 à 3.
            fade: durée du fondu en secondes (0 : tout de suite).

        Returns:
            ``False`` si ``effect`` n'est pas une météo connue (rien ne change).
        """
        if effect is not None and str(effect).strip().lower() in NONE_VALUES:
            effect = None
        eid = weather_id(effect)
        if effect is not None and eid is None:
            log.warning("Météo inconnue : %s (neige, pluie ou aucune)", effect)
            return False
        intensity = max(0.0, min(MAX_INTENSITY, float(intensity)))
        if eid is None:
            intensity = 0.0
        fade = max(0.0, float(fade))
        for track in self.tracks:
            if track.effect != eid:
                self._aim(track, 0.0, fade)
        if eid is not None and intensity > 0:
            track = next((t for t in self.tracks if t.effect == eid), None)
            if track is None:
                track = self._start(eid, 0.0 if fade > 0 else intensity, prefill=False)
            self._aim(track, intensity, fade)
        self.engine.events.emit("weather.changed", eid if intensity > 0 else None, intensity)
        return True

    def stop(self, fade: float = DEFAULT_FADE) -> None:
        """Arrête la météo (en fondu)."""
        self.set(None, fade=fade)

    # --- interne ----------------------------------------------------------

    def _particles(self):
        return self.engine.particles

    def _base_rate(self, eid: str) -> float:
        if self.scene_weather is not None and self.scene_weather[0] == eid:
            return self.scene_weather[1]
        return EFFECTS[eid].rate

    def _start(self, eid: str, intensity: float, *, prefill: bool) -> Track:
        base = self._base_rate(eid)
        settings = (self.scene_settings if self.scene_weather is not None
                    and self.scene_weather[0] == eid else None)
        emitter = self._particles().emit(eid, rate=base, screen=True, prefill=prefill,
                                         settings=settings)
        track = Track(eid, emitter, base, intensity, intensity)
        self._apply(track)
        self.tracks.append(track)
        return track

    @staticmethod
    def _aim(track: Track, target: float, fade: float) -> None:
        track.target = target
        track.speed = abs(target - track.intensity) / fade if fade > 0 else 0.0
        if fade <= 0:
            track.intensity = target

    @staticmethod
    def _apply(track: Track) -> None:
        track.emitter.rate = track.base_rate * track.intensity

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        # Le ParticleManager vient de tout vider : on repart de la météo de la scène.
        self.tracks.clear()
        self.scene_weather = None
        self.scene_settings = None
        for entity in scene.all_entities():
            component = entity.get_component("ParticleEmitter")
            if component is None or not component.props.get("screen"):
                continue
            eid = weather_id(component.props.get("effect"))
            if eid is not None:
                rate = float(component.props.get("rate", 0.0) or 0.0) or EFFECTS[eid].rate
                self.scene_weather = (eid, rate)
                self.scene_settings = dict(component.props)
                break
        if self.scene_weather is not None:
            self._start(self.scene_weather[0], 1.0, prefill=True)

    def _on_trigger(self, zone, other) -> None:
        if other.entity is None or not roles.is_player(other.entity):
            return
        props = map_properties(zone.properties)
        effect = _first(props, WEATHER_KEYS)
        if effect is None:
            return
        intensity, fade = _first(props, INTENSITY_KEYS), _first(props, FADE_KEYS)
        try:
            intensity = 1.0 if intensity in (None, "") else float(intensity)
            fade = DEFAULT_FADE if fade in (None, "") else float(fade)
        except (TypeError, ValueError):
            log.warning("Zone « %s » : intensité ou fondu invalide", zone.name)
            intensity, fade = 1.0, DEFAULT_FADE
        self.set(str(effect), intensity, fade)
