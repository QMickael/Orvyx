"""LightingManager : lumière ambiante, lampes et effets d'écran de la scène.

**Ambiance** : une entité avec un composant ``Ambience`` règle l'image de
toute la scène (voir :mod:`orvyx.runtime.post`) :

================  ==============================================================
``ambient``       lumière là où aucune lampe n'éclaire : blanc pour le plein
                  jour, bleu sombre pour une nuit, orangé pour un crépuscule
``glow``          halo des lampes ajouté aux couleurs qu'elles éclairent
``vignette``      bords de l'écran assombris, de 0 à 1
``saturation``    0 noir et blanc, 1 normal, plus : couleurs plus vives
``contrast``      1 normal
``brightness``    1 normal
``tint``          teinte de toute l'image (blanc : aucune)
================  ==============================================================

Une scène sans ``Ambience`` est dessinée telle quelle (sauf si elle a des lampes).

**Lampes** :

- une entité avec un composant ``Light`` (``color``, ``radius``,
  ``intensity``, ``flicker`` pour une flamme qui vacille, ``offset_x/y``) : la
  lampe la suit ;
- un objet de carte (point ou zone) avec la propriété ``lumiere`` (une
  couleur ``#rrggbb``, ou ``oui`` pour une lumière chaude), et au besoin
  ``rayon``, ``intensite`` et ``scintillement`` : une fenêtre éclairée, un
  réverbère, un feu de camp.

**Shader d'écran du projet** : le premier composant ``ScreenShader`` de la
scène branche son fichier ``.glsl`` sur tout l'écran (voir
:mod:`orvyx.core.shaders`).

**Pendant la partie**, un script change l'ambiance peu à peu
(``self.ambience({"ambient": "#202848"}, fade=5)`` : la nuit tombe en
5 secondes ; ``self.ambience(None)`` revient à celle de la scène).
"""

from __future__ import annotations

import logging
import math
import random
from dataclasses import dataclass, field

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.post import NEUTRAL, Ambience

log = logging.getLogger(__name__)

#: Propriétés d'un objet de carte : couleur (ou oui), portée, intensité, vacillement.
MAP_KEYS = ("lumiere", "lumière", "light")
RADIUS_KEYS = ("rayon", "radius")
INTENSITY_KEYS = ("intensite", "intensité", "intensity")
FLICKER_KEYS = ("scintillement", "vacillement", "flicker")
#: Couleur d'une lampe sans couleur précise (``lumiere`` = ``oui``).
WARM = "#ffc878"
#: Portée d'une lampe de carte sans ``rayon`` : la taille de l'objet, au moins ceci.
DEFAULT_MAP_RADIUS = 64.0
#: Valeurs de ``lumiere`` qui veulent dire « une lumière chaude ».
YES_VALUES = ("1", "oui", "yes", "true", "vrai", "on")


def _hex(value) -> tuple[int, int, int]:
    text = str(value).strip().lstrip("#")
    if len(text) == 3:
        text = "".join(c * 2 for c in text)
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return _hex(WARM)


def _float(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


@dataclass
class Lamp:
    """Une lampe de la scène.

    Attributes:
        light: la lampe du RenderManager.
        intensity: intensité réglée (le vacillement la fait varier autour).
        flicker: de 0 (fixe) à 1 (flamme très vive).
        entity: l'entité suivie, ``None`` pour une lampe de carte.
        offset: décalage par rapport à l'entité.
        phase: décalage du vacillement (deux flammes ne vacillent pas ensemble).
    """

    light: object
    intensity: float
    flicker: float = 0.0
    entity: EntityData | None = None
    offset: tuple[float, float] = (0.0, 0.0)
    phase: float = field(default_factory=lambda: random.uniform(0.0, 100.0))


def flicker_factor(t: float, phase: float, amount: float) -> float:
    """Multiplicateur d'intensité d'une flamme à l'instant ``t`` : une somme
    de sinus de fréquences sans rapport, qui ne se répète pas à l'œil."""
    if amount <= 0:
        return 1.0
    t += phase
    wave = (math.sin(t * 7.3) * 0.5 + math.sin(t * 13.1 + 1.7) * 0.3
            + math.sin(t * 23.9 + 4.1) * 0.2)            # de -1 à 1
    return max(0.0, 1.0 - amount * 0.35 * (1.0 + wave))


class LightingManager(Manager):
    """Ambiance et lampes de la scène courante.

    Attributes:
        scene_ambience: ambiance de la scène (son composant ``Ambience``).
        ambience: ambiance affichée (celle de la scène, ou celle d'un script).
        lamps: lampes de la scène.
    """

    name = "lighting"

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.scene_ambience: Ambience = NEUTRAL
        self.ambience: Ambience = NEUTRAL
        self.lamps: list[Lamp] = []
        self._time = 0.0
        self._fade_from: Ambience = NEUTRAL
        self._fade_to: Ambience | None = None
        self._fade_time = 0.0
        self._fade_length = 0.0

    def setup(self) -> None:
        """S'abonne au chargement des scènes et aux entités ajoutées ou retirées."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.added", self._on_added)
        events.subscribe("entity.removed", self._on_removed)

    def shutdown(self) -> None:
        """Éteint les lampes."""
        self.clear()

    def clear(self) -> None:
        """Éteint les lampes et revient au plein jour."""
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self.lamps.clear()
        self._set(NEUTRAL)
        self.scene_ambience = NEUTRAL
        self._fade_to = None

    # --- pendant la partie ------------------------------------------------

    def set_ambience(self, settings: dict | Ambience | None, fade: float = 0.0) -> None:
        """Change l'ambiance, d'un coup ou peu à peu.

        Args:
            settings: réglages d'un composant ``Ambience`` (les absents gardent
                leur valeur par défaut) ; ``None`` : l'ambiance de la scène.
            fade: durée du fondu, en secondes (0 : tout de suite).
        """
        if settings is None:
            target = self.scene_ambience
        elif isinstance(settings, Ambience):
            target = settings
        else:
            target = Ambience.from_props(dict(settings))
        if fade <= 0:
            self._fade_to = None
            self._set(target)
            return
        self._fade_from, self._fade_to = self.ambience, target
        self._fade_time, self._fade_length = 0.0, float(fade)

    def update(self, dt: float) -> None:
        """Fait suivre leur entité aux lampes, vaciller les flammes, avancer le fondu."""
        if not getattr(self.engine, "paused", False):
            self._time += dt
            if self._fade_to is not None:
                self._fade_time += dt
                t = self._fade_time / self._fade_length
                self._set(self._fade_from.mixed(self._fade_to, t))
                if t >= 1:
                    self._fade_to = None
        for lamp in self.lamps:
            if lamp.entity is not None:
                lamp.light.place(lamp.entity.x + lamp.offset[0], lamp.entity.y + lamp.offset[1])
            if lamp.flicker > 0:
                lamp.light.set(intensity=lamp.intensity * flicker_factor(self._time, lamp.phase, lamp.flicker))

    # --- chargement -------------------------------------------------------

    def _set(self, ambience: Ambience) -> None:
        self.ambience = ambience
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.set_ambience(ambience)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        ambience = NEUTRAL
        for entity in scene.all_entities():
            comp = entity.get_component("Ambience")
            if comp is not None and ambience is NEUTRAL:
                ambience = Ambience.from_props(comp.props)
            self._on_added(entity)
        self.scene_ambience = ambience
        self._set(ambience)
        self._add_map_lamps()
        self._screen_shader(scene)

    def _screen_shader(self, scene: SceneDocument) -> None:
        """Shader d'écran du projet : le premier composant ScreenShader de la scène."""
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        render.screen_shader = None
        for entity in scene.all_entities():
            comp = entity.get_component("ScreenShader")
            asset = str(comp.props.get("asset") or "") if comp is not None else ""
            path = self.engine.resources.resolve(asset) if asset else None
            if path is not None:
                render.screen_shader = (path, dict(comp.props))
                return

    def _on_added(self, entity: EntityData, *_args) -> None:
        comp = entity.get_component("Light")
        render = getattr(self.engine, "render", None)
        if comp is None or render is None:
            return
        props = comp.props
        offset = (_float(props.get("offset_x"), 0.0), _float(props.get("offset_y"), 0.0))
        intensity = max(0.0, _float(props.get("intensity"), 1.0))
        light = render.add_light(self, entity.x + offset[0], entity.y + offset[1],
                                 max(1.0, _float(props.get("radius"), 96.0)),
                                 _hex(props.get("color", WARM)), intensity)
        self.lamps.append(Lamp(light, intensity, max(0.0, min(1.0, _float(props.get("flicker"), 0.0))),
                               entity, offset))

    def _on_removed(self, entity: EntityData, *_args) -> None:
        for lamp in [lamp for lamp in self.lamps if lamp.entity is entity]:
            lamp.light.delete()
            self.lamps.remove(lamp)

    def _add_map_lamps(self) -> None:
        world = getattr(self.engine, "world", None)
        render = getattr(self.engine, "render", None)
        if world is None or render is None:
            return
        for loaded in world.maps:
            sx, sy = (abs(v) for v in loaded.scale)
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    props = map_properties(obj.properties)
                    value = next((props[k] for k in MAP_KEYS if props.get(k) not in (None, "", False)), None)
                    if value is None or str(value).strip().lower() in ("0", "non", "no", "false", "faux"):
                        continue
                    color = WARM if value is True or str(value).strip().lower() in YES_VALUES else value
                    size = max(obj.width * sx, obj.height * sy)
                    # ``rayon`` en pixels de la carte, comme ses objets.
                    radius = _float(next((props[k] for k in RADIUS_KEYS if k in props), None),
                                    None) or 0.0
                    radius = radius * max(sx, sy) if radius > 0 else max(DEFAULT_MAP_RADIUS, size)
                    intensity = max(0.0, _float(next((props[k] for k in INTENSITY_KEYS if k in props), None), 1.0))
                    flicker = _float(next((props[k] for k in FLICKER_KEYS if k in props), None), 0.0)
                    x, y = loaded.object_center(obj)
                    light = render.add_light(self, x, y, radius, _hex(color), intensity)
                    self.lamps.append(Lamp(light, intensity, max(0.0, min(1.0, flicker))))
