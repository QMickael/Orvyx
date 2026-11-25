import sys


def export_cmd(project: str, platform: str) -> None:
    # Pas encore implémenté : voir la roadmap (v0.0.0.3 — Build & export).
    # Pour un exécutable natif de la plateforme courante : `orvyx build`.
    print(f"❌ `orvyx export` n'est pas encore implémenté (projet : {project}, plateforme : {platform}).")
    print("   Pour un exécutable de la plateforme courante : orvyx build " + project)
    sys.exit(1)
