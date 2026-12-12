"""``orvyx version`` : affiche la version installée."""

import orvyx


def version_cmd():
    """Affiche la version d'Orvyx (``orvyx.__version__``, la source unique)."""
    print(orvyx.__version__)
