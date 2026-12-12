"""``orvyx run`` : lance le jeu d'un projet."""

def run_cmd(project: str, scene: str | None = None, scale: int | None = None):
    """Lance le jeu du projet ``project`` (moteur ``orvyx.runtime``), depuis
    sa première scène ou depuis ``scene`` (fichier relatif au projet) ;
    ``scale`` agrandit la fenêtre (2 : deux fois plus grande)."""
    print(f"▶ Running {project}" + (f" ({scene})" if scene else ""))
    if scale:
        import os

        from orvyx.runtime.engine import WINDOW_SCALE_ENV
        os.environ[WINDOW_SCALE_ENV] = str(scale)
    from orvyx.runtime.launcher import launch_project
    launch_project(project, scene)