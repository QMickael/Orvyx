"""Boutique et monnaie (Sprint 10, ticket 10.7) : variable ``argent``, actions
buy / sell / shop, menu de boutique, achat refusé sans argent."""

import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import _aller, _entite, _tick
from test_inventaire import CARTE, EPEE, POTION, _jeu, _tape, _textes

from orvyx.runtime import actions as fmt
from orvyx.runtime import menus
from orvyx.runtime.managers.inventory import MONEY_KEY

DEMO = Path.home() / "Bureau" / "demo_rpg"


def _boutique(tmp_path, argent=0):
    engine = _jeu(tmp_path, potion=POTION, epee=EPEE, carte=CARTE)
    engine.inventory.add_money(argent)
    return engine


# ── Monnaie, achat, vente ───────────────────────────────────────────────────

def test_monnaie(tmp_path):
    engine = _boutique(tmp_path)
    inv = engine.inventory
    assert inv.money == 0
    assert engine.actions.run({"action": "add", "var": "argent", "value": 12})
    assert inv.money == 12 and engine.scripts.game[MONEY_KEY] == 12   # une variable de partie
    assert engine.actions.test({"if": "argent", "ge": 10})
    assert inv.add_money(-20) == 0                                     # jamais sous 0


def test_acheter_et_vendre(tmp_path):
    engine = _boutique(tmp_path, argent=15)
    inv = engine.inventory
    assert inv.can_buy("potion") == "" and inv.buy("potion")
    assert inv.money == 5 and inv.count("potion") == 1
    assert inv.can_buy("potion") == "money" and not inv.buy("potion")  # 10 > 5 : refusé
    assert inv.money == 5 and inv.count("potion") == 1                 # rien n'a changé
    assert inv.buy("potion", price=2, count=2) and inv.money == 1 and inv.count("potion") == 3
    inv.add_money(10)
    assert inv.buy("epee") and inv.can_buy("epee") == "full"           # un seul
    assert inv.can_buy("inconnu") == "unknown"
    assert inv.sell("epee") and inv.money == 6 + 2                     # moitié de 5
    assert not inv.sell("epee")
    assert inv.sell("potion", price=4) and inv.money == 12


def test_actions(tmp_path):
    engine = _boutique(tmp_path, argent=10)
    assert fmt.validate([{"action": "buy", "item": "potion", "price": 3},
                         {"action": "sell", "item": "potion"},
                         {"action": "shop", "items": ["potion", {"item": "epee", "price": 4}],
                          "sell": True}]) == []
    run = engine.actions.run
    assert run({"action": "buy", "item": "potion"}) and engine.inventory.money == 0
    assert not run({"action": "buy", "item": "potion"})
    assert run({"action": "sell", "item": "potion"}) and engine.inventory.money == 5


# ── Menu ────────────────────────────────────────────────────────────────────

def test_menu_de_boutique(tmp_path):
    engine = _boutique(tmp_path, argent=12)
    refus = []
    engine.events.subscribe("shop.refused", lambda item, raison: refus.append((item, raison)))
    engine.actions.run({"action": "shop", "items": ["potion", {"item": "epee", "price": 4}],
                        "title": "Chez Lise"})
    _tick(engine, 0.05)
    assert engine.screens.names == ["game", "shop"] and engine.paused
    assert engine.ui.menu_lines == ["Potion  —  10", "Épée  —  4", "Retour"]   # pas de vente
    assert _textes(engine)[:2] == ["Chez Lise", "Argent : 12"]
    assert "Rend 3 PV." in _textes(engine)
    _tape(engine, key.RETURN)                                          # acheter une potion
    assert engine.inventory.money == 2 and engine.inventory.count("potion") == 1
    assert "Acheté : Potion" in _textes(engine) and "Argent : 2" in _textes(engine)
    _tape(engine, key.RETURN)                                          # encore : trop cher
    assert engine.inventory.money == 2 and engine.inventory.count("potion") == 1
    assert "Pas assez d'argent." in _textes(engine)
    assert refus == [("potion", "money")]
    _tape(engine, key.BACKSPACE)
    assert engine.screens.names == ["game"]


def test_vendre_dans_la_boutique(tmp_path):
    engine = _boutique(tmp_path)
    engine.inventory.give("epee")
    engine.inventory.give("carte")
    engine.screens.open_shop({"items": ["potion"], "sell": True})
    _tick(engine, 0.05)
    assert engine.ui.menu_lines == ["Potion  —  10", "Vendre", "Retour"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                          # passer à la vente
    assert engine.ui.menu_lines == ["Épée  ×1  —  2", "Acheter", "Retour"]   # la carte n'a pas de prix
    _tape(engine, key.RETURN)                                          # l'épée est choisie
    assert engine.inventory.money == 2 and not engine.inventory.has("epee")
    assert "Vendu : Épée" in _textes(engine)
    assert engine.ui.menu_lines == ["Acheter", "Retour"]


def test_argent_dans_l_inventaire(tmp_path):
    engine = _boutique(tmp_path, argent=7)
    _tape(engine, key.I)
    assert "Argent : 7" in _textes(engine)


def test_le_menu_par_defaut_et_le_catalogue(tmp_path):
    from orvyx.core.catalog import build
    from orvyx.core.checks import check_project
    from test_degats_contact import _heros, _projet
    from test_inventaire import _objets
    assert menus.validate(menus.DEFAULT_MENUS["shop"], check_actions=fmt.validate,
                          check_condition=fmt.validate_condition) == []
    root = _projet(tmp_path, [_heros(100, 100)])
    _objets(root, potion=POTION)
    (root / "lang").mkdir(exist_ok=True)
    catalogue = build(root)
    assert catalogue.known("variable", "argent")                       # écrite par le moteur
    import json
    data = json.loads((root / "items" / "potion.json").read_text())
    data["use"] = [{"action": "shop", "items": ["potion", "fantome"]}]
    (root / "items" / "potion.json").write_text(json.dumps(data))
    messages = [p.message for p in check_project(root)]
    assert "action 1 (shop) : objet inconnu « fantome » dans la boutique" in messages


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_la_marchande_vend_une_potion(tmp_path):
    """Critère : la marchande de la démo vend une potion ; acheter fait baisser
    l'argent et ajoute la potion ; sans argent, l'achat est refusé."""
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.1)
    heros, marchande = _entite(engine, "Héros"), _entite(engine, "Marchande")

    def parler():
        _aller(engine, heros, marchande.x, marchande.y + 16)
        engine.entities.find(heros.uid).facing = "up"
        _tick(engine, 0.05)
        _tape(engine, key.RETURN)
        for _ in range(40):                                        # jusqu'aux choix
            if engine.dialog.choices:
                break
            _tick(engine, 1.0)
            _tape(engine, key.RETURN)
        assert engine.dialog.choices[0] == "Voir la boutique"
        _tick(engine, 1.0)                                         # la question finit de s'écrire
        _tape(engine, key.RETURN)                                  # « Voir la boutique »
        _tick(engine, 0.05)
        assert engine.screens.names == ["game", "shop"]

    # Sans argent : refusé.
    parler()
    assert _textes(engine)[0] == "L'échoppe de Lise"
    assert engine.ui.menu_lines[0] == "Potion  —  3"
    _tape(engine, key.RETURN)
    assert "Pas assez d'argent." in _textes(engine) and not engine.inventory.has("potion")
    _tape(engine, key.BACKSPACE)
    _tick(engine, 0.1)

    # Avec les 3 pièces d'or du coffre : la potion est achetée.
    engine.inventory.add_money(3)
    parler()
    _tape(engine, key.RETURN)
    assert engine.inventory.money == 0 and engine.inventory.count("potion") == 1
    assert "Acheté : Potion" in _textes(engine)
