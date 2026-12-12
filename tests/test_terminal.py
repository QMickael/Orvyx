"""Terminal dans CodEd (Sprint 11, ticket 11.4) : écran xterm (couleurs,
historique, écran alternatif, taille), pseudo-terminal, vue (touches,
sélection, copier / coller), panneau à onglets, environnement du projet ;
critères : python, git log avec pager et couleurs, pytest en couleurs,
redimensionnement."""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

pytest.importorskip("pyte")
if os.name != "posix":
    pytest.skip("pseudo-terminal POSIX seulement", allow_module_level=True)

import pyte  # noqa: E402
from PySide6.QtCore import Qt  # noqa: E402

from orvyx.editor.backend import terminal  # noqa: E402
from orvyx.editor.backend.terminal import TerminalScreen, project_environment, text_of  # noqa: E402

BASH = shutil.which("bash")
SHELL = [BASH, "--norc", "--noprofile", "-i"] if BASH else None


# ── Écran ───────────────────────────────────────────────────────────────────

def _ecran(colonnes=20, lignes=4):
    screen = TerminalScreen(colonnes, lignes)
    return screen, pyte.ByteStream(screen)


def _lignes(screen):
    return [text_of(screen.line(y), screen.columns) for y in range(screen.lines)]


def test_couleurs_ansi():
    screen, stream = _ecran()
    stream.feed(b"\x1b[31mrouge\x1b[0m \x1b[1;32mvert\x1b[0m \x1b[38;5;208mo\x1b[38;2;1;2;3mx")
    ligne = screen.line(0)
    assert ligne[0].fg == "red" and ligne[6].fg == "green" and ligne[6].bold
    assert ligne[11].fg == "ff8700" and ligne[12].fg == "010203"


def test_historique_et_effacement():
    screen, stream = _ecran(lignes=3)
    stream.feed(b"\r\n".join(b"ligne %d" % i for i in range(6)))
    assert [text_of(line, 20) for line in screen.history] == ["ligne 0", "ligne 1", "ligne 2"]
    assert _lignes(screen) == ["ligne 3", "ligne 4", "ligne 5"]
    stream.feed(b"\x1b[3J")                                          # clear : l'historique aussi
    assert not screen.history


def test_ecran_alternatif():
    screen, stream = _ecran()
    stream.feed(b"avant\r\n$ ")
    stream.feed(b"\x1b[?1049h\x1b[Hplein ecran")
    assert screen.alternate and _lignes(screen)[0] == "plein ecran"
    stream.feed(b"\r\n" * 6)
    assert not screen.history                                       # pas d'historique en plein écran
    stream.feed(b"\x1b[?1049l")
    assert not screen.alternate and _lignes(screen)[:2] == ["avant", "$"]
    assert (screen.cursor.x, screen.cursor.y) == (2, 1)


def test_moins_de_lignes_garde_la_ligne_du_curseur():
    screen, stream = _ecran(lignes=6)
    stream.feed(b"a\r\nb\r\nc\r\nd\r\n$ ")
    screen.resize(3, 10)
    assert _lignes(screen) == ["c", "d", "$"] and screen.cursor.y == 2
    assert [text_of(line, 10) for line in screen.history] == ["a", "b"]
    screen.resize(5, 30)
    assert screen.lines == 5 and screen.columns == 30 and _lignes(screen)[2] == "$"


def test_environnement_du_projet(tmp_path):
    env = project_environment(None, {"PATH": "/usr/bin", "QT_QPA_PLATFORM": "offscreen"})
    assert env["TERM"] == "xterm-256color" and "QT_QPA_PLATFORM" not in env
    assert "VIRTUAL_ENV" not in env
    (tmp_path / ".venv" / "bin").mkdir(parents=True)
    (tmp_path / ".venv" / "bin" / "python").write_text("")
    env = project_environment(tmp_path, {"PATH": "/usr/bin"})
    assert env["VIRTUAL_ENV"] == str(tmp_path / ".venv")
    assert env["PATH"].split(os.pathsep)[0] == str(tmp_path / ".venv" / "bin")


def test_dependance_declaree():
    import tomllib
    data = tomllib.loads((Path(__file__).resolve().parents[1] / "pyproject.toml").read_text())
    extras = data["project"]["optional-dependencies"]
    assert any(dep.startswith("pyte") for dep in extras["terminal"])     # extra « terminal »
    assert "orvyx[terminal]" in extras["dev"]                            # les tests l'ont
    assert terminal.missing_reason() == ""


# ── Touches ─────────────────────────────────────────────────────────────────

def test_touches():
    from orvyx.editor.ui.tabs.code_editor.widgets.terminal_view import key_bytes
    K, M = Qt.Key, Qt.KeyboardModifier
    assert key_bytes(K.Key_A, "a", M.NoModifier) == b"a"
    assert key_bytes(K.Key_C, "\x03", M.ControlModifier) == b"\x03"
    assert key_bytes(K.Key_Return, "\r", M.NoModifier) == b"\r"
    assert key_bytes(K.Key_Backspace, "", M.NoModifier) == b"\x7f"
    assert key_bytes(K.Key_Up, "", M.NoModifier) == b"\x1b[A"
    assert key_bytes(K.Key_Up, "", M.NoModifier, app_cursor=True) == b"\x1bOA"
    assert key_bytes(K.Key_Right, "", M.ControlModifier) == b"\x1b[1;5C"
    assert key_bytes(K.Key_B, "b", M.AltModifier) == b"\x1bb"
    assert key_bytes(K.Key_Backtab, "", M.ShiftModifier) == b"\x1b[Z"
    assert key_bytes(K.Key_E, "é", M.NoModifier) == "é".encode()


# ── Vue et pseudo-terminal ──────────────────────────────────────────────────

@pytest.fixture
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication([])
    from orvyx.editor.ui.common.theme_manager import ThemeManager
    ThemeManager.instance()
    return app


def _attendre(qapp, condition, delai=15.0):
    fin = time.monotonic() + delai
    while time.monotonic() < fin:
        qapp.processEvents()
        if condition():
            return True
        time.sleep(0.02)
    qapp.processEvents()
    return condition()


@pytest.fixture
def vue(qapp, tmp_path):
    if SHELL is None:
        pytest.skip("bash absent")
    from orvyx.editor.ui.tabs.code_editor.widgets.terminal_view import TerminalView
    v = TerminalView(tmp_path, SHELL)
    v.resize(800, 360)
    v.show()
    v.start()
    v.send("PS1='$ '; export PAGER=less LESS=\r")
    assert _attendre(qapp, lambda: v.lines_text()[-1:] != [""] or "$" in v.all_text())
    yield v
    v.close_session()
    v.deleteLater()


def _taper(qapp, v, texte, attendu, delai=15.0):
    v.send(texte)
    assert _attendre(qapp, lambda: attendu in v.all_text().replace("\n", "") or attendu in v.all_text(),
                     delai), v.all_text()[-800:]


def _couleurs(v):
    return {c.fg for y in range(v.screen.lines) for c in v.screen.line(y).values()}


def test_python_taper_une_ligne_et_quitter(qapp, vue):
    _taper(qapp, vue, f"{sys.executable} -q\r", ">>>")
    _taper(qapp, vue, "print(6 * 7)\r", "42")
    vue.send("exit()\r")
    _taper(qapp, vue, "echo fini\r", "fini")


def test_git_log_avec_pager_et_couleurs(qapp, vue, tmp_path):
    if not shutil.which("git") or not shutil.which("less"):
        pytest.skip("git ou less absent")
    env = {**os.environ, "GIT_AUTHOR_NAME": "Test", "GIT_AUTHOR_EMAIL": "t@example.org",
           "GIT_COMMITTER_NAME": "Test", "GIT_COMMITTER_EMAIL": "t@example.org"}
    subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp_path, check=True, env=env)
    for i in range(40):
        subprocess.run(["git", "commit", "-q", "--allow-empty", "-m", f"commit {i}"],
                       cwd=tmp_path, check=True, env=env)
    _taper(qapp, vue, "git -c core.pager='less -R' -c color.ui=auto log --decorate\r", "commit 39")
    assert vue.screen.alternate                                     # le pager occupe l'écran
    assert "brown" in _couleurs(vue)                                # « commit <sha> » en jaune
    vue.send(" ")                                                    # page suivante
    assert _attendre(qapp, lambda: not any("commit 39" in t for t in vue.lines_text()))
    vue.send("q")
    assert _attendre(qapp, lambda: not vue.screen.alternate)
    _taper(qapp, vue, "echo retour\r", "retour")


def test_pytest_en_couleurs(qapp, vue, tmp_path):
    (tmp_path / "test_x.py").write_text("def test_ok():\n    assert True\n")
    _taper(qapp, vue, f"{sys.executable} -m pytest -q -p no:cacheprovider test_x.py\r",
           "1 passed", delai=60)
    assert "green" in _couleurs(vue)


def test_redimensionner_remet_en_forme(qapp, vue):
    vue.resize(420, 200)
    lignes, colonnes = vue.grid_size()
    assert (vue.screen.lines, vue.screen.columns) == (lignes, colonnes)
    _taper(qapp, vue, "clear; stty size\r", f"{lignes} {colonnes}")  # le programme connaît la taille
    vue.resize(900, 420)
    lignes, colonnes = vue.grid_size()
    _taper(qapp, vue, "stty size\r", f"{lignes} {colonnes}")


def test_selection_copier_coller(qapp, vue):
    from PySide6.QtGui import QGuiApplication
    _taper(qapp, vue, "clear; echo bonjour-orvyx\r", "bonjour-orvyx\n")
    row = next(y for y, t in enumerate(vue.lines_text()) if t == "bonjour-orvyx")
    row += len(vue.screen.history)
    vue._selection = ((row, 0), (row, 12))
    assert vue.selected_text() == "bonjour-orvyx"
    vue.copy()
    assert QGuiApplication.clipboard().text() == "bonjour-orvyx"
    QGuiApplication.clipboard().setText("echo colle")
    vue.paste()
    vue.send("\r")
    assert _attendre(qapp, lambda: vue.lines_text().count("colle") == 1)
    vue.grab()                                                       # dessin sans erreur


def test_historique_a_la_molette(qapp, vue):
    _taper(qapp, vue, "for i in $(seq 1 80); do echo ligne$i; done\r", "ligne80")
    assert len(vue.screen.history) > 20
    vue.scroll_lines(10)
    assert vue._scroll == 10 and vue.scrollbar.value() == len(vue.screen.history) - 10
    vue.send("echo x\r")                                             # la vue reste en place…
    _attendre(qapp, lambda: "x" in vue.lines_text())
    vue.grab()
    from PySide6.QtGui import QKeyEvent
    from PySide6.QtCore import QEvent
    vue.keyPressEvent(QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_A, Qt.KeyboardModifier.NoModifier, "a"))
    assert vue._scroll == 0                                          # …jusqu'à ce qu'on tape


# ── Panneau ─────────────────────────────────────────────────────────────────

def test_panneau_a_onglets(qapp, tmp_path, monkeypatch):
    if SHELL is None:
        pytest.skip("bash absent")
    from orvyx.editor.backend import terminal as backend
    from orvyx.editor.ui.tabs.code_editor.widgets import terminal_view
    monkeypatch.setattr(terminal_view, "default_shell", lambda: SHELL)
    from orvyx.editor.ui.tabs.code_editor.widgets.terminal_panel import TerminalPanel
    panneau = TerminalPanel(lambda: str(tmp_path))
    panneau.show()
    assert _attendre(qapp, lambda: panneau.tabs.count() == 1)        # ouvert à l'affichage
    deux = panneau.new_terminal()
    assert panneau.tabs.count() == 2 and panneau.current() is deux
    assert Path(deux.cwd) == tmp_path
    _taper(qapp, deux, "pwd\r", str(tmp_path))
    deux.send("exit\r")
    assert _attendre(qapp, lambda: panneau.tabs.count() == 1)        # exit ferme l'onglet
    panneau.close_terminal(0)
    assert panneau.tabs.count() == 0 and panneau.isHidden()
    monkeypatch.setattr(backend, "pyte", None)
    import orvyx.editor.ui.tabs.code_editor.widgets.terminal_panel as module
    monkeypatch.setattr(module, "missing_reason", backend.missing_reason)
    sans = TerminalPanel(lambda: None)
    assert sans.reason == "pyte" and "orvyx[terminal]" in sans._message.text()
    assert sans.new_terminal() is None
    panneau.deleteLater()
    sans.deleteLater()


def test_terminal_dans_coded(qapp, tmp_path, monkeypatch):
    if SHELL is None:
        pytest.skip("bash absent")
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    from orvyx.editor.ui.tabs.code_editor.widgets import terminal_view
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    monkeypatch.setattr(terminal_view, "default_shell", lambda: SHELL)
    app = OrvyxApp([])
    tab = CodeEditorTab(app)
    tab.project_root = str(tmp_path)
    tab.show()
    action = tab._toolbar.action("view.terminal")
    assert tab.terminal.isHidden() and not action.isChecked()
    assert action.shortcut().toString() == "Ctrl+`"
    tab.toggle_terminal()
    assert _attendre(qapp, lambda: tab.terminal.current() is not None)
    assert action.isChecked() and Path(tab.terminal.current().cwd) == tmp_path
    tab.toggle_terminal()
    assert tab.terminal.isHidden() and not action.isChecked()
    tab.shutdown()
    tab.deleteLater()
