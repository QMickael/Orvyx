"""``orvyx export`` : pas encore disponible (voir ``orvyx build``)."""

import sys


def export_cmd(project: str, platform: str) -> None:
    # Pas encore implémenté : voir la roadmap (v0.0.0.3 — Build & export).
    # Pour un exécutable natif de la plateforme courante : `orvyx build`.
    """Annonce que l'export n'existe pas encore et sort avec le code 1."""
    print(f"❌ `orvyx export` n'est pas encore implémenté (projet : {project}, plateforme : {platform}).")
    print("   Pour un exécutable de la plateforme courante : orvyx build " + project)
    sys.exit(1)
