"""Ticket 9.1 : particules réglables (vitesse, durée de vie, taille, couleurs,
gravité, dispersion, rafales), depuis l'inspecteur, sans changer les scènes d'avant."""

import math
import random
import shutil
from pathlib import Path

import pytest
from test_runtime_scripts import _engine, _projet, _tick

from orvyx.core import particles as core
from orvyx.core.scene import ComponentData, EntityData, SceneDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _simule(effet, props, n=40, seed=3):
    """Particules nées d'un émetteur ponctuel (``n`` tirages)."""
    emitter = core.emitter_from({"effect": effet, **props})
    rng = random.Random(seed)
    return [core.spawn(emitter.effect_data, rng, 100, 100, 0, 0, 0) for _ in range(n)]


def _etat(particules):
    return [(p.x, p.y, p.vx, p.vy, p.life, p.phase, p.size, p.color) for p in particules]


# --- l'effet tel quel ---------------------------------------------------------------

@pytest.mark.parametrize("effet", sorted(core.EFFECTS))
def test_les_reglages_de_l_effet_ne_changent_rien(effet):
    reglages = core.settings_of(effet)
    assert core.customize(effet, {}) is core.EFFECTS[effet]
    assert core.customize(effet, reglages) is core.EFFECTS[effet]
    assert _etat(_simule(effet, reglages)) == _etat(_simule(effet, {}))


def test_rendu_d_une_scene_d_avant_identique_au_tirage_d_origine():
    """Même suite de tirages que la simulation d'avant le ticket 9.1."""
    fx = core.EFFECTS["fire"]
    rng, ref = random.Random(7), random.Random(7)
    p = core.spawn(fx, rng, 10, 20, 4, 6, 0)
    x, y = 10 + ref.uniform(-2, 2), 20 + ref.uniform(-3, 3)
    vx, vy, life = ref.uniform(*fx.vx), ref.uniform(*fx.vy), ref.uniform(*fx.life)
    assert (p.x, p.y, p.vx, p.vy, p.life, p.phase) == (x, y, vx, vy, life,
                                                         ref.uniform(0, math.tau))


def test_valeurs_de_l_effet():
    feu = core.settings_of("feu")
    assert feu["speed"] == 35.0 and feu["direction"] == 90.0 and feu["spread"] == 35.5
    assert feu["life"] == 0.65 and (feu["size_start"], feu["size_end"]) == (3.0, 1.0)
    assert (feu["color_start"], feu["color_end"]) == ("#fff096", "#c82814")
    assert core.settings_of("neige")["direction"] == -90.0                    # vers le bas
    assert core.settings_of("étincelles")["spread"] == 360.0


# --- chaque réglage -----------------------------------------------------------------

def test_vitesse_direction_et_dispersion():
    base = _simule("fire", {})
    vite = _simule("fire", {"speed": 70})
    assert all(math.hypot(b.vx, b.vy) * 2 == pytest.approx(math.hypot(v.vx, v.vy))
               for b, v in zip(base, vite))
    droite = _simule("fire", {"direction": 0})
    assert all(p.vx > 20 and abs(p.vy) < 20 for p in droite)
    serre = _simule("fire", {"spread": 0})
    assert all(p.vx == pytest.approx(0, abs=1e-9) and p.vy < 0 for p in serre)
    large = _simule("fire", {"spread": 180})
    assert any(p.vx > 20 for p in large) and any(p.vx < -20 for p in large)


def test_duree_de_vie_taille_couleurs_gravite():
    fx = core.customize("fire", {"life": 1.3, "size_start": 6, "size_end": 2,
                                 "color_start": "#3070ff", "color_end": "#001060",
                                 "gravity": -40})
    assert fx.life == pytest.approx((0.8, 1.8)) and fx.size == (6, 2) and fx.gravity == -40
    assert fx.colors[0] == (48, 112, 255, 255) and fx.colors[-1] == (0, 16, 96, 0)
    assert [c[3] for c in fx.colors] == [c[3] for c in core.EFFECTS["fire"].colors]   # fondu gardé
    assert core.customize("fire", {"color_start": "#FFF096"}) is core.EFFECTS["fire"]  # casse ignorée


def test_emission_continue_et_en_rafales():
    continu = core.emitter_from({"effect": "fire", "rate": 10})
    assert sum(continu.count(0.1) for _ in range(10)) == 10
    rafales = core.emitter_from({"effect": "fire", "mode": "burst", "burst": 12, "interval": 0.5})
    assert [rafales.count(0.25) for _ in range(5)] == [12, 0, 12, 0, 12]
    une_fois = core.emitter_from({"effect": "sparkles", "mode": "burst", "interval": 0})
    assert [une_fois.count(1.0) for _ in range(3)] == [30, 0, 0]       # rafale de l'effet
    une_fois.restart()
    assert une_fois.count(0.1) == 30


# --- composant ----------------------------------------------------------------------

def test_le_composant_lit_les_reglages_de_son_effet():
    comp = ComponentData.make("ParticleEmitter")
    assert "speed" not in comp.props and "rate" not in comp.props        # rien d'écrit d'avance
    assert comp.default_value("speed") == core.settings_of("smoke")["speed"]
    comp.props.update(effect="fire", speed=80.0, color_start="#3070ff")
    assert comp.default_value("color_end") == "#c82814"
    assert comp.default_value("width") == 0.0
    assert set(comp.reset_linked("effect")) == set(core.SETTING_KEYS)
    assert comp.props == {"effect": "fire", "width": 0.0, "height": 0.0, "screen": False}
    assert comp.reset_linked("width") == []


# --- moteur -------------------------------------------------------------------------

def test_le_moteur_emet_avec_les_reglages(tmp_path):
    feu = EntityData.create("Feu bleu", 200, 150)
    feu.add_component("ParticleEmitter").props.update(
        effect="fire", color_start="#3070ff", color_end="#001060", speed=70.0, life=1.3)
    rafale = EntityData.create("Gerbe", 60, 60)
    rafale.add_component("ParticleEmitter").props.update(
        effect="sparkles", mode="burst", burst=12, interval=0.5)
    engine = _engine(_projet(tmp_path, autres=[feu, rafale]))
    _tick(engine, 60)
    bleues = [p for p in engine.particles.particles if p.effect.colors[0][:3] == (48, 112, 255)]
    assert bleues and all(p.effect.speed_factor == 2.0 for p in bleues)
    assert min(p.y for p in bleues) < 150 - 60                      # plus haut que le feu normal
    gerbes = [p for p in engine.particles.particles if p.effect.burst == 12]
    assert 12 <= len(gerbes) <= 36


def test_la_meteo_garde_ses_reglages(tmp_path):
    neige = EntityData.create("Météo")
    neige.add_component("ParticleEmitter").props.update(
        effect="snow", screen=True, color_start="#ff0000", color_end="#ff0000", size_start=4.0)
    engine = _engine(_projet(tmp_path, autres=[neige]))
    flocons = [p for p in engine.particles.particles if p.effect.sway == 10.0]
    assert len(flocons) > 200
    assert all(p.effect.colors[1][:3] == (255, 0, 0) and p.effect.size[0] == 4 for p in flocons)


# --- inspecteur et critère d'acceptation --------------------------------------------

def _tab(app, scene):
    from orvyx.editor.ui.tabs.scene_editor.scene_editor_tab import SceneEditorTab
    tab = SceneEditorTab(app)
    tab._doc = scene
    tab._refresh_panels()
    return tab


def _regler_un_feu_bleu(tab, entite):
    """Ce que fait l'utilisateur : effet Feu, couleurs bleues, plus rapide et plus long."""
    tab.on_entity_selected(entite.uid)
    actions = tab._inspector.component_actions(tab._inspector.add_component_menu())
    actions["ParticleEmitter"].trigger()
    section = tab._inspector._sections[-1]
    champs = section._field_widgets
    champs["effect"].setCurrentIndex(champs["effect"].findData("fire"))
    assert champs["speed"].value() == 35.0 and champs["color_end"].hex_value == "#c82814"
    champs["color_start"].color_changed.emit("#3070ff")
    champs["color_end"].color_changed.emit("#001060")
    champs["speed"].setValue(70.0)
    champs["life"].setValue(1.3)
    return section


def test_l_inspecteur_remplit_les_reglages_de_l_effet(tmp_path):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    QApplication.instance() or QApplication([])
    app = QApplication.instance() if isinstance(QApplication.instance(), OrvyxApp) else OrvyxApp([])
    scene = SceneDocument.blank("test", 320, 240)
    feu = EntityData.create("Feu", 100, 100)
    scene.add_entity(feu)
    tab = _tab(app, scene)
    try:
        section = _regler_un_feu_bleu(tab, feu)
        props = feu.get_component("ParticleEmitter").props
        assert props["speed"] == 70.0 and props["color_start"] == "#3070ff"
        assert "gravity" not in props                       # non touché : pas écrit
        combo = section._field_widgets["effect"]
        combo.setCurrentIndex(combo.findData("snow"))       # autre effet : ses réglages
        assert "speed" not in props and section._field_widgets["speed"].value() == 19.0
        assert section._field_widgets["color_start"].hex_value == "#ffffff"
        tab.undo_edit()
        assert feu.get_component("ParticleEmitter") is not None
    finally:
        tab.shutdown()
        tab.deleteLater()


def test_demo_un_feu_bleu_plus_haut_regle_dans_l_inspecteur(tmp_path):
    """Critère d'acceptation : un feu bleu plus haut dans la démo, sans code."""
    pytest.importorskip("PySide6")
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    QApplication.instance() or QApplication([])
    app = QApplication.instance() if isinstance(QApplication.instance(), OrvyxApp) else OrvyxApp([])
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    path = root / "scenes" / "village.scene"
    scene = SceneDocument.load(path)
    for e in [e for e in scene.entities if e.name in ("Feu bleu", "Feu normal")]:
        scene.entities.remove(e)
    bleu, normal = EntityData.create("Feu bleu", 240, 260), EntityData.create("Feu normal", 300, 260)
    normal.add_component("ParticleEmitter").props["effect"] = "fire"
    scene.add_entity(bleu)
    scene.add_entity(normal)
    tab = _tab(app, scene)
    try:
        _regler_un_feu_bleu(tab, bleu)
    finally:
        tab.shutdown()
        tab.deleteLater()
    scene.save(path)

    engine = _engine(root)
    engine.screens.reset()
    _tick(engine, 120)
    particules = engine.particles.particles
    bleues = [p for p in particules if p.effect.colors[0][:3] == (48, 112, 255)]
    normales = [p for p in particules if p.effect is core.EFFECTS["fire"]]
    assert bleues and normales
    hauteur = lambda ps, y0: y0 - min(p.y for p in ps)            # noqa: E731
    assert hauteur(bleues, 260) > 2 * hauteur(normales, 260)
