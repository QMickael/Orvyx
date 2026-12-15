"""``orvyx init`` : crée un projet (même format que l'éditeur)."""

import sys

from orvyx.core.project import TEMPLATES, create_project

# Nom en ligne de commande → nom de template du projet
CLI_TEMPLATES = {t.lower(): t for t in TEMPLATES}   # empty, platformer, top-down, shmup, tower-defense, racing, strategy, rpg
CLI_TEMPLATES["blank"] = "Empty"                     # ancien nom, conservé


def init_cmd(name: str, template: str = "empty", location: str = ".") -> None:
    """Crée le projet ``name`` dans ``location`` à partir d'un modèle.

    Sort avec le code 1 si la création échoue (dossier existant…).
    """
    try:
        root, _ = create_project(name, location, template=CLI_TEMPLATES[template])
    except OSError as e:
        print(f"❌ Impossible de créer le projet : {e}")
        sys.exit(1)
    print(f"✔ Projet '{name}' créé dans {root} (template : {CLI_TEMPLATES[template]})")
    print(f"  Lancer le jeu : orvyx run {root}")
