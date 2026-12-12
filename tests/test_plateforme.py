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


def _carte(root, objets=(), chemins=()):
    """Carte 320 × 240 : un sol à y 200, et une corniche à y 120 de x 0 à 160 ;
    ``objets`` : murs en plus, ``chemins`` : objets d'un calque de chemins."""
    doc = TilemapDocument(20, 15)
    murs = doc.add_object_layer("Collisions")
    murs.add_object(TilemapObject(0, "Sol", "rect", 0, SOL, 320, 40))
    murs.add_object(TilemapObject(0, "Corniche", "rect", 0, 120, BORD, 8))
    for obj in objets:
        murs.add_object(obj)
    if chemins:
        calque = doc.add_object_layer("Chemins")
        for obj in chemins:
            calque.add_object(obj)
    (root / "maps").mkdir(exist_ok=True)
    doc.save(root / "maps" / "test.tmj")


def _entite(nom, x, y, composants=None, tags=()):
    e = EntityData.create(nom, x, y)
    e.tags = list(tags)
    for type_id, props in (composants or {}).items():
        composant = e.get_component(type_id) or e.add_component(type_id)
        composant.props.update(props)
    return e


def _projet(tmp_path, *, x=240.0, y=POSE, air_jumps=0, pnj=False, objets=(), chemins=(),
            entites=(), vie=None):
    root, _ = core_project.create_project("Plateforme", tmp_path, template="Empty",
                                          width=320, height=240, fps=60, gravity=True)
    _carte(root, objets, chemins)
    scene = SceneDocument.blank("test", 320, 240)
    for entite in entites:
        scene.add_entity(entite)
    scene.add_entity(_entite("Carte", 0, 0, {"TilemapRenderer": {"asset": "maps/test.tmj"}}))
    scene.add_entity(_entite("Héros", x, y, {
        "BoxCollider": {"width": 16.0, "height": 24.0},
        "RigidBody": {"friction": 0.0},
        "PlayerController": {"speed": 100.0, "jump_height": 64.0, "air_jumps": air_jumps},
        **({"Health": {"maximum": 5, "current": vie, "invulnerable": 0.5}} if vie else {}),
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


# --- plateformes traversables -------------------------------------------------------------

PASSERELLE = 150.0             # haut de la plateforme traversable


def _passerelle():
    return TilemapObject(0, "Passerelle", "rect", 200, PASSERELLE, 100, 6,
                         properties={"traversable": True})


def test_on_saute_a_travers_et_on_s_y_pose(tmp_path):
    engine = _engine(_projet(tmp_path, objets=[_passerelle()]))
    _images(engine, 10)
    heros = _heros(engine)
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)           # sous la passerelle
    _saut(engine, 60)
    assert heros.grounded
    assert heros.entity.y == pytest.approx(PASSERELLE - 12, abs=1.0)  # posé dessus


def test_bas_et_saut_pour_descendre(tmp_path):
    engine = _engine(_projet(tmp_path, y=PASSERELLE - 13, objets=[_passerelle()]))
    _images(engine, 20)
    heros = _heros(engine)
    assert heros.entity.y == pytest.approx(PASSERELLE - 12, abs=1.0)
    sauts = []
    engine.events.subscribe("entity.jumped", sauts.append)
    engine.input.on_key_press(key.DOWN, 0)
    engine.input.on_key_press(key.SPACE, 0)
    _images(engine, 5)
    engine.input.on_key_release(key.SPACE, 0)
    engine.input.on_key_release(key.DOWN, 0)
    _images(engine, 60)
    assert sauts == []
    assert heros.entity.y == pytest.approx(POSE, abs=1.0)           # redescendu au sol


def test_un_mur_ordinaire_ne_se_traverse_pas(tmp_path):
    mur = TilemapObject(0, "Dalle", "rect", 200, PASSERELLE, 100, 6)
    engine = _engine(_projet(tmp_path, objets=[mur]))
    _images(engine, 10)
    haut = _saut(engine, 60)
    assert haut >= PASSERELLE + 6 + 12 - 2                          # la tête bute dessous


def test_les_contacts_traversables_sont_publies(tmp_path):
    engine = _engine(_projet(tmp_path, y=PASSERELLE - 20, objets=[_passerelle()]))
    debuts = []
    engine.events.subscribe("collision.begin", lambda a, b: debuts.append({a.name, b.name}))
    _images(engine, 30)
    assert {"Héros", "Passerelle"} in debuts


# --- plateformes mobiles -------------------------------------------------------------------

def _plateforme(x, y, **mover):
    return _entite("Nacelle", x, y, {
        "BoxCollider": {"width": 48.0, "height": 8.0},
        "Mover": {"speed": 30.0, "pause": 0.0, **mover},
    })


def _nacelle(engine):
    return next(e for e in engine.scene.all_entities() if e.name == "Nacelle")


def test_aller_retour_d_une_plateforme(tmp_path):
    engine = _engine(_projet(tmp_path, entites=[_plateforme(60, 60, distance_x=60.0)]))
    nacelle = _nacelle(engine)
    _images(engine, 60)
    assert nacelle.x == pytest.approx(90, abs=1.5)                  # 30 px/s
    assert nacelle.y == pytest.approx(60)
    _images(engine, 90)                                             # au bout (120), puis retour
    assert nacelle.x == pytest.approx(105, abs=2.0)


def test_le_heros_est_emmene(tmp_path):
    root = _projet(tmp_path, y=150 - 4 - 13,
                   entites=[_plateforme(240, 150, distance_x=60.0)])
    engine = _engine(root)
    _images(engine, 5)
    heros = _heros(engine)
    x0 = heros.entity.x
    _images(engine, 60)
    assert heros.grounded
    assert heros.entity.x - x0 == pytest.approx(30, abs=3.0)
    assert heros.entity.y == pytest.approx(150 - 4 - 12, abs=1.0)


def test_le_heros_suit_une_plateforme_qui_descend(tmp_path):
    root = _projet(tmp_path, y=100 - 4 - 13,
                   entites=[_plateforme(240, 100, distance_y=60.0)])
    engine = _engine(root)
    _images(engine, 5)
    heros = _heros(engine)
    cadres_en_l_air = 0
    for _ in range(60):
        engine.update(1 / 60)
        cadres_en_l_air += not heros.grounded
    assert heros.entity.y == pytest.approx(_nacelle(engine).y - 4 - 12, abs=1.5)
    assert cadres_en_l_air <= 2                                     # il ne sautille pas


def test_plateforme_sur_un_chemin_de_la_carte(tmp_path):
    chemin = TilemapObject(0, "Trajet", "polygon", 60, 60,
                           polygon=[{"x": 0, "y": 0}, {"x": 40, "y": 0}, {"x": 40, "y": 40}])
    root = _projet(tmp_path, chemins=[chemin],
                   entites=[_plateforme(60, 60, path="Trajet", loop="stop", speed=60.0)])
    engine = _engine(root)
    _images(engine, 180)
    nacelle = _nacelle(engine)
    assert (nacelle.x, nacelle.y) == (pytest.approx(100, abs=0.6), pytest.approx(100, abs=0.6))
    assert engine.movers.movers[nacelle.uid].done


def test_la_verification_lit_le_chemin_des_plateformes(tmp_path):
    from orvyx.core.checks import ERROR, check_project

    root = _projet(tmp_path, entites=[_plateforme(60, 60, path="Nulle part")])
    problemes = [p for p in check_project(root) if p.severity == ERROR]
    assert any("Nulle part" in p.message for p in problemes)


# --- objets à ramasser -------------------------------------------------------------------

def _piece(x, y=POSE, **pickup):
    return _entite("Pièce", x, y, {"Pickup": {"variable": "pieces", "value": 1, **pickup}})


def _marcher(engine, touche, images):
    engine.input.on_key_press(touche, 0)
    _images(engine, images)
    engine.input.on_key_release(touche, 0)
    engine.update(1 / 60)


def test_ramasser_une_piece(tmp_path):
    engine = _engine(_projet(tmp_path, entites=[_piece(270)]))
    ramasses = []
    engine.events.subscribe("pickup.collected", lambda p, j: ramasses.append(p.name))
    _images(engine, 5)
    assert engine.scripts.game.get("pieces", 0) == 0
    _marcher(engine, key.RIGHT, 30)
    assert ramasses == ["Pièce"]
    assert engine.scripts.game["pieces"] == 1
    assert all(e.name != "Pièce" for e in engine.scene.all_entities())


def test_une_piece_ramassee_ne_revient_pas(tmp_path):
    engine = _engine(_projet(tmp_path, entites=[_piece(270)]))
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 30)
    engine.level.goto(core_project.MAIN_SCENE)
    _images(engine, 5)
    assert all(e.name != "Pièce" for e in engine.scene.all_entities())


def test_un_coeur_soigne(tmp_path):
    coeur = _entite("Cœur", 270, POSE, {"Pickup": {"heal": 2, "effect": ""}})
    engine = _engine(_projet(tmp_path, entites=[coeur], vie=2))
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 30)
    assert engine.health.health(_heros(engine).entity) == (4, 5)


# --- zones dangereuses et points de reprise ----------------------------------------------

def _zone(nom, x, largeur, **proprietes):
    return TilemapObject(0, nom, "rect", x, SOL - 40, largeur, 40, properties=proprietes)


def test_des_pics_blessent_et_repoussent(tmp_path):
    pics = _zone("Pics", 250, 30, degats=1)
    engine = _engine(_projet(tmp_path, chemins=[pics], vie=5))
    heros = _heros(engine)
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 8)
    assert engine.health.health(heros.entity)[0] == 4
    haut = min(heros.entity.y for _ in range(10) if engine.update(1 / 60) is None)
    assert haut < POSE - 10                                         # repoussé vers le haut


def _parcours(tmp_path):
    """Héros à x 180, point de reprise en 200..230, trou en 280..320."""
    zones = [_zone("Drapeau", 200, 30, checkpoint=True), _zone("Trou", 280, 40, degats=1,
                                                                reprise=True)]
    return _engine(_projet(tmp_path, x=180.0, chemins=zones, vie=5))


def test_le_trou_ramene_au_point_de_reprise(tmp_path):
    engine = _parcours(tmp_path)
    heros = _heros(engine)
    atteints = []
    engine.events.subscribe("checkpoint.reached", atteints.append)
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 70)
    assert atteints == ["Drapeau"]
    assert engine.health.health(heros.entity)[0] == 4
    assert 190 < heros.entity.x < 235                               # revenu au drapeau
    assert engine.checkpoints.checkpoint is not None
    assert "reprise" in engine.scripts.game                         # gardé avec la partie


def test_sans_point_de_reprise_retour_a_l_entree(tmp_path):
    trou = _zone("Trou", 280, 40, degats=1, respawn=True)
    engine = _engine(_projet(tmp_path, x=180.0, chemins=[trou], vie=5))
    retours = []
    engine.events.subscribe("player.respawned", lambda e: retours.append(e.x))
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 70)
    assert retours == [pytest.approx(180.0, abs=0.5)]


def test_recommencer_reprend_au_point_de_reprise(tmp_path):
    engine = _parcours(tmp_path)
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 30)                                 # passe le drapeau
    assert engine.checkpoints.checkpoint is not None
    assert engine.screens.restart()
    _images(engine, 90)                                             # le fondu
    heros = _heros(engine)
    assert 190 < heros.entity.x < 235
    assert engine.health.health(heros.entity)[0] == 5               # soigné par la reprise


def test_action_respawn(tmp_path):
    engine = _engine(_projet(tmp_path, x=180.0))
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 30)
    assert engine.actions.run({"action": "respawn"})
    assert _heros(engine).entity.x == pytest.approx(180.0, abs=1.0)


def test_la_verification_lit_les_objets_a_ramasser(tmp_path):
    from orvyx.core.checks import ERROR, check_project

    piece = _entite("Pièce", 60, 60, {"Pickup": {
        "item": "rubis", "actions": [{"action": "volerr"}]}})
    problemes = [p.message for p in check_project(_projet(tmp_path, entites=[piece]))
                 if p.severity == ERROR]
    assert any("rubis" in m for m in problemes)
    assert any("volerr" in m for m in problemes)


# --- HUD du projet --------------------------------------------------------------------------

def _hud(root, **menu):
    (root / "menus").mkdir(exist_ok=True)
    (root / "menus" / "hud.json").write_text(json.dumps({
        "elements": [{"type": "text", "text": "Pièces : {pieces}", "anchor": "top_right",
                      "x": -60, "y": 20}], **menu}), encoding="utf-8")


def _textes_du_hud(engine):
    return [p.label for p in engine.ui.hud_placed]


def test_le_hud_montre_les_variables(tmp_path):
    root = _projet(tmp_path, entites=[_piece(270)], vie=5)
    _hud(root)
    engine = _engine(root)
    _images(engine, 3)
    assert _textes_du_hud(engine) == ["Pièces : 0"]                 # variable pas encore créée
    assert not engine.paused and engine.ui.health == (5, 5)         # le jeu tourne, barre de vie
    _marcher(engine, key.RIGHT, 30)
    assert _textes_du_hud(engine) == ["Pièces : 1"]


def test_le_hud_peut_cacher_la_barre_de_vie(tmp_path):
    root = _projet(tmp_path, vie=5)
    _hud(root, health_bar=False)
    engine = _engine(root)
    _images(engine, 3)
    assert engine.ui.health is None
    assert _textes_du_hud(engine) == ["Pièces : 0"]


def test_sans_hud_rien_de_plus(tmp_path):
    engine = _engine(_projet(tmp_path))
    _images(engine, 3)
    assert engine.ui.hud_placed == []


def test_les_variables_dans_un_menu(tmp_path):
    root = _projet(tmp_path)
    (root / "menus").mkdir()
    (root / "menus" / "score.json").write_text(json.dumps({"elements": [
        {"type": "text", "text": "Score : {score} / {title}"}]}), encoding="utf-8")
    engine = _engine(root)
    engine.scripts.game["score"] = 12
    engine.screens.open_menu("score")
    _images(engine, 2)
    assert engine.ui.placed[0].label == "Score : 12 / Plateforme"


# --- écraser un ennemi --------------------------------------------------------------------

def _ennemi_dangereux(root, x, vie=1):
    _ennemi(root, x, SOL - 6.5, behaviour="idle")
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    limace = next(e for e in scene.all_entities() if e.name == "Limace")
    limace.add_component("Health").props.update(maximum=vie, current=vie)
    limace.add_component("Damage").props.update(amount=1, knockback=0.0)
    scene.save(root / core_project.MAIN_SCENE)


def test_retomber_sur_un_ennemi_l_ecrase(tmp_path):
    root = _projet(tmp_path, y=100.0, vie=5)
    _ennemi_dangereux(root, 240)
    engine = _engine(root)
    heros = _heros(engine)
    ecrases = []
    engine.events.subscribe("health.stomp", lambda j, e: ecrases.append(e.name))
    plus_bas_apres = None
    for _ in range(60):
        engine.update(1 / 60)
        if ecrases and plus_bas_apres is None:
            plus_bas_apres = heros.entity.y
    assert ecrases == ["Limace"]
    assert engine.health.health(heros.entity) == (5, 5)             # pas blessé
    assert all(e.name != "Limace" for e in engine.scene.all_entities())   # vaincu


def test_le_rebond_apres_l_ecrasement(tmp_path):
    root = _projet(tmp_path, y=100.0, vie=5)
    _ennemi_dangereux(root, 240, vie=3)
    engine = _engine(root)
    heros = _heros(engine)
    ecrases = []
    engine.events.subscribe("health.stomp", lambda j, e: ecrases.append(heros.entity.y))
    while not ecrases:
        engine.update(1 / 60)
    _images(engine, 10)
    assert heros.entity.y < ecrases[0] - 10                         # il est remonté


def test_sans_ecrasement_l_ennemi_blesse(tmp_path):
    root = _projet(tmp_path, y=100.0, vie=5)
    _ennemi_dangereux(root, 240)
    scene = SceneDocument.load(root / core_project.MAIN_SCENE)
    heros = next(e for e in scene.all_entities() if e.name == "Héros")
    heros.get_component("PlayerController").props["stomp"] = 0
    scene.save(root / core_project.MAIN_SCENE)
    engine = _engine(root)
    _images(engine, 60)
    assert engine.health.health(_heros(engine).entity)[0] < 5


def test_toucher_un_ennemi_de_cote_blesse(tmp_path):
    root = _projet(tmp_path, x=200.0, vie=5)
    _ennemi_dangereux(root, 240)
    engine = _engine(root)
    _images(engine, 5)
    _marcher(engine, key.RIGHT, 30)
    assert engine.health.health(_heros(engine).entity)[0] < 5
    assert any(e.name == "Limace" for e in engine.scene.all_entities())
