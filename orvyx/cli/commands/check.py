"""``orvyx check`` : vérifie les références d'un projet (voir :mod:`orvyx.core.checks`)."""

import sys


def check_cmd(project: str) -> None:
    """Écrit les problèmes du projet ``project`` ; code de sortie 1 s'il y a
    une erreur (les avertissements seuls ne font pas échouer)."""
    from orvyx.core.checks import check_project, count
    try:
        problems = check_project(project)
    except FileNotFoundError as e:
        print(f"✖ {e}")
        sys.exit(2)
    for problem in problems:
        print(("✖ " if problem.is_error else "⚠ ") + str(problem))
    errors, warnings = count(problems)
    if not problems:
        print("✔ Aucun problème")
    else:
        print(f"\n{errors} erreur(s), {warnings} avertissement(s)")
    if errors:
        sys.exit(1)
