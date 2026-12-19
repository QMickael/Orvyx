"""Effets visuels des sprites : flash, contour, dissolution, vent, couleur de
camp (un shader commun, voir :mod:`orvyx.runtime.visual_fx`)."""

import sys

import pytest
from PIL import Image
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core.scene import ADDABLE_COMPONENTS, EntityData
from orvyx.runtime import capture, visual_fx
from orvyx.runtime.managers import health as health_manager


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


def _bloc(x=160, y=120, **fx):
    """Un bloc bleu de 24 × 24 avec une marge transparente, vivant, et ses effets."""
    e = EntityData.create("Bloc", x, y)
    e.add_component("Sprite").props["asset"] = "assets/bloc.png"
    e.add_component("Health").props.update(maximum=10, current=10, invulnerable=0.0)
    if fx:
        e.add_component("VisualFx").props.update(fx)
    return e


def _image(root):
    image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    image.paste((40, 60, 220, 255), (4, 4, 28, 28))
    (root / "assets").mkdir(exist_ok=True)
    image.save(root / "assets" / "bloc.png")


def test_reglages_du_shader():
    assert visual_fx.pack(None) == visual_fx.NONE == visual_fx.pack({})
    flash, outline, misc, team, hue = visual_fx.pack(
        {"flash": 2, "outline": 1.5, "outline_color": "#ff0000", "dissolve": 0.25,
         "sway": 3, "team_color": "#00ff00", "team_hue": 0})
    assert flash == (1.0, 1.0, 1.0, 1.0)                     # borné à 1
    assert outline == (1.0, 0.0, 0.0, 1.5)
    assert misc[:2] == (0.25, 3.0)
    assert team == (0.0, 1.0, 0.0, 1.0) and hue[0] == 0.0
    assert "VisualFx" in ADDABLE_COMPONENTS


def test_composant_et_flash_d_un_coup(tmp_path):
    root = _projet(tmp_path, autres=[_bloc(outline=1.0, sway=2.0, team_color="#ff0000")])
    _image(root)
    engine = _engine(root)
    bloc = next(e for e in engine.scene.all_entities() if e.name == "Bloc")
    drawable = engine.render.drawable_of(bloc)
    assert drawable.effects["outline"] == 1.0 and drawable.effects["sway"] == 2.0
    assert drawable.effects["team_color"] == "#ff0000"
    assert "flash" not in drawable.effects
    engine.health.hit(bloc, 1)
    _tick(engine)
    assert 0.0 < drawable.effects["flash"] <= health_manager.FLASH_STRENGTH
    _tick(engine, round(health_manager.FLASH_TIME * 60) + 2)
    assert "flash" not in drawable.effects                   # le flash est passé
    assert drawable.effects["outline"] == 1.0                # le reste demeure


def test_sans_flash(tmp_path):
    bloc = _bloc()
    bloc.get_component("Health").props["flash"] = False
    root = _projet(tmp_path, autres=[bloc])
    _image(root)
    engine = _engine(root)
    bloc = next(e for e in engine.scene.all_entities() if e.name == "Bloc")
    engine.health.hit(bloc, 1)
    _tick(engine)
    assert "flash" not in engine.render.drawable_of(bloc).effects


def test_le_shader_dessine_les_effets(tmp_path):
    """À l'image : le bloc bleu prend la couleur de camp (rouge), son contour
    (vert) l'entoure dans sa marge transparente."""
    root = _projet(tmp_path, autres=[_bloc(outline=2.0, outline_color="#00ff00",
                                           team_color="#ff0000", team_hue=230)])
    _image(root)
    try:
        path = capture.capture(root, tmp_path / "effets.png", 0.2, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    pixels = Image.open(path).convert("RGB")
    couleurs = [pixels.getpixel((x, y)) for x in range(pixels.width) for y in range(pixels.height)]
    rouges = sum(1 for r, g, b in couleurs if r > 150 and g < 80 and b < 80)
    verts = sum(1 for r, g, b in couleurs if g > 150 and r < 80 and b < 80)
    bleus = sum(1 for r, g, b in couleurs if b > 150 and r < 80 and g < 100)
    assert rouges > 100 and verts > 20 and bleus == 0
