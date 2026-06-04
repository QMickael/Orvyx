import shutil
from pathlib import Path

def clean_cmd(project: str):
    print(f"🧹 Cleaning {project}...")
    for folder in ["build", "export"]:
        path = Path(project) / folder
        if path.exists():
            shutil.rmtree(path)
            print(f"  ✅ {folder}/ supprimé")
        else:
            print(f"  ⏭ {folder}/ inexistant")
    print("✔ Clean terminé")