from pathlib import Path

def build_cmd(project: str):
    print(f"🔧 Building {project}")
    build_dir = Path(project) / "build"
    build_dir.mkdir(exist_ok=True)
    (build_dir / "game.build").write_text("compiled_project_placeholder")
    print("✔ Build complete")