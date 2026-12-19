"""Effets d'écran (bloom, aberration, gros pixels, CRT, grain, chaleur) et
styles des transitions (voir :mod:`orvyx.runtime.post`, :mod:`orvyx.core.transitions`)."""

import sys

import pytest
from PIL import Image
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core.checks import fade_problems
from orvyx.core.scene import EntityData
from orvyx.core.transitions import STYLES, transition_style
from orvyx.runtime import capture
from orvyx.runtime.managers.transition import fade_spec
from orvyx.runtime.post import NEUTRAL, Ambience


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


# --- réglages ------------------------------------------------------------------------------

def test_reglages_des_effets_d_ecran():
    assert not NEUTRAL.screen
    a = Ambience.from_props({"bloom": 5, "crt": "0,5", "pixelate": 4, "grain": "x"})
    assert a.bloom == 3.0 and a.crt == 0.5 and a.pixelate == 4.0 and a.grain == 0.0
    assert a.screen and not a.dark
    assert not Ambience.from_props({"pixelate": 1}).screen       # moins de 2 : aucun
    milieu = NEUTRAL.mixed(Ambience(bloom=1.0, heat=0.5), 0.5)
    assert milieu.bloom == 0.5 and milieu.heat == 0.25


def test_styles_de_transition():
    assert transition_style("Iris") == "circle" and transition_style("stores") == "blinds"
    assert transition_style("wipe") == "wipe" and transition_style("rideau") is None
    assert fade_spec(0.5, "#ff0000", "losange") == {"duration": 0.5, "color": "#ff0000",
                                                    "style": "diamond"}
    assert "style" not in fade_spec(style="rideau")
    assert fade_problems(None, None, "rideau") and not fade_problems(1, "#000000", "cercle")
    assert STYLES[0] == "fade"


def test_une_porte_ou_goto_choisit_le_style(tmp_path):
    root = _projet(tmp_path)
    engine = _engine(root)
    engine.actions.run({"action": "goto", "scene": "scenes/maison.scene", "fade": 0.2,
                        "fade_style": "iris"})
    _tick(engine, 3)
    assert engine.transition.style == "circle"
    assert engine.render.veil is None              # sans fenêtre : un simple fondu
    _tick(engine, 60)
    assert not engine.transition.active


# --- à l'image -----------------------------------------------------------------------------

def _image(path):
    return Image.open(path).convert("RGB")


def test_crt_et_gros_pixels_a_l_image(tmp_path):
    root = _projet(tmp_path, autres=[_ambiance(crt=1.0, pixelate=8)])
    try:
        image = _image(capture.capture(root, tmp_path / "crt.png", 0.2, headless=True))
    except RuntimeError as e:
        pytest.skip(str(e))
    w, h = image.size
    assert image.getpixel((1, 1)) == (0, 0, 0)               # coin hors de l'écran bombé
    assert image.getpixel((w // 2, h // 2)) != (0, 0, 0)


def test_voile_en_iris(tmp_path):
    root = _projet(tmp_path)

    def couvrir(engine):
        engine.transition.fade(lambda: None, duration=2.0, style="circle", color="#ff00ff")

    try:
        image = _image(capture.capture(root, tmp_path / "iris.png", 1.2, headless=True,
                                       actions={0.1: couvrir}))
    except RuntimeError as e:
        pytest.skip(str(e))
    w, h = image.size
    assert image.getpixel((2, 2)) == (255, 0, 255)            # le coin est couvert
    assert image.getpixel((w // 2, h // 2)) != (255, 0, 255)  # le centre se voit encore
