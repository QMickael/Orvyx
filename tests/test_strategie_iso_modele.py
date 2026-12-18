"""Le modèle Stratégie en vue isométrique (orvyx.core.rts_iso_template)."""

from orvyx.core import project as core_project
from orvyx.core import rts_iso_template as iso_rts
from orvyx.core import rts_template as rts
from orvyx.core.iso_template import ISOMETRIC_TEMPLATES
from orvyx.core.prefab import load as load_prefab
from orvyx.core.scene import SceneDocument
from orvyx.core.tilemap import TilemapDocument


def test_le_lanceur_propose_la_strategie_isometrique():
    assert "Strategy" in ISOMETRIC_TEMPLATES


def test_creer_un_projet_strategie_isometrique(tmp_path):
    root, data = core_project.create_project("Iso", tmp_path, template="Strategy",
                                             view="isometric", height=720)
    assert data["engine"]["view"] == "isometric" and data["engine"]["render_mode"] == "linear"
    carte = TilemapDocument.load_file(root / "maps" / "main.tmj")
    assert carte.orientation == "isometric" and (carte.tile_width, carte.tile_height) == (64, 32)
    assert (carte.width, carte.height) == (40, 26)
    eau = [carte.layers[0].get(c, r) for r, ligne in enumerate(rts.STARTER_MAP)
           for c, ch in enumerate(ligne) if ch == "~"]
    assert eau and all(gid != 1 for gid in eau)                 # pas d'herbe sous l'eau
    # Les modèles d'entités : tout deux fois plus grand, les pieds de l'image.
    forum = load_prefab(root / rts.prefab_path(1, "forum"))
    assert forum.get_component("BoxCollider").props["width"] == rts.BUILDING_SIZES["forum"] * 2
    assert forum.get_component("Sprite").props["foot"] > 0
    ferme = load_prefab(root / rts.prefab_path(2, "ferme"))
    assert ferme.get_component("Sprite").props["ground"] is True
    villageois = load_prefab(root / rts.prefab_path(1, "villageois"))
    assert villageois.get_component("Unit").props["speed"] == 90.0
    for camp in (1, 2):
        for nom in (*rts.UNITS, *rts.BUILDINGS):
            assert (root / rts.image_path(camp, nom)).is_file()
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    forums = [e for e in scene.all_entities() if e.name.startswith("Town center")]
    assert [(f.x, f.y) for f in forums][0] == (8 * 16 * 2, 5 * 16 * 2)   # case « 1 » × 2
    arbres = {e.get_component("Sprite").props["asset"] for e in scene.all_entities()
              if e.name.startswith("Tree")}
    assert arbres == {rts.TREE_IMAGE, iso_rts.OAK_IMAGE}


def test_la_partie_isometrique_se_joue(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(tmp_path / "xdg"))
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root, _ = core_project.create_project("Iso", tmp_path, template="Strategy", view="isometric")
    engine = Engine(Project.load(str(root)))
    engine.start()
    assert engine.camera.projection is not None and engine.world.distance_scale == 2.0
    for _ in range(60):
        engine.update(1 / 30)
    villageois = [e for e in engine.scene.all_entities() if e.name.startswith("Villager 1")]
    assert len(villageois) == 3 and all(engine.units.drawn_box(v) for v in villageois)


def test_les_batiments_laissent_leur_ruine(tmp_path):
    root, _ = core_project.create_project("Iso", tmp_path, template="Strategy", view="isometric")
    caserne = load_prefab(root / rts.prefab_path(2, "caserne"))
    sante = caserne.get_component("Health").props
    assert sante["remains"] == iso_rts.ruin_path(2, "caserne") and sante["corpse_time"] == 30.0
    assert (root / iso_rts.ruin_path(2, "caserne")).is_file()
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    forum = next(e for e in scene.all_entities() if e.name == "Town center 2")
    assert forum.get_component("Health").props["remains"] == iso_rts.ruin_path(2, "forum")
