"""Bus d'événements du moteur : les managers communiquent sans s'importer.

Un manager publie un événement par son nom (``"scene.loaded"``,
``"collision.begin"``…) ; ceux qui s'y sont abonnés sont appelés dans
l'ordre d'abonnement. Pur Python : utilisable sans fenêtre, donc testable.
"""

from collections import defaultdict
from collections.abc import Callable
from typing import Any

Handler = Callable[..., Any]


class EventBus:
    """Abonnements et publication d'événements nommés."""

    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)

    def subscribe(self, event: str, handler: Handler) -> None:
        """Abonne ``handler`` à ``event`` (un même handler n'est inscrit qu'une fois).

        Args:
            event: nom de l'événement.
            handler: appelé avec les arguments passés à :meth:`emit`.
        """
        handlers = self._handlers[event]
        if handler not in handlers:
            handlers.append(handler)

    def unsubscribe(self, event: str, handler: Handler) -> bool:
        """Désabonne ``handler`` de ``event``.

        Returns:
            True si le handler était abonné.
        """
        handlers = self._handlers.get(event)
        if not handlers or handler not in handlers:
            return False
        handlers.remove(handler)
        return True

    def emit(self, event: str, *args: Any, **kwargs: Any) -> None:
        """Publie ``event`` : appelle chaque abonné avec ``args`` et ``kwargs``.

        Un abonné peut se désabonner pendant la publication sans perturber
        les suivants.
        """
        for handler in list(self._handlers.get(event, ())):
            handler(*args, **kwargs)

    def clear(self) -> None:
        """Retire tous les abonnements (arrêt du moteur)."""
        self._handlers.clear()
