"""Ticket 9.5 : IA — composant ``Brain`` et ses comportements prêts (immobile,
errance, patrouille, poursuite, fuite, retour au poste), murs évités."""

import json
import math
import shutil
from pathlib import Path

import pytest

from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import roles
from orvyx.runtime.engine import Engine
from orvyx.runtime.project import Project
from orvyx.runtime.tree import translate

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _heros(x, y):
    heros = EntityData.create("Héros", x, y)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController").props["speed"] = 60.0
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    return heros


def _bete(nom, x, y, **brain):
    bete = EntityData.create(nom, x, y)
    bete.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    bete.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    bete.add_component("Brain").props.update(brain)
    return bete


def _projet(tmp_path, betes, heros=(20, 20), mur=None):
    """Monde de 320 × 240, un héros, des bêtes ; ``mur`` : (x, y, l, h) bloquant."""
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    carte = TilemapDocument(20, 15)
    events = carte.add_object_layer("Événements")
    events.add_object(TilemapObject(0, "Pré", "rect", 200, 150, 60, 40))
    for i, (x, y) in enumerate(((40, 200), (120, 200), (120, 150)), 1):
        events.add_object(TilemapObject(0, f"Ronde {i}", "point", x, y))
    if mur is not None:
        carte.add_object_layer("Collisions").add_object(TilemapObject(0, "Mur", "rect", *mur))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("village", 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    scene.add_entity(_heros(*heros))
    for bete in betes:
        scene.add_entity(bete)
    scene.save(root / "scenes" / "village.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root, seed=3):
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(seed)
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


def _aller(engine, entite, x, y):
    translate(entite, x - entite.x, y - entite.y)
    body = engine.physics.body_of(entite)
    if body is not None:
        body.body.position = (x, y)


def _distance(a, b):
    return math.hypot(a.x - b.x, a.y - b.y)


# --- composant ----------------------------------------------------------------------

def test_le_composant_brain():
    comp = ComponentData.make("Brain")
    assert comp.props["behaviour"] == "wander" and comp.props["sight"] == 80.0
    choix = [c for c, _ in next(f for f in comp.editor_fields if f["key"] == "behaviour")["choices"]]
    assert choix == ["idle", "wander", "patrol", "pace", "chase", "flee", "return"]
    bete = EntityData.create("Loup")
    bete.add_component("Brain")
    assert roles.is_actor(bete) and roles.kind(bete) == "npc"
    bete.tags = ["ennemi"]
    assert roles.kind(bete) == "enemy"


# --- comportements --------------------------------------------------------------------

def test_immobile(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Statue", 100, 100, behaviour="idle")]))
    _tick(engine, 2)
    statue = _entite(engine, "Statue")
    assert (statue.x, statue.y) == pytest.approx((100, 100), abs=0.01)


def test_errance_dans_une_zone_de_la_carte(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Mouton", 230, 170, behaviour="wander",
                                              zone="Pré", pause=0.3, speed=40)]))
    mouton = _entite(engine, "Mouton")
    vus = set()
    for _ in range(30):
        _tick(engine, 0.5)
        assert 196 <= mouton.x <= 264 and 146 <= mouton.y <= 194
        vus.add((round(mouton.x / 10), round(mouton.y / 10)))
    assert len(vus) > 6                                      # il bouge, partout dans le pré


def test_errance_autour_du_poste(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Poule", 100, 100, behaviour="wander", radius=30,
                                              pause=0.2)]))
    poule = _entite(engine, "Poule")
    loin = 0.0
    for _ in range(40):
        _tick(engine, 0.25)
        loin = max(loin, math.hypot(poule.x - 100, poule.y - 100))
    assert 10 < loin <= 34


def test_patrouille_sur_des_points_de_la_carte(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Garde", 40, 200, behaviour="patrol",
                                              path="Ronde", pause=0.2, speed=60)]))
    garde = _entite(engine, "Garde")
    brain = engine.ai.brain(garde)
    assert brain.path == [(40, 200), (120, 200), (120, 150)]
    passages = []
    for _ in range(120):
        _tick(engine, 0.1)
        for i, point in enumerate(brain.path):
            if math.hypot(garde.x - point[0], garde.y - point[1]) < 6 and \
                    (not passages or passages[-1] != i):
                passages.append(i)
    assert passages[:5] == [0, 1, 2, 0, 1]                    # la ronde recommence


def test_poursuite_et_abandon(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Loup", 200, 120, behaviour="chase", calm="idle",
                                              sight=60, give_up=110, run_speed=50)],
                             heros=(40, 40)))
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    modes = []
    engine.events.subscribe("ai.mode", lambda e, m: modes.append(m))
    _tick(engine, 1)
    assert engine.ai.brain(loup).mode == "calm" and (loup.x, loup.y) == pytest.approx((200, 120))
    _aller(engine, heros, 160, 120)                           # à portée de vue
    _tick(engine, 1.5)
    assert modes == ["chase"] and _distance(loup, heros) < 20  # rattrapé
    _aller(engine, heros, 20, 20)                             # loin : il abandonne
    _tick(engine, 0.5)
    assert modes == ["chase", "calm"]


def test_le_joueur_derriere_un_mur_n_est_pas_vu(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Loup", 200, 120, behaviour="chase", calm="idle",
                                              sight=80)],
                             heros=(140, 120), mur=(160, 80, 16, 80)))
    _tick(engine, 1)
    loup = _entite(engine, "Loup")
    assert engine.ai.brain(loup).mode == "calm"
    assert not engine.ai.sees_player(engine.ai.brain(loup))


def test_les_murs_sont_contournes(tmp_path):
    """Poursuite à travers un mur : le loup le contourne au lieu de s'y coller."""
    engine = _engine(_projet(tmp_path, [_bete("Loup", 220, 120, behaviour="chase", calm="idle",
                                              sight=300, give_up=400, run_speed=60)],
                             heros=(100, 120), mur=(150, 100, 16, 40)))
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    engine.ai.brain(loup).mode = "chase"                    # il sait où est le héros
    _tick(engine, 6)
    assert _distance(loup, heros) < 20


def test_fuite(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Lapin", 160, 120, behaviour="flee", calm="idle",
                                              sight=60, give_up=120, run_speed=60)],
                             heros=(20, 20)))
    lapin, heros = _entite(engine, "Lapin"), _entite(engine, "Héros")
    _aller(engine, heros, 120, 120)
    _tick(engine, 0.1)
    assert engine.ai.brain(lapin).mode == "flee"
    _tick(engine, 2)
    assert _distance(lapin, heros) > 100 and lapin.x > 200


def test_retour_au_poste(tmp_path):
    engine = _engine(_projet(tmp_path, [_bete("Chien", 100, 100, behaviour="return")]))
    chien = _entite(engine, "Chien")
    _aller(engine, chien, 160, 140)
    _tick(engine, 4)
    assert (chien.x, chien.y) == pytest.approx((100, 100), abs=4.5)


def test_s_arrete_pendant_un_dialogue_avec_lui(tmp_path):
    bete = _bete("Marcheur", 100, 100, behaviour="wander", radius=40, pause=0, speed=40)
    engine = _engine(_projet(tmp_path, [bete]))
    marcheur = _entite(engine, "Marcheur")
    engine.dialog.say("Bonjour", entity=marcheur)
    _tick(engine, 0.2)
    x, y = marcheur.x, marcheur.y
    _tick(engine, 1)
    assert (marcheur.x, marcheur.y) == pytest.approx((x, y), abs=0.5)


# --- critère d'acceptation ----------------------------------------------------------

def test_demo_le_loup_erre_poursuit_et_abandonne(tmp_path):
    """Un loup dans la forêt de la démo erre, poursuit le héros quand il
    approche, abandonne au-delà d'une distance."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = _engine(root)
    engine.screens.reset()
    loup, heros = _entite(engine, "Loup"), _entite(engine, "Héros")
    brain = engine.ai.brain(loup)
    assert brain.behaviour == "chase" and brain.calm == "wander" and brain.zone is not None

    # Il erre dans sa tanière, sans voir le héros resté au village.
    positions = set()
    for _ in range(20):
        _tick(engine, 0.5)
        assert 548 <= loup.x <= 628 and 244 <= loup.y <= 340
        positions.add((round(loup.x / 8), round(loup.y / 8)))
    assert len(positions) > 4 and brain.mode == "calm"

    # Le héros approche : il le poursuit.
    _aller(engine, heros, loup.x - 50, loup.y)
    _tick(engine, 0.2)
    assert brain.mode == "chase"
    _tick(engine, 1.5)
    assert _distance(loup, heros) < 24

    # Le héros s'enfuit loin, au-delà de la distance d'abandon : il abandonne.
    _aller(engine, heros, 300, 200)
    _tick(engine, 0.2)
    assert brain.mode == "calm"
