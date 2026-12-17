"""Moteur, Sprint 19 : éclairage (lumière ambiante, lampes) et effets d'écran."""

import sys

import pytest
from PIL import Image
from test_degats_contact import _fin_du_fondu
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core.scene import ADDABLE_COMPONENTS, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import capture
from orvyx.runtime.managers.lighting import flicker_factor
from orvyx.runtime.post import NEUTRAL, Ambience, color01


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _ambiance(**props):
    e = EntityData.create("Ambiance")
    e.add_component("Ambience").props.update(props)
    return e


def _lanterne(x=200, y=60, **props):
    e = EntityData.create("Lanterne")
    e.x, e.y = x, y
    e.add_component("Light").props.update(props)
    return e


# --- réglages ------------------------------------------------------------------------------

def test_composants_declares():
    assert {"Light", "Ambience"} <= set(ADDABLE_COMPONENTS)
    e = EntityData.create("x")
    assert e.add_component("Light").props["radius"] == 96.0
    assert e.add_component("Ambience").props["ambient"] == "#ffffff"


def test_couleurs():
    assert color01("#ff8000") == (1.0, 128 / 255, 0.0)
    assert color01("f00") == (1.0, 0.0, 0.0)
    assert color01((0, 255, 0)) == (0.0, 1.0, 0.0)
    assert color01("n'importe quoi") == (1.0, 1.0, 1.0)


def test_ambiance_neutre_ou_non():
    assert not NEUTRAL.dark and not NEUTRAL.grading
    assert Ambience.from_props({}) == NEUTRAL
    nuit = Ambience.from_props({"ambient": "#202848", "vignette": 0.5})
    assert nuit.dark and nuit.grading
    assert Ambience.from_props({"saturation": "beaucoup", "vignette": 9}).vignette == 1.0


def test_fondu_entre_deux_ambiances():
    nuit = Ambience.from_props({"ambient": "#000000", "vignette": 1})
    moitie = NEUTRAL.mixed(nuit, 0.5)
    assert moitie.ambient == pytest.approx((0.5, 0.5, 0.5)) and moitie.vignette == 0.5
    assert NEUTRAL.mixed(nuit, 2.0) == nuit


def test_vacillement():
    assert flicker_factor(3.0, 0.0, 0.0) == 1.0
    valeurs = [flicker_factor(t / 30, 1.0, 1.0) for t in range(300)]
    assert all(0.0 <= v <= 1.0 for v in valeurs)
    assert max(valeurs) - min(valeurs) > 0.3                    # ça vacille vraiment


# --- manager (sans fenêtre) ----------------------------------------------------------------

def test_lampes_de_la_scene_et_de_la_carte(tmp_path):
    root = _projet(tmp_path, autres=[_ambiance(ambient="#303050"), _lanterne(radius=50, flicker=0.5)])
    carte = TilemapDocument.load(root / "maps" / "carte.tmj")
    calque = next(layer for layer in carte.layers if getattr(layer, "name", "") == "Événements")
    calque.add_object(TilemapObject(0, "Fenêtre", "point", 100, 50, properties={"lumiere": "oui"}))
    calque.add_object(TilemapObject(0, "Réverbère", "point", 10, 10,
                                    properties={"lumière": "#80c0ff", "rayon": 30}))
    calque.add_object(TilemapObject(0, "Éteint", "point", 10, 10, properties={"lumiere": "non"}))
    carte.save(root / "maps" / "carte.tmj")
    engine = _engine(root)
    lighting = engine.lighting
    assert lighting.ambience.ambient == color01("#303050")
    assert engine.render.ambience is lighting.ambience
    assert len(lighting.lamps) == 3
    lanterne = next(lamp for lamp in lighting.lamps if lamp.entity is not None)
    assert lanterne.light.radius == 50 and lanterne.flicker == 0.5
    reverbere = next(lamp for lamp in lighting.lamps if lamp.light.color == (0x80, 0xC0, 0xFF))
    assert reverbere.light.radius == 30
    # La lampe suit son entité.
    lanterne.entity.x += 40
    _tick(engine)
    assert lanterne.light.x == lanterne.entity.x
    # Retirée avec elle.
    engine.events.emit("entity.removed", lanterne.entity)
    assert len(lighting.lamps) == 2


def test_script_fait_tomber_la_nuit(tmp_path):
    engine = _engine(_projet(tmp_path))
    lighting = engine.lighting
    assert lighting.ambience == NEUTRAL
    lighting.set_ambience({"ambient": "#000000"}, fade=1.0)
    _tick(engine, 30)
    assert 0.3 < lighting.ambience.ambient[0] < 0.7
    _tick(engine, 40)
    assert lighting.ambience.ambient == (0.0, 0.0, 0.0)
    lighting.set_ambience(None)
    assert lighting.ambience == NEUTRAL


def test_scene_sans_ambiance_revient_au_jour(tmp_path):
    root = _projet(tmp_path, autres=[_ambiance(ambient="#101010")])
    maison = SceneDocument.load(root / "scenes" / "maison.scene")
    for e in [e for e in maison.entities if e.name == "Ambiance"]:
        maison.entities.remove(e)
    maison.save(root / "scenes" / "maison.scene")
    engine = _engine(root)
    assert engine.lighting.ambience.dark
    engine.level.change("scenes/maison.scene")
    _fin_du_fondu(engine)
    assert engine.lighting.ambience == NEUTRAL and engine.render.ambience == NEUTRAL


# --- rendu (hors écran) --------------------------------------------------------------------

def test_nuit_et_lanterne_a_l_image(tmp_path):
    root = _projet(tmp_path, autres=[_ambiance(ambient="#202020"),
                                     _lanterne(x=250, y=60, radius=40, color="#ffffff")])
    try:
        image = capture.capture(root, tmp_path / "nuit.png", 0.2, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    jour_root = _projet(tmp_path / "jour")
    jour = Image.open(capture.capture(jour_root, tmp_path / "jour.png", 0.2, headless=True)).convert("L")
    nuit = Image.open(image).convert("L")
    assert nuit.size == jour.size
    # Loin de la lanterne, la nuit est bien plus sombre que le jour.
    assert nuit.getpixel((20, 220)) < jour.getpixel((20, 220)) * 0.4
    # Sous la lanterne, on y voit.
    scale = nuit.width / 320
    x, y = round(250 * scale), round(60 * scale)
    assert nuit.getpixel((x, y)) > nuit.getpixel((20, 220)) * 2
