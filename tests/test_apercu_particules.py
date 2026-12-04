"""Ticket 9.2 : aperçu des particules (fenêtre animée avec curseurs, réglages
appliqués en direct à la scène et annulables, même simulation que le moteur)."""

import random
import shutil
from pathlib import Path

import pytest
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core import particles as core
from orvyx.core.scene import ComponentData, EntityData, SceneDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _etat(particules, cx=0.0, cy=0.0):
    return [(round(p.x - cx, 6), round(p.y - cy, 6), p.vx, p.vy, p.life, p.age, p.effect)
            for p in particules]


def _seul(engine, emitter, seed=11):
    """Le ParticleManager avec ce seul émetteur, repartant de zéro."""
    manager = engine.particles
    manager.emitters[:] = [emitter]
    manager.particles.clear()
    emitter.restart()
    manager.rng.seed(seed)
    return manager


# --- simulation commune ---------------------------------------------------------------

def test_la_simulation_de_l_apercu_est_celle_du_moteur(tmp_path):
    feu = EntityData.create("Feu", 120, 90)
    feu.add_component("ParticleEmitter").props.update(
        effect="fire", width=10.0, speed=60.0, gravity=-20.0, mode="burst", burst=7,
        interval=0.3)
    engine = _engine(_projet(tmp_path, autres=[feu]))
    emitter = next(e for e in engine.particles.emitters
                   if e.entity is not None and e.entity.name == "Feu")
    assert (emitter.entity.x, emitter.entity.y) == (120, 90)
    manager = _seul(engine, emitter)
    sim = core.Simulation(core.emitter_from(feu.get_component("ParticleEmitter").props),
                          (120.0, 90.0, 10.0, 0.0), random.Random(11))
    for _ in range(90):
        manager.update(1 / 60)
        sim.update(1 / 60)
    assert manager.particles and _etat(manager.particles) == _etat(sim.particles)


def test_simulation_rafale_rejouer_et_prefill():
    sim = core.Simulation(core.emitter_from({"effect": "sparkles", "mode": "burst",
                                             "interval": 0}), (0, 0, 0, 0), random.Random(1))
    sim.update(0.01)
    assert len(sim.particles) == 30                    # la rafale de départ
    assert sim.burst() == 30 and sim.burst(5) == 5
    sim.restart()
    assert sim.particles == [] and sim.emitter.count(0.01) == 30
    neige = core.Simulation(core.emitter_from({"effect": "snow", "screen": True}),
                            core.screen_zone(160, 120, 320, 240), random.Random(1))
    neige.restart()                                    # « tout l'écran » : déjà en place
    assert len(neige.particles) == core.prefill_count(neige.emitter) == 420


def test_nouveaux_reglages_sans_relancer_les_rafales():
    sim = core.Simulation(core.emitter_from({"effect": "smoke", "mode": "burst", "burst": 4,
                                             "interval": 1.0}), (0, 0, 0, 0), random.Random(1))
    sim.update(0.5)
    sim.set_emitter(core.emitter_from({"effect": "smoke", "mode": "burst", "burst": 4,
                                       "interval": 1.0, "speed": 90}))
    sim.update(0.1)
    assert len(sim.particles) == 4                     # pas de nouvelle rafale de départ
    sim.update(0.9)                                    # 1 s après la première
    assert len(sim.particles) == 8


# --- fenêtre ------------------------------------------------------------------------

def _app():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    QApplication.instance() or QApplication([])
    return QApplication.instance() if isinstance(QApplication.instance(), OrvyxApp) else OrvyxApp([])


def _tab(app, scene):
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    tab = SceneEditorTab(app)
    tab._doc = scene
    tab._refresh_panels()
    return tab


def _ouvrir(tab, entite):
    """Ce que fait l'utilisateur : sélectionner l'entité, cliquer « Aperçu… »."""
    tab.on_entity_selected(entite.uid)
    section = next(s for s in tab._inspector._sections if s.type_id == "ParticleEmitter")
    section._btn_preview.click()
    dialog = tab._inspector.preview
    assert dialog is not None and dialog.isVisible()
    return section, dialog


def test_seuls_les_emetteurs_ont_un_bouton_d_apercu():
    app = _app()
    scene = SceneDocument.blank("t", 320, 240)
    e = EntityData.create("Coffre", 10, 10)
    e.add_component("Sprite")
    scene.add_entity(e)
    tab = _tab(app, scene)
    try:
        tab.on_entity_selected(e.uid)
        assert all(s._btn_preview is None for s in tab._inspector._sections)
        assert tab._inspector.open_preview() is None
    finally:
        tab.shutdown()
        tab.deleteLater()


def test_les_curseurs_reglent_la_scene_en_direct_et_s_annulent():
    app = _app()
    scene = SceneDocument.blank("t", 320, 240)
    feu = EntityData.create("Feu", 100, 100)
    feu.add_component("ParticleEmitter").props["effect"] = "fire"
    scene.add_entity(feu)
    tab = _tab(app, scene)
    try:
        section, dialog = _ouvrir(tab, feu)
        assert dialog.value("speed") == 35.0 and dialog.value("rate") == 40.0
        props = feu.get_component("ParticleEmitter").props
        for v in (40, 50, 60):                        # un glissement de curseur
            dialog._rows["speed"][1].setValue(v)
        assert props["speed"] == 60.0
        assert section._field_widgets["speed"].value() == 60.0           # l'inspecteur suit
        assert dialog.simulation.emitter.effect_data.speed_factor == pytest.approx(60 / 35)
        dialog.set_value("width", 24)
        dialog.set_value("gravity", -30)
        assert dialog.simulation.zone == (0.0, 0.0, 24.0, 0.0)
        assert "life" not in props                    # non touché : pas écrit

        tab.undo_edit()                               # gravité
        tab.undo_edit()                               # largeur
        props = tab._doc.find_entity(feu.uid).get_component("ParticleEmitter").props
        assert "gravity" not in props and props.get("width", 0.0) == 0.0
        dialog = tab._inspector.preview               # suit l'entité recréée
        assert dialog is not None and dialog.value("gravity") == 0.0 and dialog.value("speed") == 60
        tab.undo_edit()                               # tout le glissement d'un coup
        assert dialog.value("speed") == 35.0

        # Dans l'autre sens : l'inspecteur change l'effet, l'aperçu suit.
        section = next(s for s in tab._inspector._sections if s.type_id == "ParticleEmitter")
        combo = section._field_widgets["effect"]
        combo.setCurrentIndex(combo.findData("snow"))
        assert dialog.value("speed") == 19.0 and dialog.simulation.emitter.effect == "snow"
    finally:
        tab.shutdown()
        tab.deleteLater()


def test_pause_rejouer_rafale_et_fermeture():
    app = _app()
    scene = SceneDocument.blank("t", 320, 240)
    gerbe = EntityData.create("Gerbe", 100, 100)
    gerbe.add_component("ParticleEmitter").props["effect"] = "sparkles"
    scene.add_entity(gerbe)
    autre = EntityData.create("Autre", 10, 10)
    scene.add_entity(autre)
    tab = _tab(app, scene)
    try:
        _section, dialog = _ouvrir(tab, gerbe)
        dialog.advance(0.5)
        n = len(dialog.simulation.particles)
        assert n > 0
        dialog.btn_pause.click()
        assert dialog.paused
        dialog._tick()                                 # en pause : rien ne bouge
        assert len(dialog.simulation.particles) == n
        dialog.btn_burst.click()
        assert len(dialog.simulation.particles) == n + 30
        dialog.btn_restart.click()
        assert dialog.simulation.particles == []
        dialog.btn_pause.click()
        assert not dialog.paused
        tab.on_entity_selected(autre.uid)              # autre entité : l'aperçu se ferme
        assert tab._inspector.preview is None
        _section, dialog = _ouvrir(tab, gerbe)
        dialog.btn_close.click()
        assert tab._inspector.preview is None
    finally:
        tab.shutdown()
        tab.deleteLater()


def test_vue_du_jeu_pour_un_effet_tout_l_ecran(tmp_path):
    app = _app()
    scene = SceneDocument.blank("t", 320, 240)
    cam = EntityData.create("Caméra", 0, 0)
    cam.add_component("Camera").props.update(zoom=2.0, is_main=True)
    neige = EntityData.create("Météo", 0, 0)
    neige.add_component("ParticleEmitter").props.update(effect="snow", screen=True)
    scene.add_entity(cam)
    scene.add_entity(neige)
    tab = _tab(app, scene)
    try:
        w, h = tab.game_view_size()
        _section, dialog = _ouvrir(tab, neige)
        assert dialog.view_size == (w, h) and w == pytest.approx(h * 16 / 9)
        assert dialog.simulation.zone == core.screen_zone(w / 2, h / 2, w, h)
        assert not dialog._rows["width"][1].isEnabled()
    finally:
        tab.shutdown()
        tab.deleteLater()


# --- critère d'acceptation ----------------------------------------------------------

def test_demo_neige_reglee_dans_l_apercu_meme_rendu_en_jeu(tmp_path):
    """Régler la neige de la démo dans l'aperçu, fermer, lancer le jeu : même rendu."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    app = _app()
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    path = root / "scenes" / "village.scene"
    scene = SceneDocument.load(path)
    meteo = next(e for e in scene.all_entities() if e.name == "Météo")
    tab = _tab(app, scene)
    tab._set_asset_root(root)
    try:
        _section, dialog = _ouvrir(tab, meteo)
        for key, value in (("rate", 90), ("speed", 35), ("life", 4), ("size_start", 3),
                           ("size_end", 1.5), ("gravity", 10)):
            dialog.set_value(key, value)
        dialog.advance(1.0)
        apercu = dialog.simulation.emitter
        dialog.btn_close.click()
    finally:
        tab.shutdown()
        tab.deleteLater()
    scene.save(path)

    engine = _engine(root)
    engine.screens.reset()
    _tick(engine, 2)
    jeu = engine.weather.tracks[0].emitter
    assert jeu.screen and jeu.effect == "snow"
    assert jeu.effect_data == apercu.effect_data and jeu.rate == apercu.rate == 90
    assert jeu.effect_data.size == (3.0, 1.5) and jeu.effect_data.gravity == 10
    # Même suite de particules, à la position de la vue près.
    manager = _seul(engine, jeu)
    (cx, cy), (vw, vh) = engine.camera.view_position, engine.camera.view_size()
    sim = core.Simulation(core.emitter_from(meteo.get_component("ParticleEmitter").props),
                          core.screen_zone(vw / 2, vh / 2, vw, vh), random.Random(11))
    for _ in range(60):
        manager.update(1 / 60)
        sim.update(1 / 60)
    assert len(manager.particles) > 50
    assert _etat(manager.particles, cx, cy) == _etat(sim.particles, vw / 2, vh / 2)


def test_composant_sans_reglage_lu_par_l_apercu():
    comp = ComponentData.make("ParticleEmitter")
    from orvyx.editor.ui.tabs.scene_editor.particle_preview import _settings
    reglages = _settings(comp)
    assert reglages["effect"] == "smoke" and reglages["speed"] == core.settings_of("smoke")["speed"]
