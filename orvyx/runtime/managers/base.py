"""Classe de base des managers du moteur."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from orvyx.runtime.engine import Engine


class Manager:
    """Un domaine du moteur (physique, son, caméra…), piloté par l'``Engine``.

    Cycle de vie : :meth:`setup` au démarrage, puis à chaque image
    :meth:`update` et :meth:`draw` (dans l'ordre d'enregistrement des
    managers), enfin :meth:`shutdown` dans l'ordre inverse.

    Un manager n'importe pas les autres : il passe par ``self.engine.<nom>``
    ou par le bus ``self.engine.events``.

    Attributes:
        name: nom sous lequel l'``Engine`` expose le manager (``engine.physics``).
        pausable: le manager s'arrête-t-il quand le jeu est en pause
            (menu ouvert) ? Oui pour ce qui fait vivre le monde (physique,
            entités, animation…), non pour les entrées, les écrans et le rendu.
    """

    name: str = ""
    pausable: bool = False

    def __init__(self, engine: Engine) -> None:
        self.engine = engine

    def setup(self) -> None:
        """Prépare le manager ; tous les managers existent déjà."""

    def update(self, dt: float) -> None:
        """Avance d'une image.

        Args:
            dt: temps écoulé depuis l'image précédente, en secondes.
        """

    def draw(self) -> None:
        """Dessine ce qui revient au manager (rien par défaut)."""

    def status(self) -> dict:
        """Ce que le manager dit à l'éditeur qui a lancé le jeu (fichier d'état,
        voir :meth:`~orvyx.runtime.engine.Engine.status`) ; rien par défaut."""
        return {}

    def shutdown(self) -> None:
        """Libère les ressources du manager."""
