"""Changer de projet : TileMapEd, SpritEd et ScenEd ne gardent pas les
fichiers d'un autre projet, ni en cours de session, ni à la session suivante,
même d'un projet rangé dans un sous-dossier du projet ouvert."""

import pytest

pytest.importorskip("PySide6")

from PySide6.QtWidgets import QApplication  # noqa: E402

from orvyx.core import project as core_project  # noqa: E402
from orvyx.core.sprite import SpriteDocument  # noqa: E402
from orvyx.core.tilemap import TilemapDocument  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close()


def _projet(tmp_path, nom):
    """Un projet avec une carte et une image ; rend (racine, carte, image)."""
    root, _ = core_project.create_project(nom, tmp_path / nom, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    (root / "maps").mkdir(exist_ok=True)
    (root / "assets").mkdir(exist_ok=True)
    carte = root / "maps" / "niveau.tmj"
    TilemapDocument(8, 8).save(carte)
    image = root / "assets" / "perso.png"
    SpriteDocument.blank(8, 8).composite(0).save(image)
    return root, carte, image


@pytest.fixture
def tilemaped(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    t = TilemapEditorTab(app)
    t.resize(1000, 700)
    yield t
    t.shutdown()
    t.deleteLater()


@pytest.fixture
def sprited(app):
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    t = SpriteEditorTab(app)
    t.resize(1100, 700)
    yield t
    t._preview_win.hide()
    t.shutdown()
    t.deleteLater()


def test_tilemaped_ferme_la_carte_d_un_autre_projet(app, tilemaped, tmp_path):
    a, carte_a, _ = _projet(tmp_path, "A")
    b, carte_b, _ = _projet(tmp_path, "B")
    pm = app.project_manager
    assert pm.open(str(a))
    tilemaped._load_doc(TilemapDocument.load(carte_a))
    assert pm.open(str(a))                                  # même projet : la carte reste
    assert tilemaped._doc.path == carte_a
    assert pm.open(str(b))
    assert tilemaped._doc is None
    tilemaped.grab()                                        # l'éditeur vide se dessine
    tilemaped._load_doc(TilemapDocument.load(carte_b))
    etat = tilemaped.session_state()
    tilemaped._close_doc()
    assert pm.open(str(a))
    tilemaped.restore_session_state(etat)                   # carte de B, projet A : pas rouverte
    assert tilemaped._doc is None
    assert pm.open(str(b))
    tilemaped.restore_session_state(etat)
    assert tilemaped._doc.path == carte_b


def test_sprited_ferme_l_image_d_un_autre_projet(app, sprited, tmp_path):
    a, _, image_a = _projet(tmp_path, "A")
    b, _, image_b = _projet(tmp_path, "B")
    pm = app.project_manager
    assert pm.open(str(a))
    assert sprited._load_image(str(image_a))
    sprited.animations.new_set(image_a)
    assert pm.open(str(b))
    assert sprited._current_path is None                    # un sprite neuf
    assert sprited.animations.path is None and not sprited.animations.data.sheet
    assert sprited._load_image(str(image_b))
    etat = sprited.session_state()
    assert pm.open(str(a))
    assert sprited._current_path is None
    sprited.restore_session_state(etat)
    assert sprited._current_path is None                    # image de B, projet A : pas rouverte
    assert pm.open(str(b))
    sprited.restore_session_state(etat)
    assert sprited._current_path == str(image_b)


def test_sprited_garde_un_sprite_neuf(app, sprited, tmp_path):
    a, _, _ = _projet(tmp_path, "A")
    sprited.create_sprite(4, 4)
    doc = sprited._doc
    assert app.project_manager.open(str(a))
    assert sprited._doc is doc


def test_un_sous_projet_n_est_pas_rouvert_par_la_session(app, tilemaped, tmp_path):
    """Un exemple copié dans le dossier d'une démo : ses fichiers ne sont pas ceux de la démo."""
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    demo, _, _ = _projet(tmp_path, "Demo")
    sous, carte_sous, _ = _projet(demo, "platformer")
    pm = app.project_manager
    scened = SceneEditorTab(app)
    assert pm.open(str(sous))
    tilemaped._load_doc(TilemapDocument.load(carte_sous))
    try:
        etat_scene = scened.session_state()
        assert etat_scene["scene"].startswith(str(sous))
        etat_carte = tilemaped.session_state()
        assert pm.open(str(demo))
        assert tilemaped._doc is None                           # fermée au changement de projet
        scened.restore_session_state(etat_scene)
        assert not scened._scene_path.startswith(str(sous))     # la scène de la démo reste
        tilemaped.restore_session_state(etat_carte)
        assert tilemaped._doc is None
    finally:
        scened.shutdown()
        scened.deleteLater()
