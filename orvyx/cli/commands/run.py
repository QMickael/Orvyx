"""``orvyx run`` : lance le jeu d'un projet."""

def run_cmd(project: str):
    """Lance le jeu du projet ``project`` (moteur ``orvyx.runtime``)."""
    print(f"▶ Running {project}")
    from orvyx.runtime.launcher import launch_project
    launch_project(project)