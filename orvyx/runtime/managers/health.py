"""HealthManager : la vie des entités, les coups et les soins.

Une entité a de la vie avec un composant ``Health`` (``current`` sur
``maximum``). Elle la perd :

- **au contact** d'une entité qui a un composant ``Damage`` : quand leurs
  colliders sont à moins de ``reach`` pixels l'un de l'autre, elle perd
  ``amount`` points, au plus une fois par ``cooldown`` secondes pour ce
  couple, et elle est repoussée (``knockback``, en pixels par seconde, par la
  physique : il faut un corps dynamique). ``target`` choisit qui est blessé :
  le joueur (``player``), les ennemis (``enemies``, tag ``ennemi``) ou tous
  (``all``) ;
- par l'action ``damage`` (``{"action": "damage", "amount": 2}``), ou un
  script (``engine.health.hit(entité, 2)``).

Après un coup, l'entité est invulnérable ``invulnerable`` secondes, et
clignote si ``blink`` est coché. L'action ``heal`` la soigne
(``{"action": "heal", "amount": 3}`` ; sans ``amount`` : toute sa vie). Ces
deux actions visent le joueur par défaut (``"entity": "self"`` : l'entité qui
les porte).

À 0, l'entité est **morte** : elle ne prend plus de coups et ne blesse plus ;
ce qu'il advient d'elle est publié (événement ``health.dead``) pour la suite
du jeu.

La condition ``health_below`` (``{"check": "health_below", "percent": 30}``)
lit cette vie : un loup blessé peut fuir (voir :mod:`orvyx.runtime.brain`).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import roles
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Cibles d'un composant ``Damage``.
TARGETS = ("player", "enemies", "all")
#: Durée d'une phase du clignotement (secondes) et opacité pendant la phase cachée.
BLINK_PERIOD = 0.08
BLINK_OPACITY = 0.25


@dataclass
class Box:
    """Rectangle d'un collider dans le monde (x0, y0) → (x1, y1)."""

    x0: float
    y0: float
    x1: float
    y1: float

    def gap(self, other: Box) -> float:
        """Distance entre les deux rectangles (0 s'ils se touchent)."""
        dx = max(other.x0 - self.x1, self.x0 - other.x1, 0.0)
        dy = max(other.y0 - self.y1, self.y0 - other.y1, 0.0)
        return math.hypot(dx, dy)

    @property
    def center(self) -> tuple[float, float]:
        """Centre du rectangle."""
        return (self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2


def collider_box(entity: EntityData) -> Box:
    """Rectangle du collider de ``entity`` (comme la physique le place :
    centré sur l'entité, décalé de son offset) ; un point sans collider."""
    x, y = entity.x, entity.y
    box = entity.get_component("BoxCollider")
    if box is not None:
        w, h = float(box.props.get("width", 32.0)) / 2, float(box.props.get("height", 32.0)) / 2
        cx = x + float(box.props.get("offset_x", 0.0))
        cy = y + float(box.props.get("offset_y", 0.0))
        return Box(cx - w, cy - h, cx + w, cy + h)
    circle = entity.get_component("CircleCollider")
    if circle is not None:
        r = float(circle.props.get("radius", 16.0))
        cx = x + float(circle.props.get("offset_x", 0.0))
        cy = y + float(circle.props.get("offset_y", 0.0))
        return Box(cx - r, cy - r, cx + r, cy + r)
    return Box(x, y, x, y)


def hurts(target: str, entity: EntityData) -> bool:
    """Un ``Damage`` de cible ``target`` blesse-t-il ``entity`` ?"""
    if target == "all":
        return True
    if target == "enemies":
        return roles.kind(entity) == "enemy"
    return roles.is_player(entity)


class HealthManager(Manager):
    """Vie des entités : coups, invulnérabilité, clignotement, soins.

    Événements : écoute ``"scene.loaded"`` ; publie ``"health.hit"`` (entité,
    points perdus, source ou ``None``), ``"health.healed"`` (entité, points
    rendus) et ``"health.dead"`` (entité, source ou ``None``).
    """

    name = "health"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self._invulnerable: dict[str, float] = {}       # uid → temps restant
        self._cooldowns: dict[tuple[str, str], float] = {}   # (source, cible) → temps restant
        self._blinking: set[str] = set()
        self._dealers: list[EntityData] = []
        self._victims: list[EntityData] = []

    def setup(self) -> None:
        """S'abonne au chargement des scènes."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)

    def update(self, dt: float) -> None:
        """Fait passer les temps d'invulnérabilité et de recharge, fait
        clignoter, puis applique les dégâts au contact."""
        for uid in list(self._invulnerable):
            self._invulnerable[uid] -= dt
            if self._invulnerable[uid] <= 0.0:
                del self._invulnerable[uid]
        for pair in list(self._cooldowns):
            self._cooldowns[pair] -= dt
            if self._cooldowns[pair] <= 0.0:
                del self._cooldowns[pair]
        self._blink()
        for dealer in self._dealers:
            self._contact(dealer)

    def shutdown(self) -> None:
        """Rend leur opacité aux entités qui clignotaient."""
        self._reset()

    # --- API --------------------------------------------------------------

    def health(self, entity: EntityData | None) -> tuple[int, int] | None:
        """``(vie, maximum)`` de ``entity`` (``None`` : pas de ``Health``)."""
        component = entity.get_component("Health") if entity is not None else None
        if component is None:
            return None
        maximum = max(1, int(component.props.get("maximum", 10)))
        current = int(component.props.get("current", maximum))
        return max(0, min(current, maximum)), maximum

    def is_dead(self, entity: EntityData) -> bool:
        """L'entité a-t-elle une ``Health`` à 0 ?"""
        life = self.health(entity)
        return life is not None and life[0] <= 0

    def is_invulnerable(self, entity: EntityData) -> bool:
        """L'entité vient-elle d'être touchée (invulnérable) ?"""
        return entity.uid in self._invulnerable

    def hit(self, entity: EntityData, amount: int = 1, source: EntityData | None = None,
            knockback: float = 0.0) -> bool:
        """Retire ``amount`` points de vie à ``entity``, repoussée à
        ``knockback`` pixels par seconde loin de ``source``.

        Returns:
            ``False`` si rien n'est fait : pas de ``Health``, déjà morte, ou
            encore invulnérable après le coup précédent.
        """
        life = self.health(entity)
        if life is None or life[0] <= 0 or self.is_invulnerable(entity):
            return False
        current = max(0, life[0] - max(0, int(amount)))
        component = entity.get_component("Health")
        component.props["current"] = current
        delay = float(component.props.get("invulnerable", 0.6))
        if delay > 0.0:
            self._invulnerable[entity.uid] = delay
            if component.props.get("blink", True):
                self._blinking.add(entity.uid)
        if source is not None and knockback > 0.0:
            self._knock(entity, source, knockback)
        self.engine.events.emit("health.hit", entity, life[0] - current, source)
        if current <= 0:
            log.info("%s est mort", entity.name)
            self.engine.events.emit("health.dead", entity, source)
        return True

    def heal(self, entity: EntityData, amount: int | None = None) -> int:
        """Rend ``amount`` points de vie à ``entity`` (``None`` : toute sa vie),
        sans dépasser son maximum ; rend les points rendus."""
        life = self.health(entity)
        if life is None:
            return 0
        current, maximum = life
        new = maximum if amount is None else min(maximum, current + max(0, int(amount)))
        entity.get_component("Health").props["current"] = new
        if new != current:
            self.engine.events.emit("health.healed", entity, new - current)
        return new - current

    # --- interne ----------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._reset()
        entities = scene.all_entities()
        self._dealers = [e for e in entities if e.has_component("Damage")]
        self._victims = [e for e in entities if e.has_component("Health")]

    def _reset(self) -> None:
        for uid in list(self._blinking):
            self._show(uid, True)
        self._blinking.clear()
        self._invulnerable.clear()
        self._cooldowns.clear()

    def _contact(self, dealer: EntityData) -> None:
        props = dealer.get_component("Damage").props
        if self.is_dead(dealer) or int(props.get("amount", 1)) <= 0:
            return
        target = str(props.get("target", "player"))
        reach = float(props.get("reach", 10.0))
        box = collider_box(dealer)
        for victim in self._victims:
            if victim is dealer or not hurts(target, victim) \
                    or (dealer.uid, victim.uid) in self._cooldowns:
                continue
            if box.gap(collider_box(victim)) > reach:
                continue
            if self.hit(victim, int(props.get("amount", 1)), dealer,
                        float(props.get("knockback", 140.0))):
                self._cooldowns[(dealer.uid, victim.uid)] = float(props.get("cooldown", 1.0))

    def _knock(self, entity: EntityData, source: EntityData, speed: float) -> None:
        (ax, ay), (bx, by) = collider_box(source).center, collider_box(entity).center
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length < 1e-6:
            dx, dy, length = 0.0, 1.0, 1.0
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            physics.knock(entity, dx / length * speed, dy / length * speed)

    def _blink(self) -> None:
        for uid in list(self._blinking):
            left = self._invulnerable.get(uid)
            if left is None:
                self._show(uid, True)
                self._blinking.discard(uid)
            else:
                self._show(uid, int(left / BLINK_PERIOD) % 2 == 0)

    def _show(self, uid: str, visible: bool) -> None:
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(uid) if entities is not None else None
        if actor is None or actor.drawable is None:
            return
        sprite = actor.entity.get_component("Sprite")
        opacity = float(sprite.props.get("opacity", 1.0)) if sprite is not None else 1.0
        actor.drawable.set_style(opacity=opacity if visible else opacity * BLINK_OPACITY)
