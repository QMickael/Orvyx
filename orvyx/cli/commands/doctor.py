import sys
import importlib.metadata as m

MIN_PYTHON = (3, 10)

DEPS = [
    # Core
    "PyQt6", "pyglet", "pymunk", "QtAwesome", "QtPy",
    # LSP / linting
    "pyright", "ruff", "jedi",
    # Packaging / build
    "packaging", "pathspec", "platformdirs",
    # Misc
    "python-xlib", "click",
]

def doctor_cmd():
    print("🧪 Orvyx Doctor\n")
    errors = 0
    errors += check_python()
    errors += check_orvyx()
    errors += check_dependencies()
    errors += check_qt()
    errors += check_opengl()
    if errors == 0:
        print("\n✔ Doctor finished — tout est OK")
    else:
        print(f"\n⚠ Doctor finished — {errors} problème(s) détecté(s)")

def check_python() -> int:
    version = sys.version.split()[0]
    major, minor = sys.version_info[:2]
    if (major, minor) < MIN_PYTHON:
        print(f"❌ Python {version} — minimum requis : {MIN_PYTHON[0]}.{MIN_PYTHON[1]}")
        return 1
    print(f"🐍 Python: {version} ✅")
    return 0

def check_orvyx() -> int:
    try:
        version = m.version("orvyx")
        print(f"📦 Orvyx: {version} ✅")
        return 0
    except Exception:
        print("❌ Orvyx non installé correctement")
        return 1

def check_dependencies() -> int:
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
    print("\n🖥️ Qt check:")
    try:
        from PySide6.QtWidgets import QApplication
        from PySide6.QtCore import QT_VERSION_STR
        app = QApplication.instance() or QApplication([])
        print(f"  ✅ Qt {QT_VERSION_STR} initialisé")
        return 0
    except Exception as e:
        print(f"  ❌ Qt error: {e}")
        return 1

def check_opengl() -> int:
    print("\n🎮 OpenGL check:")
    try:
        import pyglet.gl
        print("  ✅ pyglet.gl importé")
        return 0
    except Exception as e:
        print(f"  ❌ OpenGL error: {e}")
        return 1

    import shutil
    if shutil.which("gifsicle") is None:
        warn("gifsicle not found — GIF export will fail. Install via: apt/brew install gifsicle")