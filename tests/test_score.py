"""Score et meilleurs scores : points des ennemis vaincus, actions score et
record_score, table gardée dans le dossier du joueur, menu scores, record."""

import json

from test_degats_contact import _bete, _ecoute, _engine, _heros, _tick
from test_degats_contact import _projet as _projet_combat

from orvyx.core.scene import ComponentData
from orvyx.runtime import actions as fmt
from orvyx.runtime.managers import score as score_mod
from orvyx.runtime.managers.screens import ScoresScreen, date_text
from orvyx.runtime.project import Project


def _jeu(tmp_path, *entites, titre=False):
    root = _projet_combat(tmp_path, [_heros(100, 100), *entites])
    if titre:
        manifeste = next(root.glob("*.orvyx"))
        data = json.loads(manifeste.read_text())
        data["engine"]["title_screen"] = True
        manifeste.write_text(json.dumps(data))
    return root, _engine(root)


def _fichier(root):
    return Project.load(str(root)).user_dir / score_mod.SCORES_FILE


def test_format():
    assert {"score", "record_score"} <= set(fmt.ACTIONS)
    assert {"has_scores", "new_record"} <= set(fmt.CHECKS)
    assert "points" in {f["key"] for f in ComponentData.REGISTRY["Health"]}
    from orvyx.editor.ui.tabs.language_editor.dialogue_editor import ACTION_LABELS
    assert {"score", "record_score"} <= set(ACTION_LABELS)
    assert date_text("2026-12-15", "fr") == "15/12/2026"
    assert date_text("2026-12-15", "en") == "2026-12-15"


def test_un_ennemi_vaincu_rapporte_ses_points(tmp_path):
    loup = _bete("Loup", 200, 100, vie=1)
    loup.get_component("Health").props["points"] = 150
    _, engine = _jeu(tmp_path, loup)
    loup = next(e for e in engine.scene.all_entities() if e.name == "Loup")
    changes = _ecoute(engine, "score.changed")
    engine.health.hit(loup, 1)
    assert engine.scripts.game["score"] == 150
    _tick(engine, 1 / 60)
    assert changes[-1] == (150,)
    assert engine.scripts.game["meilleur_score"] == 150      # table vide : le score en cours
    heros = engine.entities.player.entity
    heros.get_component("Health").props["points"] = 99
    engine.health.hit(heros, 10)                              # le joueur ne rapporte rien
    assert engine.scripts.game["score"] == 150


def test_actions_score(tmp_path):
    _, engine = _jeu(tmp_path)
    assert engine.actions.run([{"action": "score", "points": 40}])
    engine.actions.run([{"action": "score", "points": -100}])
    assert engine.scripts.game["score"] == 0                  # jamais sous 0
    engine.score.add(25)
    assert engine.score.score == 25


def test_la_table_garde_les_meilleurs_et_survit_a_la_relance(tmp_path):
    root, engine = _jeu(tmp_path)
    for points in (300, 100, 500):
        engine.score.record(score=points)
    assert [e["score"] for e in engine.score.table()] == [500, 300, 100]
    assert engine.score.best() == 500
    donnees = json.loads(_fichier(root).read_text(encoding="utf-8"))
    assert [e["score"] for e in donnees["boards"]["main"]] == [500, 300, 100]
    engine.stop()
    engine = _engine(root)
    assert [e["score"] for e in engine.score.table()] == [500, 300, 100]
    _tick(engine, 1 / 60)
    assert engine.scripts.game.get("meilleur_score", 500) == 500


def test_dix_scores_au_plus_et_classement(tmp_path):
    _, engine = _jeu(tmp_path)
    for points in range(10, 110, 10):                          # 10 … 100
        engine.score.record(score=points)
    assert len(engine.score.table()) == score_mod.MAX_ENTRIES
    assert engine.score.record(score=5) == 0                  # trop bas : pas classé
    assert engine.scripts.game["classement"] == 0 and not engine.scripts.game["nouveau_record"]
    assert engine.score.record(score=55) == 6
    assert [e["score"] for e in engine.score.table()][-1] == 20   # 10 est sorti
    assert engine.score.record(score=1000) == 1
    assert engine.scripts.game["nouveau_record"] is True
    assert engine.actions.test({"check": "new_record"})
    assert engine.actions.test({"check": "has_scores"})
    assert not engine.actions.test({"check": "has_scores", "board": "autre"})


def test_le_menu_de_defaite_enregistre_le_score_une_fois(tmp_path):
    _, engine = _jeu(tmp_path)
    engine.score.add(120)
    enregistres = _ecoute(engine, "score.recorded")
    engine.screens.open_menu("defeat")
    _tick(engine, 1 / 60)
    assert enregistres == [(120, 1, "main")]
    engine.actions.run([{"action": "record_score"}])           # même partie, même score
    assert len(engine.score.table()) == 1
    textes = [engine.screens.top.label(i) for i, _ in engine.screens.top.shown]
    assert "Score : 120" in textes and "Nouveau record !" in textes


def test_sans_variable_score_rien_n_est_enregistre(tmp_path):
    _, engine = _jeu(tmp_path)
    engine.screens.open_menu("defeat")
    assert engine.score.table() == []
    textes = [engine.screens.top.label(i) for i, _ in engine.screens.top.shown]
    assert not any(t.startswith("Score") for t in textes)


def test_une_nouvelle_partie_permet_un_nouvel_enregistrement(tmp_path):
    _, engine = _jeu(tmp_path)
    engine.score.add(80)
    engine.score.record()
    engine.events.emit("game.new")
    engine.score.add(80)
    engine.score.record()                                      # même score, autre partie
    assert [e["score"] for e in engine.score.table()] == [80, 80]
    assert engine.scripts.game["nouveau_record"] is False      # égaler n'est pas battre


def test_menu_scores_et_bouton_du_titre(tmp_path):
    _, engine = _jeu(tmp_path, titre=True)
    _tick(engine, 1 / 60)
    titre = engine.screens.top
    ids = [e.get("id") for _, e in titre.shown]
    assert "scores" not in ids                                 # table vide : pas de bouton
    engine.score.record(score=700)
    engine.score.record(score=900)
    titre.refresh()
    assert "scores" in [e.get("id") for _, e in titre.shown]
    engine.screens.open_menu("scores")
    ecran = engine.screens.top
    assert isinstance(ecran, ScoresScreen)
    lignes = [e for e in ecran.elements if str(e.get("id", "")).startswith("score:")]
    assert len(lignes) == 2
    assert lignes[0]["text"].startswith("1.   900   (")
    assert lignes[0]["color"] == "#ffd966" and "color" not in lignes[1]  # le dernier enregistré


def test_table_illisible_ou_invalide(tmp_path):
    root, engine = _jeu(tmp_path)
    fichier = _fichier(root)
    fichier.parent.mkdir(parents=True, exist_ok=True)
    fichier.write_text("{pas du json", encoding="utf-8")
    assert engine.score.load() == {}
    fichier.write_text(json.dumps({"version": 1, "boards": {
        "main": [{"score": 50, "date": "2026-01-01"}, {"score": "x"}, {"score": True}, 7],
        "vide": []}}), encoding="utf-8")
    assert engine.score.load() == {"main": [{"score": 50, "date": "2026-01-01"}]}


def test_les_captures_ne_lisent_pas_la_table(tmp_path):
    root, engine = _jeu(tmp_path)
    engine.score.record(score=10)
    engine.stop()
    from orvyx.runtime.engine import Engine
    engine = Engine(Project.load(str(root)))
    engine.preferences.enabled = False
    engine.start()
    assert engine.score.table() == [] and not engine.score.enabled
    engine.score.record(score=20)
    donnees = json.loads(_fichier(root).read_text(encoding="utf-8"))
    assert [e["score"] for e in donnees["boards"]["main"]] == [10]


def test_effacer(tmp_path):
    _, engine = _jeu(tmp_path)
    engine.score.record(score=10)
    engine.score.record("survie", score=30)
    engine.score.clear("main")
    assert engine.score.table() == [] and engine.score.best("survie") == 30
    engine.score.clear()
    assert engine.score.boards == {}
