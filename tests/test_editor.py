"""Tests de l'éditeur qui ne nécessitent pas d'afficher de fenêtre."""
import json

import pytest

pytest.importorskip("PySide6")

from orvyx.editor.backend.project_manager import ProjectManager  # noqa: E402
from orvyx.editor.ui.theme import THEME_DISPLAY_NAMES, is_dark_theme, normalize_theme_name  # noqa: E402


@pytest.mark.parametrize("nom, attendu", [
    ("dark", "dracula"), ("light", "github_light"), ("auto", "dracula"),
    ("nord", "nord"), ("inexistant", "dracula"),
])
def test_normalize_theme_name(nom, attendu):
    assert normalize_theme_name(nom) == attendu


def test_is_dark_theme():
    assert is_dark_theme("dracula")
    assert is_dark_theme("nord")
    assert not is_dark_theme("github_light")
    assert not is_dark_theme("catppuccin_latte")
    assert all(isinstance(is_dark_theme(t), bool) for t in THEME_DISPLAY_NAMES)


def test_project_manager_cycle_complet(tmp_path):
    pm = ProjectManager()
    ouverts = []
    pm.project_opened.connect(ouverts.append)

    root = pm.create("Jeu", str(tmp_path), 320, 240, "Platformer")
    assert pm.is_open and pm.orvyx_file == root / "Jeu.orvyx"

    # Renommer le projet ne doit pas créer un second fichier .orvyx
    pm.data["name"] = "Renommé"
    pm.save()
    assert sorted(p.name for p in root.glob("*.orvyx")) == ["Jeu.orvyx"]
    assert json.loads((root / "Jeu.orvyx").read_text())["name"] == "Renommé"

    pm.close()
    assert not pm.is_open
    assert pm.open(str(root))
    assert pm.data["name"] == "Renommé"
    assert ouverts == [str(root), str(root)]


def test_project_manager_ouverture_echouee(tmp_path):
    pm = ProjectManager()
    assert not pm.open(str(tmp_path))
    (tmp_path / "casse.orvyx").write_text("{pas du json")
    assert not pm.open(str(tmp_path))
