"""Fond en parallaxe (Sprint 11, ticket 11.2) : calcul des calques, moteur
(vitesses différentes quand le héros avance, nuages qui défilent seuls,
copies sans fente), aperçu dans ScenEd, modèle Platformer."""

import json

import pytest
from test_camera import CARTE, _deplacer, _tick

from orvyx.core import parallax as calc
from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.parallax import BACK_LAYER_BASE, FRONT_LAYER_BASE
from orvyx.runtime.project import Project


# ── Calcul ──────────────────────────────────────────────────────────────────

def test_composant():
    props = ComponentData.make("Parallax").props
    assert props["factor_x"] == 0.5 and props["repeat_x"] and not props["repeat_y"]
    lus = calc.layer_props({"factor_x": "x", "depth": 500, "opacity": 3})
    assert lus["factor_x"] == 0.5 and lus["depth"] == 99 and lus["opacity"] == 1.0


def test_origine_selon_le_facteur():
    vue = (320.0, 240.0)
    depart = (160.0, 120.0)                                   # la vue montre le coin du niveau
    assert calc.layer_origin((10, 20), (0.5, 0.5), depart, vue) == (10, 20)
    loin = (260.0, 120.0)                                     # la vue a avancé de 100 px
    assert calc.layer_origin((10, 20), (0.0, 0.0), loin, vue) == (110, 20)   # fixe à l'écran
    assert calc.layer_origin((10, 20), (1.0, 1.0), loin, vue) == (10, 20)    # comme le monde
    assert calc.layer_origin((10, 20), (0.5, 0.5), loin, vue) == (60, 20)


def test_copies_sans_fente():
    rects = calc.tiles((-7.3, 0), (33.3, 20), (0, 0, 200, 100), (True, False), zoom=3)
    assert rects[0][0] <= 0 and rects[-1][0] + rects[-1][2] >= 200
    for a, b in zip(rects, rects[1:]):
        assert a[0] + a[2] == pytest.approx(b[0])             # bord contre bord
        assert round(a[0] * 3, 6) == round(a[0] * 3)          # calées sur les pixels de l'écran
    assert len(calc.tiles((0, 0), (10, 10), (0, 0, 100, 100), (False, False))) == 1
    assert len(calc.tiles((0, 0), (10, 10), (0, 0, 95, 95), (True, True))) == 100
    assert len(calc.tiles((0, 0), (0.01, 0.01), (0, 0, 1e4, 1e4), (True, True))) == calc.MAX_TILES


# ── Moteur ──────────────────────────────────────────────────────────────────

#: Calques du critère : ciel fixe avec nuages, montagnes lentes, collines.
CALQUES = (("Ciel", 0.0, 20.0, 10), ("Montagnes", 0.25, 0.0, 5), ("Collines", 0.5, 0.0, 1))


def _projet(tmp_path, front=False):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"], default_lang="fr")
    carte = TilemapDocument(60, 40)
    (root / "maps").mkdir(exist_ok=True)
    carte.save(root / "maps" / "niveau.tmj")
    calc.write_png(root / "assets" / "fond.png", 64, 32, lambda x, y: (x * 4, y * 8, 200, 255))
    scene = SceneDocument.blank("niveau", *CARTE)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/niveau.tmj"
    scene.add_entity(entite)
    for nom, facteur, vitesse, profondeur in CALQUES:
        calque = EntityData.create(nom, 0, 100)
        calque.add_component("Parallax").props.update(
            asset="assets/fond.png", factor_x=facteur, factor_y=facteur, speed_x=vitesse,
            depth=profondeur, front=front and nom == "Collines")
        scene.add_entity(calque)
    heros = EntityData.create("Héros", 160, 320)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController")
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    camera = EntityData.create("Caméra", 160, 320)
    camera.add_component("Camera").props.update(is_main=True, smoothing=0.0)
    heros.children.append(camera)
    scene.add_entity(heros)
    scene.save(root / "scenes" / "niveau.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/niveau.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    return engine


def _ecran(engine, nom):
    """Bord gauche, à l'écran, de la copie qui couvre le bord gauche de la vue."""
    layer = next(lay for lay in engine.parallax.layers if lay.entity.name == nom)
    x, y = engine.camera.world_to_screen(layer.tiles[0].x, layer.tiles[0].y)
    return x % layer.width, y


def test_vitesses_differentes_quand_le_heros_avance(tmp_path):
    engine = _projet(tmp_path)
    assert [lay.entity.name for lay in engine.parallax.layers] == ["Ciel", "Montagnes", "Collines"]
    for layer in engine.parallax.layers:
        layer.entity.get_component("Parallax").props["speed_x"] = 0.0   # sans nuages ici
        layer.drift[:] = [0.0, 0.0]
    engine.update(1 / 60)
    avant = {nom: _ecran(engine, nom)[0] for nom, *_ in CALQUES}
    cam_avant = engine.camera.view_position[0]
    _deplacer(engine, 200, 320)                               # 40 px vers la droite
    _tick(engine, 0.1)
    avance = engine.camera.view_position[0] - cam_avant
    assert avance == pytest.approx(40, abs=1)
    for nom, facteur, *_ in CALQUES:
        recul = (avant[nom] - _ecran(engine, nom)[0]) % 64
        assert recul == pytest.approx(avance * facteur % 64, abs=0.6), nom   # à l'écran : facteur × avance


def test_les_nuages_defilent_seuls(tmp_path):
    engine = _projet(tmp_path)
    ciel = engine.parallax.layers[0]
    avant = ciel.drift[0]
    _tick(engine, 1.0)
    assert (ciel.drift[0] - avant) % 64 == pytest.approx(20, abs=0.5)     # 20 px/s
    engine.screens.update = lambda dt: setattr(engine, "paused", True)   # un menu met en pause
    _tick(engine, 0.1)
    fige = ciel.drift[0]
    _tick(engine, 0.5)
    assert ciel.drift[0] == fige                              # pause : les nuages s'arrêtent


def test_la_vue_est_couverte_et_l_ordre_de_dessin(tmp_path):
    engine = _projet(tmp_path, front=True)
    (cx, _), (vw, _) = engine.camera.view_position, engine.camera.view_size()
    for layer in engine.parallax.layers:
        xs = sorted(t.x for t in layer.tiles)
        assert xs[0] <= cx - vw / 2 and xs[-1] + layer.width >= cx + vw / 2
        assert {t.layer for t in layer.tiles} == {layer.order}
    ordres = {lay.entity.name: lay.order for lay in engine.parallax.layers}
    assert ordres["Ciel"] < ordres["Montagnes"] < 0                      # derrière la carte
    assert ordres["Ciel"] == BACK_LAYER_BASE - 10
    assert ordres["Collines"] == FRONT_LAYER_BASE - 1                    # devant la scène


def test_calque_retire_avec_son_entite(tmp_path):
    engine = _projet(tmp_path)
    ciel = engine.parallax.layers[0]
    engine.remove_entity(ciel.entity)
    assert all(lay.entity.name != "Ciel" for lay in engine.parallax.layers)
    assert not engine.render.owned(engine.parallax) or all(
        d not in ciel.tiles for d in engine.render.owned(engine.parallax))


# ── Modèle Platformer ───────────────────────────────────────────────────────

def test_modele_platformer(tmp_path):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Platformer")
    scene = SceneDocument.load(root / "scenes" / "main.scene")
    calques = [e for e in scene.all_entities() if e.has_component("Parallax")]
    assert [e.name for e in calques] == ["Sky", "Hills"]
    for e in calques:
        assert (root / e.get_component("Parallax").props["asset"]).is_file()
    ciel = calques[0].get_component("Parallax").props
    assert ciel["factor_x"] == 0 and ciel["speed_x"] != 0                  # fixe, nuages qui défilent
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    assert len(engine.parallax.layers) == 2


# ── Aperçu dans ScenEd ──────────────────────────────────────────────────────

def test_apercu_dans_scened(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.ui.tabs.scene_editor.scene_canvas import SceneCanvasWidget
    calc.write_png(tmp_path / "fond.png", 64, 32, lambda x, y: (10, 20, 30, 255))
    doc = SceneDocument.blank("s", 320, 240)
    calque = EntityData.create("Montagnes", 0, 50)
    calque.add_component("Parallax").props.update(asset="fond.png", factor_x=0.5, factor_y=1.0)
    doc.add_entity(calque)
    canvas = SceneCanvasWidget()
    canvas.resize(320, 240)
    canvas.set_asset_root(str(tmp_path))
    canvas.set_document(doc)
    canvas._zoom = 1.0
    canvas._offset.setX(0)
    canvas._offset.setY(0)                                    # vue centrée sur la scène
    rects = canvas.parallax_tiles(calque)
    assert rects[0].x() == 0 and rects[0].y() == 50 and rects[-1].right() >= 320
    canvas._offset.setX(-100)                                 # la vue glisse de 100 px à droite
    glisse = canvas.parallax_tiles(calque)
    assert (glisse[0].x() - 50) % 64 == 0                     # le calque glisse de moitié
    canvas.grab()                                             # dessin sans erreur
