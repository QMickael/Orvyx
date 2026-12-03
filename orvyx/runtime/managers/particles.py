"""ParticleManager : feu, eau, fumée, neige, pluie, étincelles, poussière.

Les particules sont émises par :

- une entité avec un composant ``ParticleEmitter`` (effet, débit, zone,
  « tout l'écran ») : l'émetteur suit l'entité ;
- un objet de carte (point ou zone) dont la propriété ``particules`` (ou
  ``particles``) nomme l'effet : une cheminée qui fume, une fontaine ;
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
import math
import random
import unicodedata
from dataclasses import dataclass, field

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.physics import map_properties
from orvyx.runtime.sprites import sorted_layer

log = logging.getLogger(__name__)

#: Au-delà, les nouvelles particules sont ignorées.
MAX_PARTICLES = 3000

#: Ordre de dessin des effets « au-dessus de tout » (fumée, neige…).
TOP_LAYER = 1_000_000

#: Effets qui sont de la météo quand ils couvrent tout l'écran (voir :mod:`.weather`).
WEATHER_EFFECTS = ("snow", "rain")

#: Propriétés d'un objet de carte qui nomment un effet.
MAP_KEYS = ("particules", "particles")

Color = tuple[int, int, int, int]


@dataclass(frozen=True)
class Effect:
    """Description d'un effet de particules (pixels du monde, y vers le bas).

    Attributes:
        rate: particules par seconde d'un émetteur (débit par défaut).
        life: durée de vie, mini et maxi (secondes).
        vx: vitesse horizontale de départ, mini et maxi.
        vy: vitesse verticale de départ, mini et maxi (négative : vers le haut).
        gravity: accélération vers le bas.
        sway: amplitude du balancement horizontal (flocons, fumée).
        size: côté au début et à la fin de la vie.
        colors: couleurs successives au cours de la vie (interpolées).
        top: dessiné au-dessus de tout (sinon trié par y, comme les sprites).
        burst: nombre de particules d'une gerbe.
    """

    rate: float
    life: tuple[float, float]
    vx: tuple[float, float]
    vy: tuple[float, float]
    size: tuple[float, float]
    colors: tuple[Color, ...]
    gravity: float = 0.0
    sway: float = 0.0
    top: bool = True
    burst: int = 20


EFFECTS: dict[str, Effect] = {
    "fire": Effect(rate=40, life=(0.4, 0.9), vx=(-8, 8), vy=(-45, -25), size=(3.0, 1.0),
                   colors=((255, 240, 150, 255), (255, 150, 40, 230), (200, 40, 20, 0)),
                   top=False),
    "smoke": Effect(rate=6, life=(2.0, 3.2), vx=(2, 8), vy=(-22, -14), size=(3.0, 9.0),
                    colors=((200, 200, 200, 0), (180, 180, 185, 170), (150, 150, 160, 0)),
                    sway=4.0),
    "snow": Effect(rate=60, life=(5.0, 9.0), vx=(-6, 6), vy=(12, 26), size=(2.0, 2.0),
                   colors=((255, 255, 255, 0), (255, 255, 255, 235), (255, 255, 255, 235),
                           (255, 255, 255, 0)),
                   sway=10.0),
    "rain": Effect(rate=180, life=(0.8, 1.2), vx=(-30, -20), vy=(220, 260), size=(1.5, 1.5),
                   colors=((170, 190, 255, 0), (170, 190, 255, 200), (170, 190, 255, 0))),
    "water": Effect(rate=35, life=(0.6, 1.0), vx=(-18, 18), vy=(-80, -55), size=(2.0, 1.5),
                    colors=((200, 230, 255, 255), (90, 150, 230, 220), (60, 110, 200, 0)),
                    gravity=180.0, top=False),
    "sparkles": Effect(rate=15, life=(0.5, 0.9), vx=(-40, 40), vy=(-50, 10), size=(2.5, 1.0),
                       colors=((255, 255, 255, 255), (255, 230, 120, 255), (255, 190, 60, 0)),
                       gravity=60.0, burst=30),
    "dust": Effect(rate=10, life=(0.3, 0.5), vx=(-8, 8), vy=(-10, -4), size=(2.0, 3.5),
                   colors=((190, 160, 120, 170), (190, 160, 120, 0)), top=False, burst=3),
}

#: Noms français des effets.
ALIASES = {
    "feu": "fire", "fumee": "smoke", "neige": "snow", "pluie": "rain", "eau": "water",
    "etincelles": "sparkles", "poussiere": "dust",
}


def effect_id(name: str) -> str | None:
    """Identifiant de l'effet ``name`` (anglais ou français, accents et casse
    ignorés), ``None`` s'il est inconnu."""
    plain = unicodedata.normalize("NFKD", str(name)).encode("ascii", "ignore").decode()
    plain = plain.strip().lower()
    plain = ALIASES.get(plain, plain)
    return plain if plain in EFFECTS else None


def _lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def _color_at(colors: tuple[Color, ...], t: float) -> Color:
    if len(colors) == 1:
        return colors[0]
    pos = min(max(t, 0.0), 1.0) * (len(colors) - 1)
    i = min(int(pos), len(colors) - 2)
    f = pos - i
    a, b = colors[i], colors[i + 1]
    return tuple(round(_lerp(a[k], b[k], f)) for k in range(4))  # type: ignore[return-value]


@dataclass
class Emitter:
    """Source continue de particules.

    Attributes:
        effect: identifiant de l'effet.
        x: centre de la zone d'émission (pixels du monde).
        y: centre (y vers le bas).
        width: largeur de la zone (0 : un point).
        height: hauteur de la zone.
        rate: particules par seconde.
        screen: couvre toute la zone visible (neige, pluie).
        entity: entité suivie (``None`` : fixe).
        active: émet-il encore ?
    """

    effect: str
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    rate: float = 0.0
    screen: bool = False
    entity: EntityData | None = None
    active: bool = True
    _carry: float = field(default=0.0, repr=False)


@dataclass
class Particle:
    """Une particule vivante."""

    effect: Effect
    x: float
    y: float
    vx: float
    vy: float
    life: float
    layer: int
    age: float = 0.0
    phase: float = 0.0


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

    def update(self, dt: float) -> None:
        """Émet, fait vivre et dessine les particules."""
        for emitter in self.emitters:
            if emitter.active:
                self._run(emitter, dt)
        alive = []
        for p in self.particles:
            p.age += dt
            if p.age >= p.life:
                continue
            p.vy += p.effect.gravity * dt
            sway = p.effect.sway * math.cos(p.phase + p.age * 2.5) if p.effect.sway else 0.0
            p.x += (p.vx + sway) * dt
            p.y += p.vy * dt
            alive.append(p)
        self.particles = alive
        self._draw()

    def shutdown(self) -> None:
        """Retire tout."""
        self.clear()

    # --- API --------------------------------------------------------------

    def emit(self, effect: str, x: float = 0.0, y: float = 0.0, *, width: float = 0.0,
             height: float = 0.0, rate: float | None = None, screen: bool = False,
             entity: EntityData | None = None, prefill: bool = True) -> Emitter | None:
        """Ajoute un émetteur continu de l'effet ``effect``.

        Args:
            rate: particules par seconde (``None`` ou 0 : celui de l'effet).
            screen: couvre toute la zone visible (``x``, ``y`` ignorés).
            entity: l'émetteur suit cette entité (``x``, ``y`` : décalage).
            prefill: effet « tout l'écran » déjà en place (sinon il commence
                à tomber du haut).

        Returns:
            L'émetteur, ``None`` si l'effet est inconnu.
        """
        eid = effect_id(effect)
        if eid is None:
            log.warning("Effet de particules inconnu : %s", effect)
            return None
        emitter = Emitter(eid, x, y, width, height, rate or EFFECTS[eid].rate, screen, entity)
        self.emitters.append(emitter)
        if screen and prefill:                       # déjà en place à l'arrivée
            fx = EFFECTS[eid]
            for _ in range(round(emitter.rate * (fx.life[0] + fx.life[1]) / 2)):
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
            return cx, cy, w + 32, h + 32
        x, y = emitter.x, emitter.y
        if emitter.entity is not None:
            x, y = x + emitter.entity.x, y + emitter.entity.y
        return x, y, emitter.width, emitter.height

    def _run(self, emitter: Emitter, dt: float) -> None:
        emitter._carry += emitter.rate * dt
        while emitter._carry >= 1.0:
            emitter._carry -= 1.0
            self._spawn(emitter)

    def _spawn(self, emitter: Emitter) -> Particle | None:
        if len(self.particles) >= MAX_PARTICLES:
            return None
        fx, rng = EFFECTS[emitter.effect], self.rng
        cx, cy, w, h = self._origin(emitter)
        x = cx + rng.uniform(-w / 2, w / 2)
        y = cy + rng.uniform(-h / 2, h / 2)
        layer = TOP_LAYER if fx.top else sorted_layer(cy) + 1
        p = Particle(fx, x, y, rng.uniform(*fx.vx), rng.uniform(*fx.vy),
                     rng.uniform(*fx.life), layer, phase=rng.uniform(0, math.tau))
        self.particles.append(p)
        return p

    def _draw(self) -> None:
        render = getattr(self.engine, "render", None)
        if render is None:
            return
        used: dict[int, int] = {}
        for p in self.particles:
            pool = self._pools.setdefault(p.layer, [])
            i = used.get(p.layer, 0)
            used[p.layer] = i + 1
            t = p.age / p.life
            size = _lerp(p.effect.size[0], p.effect.size[1], t)
            color = _color_at(p.effect.colors, t)
            if i < len(pool):
                pool[i].place(p.x, p.y, size, color)
            else:
                pool.append(render.add_dot(self, p.x, p.y, size, color, p.layer))
        for layer, pool in self._pools.items():
            for dot in pool[used.get(layer, 0):]:
                dot.hide()

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        for entity in scene.all_entities():
            component = entity.get_component("ParticleEmitter")
            if component is None:
                continue
            props = component.props
            if props.get("screen") and _is_weather(props.get("effect")):
                continue                             # météo : WeatherManager
            self.emit(str(props.get("effect", "smoke")), width=float(props.get("width", 0.0)),
                      height=float(props.get("height", 0.0)),
                      rate=float(props.get("rate", 0.0)) or None,
                      screen=bool(props.get("screen", False)), entity=entity)
        world = getattr(self.engine, "world", None)
        for loaded in world.maps if world is not None else ():
            sx, sy = (abs(v) for v in loaded.scale)
            for layer in loaded.object_layers:
                for obj in layer.objects:
                    props = map_properties(obj.properties)
                    effect = next((props[k] for k in MAP_KEYS if props.get(k)), None)
                    if effect:
                        x, y = loaded.object_center(obj)
                        self.emit(str(effect), x, y,
                                  width=obj.width * sx, height=obj.height * sy,
                                  rate=float(props.get("debit", props.get("rate", 0)) or 0) or None)



def _is_weather(effect) -> bool:
    """L'effet est-il de la météo (neige, pluie) ?"""
    return effect_id(str(effect)) in WEATHER_EFFECTS
