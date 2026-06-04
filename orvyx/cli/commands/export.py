from pathlib import Path

def export_cmd(project: str, platform: str):
    print(f"📦 Exporting {project} for {platform}")
    export_dir = Path(project) / "export"
    export_dir.mkdir(exist_ok=True)
    file = export_dir / f"{project}_{platform}.zip"
    file.write_text("fake_export_package")
    print(f"✔ Exported to {file}")