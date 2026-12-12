"""Sprint 12, ticket 12.0 : déplacement de plateforme (gravité, saut, sol)."""

import json

import pytest
from pyglet.window import key

from orvyx.core import controls
from orvyx.core import project as core_project
from orvyx.core.scene import EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers import entities as entities_module
from orvyx.runtime.project import Project

SOL = 200.0                    # haut du sol
POSE = SOL - 12.0              # y du héros posé (boîte de 24 de haut, centrée)
BORD = 160.0                   # fin de la corniche, à droite


def _carte(root):
    """Carte 320 × 240 : un sol à y 200, et une corniche à y 120 de x 0 à 160."""
    doc = TilemapDocument(20, 15)
    murs = doc.add_object_layer("Collisions")
    murs.add_object(TilemapObject(0, "Sol", "rect", 0, SOL, 320, 40))
    murs.add_object(TilemapObject(0, "Corniche", "rect", 0, 120, BORD, 8))
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / "test.tmj")


def _entite(nom, x, y, composants=None, tags=()):
    e = EntityData.create(nom, x, y)
    e.tags = list(tags)
    for type_id, props in (composants or {}).items():
        composant = e.get_component(type_id) or e.add_component(type_id)
        composant.props.update(props)
    return e


def _projet(tmp_path, *, x=240.0, y=POSE, air_jumps=0, pnj=False):
    root, _ = core_project.create_project("Plateforme", tmp_path, template="Empty",
                                          width=320, height=240, fps=60, gravity=True)
    _carte(root)
    scene = SceneDocument.blank("test", 320, 240)
    scene.add_entity(_entite("Carte", 0, 0, {"TilemapRenderer": {"asset": "maps/test.tmj"}}))
    scene.add_entity(_entite("Héros", x, y, {
        "BoxCollider": {"width": 16.0, "height": 24.0},
        "RigidBody": {"friction": 0.0},
        "PlayerController": {"speed": 100.0, "jump_height": 64.0, "air_jumps": air_jumps},
    }))
    if pnj:
        scene.add_entity(_entite("Ancien", x + 20, POSE, {"Dialogue": {"key": "salut"}},
                                 tags=["pnj"]))
        (root / "lang").mkdir(exist_ok=True)
        (root / "lang" / "en.json").write_text(
            json.dumps({"dialogues": {"salut": ["Bonjour !"]}}), encoding="utf-8")
    scene.save(root / core_project.MAIN_SCENE)
    return root


def _engine(root):
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _images(engine, n):
    for _ in range(n):
        engine.update(1 / 60)


def _heros(engine):
    return engine.entities.player


def _saut(engine, images_tenues):
    """Appuie sur Espace pendant ``images_tenues`` images ; rend le y le plus haut atteint."""
    heros = _heros(engine).entity
    haut = heros.y
    engine.input.on_key_press(key.SPACE, 0)
    for _ in range(images_tenues):
        engine.update(1 / 60)
        haut = min(haut, heros.y)
    engine.input.on_key_release(key.SPACE, 0)
    for _ in range(90):
        engine.update(1 / 60)
        haut = min(haut, heros.y)
    return haut


# --- sol et course ---------------------------------------------------------------

def test_le_heros_tombe_et_se_pose(tmp_path):
    engine = _engine(_projet(tmp_path, y=60.0))
    heros = _heros(engine)
    _images(engine, 60)
    assert heros.grounded
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)
    _images(engine, 30)
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)        # il ne s'enfonce pas


def test_les_fleches_ne_reglent_que_la_course(tmp_path):
    engine = _engine(_projet(tmp_path))
    heros = _heros(engine)
    _images(engine, 10)
    x0 = heros.entity.x
    engine.input.on_key_press(key.RIGHT, 0)
    _images(engine, 30)
    engine.input.on_key_release(key.RIGHT, 0)
    assert heros.entity.x - x0 == pytest.approx(50.0, abs=4.0)   # 100 px/s pendant 0,5 s
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)
    assert heros.facing == "right"
    engine.input.on_key_press(key.UP, 0)                          # haut ne fait pas voler
    _images(engine, 30)
    engine.input.on_key_release(key.UP, 0)
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)


# --- saut --------------------------------------------------------------------------

def test_le_saut_monte_a_la_hauteur_reglee(tmp_path):
    engine = _engine(_projet(tmp_path))
    _images(engine, 10)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    haut = _saut(engine, 60)
    assert POSE - haut == pytest.approx(64.0, rel=0.1)
    assert len(sauts) == 1
    assert _heros(engine).grounded                                 # retombé


def test_relacher_tot_ecourte_le_saut(tmp_path):
    engine = _engine(_projet(tmp_path))
    _images(engine, 10)
    haut = _saut(engine, 3)
    assert 8.0 < POSE - haut < 40.0


def test_pas_de_saut_en_l_air_sans_reglage(tmp_path):
    engine = _engine(_projet(tmp_path))
    _images(engine, 10)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.SPACE, 0)
    _images(engine, 20)
    engine.input.on_key_release(key.SPACE, 0)
    engine.input.on_key_press(key.SPACE, 0)                        # en pleine montée
    _images(engine, 5)
    engine.input.on_key_release(key.SPACE, 0)
    assert len(sauts) == 1


def test_double_saut(tmp_path):
    engine = _engine(_projet(tmp_path, air_jumps=1))
    _images(engine, 10)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    heros = _heros(engine).entity
    engine.input.on_key_press(key.SPACE, 0)
    _images(engine, 20)
    engine.input.on_key_release(key.SPACE, 0)
    engine.update(1 / 60)
    engine.input.on_key_press(key.SPACE, 0)
    haut = heros.y
    for _ in range(40):
        engine.update(1 / 60)
        haut = min(haut, heros.y)
    engine.input.on_key_release(key.SPACE, 0)
    assert len(sauts) == 2
    assert POSE - haut > 80.0                                      # plus haut qu'un saut


def _au_bord(tmp_path):
    """Héros posé sur la corniche, qui court vers la droite et va en tomber."""
    engine = _engine(_projet(tmp_path, x=BORD - 20, y=120 - 12.5))
    _images(engine, 10)
    heros = _heros(engine)
    assert heros.grounded
    engine.input.on_key_press(key.RIGHT, 0)
    while heros.entity.x - 8 < BORD + 1:                           # la boîte a quitté le bord
        engine.update(1 / 60)
    return engine, heros


def test_on_saute_encore_juste_apres_le_bord(tmp_path):
    engine, heros = _au_bord(tmp_path)
    engine.update(1 / 60)
    assert not heros.grounded
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.SPACE, 0)
    engine.update(1 / 60)
    assert len(sauts) == 1


def test_trop_tard_apres_le_bord(tmp_path):
    engine, heros = _au_bord(tmp_path)
    _images(engine, 20)                                            # 1/3 s plus tard
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.SPACE, 0)
    engine.update(1 / 60)
    assert sauts == []


def test_appuyer_juste_avant_d_atterrir(tmp_path):
    engine = _engine(_projet(tmp_path, y=POSE - 40))
    heros = _heros(engine)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    while heros.entity.y < POSE - 3:                               # presque au sol
        engine.update(1 / 60)
    engine.input.on_key_press(key.SPACE, 0)
    _images(engine, 12)
    assert len(sauts) == 1                                         # sauté à l'atterrissage


# --- une touche ne sert qu'une fois ----------------------------------------------------

def test_espace_parle_au_pnj_sans_sauter(tmp_path):
    root = _projet(tmp_path, pnj=True)
    engine = _engine(root)
    _images(engine, 10)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.SPACE, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(key.SPACE, 0)
    _images(engine, 5)
    assert engine.dialog.active
    assert sauts == []


def test_consume_efface_les_pressions_de_l_image(tmp_path):
    engine = _engine(_projet(tmp_path))
    engine.input.on_key_press(key.SPACE, 0)
    engine.input.update(1 / 60)
    assert engine.input.pressed("jump") and engine.input.pressed("confirm")
    engine.input.consume()
    assert not engine.input.pressed("jump")
    assert engine.input.is_down("jump")


def test_confirm_et_jump_partagent_espace():
    assert controls.compatible("confirm", "jump")
    assert not controls.compatible("attack", "jump")
    defaut = {n: controls.Control(name=n, **c) for n, c in controls.DEFAULT_CONTROLS.items()}
    assert controls.conflicts(defaut) == {}


# --- vue de dessus inchangée -----------------------------------------------------------

def test_sans_gravite_le_pilotage_reste_libre(tmp_path):
    root, _ = core_project.create_project("Dessus", tmp_path, template="Empty",
                                          width=320, height=240, fps=60, gravity=False)
    scene = SceneDocument.blank("test", 320, 240)
    scene.add_entity(_entite("Héros", 100, 100, {
        "BoxCollider": {"width": 16.0, "height": 24.0}, "RigidBody": {},
        "PlayerController": {"speed": 100.0}}))
    scene.save(root / core_project.MAIN_SCENE)
    engine = _engine(root)
    heros = _heros(engine)
    engine.input.on_key_press(key.UP, 0)
    _images(engine, 30)
    assert heros.entity.y < 70.0
    assert not engine.entities._platformer(heros)
    assert entities_module.COYOTE_TIME > 0


def test_espace_qui_ferme_la_pause_ne_fait_pas_sauter(tmp_path):
    engine = _engine(_projet(tmp_path))
    _images(engine, 10)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.P, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(key.P, 0)
    _images(engine, 3)
    assert engine.paused
    engine.input.on_key_press(key.SPACE, 0)                        # « Reprendre »
    _images(engine, 3)
    engine.input.on_key_release(key.SPACE, 0)
    _images(engine, 3)
    assert not engine.paused
    assert sauts == []


# --- ennemis soumis à la gravité ---------------------------------------------------------

def _ennemi(root, x, y, **brain):
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    scene.add_entity(_entite("Limace", x, y, {
        "BoxCollider": {"width": 16.0, "height": 12.0},
        "RigidBody": {"friction": 0.0},
        "Brain": {"speed": 40.0, **brain},
    }, tags=["ennemi"]))
    scene.save(root / core_project.MAIN_SCENE)


def _limace(engine):
    return next(a for a in engine.entities.actors if a.entity.name == "Limace").entity


def test_l_ennemi_tombe_et_reste_au_sol(tmp_path):
    root = _projet(tmp_path)
    _ennemi(root, 280, 100, behaviour="wander", radius=30.0)
    engine = _engine(root)
    _images(engine, 240)
    limace = _limace(engine)
    assert limace.y == pytest.approx(SOL - 6, abs=1.0)            # il ne vole pas vers son but
    assert engine.ai.brains[limace.uid].side


def test_aller_retour_sans_tomber_de_la_corniche(tmp_path):
    root = _projet(tmp_path)
    _ennemi(root, 100, 120 - 6.5, behaviour="pace")
    engine = _engine(root)
    limace = _limace(engine)
    xs = []
    for _ in range(600):                                           # 10 s : plusieurs allers-retours
        engine.update(1 / 60)
        xs.append(limace.x)
    assert limace.y == pytest.approx(120 - 6, abs=1.0)            # toujours sur la corniche
    assert max(xs) > BORD - 20 and max(xs) <= BORD + 2             # jusqu'au bord, pas au-delà
    assert min(xs) < 20                                            # et jusqu'au bord du monde


def test_sans_ledges_il_tombe_du_bord(tmp_path):
    root = _projet(tmp_path)
    _ennemi(root, 140, 120 - 6.5, behaviour="pace", ledges=False)
    engine = _engine(root)
    _images(engine, 120)
    assert _limace(engine).y == pytest.approx(SOL - 6, abs=1.0)   # tombé au sol


def test_aller_retour_en_vue_de_dessus(tmp_path):
    root, _ = core_project.create_project("Dessus", tmp_path, template="Empty",
                                          width=320, height=240, fps=60, gravity=False)
    _carte(root)
    scene = SceneDocument.blank("test", 320, 240)
    scene.add_entity(_entite("Carte", 0, 0, {"TilemapRenderer": {"asset": "maps/test.tmj"}}))
    scene.save(root / core_project.MAIN_SCENE)
    _ennemi(root, 200, 160, behaviour="pace")
    engine = _engine(root)
    limace = _limace(engine)
    xs = []
    for _ in range(900):
        engine.update(1 / 60)
        xs.append(limace.x)
    assert limace.y == pytest.approx(160, abs=0.5)
    assert max(xs) > 300 and min(xs) < 20                          # d'un bord du monde à l'autre


def test_poursuite_a_l_horizontale(tmp_path):
    root = _projet(tmp_path)
    _ennemi(root, 300, SOL - 6.5, behaviour="chase", calm="idle", sight=200.0, run_speed=60.0)
    engine = _engine(root)
    limace = _limace(engine)
    _images(engine, 60)
    assert limace.x < 290                                          # il vient vers le héros (x 240)
    assert limace.y == pytest.approx(SOL - 6, abs=1.0)
