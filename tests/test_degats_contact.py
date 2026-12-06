"""Combat : dégâts au contact (Sprint 10, ticket 10.2) — composant Damage,
HealthManager (invulnérabilité, clignotement, recul), actions damage et heal."""

import json
import math
import shutil
from pathlib import Path

import pytest
from PIL import Image

from orvyx.core import project as core_project
from orvyx.core.scene import ComponentData, EntityData, SceneDocument
from orvyx.core.tilemap import TilemapDocument, TilemapObject
from orvyx.runtime import actions as fmt
from orvyx.runtime.engine import Engine
from orvyx.runtime.managers.health import BLINK_OPACITY, Box, collider_box, hurts
from orvyx.runtime.project import Project
from orvyx.runtime.tree import translate

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _heros(x, y, vie=6):
    heros = EntityData.create("Héros", x, y)
    heros.tags = ["joueur"]
    heros.add_component("PlayerController").props["speed"] = 60.0
    heros.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    heros.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    heros.add_component("Sprite").props["asset"] = "assets/heros.png"
    heros.add_component("Health").props.update(maximum=vie, current=vie)
    return heros


def _bete(nom, x, y, *, degats=None, vie=None, tags=("ennemi",)):
    bete = EntityData.create(nom, x, y)
    bete.tags = list(tags)
    bete.add_component("RigidBody").props.update(friction=0.0, gravity_scale=0.0)
    bete.add_component("BoxCollider").props.update(width=10.0, height=6.0)
    if degats is not None:
        bete.add_component("Damage").props.update(degats)
    if vie is not None:
        bete.add_component("Health").props.update(maximum=vie, current=vie)
    return bete


def _projet(tmp_path, entites, mur=None):
    root, _ = core_project.create_project("Jeu", tmp_path, template="Empty", width=320,
                                          height=240, fps=60, languages=["fr"],
                                          default_lang="fr")
    (root / "assets").mkdir(exist_ok=True)
    Image.new("RGBA", (8, 8), (200, 50, 50, 255)).save(root / "assets" / "heros.png")
    carte = TilemapDocument(20, 15)
    events = carte.add_object_layer("Événements")
    events.add_object(TilemapObject(0, "Source", "rect", 260, 20, 20, 20, properties={
        "action": json.dumps({"action": "heal"})}))
    if mur is not None:
        carte.add_object_layer("Collisions").add_object(TilemapObject(0, "Mur", "rect", *mur))
    (root / "maps").mkdir()
    carte.save(root / "maps" / "carte.tmj")
    scene = SceneDocument.blank("village", 320, 240)
    entite = EntityData.create("Carte")
    entite.add_component("TilemapRenderer").props["asset"] = "maps/carte.tmj"
    scene.add_entity(entite)
    for e in entites:
        scene.add_entity(e)
    scene.save(root / "scenes" / "village.scene")
    manifeste = next(root.glob("*.orvyx"))
    data = json.loads(manifeste.read_text())
    data["scenes"] = ["scenes/village.scene"]
    data["engine"]["title_screen"] = False
    manifeste.write_text(json.dumps(data))
    return root


def _engine(root):
    """Moteur démarré, scène chargée, sans avoir encore avancé d'une image."""
    engine = Engine(Project.load(str(root)))
    engine.start()
    return engine


def _tick(engine, secondes):
    for _ in range(round(secondes * 60)):
        engine.update(1 / 60)


def _fin_du_fondu(engine, secondes=3.0):
    """Avance jusqu'à la fin du fondu en cours, ou de celui qu'un changement
    de scène ou une reprise encore en attente va lancer (Sprint 10, ticket 10.11)."""
    for _ in range(round(secondes * 60)):
        waiting = engine.level.pending is not None or engine.saves.pending is not None
        if not engine.transition.active and not waiting:
            return
        engine.update(1 / 60)
    raise AssertionError("le fondu ne finit pas")


def _entite(engine, nom):
    return next(e for e in engine.scene.all_entities() if e.name == nom)


def _vie(entite):
    return entite.get_component("Health").props["current"]


def _ecoute(engine, evenement):
    recus = []
    engine.events.subscribe(evenement, lambda *args: recus.append(args))
    return recus


def _aller(engine, entite, x, y):
    translate(entite, x - entite.x, y - entite.y)
    body = engine.physics.body_of(entite)
    if body is not None:
        body.body.position = (x, y)


# ── Composants et outils ────────────────────────────────────────────────────

def test_composants():
    assert ComponentData.make("Damage").default_value("amount") == 1
    defauts = {f["key"]: f["default"] for f in ComponentData.REGISTRY["Damage"]}
    assert defauts == {"amount": 1, "target": "player", "reach": 10.0, "cooldown": 1.0,
                       "knockback": 140.0}
    sante = {f["key"]: f["default"] for f in ComponentData.REGISTRY["Health"]}
    assert sante["invulnerable"] == 0.6 and sante["blink"] is True
    assert "damage" in fmt.ACTIONS and "heal" in fmt.ACTIONS
    assert fmt.validate([{"action": "damage", "amount": 2}, {"action": "heal"}]) == []


def test_rectangle_des_colliders():
    e = EntityData.create("E", 100, 50)
    e.add_component("BoxCollider").props.update(width=10, height=6, offset_y=4)
    assert collider_box(e) == Box(95, 51, 105, 57)
    assert Box(0, 0, 10, 10).gap(Box(13, 0, 20, 10)) == 3
    assert Box(0, 0, 10, 10).gap(Box(5, 5, 20, 20)) == 0
    joueur, loup = _heros(0, 0), _bete("Loup", 0, 0)
    assert hurts("player", joueur) and not hurts("player", loup)
    assert hurts("enemies", loup) and not hurts("enemies", joueur)
    assert hurts("all", joueur) and hurts("all", loup)


# ── Au contact ──────────────────────────────────────────────────────────────

def test_contact_blesse_invulnerable_et_clignote(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 118, 100, degats={})])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    coups = _ecoute(engine, "health.hit")
    _tick(engine, 0.05)
    assert _vie(heros) == 5
    assert len(coups) == 1 and coups[0][0] is heros and coups[0][1] == 1
    assert coups[0][2].name == "Loup"
    assert engine.health.is_invulnerable(heros)
    image = engine.entities.find(heros.uid).drawable
    opacites = set()
    for _ in range(30):
        engine.update(1 / 60)
        opacites.add(round(image.opacity, 2))
    assert opacites == {1.0, BLINK_OPACITY}                     # il clignote
    _tick(engine, 0.5)
    assert not engine.health.is_invulnerable(heros) and image.opacity == 1.0


def test_au_plus_une_fois_par_seconde(tmp_path):
    loup = _bete("Loup", 112, 100, degats={"knockback": 0.0})
    root = _projet(tmp_path, [_heros(100, 100, vie=20), loup])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    coups = _ecoute(engine, "health.hit")
    _tick(engine, 3.0)                     # collés l'un à l'autre pendant 3 s
    assert len(coups) in (3, 4)
    assert _vie(heros) == 20 - len(coups)


def test_recul(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 116, 100, degats={})])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    avant = math.hypot(heros.x - loup.x, heros.y - loup.y)
    _tick(engine, 0.3)
    assert _vie(heros) == 5
    assert heros.x < 100 - 10                                    # repoussé vers la gauche
    assert math.hypot(heros.x - loup.x, heros.y - loup.y) > avant + 10


def test_le_recul_s_arrete_au_mur(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 116, 100, degats={})],
                   mur=(80, 80, 10, 40))
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    _tick(engine, 0.3)
    assert heros.x >= 90 + 5 - 1.0                               # contre le mur (au jeu près)


def test_hors_de_portee_rien(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 140, 100, degats={"reach": 4})])
    engine = _engine(root)
    _tick(engine, 1.0)
    assert _vie(_entite(engine, "Héros")) == 6


def test_cible_les_ennemis(tmp_path):
    epee = _bete("Épée", 100, 130, degats={"target": "enemies"}, tags=())
    root = _projet(tmp_path, [_heros(100, 100), epee, _bete("Loup", 110, 130, vie=3)])
    engine = _engine(root)
    _tick(engine, 0.1)
    assert _vie(_entite(engine, "Loup")) == 2
    assert _vie(_entite(engine, "Héros")) == 6                   # le joueur n'est pas visé


def test_mort(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100, vie=1), _bete("Loup", 112, 100, degats={})])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    morts = _ecoute(engine, "health.dead")
    _tick(engine, 3.0)
    assert _vie(heros) == 0 and len(morts) == 1 and morts[0][0] is heros
    assert engine.health.is_dead(heros)
    assert not engine.health.hit(heros, 1)                       # plus de coups


def test_un_mort_ne_blesse_plus(tmp_path):
    loup = _bete("Loup", 112, 100, degats={}, vie=1)
    loup.get_component("Health").props["current"] = 0              # mort d'avance
    root = _projet(tmp_path, [_heros(100, 100), loup])
    engine = _engine(root)
    _tick(engine, 1.0)
    assert _vie(_entite(engine, "Héros")) == 6


def test_la_pause_arrete_les_coups(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100), _bete("Loup", 140, 100, degats={})])
    engine = _engine(root)
    engine.screens.open_menu("pause")
    _tick(engine, 0.1)
    assert engine.paused
    _aller(engine, _entite(engine, "Loup"), 112, 100)
    _tick(engine, 1.0)
    assert _vie(_entite(engine, "Héros")) == 6


# ── Actions et condition ────────────────────────────────────────────────────

def test_actions_damage_et_heal(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100, vie=10), _bete("Loup", 200, 200, vie=4)])
    engine = _engine(root)
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    assert engine.actions.run({"action": "damage", "amount": 3})            # le joueur
    assert _vie(heros) == 7
    assert engine.actions.run({"action": "damage"})                         # invulnérable : rien
    assert _vie(heros) == 7
    assert engine.actions.run({"action": "heal", "amount": 2}) and _vie(heros) == 9
    assert engine.actions.run({"action": "heal", "amount": 5}) and _vie(heros) == 10
    assert engine.actions.run({"action": "damage", "amount": 1, "entity": "self"}, entity=loup)
    assert _vie(loup) == 3
    engine.actions.run({"action": "damage", "entity": "Loup"})
    assert _vie(loup) == 3                                       # encore invulnérable
    soins = _ecoute(engine, "health.healed")
    engine.actions.run({"action": "heal", "entity": "Loup"})
    assert _vie(loup) == 4 and soins and soins[0][1] >= 1
    # Sans composant Health : l'action échoue, sans planter.
    assert not engine.actions.run({"action": "heal", "entity": "Carte"})


def test_vie_basse(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100, vie=10), _bete("Loup", 200, 200, vie=10)])
    engine = _engine(root)
    loup = _entite(engine, "Loup")
    condition = {"check": "health_below", "percent": 30}
    assert not engine.actions.test(condition, entity=loup)
    engine.health.hit(loup, 8)
    assert engine.actions.test(condition, entity=loup)


def test_zone_de_soin(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100, vie=10)])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    engine.health.hit(heros, 6)
    _aller(engine, heros, 270, 30)                               # dans « Source »
    _tick(engine, 0.2)
    assert _vie(heros) == 10


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_le_loup_blesse_le_heros_et_la_source_le_soigne(tmp_path):
    """Critère : le loup qui rattrape le héros lui fait perdre de la vie, une fois
    par seconde au plus, avec un clignotement et un recul ; une zone le soigne."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.ai.rng.seed(3)
    engine.start()
    engine.screens.reset()
    heros, loup = _entite(engine, "Héros"), _entite(engine, "Loup")
    assert _vie(heros) == 6
    coups = _ecoute(engine, "health.hit")
    temps = []
    engine.events.subscribe("health.hit", lambda *_: temps.append(len(temps_ecoule)))
    temps_ecoule = []

    _aller(engine, heros, loup.x - 40, loup.y)                   # le loup le voit et le poursuit
    image = engine.entities.find(heros.uid).drawable
    opacites, ecarts = set(), []
    for _ in range(4 * 60):
        avant = (heros.x, heros.y)
        engine.update(1 / 60)
        temps_ecoule.append(1)
        opacites.add(round(image.opacity, 2))
        ecarts.append(math.hypot(heros.x - avant[0], heros.y - avant[1]))
    assert coups and all(c[2] is loup for c in coups)
    assert _vie(heros) == 6 - len(coups)
    instants = [t / 60 for t in temps]
    assert all(b - a >= 1.0 - 1e-6 for a, b in zip(instants, instants[1:]))   # une fois par seconde au plus
    assert BLINK_OPACITY in opacites                              # il clignote
    assert max(ecarts) > 1.5                                      # recul : plus vite qu'à pied (1 px / image)

    # La source de soin, près du feu bleu, lui rend toute sa vie.
    _aller(engine, heros, 216, 232)
    _tick(engine, 0.3)
    assert _vie(heros) == 6
