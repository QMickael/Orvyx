"""Shaders du projet : un fichier .glsl sur un sprite ou sur tout l'écran, ses
réglages dans l'inspecteur (voir :mod:`orvyx.core.shaders`)."""

import logging
import os
import sys
import time

import pytest
from PIL import Image
from test_runtime_scripts import _projet

from orvyx.core.scene import ADDABLE_COMPONENTS, EntityData
from orvyx.core.shaders import parse_uniforms, shader_problems, uniform_values
from orvyx.runtime import capture
from orvyx.runtime.managers.render import _UserShader, compile_message

RAYURES = """// Rayures
uniform vec3 couleur;   // Couleur = #ff0000
uniform float largeur;  // Largeur : 1 .. 8 = 4
uniform float time;

vec4 effect(vec4 color, vec2 uv, vec2 pixel)
{
    if (mod(floor(pixel.x / largeur), 2.0) < 1.0)
        return vec4(couleur, color.a);
    return color;
}
"""

ROUGE = """uniform float force; // 0 .. 1 = 1
vec4 effect(vec4 color, vec2 uv, vec2 pixel)
{
    return vec4(mix(color.rgb, vec3(1.0, 0.0, 0.0), force), 1.0);
}
"""


@pytest.fixture(autouse=True)
def _imports_propres(tmp_path):
    path = list(sys.path)
    yield
    sys.path[:] = path
    for name, module in list(sys.modules.items()):
        if str(getattr(module, "__file__", None) or "").startswith(str(tmp_path)):
            del sys.modules[name]


# --- le fichier ----------------------------------------------------------------------------

def test_reglages_declares():
    champs = {f["key"]: f for f in parse_uniforms(RAYURES)}
    assert set(champs) == {"couleur", "largeur"}                  # time est fourni
    assert champs["couleur"]["type"] == "color" and champs["couleur"]["default"] == "#ff0000"
    assert champs["largeur"]["label"] == "Largeur"
    assert (champs["largeur"]["min"], champs["largeur"]["max"], champs["largeur"]["default"]) \
        == (1.0, 8.0, 4.0)
    autres = {f["key"]: f for f in parse_uniforms(
        "uniform int n; // 1 .. 8 = 3\nuniform bool on; // = vrai\n"
        "uniform vec2 dir; // Direction = 1, 0\nuniform vec4 voile; // = #00ff0080\n")}
    assert autres["n"]["default"] == 3 and autres["on"]["default"] is True
    assert autres["dir"]["type"] == "vec2" and autres["dir"]["default"] == [1.0, 0.0]
    valeurs = uniform_values(parse_uniforms(RAYURES) + parse_uniforms("uniform vec4 voile; // = #00ff0080"),
                             {"largeur": 2})
    assert valeurs["largeur"] == 2.0 and valeurs["couleur"] == (1.0, 0.0, 0.0)
    assert valeurs["voile"] == pytest.approx((0.0, 1.0, 0.0, 128 / 255))
    assert not shader_problems(RAYURES) and shader_problems("void main() {}")
    assert {"Shader", "ScreenShader"} <= set(ADDABLE_COMPONENTS)


def test_message_d_erreur_court():
    nvidia = 'Shader compilation failed.\n001: #version 150\n0(7) : error C1503: undefined variable "x"'
    mesa = "0:12(5): error: `y' undeclared\n0:13(2): error: syntax error"
    assert compile_message(Exception(nvidia)) == 'ligne 7 : undefined variable "x"'
    assert compile_message(Exception(mesa)) == "ligne 12 : `y' undeclared; ligne 13 : syntax error"


def test_rechargement_du_fichier(tmp_path):
    fichier = tmp_path / "effet.glsl"
    fichier.write_text(ROUGE)
    shader = _UserShader(fichier)
    shader.load()
    assert shader.ok and [f["key"] for f in shader.fields] == ["force"]
    assert not shader.reload()                                    # rien n'a changé
    fichier.write_text(RAYURES)
    stamp = time.time() + 5
    os.utime(fichier, (stamp, stamp))
    assert shader.reload() and [f["key"] for f in shader.fields] == ["couleur", "largeur"]
    fichier.write_text("void main() {}")                          # sans effect : en erreur
    os.utime(fichier, (stamp + 5, stamp + 5))
    assert shader.reload() and not shader.ok


# --- à l'image -----------------------------------------------------------------------------

def _projet_shaders(tmp_path, rayures=RAYURES, ecran=None):
    bloc = EntityData.create("Bloc", 160, 120)
    bloc.add_component("Sprite").props["asset"] = "assets/bloc.png"
    bloc.add_component("Shader").props.update(asset="assets/shaders/rayures.glsl",
                                              couleur="#00ff00", largeur=2)
    autres = [bloc]
    if ecran is not None:
        e = EntityData.create("Écran")
        e.add_component("ScreenShader").props["asset"] = "assets/shaders/ecran.glsl"
        autres.append(e)
    root = _projet(tmp_path, autres=autres)
    image = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    image.paste((40, 60, 220, 255), (4, 4, 28, 28))
    (root / "assets" / "shaders").mkdir(parents=True)
    image.save(root / "assets" / "bloc.png")
    (root / "assets" / "shaders" / "rayures.glsl").write_text(rayures)
    if ecran is not None:
        (root / "assets" / "shaders" / "ecran.glsl").write_text(ecran)
    return root


def _couleurs(path):
    image = Image.open(path).convert("RGB")
    return [image.getpixel((x, y)) for x in range(image.width) for y in range(image.height)]


def test_shader_sur_un_sprite(tmp_path):
    root = _projet_shaders(tmp_path)
    try:
        path = capture.capture(root, tmp_path / "rayures.png", 0.2, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    couleurs = _couleurs(path)
    verts = sum(1 for r, g, b in couleurs if g > 200 and r < 60 and b < 60)
    bleus = sum(1 for r, g, b in couleurs if b > 180 and r < 80 and g < 100)
    assert verts > 50 and bleus > 50                            # des rayures des deux couleurs


def test_shader_d_ecran(tmp_path):
    root = _projet_shaders(tmp_path, ecran=ROUGE)
    try:
        path = capture.capture(root, tmp_path / "ecran.png", 0.2, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    image = Image.open(path).convert("RGB")
    assert image.getpixel((5, image.height - 5)) == (255, 0, 0)   # le monde passe au rouge


def test_une_erreur_n_arrete_pas_le_jeu(tmp_path, caplog):
    root = _projet_shaders(tmp_path, rayures=RAYURES.replace("return color;", "return colour;"))
    try:
        with caplog.at_level(logging.ERROR):
            path = capture.capture(root, tmp_path / "erreur.png", 0.2, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    assert any("rayures.glsl" in r.getMessage() and "ligne 10" in r.getMessage()
               for r in caplog.records)
    bleus = sum(1 for r, g, b in _couleurs(path) if b > 180 and r < 80 and g < 100)
    assert bleus > 300                                            # dessiné sans l'effet


# --- l'inspecteur --------------------------------------------------------------------------

def test_reglages_dans_l_inspecteur(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    from orvyx.editor.ui.tabs.scene_editor.inspector_panel import InspectorPanel

    (tmp_path / "rayures.glsl").write_text(RAYURES)
    (tmp_path / "rouge.glsl").write_text(ROUGE)
    bloc = EntityData.create("Bloc")
    bloc.add_component("Shader").props["asset"] = "rayures.glsl"
    panneau = InspectorPanel()
    panneau.set_asset_root(str(tmp_path))
    panneau.set_entity(bloc)
    section = next(s for s in panneau._sections if s.type_id == "Shader")
    assert {"asset", "couleur", "largeur"} <= set(section._field_widgets)
    section._field_widgets["largeur"].setValue(6)
    assert bloc.get_component("Shader").props["largeur"] == 6
    panneau._on_prop_changed("Shader", "asset", "rouge.glsl")
    QApplication.processEvents()
    section = next(s for s in panneau._sections if s.type_id == "Shader")
    assert "force" in section._field_widgets and "largeur" not in section._field_widgets


# --- l'aperçu dans ScenEd ------------------------------------------------------------------

def _apercu(size=(64, 48)):
    from orvyx.runtime.shader_preview import ShaderPreview
    try:
        return ShaderPreview(size)
    except RuntimeError as e:
        pytest.skip(str(e))


def test_apercu_hors_du_jeu():
    apercu = _apercu()
    try:
        bloc = Image.new("RGBA", (16, 16), (40, 60, 220, 255))
        image = apercu.render(bloc, RAYURES, {"couleur": "#00ff00", "largeur": 2}, time=0.5)
        couleurs = list(image.convert("RGB").getdata())
        assert image.size == (64, 48) and apercu.error == ""
        assert any(c == (0, 255, 0) for c in couleurs) and any(c == (40, 60, 220) for c in couleurs)
        ecran = apercu.render(bloc, ROUGE, {}, screen=True)
        assert ecran.convert("RGB").getpixel((10, 10)) == (255, 0, 0)  # tout l'aperçu
        sans = apercu.render(bloc, RAYURES.replace("return color;", "return colour;"), {})
        assert "ligne 10" in apercu.error                        # dessiné sans l'effet
        assert not any(c == (0, 255, 0) for c in sans.convert("RGB").getdata())
    finally:
        apercu.close()


def test_apercu_depuis_l_inspecteur(tmp_path):
    from PySide6.QtWidgets import QApplication
    QApplication.instance() or QApplication([])
    _apercu().close()
    from orvyx.editor.ui.tabs.scene_editor.inspector_panel import InspectorPanel
    from orvyx.editor.ui.tabs.scene_editor.shader_preview import ShaderPreviewDialog

    (tmp_path / "rayures.glsl").write_text(RAYURES)
    Image.new("RGBA", (16, 16), (40, 60, 220, 255)).save(tmp_path / "bloc.png")
    bloc = EntityData.create("Bloc")
    bloc.add_component("Sprite").props["asset"] = "bloc.png"
    bloc.add_component("Shader").props["asset"] = "rayures.glsl"
    panneau = InspectorPanel()
    panneau.set_asset_root(str(tmp_path))
    panneau.set_entity(bloc)
    dialogue = panneau.open_preview("Shader")
    try:
        assert isinstance(dialogue, ShaderPreviewDialog) and dialogue.error == ""
        assert not dialogue.view.pixmap().isNull()
        (tmp_path / "rayures.glsl").write_text(RAYURES.replace("return color;", "return colour;"))
        dialogue.refresh()                                       # fichier relu
        assert "line 10: " in dialogue.error                     # langue de l'éditeur
    finally:
        panneau.close_preview()
