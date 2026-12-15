"""Course vue de dessus : conduite des véhicules et surfaces du sol."""

import math

import pytest

from orvyx.core import parallax, surfaces
from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.surfaces import ICE, MUD, ROAD, Surface
from orvyx.core.tilemap import TilemapDocument, TilesetRef
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project
from orvyx.runtime.vehicle import REVERSE, Vehicle

DT = 1 / 60


def _rouler(vehicule, secondes, gaz=1.0, volant=0.0, sol=None):
    for _ in range(round(secondes * 60)):
        vehicule.step(gaz, volant, DT, sol)


# ── Le véhicule, seul ───────────────────────────────────────────────────────

def test_il_accelere_jusqu_a_sa_vitesse_maximale():
    v = Vehicle(max_speed=100.0, acceleration=200.0)
    _rouler(v, 0.25)
    assert v.speed == pytest.approx(50.0, abs=1.0)
    _rouler(v, 2.0)
    assert v.speed == pytest.approx(100.0) and v.vx == pytest.approx(100.0)
    assert v.vy == pytest.approx(0.0, abs=1e-9)


def test_il_freine_recule_et_ralentit_seul():
    v = Vehicle(max_speed=100.0, acceleration=200.0)
    _rouler(v, 1.0)
    _rouler(v, 0.1, gaz=-1.0)                         # freinage : bien plus fort
    assert v.speed < 100.0 - 40.0
    _rouler(v, 2.0, gaz=-1.0)
    assert v.speed == pytest.approx(-100.0 * REVERSE)
    _rouler(v, 3.0, gaz=0.0)                           # roue libre : il s'arrête
    assert v.speed == 0.0


def test_il_tourne_en_roulant_et_pas_a_l_arret():
    v = Vehicle(max_speed=100.0, turn_speed=90.0)
    _rouler(v, 1.0, gaz=0.0, volant=1.0)
    assert v.heading == 0.0                            # à l'arrêt, le volant ne fait rien
    _rouler(v, 1.0)
    cap = v.heading
    _rouler(v, 0.5, volant=1.0)                        # à droite : le cap monte (sens horaire)
    assert v.heading - cap == pytest.approx(45.0, abs=1.0)
    assert v.vy > 0.0                                   # il descend à l'écran


def test_en_marche_arriere_le_volant_s_inverse():
    v = Vehicle(max_speed=100.0, acceleration=400.0, turn_speed=90.0)
    _rouler(v, 1.0, gaz=-1.0)
    _rouler(v, 0.5, gaz=-1.0, volant=1.0)
    assert 270.0 < v.heading < 360.0


def test_la_faible_adherence_fait_deraper():
    sur_rails, savonnette = Vehicle(grip=1.0), Vehicle(grip=0.1)
    for v in (sur_rails, savonnette):
        _rouler(v, 2.0)
        _rouler(v, 0.4, volant=1.0)
    assert abs(sur_rails.drift) < 5.0
    assert abs(savonnette.drift) > 4 * abs(sur_rails.drift) + 10.0


def test_les_surfaces_ralentissent_et_glissent():
    route, boue = Vehicle(max_speed=100.0), Vehicle(max_speed=100.0)
    _rouler(route, 2.0, sol=ROAD)
    _rouler(boue, 2.0, sol=MUD)
    assert boue.speed == pytest.approx(100.0 * MUD.speed)
    _rouler(route, 0.2, sol=MUD)                       # il entre dans la boue : il ralentit…
    assert 100.0 * MUD.speed < route.speed < 100.0     # …sans s'arrêter net
    glace = Vehicle(max_speed=100.0, grip=0.9)
    sec = Vehicle(max_speed=100.0, grip=0.9)
    for v, sol in ((glace, ICE), (sec, ROAD)):
        _rouler(v, 2.0, sol=sol)
        _rouler(v, 0.4, volant=1.0, sol=sol)
    assert abs(glace.drift) > 3 * abs(sec.drift)


# ── Les surfaces des tuiles ─────────────────────────────────────────────────

def _carte():
    """Carte 20 × 10 de cases de 16 : route, une bande de boue (colonnes 8 et
    9), de la glace à partir de la colonne 14."""
    doc = TilemapDocument(20, 10, 16, 16)
    doc.add_tileset(TilesetRef(1, "sols", "../assets/tilemaps/sols.png", 16, 16,
                               image_width=48, image_height=16))
    jeu = doc.tilesets[0]
    surfaces.set_surface(jeu, 1, MUD)
    surfaces.set_surface(jeu, 2, ICE)
    for j in range(10):
        for i in range(20):
            doc.layers[0].set(i, j, 1 + (1 if i in (8, 9) else 2 if i >= 14 else 0))
    return doc


def test_proprietes_de_surface_au_format_de_tiled():
    doc = _carte()
    jeu = doc.tilesets[0]
    assert surfaces.surface(jeu, 0) is None
    assert surfaces.surface(jeu, 1) == MUD
    brut = jeu.to_tiled()["tiles"]
    assert {"name": "vitesse", "type": "float", "value": MUD.speed} in brut[0]["properties"]
    assert {"name": "glisse", "type": "float", "value": ICE.slip} in brut[1]["properties"]
    jeu.extra["tiles"].append({"id": 0, "properties": [{"name": "speed", "value": "0,5"}]})
    assert surfaces.surface(jeu, 0) == Surface(speed=0.5)
    surfaces.set_surface(jeu, 1, None)
    assert surfaces.surface(jeu, 1) is None
    cases = surfaces.surface_cells(_carte())
    assert cases[(8, 3)] == MUD and cases[(15, 0)] == ICE and (0, 0) not in cases


def _projet(tmp_path, corps=False, **controleur):
    root, _ = core_project.create_project("course", tmp_path, template="Empty",
                                          width=320, height=160, languages=["fr"],
                                          default_lang="fr")
    parallax.write_png(root / "assets" / "tilemaps" / "sols.png", 48, 16,
                       lambda x, y: ((90, 90, 90, 255), (110, 80, 40, 255),
                                     (200, 230, 255, 255))[x // 16])
    _carte().save(root / "maps" / "piste.tmj")
    scene = SceneDocument.blank(name="main", width=320, height=160)
    carte = EntityData.create("Map", 0, 0)
    carte.add_component("TilemapRenderer").props["asset"] = "maps/piste.tmj"
    voiture = EntityData.create("Voiture", 24, 80)
    voiture.add_component("PlayerController").props.update(
        steering="vehicle", speed=100.0, acceleration=200.0, **controleur)
    if corps:
        voiture.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
        voiture.add_component("CircleCollider").props.update(radius=5.0)
        mur = EntityData.create("Mur", 100, 80)
        mur.add_component("RigidBody").props.update(is_static=True)
        mur.add_component("BoxCollider").props.update(width=8.0, height=160.0)
        scene.entities.append(mur)
    scene.entities += [carte, voiture]
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(DT)


def test_le_monde_donne_la_surface_sous_un_point(tmp_path):
    engine = _engine(_projet(tmp_path))
    world = engine.world
    assert world.surface_at(24, 80) == ROAD
    assert world.surface_at(8 * 16 + 1, 80) == MUD
    assert world.surface_at(15 * 16, 10) == ICE
    assert world.surface_at(-50, -50) == ROAD           # hors de la carte
    engine.stop()


def test_le_joueur_conduit_sa_voiture(tmp_path):
    from pyglet.window import key
    engine = _engine(_projet(tmp_path, turn_speed=90.0))
    voiture = engine.entities.player
    assert voiture.vehicle is not None and voiture.vehicle.max_speed == 100.0
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 0.4)
    depart = voiture.entity.x
    assert depart > 24 + 10 and voiture.entity.y == pytest.approx(80)
    # La boue (colonnes 8 et 9) la ralentit.
    while voiture.entity.x < 8 * 16 + 4:
        _tick(engine, DT)
    _tick(engine, 0.3)
    assert voiture.vehicle.speed < 100.0 * 0.8
    # Elle tourne, et son image avec elle.
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 0.5)
    rotation = voiture.entity.get_component("Transform").props["rotation"]
    assert 10.0 < rotation < 90.0 and math.isclose(rotation, voiture.vehicle.heading, abs_tol=0.01)
    engine.input.on_key_release(key.RIGHT, 0)
    engine.input.on_key_release(key.UP, 0)
    _tick(engine, 3.0)
    assert not voiture.moving
    engine.stop()


def test_un_mur_arrete_la_voiture(tmp_path):
    from pyglet.window import key
    engine = _engine(_projet(tmp_path, corps=True))
    voiture = engine.entities.player
    engine.input.on_key_press(key.UP, 0)
    _tick(engine, 1.5)
    assert voiture.entity.x < 100 - 4                  # contre le mur, pas au travers
    assert abs(voiture.vehicle.speed) < 100.0 * 0.5    # le choc lui a pris sa vitesse
    engine.input.on_key_release(key.UP, 0)
    engine.input.on_key_press(key.DOWN, 0)             # marche arrière : il se dégage
    _tick(engine, 1.0)
    assert voiture.entity.x < 80
    engine.stop()


# ── TileMapEd : la surface d'une tuile ──────────────────────────────────────

def test_surface_d_une_tuile_dans_tilemaped(tmp_path, monkeypatch):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    from orvyx.editor.ui.tabs.tilemap_editor.tileset_panel import SURFACE_PRESETS
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    app = OrvyxApp([])
    root = _projet(tmp_path)
    tab = TilemapEditorTab(app)
    try:
        doc = TilemapDocument.load_file(root / "maps" / "piste.tmj")
        doc.file_path = str(root / "maps" / "piste.tmj")
        tab._load_doc(doc)
        panneau = tab._tileset_panel
        # Libellés posés dès la création, sans attendre un changement de langue.
        assert panneau.solid_check.text() and panneau.surface_label.text()
        assert panneau.surface_combo.itemText(0)
        cles = [k for k, _ in SURFACE_PRESETS]
        panneau.select_gid(1)                                   # la route : rien
        assert panneau.surface_combo.currentData() == "road"
        panneau.select_gid(2)
        assert panneau.surface_combo.currentData() == "mud"
        panneau.select_gid(1)
        panneau.surface_combo.setCurrentIndex(cles.index("grass"))
        jeu = doc.tilesets[0]
        assert surfaces.surface(jeu, 0) == surfaces.GRASS and doc.modified
        tab._on_undo()
        assert surfaces.surface(jeu, 0) is None
        assert panneau.surface_combo.currentData() == "road"
        jeu.extra["tiles"].append({"id": 0, "properties": [{"name": "vitesse", "value": 0.7}]})
        panneau.refresh_solid()                                  # réglée dans Tiled
        assert panneau.surface_combo.currentData() == "custom"
        assert not panneau.grab().isNull()
    finally:
        tab.shutdown()
        tab.deleteLater()
        app.set_language("en")
