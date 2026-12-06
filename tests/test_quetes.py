"""Journal de quêtes (Sprint 10, ticket 10.8) : format ``quests/*.json``,
QuestManager, actions quest_start / quest_step / quest_done, conditions
quest_active / quest_done, page « Quêtes », notifications, sauvegarde,
vérification et fenêtre « Quêtes du jeu » de l'éditeur."""

import json
import shutil
from pathlib import Path

import pytest
from pyglet.window import key
from test_degats_contact import (
    _aller, _ecoute, _engine, _entite, _fin_du_fondu, _heros, _projet, _tick,
)
from test_inventaire import _tape, _textes

from orvyx.runtime import actions as fmt
from orvyx.runtime import menus
from orvyx.runtime import quests as quests_format
from orvyx.runtime.managers.quests import MEMORY_KEY

DEMO = Path.home() / "Bureau" / "demo_rpg"

PONT = {"title": "Le pont", "description": "Passer le pont.",
        "steps": ["Voir l'ancien.", "Parler au garde."]}
PAIN = {"title": "quest.pain", "steps": ["Acheter du pain."]}


def _quetes(root, **quetes):
    (root / "quests").mkdir(exist_ok=True)
    for nom, data in quetes.items():
        (root / "quests" / f"{nom}.json").write_text(json.dumps(data), encoding="utf-8")


def _jeu(tmp_path, **quetes):
    root = _projet(tmp_path, [_heros(100, 100)])
    _quetes(root, **(quetes or {"pont": PONT, "pain": PAIN}))
    engine = _engine(root)
    _tick(engine, 0.05)
    return engine


def _notes(engine):
    return [texte for texte, _reste in engine.ui.notes]


# ── Format ──────────────────────────────────────────────────────────────────

def test_format_des_quetes(tmp_path):
    assert quests_format.validate(PONT) == [] and quests_format.validate(PAIN) == []
    assert quests_format.validate({"titre": "x", "description": 3, "steps": "a"}) == [
        "réglage inconnu : titre", "« description » doit être un texte",
        "la quête n'a pas de titre", "« steps » attend une liste de textes"]
    assert quests_format.validate([]) == ["un objet JSON est attendu"]
    assert quests_format.quest({"title": "x", "steps": [1, 2], "autre": 0}) == {
        "title": "x", "description": "", "steps": ["1", "2"]}
    with pytest.raises(ValueError):
        quests_format.read("[1]")
    _quetes(tmp_path, a={"title": "A"})
    (tmp_path / "quests" / "b.json").write_text("{cassé")
    found, errors = quests_format.load(tmp_path)
    assert list(found) == ["a"] and list(errors) == ["b.json"]
    assert quests_format.journal({"a": {"step": 1, "done": True}, "b": "rien",
                                  "c": {"step": "x"}}) == {
        "a": {"step": 1, "done": True}, "c": {"step": 0, "done": False}}
    assert quests_format.journal(None) == {}
    assert fmt.validate([{"action": "quest_start", "quest": "pont"},
                         {"action": "quest_step", "quest": "pont", "step": 1},
                         {"action": "quest_done", "quest": "pont"}]) == []
    assert fmt.validate([{"action": "quest_start"}]) != []           # « quest » manque
    assert fmt.validate_condition({"check": "quest_active", "quest": "pont"}) == []
    assert fmt.validate_condition({"check": "quest_done", "quest": "pont"}) == []


# ── Moteur ──────────────────────────────────────────────────────────────────

def test_commencer_avancer_terminer(tmp_path):
    engine = _jeu(tmp_path)
    q = engine.quests
    commencees, etapes, finies = (_ecoute(engine, e) for e in
                                  ("quest.started", "quest.step", "quest.done"))
    assert set(q.quests) == {"pont", "pain"} and q.journal == {}
    assert not q.is_active("pont") and not q.is_done("pont")
    assert q.start("pont") and not q.start("pont")                  # une seule fois
    assert q.is_active("pont") and q.step_of("pont") == 0
    assert q.step_text("pont") == "Voir l'ancien."
    assert q.step("pont") and q.step_of("pont") == 1
    assert q.step("pont") and q.step_of("pont") == 1                # pas après la dernière
    assert q.step("pont", 0) and q.step_of("pont") == 0
    assert q.done("pont") and not q.done("pont")
    assert q.is_done("pont") and not q.is_active("pont") and q.step_of("pont") == 1
    assert not q.start("pont") and not q.step("pont")               # finie : on n'y revient pas
    assert commencees == [("pont",)] and finies == [("pont",)]
    assert etapes == [("pont", 1), ("pont", 1), ("pont", 0)]


def test_une_quete_peut_commencer_par_une_etape_ou_par_la_fin(tmp_path):
    engine = _jeu(tmp_path)
    q = engine.quests
    assert q.step("pont", 1) and q.is_active("pont") and q.step_of("pont") == 1
    assert q.done("pain") and q.is_done("pain")                     # jamais commencée
    assert list(q.journal) == ["pont", "pain"]                      # l'ordre d'arrivée
    assert q.active() == ["pont"] and q.finished() == ["pain"]


def test_quete_inconnue(tmp_path, caplog):
    engine = _jeu(tmp_path)
    q = engine.quests
    assert not q.start("fantome") and not q.step("fantome") and not q.done("fantome")
    assert q.journal == {} and "Quête inconnue : fantome" in caplog.text
    assert not engine.actions.run({"action": "quest_start", "quest": "fantome"})


def test_textes_traduits(tmp_path):
    root = _projet(tmp_path, [_heros(100, 100)])
    _quetes(root, pain=PAIN)
    (root / "lang").mkdir(exist_ok=True)
    (root / "lang" / "fr.json").write_text(json.dumps(
        {"language": "Français", "texts": {"quest.pain": "Le pain du matin"}}), encoding="utf-8")
    engine = _engine(root)
    assert engine.quests.title("pain") == "Le pain du matin"
    assert engine.quests.title("fantome") == "fantome"
    assert engine.quests.step_text("pain") == "Acheter du pain."
    assert engine.quests.step_text("pain", 5) == ""


def test_actions_et_conditions(tmp_path):
    engine = _jeu(tmp_path)
    run, test = engine.actions.run, engine.actions.test
    assert not test({"check": "quest_active", "quest": "pont"})
    assert run({"action": "quest_start", "quest": "pont"})
    assert run({"action": "quest_start", "quest": "pont"})          # déjà commencée : pas une erreur
    assert test({"check": "quest_active", "quest": "pont"})
    assert run({"action": "quest_step", "quest": "pont"}) and engine.quests.step_of("pont") == 1
    assert run({"action": "quest_step", "quest": "pont", "step": 0})
    assert engine.quests.step_of("pont") == 0
    assert run({"action": "quest_done", "quest": "pont"})
    assert test({"check": "quest_done", "quest": "pont"})
    assert not test({"check": "quest_active", "quest": "pont"})
    assert run({"action": "set", "var": "recompense",
                "if": {"check": "quest_done", "quest": "pont"}})
    assert engine.scripts.game["recompense"] is True


def test_le_journal_est_dans_la_memoire_de_la_partie(tmp_path):
    engine = _jeu(tmp_path)
    engine.quests.start("pont")
    engine.quests.done("pain")
    assert engine.scripts.game[MEMORY_KEY] == {"pont": {"step": 0, "done": False},
                                               "pain": {"step": 0, "done": True}}
    engine.screens.new_game()                                       # une nouvelle partie le vide
    _fin_du_fondu(engine)
    assert engine.quests.journal == {}


def test_sauvegarde(tmp_path):
    engine = _jeu(tmp_path)
    engine.quests.start("pont")
    engine.quests.step("pont")
    engine.quests.done("pain")
    assert engine.saves.save()
    root = engine.project.root
    engine.stop()

    engine = _engine(root)
    _tick(engine, 0.05)
    assert engine.screens.continue_game()
    _fin_du_fondu(engine)
    assert engine.quests.is_active("pont") and engine.quests.step_of("pont") == 1
    assert engine.quests.is_done("pain")


# ── Écran ───────────────────────────────────────────────────────────────────

def test_notifications(tmp_path):
    engine = _jeu(tmp_path)
    engine.quests.start("pont")
    assert _notes(engine) == ["Nouvelle quête : Le pont"]
    engine.quests.step("pont")                                      # une étape : rien à l'écran
    engine.quests.done("pont")
    assert _notes(engine) == ["Nouvelle quête : Le pont", "Quête terminée : Le pont"]
    _tick(engine, 0.1)
    textes = [w.text for w in engine.render.owned(engine.ui._notes) if w.kind == "text"]
    assert textes == _notes(engine)
    _tape(engine, key.L)                                            # le temps s'arrête dans le menu
    _tick(engine, 5)
    assert len(engine.ui.notes) == 2
    _tape(engine, key.L)
    _tick(engine, 3.5)
    assert engine.ui.notes == []
    assert not [w for w in engine.render.owned(engine.ui._notes) if w.kind == "text"]


def test_page_quetes(tmp_path):
    engine = _jeu(tmp_path)
    _tape(engine, key.L)
    assert engine.screens.names == ["game", "quests"] and engine.paused
    assert _textes(engine) == ["Quêtes", "Aucune quête en cours.", "›  Retour  ‹"]
    _tape(engine, key.L)                                            # la même touche le referme
    assert engine.screens.names == ["game"]

    engine.quests.step("pont", 1)
    engine.quests.done("pain")
    _tape(engine, key.L)
    assert _textes(engine) == ["Quêtes", "Le pont", "→ Parler au garde.", "Terminées",
                               "✓ quest.pain", "›  Retour  ‹"]
    _tape(engine, key.BACKSPACE)
    assert engine.screens.names == ["game"]


def test_depuis_la_pause(tmp_path):
    engine = _jeu(tmp_path)
    _tape(engine, key.ESCAPE)
    lignes = engine.ui.menu_lines
    assert "Quêtes" in lignes
    for _ in range(lignes.index("Quêtes")):
        _tape(engine, key.DOWN)
    _tape(engine, key.RETURN)
    assert engine.screens.names == ["game", "pause", "quests"]


def test_pas_pendant_un_dialogue(tmp_path):
    engine = _jeu(tmp_path)
    engine.dialog.say(["Bonjour"])
    _tape(engine, key.L)
    assert engine.screens.names == ["game"]


def test_le_menu_par_defaut_est_valide():
    assert menus.validate(menus.DEFAULT_MENUS["quests"], check_actions=fmt.validate,
                          check_condition=fmt.validate_condition) == []


# ── Vérification et catalogue ───────────────────────────────────────────────

def test_verification_et_catalogue(tmp_path):
    from orvyx.core.catalog import build
    from orvyx.core.checks import check_project
    root = _projet(tmp_path, [_heros(100, 100)])
    _quetes(root, pont=PONT, pain=PAIN, casse={"steps": "x"})
    (root / "quests" / "illisible.json").write_text("{cassé", encoding="utf-8")
    (root / "items").mkdir()
    (root / "items" / "cle.json").write_text(json.dumps({
        "name": "Clé", "use": [{"action": "quest_done", "quest": "fantome"},
                               {"action": "set", "var": "x",
                                "if": {"check": "quest_active", "quest": "spectre"}}]}))
    catalogue = build(root)
    assert catalogue.choices("quest") == ["casse", "illisible", "pain", "pont"]
    assert catalogue.known("quest", "pont") and catalogue.known("quest", "fantome") is False
    assert catalogue.known("variable", "quetes")                    # écrite par le moteur
    messages = [(p.file, p.where, p.message) for p in check_project(root)]
    assert ("quests/casse.json", "", "la quête n'a pas de titre") in messages
    assert ("quests/casse.json", "", "« steps » attend une liste de textes") in messages
    assert any(f == "quests/illisible.json" and m.startswith("quête illisible")
               for f, _w, m in messages)
    assert ("quests/pain.json", "title",
            "texte inconnu « quest.pain » (affiché tel quel)") in messages
    assert ("items/cle.json", "use", "action 1 (quest_done) : quête inconnue « fantome »") \
        in messages
    assert any("test quest_active : quête inconnue « spectre »" in m for _f, _w, m in messages)
    assert not [m for f, _w, m in messages if f == "quests/pont.json"]


# ── Éditeur ─────────────────────────────────────────────────────────────────

def _fenetre(root):
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication

    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.ui.main_window import MainWindow
    app = QApplication.instance()
    app = app if isinstance(app, OrvyxApp) else OrvyxApp([])
    assert app.project_manager.open(str(root))
    return MainWindow(app)


def _fermer(w):
    if getattr(w, "quests_dialog", None) is not None:
        w.quests_dialog.hide()
    for tab in w.editor_tabs:
        tab.shutdown()
    w.deleteLater()


def test_fenetre_quetes_du_jeu(tmp_path):
    from orvyx.editor.commands.project import quests_dialog
    root = _projet(tmp_path, [_heros(100, 100)])
    _quetes(root, pont=PONT)
    w = _fenetre(root)
    try:
        assert "game.quests" in w.actions
        w.commands.run("game.quests")
        d = quests_dialog(w)
        assert d.isVisible() and d.ids() == ["pont"] and d.current() == "pont"
        assert d.title.text() == "Le pont" and d.step_texts() == PONT["steps"]

        def lu(nom="pont"):
            return json.loads((root / "quests" / f"{nom}.json").read_text(encoding="utf-8"))

        d.title.setText("Le grand pont")
        d.title.editingFinished.emit()
        assert lu()["title"] == "Le grand pont"
        d.steps.setCurrentRow(0)
        d.add_step("Traverser.")                                    # après l'étape choisie
        assert lu()["steps"] == ["Voir l'ancien.", "Traverser.", "Parler au garde."]
        d.move_step(1)
        assert lu()["steps"] == ["Voir l'ancien.", "Parler au garde.", "Traverser."]
        d.remove_step()
        assert lu()["steps"] == ["Voir l'ancien.", "Parler au garde."]
        d.steps.item(0).setText("Voir l'ancienne.")                 # édition sur place
        assert lu()["steps"][0] == "Voir l'ancienne."

        assert d.add_quest("cle") and d.current() == "cle"
        assert lu("cle") == {"title": "cle", "steps": []}
        assert not d.add_quest("cle") and not d.add_quest("avec espace")
        assert d.remove_quest("cle") and not (root / "quests" / "cle.json").exists()
        assert d.ids() == ["pont"]
    finally:
        _fermer(w)


# ── Démo ────────────────────────────────────────────────────────────────────

def test_demo_la_quete_du_garde(tmp_path):
    """Critère : la quête du garde de la démo apparaît dans le journal quand il
    la donne et passe en « terminée » quand on la rend, sans script."""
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
    heros = _entite(engine, "Héros")

    def parler(nom, choix=None):
        pnj = _entite(engine, nom)
        _aller(engine, heros, pnj.x, pnj.y + 16)
        engine.entities.find(heros.uid).facing = "up"
        _tick(engine, 0.05)
        _tape(engine, key.RETURN)
        assert engine.dialog.active
        for _ in range(40):
            if choix is not None and engine.dialog.choices:
                _tick(engine, 1.0)                                 # la question finit de s'écrire
                for _ in range(engine.dialog.choices.index(choix)):
                    _tape(engine, key.DOWN)
                _tape(engine, key.RETURN)
                choix = None
            if not engine.dialog.active:
                break
            _tick(engine, 1.0)
            _tape(engine, key.RETURN)
        assert not engine.dialog.active
        _tick(engine, 0.1)

    def journal():
        _tape(engine, key.L)
        textes = _textes(engine)
        _tape(engine, key.L)
        return textes

    assert "Aucune quête en cours." in journal()
    parler("Garde du pont")                                        # il donne la quête
    assert engine.quests.is_active("pont")
    assert "Nouvelle quête : Le pont du garde" in _notes(engine)
    assert journal()[1:3] == ["Le pont du garde",
                              "→ Demander à l'ancien du village de te laisser passer."]
    parler("Ancien")                                               # étape suivante
    assert engine.quests.step_of("pont") == 1
    parler("Garde du pont", "L'ancien m'envoie.")                  # on la rend
    assert engine.quests.is_done("pont")
    assert "Quête terminée : Le pont du garde" in _notes(engine)
    assert journal()[1:4] == ["Aucune quête en cours.", "Terminées", "✓ Le pont du garde"]
