"""Sprint 12, ticket 12.2 : briques de donjon — coffres, portes verrouillées,
interrupteurs (leviers, dalles), blocs à pousser."""

import json

from pyglet.window import key
from test_degats_contact import _ecoute, _engine, _entite, _heros, _projet, _tick

from orvyx.core.checks import check_project
from orvyx.core.scene import EntityData


def _objet(root, nom, stack=False):
    (root / "items").mkdir(exist_ok=True)
    (root / "items" / f"{nom}.json").write_text(json.dumps({"name": nom, "stack": stack}))


def _coffre(nom, x, y, item="cle", **props):
    coffre = EntityData.create(nom, x, y)
    coffre.add_component("Sprite").props["asset"] = "assets/heros.png"
    coffre.add_component("BoxCollider").props.update(width=12.0, height=10.0)
    coffre.add_component("Chest").props.update(item=item, opened_image="assets/ouvert.png",
                                               **props)
    return coffre


def _porte(nom, x, y, **props):
    porte = EntityData.create(nom, x, y)
    porte.add_component("Sprite").props["asset"] = "assets/heros.png"
    porte.add_component("BoxCollider").props.update(width=16.0, height=16.0)
    porte.add_component("Lock").props.update(props)
    return porte


def _interrupteur(nom, x, y, mode="lever", **props):
    inter = EntityData.create(nom, x, y)
    inter.add_component("Sprite").props["asset"] = "assets/heros.png"
    if mode == "lever":
        inter.add_component("BoxCollider").props.update(width=8.0, height=8.0)
    inter.add_component("Switch").props.update(variable="ouvert", mode=mode,
                                               on_image="assets/ouvert.png", **props)
    return inter


def _bloc(nom, x, y):
    bloc = EntityData.create(nom, x, y)
    bloc.add_component("Sprite").props["asset"] = "assets/heros.png"
    bloc.add_component("BoxCollider").props.update(width=16.0, height=16.0)
    bloc.add_component("Pushable")
    return bloc


def _donjon(tmp_path, entites, mur=None):
    root = _projet(tmp_path, entites, mur=mur)
    _objet(root, "cle", stack=True)
    (root / "assets" / "ouvert.png").write_bytes((root / "assets" / "heros.png").read_bytes())
    return root


def _confirmer(engine):
    engine.input.on_key_press(key.ENTER, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(key.ENTER, 0)
    engine.update(1 / 60)


def _marcher(engine, touche, secondes):
    engine.input.on_key_press(touche, 0)
    _tick(engine, secondes)
    engine.input.on_key_release(touche, 0)
    engine.update(1 / 60)


# ── Coffres ─────────────────────────────────────────────────────────────────

def test_ouvrir_un_coffre(tmp_path):
    root = _donjon(tmp_path, [_heros(100, 100), _coffre("Coffre", 115, 100, count=2,
                                                         actions=[{"action": "set",
                                                                   "var": "tresor"}])])
    engine = _engine(root)
    coffre = _entite(engine, "Coffre")
    ouverts = _ecoute(engine, "chest.opened")
    engine.update(1 / 60)
    _confirmer(engine)
    assert ouverts == [(coffre, "cle")] and engine.inventory.count("cle") == 2
    assert coffre.get_component("Sprite").props["asset"] == "assets/ouvert.png"
    assert engine.scripts.game.get("tresor") is True
    _confirmer(engine)                                               # déjà ouvert
    assert engine.inventory.count("cle") == 2 and len(ouverts) == 1


def test_un_coffre_ouvert_le_reste(tmp_path):
    root = _donjon(tmp_path, [_heros(100, 100), _coffre("Coffre", 115, 100)])
    engine = _engine(root)
    engine.update(1 / 60)
    _confirmer(engine)
    engine.load_scene(0)                                             # on revient
    coffre = _entite(engine, "Coffre")
    assert coffre.get_component("Sprite").props["asset"] == "assets/ouvert.png"
    _confirmer(engine)
    assert engine.inventory.count("cle") == 1


def test_trop_loin_rien_ne_s_ouvre(tmp_path):
    root = _donjon(tmp_path, [_heros(100, 100), _coffre("Coffre", 160, 100)])
    engine = _engine(root)
    engine.update(1 / 60)
    _confirmer(engine)
    assert engine.inventory.count("cle") == 0


# ── Portes verrouillées ─────────────────────────────────────────────────────

def test_sans_cle_la_porte_reste_fermee(tmp_path):
    root = _donjon(tmp_path, [_heros(100, 100), _porte("Porte", 114, 100, key="cle")])
    engine = _engine(root)
    engine.update(1 / 60)
    _confirmer(engine)
    assert engine.dialog.active and "fermé à clé" in engine.dialog.line
    assert _entite(engine, "Porte") is not None


def test_la_cle_ouvre_la_porte_qu_on_touche(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _porte("Porte", 120, 100, key="cle")])
    engine = _engine(root)
    engine.inventory.give("cle")
    ouvertes = _ecoute(engine, "lock.opened")
    _marcher(engine, key.RIGHT, 1.0)
    assert len(ouvertes) == 1 and engine.inventory.count("cle") == 0
    assert all(e.name != "Porte" for e in engine.scene.all_entities())
    engine.load_scene(0)
    assert all(e.name != "Porte" for e in engine.scene.all_entities())   # pour de bon


def test_une_porte_ouverte_par_une_variable(tmp_path):
    root = _donjon(tmp_path, [_heros(40, 100), _porte("Grille", 120, 100, variable="ouvert")])
    engine = _engine(root)
    _tick(engine, 0.1)
    assert any(e.name == "Grille" for e in engine.scene.all_entities())
    engine.actions.run({"action": "set", "var": "ouvert"})
    _tick(engine, 0.05)
    assert all(e.name != "Grille" for e in engine.scene.all_entities())


# ── Interrupteurs ───────────────────────────────────────────────────────────

def test_un_levier_bascule(tmp_path):
    root = _donjon(tmp_path, [_heros(100, 100), _interrupteur(
        "Levier", 112, 100, actions_on=[{"action": "set", "var": "son"}],
        actions_off=[{"action": "set", "var": "son", "value": False}])])
    engine = _engine(root)
    levier = _entite(engine, "Levier")
    changes = _ecoute(engine, "switch.changed")
    engine.update(1 / 60)
    _confirmer(engine)
    assert engine.scripts.game["ouvert"] is True and engine.scripts.game["son"] is True
    assert levier.get_component("Sprite").props["asset"] == "assets/ouvert.png"
    _confirmer(engine)
    assert engine.scripts.game["ouvert"] is False and engine.scripts.game["son"] is False
    assert levier.get_component("Sprite").props["asset"] == "assets/heros.png"
    assert changes == [(levier, True), (levier, False)]


def test_une_dalle_tant_qu_on_est_dessus(tmp_path):
    root = _donjon(tmp_path, [_heros(60, 100), _interrupteur("Dalle", 100, 100, mode="plate")])
    engine = _engine(root)
    _tick(engine, 0.1)
    assert not engine.scripts.game.get("ouvert")
    _marcher(engine, key.RIGHT, 40 / 60)                             # 40 px à 60 px/s
    assert engine.scripts.game["ouvert"] is True
    _marcher(engine, key.RIGHT, 0.6)
    assert engine.scripts.game["ouvert"] is False


# ── Blocs à pousser ─────────────────────────────────────────────────────────

def test_pousser_un_bloc_d_une_case(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _bloc("Bloc", 104, 100)])
    engine = _engine(root)
    bloc = _entite(engine, "Bloc")
    pousses = _ecoute(engine, "block.pushed")
    _marcher(engine, key.RIGHT, 0.8)
    _tick(engine, 0.3)
    assert pousses and bloc.x == 120 and bloc.y == 100
    assert engine.physics.body_of(bloc).body.position.x == 120      # le corps suit


def test_un_mur_arrete_le_bloc(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _bloc("Bloc", 104, 100)],
                   mur=(113, 80, 20, 40))
    engine = _engine(root)
    bloc = _entite(engine, "Bloc")
    _marcher(engine, key.RIGHT, 1.0)
    assert bloc.x == 104


def test_le_bloc_sur_la_dalle_ouvre_la_grille(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _bloc("Bloc", 104, 100),
                              _interrupteur("Dalle", 120, 100, mode="plate"),
                              _porte("Grille", 200, 100, variable="ouvert")])
    engine = _engine(root)
    _marcher(engine, key.RIGHT, 0.6)
    _tick(engine, 0.4)
    assert engine.scripts.game.get("ouvert") is True
    assert all(e.name != "Grille" for e in engine.scene.all_entities())


def test_la_position_du_bloc_est_retenue(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _bloc("Bloc", 104, 100)])
    engine = _engine(root)
    _marcher(engine, key.RIGHT, 0.6)
    _tick(engine, 0.4)
    engine.load_scene(0)
    assert _entite(engine, "Bloc").x == 120


# ── Vérification ────────────────────────────────────────────────────────────

def test_objets_inconnus_signales(tmp_path):
    root = _donjon(tmp_path, [_heros(80, 100), _coffre("Coffre", 115, 100, item="or"),
                              _porte("Porte", 140, 100, key="passe")])
    messages = [p.message for p in check_project(root)]
    assert "objet inconnu « or »" in messages and "objet inconnu « passe »" in messages
