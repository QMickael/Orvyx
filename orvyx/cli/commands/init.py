import sys

from orvyx.core.project import TEMPLATES, create_project

# Nom en ligne de commande → nom de template du projet
CLI_TEMPLATES = {t.lower(): t for t in TEMPLATES}   # empty, platformer, top-down, rpg
CLI_TEMPLATES["blank"] = "Empty"                     # ancien nom, conservé


def init_cmd(name: str, template: str = "empty", location: str = ".") -> None:
    try:
        root, _ = create_project(name, location, template=CLI_TEMPLATES[template])
    except OSError as e:
        print(f"❌ Impossible de créer le projet : {e}")
        sys.exit(1)
    print(f"✔ Projet '{name}' créé dans {root} (template : {CLI_TEMPLATES[template]})")
    print(f"  Lancer le jeu : orvyx run {root}")
