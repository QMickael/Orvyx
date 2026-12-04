"""Ticket 9.3 : dialogues à choix (moteur) — choix, conditions, actions, textes
traduits par langue sur une structure commune ; l'ancien format reste valable."""

import json
import logging
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_runtime_dialog import _engine, _projet, _tape, _tick

from orvyx.core import dialogue as fmt
from orvyx.core.language import LanguageDocument

DEMO = Path.home() / "Bureau" / "demo_rpg"

MARCHAND = [
    "Bonjour, voyageur !",
    {"text": "Une potion ? Dix pièces.", "choices": [
        {"text": "Acheter", "if": {"if": "pieces", "ge": 10},
         "actions": [{"action": "add", "var": "pieces", "value": -10},
                     {"action": "set", "var": "potion", "value": True}],
         "then": ["Merci !"]},
        {"text": "Partir", "end": True},
    ]},
    {"text": "À bientôt.", "actions": [{"action": "add", "var": "visites"}]},
]
MARCHAND_EN = [
    "Hello, traveller!",
    {"text": "A potion? Ten coins.", "choices": [{"text": "Buy", "then": ["Thanks!"]},
                                                 {"text": "Leave"}]},
    "See you.",
]


def _dialogues(root, fr: dict, en: dict | None = None) -> None:
    for code, extra in (("fr", fr), ("en", en or {})):
        path = root / "lang" / f"{code}.json"
        data = json.loads(path.read_text(encoding="utf-8"))
        data["dialogues"].update(extra)
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def _moteur(tmp_path, fr, en=None, langues=("fr", "en")):
    root = _projet(tmp_path, langues=langues)
    _dialogues(root, fr, en)
    engine = _engine(root)
    _tick(engine)
    return engine


def _lire(engine):
    """Écrit la réplique en cours en entier."""
    _tick(engine, 120)


# --- format -------------------------------------------------------------------------

def test_chemins_des_textes_et_traduction():
    assert fmt.is_branched(MARCHAND) and not fmt.is_branched(["a", "b"])
    assert fmt.texts(MARCHAND) == ["Bonjour, voyageur !", "Une potion ? Dix pièces.", "Acheter",
                                   "Merci !", "Partir", "À bientôt."]
    traduit = fmt.localized(MARCHAND, MARCHAND_EN)
    assert fmt.texts(traduit) == ["Hello, traveller!", "A potion? Ten coins.", "Buy", "Thanks!",
                                  "Leave", "See you."]
    assert traduit[1]["choices"][0]["if"] == {"if": "pieces", "ge": 10}   # structure commune
    partiel = fmt.localized(MARCHAND, ["Salut !"])                       # le reste : par défaut
    assert fmt.texts(partiel)[:2] == ["Salut !", "Une potion ? Dix pièces."]
    refait = fmt.with_texts(MARCHAND, ["1", "2", "3"])
    assert fmt.texts(refait) == ["1", "2", "3", "", "", ""] and refait[2]["actions"]


def test_verification_du_format():
    from orvyx.runtime import actions
    ok = fmt.validate(MARCHAND, check_condition=actions.validate_condition,
                      check_actions=actions.validate)
    assert ok == []
    mauvais = [{"text": "a", "couleur": 1}, {"choices": []}, {"choices": [{"if": "x"}]},
               {"then": ["b"]}, {"text": "c", "actions": [{"action": "voler"}]},
               {"text": "d", "goto": "nulle_part"}, 3]
    problemes = fmt.validate(mauvais, check_actions=actions.validate, known=lambda k: False)
    assert len(problemes) == 7
    assert "réglage inconnu : couleur" in problemes[0] and "voler" in problemes[4]


# --- moteur -------------------------------------------------------------------------

def test_l_ancien_format_reste_valable(tmp_path):
    engine = _moteur(tmp_path, {})
    assert engine.language.dialogue("ancien") == ["Bonjour !", "Le coffre est dans la clairière."]
    assert engine.dialog.start("ancien")
    assert engine.dialog.line == "Bonjour !" and engine.dialog.choices == []
    _lire(engine)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Le coffre est dans la clairière."


def test_choisir_au_clavier_avec_conditions_et_actions(tmp_path):
    engine = _moteur(tmp_path, {"marchand": MARCHAND}, {"marchand": MARCHAND_EN})
    game = engine.scripts.game
    choix = []
    engine.events.subscribe("dialog.choice", lambda k, i, t: choix.append((k, i, t)))

    assert engine.dialog.start("marchand")                  # pas assez de pièces
    _lire(engine)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Une potion ? Dix pièces."
    assert engine.dialog.choices == ["Partir"]               # « Acheter » caché
    _lire(engine)
    _tape(engine, key.RETURN)                                # Partir : fin
    assert not engine.dialog.active and choix == [("marchand", 0, "Partir")]
    assert "visites" not in game                             # dernière réplique jamais lue

    game["pieces"] = 25
    engine.dialog.start("marchand")
    _lire(engine)
    _tape(engine, key.RETURN)
    _lire(engine)
    assert engine.dialog.choices == ["Acheter", "Partir"] and engine.dialog.selected == 0
    _tape(engine, key.DOWN)
    assert engine.dialog.selected == 1
    _tape(engine, key.UP)
    _tape(engine, key.UP)                                    # fait le tour
    assert engine.dialog.selected == 1
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)                                # Acheter
    assert game["pieces"] == 15 and game["potion"] is True
    assert engine.dialog.line == "Merci !"
    _lire(engine)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "À bientôt."                # puis la suite du dialogue
    _lire(engine)
    _tape(engine, key.RETURN)
    assert not engine.dialog.active and game["visites"] == 1  # actions de fin de réplique

    engine.language.set_language("en")                      # textes de la langue, même structure
    engine.dialog.start("marchand")
    _lire(engine)
    _tape(engine, key.RETURN)
    _lire(engine)
    assert engine.dialog.line == "A potion? Ten coins." and engine.dialog.choices == ["Buy", "Leave"]


def test_la_manette_choisit_aussi(tmp_path):
    from types import SimpleNamespace
    engine = _moteur(tmp_path, {"marchand": MARCHAND})
    engine.scripts.game["pieces"] = 10
    engine.dialog.start("marchand")
    engine.dialog.advance()
    engine.dialog.advance()
    _lire(engine)
    manette = SimpleNamespace(a=False, leftstick=(0.0, 0.0), dpad=(0.0, 0.0), close=lambda: None)
    engine.input.controllers.append(manette)
    manette.dpad = (0.0, -1.0)                                # croix vers le bas
    _tick(engine)
    manette.dpad = (0.0, 0.0)
    _tick(engine)
    assert engine.dialog.selected == 1
    manette.a = True                                          # bouton A
    _tick(engine)
    assert not engine.dialog.active and engine.scripts.game["pieces"] == 10   # Partir


def test_embranchements_fin_suite_et_actions_seules(tmp_path):
    engine = _moteur(tmp_path, {
        "porte": [
            {"actions": [{"action": "add", "var": "essais"}]},
            {"if": "cle", "then": ["La porte s'ouvre."], "else": ["C'est fermé.",
                                                                    {"goto": "indice"}]},
            "Tu entres.",
        ],
        "indice": ["La clé est sous le paillasson."],
        "rien": [{"text": "Jamais vu.", "if": "!rien_a_dire"},
                 {"actions": [{"action": "set", "var": "rien_a_dire", "value": True}]}],
    })
    dialog, game = engine.dialog, engine.scripts.game
    assert dialog.start("porte") and dialog.line == "C'est fermé." and game["essais"] == 1
    dialog.advance()
    dialog.advance()
    assert dialog.line == "La clé est sous le paillasson."    # goto : un autre dialogue
    dialog.advance()
    dialog.advance()
    assert not dialog.active                                  # la suite de « porte » est sautée
    game["cle"] = True
    dialog.start("porte")
    assert dialog.line == "La porte s'ouvre." and game["essais"] == 2
    dialog.advance()
    dialog.advance()
    assert dialog.line == "Tu entres."

    fini = []
    engine.events.subscribe("dialog.ended", lambda k, e: fini.append(k))
    dialog.close()
    assert dialog.start("rien")
    dialog.advance()
    dialog.advance()
    assert not dialog.active and game["rien_a_dire"] is True
    assert not dialog.start("rien")                            # plus rien à montrer
    assert fini == ["porte", "rien"]


def test_conditions_sur_l_entite_qui_parle(tmp_path):
    engine = _moteur(tmp_path, {"ancien": [
        {"if": {"if": "deja", "entity": "self"}, "then": ["Encore toi ?"],
         "else": [{"text": "Bienvenue.", "actions": [
             {"action": "set", "var": "deja", "value": True, "entity": "self"}]}]}]})
    ancien = next(e for e in engine.scene.all_entities() if e.name == "Ancien")
    heros = engine.entities.player.entity
    assert (heros.x, heros.y) == (50, 100)
    from orvyx.runtime.tree import translate
    translate(heros, 0, 70 + 20 - heros.y)
    _tick(engine, 2)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Bienvenue." and engine.dialog.current.entity is ancien
    _lire(engine)
    _tape(engine, key.RETURN)
    assert engine.scripts.state_of(ancien) == {"deja": True}
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Encore toi ?"


def test_un_dialogue_mal_ecrit_est_signale_sans_planter(tmp_path, caplog):
    engine = _moteur(tmp_path, {"casse": [{"text": "Oups", "actions": [{"action": "voler"}]},
                                          {"choices": "non"}, "Fin."]})
    with caplog.at_level(logging.WARNING):
        assert engine.dialog.start("casse")
        engine.dialog.advance()
        engine.dialog.advance()
    assert engine.dialog.line == "Fin."
    messages = " ".join(r.getMessage() for r in caplog.records)
    assert "voler" in messages and "choices" in messages


def test_les_choix_sont_dessines(tmp_path):
    engine = _moteur(tmp_path, {"marchand": MARCHAND})
    engine.scripts.game["pieces"] = 10
    engine.dialog.start("marchand")
    engine.dialog.advance()
    engine.dialog.advance()
    _lire(engine)
    textes = [w.text for w in engine.render._owned[id(engine.dialog._owner)]
              if getattr(w, "kind", "") == "text"]
    assert "> Acheter" in textes and "  Partir" in textes
    _tape(engine, key.DOWN)
    textes = [w.text for w in engine.render._owned[id(engine.dialog._owner)]
              if getattr(w, "kind", "") == "text"]
    assert "  Acheter" in textes and "> Partir" in textes


# --- éditeur de langues : le nouveau format est gardé ------------------------------------

def test_langed_garde_et_traduit_les_dialogues_a_choix(tmp_path):
    root = _projet(tmp_path, langues=("fr", "en"))
    _dialogues(root, {"marchand": MARCHAND})
    doc = LanguageDocument.load(root)
    assert doc.is_branched("marchand")
    assert doc.lines("fr", "marchand")[2] == "Acheter" and doc.lines("en", "marchand") == []
    assert "marchand" in doc.missing("en").dialogues
    doc.insert_line("marchand", 0)                            # la structure ne change pas ici
    doc.remove_line("marchand", 0)
    assert doc.line_count("marchand") == 6
    doc.set_line("en", "marchand", 2, "Buy")
    doc.set_line("fr", "marchand", 0, "Salut !")
    doc.save()
    fr = json.loads((root / "lang" / "fr.json").read_text(encoding="utf-8"))["dialogues"]
    en = json.loads((root / "lang" / "en.json").read_text(encoding="utf-8"))["dialogues"]
    assert fr["marchand"][0] == "Salut !" and fr["marchand"][1] == {**MARCHAND[1]}
    assert en["marchand"][1]["choices"][0]["text"] == "Buy"
    assert en["marchand"][1]["choices"][0]["if"] == {"if": "pieces", "ge": 10}

    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(root)))
    engine.start()
    engine.language.set_language("en")
    steps = engine.language.dialogue("marchand")
    assert steps[0] == "Salut !" and steps[1]["choices"][0]["text"] == "Buy"   # repli : fr


# --- critère d'acceptation ----------------------------------------------------------

@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "demo_rpg.orvyx").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    root = tmp_path / "demo_rpg"
    shutil.copytree(DEMO, root, ignore=shutil.ignore_patterns("__pycache__"))
    return root


def test_demo_quete_du_garde_sans_pnj_py(demo):
    """La quête du garde de la démo marche sans ``pnj.py``."""
    from test_runtime_saves import _aller, _entite, _parler

    assert not (demo / "scripts" / "pnj.py").exists()
    engine = _engine(demo)
    engine.screens.reset()
    _tick(engine)
    garde = _entite(engine, "Garde du pont")
    assert not garde.has_component("Script")
    poste = (garde.x, garde.y)
    vu = []
    engine.events.subscribe("dialog.line", vu.append)

    _parler(engine, "Garde du pont")                          # sans l'accord de l'ancien
    assert (garde.x, garde.y) == poste
    assert vu[-1] == "Personne ne passe sans l'accord de l'ancien."
    _parler(engine, "Ancien")
    assert engine.scripts.game["vu_ancien"] is True

    # « Rien, je m'en vais » : il ne bouge pas.
    _aller(engine, garde.x, garde.y + 20)
    _tape(engine, key.RETURN)
    _lire(engine)
    assert engine.dialog.choices == ["L'ancien m'envoie.", "Rien, je m'en vais."]
    _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.dialog.line == "Alors circule."
    _lire(engine)
    _tape(engine, key.RETURN)
    assert not engine.dialog.active and (garde.x, garde.y) == poste

    _parler(engine, "Garde du pont")                          # « L'ancien m'envoie »
    assert (garde.x, garde.y) == (poste[0], poste[1] - 24)
    _parler(engine, "Garde du pont")                          # une fois écarté, il le reste
    assert vu[-1] == "Bonne route, et méfie-toi des loups."
    assert (garde.x, garde.y) == (poste[0], poste[1] - 24)

    # Entrer dans la maison puis revenir : toujours écarté.
    engine.level.change("scenes/maison.scene")
    _tick(engine, 3)
    engine.level.change("scenes/village.scene")
    _tick(engine, 3)
    garde = _entite(engine, "Garde du pont")
    assert (garde.x, garde.y) == (poste[0], poste[1] - 24)

    engine.language.set_language("en")
    _parler(engine, "Garde du pont")
    assert vu[-1] == "Safe travels, and beware of the wolves."
