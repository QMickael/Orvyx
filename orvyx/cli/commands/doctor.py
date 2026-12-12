"""``orvyx doctor`` : diagnostic de l'installation (Python, dépendances, Qt…)."""

import sys
import importlib.metadata as m

MIN_PYTHON = (3, 10)

# Noms de distribution PyPI (ceux de pyproject.toml)
DEPS = [
    # Éditeur
    "PySide6", "QtAwesome", "qt-themes", "platformdirs",
    # Moteur
    "pyglet", "pymunk",
    # Images
    "Pillow", "pygifsicle",
    # CodEd (LSP / formatage)
    "pyright", "nodejs-wheel-binaries", "ruff",
]

# Dépendances optionnelles : leur absence n'est pas une erreur
OPTIONAL_DEPS = {
    "pyinstaller": "nécessaire pour `orvyx build` (pip install \"orvyx[build]\")",
    "pyte": "terminal intégré de CodEd, Linux et macOS (pip install \"orvyx[terminal]\")",
}

def doctor_cmd():
    """Lance tous les contrôles et affiche le bilan ; code 1 en cas d'erreur."""
    print("🧪 Orvyx Doctor\n")
    errors = 0
    errors += check_python()
    errors += check_orvyx()
    errors += check_dependencies()
    errors += check_qt()
    errors += check_opengl()
    check_optional()
    if errors == 0:
        print("\n✔ Doctor finished — tout est OK")
    else:
        print(f"\n⚠ Doctor finished — {errors} problème(s) détecté(s)")

def check_python() -> int:
    """Version de Python suffisante ? Renvoie le nombre d'erreurs (0 ou 1)."""
    version = sys.version.split()[0]
    major, minor = sys.version_info[:2]
    if (major, minor) < MIN_PYTHON:
        print(f"❌ Python {version} — minimum requis : {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
        return 1
    print(f"🐍 Python: {version} ✅")
    return 0

def check_orvyx() -> int:
    """Orvyx installé (métadonnées du paquet) ? Renvoie le nombre d'erreurs."""
    try:
        version = m.version("orvyx")
        print(f"📦 Orvyx: {version} ✅")
        return 0
    except Exception:
        print("❌ Orvyx non installé correctement")
        return 1

def check_dependencies() -> int:
    """Dépendances obligatoires présentes ? Renvoie le nombre d'erreurs."""
    print("\n📦 Dependencies:")
    errors = 0
    for dep in DEPS:
        try:
            version = m.version(dep)
            print(f"  ✅ {dep} ({version})")
        except Exception:
            print(f"  ❌ {dep} — non installé")
            errors += 1
    return errors

def check_qt() -> int:
    """Qt (PySide6) s'initialise-t-il ? Renvoie le nombre d'erreurs."""
    print("\n🖥️ Qt check:")
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import qVersion
        QApplication.instance() or QApplication([])
        print(f"  ✅ Qt {qVersion()} initialisé")
        return 0
    except Exception as e:
        print(f"  ❌ Qt error: {e}")
        return 1

def check_opengl() -> int:
    """Contrôle OpenGL : ouvre une fenêtre pyglet cachée et lit la version du pilote."""
    print("\n🎮 OpenGL check:")
    try:
        import pyglet

        window = pyglet.window.Window(visible=False)
        try:
            info = window.context.get_info()
            print(f"  ✅ pyglet {pyglet.version}, OpenGL {info.version}")
            print(f"     {info.renderer} ({info.vendor})")
        finally:
            window.close()
        return 0
    except Exception as e:
        print(f"  ❌ OpenGL error: {e}")
        return 1


def check_optional() -> None:
    """Liste les outils optionnels (PyInstaller, gifsicle) et à quoi ils servent."""
    import shutil

    print("\n🧩 Optionnel:")
    for dep, usage in OPTIONAL_DEPS.items():
        try:
            print(f"  ✅ {dep} ({m.version(dep)})")
        except m.PackageNotFoundError:
            print(f"  ⚠️  {dep} — non installé : {usage}")

    if shutil.which("gifsicle") is None:
        print("  ⚠️  gifsicle — introuvable : les GIF exportés par SpritEd ne seront pas "
              "optimisés (apt/brew install gifsicle)")
    else:
        print("  ✅ gifsicle")
