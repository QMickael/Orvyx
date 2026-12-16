"""Préférences de l'éditeur, premier lot : sauvegarde automatique,
confirmation des suppressions, réglages du lancement du jeu, fenêtre agrandie."""

import json
import subprocess
import types
from pathlib import Path

import pytest

pytest.importorskip("PySide6")
from PySide6.QtWidgets import QApplication, QMessageBox  # noqa: E402

from orvyx.core.scene import EntityData  # noqa: E402
from orvyx.editor.backend import play_controller  # noqa: E402


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    a = OrvyxApp([])
    yield a
    a.project_manager.close()


@pytest.fixture
def window(app):
    from orvyx.editor.ui.main_window import MainWindow
    w = MainWindow(app)
    yield w
    w.play_controller.stop()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


@pytest.fixture
def projet(app, tmp_path):
    return Path(app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Platformer"))


# ── Sauvegarde automatique ──────────────────────────────────────────────────

def test_le_minuteur_suit_les_reglages(window):
    minuteur = window.autosaver.timer
    assert not minuteur.isActive()                                   # désactivée par défaut
    window.app.settings.update({"project.autosave": True, "project.autosave_min": 3})
    assert minuteur.isActive() and minuteur.interval() == 3 * 60_000
    window.app.settings.set("project.autosave", False)
    assert not minuteur.isActive()


def test_la_sauvegarde_auto_enregistre_sans_dialogue(window, projet, monkeypatch):
    monkeypatch.setattr(window.app.file_manager, "save_file",
                        lambda *a, **k: pytest.fail("aucun dialogue"))
    scened = window.scene_editor_tab
    scene = scened.scene_path
    assert scene is not None
    avant = scene.read_text(encoding="utf-8")
    scened._doc.add_entity(EntityData.create("Nouvelle"))
    coded = window.code_editor_tab
    coded.docs.new()                                                  # « Sans titre » : laissé
    coded.docs.current().editor.insertPlainText("x = 1")
    script = projet / "scripts" / "essai.py"
    script.write_text("a = 1\n", encoding="utf-8")
    coded.docs.open(str(script))
    editeur = coded.docs.current().editor
    editeur.selectAll()
    editeur.insertPlainText("a = 2\n")                                # modifié (setPlainText ne marque pas)
    window.autosaver.save_now()
    assert scene.read_text(encoding="utf-8") != avant and "Nouvelle" in scene.read_text(encoding="utf-8")
    assert script.read_text(encoding="utf-8") == "a = 2\n"
    assert coded.has_unsaved_changes()                                # le « Sans titre » attend


# ── Suppressions ────────────────────────────────────────────────────────────

def test_confirmer_la_suppression_d_une_entite(window, projet, monkeypatch):
    scened = window.scene_editor_tab
    entite = scened._doc.entities[0]
    reponses = []
    monkeypatch.setattr(QMessageBox, "question",
                        lambda *a, **k: reponses.append(a[2]) or QMessageBox.StandardButton.No)
    scened._on_delete_entity_uid(entite.uid)                          # réglage éteint : supprimée
    assert scened._doc.find_entity(entite.uid) is None and reponses == []
    scened._doc.undo()
    window.app.settings.set("editor.confirm_delete", True)
    scened._on_delete_entity_uid(entite.uid)                          # « Non » : gardée
    assert scened._doc.find_entity(entite.uid) is not None
    assert entite.name in reponses[0]


# ── Lancer le jeu ───────────────────────────────────────────────────────────

class _Popen:
    """Remplace subprocess.Popen : retient l'environnement, ne lance rien."""
    env = None

    def __init__(self, *args, env=None, **kwargs):
        _Popen.env = env
        self.stdout = self.stderr = None

    def poll(self):
        return 0

    def terminate(self):
        pass

    def wait(self, timeout=None):
        return 0


def _sans_lancer(monkeypatch):
    """Le lanceur du jeu utilise _Popen (le reste de subprocess est intact)."""
    faux = types.SimpleNamespace(Popen=_Popen, DEVNULL=subprocess.DEVNULL, PIPE=subprocess.PIPE)
    monkeypatch.setattr(play_controller, "subprocess", faux)
    _Popen.env = None


def _lancer(window):
    window.app.commands.run("game.play")


def test_enregistrer_avant_de_lancer(window, projet, monkeypatch):
    _sans_lancer(monkeypatch)
    scened = window.scene_editor_tab
    scened._doc.add_entity(EntityData.create("Nouvelle"))
    window.app.settings.set("run.save_before", "never")
    _lancer(window)
    assert scened.has_unsaved_changes()
    window.app.settings.set("run.save_before", "always")
    _lancer(window)
    assert not scened.has_unsaved_changes()


def test_verifier_avant_de_lancer(window, projet, monkeypatch):
    _sans_lancer(monkeypatch)
    _Popen.env = None
    window.app.settings.set("run.check_first", True)
    manifeste = next(projet.glob("*.orvyx"))
    data = json.loads(manifeste.read_text(encoding="utf-8"))
    data["scenes"] = ["scenes/absente.scene", *data["scenes"]]          # une erreur
    manifeste.write_text(json.dumps(data), encoding="utf-8")
    window.app.project_manager.open(str(projet))
    window.app.settings.set("run.save_before", "never")
    _lancer(window)
    assert _Popen.env is None                                         # pas lancé
    assert window.check_dialog.isVisible() and any(p.is_error for p in window.check_dialog.problems)
    window.check_dialog.hide()


def test_agrandissement_et_console(window, projet, monkeypatch):
    _sans_lancer(monkeypatch)
    window.app.settings.update({"run.window_scale": 3, "run.open_console": True})
    window.tab_bar.setCurrentIndex(3)                                 # CodEd affiché
    _lancer(window)
    assert _Popen.env["ORVYX_WINDOW_SCALE"] == "3"
    assert window.current_editor() is window.scene_editor_tab


# ── Le moteur : fenêtre agrandie ────────────────────────────────────────────

def test_fenetre_agrandie(tmp_path, monkeypatch):
    from orvyx.core import project as core_project
    from orvyx.runtime import capture
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320, height=240)
    monkeypatch.setenv("ORVYX_WINDOW_SCALE", "2")
    vu = {}

    def mesurer(engine):
        vu["vue"], vu["fenetre"] = engine.view_size, engine.window.get_size()
        engine.input.on_mouse_motion(100, 300, 0, 0)                  # pixels de la fenêtre
        vu["souris"] = engine.input._mouse_in
    try:
        image = capture.capture(root, tmp_path / "x2.png", 0.2, actions={0.1: mesurer}, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    from PIL import Image
    assert Image.open(image).size == (640, 480)
    assert vu["vue"] == (320.0, 240.0) and vu["fenetre"] == (640, 480)
    assert vu["souris"] == (50.0, 90.0)                               # ramenée au jeu, y vers le bas


def test_fenetre_agrandie_passee_en_plein_ecran(tmp_path, monkeypatch):
    """Fenêtre ×2 qui change de taille (plein écran des Options) : l'image,
    l'interface et la souris restent d'accord, les unités se sélectionnent."""
    import json

    from orvyx.core import examples
    from orvyx.runtime import capture
    root = examples.copy_example("strategy", tmp_path / "jeu")
    manifeste = root / "strategy.orvyx"
    donnees = json.loads(manifeste.read_text(encoding="utf-8"))
    donnees["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(donnees), encoding="utf-8")
    monkeypatch.setenv("ORVYX_WINDOW_SCALE", "2")
    vu = {}

    def agrandir(engine):
        engine.window.set_size(2400, 1000)

    def cliquer(engine):
        villageois = next(e for e in engine.units.camp_units(1) if e.has_component("Worker"))
        sx, sy = engine.camera.world_to_screen(villageois.x, villageois.y)
        x, y = sx * 2, (engine.view_size[1] - sy) * 2                 # pixels de la fenêtre
        engine.input.on_mouse_press(x, y, 1, 0)
        engine.input.on_mouse_release(x, y, 1, 0)
        vu["villageois"] = villageois

    def mesurer(engine):
        vu["vue"], vu["selection"] = engine.view_size, list(engine.units.selection)
        vu["minicarte"] = engine.minimap.area
        vu["camera"] = engine.render._camera.logical_size
        bord = engine.minimap._static[0]                              # le cadre, placé d'en haut
        vu["cadre"] = (bord.y, bord.height, bord.shape.position[1])
    try:
        capture.capture(root, tmp_path / "plein.png", 0.6,
                        actions={0.1: agrandir, 0.3: cliquer, 0.5: mesurer}, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    assert vu["vue"] == (1200.0, 500.0) and vu["camera"] == (1200.0, 500.0)
    assert vu["selection"] == [vu["villageois"]]
    assert vu["minicarte"].x1 == pytest.approx(1200 - 10)            # toujours en haut à droite
    y, hauteur, y_pyglet = vu["cadre"]
    assert y_pyglet == pytest.approx(500 - y - hauteur)


def test_window_scale_borne():
    from orvyx.runtime.window import window_scale
    assert [window_scale(v) for v in (0, 1, 3, 9)] == [1, 1, 3, 4]


# ── ScenEd, TileMapEd, SpritEd ──────────────────────────────────────────────

def test_scened_suit_ses_reglages(window):
    s, scened = window.app.settings, window.scene_editor_tab
    canvas = scened._canvas
    scened._toolbar.action("view.colliders").trigger()                # la barre d'outils…
    assert s.get("scened.show_colliders") is False and not canvas._show_colliders   # …écrit le réglage
    s.set("scened.show_colliders", True)                              # les Préférences…
    assert scened._toolbar.action("view.colliders").isChecked() and canvas._show_colliders
    s.update({"scened.grid_size": 16, "scened.grid_color": "#ff0000",
              "scened.background": "#102030", "editor.wheel_zoom": "fast"})
    assert canvas._grid_size == 16 and canvas._grid_pens()[0].red() == 255
    assert canvas._background.name() == "#102030" and canvas.wheel_factor == 1.3


def test_tilemaped_suit_ses_reglages(app):
    from orvyx.editor.ui.tabs.tilemap_editor.tilemap_editor_tab import TilemapEditorTab
    app.settings.update({"tilemap.default_tool": "fill", "tilemap.other_layers": 40,
                         "editor.wheel_zoom": "slow"})
    tab = TilemapEditorTab(app)
    try:
        assert tab._canvas._tool == "fill"
        assert tab._canvas.other_layers_opacity == pytest.approx(0.4)
        assert tab._canvas.wheel_factor == 1.07
        app.settings.set("tilemap.other_layers", 100)
        assert tab._canvas.other_layers_opacity == 1.0
    finally:
        tab.shutdown()


def test_sprited_suit_ses_reglages(app):
    from orvyx.editor.ui.tabs.sprite_editor.sprite_editor_tab import SpriteEditorTab
    app.settings.update({"sprite.new_width": 24, "sprite.new_height": 12, "sprite.open_zoom": "4",
                         "sprite.checker_size": 8, "sprite.favorites": 20})
    tab = SpriteEditorTab(app)
    try:
        assert (tab._doc.width, tab._doc.height) == (24, 12)           # sprite de départ
        assert tab._canvas.zoom == 4 and not tab._canvas.auto_fit       # zoom à l'ouverture
        assert tab._canvas._checker_tile.width() == 16                  # deux cases de 8
        assert len(tab.palette._btns) == 20
        tab._grid_action.trigger()                                      # menu Affichage
        assert app.settings.get("sprite.pixel_grid") is False and not tab._canvas._show_grid
        app.settings.set("sprite.pixel_grid", True)
        assert tab._grid_action.isChecked() and tab._canvas._show_grid
        app.settings.set("sprite.open_zoom", "fit")
        tab.create_sprite(8, 8)
        assert tab._canvas.auto_fit
    finally:
        tab.shutdown()


def test_plein_ecran_agrandit_l_image(tmp_path, monkeypatch):
    """En plein écran, l'image est agrandie du plus grand entier qui y fait
    tenir le projet ; la souris et la vue suivent."""
    from orvyx.core import project as core_project
    from orvyx.runtime import capture
    from orvyx.runtime.window import fullscreen_scale
    assert fullscreen_scale(3440, 1440, 960, 540) == 2
    assert fullscreen_scale(1920, 1080, 960, 540) == 2
    assert fullscreen_scale(1280, 720, 960, 540) == 1
    assert fullscreen_scale(3840, 2160, 320, 240) == 9
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=960, height=540)
    monkeypatch.setenv("ORVYX_WINDOW_SCALE", "1")
    vu = {}

    def plein_ecran(engine):                    # sans écran : on simule le plein écran
        engine.window.set_size(3440, 1440)
        engine.window._fullscreen = True

    def mesurer(engine):
        vu["echelle"], vu["vue"] = engine.window.game_scale, engine.view_size
        engine.input.on_mouse_motion(1000, 1000, 0, 0)               # pixels de l'écran
        vu["souris"] = engine.input._mouse_in
        vu["camera"] = engine.render._camera.logical_size
    try:
        capture.capture(root, tmp_path / "plein.png", 0.3,
                        actions={0.1: plein_ecran, 0.2: mesurer}, headless=True)
    except RuntimeError as e:
        pytest.skip(str(e))
    assert vu["echelle"] == 2 and vu["vue"] == (1720.0, 720.0) == vu["camera"]
    assert vu["souris"] == (500.0, 220.0)


def test_la_souris_n_est_pas_prise_par_les_stylets():
    """pyglet 3.0.dev13 sous X11 : demander les stylets en XInput2 coupait la
    souris ordinaire. La fenêtre du jeu ne les demande pas."""
    import pyglet

    from orvyx.runtime.window import GameWindow
    assert "_enable_xinput2" in vars(GameWindow)
    assert GameWindow._enable_xinput2(object.__new__(GameWindow)) is None
    assert pyglet.version.startswith("3.")
