"""``orvyx build`` : exécutable autonome du jeu (PyInstaller)."""

import subprocess
import sys
from pathlib import Path


def build_cmd(project_path: str = ".") -> None:
    """Construit l'exécutable du projet dans ``dist/`` (et un ``.desktop`` sous Linux).

    Les dossiers ``assets``, ``scenes``, ``scripts``, ``maps``, ``lang`` et le manifeste sont
    embarqués. Sort avec le code 1 si ``main.py`` manque, si PyInstaller
    n'est pas installé ou si la construction échoue.

    Args:
        project_path: dossier du projet (ou un fichier qu'il contient).
    """
    root = Path(project_path)
    if root.is_file():
        root = root.parent

    root = root.resolve()

    main_py = root / "main.py"
    if not main_py.exists():
        print(f"Erreur : {main_py} introuvable")
        sys.exit(1)                     # code d'erreur : l'éditeur affiche l'échec

    import importlib.util
    if importlib.util.find_spec("PyInstaller") is None:
        print("Erreur : PyInstaller n'est pas installé. Installez-le avec : pip install orvyx[build]")
        sys.exit(1)

    safe_name = root.name.replace(" ", "_")
    sep = ";" if sys.platform.startswith("win") else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", safe_name,
        "--collect-all", "orvyx",
        "--collect-all", "pymunk",
        "--collect-all", "pyglet",
        "--distpath", str(root / "dist"),
        "--workpath", str(root / "build"),
        "--specpath", str(root / "build"),
    ]

    for folder in ("assets", "scenes", "scripts", "maps", "lang", "menus"):
        src = root / folder
        if src.exists():
            cmd += ["--add-data", f"{src}{sep}{folder}"]

    for orvyx_file in root.glob("*.orvyx"):
        cmd += ["--add-data", f"{orvyx_file}{sep}."]

    cmd.append(str(main_py))

    print(f"▶ Building {safe_name}...")
    if subprocess.run(cmd, cwd=str(root)).returncode != 0:
        print("Erreur : la construction a échoué (voir les messages de PyInstaller ci-dessus).")
        sys.exit(1)

    binary_path = root / "dist" / safe_name
    print(f"✔ Build terminé : {binary_path}")

    if sys.platform.startswith("linux"):
        _write_desktop_file(root, safe_name, binary_path)


def _write_desktop_file(root: Path, safe_name: str, binary_path: Path) -> None:
    import json

    orvyx_files = list(root.glob("*.orvyx"))
    title = safe_name
    icon = ""

    if orvyx_files:
        try:
            with orvyx_files[0].open("r", encoding="utf-8") as f:
                data = json.load(f)
            title = data.get("title", title)
            icon_rel = data.get("icon", "")
            if icon_rel:
                icon_path = root / icon_rel
                if icon_path.exists():
                    icon = str(icon_path)
        except (json.JSONDecodeError, OSError):
            pass

    desktop_content = (
        "[Desktop Entry]\n"
        f"Name={title}\n"
        f"Exec={binary_path}\n"
        f"Icon={icon}\n"
        "Type=Application\n"
        "Categories=Game;\n"
    )

    desktop_path = root / "dist" / f"{safe_name}.desktop"
    desktop_path.write_text(desktop_content, encoding="utf-8")
    desktop_path.chmod(0o755)

    print(f"✔ Fichier .desktop généré : {desktop_path}")
    print(f"  Pour l'installer : cp \"{desktop_path}\" ~/.local/share/applications/ && update-desktop-database ~/.local/share/applications/")