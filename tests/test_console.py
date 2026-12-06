"""Console de débogage (Sprint 11, ticket 11.3) : journal du jeu lu par
l'éditeur (stdout, stderr, logging), panneau « Console » de ScenEd, double-clic
qui ouvre la ligne dans CodEd, erreurs des scripts et avertissements des
actions avec leur source."""

import io
import json
import logging
import shutil
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

from orvyx.editor.backend.game_log import LogEntry, LogParser, find_location
from orvyx.runtime import console

DEMO = Path.home() / "Bureau" / "demo_rpg"


# ── Lecture des lignes ──────────────────────────────────────────────────────

def _ligne(level, module, message):
    return console.MARKER + json.dumps({"level": level, "module": module, "message": message})


def test_journal_sortie_et_erreurs():
    p = LogParser()
    [e] = p.feed("stderr", _ligne("WARNING", "orvyx.runtime.managers.actions", "Action (zone Puits) : x"))
    assert (e.level, e.module) == ("WARNING", "orvyx.runtime.managers.actions")
    [e] = p.feed("stdout", "[Orvyx] Projet : demo\n")
    assert (e.level, e.module, e.message) == ("INFO", "stdout", "[Orvyx] Projet : demo")
    assert p.feed("stdout", "   ") == []
    [e] = p.feed("stderr", "pyglet: un avertissement")
    assert e.level == "WARNING" and e.module == "stderr"


def test_trace_non_rattrapee_en_un_seul_message():
    p = LogParser()
    lignes = ["Traceback (most recent call last):", '  File "main.py", line 3, in <module>',
              "    boum()", "ValueError: boum"]
    assert all(p.feed("stderr", ligne) == [] for ligne in lignes[:-1])
    [e] = p.feed("stderr", lignes[-1])
    assert e.level == "ERROR" and e.message.startswith("ValueError: boum\nTraceback")
    for ligne in ["Traceback (most recent call last):", '  File "a.py", line 1', "KeyError: 1", "",
                  "During handling of the above exception, another exception occurred:", ""]:
        p.feed("stderr", ligne)
    # Exceptions enchaînées : la trace continue après « During handling… »
    p2 = LogParser()
    sortie = []
    for ligne in ["Traceback (most recent call last):", '  File "a.py", line 1', "KeyError: 1"]:
        sortie += p2.feed("stderr", ligne)
    assert len(sortie) == 1
    p3 = LogParser()
    p3.feed("stderr", "Traceback (most recent call last):")
    p3.feed("stderr", '  File "a.py", line 1')
    [e] = p3.flush()                                          # jeu arrêté au milieu
    assert e.level == "ERROR"


def test_fichier_cite(tmp_path):
    script = tmp_path / "scripts" / "coffre.py"
    script.parent.mkdir()
    script.write_text("x = 1\n" * 20)
    moteur = Path(console.__file__)
    trace = (f'Traceback (most recent call last):\n  File "{script}", line 12, in on_update\n'
             f'  File "{moteur}", line 30, in emit\nValueError: x')
    assert find_location(trace, tmp_path) == (script, 12)            # le script, pas le moteur
    assert find_location(trace, None)[0] == moteur                   # sans projet : le dernier appel
    assert find_location("Erreur dans scripts/coffre.py:7", tmp_path) == (script, 7)
    assert find_location("Script introuvable : scripts/coffre.py", tmp_path) == (script, 1)
    assert find_location("Script introuvable : scripts/absent.py", tmp_path) is None
    assert find_location("rien ici", tmp_path) is None


def test_le_jeu_ecrit_son_journal_si_l_editeur_le_demande():
    assert console.install({}) is None
    racine = logging.getLogger()
    handler = console.install({console.CONSOLE_ENV: "1"})
    try:
        assert handler is console.install({console.CONSOLE_ENV: "1"})   # une seule fois
        handler.stream = io.StringIO()
        try:
            raise KeyError("clé")
        except KeyError:
            logging.getLogger("jeu").exception("Ça casse")
        [e] = LogParser().feed("stderr", handler.stream.getvalue())
        assert e.level == "ERROR" and e.module == "jeu"
        assert e.message.startswith("Ça casse\nTraceback") and "KeyError" in e.message
    finally:
        racine.removeHandler(handler)
        logging.captureWarnings(False)


# ── Dans le jeu : scripts, actions, portes ──────────────────────────────────

@pytest.fixture
def journal():
    """Ce que le jeu écrirait pour la console, relu comme l'éditeur le relit."""
    flux = io.StringIO()
    handler = console.ConsoleHandler(flux)
    racine = logging.getLogger()
    racine.addHandler(handler)
    ancien = racine.level
    racine.setLevel(logging.INFO)

    def lire():
        p = LogParser()
        out = [e for ligne in flux.getvalue().split("\n") for e in p.feed("stderr", ligne)]
        return out + p.flush()
    yield lire
    racine.removeHandler(handler)
    racine.setLevel(ancien)


@pytest.fixture
def demo(tmp_path):
    if not (DEMO / "scripts" / "heros.py").is_file():
        pytest.skip("démo absente (~/Bureau/demo_rpg)")
    copie = tmp_path / "demo"
    shutil.copytree(DEMO, copie, ignore=shutil.ignore_patterns("__pycache__", "saves"))
    return copie


def _moteur(root):
    from orvyx.runtime.engine import Engine
    from orvyx.runtime.project import Project
    engine = Engine(Project.load(str(root)), start_scene="scenes/village.scene")
    engine.start()
    engine.update(1 / 60)
    return engine


def test_faute_dans_un_script_de_la_demo(demo, journal):
    script = demo / "scripts" / "coffre.py"
    lignes = script.read_text(encoding="utf-8").splitlines()
    script.write_text("\n".join(lignes + ["raise ValueError('faute de frappe')"]) + "\n",
                      encoding="utf-8")
    _moteur(demo)
    erreurs = [e for e in journal() if e.is_error]
    assert erreurs and "faute de frappe" in erreurs[0].message
    assert find_location(erreurs[0].message, demo) == (script, len(lignes) + 1)


def test_erreur_au_rechargement_a_chaud(demo, journal):
    engine = _moteur(demo)
    script = demo / "scripts" / "coffre.py"
    script.write_text(script.read_text(encoding="utf-8") + "\ndef casse(:\n", encoding="utf-8")
    engine.scripts.reload_changed()
    erreurs = [e for e in journal() if e.is_error]
    assert erreurs and "ancienne version" in erreurs[-1].message
    assert find_location(erreurs[-1].message, demo)[0] == script


def test_avertissements_des_zones_et_des_portes_avec_leur_source(demo, journal):
    engine = _moteur(demo)
    engine.actions.run([{"action": "inconnue"}], source="zone Puits")
    zone = SimpleNamespace(name="Sortie", properties={"scene": "scenes/absente.scene"})
    heros = engine.entities.player.entity
    engine.level._grace = 0.0
    engine.level._on_trigger(zone, SimpleNamespace(entity=heros))
    for _ in range(90):
        engine.update(1 / 60)
    avertissements = [e for e in journal() if e.level == "WARNING"]
    zone_msg = next(e for e in avertissements if "zone Puits" in e.message)
    assert zone_msg.module == "orvyx.runtime.managers.actions" and "inconnue" in zone_msg.message
    porte = next(e for e in avertissements if "porte Sortie" in e.message)
    assert porte.module == "orvyx.runtime.managers.level" and "absente" in porte.message


# ── Le jeu lancé par l'éditeur ──────────────────────────────────────────────

JEU = '''
import logging
from orvyx.runtime import console
console.install()
print("bonjour")
logging.getLogger("jeu").warning("attention")
def boum():
    raise RuntimeError("boum")
boum()
'''


def _qt():
    pytest.importorskip("PySide6")
    from PySide6.QtWidgets import QApplication
    return QApplication.instance() or QApplication([])


def _jouer(controleur):
    assert controleur.play()
    fin = time.monotonic() + 20
    while controleur.is_running() and time.monotonic() < fin:
        time.sleep(0.05)
    time.sleep(0.2)
    controleur._poll()
    controleur._poll()


def test_le_controleur_lit_la_sortie_du_jeu(tmp_path):
    _qt()
    from orvyx.editor.backend.play_controller import PlayController
    (tmp_path / "main.py").write_text(JEU, encoding="utf-8")
    pm = SimpleNamespace(is_open=True, root=tmp_path)
    controleur = PlayController(pm)
    recus = []
    controleur.log_added.connect(recus.extend)
    _jouer(controleur)
    niveaux = [(e.level, e.module) for e in controleur.log]
    assert ("INFO", "stdout") in niveaux and ("WARNING", "jeu") in niveaux
    erreur = next(e for e in controleur.log if e.is_error)
    assert erreur.message.startswith("RuntimeError: boum")
    assert find_location(erreur.message, tmp_path) == (tmp_path / "main.py", 8)              # le raise, dans boum()
    assert recus == controleur.log                         # gardé une fois le jeu fermé
    n = len(controleur.log)
    controleur.clear_on_play = False
    _jouer(controleur)
    assert len(controleur.log) == 2 * n                    # option : on garde l'ancien journal
    controleur.clear_on_play = True
    _jouer(controleur)
    assert len(controleur.log) == n                        # effacé au lancement


def _panneau():
    from orvyx.editor.ui.tabs.scene_editor.console_panel import ConsolePanel
    return ConsolePanel()


def test_panneau_filtre_recherche_et_nombre_d_erreurs(tmp_path):
    app = _qt()
    from orvyx.editor.ui.common.theme_manager import ThemeManager
    panneau = _panneau()
    panneau.add_entries([LogEntry("DEBUG", "jeu", "détail"), LogEntry("INFO", "stdout", "bonjour"),
                         LogEntry("WARNING", "orvyx.runtime.managers.actions", "Action (zone Puits)"),
                         LogEntry("ERROR", "stderr", "ValueError: x"),
                         LogEntry("ERROR", "jeu", "KeyError: y")])
    assert panneau.list.count() == 5 and panneau.error_count == 2
    assert panneau.windowTitle() == "Console (2)"          # l'onglet du panneau
    rouge = ThemeManager.instance().get_color("danger")
    assert panneau.list.item(3).foreground().color() == rouge
    panneau.level_box.setCurrentIndex(1)
    assert [e.level for e in panneau.visible_entries()] == ["WARNING", "ERROR", "ERROR"]
    panneau.level_box.setCurrentIndex(0)
    panneau.search.setText("puits")
    assert [e.level for e in panneau.visible_entries()] == ["WARNING"]
    panneau.search.setText("")
    panneau.clear()
    assert panneau.list.count() == 0 and panneau.windowTitle() == "Console"
    app.processEvents()


def test_double_clic_ouvre_la_ligne_dans_coded(tmp_path, monkeypatch):
    app = _qt()
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.main_window import MainWindow
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    orvyx_app = OrvyxApp([])
    root = orvyx_app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Empty")
    fenetre = MainWindow(orvyx_app)
    try:
        racine = orvyx_app.project_manager.root
        script = racine / "scripts" / "coffre.py"
        script.parent.mkdir(exist_ok=True)
        script.write_text("".join(f"x{i} = {i}\n" for i in range(30)), encoding="utf-8")
        console_ = fenetre.scene_editor_tab.console
        assert console_.root == racine and console_._controller is fenetre.play_controller
        trace = (f'Erreur dans le script\nTraceback (most recent call last):\n'
                 f'  File "{script}", line 17, in <module>\nNameError: x')
        fenetre.play_controller.log_added.emit([LogEntry("ERROR", "orvyx.runtime.managers.scripts",
                                                         trace)])
        item = console_.list.item(console_.list.count() - 1)
        console_.list.itemDoubleClicked.emit(item)
        coded = fenetre.code_editor_tab
        assert fenetre.stack.currentWidget() is coded
        courant = coded.docs.current()
        assert Path(courant.path) == script
        assert courant.editor.textCursor().blockNumber() + 1 == 17
    finally:
        fenetre.play_controller.stop()
        for tab in fenetre.editor_tabs:
            tab.shutdown()
        fenetre.deleteLater()
        orvyx_app.set_language("en")
        app.processEvents()
    assert root
