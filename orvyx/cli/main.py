"""Point d'entrée de la commande ``orvyx`` (``python -m orvyx.cli.main`` pour l'éditeur)."""

from orvyx.cli.parser import create_parser
from orvyx.cli.commands.init import init_cmd
from orvyx.cli.commands.run import run_cmd
from orvyx.cli.commands.build import build_cmd
from orvyx.cli.commands.check import check_cmd
from orvyx.cli.commands.export import export_cmd
from orvyx.cli.commands.open import open_cmd
from orvyx.cli.commands.doctor import doctor_cmd
from orvyx.cli.commands.version import version_cmd
from orvyx.cli.commands.clean import clean_cmd
from orvyx.cli.commands.example import example_cmd

def main():
    """Lit les arguments et lance la sous-commande demandée (sans sous-commande : aide)."""
    parser = create_parser()
    args = parser.parse_args()
    match args.cmd:
        case "init":
            init_cmd(args.name, args.template)
        case "run":
            run_cmd(args.project, args.scene, args.scale)
        case "check":
            check_cmd(args.project)
        case "build":
            build_cmd(args.project)
        case "export":
            export_cmd(args.project, args.platform)
        case "open":
            open_cmd()
        case "doctor":
            doctor_cmd()
        case "version":
            version_cmd()
        case "clean":
            clean_cmd(args.project)
        case "example":
            example_cmd(args.name, args.destination)
        case _:
            parser.print_help()


if __name__ == "__main__":      # python -m orvyx.cli.main (utilisé par l'éditeur)
    main()
