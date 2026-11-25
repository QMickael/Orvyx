import json

import pytest

from orvyx.core import project as core_project
from orvyx.runtime.project import Project
from orvyx.runtime.scene import Scene


@pytest.mark.parametrize("template", core_project.TEMPLATES)
def test_create_project_arborescence(tmp_path, template):
    root, data = core_project.create_project("Jeu", tmp_path, template=template,
                                             width=800, height=600)

    assert root == tmp_path / "Jeu"
    assert (root / "Jeu.orvyx").is_file()
    assert (root / "main.py").is_file()
    assert (root / core_project.MAIN_SCENE).is_file()
    for folder in core_project.PROJECT_FOLDERS:
        assert (root / folder).is_dir()

    on_disk = json.loads((root / "Jeu.orvyx").read_text(encoding="utf-8"))
    assert on_disk == data
    assert data["template"] == template
    assert data["engine"]["width"] == 800


def test_create_project_template_inconnu(tmp_path):
    with pytest.raises(ValueError):
        core_project.create_project("Jeu", tmp_path, template="Shooter")


def test_make_scene_entites_centrees():
    scene = core_project.make_scene("RPG", 1000, 500)
    noms = [e["name"] for e in scene["entities"]]
    assert noms == ["Player", "NPC_01"]
    assert (scene["entities"][0]["x"], scene["entities"][0]["y"]) == (500, 250)
    assert core_project.make_scene("Empty", 10, 10)["entities"] == []


def test_find_project_file(tmp_path):
    assert core_project.find_project_file(tmp_path) is None
    root, _ = core_project.create_project("Jeu", tmp_path)
    fichier = root / "Jeu.orvyx"
    assert core_project.find_project_file(root) == fichier
    assert core_project.find_project_file(fichier) == fichier
    assert core_project.find_project_file(root / "absent.orvyx") is None


def test_runtime_charge_un_projet_cree(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Platformer",
                                          width=640, height=480, fps=30)
    projet = Project.load(str(root))

    assert projet.root == root
    assert (projet.width, projet.height, projet.fps) == (640, 480, 30)
    assert projet.title == "Jeu"

    scene = Scene.load(projet.scene_path())
    assert scene.name == "main"
    assert [layer["name"] for layer in scene.visible_layers()] == ["background", "world", "entities"]


def test_runtime_projet_introuvable(tmp_path):
    with pytest.raises(FileNotFoundError):
        Project.load(str(tmp_path))
