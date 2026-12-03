"""``orvyx run`` : lance le jeu d'un projet."""

def run_cmd(project: str, scene: str | None = None):
    """Lance le jeu du projet ``project`` (moteur ``orvyx.runtime``), depuis
    sa première scène ou depuis ``scene`` (fichier relatif au projet)."""
    print(f"▶ Running {project}" + (f" ({scene})" if scene else ""))
    from orvyx.runtime.launcher import launch_project
    launch_project(project, scene)