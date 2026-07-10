import shutil
from pathlib import Path


def clean_cmd(project: str):
    print(f"🧹 Cleaning {project}...")

    for folder in ["build", "dist"]:
        path = Path(project) / folder
        if path.exists():
            shutil.rmtree(path)
            print(f"  🗑️  {folder}/ supprimé")
        else:
            print(f"  ⏭️  {folder}/ inexistant")

    for spec in Path(project).glob("*.spec"):
        spec.unlink()
        print(f"  🗑️  {spec.name} supprimé")

    print("✨ Clean terminé")