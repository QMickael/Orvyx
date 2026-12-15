"""EffectManager : effets passagers sur les entités (ralenti, poison…).

Un **effet** dure quelques secondes sur une entité :

=============  =========================================================  ==========
Effet          Ce qu'il fait (``strength``)                               Par défaut
=============  =========================================================  ==========
``slow``       vitesse multipliée par ``1 - strength``                    0,5
``haste``      vitesse multipliée par ``1 + strength``                    0,5
``poison``     perd ``strength`` points de vie par seconde                1
``regen``      regagne ``strength`` points de vie par seconde             1
``stun``       ne bouge ni n'attaque (comme après un coup qui étourdit)   —
=============  =========================================================  ==========

La vitesse compte pour le joueur, les personnages et les ennemis (IA),
les entités qui suivent un chemin (composant ``Mover`` : les ennemis d'un
tower defense) et les véhicules. Un effet déjà en cours est prolongé
(la plus longue durée et la plus grande force l'emportent). Une entité
**imperturbable** (``steady`` de sa ``Health``, un boss) n'est pas
étourdie. L'entité prend la teinte de son dernier effet (:data:`TINTS`),
puis retrouve la sienne.

On donne un effet :

- en blessant : une entité avec un composant ``Afflict`` (« Effet infligé »)
  le donne à qui elle blesse — au contact (``Damage``), par ses coups
  (``Attack``) ou ses projectiles (``Shooter``, une tour de givre) ;
  ``chance`` (0 à 1) dit à quelle fréquence ;
- par l'action ``effect`` (``{"action": "effect", "kind": "haste",
  "duration": 5}``, sur le joueur par défaut) ; ``cure`` retire un effet,
  ou tous ;
- par un script : ``engine.effects.apply(entité, "poison", 3)``.

Le test ``has_effect`` (``{"check": "has_effect", "kind": "poison"}``) dit si
l'entité (le joueur par défaut) l'a.

Publie ``"effect.started"`` (entité, effet) quand un effet commence et
``"effect.ended"`` (entité, effet) quand il finit.
"""

from __future__ import annotations

import logging
import random
from dataclasses import dataclass

from orvyx.core.scene import EntityData
from orvyx.runtime import actions as actions_format
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Effets connus, dans l'ordre de l'éditeur.
KINDS = actions_format.EFFECTS

#: Force par défaut de chaque effet.
DEFAULT_STRENGTH = {"slow": 0.5, "haste": 0.5, "poison": 1.0, "regen": 1.0, "stun": 0.0}

#: Durée par défaut d'un effet (secondes).
DEFAULT_DURATION = 3.0

#: Intervalle entre deux pertes (poison) ou gains (régénération) de vie.
TICK = 1.0

#: Teinte d'une entité sous chaque effet.
TINTS: dict[str, tuple[int, int, int]] = {
    "slow": (140, 190, 255), "haste": (255, 230, 120), "poison": (150, 230, 120),
    "regen": (255, 170, 210), "stun": (200, 200, 200),
}

#: Vitesse minimale gardée sous un ralenti (part de la vitesse normale).
MIN_SPEED = 0.05


@dataclass
class Effect:
    """Un effet en cours.

    Attributes:
        kind: nom de l'effet (:data:`KINDS`).
        left: secondes qui restent.
        strength: force (voir le tableau du module).
        tick: secondes avant la prochaine perte ou le prochain gain de vie.
        order: rang d'arrivée (le plus récent donne sa teinte).
    """

    kind: str
    left: float
    strength: float
    tick: float = TICK
    order: int = 0


def speed_factor(engine, entity: EntityData) -> float:
    """Multiplicateur de vitesse de ``entity`` (1 si le moteur n'a pas d'effets)."""
    effects = getattr(engine, "effects", None)
    return effects.speed_factor(entity) if effects is not None else 1.0


class EffectManager(Manager):
    """Effets en cours (``engine.effects``)."""

    name = "effects"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.effects: dict[str, dict[str, Effect]] = {}     # uid → effet → en cours
        self._entities: dict[str, EntityData] = {}
        self._count = 0

    def setup(self) -> None:
        """Écoute les coups, les morts, les retraits et les changements de scène."""
        events = self.engine.events
        events.subscribe("health.hit", self._on_hit)
        events.subscribe("health.dead", lambda entity, *_: self.cure(entity))
        events.subscribe("entity.removed", self._forget)
        events.subscribe("scene.loaded", lambda *_: self._clear())

    def shutdown(self) -> None:
        """Oublie tout."""
        self._clear()

    def update(self, dt: float) -> None:
        """Fait passer le temps des effets ; poison et régénération."""
        for uid in list(self.effects):
            entity = self._entities.get(uid)
            effects = self.effects.get(uid)
            if entity is None or not effects:
                continue
            for effect in list(effects.values()):
                if effect.kind in ("poison", "regen"):
                    effect.tick -= dt
                    while effect.tick <= 1e-9 and effect.left > 0.0:
                        effect.tick += TICK
                        self._tick(entity, effect)
                effect.left -= dt
                if effect.left <= 1e-9 and uid in self.effects:
                    self._end(entity, effect.kind)

    # --- API --------------------------------------------------------------

    def apply(self, entity: EntityData, kind: str, duration: float = DEFAULT_DURATION,
              strength: float | None = None) -> bool:
        """Donne l'effet ``kind`` à ``entity`` pendant ``duration`` secondes.

        Returns:
            ``False`` : effet inconnu, durée nulle, entité morte, ou étourdissement
            d'une entité imperturbable.
        """
        if kind not in KINDS:
            raise ValueError(f"effet inconnu : {kind!r} (attendu : {', '.join(KINDS)})")
        duration = float(duration)
        health = getattr(self.engine, "health", None)
        if duration <= 0.0 or (health is not None and health.is_dead(entity)):
            return False
        if kind == "stun":
            component = entity.get_component("Health")
            if component is not None and component.props.get("steady", False):
                return False
            if health is not None:
                health.stun(entity, duration)
        strength = DEFAULT_STRENGTH[kind] if strength is None else max(0.0, float(strength))
        effects = self.effects.setdefault(entity.uid, {})
        self._entities[entity.uid] = entity
        self._count += 1
        current = effects.get(kind)
        if current is not None:
            current.left = max(current.left, duration)
            current.strength = max(current.strength, strength)
            current.order = self._count
        else:
            effects[kind] = Effect(kind, duration, strength, order=self._count)
            self.engine.events.emit("effect.started", entity, kind)
        self._tint(entity)
        return True

    def cure(self, entity: EntityData, kind: str | None = None) -> int:
        """Retire l'effet ``kind`` de ``entity`` (``None`` : tous).

        Returns:
            Le nombre d'effets retirés.
        """
        effects = self.effects.get(entity.uid)
        if not effects:
            return 0
        kinds = [k for k in list(effects) if kind is None or k == kind]
        for k in kinds:
            self._end(entity, k)
        return len(kinds)

    def has(self, entity: EntityData, kind: str | None = None) -> bool:
        """``entity`` a-t-elle l'effet ``kind`` (``None`` : un effet quelconque) ?"""
        effects = self.effects.get(entity.uid)
        return bool(effects) and (kind is None or kind in effects)

    def active(self, entity: EntityData) -> dict[str, float]:
        """Effets en cours de ``entity`` : ``{effet: secondes qui restent}``."""
        return {k: e.left for k, e in self.effects.get(entity.uid, {}).items()}

    def speed_factor(self, entity: EntityData) -> float:
        """Multiplicateur de vitesse de ``entity`` (1 sans ralenti ni hâte)."""
        effects = self.effects.get(entity.uid)
        if not effects:
            return 1.0
        factor = 1.0
        if "slow" in effects:
            factor *= max(MIN_SPEED, 1.0 - effects["slow"].strength)
        if "haste" in effects:
            factor *= 1.0 + effects["haste"].strength
        return factor

    # --- interne ----------------------------------------------------------

    def _tick(self, entity: EntityData, effect: Effect) -> None:
        health = getattr(self.engine, "health", None)
        if health is None:
            return
        amount = max(0, round(effect.strength))
        if amount <= 0:
            return
        if effect.kind == "poison":
            health.wound(entity, amount)
        else:
            health.heal(entity, amount)

    def _end(self, entity: EntityData, kind: str) -> None:
        effects = self.effects.get(entity.uid)
        if not effects or kind not in effects:
            return
        del effects[kind]
        if kind == "stun":
            health = getattr(self.engine, "health", None)
            if health is not None:
                health.stun(entity, 0.0)
        if not effects:
            del self.effects[entity.uid]
        self.engine.events.emit("effect.ended", entity, kind)
        self._tint(entity)
        if entity.uid not in self.effects:
            self._entities.pop(entity.uid, None)

    def _tint(self, entity: EntityData) -> None:
        """Teinte du dernier effet en cours, sinon celle du Sprite."""
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        if actor is None or actor.drawable is None:
            return
        effects = self.effects.get(entity.uid)
        if effects:
            latest = max(effects.values(), key=lambda e: e.order)
            actor.drawable.set_style(color=TINTS[latest.kind])
        else:
            from orvyx.runtime.sprites import sprite_tint
            actor.drawable.set_style(color=sprite_tint(entity))

    def _on_hit(self, entity: EntityData, amount=0, source: EntityData | None = None) -> None:
        """Une entité blesse : son composant ``Afflict`` donne son effet."""
        if source is None or not amount:
            return
        component = source.get_component("Afflict")
        if component is None:
            return
        props = component.props
        kind = str(props.get("kind", "slow"))
        if kind not in KINDS:
            log.warning("%s : effet infligé inconnu %r", source.name, kind)
            return
        chance = float(props.get("chance", 1.0))
        if chance < 1.0 and random.random() >= chance:
            return
        strength = float(props.get("strength", 0.0) or 0.0) or None
        self.apply(entity, kind, float(props.get("duration", DEFAULT_DURATION)), strength)

    def _forget(self, entity: EntityData) -> None:
        self.effects.pop(entity.uid, None)
        self._entities.pop(entity.uid, None)

    def _clear(self) -> None:
        self.effects.clear()
        self._entities.clear()
