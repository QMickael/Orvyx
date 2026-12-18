"""ParticleManager : feu, eau, fumée, neige, pluie, étincelles, poussière.

Les particules sont émises par :

- une entité avec un composant ``ParticleEmitter`` (effet, débit, zone,
  « tout l'écran ») : l'émetteur suit l'entité ;
- un objet de carte (point ou zone) dont la propriété ``particules`` (ou
  ``particles``) nomme l'effet : une cheminée qui fume, une fontaine ;
  ``hauteur`` (pixels) monte le point d'émission à l'écran (le haut d'une
  cheminée, au-dessus de la maison posée sur la carte) ;
- un script : :meth:`ParticleManager.emit` (émission continue) ou
  :meth:`ParticleManager.burst` (une gerbe, une fois).

Un effet « tout l'écran » couvre la zone visible, où qu'aille la caméra. La
neige et la pluie « tout l'écran » d'une scène sont la météo : c'est le
WeatherManager (:mod:`.weather`) qui les émet et les fait varier. Les noms d'effets s'écrivent en anglais ou en français
(``"smoke"`` ou ``"fumée"``).

Chaque particule est un petit carré (:class:`~.render.Dot`), recyclé à sa mort.
"""

from __future__ import annotations

import logging
import random

from orvyx.core.particles import (
    ALIASES, EFFECTS, MAX_PARTICLES, WEATHER_EFFECTS, Color, Effect, Emitter, Particle,
    color_at, effect_id, emitter_from, prefill_count, screen_zone, spawn, step,
)
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.sprites import depth, sorted_layer

log = logging.getLogger(__name__)

__all__ = [
    "ALIASES", "EFFECTS", "MAP_KEYS", "MAX_PARTICLES", "TOP_LAYER", "WEATHER_EFFECTS", "Color",
    "Effect", "Emitter", "Particle", "ParticleManager", "color_at", "effect_id",
]

#: Ordre de dessin des effets « au-dessus de tout » (fumée, neige…).
TOP_LAYER = 1_000_000

#: Propriétés d'un objet de carte qui nomment un effet.
MAP_KEYS = ("particules", "particles")


class ParticleManager(Manager):
    """Émetteurs et particules de la scène.

    Attributes:
        emitters: émetteurs en cours.
        particles: particules vivantes.
        rng: tirages aléatoires (à graine fixe pour des tests reproductibles).
    """

    name = "particles"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.emitters: list[Emitter] = []
        self.particles: list[Particle] = []
        self.rng = random.Random()
        self._pools: dict[int, list] = {}

    def setup(self) -> None:
        """Écoute les scènes (après le WorldManager : les cartes sont chargées)."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)
        self.engine.events.subscribe("entity.added", self._add)

    def update(self, dt: float) -> None:
        """Émet, fait vivre et dessine les particules."""
        for emitter in self.emitters:
            if emitter.active:
                for _ in range(emitter.count(dt)):
                    self._spawn(emitter)
        self.particles = step(self.particles, dt)
        self._draw()

    def shutdown(self) -> None:
        """Retire tout."""
        self.clear()

    # --- API --------------------------------------------------------------

    def emit(self, effect: str, x: float = 0.0, y: float = 0.0, *, width: float = 0.0,
             height: float = 0.0, rate: float | None = None, screen: bool = False,
             entity: EntityData | None = None, prefill: bool = True,
             settings: dict | None = None,
             front: tuple[float, float] | None = None) -> Emitter | None:
        """Ajoute un émetteur de l'effet ``effect``.

        Args:
            settings: réglages d'un composant ``ParticleEmitter`` (vitesse,
                couleurs, rafales… voir :mod:`orvyx.core.particles`).
            rate: particules par seconde (``None`` ou 0 : celui de l'effet).
            screen: couvre toute la zone visible (``x``, ``y`` ignorés).
            entity: l'émetteur suit cette entité (``x``, ``y`` : décalage).
            prefill: effet « tout l'écran » déjà en place (sinon il commence
                à tomber du haut).
            front: point du monde dont les particules prennent la profondeur
                (des flammes sur un toit : le pied de la maison).

        Returns:
            L'émetteur, ``None`` si l'effet est inconnu.
        """
        eid = effect_id(effect)
        if eid is None:
            log.warning("Effet de particules inconnu : %s", effect)
            return None
        emitter = emitter_from({**(settings or {}), "effect": eid}, x=x, y=y, width=width,
                               height=height, screen=screen, entity=entity)
        emitter.front = front
        if rate:
            emitter.rate = rate
        elif not (settings or {}).get("rate"):
            emitter.rate = EFFECTS[eid].rate
        self.emitters.append(emitter)
        if screen and prefill:                       # déjà en place à l'arrivée
            for _ in range(prefill_count(emitter)):
                p = self._spawn(emitter)
                if p is not None:
                    p.age = self.rng.uniform(0, p.life)
        return emitter

    def burst(self, effect: str, x: float, y: float, count: int | None = None, *,
              width: float = 0.0, height: float = 0.0) -> int:
        """Émet d'un coup une gerbe de particules.

        Returns:
            Le nombre de particules émises.
        """
        eid = effect_id(effect)
        if eid is None:
            log.warning("Effet de particules inconnu : %s", effect)
            return 0
        source = Emitter(eid, x, y, width, height)
        n = EFFECTS[eid].burst if count is None else count
        return sum(self._spawn(source) is not None for _ in range(n))

    def stop(self, emitter: Emitter) -> None:
        """Arrête un émetteur (ses particules finissent leur vie)."""
        emitter.active = False
        if emitter in self.emitters:
            self.emitters.remove(emitter)

    def clear(self) -> None:
        """Retire les émetteurs et les particules."""
        self.emitters.clear()
        self.particles.clear()
        render = getattr(self.engine, "render", None)
        if render is not None:
            render.remove_owner(self)
        self._pools.clear()

    # --- interne ----------------------------------------------------------

    def _origin(self, emitter: Emitter) -> tuple[float, float, float, float]:
        """Zone d'émission ``(x, y, largeur, hauteur)`` (centre, dans le monde)."""
        if emitter.screen:
            camera = getattr(self.engine, "camera", None)
            if camera is not None:
                (cx, cy), (w, h) = camera.view_position, camera.view_size()
            else:
                w, h = self.engine.view_size
                cx, cy = w / 2, h / 2
            return screen_zone(cx, cy, w, h)
        x, y = emitter.x, emitter.y
        if emitter.entity is not None:
            x, y = x + emitter.entity.x, y + emitter.entity.y
        return x, y, emitter.width, emitter.height

    def _spawn(self, emitter: Emitter) -> Particle | None:
        if len(self.particles) >= MAX_PARTICLES:
            return None
        fx = emitter.effect_data
        cx, cy, w, h = self._origin(emitter)
        dx, dy = emitter.front if emitter.front is not None else (cx, cy)
        layer = TOP_LAYER if fx.top else sorted_layer(depth(self.engine, dx, dy)) + 1
        p = spawn(fx, self.rng, cx, cy, w, h, layer)
        self.particles.append(p)
        return p

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        used: dict[int, int] = {}
        projection = render.projection
        for p in self.particles:
            pool = self._pools.setdefault(p.layer, [])
            i = used.get(p.layer, 0)
            used[p.layer] = i + 1
            size, color = p.size, p.color
            x, y = p.x, p.y
            if projection is not None and p.ox is not None:
                # isométrique : le chemin parcouru est un déplacement à l'écran
                sx, sy = projection.to_screen(p.ox, p.oy)
                x, y = projection.to_map(sx + p.x - p.ox, sy + p.y - p.oy)
            if i < len(pool):
                pool[i].place(x, y, size, color)
            else:
                pool.append(render.add_dot(self, x, y, size, color, p.layer))
        for layer, pool in self._pools.items():
            for dot in pool[used.get(layer, 0):]:
                dot.hide()

    def _lifted(self, x: float, y: float, props: dict) -> tuple[float, float]:
        """Point d'émission monté de ``hauteur`` pixels à l'écran (une cheminée
        sur un toit) : en isométrique, reculer d'autant sur les deux axes de la
        carte fait monter le point à l'écran sans le déplacer de côté."""
        z = _height(props)
        if not z:
            return x, y
        render = getattr(self.engine, "render", None)
        if render is not None and render.projection is not None:
            return x - z, y - z
        return x, y - z

    def _on_removed(self, entity) -> None:
        """Les émetteurs d'une entité qui quitte le jeu s'arrêtent."""
        for emitter in [e for e in self.emitters if e.entity is entity]:
            self.stop(emitter)

    def _add(self, entity: EntityData) -> None:
        """Fait partir l'émetteur de ``entity`` (au chargement, ou une entité
        arrivée en cours de jeu)."""
        component = entity.get_component("ParticleEmitter")
        if component is None or any(e.entity is entity for e in self.emitters):
            return
        props = component.props
        if props.get("screen") and _is_weather(props.get("effect")):
            return                                   # météo : WeatherManager
        self.emit(str(props.get("effect", "smoke")), width=float(props.get("width", 0.0)),
                  height=float(props.get("height", 0.0)),
                  rate=float(props.get("rate", 0.0)) or None,
                  screen=bool(props.get("screen", False)), entity=entity, settings=props)

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            self._add(entity)
        world = getattr(self.engine, "world", None)
        for loaded in world.maps if world is not None else ():
            sx, sy = (abs(v) for v in loaded.scale)
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    props = map_properties(obj.properties)
                    effect = next((props[k] for k in MAP_KEYS if props.get(k)), None)
                    if effect:
                        x, y = loaded.object_center(obj)
                        x, y = self._lifted(x, y, props)
                        self.emit(str(effect), x, y,
                                  width=obj.width * sx, height=obj.height * sy,
                                  rate=float(props.get("debit", props.get("rate", 0)) or 0) or None)



HEIGHT_KEYS = ("hauteur", "height_z", "z")


def _height(props: dict) -> float:
    for k in HEIGHT_KEYS:
        try:
            return float(props.get(k, 0) or 0)
        except (TypeError, ValueError):
            continue
    return 0.0


def _is_weather(effect) -> bool:
    """L'effet est-il de la météo (neige, pluie) ?"""
    return effect_id(str(effect)) in WEATHER_EFFECTS
