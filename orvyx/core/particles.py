"""Effets de particules : description, réglages et simulation (pur Python).

Partagé par le moteur (:mod:`orvyx.runtime.managers.particles`), l'inspecteur
de ScenEd et l'aperçu des particules : tous simulent de la même façon.

Un effet (:class:`Effect`) décrit des particules dans les pixels du monde
(y vers le bas). Le composant ``ParticleEmitter`` peut le **régler** :
vitesse, direction, dispersion, durée de vie, taille, couleurs, gravité,
émission continue ou en rafale. Chaque réglage absent, ou égal à la valeur
de l'effet (:func:`settings_of`), laisse l'effet tel quel : une scène
d'avant ces réglages garde exactement son rendu.
"""

from __future__ import annotations

import math
import random
import unicodedata
from dataclasses import dataclass, field, replace
from typing import Any

Color = tuple[int, int, int, int]

#: Effets qui sont de la météo quand ils couvrent tout l'écran.
WEATHER_EFFECTS = ("snow", "rain")

#: Modes d'émission d'un émetteur.
CONTINUOUS, BURST = "continuous", "burst"

#: Pause par défaut entre deux rafales (secondes).
DEFAULT_INTERVAL = 1.0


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
        turn: rotation de la vitesse de départ (degrés, sens inverse des
            aiguilles d'une montre), réglée par la direction.
        spread_factor: écart à la direction moyenne multiplié par ce facteur
            (réglé par la dispersion).
        speed_factor: vitesse de départ multipliée par ce facteur.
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
    turn: float = 0.0
    spread_factor: float = 1.0
    speed_factor: float = 1.0

    def velocity(self, rng: random.Random) -> tuple[float, float]:
        """Tire une vitesse de départ."""
        vx, vy = rng.uniform(*self.vx), rng.uniform(*self.vy)
        if self.turn == 0.0 and self.spread_factor == 1.0 and self.speed_factor == 1.0:
            return vx, vy
        mean = _mean_angle(self)
        speed = math.hypot(vx, vy) * self.speed_factor
        deviation = _wrap(math.atan2(vy, vx) - mean) * self.spread_factor
        angle = mean - math.radians(self.turn) + deviation     # écran : y vers le bas
        return speed * math.cos(angle), speed * math.sin(angle)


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


def lerp(a: float, b: float, t: float) -> float:
    """Interpolation linéaire de ``a`` à ``b``."""
    return a + (b - a) * t


def color_at(colors: tuple[Color, ...], t: float) -> Color:
    """Couleur à l'instant ``t`` (0 : naissance, 1 : mort) d'une suite de couleurs."""
    if len(colors) == 1:
        return colors[0]
    pos = min(max(t, 0.0), 1.0) * (len(colors) - 1)
    i = min(int(pos), len(colors) - 2)
    f = pos - i
    a, b = colors[i], colors[i + 1]
    return tuple(round(lerp(a[k], b[k], f)) for k in range(4))  # type: ignore[return-value]


# --- réglages ---------------------------------------------------------------------------

#: Réglages d'un émetteur (clés du composant ``ParticleEmitter``), hors effet et zone.
SETTING_KEYS = ("rate", "speed", "direction", "spread", "life", "size_start", "size_end",
                "color_start", "color_end", "gravity", "mode", "burst", "interval")


def _wrap(angle: float) -> float:
    """Angle ramené dans [-π, π[."""
    return (angle + math.pi) % math.tau - math.pi


def _mean_angle(effect: Effect) -> float:
    """Direction moyenne (radians, à l'écran) de la vitesse de départ de l'effet."""
    return math.atan2(sum(effect.vy) / 2, sum(effect.vx) / 2)


def _spread(effect: Effect) -> float:
    """Dispersion de l'effet (degrés) : angle couvert par ses vitesses de départ."""
    (x0, x1), (y0, y1) = effect.vx, effect.vy
    if x0 <= 0 <= x1 and y0 <= 0 <= y1:
        return 360.0
    mean = _mean_angle(effect)
    worst = max(abs(_wrap(math.atan2(y, x) - mean)) for x in (x0, x1) for y in (y0, y1))
    return min(360.0, math.degrees(2 * worst))


def _hex(color: Color) -> str:
    return "#{:02x}{:02x}{:02x}".format(*color[:3])


def _rgb(value: Any) -> tuple[int, int, int] | None:
    text = str(value or "").strip().lstrip("#")
    if len(text) < 6:
        return None
    try:
        return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))  # type: ignore[return-value]
    except ValueError:
        return None


def settings_of(effect_name: str) -> dict[str, Any]:
    """Réglages de l'effet, tels que l'inspecteur les affiche (valeurs arrondies).

    Un émetteur dont les réglages valent ceux-ci a exactement le rendu de l'effet.
    """
    fx = EFFECTS[effect_id(effect_name) or "smoke"]
    vx, vy = sum(fx.vx) / 2, sum(fx.vy) / 2
    return {
        "rate": float(fx.rate),
        "speed": round(math.hypot(vx, vy), 1),
        "direction": round(-math.degrees(_mean_angle(fx)), 1),
        "spread": round(_spread(fx), 1),
        "life": round(sum(fx.life) / 2, 2),
        "size_start": float(fx.size[0]),
        "size_end": float(fx.size[1]),
        "color_start": _hex(fx.colors[0]),
        "color_end": _hex(fx.colors[-1]),
        "gravity": float(fx.gravity),
        "mode": CONTINUOUS,
        "burst": fx.burst,
        "interval": DEFAULT_INTERVAL,
    }


def _number(props: dict, key: str, default: float) -> float:
    value = props.get(key)
    if value in (None, ""):
        return default
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def customize(effect_name: str, props: dict) -> Effect:
    """L'effet ``effect_name`` modifié par les réglages ``props`` d'un émetteur.

    Un réglage absent ou égal à celui de l'effet ne change rien (voir
    :func:`settings_of`) ; ``rate`` et le mode d'émission sont lus par
    l'émetteur, pas ici.
    """
    eid = effect_id(effect_name) or "smoke"
    fx = EFFECTS[eid]
    base = settings_of(eid)
    changes: dict[str, Any] = {}

    speed = _number(props, "speed", base["speed"])
    if speed != base["speed"] and base["speed"] > 0:
        changes["speed_factor"] = max(0.0, speed) / base["speed"]
    direction = _number(props, "direction", base["direction"])
    if direction != base["direction"]:
        changes["turn"] = direction - base["direction"]
    spread = _number(props, "spread", base["spread"])
    if spread != base["spread"] and base["spread"] > 0:
        changes["spread_factor"] = min(max(0.0, spread), 360.0) / base["spread"]
    life = _number(props, "life", base["life"])
    if life != base["life"] and base["life"] > 0:
        k = max(0.01, life) / base["life"]
        changes["life"] = (fx.life[0] * k, fx.life[1] * k)
    size = (_number(props, "size_start", base["size_start"]),
            _number(props, "size_end", base["size_end"]))
    if size != fx.size:
        changes["size"] = (max(0.0, size[0]), max(0.0, size[1]))
    gravity = _number(props, "gravity", base["gravity"])
    if gravity != fx.gravity:
        changes["gravity"] = gravity
    burst = int(_number(props, "burst", base["burst"]))
    if burst != fx.burst:
        changes["burst"] = max(0, burst)

    start = props.get("color_start") or base["color_start"]
    end = props.get("color_end") or base["color_end"]
    if (str(start).lower(), str(end).lower()) != (base["color_start"], base["color_end"]):
        a = _rgb(start) or _rgb(base["color_start"])
        b = _rgb(end) or _rgb(base["color_end"])
        n = len(fx.colors)
        changes["colors"] = tuple(
            (*(round(lerp(a[k], b[k], i / (n - 1) if n > 1 else 0)) for k in range(3)), c[3])
            for i, c in enumerate(fx.colors))          # l'opacité de l'effet est gardée
    return replace(fx, **changes) if changes else fx


# --- simulation -------------------------------------------------------------------------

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
    #: Point de naissance : en isométrique, le déplacement depuis ce point se
    #: lit à l'écran (la fumée monte, la neige tombe), pas sur la carte.
    ox: float | None = None
    oy: float | None = None

    @property
    def size(self) -> float:
        """Côté actuel."""
        return lerp(self.effect.size[0], self.effect.size[1], self.age / self.life)

    @property
    def color(self) -> Color:
        """Couleur actuelle."""
        return color_at(self.effect.colors, self.age / self.life)


def spawn(effect: Effect, rng: random.Random, cx: float, cy: float, width: float,
          height: float, layer: int) -> Particle:
    """Une particule née dans la zone de centre ``(cx, cy)``."""
    x = cx + rng.uniform(-width / 2, width / 2)
    y = cy + rng.uniform(-height / 2, height / 2)
    vx, vy = effect.velocity(rng)
    return Particle(effect, x, y, vx, vy, rng.uniform(*effect.life), layer,
                    phase=rng.uniform(0, math.tau), ox=x, oy=y)


def step(particles: list[Particle], dt: float) -> list[Particle]:
    """Fait vivre les particules ``dt`` secondes ; rend celles qui vivent encore."""
    alive = []
    for p in particles:
        p.age += dt
        if p.age >= p.life:
            continue
        p.vy += p.effect.gravity * dt
        sway = p.effect.sway * math.cos(p.phase + p.age * 2.5) if p.effect.sway else 0.0
        p.x += (p.vx + sway) * dt
        p.y += p.vy * dt
        alive.append(p)
    return alive


@dataclass
class Emitter:
    """Source de particules.

    Émission continue (``rate`` par seconde) ou en rafales (``burst``
    particules toutes les ``interval`` secondes ; 0 : une seule fois).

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
        fx: effet réglé par l'émetteur (``None`` : celui de :data:`EFFECTS`).
        mode: :data:`CONTINUOUS` ou :data:`BURST`.
        burst: particules par rafale (0 : celles de l'effet).
        interval: secondes entre deux rafales (0 : une seule).
        front: point ``(x, y)`` du monde dont les particules prennent la
            profondeur (devant une maison quand elles sortent de son toit) ;
            ``None`` : celle de leur point de départ.
    """

    effect: str
    x: float = 0.0
    y: float = 0.0
    width: float = 0.0
    height: float = 0.0
    rate: float = 0.0
    screen: bool = False
    entity: Any = None
    active: bool = True
    fx: Effect | None = None
    mode: str = CONTINUOUS
    burst: int = 0
    interval: float = DEFAULT_INTERVAL
    front: tuple[float, float] | None = None
    _carry: float = field(default=0.0, repr=False)
    _clock: float = field(default=0.0, repr=False)
    _fired: bool = field(default=False, repr=False)

    @property
    def effect_data(self) -> Effect:
        """L'effet émis (réglé, ou tel quel)."""
        return self.fx if self.fx is not None else EFFECTS[self.effect]

    def count(self, dt: float) -> int:
        """Nombre de particules à émettre pendant ``dt`` secondes."""
        if self.mode == BURST:
            size = self.burst or self.effect_data.burst
            if not self._fired:
                self._fired = True
                return size
            if self.interval <= 0:
                return 0
            self._clock += dt
            n = 0
            while self._clock >= self.interval:
                self._clock -= self.interval
                n += size
            return n
        self._carry += self.rate * dt
        n = 0
        while self._carry >= 1.0:
            self._carry -= 1.0
            n += 1
        return n

    def restart(self) -> None:
        """Repart de zéro (la première rafale part tout de suite)."""
        self._carry = self._clock = 0.0
        self._fired = False


def emitter_from(props: dict, **kwargs: Any) -> Emitter:
    """Émetteur décrit par les propriétés d'un composant ``ParticleEmitter``.

    Args:
        props: propriétés du composant (``effect``, réglages, zone…).
        kwargs: champs de l'émetteur imposés (``x``, ``entity``…).
    """
    eid = effect_id(str(props.get("effect", "smoke"))) or "smoke"
    fx = customize(eid, props)
    mode = BURST if props.get("mode") == BURST else CONTINUOUS
    values = dict(effect=eid, width=_number(props, "width", 0.0),
                  height=_number(props, "height", 0.0),
                  rate=_number(props, "rate", 0.0) or EFFECTS[eid].rate,
                  screen=bool(props.get("screen", False)),
                  fx=None if fx is EFFECTS[eid] else fx, mode=mode,
                  burst=int(_number(props, "burst", 0)),
                  interval=_number(props, "interval", DEFAULT_INTERVAL))
    values.update(kwargs)
    return Emitter(**values)


#: Au-delà, les nouvelles particules sont ignorées.
MAX_PARTICLES = 3000

#: Marge autour de la vue d'un effet « tout l'écran » (pixels du monde).
SCREEN_MARGIN = 32


def screen_zone(cx: float, cy: float, view_w: float, view_h: float) -> tuple[float, float,
                                                                              float, float]:
    """Zone d'émission ``(x, y, largeur, hauteur)`` d'un effet « tout l'écran »
    pour une vue de centre ``(cx, cy)``."""
    return cx, cy, view_w + SCREEN_MARGIN, view_h + SCREEN_MARGIN


def prefill_count(emitter: Emitter) -> int:
    """Particules déjà en place quand un effet « tout l'écran » commence."""
    fx = emitter.effect_data
    return round(emitter.rate * (fx.life[0] + fx.life[1]) / 2)


class Simulation:
    """Un émetteur seul et ses particules, au même déroulé que le moteur.

    Sert à l'aperçu des particules de ScenEd : à chaque pas, l'émetteur
    émet (:meth:`Emitter.count`), les nouvelles particules naissent
    (:func:`spawn`), puis toutes vivent (:func:`step`) — comme dans
    :class:`~orvyx.runtime.managers.particles.ParticleManager`.

    Args:
        emitter: l'émetteur.
        zone: zone d'émission ``(x, y, largeur, hauteur)`` (centre).
        rng: tirages aléatoires (graine fixe : aperçu reproductible).
    """

    def __init__(self, emitter: Emitter, zone: tuple[float, float, float, float],
                 rng: random.Random | None = None) -> None:
        self.emitter = emitter
        self.zone = zone
        self.rng = rng or random.Random()
        self.particles: list[Particle] = []

    def spawn(self) -> Particle | None:
        """Une particule de plus (``None`` : trop de particules)."""
        if len(self.particles) >= MAX_PARTICLES:
            return None
        p = spawn(self.emitter.effect_data, self.rng, *self.zone, 0)
        self.particles.append(p)
        return p

    def update(self, dt: float) -> None:
        """Avance de ``dt`` secondes."""
        if self.emitter.active:
            for _ in range(self.emitter.count(dt)):
                self.spawn()
        self.particles = step(self.particles, dt)

    def prefill(self) -> None:
        """Effet déjà en place (neige, pluie « tout l'écran »)."""
        for _ in range(prefill_count(self.emitter)):
            p = self.spawn()
            if p is not None:
                p.age = self.rng.uniform(0, p.life)

    def burst(self, count: int | None = None) -> int:
        """Une gerbe tout de suite (par défaut : la rafale de l'émetteur).

        Returns:
            Le nombre de particules émises.
        """
        n = count if count is not None else (self.emitter.burst or self.emitter.effect_data.burst)
        return sum(self.spawn() is not None for _ in range(n))

    def restart(self) -> None:
        """Repart de zéro : plus de particules, l'émetteur recommence."""
        self.particles = []
        self.emitter.restart()
        if self.emitter.screen:
            self.prefill()

    def set_emitter(self, emitter: Emitter) -> None:
        """Nouveaux réglages : les particules vivantes finissent leur vie,
        l'émission continue là où elle en était."""
        old = self.emitter
        emitter._carry, emitter._clock, emitter._fired = old._carry, old._clock, old._fired
        self.emitter = emitter
