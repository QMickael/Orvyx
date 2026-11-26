"""``orvyx version`` : affiche la version installée."""

import importlib.metadata as m

def version_cmd():
    """Affiche la version d'Orvyx (métadonnées du paquet)."""
    try:
        print(m.version("orvyx"))
    except Exception:
        print("❌ Version introuvable")