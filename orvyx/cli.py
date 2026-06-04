"""
CLI entry point for Orvyx.

Usage:
    orvyx --version       Affiche la version
    orvyx open            Lance l'éditeur OrvyxEd
    orvyx doctor          Vérification automatique des dépendances
"""

import argparse
import sys
import importlib.metadata as m


def _launch_editor() -> None:
    """Démarre l'application PyQt6 de l'éditeur."""
    try:
        from PyQt6.QtWidgets import QApplication
    except ImportError:
        print(
            "Erreur : PyQt6 n'est pas installé.\n"
            "Installe-le avec : pip install PyQt6",
            file=sys.stderr,
        )
        sys.exit(1)

    # Import local — l'éditeur principal doit exposer une fonction run()
    # ou une classe MainWindow dans orvyx.editor.main
    try:
        from orvyx.editor.main import main  # adapte ce chemin si besoin
    except ImportError as exc:
        print(f"Erreur lors du chargement de l'éditeur : {exc}", file=sys.stderr)
        sys.exit(1)

    main()


def main(argv: list[str] | None = None) -> None:
    from orvyx import __version__

    parser = argparse.ArgumentParser(
        prog="orvyx",
        description="Orvyx — moteur et éditeur de jeux 2D en Python.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Commandes disponibles :\n"
            "  open      Lance l'éditeur OrvyxEd\n"
            "  doctor    Vérification automatique des dépendances\n"
            "\n"
            "Exemples :\n"
            "  orvyx open\n"
            "  orvyx doctor\n"
            "  orvyx --version\n"
        ),
    )

    parser.add_argument(
        "--version", "-V",
        action="version",
        version=f"orvyx {__version__}",
    )

    subparsers = parser.add_subparsers(dest="command")

    # Sous-commande : orvyx open
    open_parser = subparsers.add_parser(
        "open",
        help="Lance l'éditeur OrvyxEd",
    )
    open_parser.add_argument(
        "project",
        nargs="?",
        default=None,
        metavar="PROJET",
        help="Chemin vers un dossier de projet à ouvrir (optionnel)",
    )

    args = parser.parse_args(argv)

    if args.command == "open":
        _launch_editor()
    elif args.command == "doctor":
        doctor()
    else:
        # Aucune commande fournie → affiche l'aide
        parser.print_help()
        sys.exit(0)

def doctor():
    print("🧪 Orvyx Doctor\n")

    # Python
    print(f"🐍 Python: {sys.version.split()[0]}")

    # Orvyx version
    try:
        print(f"📦 Orvyx: {m.version('orvyx')}")
    except Exception:
        print("❌ Orvyx not installed correctly")

    print("\n📦 Dependencies:")

    deps = ["PyQt6", "pyglet", "pymunk", "qtawesome"]

    for dep in deps:
        try:
            m.version(dep)
            print(f"  ✅ {dep}")
        except Exception:
            print(f"  ❌ {dep} missing")

    print("\n🖥️ Qt check:")

    try:
        from PyQt6.QtWidgets import QApplication
        app = QApplication([])
        print("  ✅ Qt can initialize")
        app.quit()
    except Exception as e:
        print(f"  ❌ Qt error: {e}")

    print("\n🔚 Doctor finished")


if __name__ == "__main__":
    main()
