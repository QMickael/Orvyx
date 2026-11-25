"""Chaque module d'orvyx doit s'importer : attrape les imports cassés
dans des modules que rien d'autre n'importe (ex. un panneau orphelin)."""
import importlib
import pkgutil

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
    assert "orvyx.editor.ui.tabs.scene_editor.project_panel" in MODULES


@pytest.mark.parametrize("module", MODULES)
def test_import(module):
    importlib.import_module(module)
