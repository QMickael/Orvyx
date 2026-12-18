"""ProjectileManager : tirs et projectiles (shoot'em up, tourelles, boss).

Une entité avec un composant ``Shooter`` (« Tir ») lance des projectiles :

- **quand** (``fire``) : ``auto``, toute seule, toutes les ``cooldown``
  secondes (la première fois ``delay`` secondes après son arrivée), tant
  qu'elle est à l'écran ; ``key``, tant que le joueur tient la touche
  ``attack`` (seulement pour une entité pilotée par le joueur) ;
  ``actions``, seulement avec l'action ``fire`` ; avec une portée
  (``range``), un tireur ``auto`` ne tire que quand une cible est à portée
  (une tour de tower defense) ;
- **comment** : chaque tir lance ``count`` projectiles écartés de ``spread``
  degrés, centrés sur ``direction`` (en degrés : 0 à droite, 90 en haut,
  180 à gauche), ou vers sa cible avec ``aim`` (voir :meth:`ProjectileManager.target_of` :
  ``range`` et ``priority``) ; la
  direction tourne de ``spin`` degrés à chaque tir (spirales de boss). Ils
  partent de l'entité décalée de ``(offset_x, offset_y)``, à ``speed``
  pixels par seconde ;
- **projectile** : l'image ``bullet`` (tournée dans sa direction, dessinée
  vers la droite), sinon un carré de couleur ``color`` ; ``size`` est son
  diamètre de collision. Il disparaît au bout de ``life`` secondes, hors de
  la vue (à :data:`VIEW_MARGIN` pixels près), contre un mur (``walls``) ou
  en touchant une entité qu'il blesse (``target`` : comme ``Damage``) : il
  lui retire ``amount`` points de vie, avec l'effet ``effect``.

Les projectiles ne sont pas des entités : ils n'ont pas de corps physique,
ce qui permet d'en avoir beaucoup (jusqu'à :data:`MAX_BULLETS`).

Événements publiés : ``"projectile.fired"`` (entité, nombre),
``"projectile.hit"`` (entité touchée, tireur ou ``None``).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from orvyx.core import shooter
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.runtime import camps, roles
from orvyx.runtime.managers.base import Manager
from orvyx.runtime.managers.health import Box, collider_box, hurts

#: Quand une entité tire.
FIRE_MODES = ("auto", "key", "actions")
#: Un projectile sort du jeu à cette distance de la vue (pixels du monde).
VIEW_MARGIN = 32.0
#: Une entité ``auto`` tire quand elle est à moins de ces pixels de la vue.
FIRE_MARGIN = 0.0
#: Projectiles en jeu au plus : au-delà, les plus anciens disparaissent.
MAX_BULLETS = 1500
#: Ordre de dessin des projectiles : au-dessus des personnages, sous les particules.
BULLET_LAYER = 999_999
#: Particules de l'effet d'un impact.
HIT_PARTICLES = 5
#: Une particule de traînée toutes les… (secondes).
TRAIL_EVERY = 0.025


@dataclass
class Bullet:
    """Un projectile en vol.

    Attributes:
        x: position dans le monde.
        y: position dans le monde (y vers le bas).
        vx: vitesse (pixels par seconde).
        vy: vitesse, y vers le bas.
        radius: rayon de collision.
        amount: dégâts.
        target: ``"player"``, ``"enemies"``, ``"all"`` ou ``"foes"``.
        source: le tireur (``None`` s'il a quitté le jeu).
        camp: camp du tireur (cible ``foes`` : les autres camps ; voir
            :mod:`orvyx.runtime.camps`). Il ne sort pas du jeu hors de la vue.
        life: temps qui lui reste (secondes).
        walls: arrêté par les murs.
        effect: effet de particules à l'impact (``""`` : aucun).
        drawable: son image ou son point.
        splash: rayon des dégâts de zone autour de l'impact (0 : la cible seule).
        vs_buildings: dégâts aux bâtiments, en fois ``amount`` (un engin de siège).
        trail: effet de particules laissé derrière lui (``"fire"`` : une flèche
            enflammée).
    """

    x: float
    y: float
    vx: float
    vy: float
    radius: float
    amount: int
    target: str
    source: EntityData | None
    life: float
    walls: bool = True
    effect: str = ""
    drawable: Any = None
    camp: int = 0
    splash: float = 0.0
    vs_buildings: float = 1.0
    trail: str = ""
    _trail_wait: float = 0.0


@dataclass
class Gun:
    """Une entité qui tire.

    Attributes:
        entity: l'entité.
        timer: temps avant le prochain tir possible (secondes).
        turn: rotation accumulée par ``spin`` (degrés).
    """

    entity: EntityData
    timer: float = 0.0
    turn: float = 0.0
    shots: int = 0


def setting(entity: EntityData, key: str) -> Any:
    """Réglage ``key`` du ``Shooter`` de ``entity`` (sa valeur par défaut s'il manque)."""
    component = entity.get_component("Shooter")
    return shooter.setting(component.props if component is not None else {}, key)


def _life(entity: EntityData) -> float:
    """Points de vie qui restent à ``entity``."""
    component = entity.get_component("Health")
    return float(component.props.get("current", 0)) if component is not None else 0.0


def _color(value: str) -> tuple[int, int, int, int]:
    text = str(value or "").strip().lstrip("#")
    try:
        if len(text) in (6, 8):
            r, g, b = int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16)
            a = int(text[6:8], 16) if len(text) == 8 else 255
            return r, g, b, a
    except ValueError:
        pass
    return 255, 224, 102, 255


def _overlaps(x: float, y: float, radius: float, box: Box) -> bool:
    """Le disque ``(x, y, radius)`` touche-t-il ``box`` ?"""
    nx = min(max(x, box.x0), box.x1)
    ny = min(max(y, box.y0), box.y1)
    return (x - nx) ** 2 + (y - ny) ** 2 <= radius * radius


class ProjectileManager(Manager):
    """Tireurs et projectiles de la scène courante.

    Attributes:
        bullets: projectiles en vol.
        guns: entités qui tirent, par uid.
    """

    name = "projectiles"
    pausable = True

    def __init__(self, engine) -> None:
        super().__init__(engine)
        self.bullets: list[Bullet] = []
        self.guns: dict[str, Gun] = {}

    # --- cycle de vie -----------------------------------------------------

    def setup(self) -> None:
        """S'abonne aux scènes et aux entités qui entrent ou sortent."""
        events = self.engine.events
        events.subscribe("scene.loaded", self._on_scene_loaded)
        events.subscribe("entity.added", self._add)
        events.subscribe("entity.removed", self._on_removed)
        events.subscribe("game.new", lambda *_: self.clear())
        # Un tir reporté de la scène précédente (amélioration) ou repris d'une sauvegarde.
        events.subscribe("level.changed", lambda *_: self._scan())
        events.subscribe("game.loaded", lambda *_: self._scan())

    def shutdown(self) -> None:
        """Retire les projectiles et oublie les tireurs."""
        self.clear()
        self.guns.clear()

    def update(self, dt: float) -> None:
        """Fait tirer les tireurs prêts, avance les projectiles, juge les impacts."""
        for gun in list(self.guns.values()):
            gun.timer = max(0.0, gun.timer - dt)
            if gun.timer <= 0.0 and self._wants_to_fire(gun):
                self.fire(gun.entity)
        self._move(dt)

    # --- API --------------------------------------------------------------

    def fire(self, entity: EntityData, at: EntityData | None = None) -> int:
        """Fait tirer ``entity`` tout de suite (composant ``Shooter``), sans
        attendre son ``cooldown`` (qui repart de zéro) ; avec ``aim``, vers
        ``at`` s'il est donné (l'unité d'un jeu de stratégie vise sa cible),
        sinon vers la cible que choisit :meth:`target_of`.

        Returns:
            Le nombre de projectiles lancés (0 sans ``Shooter``).
        """
        if not entity.has_component("Shooter"):
            return 0
        gun = self.guns.get(entity.uid)
        if gun is None:
            gun = self.guns[entity.uid] = Gun(entity)
        gun.timer = max(0.02, float(setting(entity, "cooldown")))
        x = entity.x + float(setting(entity, "offset_x"))
        y = entity.y + float(setting(entity, "offset_y"))
        base = float(setting(entity, "direction"))
        if setting(entity, "aim"):
            aimed = at if at is not None else self.target_of(entity)
            if aimed is not None:
                cx, cy = collider_box(aimed).center
                base = math.degrees(math.atan2(-(cy - y), cx - x))
        base += gun.turn
        gun.turn = (gun.turn + float(setting(entity, "spin"))) % 360.0
        angles = shooter.volley(base, int(setting(entity, "count")), float(setting(entity, "spread")))
        speed = max(0.0, float(setting(entity, "speed")))
        for angle in angles:
            self._launch(entity, x, y, *shooter.velocity(angle, speed))
        count = len(angles)
        gun.shots += 1
        sound = str(setting(entity, "sound") or "")
        audio = getattr(self.engine, "sound", None)
        if sound and audio is not None:
            if camps.camp_of(entity):                     # stratégie : là où le joueur regarde
                audio.play_at(sound, entity.x, entity.y)
            else:
                audio.play(sound)
        self.engine.events.emit("projectile.fired", entity, count)
        return count

    def shoot(self, x: float, y: float, vx: float, vy: float, *, size: float = 4.0,
              amount: int = 1, target: str = "player", life: float = 4.0,
              color: str = "#ffe066", image: str = "", walls: bool = True,
              effect: str = "sparkles", source: EntityData | None = None,
              camp: int = 0, splash: float = 0.0, vs_buildings: float = 1.0,
              trail: str = "") -> Bullet:
        """Lance un projectile sans ``Shooter`` (depuis un script).

        Args:
            x: départ, dans le monde.
            y: départ (y vers le bas).
            vx: vitesse horizontale (pixels par seconde).
            vy: vitesse verticale, y vers le bas.
            size: diamètre de collision (et côté du carré sans image).
            amount: dégâts.
            target: qui il blesse : ``"player"``, ``"enemies"`` ou ``"all"``.
            life: durée de vie (secondes).
            color: couleur ``#rrggbb`` du carré, sans image.
            image: image du projectile (relative au projet), dessinée vers la droite.
            walls: arrêté par les murs.
            effect: effet de particules à l'impact.
            source: le tireur (jamais touché par son propre tir).
            camp: camp du tireur (cible ``"foes"``).
            splash: rayon des dégâts de zone autour de l'impact (0 : aucun).
            vs_buildings: dégâts aux bâtiments, en fois ``amount``.
            trail: effet de particules laissé derrière lui.
        """
        bullet = Bullet(x, y, vx, vy, max(0.5, size / 2), int(amount), target, source,
                        float(life), bool(walls), str(effect or ""), camp=int(camp),
                        splash=max(0.0, float(splash)), vs_buildings=max(0.0, float(vs_buildings)),
                        trail=str(trail or ""))
        bullet.drawable = self._drawable(bullet, image, size, color)
        self._keep(bullet)
        return bullet

    def set_shooter(self, entity: EntityData, **changes) -> bool:
        """Change le tir de ``entity`` (une amélioration ramassée) : chaque
        réglage donné remplace celui du ``Shooter`` ; un ``Shooter`` est
        ajouté s'il n'y en a pas.

        Returns:
            ``False`` si un réglage est inconnu (rien n'est changé).
        """
        known = {f["key"] for f in ComponentData.REGISTRY.get("Shooter", [])}
        if any(key not in known for key in changes):
            return False
        component = entity.get_component("Shooter") or entity.add_component("Shooter")
        component.props.update(changes)
        if entity.uid not in self.guns and self.engine.scene is not None \
                and self.engine.scene.find_entity(entity.uid) is not None:
            self._add(entity)
        return True

    def clear(self) -> None:
        """Retire tous les projectiles en vol."""
        for bullet in self.bullets:
            self._forget(bullet)
        self.bullets.clear()

    # --- interne ----------------------------------------------------------

    def _on_scene_loaded(self, scene: SceneDocument) -> None:
        self.clear()
        self.guns.clear()
        for entity in scene.all_entities():
            self._add(entity)

    def _scan(self) -> None:
        if self.engine.scene is not None:
            for entity in self.engine.scene.all_entities():
                self._add(entity)

    def _add(self, entity: EntityData) -> None:
        if entity.has_component("Shooter") and entity.uid not in self.guns:
            self.guns[entity.uid] = Gun(entity, timer=max(0.0, float(setting(entity, "delay"))))

    def _on_removed(self, entity: EntityData) -> None:
        self.guns.pop(entity.uid, None)
        for bullet in self.bullets:
            if bullet.source is entity:
                bullet.source = None

    def _wants_to_fire(self, gun: Gun) -> bool:
        """Le tireur doit-il tirer à cette image (selon ``fire``) ?"""
        entity = gun.entity
        health = getattr(self.engine, "health", None)
        if health is not None and (health.is_dead(entity) or health.is_stunned(entity)):
            return False
        mode = str(setting(entity, "fire"))
        if mode == "key":
            dialog = getattr(self.engine, "dialog", None)
            inp = getattr(self.engine, "input", None)
            return (roles.is_player(entity) and inp is not None and inp.is_down("attack")
                    and not (dialog is not None and dialog.active))
        if mode != "auto":
            return False
        camera = getattr(self.engine, "camera", None)
        if camera is not None and not camps.camp_of(entity) \
                and not camera.on_screen(entity.x, entity.y, FIRE_MARGIN):
            return False                    # une tour d'un camp tire aussi hors de la vue
        return not float(setting(entity, "range") or 0.0) or self.target_of(entity) is not None

    def target_of(self, entity: EntityData) -> EntityData | None:
        """Cible du ``Shooter`` de ``entity`` : parmi les entités qu'il blesse,
        à sa portée (``range`` depuis le canon ; 0 : partout), celle que
        désigne ``priority`` (la plus proche, la plus avancée sur son chemin,
        la moins avancée, la plus faible, la plus forte) ; ``None`` : aucune."""
        x = entity.x + float(setting(entity, "offset_x"))
        y = entity.y + float(setting(entity, "offset_y"))
        reach = max(0.0, float(setting(entity, "range") or 0.0))
        found: list[tuple[EntityData, float]] = []
        for other in self._targets(entity, str(setting(entity, "target")),
                                   camps.camp_of(entity)):
            cx, cy = collider_box(other).center
            distance = math.hypot(cx - x, cy - y)
            if not reach or distance <= reach:
                found.append((other, distance))
        if not found:
            return None
        priority = str(setting(entity, "priority") or "nearest")
        movers = getattr(self.engine, "movers", None)

        def rank(found_one: tuple[EntityData, float]) -> tuple[float, float]:
            other, distance = found_one
            if priority in ("first", "last") and movers is not None:
                done = movers.progress(other)
                return (-done if priority == "first" else done), distance
            if priority in ("weakest", "strongest"):
                life = _life(other)
                return (life if priority == "weakest" else -life), distance
            return distance, 0.0

        return min(found, key=rank)[0]

    def _targets(self, shooter: EntityData | None, target: str,
                 camp: int = 0) -> list[EntityData]:
        """Entités vivantes qu'un tir de ``shooter`` (du camp ``camp``) peut blesser."""
        scene = self.engine.scene
        health = getattr(self.engine, "health", None)
        if scene is None:
            return []
        return [e for e in scene.all_entities()
                if e is not shooter and e.has_component("Health") and hurts(target, e, camp)
                and not (health is not None and health.is_dead(e))]

    def _launch(self, entity: EntityData, x: float, y: float, vx: float, vy: float) -> None:
        self.shoot(x, y, vx, vy, size=max(1.0, float(setting(entity, "size"))),
                   amount=int(setting(entity, "amount")), target=str(setting(entity, "target")),
                   life=float(setting(entity, "life")), color=str(setting(entity, "color")),
                   image=str(setting(entity, "bullet") or ""), walls=bool(setting(entity, "walls")),
                   effect=str(setting(entity, "effect") or ""), source=entity,
                   camp=camps.camp_of(entity), splash=float(setting(entity, "splash") or 0.0),
                   vs_buildings=float(setting(entity, "vs_buildings") or 0.0),
                   trail=str(setting(entity, "trail") or ""))

    def _keep(self, bullet: Bullet) -> None:
        self.bullets.append(bullet)
        while len(self.bullets) > MAX_BULLETS:
            self._forget(self.bullets.pop(0))

    def _drawable(self, bullet: Bullet, image: str, size: float, color: str):
        render = getattr(self.engine, "render", None)
        if render is None:
            return None
        if image:
            resources = getattr(self.engine, "resources", None)
            path = resources.resolve(image) if resources is not None else image
            drawable = render.add_image(self, path, bullet.x, bullet.y, anchor="center",
                                        layer=BULLET_LAYER)
            drawable.set_style(rotation=-math.degrees(math.atan2(-bullet.vy, bullet.vx)))
            return drawable
        return render.add_dot(self, bullet.x, bullet.y, size, _color(color), layer=BULLET_LAYER)

    def _forget(self, bullet: Bullet) -> None:
        if bullet.drawable is not None:
            bullet.drawable.delete()
            bullet.drawable = None

    def _move(self, dt: float) -> None:
        """Avance les projectiles ; retire ceux qui ont fini ou touché."""
        if not self.bullets:
            return
        camera = getattr(self.engine, "camera", None)
        physics = getattr(self.engine, "physics", None)
        health = getattr(self.engine, "health", None)
        targets: dict[tuple[str, int], list[tuple[EntityData, Box]]] = {}
        walls = physics.wall_bounds() if physics is not None else []
        keep: list[Bullet] = []
        for bullet in self.bullets:
            bullet.life -= dt
            bullet.x += bullet.vx * dt
            bullet.y += bullet.vy * dt
            gone = bullet.life <= 0.0 or (
                camera is not None and not bullet.camp
                and not camera.on_screen(bullet.x, bullet.y, VIEW_MARGIN))
            if not gone and bullet.walls and any(
                    left <= bullet.x + bullet.radius and bullet.x - bullet.radius <= right
                    and top <= bullet.y + bullet.radius and bullet.y - bullet.radius <= bottom
                    for left, top, right, bottom in walls):      # tri rapide, puis forme exacte
                gone = physics.wall_in_box(bullet.x, bullet.y, bullet.radius, bullet.radius)
            if not gone:
                key = (bullet.target, bullet.camp)
                if key not in targets:
                    targets[key] = [(e, collider_box(e))
                                    for e in self._targets(None, *key)]
                for entity, box in targets[key]:
                    if entity is bullet.source or not _overlaps(bullet.x, bullet.y,
                                                                 bullet.radius, box):
                        continue
                    gone = True
                    if health is not None:
                        struck = [entity]
                        if bullet.splash > 0.0:          # dégâts de zone : les voisins aussi
                            struck += [e for e, b in targets[key] if e is not entity
                                       and e is not bullet.source
                                       and _overlaps(bullet.x, bullet.y, bullet.splash, b)]
                        for victim in struck:
                            health.hit(victim, self._damage(bullet, victim), bullet.source)
                    self._impact(bullet)
                    self.engine.events.emit("projectile.hit", entity, bullet.source)
                    break
            if gone:
                self._forget(bullet)
            else:
                if bullet.drawable is not None:
                    self._place(bullet)
                if bullet.trail:
                    self._trail(bullet, dt)
                keep.append(bullet)
        self.bullets = keep

    def _trail(self, bullet: Bullet, dt: float) -> None:
        """Une particule de la traînée de temps en temps."""
        bullet._trail_wait -= dt
        if bullet._trail_wait > 0.0:
            return
        bullet._trail_wait = TRAIL_EVERY
        particles = getattr(self.engine, "particles", None)
        if particles is not None:
            particles.burst(bullet.trail, bullet.x, bullet.y, 1)

    @staticmethod
    def _damage(bullet: Bullet, victim: EntityData) -> int:
        """Dégâts de ``bullet`` à ``victim`` (plus, ou moins, à un bâtiment)."""
        if victim.has_component("Building") and bullet.vs_buildings != 1.0:
            return max(0, round(bullet.amount * bullet.vs_buildings))
        return bullet.amount

    def _place(self, bullet: Bullet) -> None:
        drawable = bullet.drawable
        if hasattr(drawable, "place"):
            drawable.place(bullet.x, bullet.y, drawable.size, drawable.color)
        else:
            drawable.move(bullet.x, bullet.y)

    def _impact(self, bullet: Bullet) -> None:
        particles = getattr(self.engine, "particles", None)
        if bullet.effect and particles is not None:
            particles.burst(bullet.effect, bullet.x, bullet.y, HIT_PARTICLES)
