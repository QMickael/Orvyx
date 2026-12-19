"""HealthManager : la vie des entités, les coups et les soins.

Une entité a de la vie avec un composant ``Health`` (``current`` sur
``maximum``). Elle la perd :

- **au contact** d'une entité qui a un composant ``Damage`` : quand leurs
  colliders sont à moins de ``reach`` pixels l'un de l'autre, elle perd
  ``amount`` points, au plus une fois par ``cooldown`` secondes pour ce
  couple, et elle est repoussée (``knockback``, en pixels par seconde, par la
  physique : il faut un corps dynamique). ``target`` choisit qui est blessé :
  le joueur (``player``), les ennemis (``enemies``, tag ``ennemi``), tous
  (``all``) ou les entités des autres camps (``foes``, jeu de stratégie : voir
  :mod:`orvyx.runtime.camps`) ;
- par l'action ``damage`` (``{"action": "damage", "amount": 2}``), ou un
  script (``engine.health.hit(entité, 2)``).

- par une **attaque** : une entité qui a un composant ``Attack`` frappe une
  boîte de ``range`` × ``width`` pixels devant elle (dans la direction où
  elle regarde) ; le joueur attaque avec l'action d'entrée ``attack`` (J, C,
  bouton X), un ennemi qui poursuit le joueur quand il est à portée (voir
  :mod:`~orvyx.runtime.managers.ai`), un script avec
  ``engine.health.attack(entité)`` ou l'action ``attack``. Chaque cible
  touchée perd ``amount`` points ; une gerbe de particules (``effect``)
  marque le coup, la caméra tremble (``shake``, en pixels), la cible est
  **étourdie** ``stun`` secondes (elle ne bouge ni n'attaque, clip ``hurt``),
  et le clip ``attack`` de l'attaquant se joue s'il a des images.

  Avec ``windup`` (secondes), le coup part après ce temps d'**armement** :
  le clip ``attack`` se joue déjà, et un coup reçu entre-temps l'annule.
  Avec ``combo`` > 1, les attaques enchaînées (avant la fin de la recharge
  plus :data:`COMBO_WINDOW`) forment une suite : clips ``attack``,
  ``attack2``, ``attack3``… (``attack`` s'ils manquent) ; la dernière
  frappe ajoute ``finisher`` points et repousse :data:`FINISHER_KNOCKBACK`
  fois plus loin ; les autres repoussent à peine (:data:`COMBO_KNOCKBACK`),
  pour que la cible reste à portée.

- **La garde** : un joueur dont le ``PlayerController`` a ``guard`` coché se
  met en garde en tenant l'action ``guard`` (V, H, bouton RB) : il s'arrête
  (clip ``guard``), et les coups qui viennent de devant ne le blessent pas
  (il recule un peu ; ``"health.blocked"``).

Un coup qui blesse fait **briller** l'entité un instant (un flash blanc, par
le shader des effets : :mod:`orvyx.runtime.visual_fx`), sauf si ``flash`` est
décoché. Après un coup, l'entité est invulnérable ``invulnerable`` secondes, et
clignote si ``blink`` est coché. Une entité **imperturbable** (``steady``,
un boss) n'est ni étourdie ni interrompue dans son armement par les coups,
et recule à peine (:data:`STEADY_PUSH`). L'action ``heal`` la soigne
(``{"action": "heal", "amount": 3}`` ; sans ``amount`` : toute sa vie). Ces
deux actions visent le joueur par défaut (``"entity": "self"`` : l'entité qui
les porte).

À 0, l'entité est **morte** : elle ne prend plus de coups et ne blesse plus.
Une gerbe de particules (``death_effect``) la marque, ses actions
``on_death`` s'exécutent (``"self"`` : elle), puis elle quitte le jeu
(``remove``, voir :meth:`~orvyx.runtime.engine.Engine.remove_entity`) — sauf
si son Brain a un état « dead » ou « mort » : elle y passe et reste. Si sa
planche d'Animation a un clip ``death``, son corps reste ``corpse_time``
secondes (:data:`CORPSE_TIME` par défaut) à sa place, le joue, puis s'efface ;
avec une image de restes (``remains`` : la ruine d'un bâtiment), c'est elle
qui reste. Le
joueur, lui, reste toujours (l'écran de défaite s'en occupe).

**Écraser un ennemi** (jeu de plateforme) : le joueur qui retombe sur un
ennemi qui a une ``Health`` lui retire ``stomp`` points (réglage du
``PlayerController``, 1 par défaut, 0 pour ne pas écraser) et rebondit,
sans être blessé par son ``Damage``. Publie ``"health.stomp"`` (joueur, ennemi).

**Zones dangereuses** : une zone de carte avec la propriété ``degats`` (ou
``damage``, un nombre) blesse le joueur qui s'y trouve, autant de fois que son
invulnérabilité le permet (des pics, de la lave). Il est repoussé (vers le
haut dans un jeu de plateforme, en arrière sinon), sauf si la zone a la
propriété ``reprise`` (ou ``respawn``) : il est alors ramené à son dernier
point de reprise (un trou, voir :mod:`~orvyx.runtime.managers.checkpoints`).

**Hauteur** (cartes à collines, voir :mod:`orvyx.core.relief`) : un coup
porté d'au moins un niveau plus haut que sa cible fait :data:`HIGH_GROUND`
fois ses dégâts ; d'au moins un niveau plus bas, :data:`LOW_GROUND` fois.

La condition ``health_below`` (``{"check": "health_below", "percent": 30}``)
lit cette vie : un loup blessé peut fuir (voir :mod:`orvyx.runtime.brain`).
"""

from __future__ import annotations

import logging
import math
from dataclasses import dataclass

from orvyx.core.scene import EntityData, SceneDocument
from orvyx.runtime import camps, roles
from orvyx.runtime.managers.base import Manager

log = logging.getLogger(__name__)

#: Cibles d'un composant ``Damage``.
TARGETS = ("player", "enemies", "all", "foes")
#: Noms (casse ignorée) de l'état du Brain où passe une entité morte.
DEAD_STATES = ("dead", "mort")
#: Secondes que restent le corps d'une entité qui a un clip « death », ou ses
#: restes (réglage
#: ``corpse_time`` de la Health ; voir :meth:`AnimationManager.leave_corpse`).
CORPSE_TIME = 4.0
#: Dégâts d'un coup porté d'au moins un niveau de relief plus haut que la cible (fois).
HIGH_GROUND = 1.25
#: Dégâts d'un coup porté d'au moins un niveau plus bas (fois).
LOW_GROUND = 0.75


def _number(value, default: float) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default
#: Durée du clip ``attack`` (secondes) et nombre de particules d'un coup.
ATTACK_TIME = 0.25
ATTACK_PARTICLES = 8
#: Propriétés d'une zone dangereuse : dégâts, et retour au point de reprise.
HAZARD_KEYS = ("degats", "damage")
RESPAWN_KEYS = ("reprise", "respawn")
#: Recul d'une zone dangereuse (pixels par seconde).
HAZARD_KNOCKBACK = 260.0
#: Écrasement : les pieds du joueur à moins de ce nombre de pixels du haut de l'ennemi.
STOMP_TOLERANCE = 6.0
#: Écrasement : le rebond monte à cette part de la hauteur de saut du joueur.
STOMP_BOUNCE = 0.5
#: Écrasement : le Damage de l'ennemi épargne le joueur pendant ce temps (s).
STOMP_GRACE = 0.3

#: Après la recharge, temps (s) pendant lequel une attaque continue la suite (combo).
COMBO_WINDOW = 0.35
#: Recul de la dernière frappe d'une suite, et des autres (qui gardent la cible
#: à portée), multipliés par ces facteurs.
FINISHER_KNOCKBACK = 2.0
COMBO_KNOCKBACK = 0.2
#: Un coup paré repousse à cette part de son recul ; une entité imperturbable
#: (``Health.steady``) aussi.
GUARD_PUSH = 0.4
STEADY_PUSH = 0.25

#: Durée d'une phase du clignotement (secondes) et opacité pendant la phase cachée.
BLINK_PERIOD = 0.08
#: Flash d'un coup : durée (secondes) et force au début (0 à 1).
FLASH_TIME = 0.16
FLASH_STRENGTH = 0.8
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


def attack_box(entity: EntityData, facing: str, reach: float, width: float) -> Box:
    """Boîte frappée par ``entity`` : ``reach`` pixels devant son collider,
    dans la direction ``facing``, sur ``width`` pixels de large."""
    box = collider_box(entity)
    cx, cy = box.center
    half = width / 2
    if facing == "left":
        return Box(box.x0 - reach, cy - half, box.x0, cy + half)
    if facing == "right":
        return Box(box.x1, cy - half, box.x1 + reach, cy + half)
    if facing == "up":
        return Box(cx - half, box.y0 - reach, cx + half, box.y0)
    return Box(cx - half, box.y1, cx + half, box.y1 + reach)


def hurts(target: str, entity: EntityData, camp: int = 0) -> bool:
    """Un ``Damage`` de cible ``target``, porté par une entité du camp
    ``camp``, blesse-t-il ``entity`` ?"""
    if target == "all":
        return True
    if target == "foes":
        return camps.foes(camp, entity)
    if target == "enemies":
        return roles.kind(entity) == "enemy"
    return roles.is_player(entity)


class HealthManager(Manager):
    """Vie des entités : coups, invulnérabilité, clignotement, soins.

    Événements : écoute ``"scene.loaded"`` et ``"entity.removed"`` ; publie
    ``"health.hit"`` (entité, points perdus, source ou ``None``),
    ``"health.healed"`` (entité, points rendus), ``"health.dead"`` (entité,
    source ou ``None``), ``"health.windup"`` (attaquant, qui arme son coup),
    ``"health.attack"`` (attaquant, entités touchées) et ``"health.blocked"``
    (entité en garde, source).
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
        self._reload: dict[str, float] = {}             # uid → recharge de l'attaque
        self._pending: dict[str, list] = {}             # uid → [armement restant, direction, rang]
        self._stunned: dict[str, float] = {}            # uid → étourdissement restant
        self._combo: dict[str, list] = {}               # uid → [rang du dernier coup, temps depuis]
        self._flashes: dict[str, list] = {}             # uid → [entité, temps restant]

    def setup(self) -> None:
        """S'abonne au chargement des scènes et aux retraits d'entités."""
        self.engine.events.subscribe("scene.loaded", self._on_scene_loaded)
        self.engine.events.subscribe("entity.removed", self._on_removed)
        self.engine.events.subscribe("entity.added", self._on_added)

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
        for timers in (self._reload, self._stunned):
            for uid in list(timers):
                timers[uid] -= dt
                if timers[uid] <= 0.0:
                    del timers[uid]
        for combo in self._combo.values():
            combo[1] += dt
        self._strike_pending(dt)
        self._blink()
        if self._flashes:
            self._flash(dt)
        self._player_attack()
        self._stomps()
        for dealer in list(self._dealers):
            self._contact(dealer)
        self._hazards()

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

    def is_stunned(self, entity: EntityData) -> bool:
        """L'entité est-elle étourdie par un coup (ni marche ni attaque) ?"""
        return entity.uid in self._stunned

    def is_winding_up(self, entity: EntityData) -> bool:
        """L'entité arme-t-elle un coup (``windup``) ?"""
        return entity.uid in self._pending

    def guarding(self, entity: EntityData, source: EntityData | None = None) -> bool:
        """L'entité est-elle en garde (face à ``source``, si elle est donnée) ?"""
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        if actor is None or not actor.guarding:
            return False
        if source is None:
            return True
        dx = collider_box(source).center[0] - collider_box(entity).center[0]
        dy = collider_box(source).center[1] - collider_box(entity).center[1]
        front = {"right": dx >= -1.0, "left": dx <= 1.0, "down": dy >= -1.0, "up": dy <= 1.0}
        return front.get(actor.facing.split("_")[0], True)

    def hit(self, entity: EntityData, amount: int = 1, source: EntityData | None = None,
            knockback: float = 0.0, stun: float = 0.0) -> bool:
        """Retire ``amount`` points de vie à ``entity``, repoussée à
        ``knockback`` pixels par seconde loin de ``source``, étourdie ``stun``
        secondes (son coup armé est annulé).

        Returns:
            ``False`` si rien n'est fait : pas de ``Health``, déjà morte,
            encore invulnérable après le coup précédent, ou en garde face à
            ``source`` (le coup est paré).
        """
        life = self.health(entity)
        if life is None or life[0] <= 0 or self.is_invulnerable(entity):
            return False
        if source is not None and self.guarding(entity, source):
            if knockback > 0.0:
                self._knock(entity, source, knockback * GUARD_PUSH)
            self.engine.events.emit("health.blocked", entity, source)
            return False
        component = entity.get_component("Health")
        if component.props.get("steady", False):          # imperturbable : un boss
            stun, knockback = 0.0, knockback * STEADY_PUSH
        else:
            self._cancel_windup(entity)
        if stun > 0.0:
            self._stunned[entity.uid] = max(self._stunned.get(entity.uid, 0.0), float(stun))
        amount = self.height_bonus(int(amount), source, entity)
        current = max(0, life[0] - max(0, int(amount)))
        component.props["current"] = current
        delay = float(component.props.get("invulnerable", 0.6))
        if delay > 0.0:
            self._invulnerable[entity.uid] = delay
            if component.props.get("blink", True):
                self._blinking.add(entity.uid)
        if source is not None and knockback > 0.0:
            self._knock(entity, source, knockback)
        if current < life[0] and component.props.get("flash", True):
            self._flashes[entity.uid] = [entity, FLASH_TIME]
        self.engine.events.emit("health.hit", entity, life[0] - current, source)
        if current <= 0:
            log.info("%s est mort", entity.name)
            self.engine.events.emit("health.dead", entity, source)
            self._die(entity)
        return True

    def height_bonus(self, amount: int, source: EntityData | None, victim: EntityData) -> int:
        """Dégâts ``amount`` de ``source`` à ``victim`` selon le relief : plus
        d'en haut (:data:`HIGH_GROUND`), moins d'en bas (:data:`LOW_GROUND`) ;
        tels quels sur le plat ou sans tireur. Un coup qui blessait blesse toujours."""
        world = getattr(self.engine, "world", None)
        if source is None or amount <= 0 or world is None or not hasattr(world, "ground_level"):
            return amount
        rise = world.ground_level(source.x, source.y) - world.ground_level(victim.x, victim.y)
        if rise >= 1.0:
            return max(1, round(amount * HIGH_GROUND))
        if rise <= -1.0:
            return max(1, round(amount * LOW_GROUND))
        return amount

    def attack(self, entity: EntityData, facing: str | None = None) -> list[EntityData]:
        """Fait attaquer ``entity`` (composant ``Attack``) devant elle, dans la
        direction ``facing`` (par défaut, celle où elle regarde).

        Returns:
            Les entités touchées ; vide si elle n'a pas d'``Attack``, est
            morte, ou recharge encore.
        """
        component = entity.get_component("Attack")
        if component is None or self.is_dead(entity) or entity.uid in self._reload \
                or entity.uid in self._pending or entity.uid in self._stunned:
            return []
        props = component.props
        cooldown = max(0.0, float(props.get("cooldown", 0.4)))
        self._reload[entity.uid] = cooldown
        step = self._combo_step(entity, props, cooldown)
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        facing = facing or (actor.facing if actor is not None else "down")
        windup = max(0.0, float(props.get("windup", 0.0)))
        if actor is not None:
            actor.attacking = windup + ATTACK_TIME
            actor.attack_clip = "attack" if step == 0 else f"attack{step + 1}"
        if windup > 0.0:
            self._pending[entity.uid] = [windup, facing, step]
            self.engine.events.emit("health.windup", entity)
            return []
        return self._strike(entity, facing, step)

    def _strike(self, entity: EntityData, facing: str, step: int) -> list[EntityData]:
        """Le coup lui-même : rang ``step`` d'une suite."""
        props = entity.get_component("Attack").props
        combo = max(1, int(props.get("combo", 1)))
        amount = int(props.get("amount", 1))
        knockback = float(props.get("knockback", 160.0))
        if combo > 1 and step == combo - 1:                 # la dernière frappe
            amount += max(0, int(props.get("finisher", 1)))
            knockback *= FINISHER_KNOCKBACK
        elif combo > 1:                                     # la cible reste à portée
            knockback *= COMBO_KNOCKBACK
        box = attack_box(entity, facing, float(props.get("range", 14.0)),
                         float(props.get("width", 16.0)))
        effect = str(props.get("effect") or "")
        particles = getattr(self.engine, "particles", None)
        if effect and particles is not None:
            cx, cy = box.center
            particles.burst(effect, cx, cy, ATTACK_PARTICLES,
                            width=box.x1 - box.x0, height=box.y1 - box.y0)
        target = str(props.get("target", "enemies"))
        camp = camps.camp_of(entity)
        hit = []
        for victim in list(self._victims):
            if victim is entity or not hurts(target, victim, camp) \
                    or box.gap(collider_box(victim)) > 0.0:
                continue
            if self.hit(victim, amount, entity, knockback, float(props.get("stun", 0.2))):
                hit.append(victim)
        shake = float(props.get("shake", 0.0))
        camera = getattr(self.engine, "camera", None)
        if hit and shake > 0.0 and camera is not None:
            camera.shake(shake, 0.15)
        sound = str(props.get("sound", "") or "")
        audio = getattr(self.engine, "sound", None)
        if hit and sound and audio is not None:
            audio.play_at(sound, entity.x, entity.y)
        self.engine.events.emit("health.attack", entity, hit)
        return hit

    def _combo_step(self, entity: EntityData, props: dict, cooldown: float) -> int:
        """Rang de l'attaque qui part dans sa suite (0 : la première)."""
        combo = max(1, int(props.get("combo", 1)))
        last = self._combo.get(entity.uid)
        step = 0
        if combo > 1 and last is not None and last[1] <= cooldown + COMBO_WINDOW:
            step = (last[0] + 1) % combo
        self._combo[entity.uid] = [step, 0.0]
        return step

    def _strike_pending(self, dt: float) -> None:
        """Fait partir les coups armés dont le temps est écoulé."""
        for uid, pending in list(self._pending.items()):
            pending[0] -= dt
            if pending[0] > 0.0:
                continue
            del self._pending[uid]
            entity = self._find(uid)
            if entity is not None and not self.is_dead(entity) \
                    and entity.has_component("Attack"):
                self._strike(entity, pending[1], pending[2])

    def _cancel_windup(self, entity: EntityData) -> None:
        if self._pending.pop(entity.uid, None) is None:
            return
        entities = getattr(self.engine, "entities", None)
        actor = entities.find(entity.uid) if entities is not None else None
        if actor is not None:
            actor.attacking = 0.0

    def _find(self, uid: str) -> EntityData | None:
        scene = getattr(self.engine, "scene", None)
        return scene.find_entity(uid) if scene is not None else None

    def wound(self, entity: EntityData, amount: int = 1) -> bool:
        """Retire ``amount`` points de vie à ``entity`` sans coup : ni
        invulnérabilité ni recul ni garde (le poison).

        Returns:
            ``False`` : pas de ``Health``, ou déjà morte.
        """
        life = self.health(entity)
        if life is None or life[0] <= 0:
            return False
        current = max(0, life[0] - max(0, int(amount)))
        entity.get_component("Health").props["current"] = current
        self.engine.events.emit("health.hit", entity, life[0] - current, None)
        if current <= 0:
            log.info("%s est mort", entity.name)
            self.engine.events.emit("health.dead", entity, None)
            self._die(entity)
        return True

    def stun(self, entity: EntityData, seconds: float) -> None:
        """Étourdit ``entity`` ``seconds`` secondes (0 : plus du tout) : elle ne
        bouge ni n'attaque, et son coup armé est annulé."""
        if seconds <= 0.0:
            self._stunned.pop(entity.uid, None)
            return
        self._cancel_windup(entity)
        self._stunned[entity.uid] = max(self._stunned.get(entity.uid, 0.0), float(seconds))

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

    def _die(self, entity: EntityData) -> None:
        props = entity.get_component("Health").props
        effect = str(props.get("death_effect") or "")
        particles = getattr(self.engine, "particles", None)
        if effect and particles is not None:
            x, y = collider_box(entity).center
            particles.burst(effect, x, y)
        actions = props.get("on_death")
        runner = getattr(self.engine, "actions", None)
        if actions and runner is not None:
            runner.run(actions, entity=entity, source=f"mort de {entity.name}")
        if roles.is_player(entity):
            return                                      # l'écran de défaite s'en occupe
        ai = getattr(self.engine, "ai", None)
        brain = ai.brain(entity) if ai is not None else None
        if brain is not None:
            from orvyx.runtime import brain as brain_format
            dead = next((n for n in brain_format.names(brain.settings)
                         if n.strip().lower() in DEAD_STATES), None)
            if dead is not None:
                ai.set_state(entity, dead)
                return
        if props.get("remove", True):
            animation = getattr(self.engine, "animation", None)
            if animation is not None:                   # une ruine, ou un clip « death » : un temps au sol
                seconds = _number(props.get("corpse_time"), CORPSE_TIME)
                remains = str(props.get("remains") or "")
                if not (remains and animation.leave_remains(entity, remains, seconds)):
                    animation.leave_corpse(entity, seconds)
            self.engine.remove_entity(entity)

    def _player_attack(self) -> None:
        entities = getattr(self.engine, "entities", None)
        player = entities.player if entities is not None else None
        dialog = getattr(self.engine, "dialog", None)
        if player is None or (dialog is not None and dialog.active) or player.guarding:
            return
        if self.engine.input.pressed("attack"):
            self.attack(player.entity)

    def _on_added(self, entity: EntityData) -> None:
        if entity.has_component("Damage") and entity not in self._dealers:
            self._dealers.append(entity)
        if entity.has_component("Health") and entity not in self._victims:
            self._victims.append(entity)

    def _on_removed(self, entity: EntityData) -> None:
        self._dealers = [e for e in self._dealers if e is not entity]
        self._victims = [e for e in self._victims if e is not entity]
        self._blinking.discard(entity.uid)
        self._flashes.pop(entity.uid, None)
        self._invulnerable.pop(entity.uid, None)
        self._reload.pop(entity.uid, None)
        self._pending.pop(entity.uid, None)
        self._stunned.pop(entity.uid, None)
        self._combo.pop(entity.uid, None)
        for pair in [p for p in self._cooldowns if entity.uid in p]:
            del self._cooldowns[pair]

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self._reset()
        entities = scene.all_entities()
        self._dealers = [e for e in entities if e.has_component("Damage")]
        self._victims = [e for e in entities if e.has_component("Health")]

    def _reset(self) -> None:
        for entity, _left in self._flashes.values():
            self._set_flash(entity, None)
        self._flashes.clear()
        for uid in list(self._blinking):
            self._show(uid, True)
        self._blinking.clear()
        self._invulnerable.clear()
        self._cooldowns.clear()
        self._reload.clear()
        self._pending.clear()
        self._stunned.clear()
        self._combo.clear()

    def _contact(self, dealer: EntityData) -> None:
        props = dealer.get_component("Damage").props
        if self.is_dead(dealer) or int(props.get("amount", 1)) <= 0:
            return
        target = str(props.get("target", "player"))
        camp = camps.camp_of(dealer)
        reach = float(props.get("reach", 10.0))
        box = collider_box(dealer)
        for victim in self._victims:
            if victim is dealer or not hurts(target, victim, camp) \
                    or (dealer.uid, victim.uid) in self._cooldowns:
                continue
            victim_box = collider_box(victim)
            if box.gap(victim_box) > reach:
                continue
            if roles.kind(dealer) == "enemy" and self._stomp_damage(victim) > 0 \
                    and self._above(victim_box, box):
                continue                                # il retombe dessus : il l'écrasera
            if self.hit(victim, int(props.get("amount", 1)), dealer,
                        float(props.get("knockback", 140.0))):
                self._cooldowns[(dealer.uid, victim.uid)] = float(props.get("cooldown", 1.0))

    def _stomps(self) -> None:
        """Le joueur qui retombe sur un ennemi l'écrase (voir le module)."""
        physics = getattr(self.engine, "physics", None)
        entities = getattr(self.engine, "entities", None)
        if physics is None or entities is None:
            return
        for actor in entities.players:
            player = actor.entity
            damage = self._stomp_damage(player)
            if damage <= 0:
                continue
            feet = collider_box(player)
            for enemy in self._victims:
                if enemy is player or roles.kind(enemy) != "enemy" or self.is_dead(enemy):
                    continue
                box = collider_box(enemy)
                if not self._above(feet, box) or feet.y1 < box.y0 - STOMP_TOLERANCE:
                    continue
                self._cooldowns[(enemy.uid, player.uid)] = STOMP_GRACE
                self.hit(enemy, damage, player)
                height = getattr(actor, "jump_height", 0.0) * STOMP_BOUNCE
                physics.jump(player, math.sqrt(2.0 * physics.gravity_of(player) * max(height, 1.0)))
                self.engine.events.emit("health.stomp", player, enemy)
                break

    def _stomp_damage(self, player: EntityData) -> int:
        """Dégâts d'écrasement du joueur ``player`` en ce moment (0 : il n'écrase
        pas : réglage à 0, pas de gravité, mort, ou il monte)."""
        physics = getattr(self.engine, "physics", None)
        controller = player.get_component("PlayerController")
        damage = int(controller.props.get("stomp", 1)) if controller is not None else 0
        if damage <= 0 or physics is None or physics.gravity_of(player) <= 0.0 \
                or self.is_dead(player) or physics.vertical_speed(player) < -1.0:
            return 0
        return damage

    @staticmethod
    def _above(feet: Box, box: Box) -> bool:
        """Les pieds ``feet`` sont-ils au-dessus de ``box`` (à la tolérance
        d'écrasement près), sans être à côté ?"""
        overlap = min(feet.x1, box.x1) - max(feet.x0, box.x0)
        return overlap > 0.0 and feet.y1 <= box.y0 + STOMP_TOLERANCE

    def _hazards(self) -> None:
        """Le joueur dans une zone à ``degats`` est blessé (voir le module)."""
        from orvyx.runtime.managers.checkpoints import truthy

        collision = getattr(self.engine, "collision", None)
        entities = getattr(self.engine, "entities", None)
        if collision is None or entities is None:
            return
        for actor in entities.players:
            player = actor.entity
            for zone in collision.zones_of(player):
                props = zone.properties
                raw = next((props[k] for k in HAZARD_KEYS if k in props), None)
                try:
                    amount = int(raw) if raw not in (None, "") else 0
                except (TypeError, ValueError):
                    amount = 0
                if amount <= 0 or not self.hit(player, amount):
                    continue
                if self.is_dead(player):
                    break
                checkpoints = getattr(self.engine, "checkpoints", None)
                if any(truthy(props.get(k)) for k in RESPAWN_KEYS) and checkpoints is not None:
                    checkpoints.respawn(player)
                else:
                    self._knock_back(actor)
                break                                   # un coup par image

    def _knock_back(self, actor) -> None:
        """Recul d'une zone dangereuse : vers le haut avec la gravité, sinon en arrière."""
        physics = getattr(self.engine, "physics", None)
        if physics is None:
            return
        if physics.gravity_of(actor.entity) > 0.0:
            physics.stop(actor.entity)
            physics.jump(actor.entity, HAZARD_KNOCKBACK)
            return
        back = {"left": (1, 0), "right": (-1, 0), "up": (0, 1), "down": (0, -1)}
        dx, dy = back.get(actor.facing.split("_")[0], (0, -1))
        physics.knock(actor.entity, dx * HAZARD_KNOCKBACK, dy * HAZARD_KNOCKBACK)

    def _knock(self, entity: EntityData, source: EntityData, speed: float) -> None:
        (ax, ay), (bx, by) = collider_box(source).center, collider_box(entity).center
        dx, dy = bx - ax, by - ay
        length = math.hypot(dx, dy)
        if length < 1e-6:
            dx, dy, length = 0.0, 1.0, 1.0
        physics = getattr(self.engine, "physics", None)
        if physics is not None:
            physics.knock(entity, dx / length * speed, dy / length * speed)

    def _flash(self, dt: float) -> None:
        for uid, flash in list(self._flashes.items()):
            flash[1] -= dt
            if flash[1] <= 0.0:
                del self._flashes[uid]
                self._set_flash(flash[0], None)
            else:
                self._set_flash(flash[0], FLASH_STRENGTH * flash[1] / FLASH_TIME)

    def _set_flash(self, entity: EntityData, strength: float | None) -> None:
        render = getattr(self.engine, "render", None)
        drawable = render.drawable_of(entity) if render is not None else None
        if drawable is not None:
            drawable.set_effects(flash=strength)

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
