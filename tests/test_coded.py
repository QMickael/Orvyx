"""Ticket 3.4 : CodEd migré vers le Design System, suit le projet ouvert, bug pip."""
import re
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from PySide6.QtCore import QElapsedTimer  # noqa: E402
from PySide6.QtGui import QKeySequence, QShortcut  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

RACINE = Path(__file__).resolve().parent.parent
DOSSIER = RACINE / "orvyx" / "editor" / "ui" / "tabs" / "code_editor"


# ══════════════════════════════════════════════════════════════════════════════
#  Règles du Design System (analyse du code source)
# ══════════════════════════════════════════════════════════════════════════════

def _sources():
    return {p.name: p.read_text(encoding="utf-8") for p in DOSSIER.glob("*.py")}


def test_aucune_couleur_en_dur():
    motif = re.compile(r"""["']#[0-9a-fA-F]{3,8}\b|QColor\(\s*\d|rgba?\(\s*\d""")
    assert {nom: motif.findall(src) for nom, src in _sources().items() if motif.search(src)} == {}


def test_ni_ancienne_api_de_theme_ni_qtawesome_direct():
    interdit = re.compile(r"orvyx\.editor\.ui\.theme\b|get_editor_theme|get_outline_theme|"
                          r"icon_color|is_dark_theme|import qtawesome|qta\.")
    assert {nom: interdit.findall(src) for nom, src in _sources().items()
            if interdit.search(src)} == {}


def test_pas_de_print_ni_de_texte_francais_en_dur():
    """Des « [DEBUG] » s'affichaient à chaque enregistrement ; des textes
    (barre de recherche, statut LSP, barre d'état) n'étaient pas traduits."""
    motif = re.compile(r"\bprint\(|\"(?:Rechercher|Remplacer|Aucun|onglet|LSP: démarrage)")
    assert {nom: motif.findall(src) for nom, src in _sources().items() if motif.search(src)} == {}


# ══════════════════════════════════════════════════════════════════════════════
#  Onglet
# ══════════════════════════════════════════════════════════════════════════════

class _FauxLsp:
    """Remplace LspClient.start : pas de vrai pyright dans les tests d'interface."""
    demarrages: list[str] = []


@pytest.fixture
def app(tmp_path, monkeypatch):
    QApplication.instance() or QApplication([])
    from orvyx.editor.app import OrvyxApp
    from orvyx.editor.backend import paths
    from orvyx.editor.ui.tabs.code_editor.lsp_client import LspClient
    monkeypatch.setattr(paths, "SETTINGS_FILE", tmp_path / "config" / "settings.json")
    _FauxLsp.demarrages = []
    monkeypatch.setattr(LspClient, "start", lambda self: _FauxLsp.demarrages.append(self._root) or True)
    a = OrvyxApp([])
    yield a
    a.set_language("en")
    a.set_theme("dracula")


@pytest.fixture
def tab(app):
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    t = CodeEditorTab(app)
    t.resize(1200, 700)
    yield t
    t.shutdown()
    t.deleteLater()


@pytest.fixture
def projet(app, tmp_path):
    racine = app.project_manager.create("Jeu", str(tmp_path / "jeux"), 320, 240, "Empty")
    (racine / "scripts").mkdir(exist_ok=True)
    (racine / "scripts" / "joueur.py").write_text("class Joueur:\n    def sauter(self):\n        pass\n")
    return racine


def test_composants_communs(tab):
    from orvyx.editor.ui.common import OrvyxDockWidget, OrvyxStatusBar, OrvyxToolBar
    assert isinstance(tab._toolbar, OrvyxToolBar) and isinstance(tab.status_bar, OrvyxStatusBar)
    assert isinstance(tab._explorer, OrvyxDockWidget) and isinstance(tab.outline, OrvyxDockWidget)
    assert tab.status_bar.field_ids() == ["cursor", "language", "lsp", "encoding", "problem", "tabs"]
    assert tab.status_bar.field("tabs").text() == "0 tab"


def test_raccourcis_non_ambigus(tab):
    """Ctrl+Maj+O ouvrait un dossier ET basculait la structure ; Ctrl+S était
    défini deux fois : Qt jugeait ces raccourcis ambigus et n'en déclenchait aucun."""
    touches = [a.shortcut() for a in tab.actions() if not a.shortcut().isEmpty()]
    touches += [s.key() for s in tab.findChildren(QShortcut)]
    doublons = {k.toString() for k in touches if touches.count(k) > 1}
    assert doublons == set()
    assert QKeySequence("Ctrl+Shift+O") in touches and QKeySequence("Ctrl+S") in touches


# ── Le dossier de travail suit le projet ──────────────────────────────────────

def test_sans_projet_ni_dossier(tab):
    """Avant : l'explorateur montrait le dossier personnel."""
    assert tab.project_root is None and tab.lsp.client is None
    assert tab._explorer.stack.currentWidget() is tab._explorer.empty
    assert tab.status_bar.field("lsp").text() == "LSP: no folder"


def test_ouvrir_un_projet_l_affiche_et_demarre_le_lsp(app, tab, projet):
    """Le « bug pip » : CodEd ignorait le projet ouvert ; le LSP (autocomplétion)
    ne démarrait qu'après « Ouvrir un dossier »."""
    assert tab.project_root == str(projet) and tab._root_source == "project"
    assert tab.fs_model.rootPath() == str(projet)
    assert tab._explorer.stack.currentWidget() is tab.tree
    assert _FauxLsp.demarrages == [str(projet)]
    assert tab.status_bar.field("lsp").property("state") == "starting"
    assert tab.session_state()["root"] == ""                # revient avec le projet


def test_projet_deja_ouvert_a_la_creation(app, projet):
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    t = CodeEditorTab(app)
    try:
        assert t.project_root == str(projet) and t.lsp.client is not None
    finally:
        t.shutdown()
        t.deleteLater()                       # sinon abonné au thème pour toute la suite


def test_fermer_le_projet(app, tab, projet):
    app.project_manager.close()
    assert tab.project_root is None and tab.lsp.client is None
    assert tab._explorer.stack.currentWidget() is tab._explorer.empty


def test_dossier_choisi_puis_fermer_le_dossier(app, tab, projet, tmp_path):
    """« Fermer le dossier » relançait pyright sur tout le dossier personnel."""
    autre = tmp_path / "ailleurs"
    autre.mkdir()
    tab.set_root(str(autre))
    assert tab._root_source == "folder" and tab.session_state()["root"] == str(autre)
    app.project_manager.close()
    assert tab.project_root == str(autre)                    # dossier choisi : gardé
    tab._on_close_folder()
    assert tab.project_root is None and tab.lsp.client is None
    assert str(Path.home()) not in _FauxLsp.demarrages
    assert _FauxLsp.demarrages == [str(projet), str(autre)]


def test_fermer_le_dossier_revient_au_projet(app, tab, projet, tmp_path):
    autre = tmp_path / "ailleurs"
    autre.mkdir()
    tab.set_root(str(autre))
    assert tab._act_close_folder.isEnabled()
    tab._on_close_folder()
    assert tab.project_root == str(projet) and tab._root_source == "project"
    assert not tab._act_close_folder.isEnabled()


def test_les_editeurs_suivent_le_lsp(app, tab, projet):
    tab._open_file(str(projet / "scripts" / "joueur.py"))
    tab.lsp._on_initialized()
    editeur = tab._tabs[0].editor
    assert editeur._lsp_client is tab.lsp.client
    assert tab.status_bar.field("lsp").text() == "LSP ✓ pyright"
    app.project_manager.close()
    assert editeur._lsp_client is None                       # détaché du serveur arrêté


# ── Fichiers ouverts, structure, barre d'état ────────────────────────────────

def test_la_structure_montre_le_fichier_affiche(tab, tmp_path):
    """Un fichier ouvert en arrière-plan remplaçait la structure du fichier courant."""
    a, b = tmp_path / "a.py", tmp_path / "b.py"
    a.write_text("def alpha():\n    pass\n")
    b.write_text("def beta():\n    pass\n")
    tab._open_file(str(a))
    tab._open_file(str(b))
    tab.docs.activate(0)
    QTest.qWait(400)                                         # minuteur de la structure
    arbre = tab.outline.tree()
    assert [arbre.topLevelItem(i).text(0) for i in range(arbre.topLevelItemCount())] == ["alpha()"]


def test_barre_d_etat(tab, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")
    tab._open_file(str(f))
    assert tab.status_bar.field("language").text() == "Python"
    assert tab.status_bar.field("tabs").text() == "1 tab"
    assert tab._toolbar.action("file.save").isEnabled()
    tab.docs.close_now(0)
    assert not tab._toolbar.action("file.save").isEnabled()


def test_onglet_ferme_disparait_tout_de_suite(tab, tmp_path):
    for nom in ("a.py", "b.py"):
        (tmp_path / nom).write_text("")
        tab._open_file(str(tmp_path / nom))
    bouton = tab.tab_bar._btns[0]
    tab.docs.close_now(0)
    assert bouton.isHidden() and tab.tab_bar.count() == 1


def test_masquer_la_structure(tab):
    action = tab._toolbar.action("view.outline")
    assert action.isChecked()
    action.trigger()
    assert tab.outline.isHidden() and not action.isChecked()


def test_disposition_et_dossier_restaures(app, tab, tmp_path):
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    tab.set_root(str(tmp_path))
    tab._toolbar.action("view.outline").trigger()            # structure masquée
    etat = tab.session_state()
    t2 = CodeEditorTab(app)
    try:
        t2.restore_session_state(etat)
        assert t2.outline.isHidden() and not t2._toolbar.action("view.outline").isChecked()
        assert t2.project_root == str(tmp_path)
    finally:
        t2.shutdown()
        t2.deleteLater()


def test_recherche(tab, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("abc abc\n")
    tab._open_file(str(f))
    tab._on_find()
    barre = tab._find_bar
    assert barre._count_lbl.text() == ""                      # rien de saisi : pas de compteur
    barre._search.setText("abc")
    assert barre._count_lbl.text().endswith("/ 2")
    barre._search.setText("zzz")
    assert barre._count_lbl.text() == "No results"


def test_suit_la_langue(app, tab, projet):
    app.set_language("fr")
    QApplication.processEvents()
    actions = tab.menu_bar.actions()
    assert [a.text() for a in actions] == ["Fichier", "Édition", "Vue"]
    assert tab._explorer.windowTitle() == "Explorateur"
    assert tab.outline.windowTitle() == "Structure du fichier"
    assert tab.status_bar.field("lsp").text() == "LSP : démarrage…"
    assert tab._find_bar._search.placeholderText() == "Rechercher…"


def test_suit_le_theme(app, tab, tmp_path):
    f = tmp_path / "a.py"
    f.write_text("x = 1\n")
    tab._open_file(str(f))
    editeur = tab._tabs[0].editor
    for nom in ("github_light", "nord"):
        app.set_theme(nom)
        QApplication.processEvents()
        assert editeur._BG == app.theme.get_color("window.bg")
        assert editeur._highlighter._C["keyword"] == app.theme.get_color("syntax.keyword")
        assert tab._delegate._FG == app.theme.get_color("text")
        # Ligne courante : voile léger (un fond plein masquait les mots-clés en clair)
        assert editeur._LINE_HL.alpha() < 40


def test_l_explorateur_dessine_sans_contour(app, tab, tmp_path):
    """Chaque fichier était entouré d'un cadre (contour à la couleur du texte)."""
    from PySide6.QtCore import QRect
    from PySide6.QtGui import QImage, QPainter
    from PySide6.QtWidgets import QStyleOptionViewItem
    (tmp_path / "a.py").write_text("")
    tab.set_root(str(tmp_path))
    _attendre(lambda: tab.fs_model.index(str(tmp_path / "a.py")).isValid())
    index = tab.fs_model.index(str(tmp_path / "a.py"))
    tab._open_paths.add(str(tmp_path / "a.py"))             # fichier ouvert : ligne avec un fond
    img = QImage(200, 24, QImage.Format.Format_ARGB32)
    fond = app.theme.get_color("window.bg")
    img.fill(fond)
    option = QStyleOptionViewItem()
    option.rect = QRect(0, 0, 200, 24)
    p = QPainter(img)
    tab._delegate.paint(p, option, index)
    p.end()
    assert img.pixelColor(100, 12) != fond                    # le fond est bien peint…
    assert img.pixelColor(100, 1) == img.pixelColor(100, 12)  # …jusqu'au bord, sans trait


def _attendre(condition, delai_ms=3000):
    chrono = QElapsedTimer()
    chrono.start()
    while not condition():
        assert chrono.elapsed() < delai_ms, "délai dépassé"
        QTest.qWait(20)


# ══════════════════════════════════════════════════════════════════════════════
#  LSP : arrêt silencieux ; autocomplétion réelle ; paquet pip
# ══════════════════════════════════════════════════════════════════════════════

def test_arreter_le_lsp_n_affiche_pas_d_erreur(app):
    from PySide6.QtCore import QProcess
    from orvyx.editor.ui.tabs.code_editor.lsp_client import LspClient
    c = LspClient("/tmp")
    erreurs = []
    c.server_error.connect(erreurs.append)
    c._stopping = True                                       # arrêt volontaire : terminate / kill
    c._on_process_error(QProcess.ProcessError.Crashed)
    assert erreurs == []
    c._stopping = False
    c._on_process_error(QProcess.ProcessError.Crashed)
    assert erreurs and "Crashed" in erreurs[0]


def test_autocompletion_reelle(tmp_path):
    """Lance le vrai pyright (comme l'éditeur installé : ``python -m pyright``)."""
    pytest.importorskip("pyright")
    script = f"""
import sys
from PySide6.QtCore import QCoreApplication, QTimer
from orvyx.editor.ui.tabs.code_editor.lsp_client import LspClient
app = QCoreApplication([])
f = {str(tmp_path / "essai.py")!r}
open(f, "w").write("import os\\nos.pa")
c = LspClient({str(tmp_path)!r})
res = []
c.initialized.connect(lambda: (c.did_open(f, "import os\\nos.pa"),
                               QTimer.singleShot(300, lambda: c.request_completion(f, 1, 5))))
c.completion_ready.connect(lambda i, items: (res.extend(x.get("label") for x in items), app.quit()))
c.server_error.connect(lambda m: (print(m), app.quit()))
QTimer.singleShot(90000, app.quit)
c.start()
app.exec()
c.stop()
sys.exit(0 if "path" in res else 1)
"""
    # Hors du dépôt et sans le venv dans le PATH (installation pip / pipx)
    r = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()),
                            "QT_QPA_PLATFORM": "offscreen",
                            "PYTHONPATH": str(RACINE)}, timeout=120)
    assert r.returncode == 0, r.stdout + r.stderr


def test_le_paquet_contient_les_ressources(tmp_path):
    """Comportement identique depuis les sources et après pip install : le
    paquet doit contenir ce que l'éditeur lit sur le disque."""
    if shutil.which("git") is None:
        pytest.skip("git introuvable")
    # Construit depuis une copie des fichiers suivis (le build écrit un
    # orvyx.egg-info à côté des sources : pas dans le dépôt)
    fichiers = subprocess.run(["git", "ls-files", "-z"], cwd=RACINE, capture_output=True,
                              check=True).stdout.decode().split("\0")
    copie = tmp_path / "sources"
    for nom in filter(None, fichiers):
        src = RACINE / nom
        if src.is_file():
            (copie / nom).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, copie / nom)
    for qm in (RACINE / "orvyx" / "editor" / "i18n").glob("*.qm"):     # compilé, peut être non suivi
        shutil.copy2(qm, copie / "orvyx" / "editor" / "i18n" / qm.name)
    r = subprocess.run([sys.executable, "-m", "pip", "wheel", str(copie), "--no-deps",
                        "--no-build-isolation", "-q", "-w", str(tmp_path)],
                       capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        pytest.skip(f"construction du paquet impossible : {r.stderr[-300:]}")
    roue = next(tmp_path.glob("orvyx-*.whl"))
    noms = set(zipfile.ZipFile(roue).namelist())
    attendus = {"orvyx/editor/i18n/orvyx_fr.qm", "orvyx/cli/templates/main.py.tpl",
                "orvyx/editor/assets/icons/orvyx_256.png",
                "orvyx/editor/assets/ROADMAP.md"}                          # « À propos »
    assert attendus <= noms
    assert any(n.endswith("licenses/LICENSE.md") for n in noms)     # fenêtre « À propos »


def test_a_propos_trouve_la_licence_hors_du_depot(monkeypatch, tmp_path):
    """« À propos » lisait LICENSE.md dans le dossier courant."""
    from orvyx.editor.ui.dialogs import about_dialog
    monkeypatch.chdir(tmp_path)
    assert "Licence" in (about_dialog.read_project_file("LICENSE.md") or "")
    monkeypatch.setattr(about_dialog, "SOURCE_ROOT", tmp_path)      # comme après pip install
    assert "Licence" in (about_dialog.read_project_file("LICENSE.md") or "")


def test_a_propos_licence_et_feuille_de_route(tab):
    """La licence est celle du projet (MIT) et cite les vraies bibliothèques ;
    la feuille de route est livrée avec l'éditeur."""
    from PySide6.QtWidgets import QTextBrowser

    from orvyx.editor.ui.dialogs.about_dialog import AboutDialog
    dialog = AboutDialog(tab.app)
    pages = [dialog.menu.item(i).text() for i in range(dialog.menu.count())]
    assert pages == ["General", "License", "Roadmap", "Command Line"]
    textes = [dialog.stack.widget(i).findChild(QTextBrowser) for i in (1, 2)]
    licence, route = (t.toPlainText() for t in textes)
    assert "MIT" in licence and "PySide6" in licence and "PyQt6" not in licence
    assert "Feuille de route" in route and "isométriques" in route
    assert "File not found" not in route
    dialog.deleteLater()


def test_fermer_pendant_le_formatage(tab, tmp_path):
    """Fermer CodEd juste après un enregistrement : le retour de ruff visait un
    objet détruit (RuntimeError) et le processus restait orphelin."""
    from PySide6.QtCore import QProcess
    f = tmp_path / "a.py"
    f.write_text("x=1\n")
    tab._open_file(str(f))
    tab._on_save()                                           # lance ruff format
    ruff = tab._formatter.process
    assert ruff.state() != QProcess.ProcessState.NotRunning
    tab.shutdown()
    assert ruff.state() == QProcess.ProcessState.NotRunning
    onglet = tab._tabs[0]
    tab.docs.close_now(0)
    from PySide6.QtCore import QEvent
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)  # éditeur détruit
    tab._formatter._on_finished(onglet)                      # retour tardif : ignoré



def test_lsp_reel_dans_l_onglet(tmp_path):
    """Diagnostics, complétion, survol et aller à la définition avec le vrai
    pyright, à travers l'onglet (LspSession → éditeurs), comme avant le découpage."""
    pytest.importorskip("pyright")
    script = f"""
import sys, pathlib
from PySide6.QtWidgets import QApplication
from PySide6.QtTest import QTest
from orvyx.editor.backend import paths
tmp = pathlib.Path({str(tmp_path)!r})
paths.CONFIG_DIR = tmp; paths.SETTINGS_FILE = tmp / "s.json"
paths.SESSION_FILE = tmp / "se.json"; paths.CODED_SESSION_FILE = tmp / "c.json"
from orvyx.editor.app import OrvyxApp
from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
app = OrvyxApp([])
racine = tmp / "code"; racine.mkdir()
(racine / "outils.py").write_text("def aider(n: int) -> int:\\n    return n\\n")
f = racine / "jeu.py"
f.write_text("from outils import aider\\nx: int = 'texte'\\naider(1)\\nimport os\\nos.pa")
tab = CodeEditorTab(app)
tab.set_root(str(racine))
tab.open_file(str(f))
ed = tab.docs.current().editor
def attendre(cond, s=60):
    for _ in range(s * 20):
        if cond(): return True
        QTest.qWait(50)
    return False
ok = {{}}
ok["pret"] = attendre(lambda: tab.lsp.ready)
ok["diagnostics"] = attendre(lambda: bool(ed._diag_selections), 30)
c = ed.textCursor(); c.movePosition(c.MoveOperation.End); ed.setTextCursor(c)
for _ in range(10):
    ed._show_completion()
    if attendre(lambda: "path" in ed._completion_model.stringList(), 2): break
ok["completion"] = "path" in ed._completion_model.stringList()
survol = []
ed.show_hover_result = survol.append
ed._pending_hover_id = tab.lsp.client.request_hover(str(f), 2, 1)
ok["survol"] = attendre(lambda: any("aider" in t for t in survol), 15)
c = ed.textCursor(); c.setPosition(ed.toPlainText().index("aider(1)") + 1); ed.setTextCursor(c)
ed._request_definition()
ok["definition"] = attendre(lambda: tab.docs.current().path.endswith("outils.py"), 15)
tab.shutdown()
print(ok)
sys.exit(0 if all(ok.values()) else 1)
"""
    r = subprocess.run([sys.executable, "-c", script], cwd=tmp_path, capture_output=True, text=True,
                       env={"PATH": "/usr/bin:/bin", "HOME": str(Path.home()),
                            "QT_QPA_PLATFORM": "offscreen", "PYTHONPATH": str(RACINE)}, timeout=180)
    assert r.returncode == 0, r.stdout[-800:] + r.stderr[-1500:]


# ── Images ──────────────────────────────────────────────────────────────────

def _image(path, w=8, h=4, color="#ff0000"):
    from PySide6.QtGui import QColor, QImage
    img = QImage(w, h, QImage.Format.Format_ARGB32)
    img.fill(QColor(color))
    assert img.save(str(path))
    return str(path)


def test_ouvrir_une_image(tab, tmp_path):
    chemin = _image(tmp_path / "perso.png")
    tab.open_file(chemin)
    onglet = tab.docs.current()
    assert onglet.is_image and onglet.editor is None
    assert tab.stack.currentWidget() is onglet.widget
    vue = onglet.widget
    assert (vue.image.width(), vue.image.height()) == (8, 4)
    assert tab.status_bar.field("encoding").text().startswith("8 × 4 px")
    assert tab.status_bar.field("language").text() == "Image"
    assert not tab._toolbar.action("file.save").isEnabled()       # lecture seule
    assert not tab._toolbar.action("edit.undo").isEnabled()
    assert not tab.docs.has_unsaved() and tab.can_close()
    tab.docs.save_current()                                       # sans effet ni erreur
    tab.open_file(chemin)                                         # déjà ouverte : pas de doublon
    assert len(tab.docs.tabs) == 1


def test_image_zoom_et_rechargement(tab, tmp_path):
    chemin = _image(tmp_path / "tuile.png", 16, 16)
    tab.open_file(chemin)
    vue = tab.docs.current().widget
    vue.resize(400, 300)
    vue.zoom_fit()
    assert vue.fit and vue.zoom == 17                             # pixels nets : zoom entier
    vue.set_zoom(2)
    assert not vue.fit and tab.status_bar.field("encoding").text().endswith("200 %")
    _image(chemin, 32, 8, "#00ff00")                              # modifiée ailleurs (SpritEd…)
    vue.reload()
    assert vue.image.width() == 32


def test_image_illisible_et_texte_a_cote(tab, tmp_path):
    casse = tmp_path / "casse.png"
    casse.write_bytes(b"pas une image")
    tab.open_file(str(casse))
    assert tab.docs.current().widget.error
    script = tmp_path / "jeu.py"
    script.write_text("x = 1\n")
    tab.open_file(str(script))
    assert tab._toolbar.action("file.save").isEnabled()
    tab.docs.activate(0)
    tab.docs.close_now(0)
    assert len(tab.docs.tabs) == 1 and tab.docs.current().editor is not None


def test_image_dans_la_session(tab, app, tmp_path):
    from orvyx.editor.ui.tabs.code_editor.code_editor_tab import CodeEditorTab
    chemin = _image(tmp_path / "fond.png")
    tab.open_file(chemin)
    etat = tab.session_state()
    autre = CodeEditorTab(app)
    try:
        autre.restore_session_state(etat)
        assert [t.path for t in autre.docs.tabs] == [chemin] and autre.docs.tabs[0].is_image
    finally:
        autre.shutdown()


# ── Réglages de CodEd ───────────────────────────────────────────────────────

def test_reglages_d_affichage_de_coded(tab, app, tmp_path):
    from PySide6.QtGui import QTextOption
    from PySide6.QtWidgets import QPlainTextEdit
    script = tmp_path / "jeu.py"
    script.write_text("x = 1\n")
    tab.open_file(str(script))
    ed = tab.docs.current().editor
    assert ed.lineWrapMode() == QPlainTextEdit.LineWrapMode.NoWrap and ed.ruler_column == 0
    app.settings.update({"coded.word_wrap": True, "coded.show_whitespace": True, "coded.ruler": 88})
    assert ed.lineWrapMode() == QPlainTextEdit.LineWrapMode.WidgetWidth
    assert ed.document().defaultTextOption().flags() & QTextOption.Flag.ShowTabsAndSpaces
    assert ed.ruler_column == 88
    ed.grab()                                                     # la règle se dessine


def test_formatage_a_l_enregistrement_selon_le_reglage(tab, app, tmp_path, monkeypatch):
    formates = []
    monkeypatch.setattr(tab._formatter, "format", lambda t: formates.append(t.path))
    script, texte = tmp_path / "jeu.py", tmp_path / "notes.txt"
    script.write_text("x=1\n")
    texte.write_text("a\n")
    for chemin in (script, texte):
        tab.open_file(str(chemin))
        tab.docs.current().editor.insertPlainText("# ")
        tab.docs.save_current()
    assert formates == [str(script)]                              # Python seulement
    app.settings.set("coded.format_on_save", False)
    tab.docs.activate(0)
    tab.docs.current().editor.insertPlainText("# ")
    tab.docs.save_current()
    assert formates == [str(script)]


def test_pyright_desactivable(tab, app, projet):
    tab._set_root(str(projet), source="project")
    assert _FauxLsp.demarrages
    app.settings.set("coded.pyright", False)
    assert not tab.lsp.running
    _FauxLsp.demarrages.clear()
    tab._set_root(str(projet / "scripts"), source="folder")
    assert _FauxLsp.demarrages == []
    app.settings.set("coded.pyright", True)
    assert _FauxLsp.demarrages


def test_terminal_selon_les_reglages(tab, app):
    app.settings.update({"coded.terminal_shell": "/bin/sh -l", "coded.terminal_font_size": 15})
    assert tab.terminal.shell == ["/bin/sh", "-l"] and tab.terminal.font_size == 15
    app.settings.set("coded.terminal_shell", "")
    assert tab.terminal.shell is None
