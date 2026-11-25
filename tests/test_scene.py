import pytest

from orvyx.core.scene import SceneDocument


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


def test_ancien_format_main_json_est_converti(tmp_path):
    """Les projets créés avant l'unification avaient des entités à plat."""
    import json
    ancien = {
        "name": "main", "template": "RPG",
        "layers": [{"name": "floor", "type": "tile", "visible": True}],
        "entities": [
            {"name": "Player", "type": "player", "x": 640, "y": 360, "layer": "entities"},
            {"name": "NPC_01", "type": "npc", "x": 740, "y": 360, "layer": "npcs"},
        ],
    }
    chemin = tmp_path / "main.json"
    chemin.write_text(json.dumps(ancien), encoding="utf-8")

    doc = SceneDocument.load(chemin)
    joueur, pnj = doc.entities
    assert (joueur.name, joueur.x, joueur.y) == ("Player", 640.0, 360.0)
    assert joueur.has_component("Transform")
    assert pnj.tags == ["type:npc", "layer:npcs"]
