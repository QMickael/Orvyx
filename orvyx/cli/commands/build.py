"""``orvyx build`` : exécutable autonome du jeu (PyInstaller)."""

import ast
import importlib.util
import subprocess
import sys
from pathlib import Path

import orvyx

from orvyx.core.project import GAME_DATA_FOLDERS


#: Modules jamais utiles à un jeu (éditeur, Qt) : écartés même si un import les cite.
EXCLUDED_MODULES = ("orvyx.editor", "orvyx.cli", "PySide6", "PyQt6", "PyQt5", "pyte")


def build_cmd(project_path: str = ".") -> None:
    """Construit l'exécutable du projet dans ``dist/`` (et un ``.desktop`` sous Linux).

    Les dossiers de données du jeu (:data:`~orvyx.core.project.GAME_DATA_FOLDERS`)
    et le manifeste sont embarqués. L'exécutable se vérifie sans fenêtre avec
    la variable ``ORVYX_SELF_TEST=1`` (voir :data:`orvyx.runtime.engine.SELF_TEST_ENV`). Sort avec le code 1 si ``main.py`` manque, si PyInstaller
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

    if importlib.util.find_spec("PyInstaller") is None:
        print("Erreur : PyInstaller n'est pas installé. Installez-le avec : pip install orvyx[build]")
        sys.exit(1)

    safe_name = root.name.replace(" ", "_")
    sep = ";" if sys.platform.startswith("win") else ":"

    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--onefile",
        "--name", safe_name,
        # orvyx installé en mode éditable (pip install -e) est invisible pour
        # PyInstaller : on lui montre le dossier du paquet pour qu'il en suive les imports.
        "--paths", str(Path(orvyx.__file__).resolve().parent.parent),
        "--collect-submodules", "orvyx.runtime",
        "--collect-submodules", "orvyx.core",
        "--collect-all", "pymunk",
        "--collect-all", "pyglet",
        "--distpath", str(root / "dist"),
        "--workpath", str(root / "build"),
        "--specpath", str(root / "build"),
    ]

    for module in EXCLUDED_MODULES:
        cmd += ["--exclude-module", module]
    for module in script_imports(root):
        cmd += ["--hidden-import", module]

    for folder in GAME_DATA_FOLDERS:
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


def script_imports(root: Path) -> list[str]:
    """Modules importés par les scripts du projet, à embarquer dans l'exécutable.

    Les scripts sont chargés à l'exécution depuis les données du jeu : PyInstaller
    ne les analyse pas. Les imports relatifs, ceux des scripts du projet entre eux
    et les modules introuvables (signalés) sont écartés.
    """
    scripts = root / "scripts"
    if not scripts.is_dir():
        return []
    local = {p.stem for p in scripts.rglob("*.py")} | {p.name for p in scripts.rglob("*") if p.is_dir()}
    found: set[str] = set()
    for path in sorted(scripts.rglob("*.py")):
        try:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue                        # `orvyx check` et la console le signalent déjà
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                found.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.module and not node.level:
                found.add(node.module)
    modules = []
    for name in sorted(found):
        top = name.split(".", 1)[0]
        if top in local or top == "__future__" or top in EXCLUDED_MODULES:
            continue
        try:
            known = importlib.util.find_spec(name) is not None
        except (ImportError, ValueError):
            known = False
        if known:
            modules.append(name)
        else:
            print(f"Attention : module « {name} » importé par un script, introuvable : non embarqué")
    return modules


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