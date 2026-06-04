from pathlib import Path

TEMPLATES = {
    "blank": [],
    "platformer": ["scenes/level1.json", "assets/player.png"],
    "shooter": ["scenes/stage1.json", "assets/ship.png"],
}

def init_cmd(name: str, template: str = "blank"):
    project_dir = Path(name)
    project_dir.mkdir(exist_ok=True)
    (project_dir / "project.orvyx").write_text(
        f"name = \"{name}\"\nversion = \"0.1\"\ntemplate = \"{template}\"\n"
    )
    (project_dir / "scenes").mkdir(exist_ok=True)
    (project_dir / "assets").mkdir(exist_ok=True)
    for rel_path in TEMPLATES.get(template, []):
        f = project_dir / rel_path
        f.parent.mkdir(exist_ok=True)
        f.touch()
    print(f"✔ Project '{name}' créé (template: {template})")