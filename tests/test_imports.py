"""Chaque module d'orvyx doit s'importer : attrape les imports cassés
dans des modules que rien d'autre n'importe (ex. un panneau orphelin)."""
import importlib
import os
import pkgutil
import subprocess
import sys

import pytest

import orvyx

# Modules qui lancent quelque chose dès l'import
EXCLUS = {"orvyx.editor.main"}

MODULES = sorted(
    m.name for m in pkgutil.walk_packages(orvyx.__path__, "orvyx.")
    if m.name not in EXCLUS
)


def test_tous_les_paquets_sont_parcourus():
    # Garde-fou : un dossier sans __init__.py serait ignoré par walk_packages
    assert "orvyx.editor.ui.tabs.code_editor.lsp_client" in MODULES
    assert "orvyx.editor.ui.tabs.scene_editor.hierarchy_panel" in MODULES


@pytest.mark.parametrize("module", MODULES)
def test_import(module):
    importlib.import_module(module)


def test_qtpy_utilise_pyside6():
    """Même si PyQt6 est installé, l'éditeur doit imposer PySide6 à QtPy."""
    code = ("from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab; "
            "import qtpy; print(qtpy.API_NAME)")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                         env={**os.environ, "QT_QPA_PLATFORM": "offscreen"})
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "PySide6"
