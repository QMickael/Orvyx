"""Inventaire (Sprint 10, ticket 10.6) : objets de ``items/*.json``,
InventoryManager, actions give / take / use_item, condition has_item, menu
Inventaire et fenêtre « Objets du jeu » de l'éditeur."""

import json
import shutil
from pathlib import Path

import pytest
from PIL import Image
from pyglet.window import key
from test_degats_contact import _aller, _engine, _entite, _heros, _projet, _tick, _vie

from orvyx.runtime import actions as fmt
from orvyx.runtime import items as items_format
from orvyx.runtime.managers.inventory import MEMORY_KEY

DEMO = Path.home() / "Bureau" / "demo_rpg"

POTION = {"name": "Potion", "description": "Rend 3 PV.", "icon": "assets/potion.png",
          "price": 10, "use": [{"action": "heal", "amount": 3}]}
EPEE = {"name": "Épée", "stack": False, "price": 5}
CARTE = {"name": "Carte", "use": [{"action": "set", "var": "carte_lue"}], "consume": False}


def _objets(root, **objets):
    (root / "items").mkdir(exist_ok=True)
    for nom, data in objets.items():
        (root / "items" / f"{nom}.json").write_text(json.dumps(data), encoding="utf-8")
    Image.new("RGBA", (16, 16), (200, 40, 60, 255)).save(root / "assets" / "potion.png")


def _jeu(tmp_path, **objets):
    root = _projet(tmp_path, [_heros(100, 100, vie=10)])
    _objets(root, **(objets or {"potion": POTION, "epee": EPEE, "carte": CARTE}))
    engine = _engine(root)
    _tick(engine, 0.05)
    return engine


def _tape(engine, symbole):
    engine.input.on_key_press(symbole, 0)
    engine.update(1 / 60)
    engine.input.on_key_release(symbole, 0)
    engine.update(1 / 60)


def _textes(engine):
    return [w.text for w in engine.render.owned(engine.ui._menu) if w.kind == "text"]


# ── Format ──────────────────────────────────────────────────────────────────

def test_format_des_objets(tmp_path):
    assert items_format.validate(POTION) == [] and items_format.validate(EPEE) == []
    assert items_format.validate({"nom": "x", "price": -1, "stack": "oui",
                                  "use": [{"action": "voler"}]}) == [
        "réglage inconnu : nom", "« stack » doit être vrai ou faux",
        "« price » doit être un nombre positif", "use : action 1 : action inconnue « voler »"]
    assert items_format.item({"name": "x"})["stack"] is True
    (tmp_path / "items").mkdir()
    (tmp_path / "items" / "a.json").write_text('{"name": "A"}')
    (tmp_path / "items" / "b.json").write_text("{cassé")
    found, errors = items_format.load(tmp_path)
    assert list(found) == ["a"] and list(errors) == ["b.json"]
    assert items_format.counts(["Épée", "Épée", "Pain"]) == {"Épée": 2, "Pain": 1}
    assert items_format.counts({"potion": 2, "rien": 0}) == {"potion": 2}
    assert fmt.validate([{"action": "give", "item": "potion", "count": 2},
                         {"action": "take", "item": "potion"},
                         {"action": "use_item", "item": "potion"}]) == []
    assert fmt.validate_condition({"check": "has_item", "item": "potion", "count": 2}) == []


# ── Moteur ──────────────────────────────────────────────────────────────────

def test_donner_prendre_avoir(tmp_path):
    engine = _jeu(tmp_path)
    inv = engine.inventory
    assert set(inv.items) == {"potion", "epee", "carte"} and inv.contents == {}
    assert inv.give("potion", 2) == 2 and inv.give("epee") == 1
    assert inv.give("epee") == 0                                   # un seul : il ne s'empile pas
    assert inv.give("inconnu") == 0
    assert inv.contents == {"potion": 2, "epee": 1}
    assert engine.scripts.game[MEMORY_KEY] == {"potion": 2, "epee": 1}   # dans la partie
    assert inv.has("potion", 2) and not inv.has("potion", 3)
    assert not inv.take("potion", 3) and inv.count("potion") == 2   # pas assez : rien
    assert inv.take("potion") and inv.count("potion") == 1
    assert inv.take("potion") and "potion" not in inv.contents


def test_utiliser(tmp_path):
    engine = _jeu(tmp_path)
    inv, heros = engine.inventory, _entite(engine, "Héros")
    engine.health.hit(heros, 6)
    utilises = []
    engine.events.subscribe("inventory.used", utilises.append)
    assert not inv.use("potion")                                   # on n'en a pas
    inv.give("potion", 2)
    assert inv.use("potion") and _vie(heros) == 7 and inv.count("potion") == 1
    inv.give("epee")
    assert not inv.use("epee")                                     # elle ne s'utilise pas
    inv.give("carte")
    assert inv.use("carte") and inv.has("carte")                   # elle ne se consomme pas
    assert engine.scripts.game["carte_lue"] is True
    assert utilises == ["potion", "carte"]


def test_actions_et_condition(tmp_path):
    engine = _jeu(tmp_path)
    run = engine.actions.run
    assert run({"action": "give", "item": "potion", "count": 3})
    assert engine.actions.test({"check": "has_item", "item": "potion", "count": 3})
    assert not engine.actions.test({"check": "has_item", "item": "epee"})
    assert run({"action": "take", "item": "potion", "count": 2})
    assert not run({"action": "take", "item": "potion", "count": 5})
    engine.health.hit(_entite(engine, "Héros"), 5)
    assert run({"action": "use_item", "item": "potion"}) and engine.inventory.contents == {}
    assert not run({"action": "give", "item": "inconnu"})           # signalé, sans planter


def test_sauvegarde(tmp_path):
    engine = _jeu(tmp_path)
    engine.inventory.give("potion", 2)
    assert engine.saves.save()
    engine.inventory.take("potion", 2)
    engine.inventory.give("epee")
    assert engine.saves.load()
    _tick(engine, 0.05)
    assert engine.inventory.contents == {"potion": 2}


# ── Menu ────────────────────────────────────────────────────────────────────

def test_menu_inventaire(tmp_path):
    engine = _jeu(tmp_path)
    _tape(engine, key.I)
    assert engine.screens.names == ["game", "inventory"] and engine.paused
    assert "Le sac est vide." in _textes(engine)
    assert engine.ui.menu_lines == ["Retour"]
    _tape(engine, key.I)                                           # la même touche le referme
    assert engine.screens.names == ["game"]

    heros = _entite(engine, "Héros")
    engine.health.hit(heros, 6)
    engine.inventory.give("potion", 2)
    engine.inventory.give("epee")
    _tape(engine, key.TAB)
    assert engine.ui.menu_lines == ["Potion  ×2", "Épée", "Retour"]
    assert "Rend 3 PV." in _textes(engine)                         # description de la ligne choisie
    icones = [w for w in engine.render.owned(engine.ui._menu) if w.kind == "image"]
    assert [w.image.name for w in icones] == ["potion.png"]
    _tape(engine, key.RETURN)                                      # utiliser la potion
    assert _vie(heros) == 7 and engine.ui.menu_lines[0] == "Potion  ×1"
    _tape(engine, key.DOWN)
    assert "Rend 3 PV." not in _textes(engine)
    _tape(engine, key.BACKSPACE)
    assert engine.screens.names == ["game"]


def test_depuis_la_pause(tmp_path):
    engine = _jeu(tmp_path)
    _tape(engine, key.ESCAPE)
    assert engine.ui.menu_lines[2] == "Inventaire"
    _tape(engine, key.DOWN)
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.screens.names == ["game", "pause", "inventory"]


def test_pas_pendant_un_dialogue(tmp_path):
    engine = _jeu(tmp_path)
    engine.dialog.say(["Bonjour"])
    _tape(engine, key.I)
    assert engine.screens.names == ["game"]


# ── Vérification et catalogue ───────────────────────────────────────────────

def test_verification_et_catalogue(tmp_path):
    from orvyx.core.catalog import build
    from orvyx.core.checks import check_project
    root = _projet(tmp_path, [_heros(100, 100)])
    _objets(root, potion=POTION, casse={"name": "X", "icon": "assets/absent.png",
                                         "use": [{"action": "give", "item": "fantome"}]})
    catalogue = build(root)
    assert catalogue.choices("item") == ["casse", "potion"]
    assert catalogue.known("item", "potion") and catalogue.known("item", "fantome") is False
    messages = [(p.file, p.message) for p in check_project(root)]
    assert ("items/casse.json", "image absente : assets/absent.png") in messages
    assert ("items/casse.json", "action 1 (give) : objet inconnu « fantome »") in messages


# ── Démo ────────────────────────────────────────────────────────────────────

def _demo(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_demo_le_coffre_remplit_l_inventaire_et_la_potion_soigne(tmp_path):
    """Critère : ouvrir le coffre ajoute ses objets à l'inventaire, visibles dans
    le menu ; utiliser une potion soigne le héros et la retire."""
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(_demo(tmp_path))))
    engine.start()
    engine.screens.new_game()
    _tick(engine, 0.1)
    heros, coffre = _entite(engine, "Héros"), _entite(engine, "Coffre")
    _aller(engine, heros, coffre.x, coffre.y + 16)
    engine.entities.find(heros.uid).facing = "up"
    _tick(engine, 0.05)
    _tape(engine, key.RETURN)                                      # ouvrir le coffre
    assert engine.inventory.contents == {"epee_bois": 1, "potion": 1}
    assert engine.inventory.money == 3                             # les pièces d'or (10.7)
    assert "Épée en bois" in engine.dialog.line and "3 pièces d'or" in engine.dialog.line
    while engine.dialog.active:
        _tick(engine, 1.0)
        _tape(engine, key.RETURN)
    engine.health.hit(heros, 4)
    assert _vie(heros) == 2
    _tape(engine, key.I)
    assert engine.ui.menu_lines == ["Épée en bois", "Potion  ×1", "Retour"]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                      # boire la potion
    assert _vie(heros) == 5 and "potion" not in engine.inventory.contents
    assert engine.ui.menu_lines == ["Épée en bois", "Retour"]


def test_demo_un_objet_s_edite_sans_json(tmp_path):
    """Critère : un objet de la démo s'édite sans ouvrir de JSON à la main."""
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.commands.project import items_dialog
    from orvyx.editor.ui.main_window import MainWindow
    root = _demo(tmp_path)
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(root))
    w = MainWindow(app)
    try:
        assert "game.items" in w.actions
        w.commands.run("game.items")
        d = items_dialog(w)
        assert d.isVisible() and d.ids() == ["epee_bois", "potion"]
        d.select("potion")
        assert d.name.text() == "item.potion" and d.name_preview.text() == "→ Potion"
        assert not d.icon.is_unknown and d.icon_preview.pixmap() is not None
        d.price.setValue(12)
        d.use.set_param("amount", "5")
        data = json.loads((root / "items" / "potion.json").read_text(encoding="utf-8"))
        assert data["price"] == 12 and data["use"] == [{"action": "heal", "amount": 5}]
        assert d.add_item("cle") and d.current() == "cle"
        d.stack.setChecked(False)
        assert json.loads((root / "items" / "cle.json").read_text()) == {"name": "cle", "stack": False}
        assert not d.add_item("cle") and not d.add_item("avec espace")
        assert d.remove_item("cle") and not (root / "items" / "cle.json").exists()
    finally:
        if getattr(w, "items_dialog", None) is not None:
            w.items_dialog.hide()
        for tab in w.editor_tabs:
            tab.shutdown()
        w.deleteLater()
