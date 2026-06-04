def run_cmd(project: str):
    print(f"▶ Running {project}")
    from orvyx.runtime.launcher import launch_project
    launch_project(project)