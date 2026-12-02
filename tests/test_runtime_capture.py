"""Moteur, ticket 8.0 : rendu et captures sans écran."""

import os
import subprocess
import sys
import textwrap

import pytest
from PIL import Image

from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilesetRef
from orvyx.runtime import capture, display, launcher

FOND = (192, 48, 32)
HERBE = (40, 200, 60)


@pytest.fixture
def root(tmp_path):
    """Projet 320 × 240 : fond rouge brique, une carte d'herbe de 4 × 3 tuiles
    (64 × 48 px) dans le coin haut-gauche."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty",
                                          width=320, height=240)
    Image.new("RGBA", (16, 16), HERBE + (255,)).save(root / "assets" / "herbe.png")
    carte = TilemapDocument(4, 3)
    carte.add_tileset(TilesetRef(first_gid=1, name="herbe", image="../assets/herbe.png",
                                 image_width=16, image_height=16))
    for y in range(3):
        for x in range(4):
            carte.layers[0].set(x, y, 1)
    (root / "maps").mkdir()
    carte.save(root / "maps" / "pre.tmj")

    scene = SceneDocument.blank("test", 320, 240)
    scene.bg_color = "#%02x%02x%02x" % FOND
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/pre.tmj"
    scene.add_entity(entite)
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _proche(pixel, couleur, tolerance=3):
    return all(abs(a - b) <= tolerance for a, b in zip(pixel[:3], couleur))


# --- capture ---------------------------------------------------------------------

def test_capture_dessine_la_scene(root, tmp_path):
    appels = []
    try:
        sortie = capture.capture(root, tmp_path / "images" / "jeu.png", 0.2,
                                 actions={0.1: lambda engine: appels.append(engine.scene.name)})
    except RuntimeError as e:
        pytest.skip(str(e))
    assert sortie.is_file()
    image = Image.open(sortie).convert("RGB")
    assert image.size == (320, 240)
    couleurs = {c for _, c in image.getcolors(320 * 240)}
    assert any(_proche(c, FOND) for c in couleurs)            # le fond…
    assert any(_proche(c, HERBE) for c in couleurs)           # … et la carte dessinée
    assert appels == ["test"]                                  # action jouée une fois


def test_capture_sans_ecran_dans_un_autre_processus(root, tmp_path):
    """Le vrai cas de l'intégration continue : ni X11 ni Wayland."""
    sortie = tmp_path / "sans_ecran.png"
    env = {k: v for k, v in os.environ.items() if k not in ("DISPLAY", "WAYLAND_DISPLAY")}
    code = textwrap.dedent(f"""
        # importe pyglet.window (touches) : possible sans écran grâce à orvyx.runtime
        from orvyx.runtime.managers.input import InputManager
        from orvyx.runtime import capture
        capture.capture({str(root)!r}, {str(sortie)!r}, 0.1)
    """)
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True,
                            text=True, timeout=60)
    if result.returncode != 0:
        if "EGL" in result.stderr or "OpenGL" in result.stderr:
            pytest.skip(f"Pas de rendu hors écran ici : {result.stderr.strip().splitlines()[-1]}")
        pytest.fail(result.stderr)
    couleurs = {c for _, c in Image.open(sortie).convert("RGB").getcolors(320 * 240)}
    assert any(_proche(c, HERBE) for c in couleurs)


# --- affichage -------------------------------------------------------------------

def test_has_display_lit_x11_et_wayland(monkeypatch):
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.delenv("DISPLAY", raising=False)
    monkeypatch.delenv("WAYLAND_DISPLAY", raising=False)
    assert not display.has_display()
    monkeypatch.setenv("WAYLAND_DISPLAY", "wayland-0")
    assert display.has_display()
    monkeypatch.delenv("WAYLAND_DISPLAY")
    monkeypatch.setenv("DISPLAY", ":0")
    assert display.has_display()
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.delenv("DISPLAY")
    assert display.has_display()                                # Windows, macOS : toujours


def test_use_headless_trop_tard_si_la_fenetre_est_deja_importee(monkeypatch):
    import pyglet
    import pyglet.window  # noqa: F401
    monkeypatch.setattr(pyglet.options, "headless", False)
    assert display.use_headless() is False
    assert not display.is_headless()
    monkeypatch.delitem(sys.modules, "pyglet.window")
    assert display.use_headless() is True
    assert display.is_headless()


def test_lancer_le_jeu_sans_ecran_est_refuse(monkeypatch, root):
    monkeypatch.setattr(launcher, "is_headless", lambda: True)
    with pytest.raises(SystemExit, match="aucun écran"):
        launcher.launch_project(str(root))
