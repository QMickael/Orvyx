"""Moteur, ticket 7.3 : physique et collisions."""

import pymunk
import pytest
from pyglet.window import key

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import ObjectLayer, TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.physics import (
    EDGE_NAME, KIND_WALL, KIND_ZONE, _outline, _static_shapes, is_collision_layer,
)
from orvyx.runtime.project import Project

EVENEMENTS = ("trigger.enter", "trigger.exit", "collision.begin", "collision.end")


# --- projet de test -------------------------------------------------------------

def _carte(root):
    """Carte 320 × 240 : un mur vertical en x 80..112, une porte et une
    zone en L, plus un point ignoré."""
    doc = TilemapDocument(20, 15)
    murs = doc.add_object_layer("Collisions")
    murs.add_object(TilemapObject(0, "Mur", "rect", 80, 0, 32, 240))
    evenements = doc.add_object_layer("Événements")
    evenements.add_object(TilemapObject(0, "Porte", "rect", 30, 60, 20, 16,
                                        properties={"cible": "scenes/maison.scene"}))
    evenements.add_object(TilemapObject(0, "Départ", "point", 40, 100))
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / "test.tmj")


def _entite(nom, x, y, *, tags=(), composants=None):
    e = EntityData.create(nom, x, y)
    e.tags = list(tags)
    for type_id, props in (composants or {}).items():
        composant = e.get_component(type_id) or e.add_component(type_id)
        composant.props.update(props)
    return e


def _scene(root, *, corps=True, gravite=1.0):
    scene = SceneDocument.blank("test", 320, 240)
    carte = _entite("Carte", 0, 0, composants={"TilemapRenderer": {"asset": "maps/test.tmj"}})
    scene.add_entity(carte)
    composants = {
        "BoxCollider": {"width": 10.0, "height": 6.0, "offset_x": 0.0, "offset_y": 5.0},
        "PlayerController": {"speed": 60.0},
    }
    if corps:
        composants["RigidBody"] = {"friction": 0.0, "gravity_scale": gravite}
    heros = _entite("Héros", 40, 100, tags=["joueur"], composants=composants)
    heros.children.append(_entite("Caméra", 40, 100, composants={"Camera": {"is_main": True}}))
    scene.add_entity(heros)
    scene.add_entity(_entite("Ancien", 40, 160, tags=["pnj"], composants={
        "BoxCollider": {"width": 12.0, "height": 8.0, "offset_y": 4.0}}))
    scene.add_entity(_entite("Piège", 200, 100, composants={
        "BoxCollider": {"width": 16.0, "height": 16.0, "is_sensor": True}}))
    scene.save(root / core_project.MAIN_SCENE)
    return scene


@pytest.fixture
def root(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240, fps=60)
    _carte(root)
    _scene(root)
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    journal = []
    for nom in EVENEMENTS:
        engine.events.subscribe(nom, lambda a, b, nom=nom: journal.append((nom, a.name, b.name)))
    return engine, journal


def _marche(engine, symbole, secondes):
    engine.input.on_key_press(symbole, 0)
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)
    engine.input.on_key_release(symbole, 0)
    engine.update(1 / 60)
    engine.update(1 / 60)


# --- corps ----------------------------------------------------------------------------

def test_corps_des_entites(root):
    engine, _ = _engine(root)
    physique = engine.physics
    heros = physique.body_of(engine.entities.player.entity)
    assert heros.dynamic and heros.body.moment == float("inf")
    assert len(heros.shapes) == 1 and heros.shapes[0].bb.top == pytest.approx(108.0)
    assert physique.body_of(heros.entity.uid) is heros
    pnj = next(b for b in physique.bodies.values() if b.entity.name == "Ancien")
    assert pnj.body.body_type == pymunk.Body.KINEMATIC
    piege = next(b for b in physique.bodies.values() if b.entity.name == "Piège")
    assert piege.collidable.sensor and piege.shapes[0].sensor
    assert len(physique.bodies) == 3            # ni la carte ni la caméra


def test_murs_et_zones_de_la_carte(root):
    engine, _ = _engine(root)
    genres = {(c.kind, c.name) for c in engine.physics.map_collidables}
    assert genres == {(KIND_WALL, "Mur"), (KIND_ZONE, "Porte"), (KIND_WALL, EDGE_NAME)}
    porte = next(c for c in engine.physics.map_collidables if c.name == "Porte")
    assert porte.sensor and porte.layer == "Événements"
    assert porte.properties == {"cible": "scenes/maison.scene"}
    assert [c.name for c in engine.physics.collidables_at(90, 50)] == ["Mur"]
    assert [c.name for c in engine.physics.collidables_at(40, 70)] == ["Porte"]


def test_le_mur_arrete_le_heros_et_la_camera_suit(root):
    engine, journal = _engine(root)
    heros = engine.entities.player.entity
    _marche(engine, key.RIGHT, 2.0)
    assert heros.x == pytest.approx(75.0, abs=0.2)     # bord droit du collider contre x = 80
    assert heros.y == pytest.approx(100.0)
    assert heros.children[0].x == pytest.approx(heros.x)
    assert ("collision.begin", "Mur", "Héros") in journal or ("collision.begin", "Héros", "Mur") in journal


def test_le_bord_du_monde_arrete_le_heros(root):
    engine, _ = _engine(root)
    heros = engine.entities.player.entity
    _marche(engine, key.LEFT, 2.0)
    assert heros.x == pytest.approx(5.0, abs=0.2)


def test_un_pnj_arrete_le_heros_sans_bouger(root):
    engine, journal = _engine(root)
    heros = engine.entities.player.entity
    _marche(engine, key.DOWN, 2.0)
    assert heros.y == pytest.approx(152.0, abs=0.2)    # pieds (y + 8) contre le haut du PNJ (160)
    ancien = next(a for a in engine.entities.actors if a.entity.name == "Ancien")
    assert (ancien.entity.x, ancien.entity.y) == (40, 160)
    assert any(e[0] == "collision.begin" and "Ancien" in e for e in journal)


def test_une_zone_declenche_un_evenement(root):
    engine, journal = _engine(root)
    heros = engine.entities.player.entity
    _marche(engine, key.UP, 0.5)                       # pieds de 108 à ~78 : dans la porte
    assert journal.count(("trigger.enter", "Porte", "Héros")) == 1
    assert engine.collision.is_in_zone(heros, "Porte")
    porte = engine.collision.zones_of(heros)[0]
    assert porte.properties["cible"] == "scenes/maison.scene"
    assert [o.name for o in engine.collision.inside(porte)] == ["Héros"]
    _marche(engine, key.UP, 1.0)                       # ressort par le haut
    assert ("trigger.exit", "Porte", "Héros") in journal
    assert not engine.collision.zones_of(heros)


def test_un_collider_capteur_est_une_zone(root):
    engine, journal = _engine(root)
    _marche(engine, key.RIGHT, 0.3)
    heros = engine.entities.player.entity
    heros.x, heros.y = 200, 100                         # téléporté par un script
    engine.update(1 / 60)
    engine.update(1 / 60)
    assert ("trigger.enter", "Piège", "Héros") in journal
    assert engine.physics.body_of(heros).body.position == (200, 100)


def test_une_entite_cinematique_suit_les_scripts(root):
    engine, _ = _engine(root)
    pnj = next(b for b in engine.physics.bodies.values() if b.entity.name == "Ancien")
    pnj.entity.x = 60
    engine.update(1 / 60)
    assert pnj.body.position == (60, 160)
    assert [c.name for c in engine.physics.collidables_at(60, 164)] == ["Ancien"]


def test_sans_rigidbody_le_joueur_traverse(root):
    _scene(root, corps=False)
    engine, _ = _engine(root)
    heros = engine.entities.player.entity
    assert not engine.physics.body_of(heros).dynamic
    _marche(engine, key.RIGHT, 2.0)
    assert heros.x > 120                                # déplacé directement, sans collision


def test_recharger_la_scene_oublie_les_contacts(root):
    engine, journal = _engine(root)
    _marche(engine, key.UP, 0.5)
    assert engine.collision.zones_of(engine.entities.player.entity)
    journal.clear()
    engine.load_scene(0)
    engine.update(1 / 60)
    assert ("trigger.exit", "Porte", "Héros") not in journal
    assert not engine.collision.zones_of(engine.entities.player.entity)
    assert len(engine.physics.bodies) == 3
    engine.stop()
    assert not engine.physics.space.shapes


def test_gravite_et_vitesse_rendue_a_la_physique(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240, fps=60, gravity=True)
    _carte(root)
    _scene(root, gravite=0.5)
    engine, _ = _engine(root)
    heros = engine.entities.player.entity
    corps = engine.physics.body_of(heros)
    engine.physics.set_velocity(heros, None)           # plus de pilotage
    engine.entities.actors.remove(engine.entities.player)
    for _ in range(10):
        engine.update(1 / 60)
    assert corps.body.velocity.y == pytest.approx(450 * 10 / 60, rel=0.01)
    assert heros.y > 100


# --- géométrie des cartes ---------------------------------------------------------------

def test_calque_de_collisions():
    assert is_collision_layer(ObjectLayer("Collisions"))
    assert is_collision_layer(ObjectLayer(" murs "))
    autre = ObjectLayer("Obstacles")
    assert not is_collision_layer(autre)
    autre.properties = {"collision": True}
    assert is_collision_layer(autre)
    autre.properties = [{"name": "collision", "type": "bool", "value": True}]
    assert is_collision_layer(autre)


def test_contours():
    assert _outline(TilemapObject(1, "p", "point", 5, 5)) is None
    assert _outline(TilemapObject(1, "vide", "rect", 5, 5, 0, 10)) is None
    rect = _outline(TilemapObject(1, "r", "rect", 10, 20, 30, 40))
    assert rect == [(10, 20), (40, 20), (40, 60), (10, 60)]
    tourne = _outline(TilemapObject(1, "r", "rect", 10, 20, 30, 40, rotation=90))
    assert [(round(x), round(y)) for x, y in tourne] == [(10, 20), (10, 50), (-30, 50), (-30, 20)]
    ellipse = _outline(TilemapObject(1, "e", "ellipse", 0, 0, 20, 10))
    assert len(ellipse) == 16 and max(x for x, _ in ellipse) == pytest.approx(20)
    poly = _outline(TilemapObject(1, "t", "polygon", 100, 100,
                                  polygon=[{"x": 0, "y": 0}, {"x": 10, "y": 0}, {"x": 0, "y": 10}]))
    assert poly == [(100, 100), (110, 100), (100, 110)]


def test_polygone_concave_decompose():
    space = pymunk.Space()
    corps = space.static_body
    carre = _static_shapes(corps, [(0, 0), (10, 0), (10, 10), (0, 10)])
    assert len(carre) == 1
    en_l = _static_shapes(corps, [(0, 0), (30, 0), (30, 10), (10, 10), (10, 30), (0, 30)])
    assert len(en_l) >= 2
    space.add(*en_l)
    assert space.point_query_nearest((5, 25), 0, pymunk.ShapeFilter()).distance <= 0
    assert space.point_query_nearest((25, 25), 0, pymunk.ShapeFilter()) is None
