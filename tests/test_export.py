"""Ticket 11.7 : test de démarrage d'un jeu et ``orvyx build`` de bout en bout.

Le test de build construit une copie de la démo avec PyInstaller, vérifie le
paquet produit (exécutable, ``.desktop``, données embarquées) puis lance
l'exécutable sans fenêtre jusqu'à sa première image (``ORVYX_SELF_TEST=1``).
Il est ignoré si PyInstaller ou la démo manquent.
"""

import importlib.util
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from orvyx.core import project as core_project
from orvyx.runtime import engine as engine_module
from orvyx.runtime.engine import SELF_TEST_ENV, SELF_TEST_OK, Engine, self_test_requested
from orvyx.runtime.project import Project

DEMO = Path.home() / "Bureau" / "demo_rpg"
#: Temps laissé à PyInstaller (collecte d'orvyx, pyglet et pymunk, puis compression).
BUILD_TIMEOUT = 900
#: Temps laissé à l'exécutable pour se décompresser et faire sa première image.
RUN_TIMEOUT = 120


# ── Test de démarrage ────────────────────────────────────────────────────────

def _projet(tmp_path: Path) -> Path:
    """Projet neuf (modèle vide) ; renvoie son dossier."""
    manifeste, _data = core_project.create_project("Essai", tmp_path)
    return manifeste if manifeste.is_dir() else manifeste.parent


@pytest.mark.parametrize("valeur, attendu", [("", False), ("0", False), ("1", True), (" oui ", True)])
def test_variable_du_test_de_demarrage(monkeypatch, valeur, attendu):
    monkeypatch.setenv(SELF_TEST_ENV, valeur)
    assert self_test_requested() is attendu


def test_le_test_de_demarrage_quitte_apres_la_premiere_image(tmp_path, monkeypatch, capsys):
    root = _projet(tmp_path)
    monkeypatch.setenv(SELF_TEST_ENV, "1")
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.running and engine.self_test
    engine.update(1 / 60)
    assert not engine.running
    assert SELF_TEST_OK in capsys.readouterr().out


def test_le_test_de_demarrage_est_lu_meme_dans_un_jeu_exporte(tmp_path, monkeypatch):
    root = _projet(tmp_path)
    monkeypatch.setenv(SELF_TEST_ENV, "1")
    monkeypatch.setenv(engine_module.START_SCENE_ENV, "scenes/autre.scene")
    project = Project.load(str(root))
    monkeypatch.setattr(engine_module, "is_frozen", lambda: True)
    engine = Engine(project)
    assert engine.self_test                    # seule variable gardée par un exécutable
    assert engine.start_scene is None


def test_sans_la_variable_le_jeu_continue(tmp_path, monkeypatch):
    root = _projet(tmp_path)
    monkeypatch.delenv(SELF_TEST_ENV, raising=False)
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    assert engine.running
    engine.stop()


# ── orvyx build de bout en bout ──────────────────────────────────────────────

def _contenu_du_paquet(executable: Path) -> set[str]:
    """Noms des fichiers embarqués dans un exécutable PyInstaller ``--onefile``."""
    from PyInstaller.archive.readers import CArchiveReader
    return {name.replace("\\", "/") for name in CArchiveReader(str(executable)).toc}


@pytest.fixture(scope="module")
def demo_construite(tmp_path_factory):
    """Copie de la démo construite par ``orvyx build`` (une fois pour le module)."""
    if importlib.util.find_spec("PyInstaller") is None:
        pytest.skip("PyInstaller absent (pip install orvyx[build])")
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path_factory.mktemp("build") / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns(
        "__pycache__", "saves", "dist", "build", "s10", "s11"))
    result = subprocess.run(
        [sys.executable, "-m", "orvyx.cli.main", "build", str(root)],
        capture_output=True, text=True, timeout=BUILD_TIMEOUT)
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]
    return root


@pytest.mark.build
def test_le_build_produit_un_executable(demo_construite):
    executable = demo_construite / "dist" / "demo_rpg"
    if sys.platform.startswith("win"):
        executable = executable.with_suffix(".exe")
    assert executable.is_file()
    assert os.access(executable, os.X_OK)
    if sys.platform.startswith("linux"):
        desktop = (demo_construite / "dist" / "demo_rpg.desktop").read_text(encoding="utf-8")
        assert f"Exec={executable}" in desktop
        assert "Categories=Game;" in desktop


@pytest.mark.build
def test_le_paquet_embarque_toutes_les_donnees_du_jeu(demo_construite):
    contenu = _contenu_du_paquet(demo_construite / "dist" / "demo_rpg")
    assert "demo_rpg.orvyx" in contenu
    attendus = set()
    for dossier in core_project.GAME_DATA_FOLDERS:
        source = demo_construite / dossier
        if source.is_dir():
            attendus |= {p.relative_to(demo_construite).as_posix()
                         for p in source.rglob("*") if p.is_file() and "__pycache__" not in p.parts}
    assert attendus, "la démo devrait avoir des données"
    assert attendus - contenu == set()


@pytest.mark.build
def test_l_executable_demarre_sans_fenetre_jusqu_a_la_premiere_image(demo_construite, tmp_path):
    env = dict(os.environ, **{SELF_TEST_ENV: "1", "XDG_DATA_HOME": str(tmp_path / "donnees")})
    result = subprocess.run(
        [str(demo_construite / "dist" / "demo_rpg")], cwd=tmp_path,      # hors du projet
        env=env, capture_output=True, text=True, timeout=RUN_TIMEOUT)
    assert result.returncode == 0, result.stdout[-3000:] + result.stderr[-3000:]
    assert SELF_TEST_OK in result.stdout
