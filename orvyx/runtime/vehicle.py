"""Conduite d'un véhicule vu de dessus (pur Python, sans pyglet).

Un véhicule a un **cap** (degrés, sens horaire comme la rotation du
Transform : 0 à droite, 90 en bas de l'écran) et une vitesse. Son image
regarde vers la droite quand le cap vaut 0.

- l'accélérateur (``throttle`` positif) le pousse vers l'avant ; négatif,
  il freine, puis recule (à :data:`REVERSE` de la vitesse maximale) ;
- sans gaz, il ralentit seul (:data:`COAST`) ;
- le volant (``steer``, -1 à gauche, 1 à droite) le fait tourner, d'autant
  moins qu'il va lentement (à l'arrêt, il ne tourne pas) ; en marche
  arrière, le volant s'inverse, comme une voiture ;
- l'**adhérence** (``grip``, 0 à 1) efface la vitesse de côté : à 1, il va
  où il regarde ; plus bas, il dérape dans les virages.

La **surface** sous lui (:class:`~orvyx.core.surfaces.Surface`) multiplie
sa vitesse maximale (herbe, boue) et retire de l'adhérence et de la prise
de l'accélérateur (glace). Trop rapide pour sa surface, il ralentit
jusqu'à la nouvelle limite, sans s'arrêter net.

Le joueur s'en sert (``steering`` « vehicle » du ``PlayerController``,
voir :mod:`~orvyx.runtime.managers.entities`), et les adversaires d'une
course aussi.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from orvyx.core.surfaces import Surface

#: Vitesse maximale en marche arrière, en part de la vitesse maximale.
REVERSE = 0.4
#: Ralentissement sans gaz, en part de l'accélération.
COAST = 0.6
#: Freinage (gaz contraire à la marche), en part de l'accélération.
BRAKE = 2.5
#: Au-dessus de cette part de la vitesse maximale, il tourne pleinement.
FULL_TURN = 0.35
#: Adhérence : il garde ``(1 - adhérence) ** GRIP_RATE`` de sa vitesse de côté
#: par seconde (à 1, il n'en garde rien).
GRIP_RATE = 15.0
#: Part de l'accélération perdue sur une surface qui glisse complètement.
SLIP_THROTTLE = 0.7


@dataclass
class Vehicle:
    """Un véhicule et son état.

    Attributes:
        max_speed: vitesse maximale (pixels par seconde), sur route.
        acceleration: accélération (pixels par seconde²).
        turn_speed: vitesse de rotation à pleine vitesse (degrés par seconde).
        grip: adhérence, de 0 (savonnette) à 1 (sur des rails).
        heading: cap en degrés (sens horaire, 0 à droite).
        vx, vy: vitesse dans le monde (pixels par seconde).
    """

    max_speed: float = 120.0
    acceleration: float = 160.0
    turn_speed: float = 180.0
    grip: float = 0.85
    heading: float = 0.0
    vx: float = 0.0
    vy: float = 0.0

    @property
    def forward(self) -> tuple[float, float]:
        """Vecteur unitaire de son cap."""
        a = math.radians(self.heading)
        return math.cos(a), math.sin(a)

    @property
    def speed(self) -> float:
        """Vitesse vers l'avant (négative : il recule)."""
        fx, fy = self.forward
        return self.vx * fx + self.vy * fy

    @property
    def drift(self) -> float:
        """Vitesse de côté (positive : il glisse vers sa droite)."""
        fx, fy = self.forward
        return -self.vx * fy + self.vy * fx

    def step(self, throttle: float, steer: float, dt: float,
             surface: Surface | None = None) -> tuple[float, float]:
        """Avance l'état de ``dt`` secondes ; rend la vitesse ``(vx, vy)``.

        Args:
            throttle: gaz, de -1 (frein, marche arrière) à 1.
            steer: volant, de -1 (à gauche) à 1 (à droite).
            dt: durée (secondes).
            surface: la surface sous le véhicule (route sans).
        """
        if dt <= 0.0:
            return self.vx, self.vy
        surface = surface or Surface()
        throttle = max(-1.0, min(1.0, float(throttle)))
        steer = max(-1.0, min(1.0, float(steer)))
        top = max(0.0, self.max_speed) * surface.speed
        forward, side = self.speed, self.drift

        # Volant : d'autant moins efficace qu'il va lentement.
        if self.max_speed > 0.0 and steer:
            share = min(1.0, abs(forward) / (self.max_speed * FULL_TURN))
            sense = 1.0 if forward >= 0.0 else -1.0
            self.heading = (self.heading + steer * sense * share * self.turn_speed * dt) % 360.0
            # La vitesse suit le nouveau cap : ce qu'elle a de côté sera effacé par l'adhérence.
            a = math.radians(self.heading)
            fx, fy = math.cos(a), math.sin(a)
            forward = self.vx * fx + self.vy * fy
            side = -self.vx * fy + self.vy * fx

        # Gaz, frein, roue libre.
        grip = max(0.0, min(1.0, self.grip)) * (1.0 - surface.slip)
        push = self.acceleration * (1.0 - surface.slip * SLIP_THROTTLE)
        if throttle and (forward == 0.0 or (throttle > 0.0) == (forward > 0.0)):
            forward += throttle * push * dt
        elif throttle:
            forward += throttle * push * BRAKE * dt
        else:
            forward = _toward(forward, 0.0, self.acceleration * COAST * (1.0 - surface.slip) * dt
                              + self.acceleration * 0.05 * dt)
        limit_high, limit_low = top, -top * REVERSE
        if forward > limit_high:                     # trop rapide pour la surface : il ralentit
            forward = max(limit_high, forward - self.acceleration * BRAKE * dt)
        elif forward < limit_low:
            forward = min(limit_low, forward + self.acceleration * BRAKE * dt)

        # Adhérence : la vitesse de côté s'efface.
        side *= (1.0 - grip) ** (GRIP_RATE * dt)
        fx, fy = self.forward
        self.vx = forward * fx - side * fy
        self.vy = forward * fy + side * fx
        return self.vx, self.vy

    def hit(self, vx: float, vy: float) -> None:
        """Vitesse réelle après la physique (un mur l'a arrêté) : elle remplace la sienne."""
        self.vx, self.vy = float(vx), float(vy)


def _toward(value: float, target: float, step: float) -> float:
    if value > target:
        return max(target, value - step)
    return min(target, value + step)
