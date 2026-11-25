import pytest

from orvyx.editor.ui.tabs.scene_editor.scene_document import SceneDocument


@pytest.mark.parametrize("template", ["Empty", "Platformer", "Top-down", "RPG"])
def test_aller_retour(tmp_path, template):
    doc = SceneDocument.from_template(template, name="niveau", width=640, height=360)
    chemin = tmp_path / "niveau.scene"
    doc.save(chemin)

    relu = SceneDocument.load(chemin)
    assert relu.to_dict() == doc.to_dict()


def test_undo_redo_ajout_entite():
    doc = SceneDocument.blank()
    doc.push_undo()
    doc.entities.append(SceneDocument.from_template("RPG").entities[0])

    assert doc.undo()
    assert doc.entities == []
    assert doc.redo()
    assert len(doc.entities) == 1
