"""PhysicsManager : l'espace pymunk 7 et son pas de temps fixe."""

import pymunk

from orvyx.runtime.managers.base import Manager

#: Gravité appliquée quand le projet l'active (pixels / s², vers le bas).
DEFAULT_GRAVITY = (0.0, -900.0)


class PhysicsManager(Manager):
    """Calcul physique : espace pymunk, avancé par pas fixes.

    Le pas vaut ``1 / fps`` du projet. Le temps réel écoulé est accumulé et
    consommé par pas entiers, pour que la simulation ne dépende pas de la
    cadence d'affichage ; au plus :attr:`MAX_STEPS` pas par image, pour ne
    pas s'emballer après un gel de la fenêtre.

    Les réactions aux contacts (déclencheurs, zones) reviendront au
    CollisionManager.
    """

    name = "physics"
    MAX_STEPS = 5
    #: Tolérance d'arrondi : 0,03 - 0,02 + 0,01 vaut 0,0199… et sauterait un pas.
    _EPSILON = 1e-9

    def setup(self) -> None:
        """Crée l'espace, avec la gravité si le projet l'active."""
        project = self.engine.project
        self.step = 1.0 / project.fps
        self._accumulator = 0.0
        self.space = pymunk.Space()
        self.space.gravity = DEFAULT_GRAVITY if project.gravity_enabled else (0.0, 0.0)

    def update(self, dt: float) -> None:
        """Consomme ``dt`` par pas fixes de :attr:`step` secondes."""
        self._accumulator += dt
        steps = 0
        while self._accumulator >= self.step - self._EPSILON and steps < self.MAX_STEPS:
            self.space.step(self.step)
            self._accumulator -= self.step
            steps += 1
        if steps == self.MAX_STEPS or self._accumulator < 0.0:
            self._accumulator = 0.0

    def shutdown(self) -> None:
        """Vide l'espace."""
        self.space.remove(*self.space.bodies, *self.space.shapes, *self.space.constraints)
