"""Caméra : amorti et secousses (Sprint 10, ticket 10.12) : suivi amorti,
zone morte, limites de la carte, recalage au changement de scène, action
camera_shake et secousse quand le joueur est touché."""

import json
import math
import shutil
from pathlib import Path

import pytest
from test_degats_contact import _fin_du_fondu

from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.camera import DEFAULT_SHAKE, HIT_SHAKE_TIME
from orvyx.runtime.project import Project

DEMO = Path.home() / "Bureau" / "demo_rpg"

#: Carte de 60 × 40 tuiles de 16 px (960 × 640), vue de 320 × 240.
CARTE = (960, 640)


def _projet(tmp_path, camera=None, heros=(480, 320)):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    for nom in ("village", "maison"):
        carte = TilemapDocument(60, 40)
        events = carte.add_object_layer("Événements")
        events.add_object(TilemapObject(0, "Arrivée", "point", 900, 600))
        (root / "maps").mkdir(exist_ok=True)
        carte.save(root / "maps" / f"{nom}.tmj")
        scene = SceneDocument.blank(nom, *CARTE)
        entite = EntityData.create("Carte")
        entite.add_component("TilemapRenderer").props["asset"] = f"maps/{nom}.tmj"
        scene.add_entity(entite)
        h = EntityData.create("Héros", *heros)
        h.tags = ["joueur"]
        h.add_component("PlayerController").props["speed"] = 60.0
        h.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
        h.add_component("BoxCollider").props.update(width=10.0, height=6.0)
        h.add_component("Health").props.update(maximum=10, current=10)
        cam = EntityData.create("Caméra", *heros)
        props = cam.add_component("Camera").props
        props["is_main"] = True
        if camera is not None:
            props.update(camera)
        h.children.append(cam)
        scene.add_entity(h)
        loup = EntityData.create("Loup", 100, 100)
        loup.add_component("Health").props.update(maximum=3, current=3)
        scene.add_entity(loup)
        scene.save(root / "scenes" / f"{nom}.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene", "scenes/maison.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.update(1 / 60)
    return engine


def _heros(engine):
    return engine.entities.player.entity


def _deplacer(engine, x, y):
    """Téléporte le héros (et la caméra, son enfant)."""
    heros = _heros(engine)
    dx, dy = x - heros.x, y - heros.y
    for e in (heros, *heros.children):
        e.x += dx
        e.y += dy
    engine.physics.body_of(heros).body.position = (x, y)


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


# ── Composant ───────────────────────────────────────────────────────────────

def test_reglages_du_composant():
    props = ComponentData.make("Camera").props
    assert props["smoothing"] == 0.15 and props["hit_shake"] == 3.0
    assert props["dead_zone_width"] == props["dead_zone_height"] == 0.0


def test_reglages_lus_et_anciennes_scenes(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0.5, "dead_zone_width": 40,
                                        "dead_zone_height": "x", "hit_shake": 0}))
    cam = engine.camera
    assert cam.smoothing == 0.5 and cam.dead_zone == (40.0, 0.0) and cam.hit_shake == 0.0
    engine = _engine(_projet(tmp_path / "b"))                       # sans ces réglages : défauts
    assert engine.camera.smoothing == 0.15 and engine.camera.hit_shake == 3.0


# ── Suivi ───────────────────────────────────────────────────────────────────

def test_suivi_amorti(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0.2}))
    cam = engine.camera
    assert cam.position == pytest.approx((480, 320))
    _deplacer(engine, 580, 320)                                     # 100 px d'un coup
    _tick(engine, 0.2)
    assert cam.position[0] == pytest.approx(480 + 100 * (1 - math.exp(-1)), abs=1.0)  # ~63 %
    _tick(engine, 1.5)
    assert cam.position == pytest.approx((580, 320), abs=0.1)


def test_l_amorti_ne_depend_pas_du_nombre_d_images(tmp_path):
    positions = []
    for i, pas in enumerate((1 / 30, 1 / 120)):
        engine = _engine(_projet(tmp_path / str(i), {"smoothing": 0.2}))
        _deplacer(engine, 580, 320)
        for _ in range(round(0.3 / pas)):
            engine.update(pas)
        positions.append(engine.camera.position[0])
    assert positions[0] == pytest.approx(positions[1], abs=0.5)


def test_sans_amorti_la_vue_colle_a_la_cible(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0}))
    _deplacer(engine, 600, 400)
    engine.update(1 / 60)
    assert engine.camera.position == pytest.approx((600, 400))


def test_zone_morte(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0, "dead_zone_width": 64,
                                        "dead_zone_height": 32}))
    cam = engine.camera
    _deplacer(engine, 500, 330)                                     # dans la zone : rien
    engine.update(1 / 60)
    assert cam.position == pytest.approx((480, 320))
    _deplacer(engine, 560, 320)                                     # au-delà : la vue suit, au bord
    engine.update(1 / 60)
    assert cam.position == pytest.approx((560 - 32, 320))
    _deplacer(engine, 560, 250)
    engine.update(1 / 60)
    assert cam.position == pytest.approx((528, 250 + 16))


def test_limites_de_la_carte_sans_retard_au_bord(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0.3}))
    cam = engine.camera
    _deplacer(engine, 20, 20)                                       # coin haut-gauche
    _tick(engine, 3)
    assert cam.position == pytest.approx((160, 120), abs=0.1)       # gardée dans la carte
    assert cam.view_position == pytest.approx((160, 120), abs=0.1)
    _deplacer(engine, 200, 20)                                      # revient vers le centre
    engine.update(1 / 60)
    assert cam.position[0] > 160                                    # repart tout de suite


def test_recalage_a_l_arrivee_par_une_porte(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 1.0}))
    engine.level.goto("scenes/maison.scene", "Arrivée")
    _fin_du_fondu(engine)
    attendu = engine.camera._clamped((900, 600))
    assert engine.camera.position == pytest.approx(attendu)          # pas de glissement


def test_recalage_a_la_reprise(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 1.0}))
    _deplacer(engine, 700, 500)
    _tick(engine, 0.1)
    assert engine.saves.save()
    _deplacer(engine, 480, 320)
    _tick(engine, 10)
    assert engine.screens.continue_game()
    _fin_du_fondu(engine)
    assert engine.camera.position == pytest.approx((700, 500), abs=0.5)


# ── Secousses ───────────────────────────────────────────────────────────────

def test_action_camera_shake(tmp_path):
    assert fmt.validate([{"action": "camera_shake"},
                         {"action": "camera_shake", "intensity": 8, "duration": 0.5}]) == []
    engine = _engine(_projet(tmp_path, {"smoothing": 0}))
    cam = engine.camera
    assert engine.actions.run({"action": "camera_shake"})
    assert cam.shaking and cam._shake_intensity == DEFAULT_SHAKE[0]
    assert cam._shake_left == pytest.approx(DEFAULT_SHAKE[1])
    _tick(engine, DEFAULT_SHAKE[1] + 0.05)
    assert not cam.shaking
    assert engine.actions.run({"action": "camera_shake", "intensity": 8, "duration": 0.5})
    assert cam._shake_intensity == 8 and cam._shake_left == pytest.approx(0.5)


def test_secousse_quand_le_joueur_est_touche(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0, "hit_shake": 5}))
    cam = engine.camera
    engine.health.hit(_entite(engine, "Loup"), 1)                   # un ennemi : rien
    assert not cam.shaking
    engine.health.hit(_heros(engine), 1)
    assert cam.shaking and cam._shake_intensity == 5
    assert cam._shake_left == pytest.approx(HIT_SHAKE_TIME)
    engine = _engine(_projet(tmp_path / "b", {"hit_shake": 0}))
    engine.health.hit(_heros(engine), 1)
    assert not engine.camera.shaking


def test_la_secousse_respecte_les_limites(tmp_path):
    engine = _engine(_projet(tmp_path, {"smoothing": 0}))
    cam = engine.camera
    _deplacer(engine, 10, 10)
    engine.update(1 / 60)
    cam.random.seed(2)
    cam.shake(30, 1.0)
    vw, vh = cam.view_size()
    for _ in range(20):
        engine.update(1 / 60)
        x, y = cam.view_position
        assert x - vw / 2 >= -1e-6 and y - vh / 2 >= -1e-6           # jamais hors de la carte
    cam.bounds = (0, 0, 100, 100)                                   # carte plus petite que la vue
    seen = set()
    for _ in range(10):
        engine.update(1 / 60)
        seen.add(cam.view_position)
    assert len(seen) > 1                                            # la secousse reste visible


def test_la_secousse_s_arrete_au_changement_de_scene(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.camera.shake(10, 5.0)
    engine.level.change("scenes/maison.scene")
    assert not engine.camera.shaking


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_suit_en_douceur_et_tremble_quand_le_loup_mord(tmp_path):
    """Critère : dans la démo, la caméra suit le héros en douceur et tremble
    brièvement quand le loup le touche."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from pyglet.window import key
    from test_degats_contact import _aller
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.2)
    cam, heros = engine.camera, _heros(engine)
    assert cam.smoothing > 0                                        # défaut du composant

    # En douceur : la vue avance sans à-coup, un peu derrière le héros.
    _aller(engine, heros, 250, 224)                                 # sur le chemin, loin des bords
    engine.update(1 / 60)
    cam.snap()
    engine.input.on_key_press(key.RIGHT, 0)
    xs = []
    for _ in range(60):
        engine.update(1 / 60)
        xs.append(cam.view_position[0])
    engine.input.on_key_release(key.RIGHT, 0)
    pas = [b - a for a, b in zip(xs, xs[1:])]
    assert all(p >= -1e-6 for p in pas) and max(pas) < 2.0          # jamais de saut
    assert pas[0] < pas[-1]                                         # elle accélère, amortie

    # Le loup le mord : la vue tremble, brièvement.
    loup = _entite(engine, "Loup")
    _aller(engine, heros, loup.x - 30, loup.y)
    _tick(engine, 0.3)
    for _ in range(6 * 60):
        engine.update(1 / 60)
        if cam.shaking:
            break
    assert cam.shaking and engine.health.health(heros)[0] < engine.health.health(heros)[1]
    _aller(engine, heros, 250, 224)                                 # loin du loup
    _tick(engine, HIT_SHAKE_TIME + 0.05)
    assert not cam.shaking                                          # brièvement
