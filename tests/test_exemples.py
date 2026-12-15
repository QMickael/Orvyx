"""Sprint 12, ticket 12.4 : les exemples livrés et testés.

Pour chaque démo : `orvyx check` propre, quelques secondes de jeu simulé sans
fenêtre, et une capture comparée à une image de référence
(``tests/references/exemples/<démo>.png``, à demi-taille), avec une
tolérance. Pour refaire les références après un changement voulu :

.. code-block:: bash

    ORVYX_REFERENCES=update .venv/bin/python -m pytest tests/test_exemples.py
"""

import json
import os
import shutil
from pathlib import Path

import pytest
from PIL import Image, ImageChops, ImageStat

from orvyx.core import examples
from orvyx.core.checks import check_project
from orvyx.runtime import capture

REFERENCES = Path(__file__).parent / "references" / "exemples"
NAMES = ("platformer", "brawler", "shmup", "tower_defense", "racing", "strategy", "dungeon",
         "village")
#: Écart moyen toléré entre la capture et la référence (0 à 255, par canal).
TOLERANCE = 6.0


def test_les_huit_exemples_sont_livres():
    trouves = examples.list_examples()
    assert [e.name for e in trouves] == list(NAMES)
    assert [e.title for e in trouves] == ["Hop Hop", "Baston !", "Escadrille", "Les Remparts",
                                            "Grand Prix", "Deux Rives", "Le Donjon",
                                            "Le Village"]
    assert all(e.description and e.manifest.is_file() for e in trouves)
    assert examples.find_example("inconnu") is None


def test_copier_un_exemple(tmp_path):
    cible = examples.copy_example("dungeon", tmp_path / "mes jeux")
    assert cible == tmp_path / "mes jeux" / "dungeon"
    assert (cible / "dungeon.orvyx").is_file() and (cible / "maps" / "donjon.tmj").is_file()
    assert not list(cible.rglob("__pycache__"))
    deuxieme = examples.copy_example("dungeon", tmp_path / "mes jeux")
    assert deuxieme.name == "dungeon 2" and check_project(deuxieme) == []
    with pytest.raises(KeyError):
        examples.copy_example("inconnu", tmp_path)


def test_la_commande_example(tmp_path, capsys):
    from orvyx.cli.commands.example import example_cmd
    example_cmd()
    sortie = capsys.readouterr().out
    assert all(n in sortie for n in NAMES) and "Le Village" in sortie
    example_cmd("village", str(tmp_path))
    assert (tmp_path / "village" / "village.orvyx").is_file()
    with pytest.raises(SystemExit):
        example_cmd("inconnu", str(tmp_path))


@pytest.mark.parametrize("nom", NAMES)
def test_un_exemple_se_lance_et_se_ressemble(nom, tmp_path):
    """Vérification propre, 1,5 s de jeu sans fenêtre, capture proche de la référence."""
    projet = examples.copy_example(nom, tmp_path)
    assert check_project(projet) == []
    manifeste = projet / f"{nom}.orvyx"
    data = json.loads(manifeste.read_text(encoding="utf-8"))
    data["engine"]["title_screen"] = False                  # droit dans le jeu
    manifeste.write_text(json.dumps(data), encoding="utf-8")
    try:
        image = capture.capture(projet, tmp_path / f"{nom}.png", 1.5, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    prise = Image.open(image).convert("RGB")
    prise = prise.resize((prise.width // 2, prise.height // 2))
    reference = REFERENCES / f"{nom}.png"
    if os.environ.get("ORVYX_REFERENCES") == "update" or not reference.is_file():
        reference.parent.mkdir(parents=True, exist_ok=True)
        prise.save(reference, optimize=True)
        if os.environ.get("ORVYX_REFERENCES") != "update":
            pytest.fail(f"référence absente, écrite : {reference}")
    attendue = Image.open(reference).convert("RGB")
    assert attendue.size == prise.size
    ecart = sum(ImageStat.Stat(ImageChops.difference(prise, attendue)).mean) / 3
    if ecart > TOLERANCE:
        shutil.copy(image, Path(os.environ.get("TMPDIR", "/tmp")) / f"orvyx-{nom}-ecart.png")
    assert ecart <= TOLERANCE, f"{nom} : écart moyen {ecart:.1f} (tolérance {TOLERANCE})"


# ── Le lanceur ──────────────────────────────────────────────────────────────

@pytest.fixture
def app(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close()


def test_le_lanceur_ouvre_un_exemple(app, tmp_path):
    from orvyx.editor.ui.launcher import ProjectLauncher
    from orvyx.editor.ui.launcher.project_launcher import PAGE_EXAMPLES

    launcher = ProjectLauncher(app)
    launcher.examples_btn.click()
    assert launcher.pages.currentIndex() == PAGE_EXAMPLES
    liste = launcher.examples_list
    assert liste.count() == 8 and launcher.selected_example() == "platformer"
    liste.setCurrentRow(7)
    launcher.copy_selected_example(str(tmp_path / "jeux"))
    assert launcher.result() == launcher.DialogCode.Accepted
    pm = app.project_manager
    assert pm.is_open and Path(pm.root) == tmp_path / "jeux" / "village"
