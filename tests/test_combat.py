"""Sprint 12, ticket 12.1 : combat de beat'em up — suites de coups, armement,
étourdissement, garde, ennemis qui frappent, regard à gauche ou à droite."""

from pyglet.window import key
from test_degats_contact import _bete, _ecoute, _engine, _entite, _heros, _projet, _tick, _vie

from orvyx.core.controls import DEFAULT_CONTROLS
from orvyx.core.scene import ComponentData, EntityData
from orvyx.runtime.managers.entities import facing, sides_only
from orvyx.runtime.managers.health import COMBO_WINDOW


def _guerrier(x, y, *, garde=False, **attaque):
    heros = _heros(x, y, vie=10)
    heros.get_component("PlayerController").props["guard"] = garde
    heros.add_component("Attack").props.update({"amount": 1, "stun": 0.0, **attaque})
    return heros


def _brute(nom, x, y, *, vie=10, poursuite=True, **attaque):
    brute = _bete(nom, x, y, vie=vie)
    brute.get_component("Health").props["invulnerable"] = 0.0
    if attaque is not None:
        brute.add_component("Attack").props.update(
            {"target": "player", "amount": 1, "cooldown": 0.8, **attaque})
    if poursuite:
        brute.add_component("Brain").props.update(behaviour="chase", sight=200.0,
                                                   run_speed=60.0, grid=0.0)
    return brute


def _appuyer(engine, touche=key.J):
    engine.input.on_key_press(touche, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(touche, 0)
    engine.update(1 / 60)


def _regarder(engine, entite, direction):
    engine.entities.find(entite.uid).facing = direction


# ── Composants et commandes ─────────────────────────────────────────────────

def test_reglages_et_commande_de_garde():
    attaque = {f["key"] for f in ComponentData.REGISTRY["Attack"]}
    assert {"stun", "windup", "combo", "finisher", "shake"} <= attaque
    assert {"attack2", "attack3", "guard", "hurt"} <= \
        {f["key"] for f in ComponentData.REGISTRY["Animation"]}
    controle = {f["key"]: f["default"] for f in ComponentData.REGISTRY["PlayerController"]}
    assert controle["guard"] is False
    assert DEFAULT_CONTROLS["guard"]["keys"] == ["V", "H"]


def test_regard_gauche_droite():
    assert facing(0.0, 1.0, "right", sides=True) == "right"        # descendre ne le tourne pas
    assert facing(-1.0, 1.0, "right", sides=True) == "left"
    assert facing(0.0, 1.0, "right") == "down"
    e = EntityData.create("E", 0, 0)
    assert not sides_only(e)
    e.add_component("Animation").props["directions"] = "right,left"
    assert sides_only(e)


def test_le_joueur_lateral_garde_son_regard(tmp_path):
    heros = _guerrier(100, 100)
    heros.add_component("Animation").props.update(directions="right,left", rows=2)
    engine = _engine(_projet(tmp_path, [heros]))
    engine.update(1 / 60)
    acteur = engine.entities.find(heros.uid)
    assert acteur.sides and acteur.facing == "right"
    engine.input.on_key_press(key.LEFT, 0)
    _tick(engine, 0.1)
    engine.input.on_key_release(key.LEFT, 0)
    engine.input.on_key_press(key.DOWN, 0)
    _tick(engine, 0.1)
    assert acteur.facing == "left"


# ── Suites de coups ─────────────────────────────────────────────────────────

def test_une_suite_de_trois_coups_finit_plus_fort(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, combo=3, finisher=2, cooldown=0.2),
                              _brute("Sac", 114, 100, poursuite=False, amount=0)])
    engine = _engine(root)
    heros, sac = _entite(engine, "Héros"), _entite(engine, "Sac")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    acteur = engine.entities.find(heros.uid)
    clips = []
    for _ in range(3):
        _appuyer(engine)
        clips.append(acteur.attack_clip)
        _tick(engine, 0.2)
    assert clips == ["attack", "attack2", "attack3"]
    assert _vie(sac) == 10 - 1 - 1 - (1 + 2)                        # la dernière : +2


def test_trop_lent_la_suite_recommence(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, combo=3, cooldown=0.2),
                              _brute("Sac", 114, 100, poursuite=False, amount=0)])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    acteur = engine.entities.find(heros.uid)
    _appuyer(engine)
    _tick(engine, 0.2 + COMBO_WINDOW + 0.1)
    _appuyer(engine)
    assert acteur.attack_clip == "attack"


# ── Armement, étourdissement, tremblement ───────────────────────────────────

def test_le_coup_arme_part_apres_l_armement(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100), _brute("Brute", 113, 100, poursuite=False,
                                                          windup=0.3)])
    engine = _engine(root)
    heros, brute = _entite(engine, "Héros"), _entite(engine, "Brute")
    engine.update(1 / 60)
    armes = _ecoute(engine, "health.windup")
    assert engine.health.attack(brute, "left") == []                # il arme
    assert armes and engine.health.is_winding_up(brute)
    _tick(engine, 0.2)
    assert _vie(heros) == 10
    _tick(engine, 0.15)
    assert _vie(heros) == 9                                          # le coup est parti


def test_frapper_pendant_l_armement_l_annule(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, stun=0.4),
                              _brute("Brute", 113, 100, poursuite=False, windup=0.3)])
    engine = _engine(root)
    heros, brute = _entite(engine, "Héros"), _entite(engine, "Brute")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    engine.health.attack(brute, "left")
    _appuyer(engine)                                                 # le héros frappe le premier
    assert engine.health.is_stunned(brute) and not engine.health.is_winding_up(brute)
    _tick(engine, 0.5)
    assert _vie(heros) == 10


def test_le_coup_fait_trembler_la_camera(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, shake=3.0),
                              _brute("Sac", 114, 100, poursuite=False, amount=0)])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    _appuyer(engine)
    assert engine.camera._shake_left > 0.0


# ── Garde ───────────────────────────────────────────────────────────────────

def test_la_garde_pare_les_coups_de_face(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, garde=True),
                              _brute("Devant", 113, 100, poursuite=False),
                              _brute("Derriere", 87, 100, poursuite=False)])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    devant, derriere = _entite(engine, "Devant"), _entite(engine, "Derriere")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    paree = _ecoute(engine, "health.blocked")
    engine.input.on_key_press(key.V, 0)
    _tick(engine, 0.05)
    assert engine.entities.find(heros.uid).guarding
    engine.health.attack(devant, "left")
    assert _vie(heros) == 10 and paree and paree[0][1] is devant
    engine.health.attack(derriere, "right")                          # dans le dos : touché
    assert _vie(heros) == 9


def test_en_garde_il_ne_bouge_ni_n_attaque(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, garde=True),
                              _brute("Sac", 114, 100, poursuite=False, amount=0)])
    engine = _engine(root)
    heros, sac = _entite(engine, "Héros"), _entite(engine, "Sac")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    engine.input.on_key_press(key.V, 0)
    engine.input.on_key_press(key.RIGHT, 0)
    _tick(engine, 0.3)
    assert heros.x == 100
    _appuyer(engine)
    assert _vie(sac) == 10


def test_sans_reglage_pas_de_garde(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100)])
    engine = _engine(root)
    heros = _entite(engine, "Héros")
    engine.input.on_key_press(key.V, 0)
    _tick(engine, 0.1)
    assert not engine.entities.find(heros.uid).guarding


# ── Ennemis qui frappent ────────────────────────────────────────────────────

def test_l_ennemi_se_place_a_cote_et_frappe(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100), _brute("Brute", 170, 130, range=12.0)])
    engine = _engine(root)
    heros, brute = _entite(engine, "Héros"), _entite(engine, "Brute")
    coups = _ecoute(engine, "health.attack")
    _tick(engine, 2.5)
    assert coups and coups[0][0] is brute and coups[0][1] == [heros]
    assert brute.x > heros.x and abs(brute.y - heros.y) < 6          # à côté, à sa hauteur
    assert engine.entities.find(brute.uid).facing == "left"


def test_l_ennemi_sonne_ne_bouge_plus(tmp_path):
    root = _projet(tmp_path, [_guerrier(100, 100, stun=0.5, knockback=0.0),
                              _brute("Brute", 113, 100, windup=0.4)])
    engine = _engine(root)
    heros, brute = _entite(engine, "Héros"), _entite(engine, "Brute")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    _appuyer(engine)
    assert engine.health.is_stunned(brute)
    x = brute.x
    _tick(engine, 0.3)
    assert abs(brute.x - x) < 0.5 and _vie(heros) == 10


def test_l_action_attack(tmp_path):
    brute = _brute("Brute", 113, 100, poursuite=False)
    root = _projet(tmp_path, [_guerrier(100, 100), brute])
    engine = _engine(root)
    heros, brute = _entite(engine, "Héros"), _entite(engine, "Brute")
    engine.update(1 / 60)
    engine.actions.run([{"action": "attack", "facing": "left"}], entity=brute)
    assert _vie(heros) == 9


def test_un_boss_imperturbable(tmp_path):
    boss = _brute("Boss", 113, 100, poursuite=False, windup=0.3)
    boss.get_component("Health").props["steady"] = True
    root = _projet(tmp_path, [_guerrier(100, 100, stun=0.5), boss])
    engine = _engine(root)
    heros, boss = _entite(engine, "Héros"), _entite(engine, "Boss")
    engine.update(1 / 60)
    _regarder(engine, heros, "right")
    engine.health.attack(boss, "left")
    _appuyer(engine)                                                 # touché, mais il continue
    assert _vie(boss) == 9 and not engine.health.is_stunned(boss)
    assert engine.health.is_winding_up(boss)
    _tick(engine, 0.4)
    assert _vie(heros) == 9                                          # son coup est parti
