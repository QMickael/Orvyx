"""ScenEd dessine une entité animée par sa première image, pas par sa planche."""

import pytest

pytest.importorskip("PySide6")
from PIL import Image  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core.animation_set import AnimationSet, Animation, Frame  # noqa: E402
from orvyx.core.scene import EntityData  # noqa: E402
from orvyx.editor.ui.tabs.scene_editor.sprite_images import SpriteImageCache  # noqa: E402


@pytest.fixture
def planche(tmp_path):
    """Planche 64 × 32 : 4 colonnes, 2 lignes de 16 × 16 ; la case (c, l) a
    le rouge 10·c + 100·l."""
    QApplication.instance() or QApplication([])
    im = Image.new("RGBA", (64, 32))
    for c in range(4):
        for r in range(2):
            im.paste((10 * c + 100 * r, 0, 0, 255), (16 * c, 16 * r, 16 * c + 16, 16 * r + 16))
    im.save(tmp_path / "heros.png")
    return tmp_path


def _entite(**animation):
    e = EntityData.create("Héros")
    e.add_component("Sprite").props["asset"] = "heros.png"
    if animation:
        e.add_component("Animation").props.update(animation)
    return e


def _rouge(img):
    return img.pixelColor(8, 8).red()


def test_sans_animation_la_planche_entiere(planche):
    img = SpriteImageCache().frame(_entite(), planche)
    assert (img.width(), img.height()) == (64, 32)


def test_avec_animation_la_premiere_image_au_repos(planche):
    img = SpriteImageCache().frame(_entite(columns=4, rows=2, idle="2", walk="0,1"), planche)
    assert (img.width(), img.height()) == (16, 16) and _rouge(img) == 20


def test_avec_un_oanim(planche):
    s = AnimationSet("heros.png", (16, 16), animations=[
        Animation("idle", True, {"up": [Frame((3, 1), 0.1)]})])
    s.save(planche / "heros.oanim")
    img = SpriteImageCache().frame(_entite(sheet="heros.oanim"), planche)
    assert (img.width(), img.height()) == (16, 16) and _rouge(img) == 130
