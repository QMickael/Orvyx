"""Arguments de la commande ``orvyx`` et de ses sous-commandes."""

import argparse

import orvyx

from orvyx.cli.commands.init import CLI_TEMPLATES

def create_parser():
    """Analyseur des arguments : ``init``, ``run``, ``check``, ``build``, ``export``,
    ``open``, ``doctor``, ``version``, ``clean``, ``example``.
    """
    parser = argparse.ArgumentParser(prog="orvyx")
    parser.add_argument("--version", action="version", version=f"orvyx {orvyx.__version__}")
    sub = parser.add_subparsers(dest="cmd")

    # INIT
    p_init = sub.add_parser("init")
    p_init.add_argument("name")
    p_init.add_argument("--template", default="empty", choices=list(CLI_TEMPLATES))

    # RUN
    p_run = sub.add_parser("run")
    p_run.add_argument("project")
    p_run.add_argument("--scene", default=None,
                       help="scène de départ, relative au projet (scenes/maison.scene)")
    p_run.add_argument("--scale", type=int, choices=(1, 2, 3, 4), default=None,
                       help="agrandit la fenêtre du jeu (2 : deux fois plus grande)")

    # CHECK
    p_check = sub.add_parser("check", help="vérifie les références du projet")
    p_check.add_argument("project")

    # BUILD
    p_build = sub.add_parser("build")
    p_build.add_argument("project")

    # EXPORT
    p_export = sub.add_parser("export")
    p_export.add_argument("project")
    p_export.add_argument("--platform", default="linux")

    # OPEN
    sub.add_parser("open")

    # DOCTOR
    sub.add_parser("doctor")

    # VERSION
    sub.add_parser("version")

    # CLEAN
    p_clean = sub.add_parser("clean")
    p_clean.add_argument("project")

    # EXAMPLE
    p_example = sub.add_parser("example", help="liste les exemples livrés, ou en copie un")
    p_example.add_argument("name", nargs="?", default=None)
    p_example.add_argument("destination", nargs="?", default=".")

    return parser